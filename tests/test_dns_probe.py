import os
import select
import shutil
import socket
import subprocess
import unittest

from shield_setup import dns_plan


class ResolverDiagnostic(unittest.TestCase):
    def test_refuses_unapproved_or_unselected_probe(self):
        from dns_probe import probe_plan

        plan = dns_plan('linux', 'custom', 'dns', '127.0.0.1')
        with self.assertRaises(ValueError):
            probe_plan(plan, '127.0.0.1')
        with self.assertRaises(ValueError):
            probe_plan(plan, '127.0.0.2', approved=True)
        for choice in ('keep', 'skip', 'adguard-home'):
            with self.subTest(choice=choice), self.assertRaises(ValueError):
                probe_plan(dns_plan('linux', choice), '127.0.0.1', approved=True)
        dot = dns_plan('linux', 'custom', 'dot', endpoint='dns.home.arpa')
        with self.assertRaises(ValueError):
            probe_plan(dot, '127.0.0.1', approved=True)

    @unittest.skipUnless(shutil.which('dnsmasq') and shutil.which('dig') and os.name == 'posix', 'native DNS tools')
    def test_actual_loopback_a_aaaa_nxdomain_and_no_fallback(self):
        from dns_probe import probe_plan

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as available:
            available.bind(('127.0.0.1', 0))
            port = available.getsockname()[1]
        plan = dns_plan('linux', 'custom', 'dns', '127.0.0.1', '127.0.0.2')
        cmd = ['dnsmasq', '--no-daemon', '--user=' + __import__('getpass').getuser(), '--pid-file=',
               '--listen-address=127.0.0.1', '--bind-interfaces', f'--port={port}', '--no-resolv',
               '--no-hosts', '--local=/example.org/', '--host-record=example.org,192.0.2.1,2001:db8::1']
        env = dict(os.environ, LC_ALL='C')
        with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                              env=env) as process:
            try:
                assert process.stderr is not None
                self.assertTrue(select.select([process.stderr], [], [], 5)[0], 'dnsmasq readiness')
                self.assertIn(b'started', process.stderr.readline())
                positive = probe_plan(plan, '127.0.0.1', approved=True, port=port)
                self.assertEqual('NOERROR', positive['status'])
                self.assertEqual(['192.0.2.1'], positive['answers'])
                self.assertFalse(positive['system_changed'])
                self.assertEqual([], positive['fallback'])
                ipv6 = probe_plan(plan, '127.0.0.1', approved=True, port=port, query_type='AAAA')
                self.assertEqual(['2001:db8::1'], ipv6['answers'])
                negative = probe_plan(plan, '127.0.0.1', approved=True, port=port, name='absent.example.org')
                self.assertEqual('NXDOMAIN', negative['status'])
                self.assertEqual([], negative['answers'])
                down = probe_plan(plan, '127.0.0.2', approved=True, timeout=1, port=port)
                self.assertIn(down['status'], ('UNREACHABLE', 'TIMEOUT'))
                self.assertEqual([], down['answers'])
                self.assertEqual('127.0.0.2', down['resolver'])
                self.assertEqual([], down['fallback'])
            finally:
                process.terminate()
                process.wait(timeout=5)
