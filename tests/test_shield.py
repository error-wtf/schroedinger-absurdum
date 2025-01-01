"""Offline controls exercise the real compiler, priority rules and file transactions."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = b'# Foreign comment\r\n127.0.0.1 localhost\r\n192.0.2.10 Keep.Lab.Test\r\n# no trailing newline'


def run_cli(*args, input=None):
    return subprocess.run([sys.executable, '-B', str(ROOT / 'shield.py'), *map(str, args)],
                          input=input, capture_output=True, timeout=20, check=False)


class CompilerTests(unittest.TestCase):
    def test_real_compiler_uses_only_exact_hosts_and_records_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'a.hosts').write_text(
                '0.0.0.0 TrAcK.lab.test. Keep.lab.test\n'
                '203.0.113.99 injected.lab.test\n127.0.0.1 localhost\n'
                ':: track.lab.test update.microsoft.com crl3.digicert.com\n', encoding='utf-8')
            (path / 'b.txt').write_text(
                'track.lab.test\nmedia.bücher.test\ntracker.faß.test\n*.*.invalid\n'
                '127.1\nhttps://blocked.test/path\na.home.arpa\n', encoding='utf-8')
            (path / 'allow.txt').write_text('KEEP.lab.test.\n', encoding='utf-8')
            snapshot = path / 'snapshot.json'
            args = ('compile', '--profile', 'custom', '--local', path / 'a.hosts',
                    '--local', path / 'b.txt', '--allow', path / 'allow.txt', '--output', snapshot)
            proc = run_cli(*args)
            self.assertEqual(proc.returncode, 0, proc.stderr.decode())
            result = json.loads(snapshot.read_bytes())
            self.assertEqual(set(result['domains']), {'track.lab.test', 'media.xn--bcher-kva.test'})
            self.assertEqual(len(result['domains']['track.lab.test']), 2)
            self.assertEqual(result['allow'], ['keep.lab.test'])
            self.assertEqual(result['sources'][0]['sha256'], hashlib.sha256((path / 'a.hosts').read_bytes()).hexdigest())
            candidate = path / 'candidate.json'
            proc2 = run_cli(*args[:-1], candidate, '--previous', snapshot)
            self.assertEqual(proc2.returncode, 0, proc2.stderr.decode())
            self.assertEqual(json.loads(proc2.stdout)['diff'], {'added': [], 'removed': []})
            self.assertEqual(json.loads(candidate.read_bytes())['version'], result['version'])

    def test_partial_disk_write_never_publishes_candidate(self):
        if sys.platform != 'linux':
            self.skipTest('requires process-local Linux file-size limits')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'candidate.json'
            code = ('import resource,signal,sys; from pathlib import Path; import shield; '
                    'signal.signal(signal.SIGXFSZ, signal.SIG_IGN); '
                    'resource.setrlimit(resource.RLIMIT_FSIZE,(16,16)); '
                    'shield.write_candidate(Path(sys.argv[1]), {"payload":"x"*4096})')
            proc = subprocess.run([sys.executable, '-B', '-c', code, str(path)], cwd=ROOT, timeout=15,
                                  capture_output=True, check=False)
            self.assertIn(b'[Errno 27]', proc.stderr)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(path.exists(), 'partially written candidate became visible')

    def test_browser_filters_and_invalid_allowlist_fail_without_creating_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            entries = Path(tmp) / 'feed.txt'
            output = Path(tmp) / 'candidate.json'
            entries.write_text('[Adblock Plus 2.0]\n||example.test^$third-party\n@@||other.test^\n', encoding='utf-8')
            proc = run_cli('compile', '--profile', 'custom', '--local', entries, '--output', output)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(output.exists())
            entries.write_text('track.lab.test\n', encoding='utf-8')
            bad = Path(tmp) / 'bad.txt'
            bad.write_text('https://not.a.domain/path\n', encoding='utf-8')
            proc = run_cli('compile', '--profile', 'custom', '--local', entries, '--allow', bad, '--output', output)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(output.exists())


class LinuxHostsTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'linux', 'Linux file transaction')
    def test_approval_is_bound_to_current_bytes_and_rollback_preserves_foreign_edits(self):
        from shield_hosts import commit, plan
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            hosts, backups = path / 'hosts', path / 'backup'
            hosts.write_bytes(BASE)
            hosts.chmod(0o640)
            original_stat = hosts.stat()
            domains = ('keep.lab.test', 'track.lab.test')
            p = plan(hosts.read_bytes(), domains, 'custom')
            self.assertEqual(p['shadowed'], ['keep.lab.test'])
            self.assertEqual(p['added'], ['track.lab.test'])
            with self.assertRaisesRegex(ValueError, 'approval'):
                commit(hosts, backups, domains, 'custom', 'wrong')
            self.assertEqual(hosts.read_bytes(), BASE)
            self.assertFalse(backups.exists())
            changed = b'# Foreign editor\r\n' + BASE
            hosts.write_bytes(changed)
            with self.assertRaisesRegex(ValueError, 'approval'):
                commit(hosts, backups, domains, 'custom', p['approval'])
            self.assertEqual(hosts.read_bytes(), changed)
            p = plan(changed, domains, 'custom')
            applied = commit(hosts, backups, domains, 'custom', p['approval'])
            self.assertEqual(Path(applied['backup']).read_bytes(), changed)
            self.assertEqual(Path(applied['backup']).stat().st_mode & 0o777, 0o600)
            self.assertTrue(hosts.read_bytes().startswith(changed))
            self.assertEqual(hosts.stat().st_mode & 0o777, 0o640)
            self.assertEqual((hosts.stat().st_uid, hosts.stat().st_gid), (original_stat.st_uid, original_stat.st_gid))
            first = plan(hosts.read_bytes(), None, None)
            self.assertEqual(first['content'], changed)
            addition = b'198.51.100.10 foreign.lab.test\r\n'
            hosts.write_bytes(hosts.read_bytes() + addition)
            undo = plan(hosts.read_bytes(), None, None)
            commit(hosts, backups, None, None, undo['approval'])
            self.assertEqual(hosts.read_bytes(), changed + b'\r\n' + addition)

    @unittest.skipUnless(sys.platform == 'linux', 'Linux file transaction')
    def test_malformed_markers_symlink_and_tampered_managed_area_fail_closed(self):
        from shield_hosts import BEGIN, commit, plan
        with self.assertRaises(ValueError):
            plan(BASE + b'\n' + BEGIN + b'\n', ('safe.lab.test',), 'standard')
        p = plan(BASE, ('safe.lab.test',), 'standard')
        with self.assertRaises(ValueError):
            plan(p['content'].replace(b'0.0.0.0 safe', b'203.0.113.1 safe'), None, None)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            target, link = path / 'real', path / 'hosts'
            target.write_bytes(BASE)
            link.symlink_to(target)
            with self.assertRaises(OSError):
                commit(link, path / 'backup', ('safe.lab.test',), 'standard', p['approval'])
            self.assertEqual(target.read_bytes(), BASE)


if __name__ == '__main__':
    unittest.main()
