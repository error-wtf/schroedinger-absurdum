"""Notstopp must be observable at application network boundaries."""

from pathlib import Path
import os
import selectors
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from contextlib import contextmanager
from unittest.mock import patch
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


class NetworkStopTests(unittest.TestCase):
    @contextmanager
    def isolated_profile(self):
        from runtime_control import LocalRuntime
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, {'SCHROEDINGER_DATA_DIR': work}):
            yield LocalRuntime(ROOT, Path(work)), Path(work)

    @unittest.skipUnless(shutil.which('dig') and shutil.which('dnsmasq'), 'real DNS fixture needs dig and dnsmasq')
    def test_confirmed_dns_requests_do_not_reach_local_resolver_when_stopped(self):
        from dns_probe import probe_plan
        from shield_setup import dns_plan
        with self.isolated_profile() as (runtime, data), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
            sock.close()
            cmd = ['dnsmasq', '--no-daemon', '--conf-file=/dev/null', '--no-resolv', '--no-hosts', '--bind-interfaces',
                   '--listen-address=127.0.0.1', f'--port={port}', '--log-queries',
                   '--host-record=ping.lab.test,192.0.2.21']
            plan = dns_plan('linux', 'custom', 'dns', '127.0.0.1')
            def probe():
                return probe_plan(plan, '127.0.0.1', approved=True, port=port, name='ping.lab.test', timeout=1)
            with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.PIPE, env={**os.environ, 'LC_ALL':'C'}) as proc:
                try:
                    assert proc.stderr is not None
                    with selectors.DefaultSelector() as selector:
                        selector.register(proc.stderr, selectors.EVENT_READ)
                        until = time.monotonic() + 5
                        startup = b''
                        while b' cleared cache' not in startup:
                            remaining = until - time.monotonic()
                            if b' started,' in startup and b'no upstream servers' in startup:
                                break
                            self.assertTrue(remaining > 0 and selector.select(remaining), startup)
                            block = os.read(proc.stderr.fileno(), 8192)
                            self.assertTrue(block, startup)
                            startup += block
                    before = probe()
                    self.assertEqual(['192.0.2.21'], before['answers'], before)
                    self.assertFalse((data / 'runtime.sqlite3').exists(), 'reading permission must not create data')
                    runtime.action('kill')
                    with self.assertRaisesRegex(ValueError, 'Notstopp'):
                        probe()
                    runtime.action('reset-kill')
                    self.assertEqual(['192.0.2.21'], probe()['answers'])
                finally:
                    proc.terminate()
                    _, log = proc.communicate(timeout=5)
            self.assertEqual(2, sum(b'query[A] ping.lab.test from ' in line for line in log.splitlines()), log)

    def test_web_and_loopback_clients_reject_before_network_or_partial_state(self):
        from fetch_snapshot import download
        from source_feed import CatalogConnection
        from shield import SOURCES, fetch
        from weekly_worker import call_ollama
        from engine import open_search
        with self.isolated_profile() as (runtime, data):
            runtime.action('kill')
            # Wrong dispatch could not contact a third party even in a failing test.
            loopback = 'https://127.0.0.1:1'
            from dataclasses import replace
            clients = (
                lambda: open_search(loopback),
                lambda: download(loopback, data / 'snapshot.zip', 1000),
                lambda: CatalogConnection(urlsplit(loopback + '/mcp')).send('initialize', {}),
                lambda: fetch(replace(SOURCES['hagezi-light'], url=loopback)),
                lambda: call_ollama('/api/tags', 0.2),
            )
            # A browser handoff may leave the test process; use an interception only for this branch.
            with patch('engine.webbrowser.open', side_effect=AssertionError('unexpected browser handoff')), \
                 patch('engine.shutil.which', return_value=None):
                for client in clients:
                    with self.subTest(client=clients.index(client)), self.assertRaisesRegex(ValueError, 'Notstopp'):
                        client()
            self.assertFalse(list(data.glob('snapshot.zip*')))
            self.assertEqual('killed', runtime.status()['state'])

    def test_corrupt_state_refuses_an_explicit_connection_without_creating_data(self):
        from source_feed import CatalogConnection
        with self.isolated_profile() as (_, data):
            state = data / 'runtime.sqlite3'
            state.write_bytes(b'not a sqlite database')
            connection = CatalogConnection(urlsplit('http://127.0.0.1:1/mcp'))
            with self.assertRaisesRegex(ValueError, 'Netzwerkfreigabe'):
                connection.send('initialize', {})
            self.assertEqual(b'not a sqlite database', state.read_bytes())
