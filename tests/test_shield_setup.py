"""DNS plans are offline, portable, and never selectable by a vendor default."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlunsplit

ROOT = Path(__file__).resolve().parents[1]


class SetupTests(unittest.TestCase):
    def test_installer_keep_is_default_and_never_uses_public_servers(self):
        proc = subprocess.run([sys.executable, '-B', str(ROOT / 'install_check.py'), '--dns-setup'],
                              capture_output=True, timeout=15, check=True)
        plan = json.loads(proc.stdout)
        self.assertEqual(plan['choice'], 'keep')
        self.assertEqual(plan['servers'], [])
        self.assertFalse(plan['fallback'])
        self.assertFalse(plan['system_changed'])
        self.assertIn('custom', plan['choices'])

    def test_redirected_dns_plan_is_utf8_on_a_legacy_code_page(self):
        proc = subprocess.run([sys.executable, '-B', str(ROOT / 'install_check.py'), '--dns-setup'],
                              capture_output=True, timeout=15, check=True,
                              env={**os.environ, 'PYTHONIOENCODING': 'cp1252'})
        try:
            plan = json.loads(proc.stdout)
        except UnicodeDecodeError as exc:
            self.fail(f'DNS setup must emit UTF-8 to a pipe: {exc}')
        self.assertEqual('Bestehenden DNS unverändert beibehalten', plan['choices']['keep'])
        self.assertFalse(plan['network_contacted'])
        self.assertFalse(plan['system_changed'])

    def test_custom_validated_on_every_platform_no_silent_fallback(self):
        from shield_setup import dns_plan
        for platform in ('linux', 'windows', 'macos', 'android'):
            with self.subTest(platform=platform):
                plan = dns_plan(platform, 'custom', 'dns', '192.0.2.14', '2001:0db8::14')
                self.assertEqual(plan['servers'], ['192.0.2.14', '2001:db8::14'])
                self.assertEqual(plan['fallback'], [])
                self.assertFalse(plan['system_changed'])
                self.assertEqual(dns_plan(platform, 'custom', 'dot', endpoint='dns.home.arpa')['endpoint'], 'dns.home.arpa')
                self.assertEqual(dns_plan(platform, 'custom', 'doh', endpoint='https://[2001:db8::14]:443/dns-query')['endpoint'],
                                 'https://[2001:db8::14]:443/dns-query')
        self.assertIn('extern', dns_plan('android', 'custom', 'doh', endpoint='https://dns.example.test/dns-query')['adapter'])

    def test_public_family_is_opt_in_and_cannot_borrow_the_default_resolver(self):
        from dns_probe import probe_target
        from shield_setup import PUBLIC_IPS, FAMILY_IPS, dns_plan

        for platform in ('linux', 'windows', 'macos', 'android'):
            with self.subTest(platform=platform):
                self.assertEqual(dns_plan(platform)['choice'], 'keep')
                self.assertEqual(dns_plan(platform, 'adguard-public', 'dot')['servers'], list(PUBLIC_IPS))
                plan = dns_plan(platform, 'adguard-family', 'doh')
                self.assertEqual(plan['servers'], list(FAMILY_IPS))
                self.assertEqual(plan['endpoint'], 'https://family.adguard-dns.com/dns-query')
                self.assertEqual([], plan['fallback'])
                self.assertFalse(plan['system_changed'])
                self.assertEqual((FAMILY_IPS[0], 'doh', plan['endpoint'], 443), probe_target(plan, FAMILY_IPS[0]))
                with self.assertRaises(ValueError):
                    probe_target(plan, PUBLIC_IPS[0])
                with self.assertRaises(ValueError):
                    probe_target({**plan, 'endpoint': 'https://dns.adguard-dns.com/dns-query'}, FAMILY_IPS[0])

    def test_broken_protocol_and_ambiguous_request_fail_closed(self):
        from shield_setup import dns_plan
        # Construct a synthetic userinfo value at runtime. Shipped test sources
        # should contain neither real nor credential-shaped URL literals.
        userinfo_candidate = urlunsplit(('https', 'fixture:fixture@dns.test', '/dns-query', '', ''))
        for url in ('http://dns.test/dns-query', userinfo_candidate,
                    'https://dns.test/dns-query#fragment', 'https://dns.test:0/dns-query', 'https://dns.test'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                dns_plan('linux', 'custom', 'doh', endpoint=url)
        with self.assertRaises(ValueError):
            dns_plan('linux', 'keep', primary='192.0.2.11')
        with self.assertRaises(ValueError):
            dns_plan('linux', 'custom', 'dot', endpoint='192.0.2.11')

    def test_discovery_only_recommends_evidence_local_and_never_labels_unknown_as_tracker(self):
        from shield import compile_snapshot
        from shield_discovery import analyze

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'feed.txt'
            path.write_text('seen.test\n', encoding='utf-8')
            snapshot = compile_snapshot('custom', 'linux', local=[path])
            data = b'domain\tcount\nSEEN.test.\t2\nfresh.test\t3\nfresh.test\t7\nupdate.microsoft.com\t4\n'
            observed = analyze(data, snapshot)
            self.assertEqual(observed['observed_domains'], 3)
            self.assertEqual(observed['unknown_domains'], 1)
            self.assertEqual(observed['proposals'], [])
            self.assertEqual(observed['domains']['fresh.test'], {'count': 10, 'classification': 'unknown', 'sources': []})
            self.assertEqual(observed['domains']['seen.test']['classification'], 'list-match-not-proof')
            self.assertIsNone(observed['blocked_connections'])
            with self.assertRaises(ValueError):
                analyze(b'domain\tcount\nhttps://mail.test/private\t4\n', snapshot)
            with self.assertRaises(ValueError):
                analyze(b'domain\tcount\tuser\nseen.test\t2\tprivate\n', snapshot)
