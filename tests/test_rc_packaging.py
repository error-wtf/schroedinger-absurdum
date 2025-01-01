import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from version import VERSION

ROOT = Path(__file__).resolve().parents[1]


class ReleasePackaging(unittest.TestCase):
    def build(self, format_, dst):
        subprocess.run([sys.executable, str(ROOT / 'packaging/build.py'), format_, str(dst)], check=True)
        return next(dst.iterdir())

    @unittest.skipUnless(os.name == 'posix' and shutil.which('true'), 'POSIX executable permissions')
    def test_artifact_collection_keeps_executable_from_private_build(self):
        with tempfile.TemporaryDirectory() as work:
            command = (
                'import sys, pathlib, os, shutil, subprocess; '
                'sys.path.insert(0, sys.argv[1]); from build_all import copy_checked_artifact; '
                'src = pathlib.Path(sys.argv[2]) / "test-executable"; '
                'shutil.copyfile(shutil.which("true"), src); src.chmod(0o755); '
                'os.umask(0o077); dst = src.with_name("test-delivered.AppImage"); '
                'copy_checked_artifact(src, dst); subprocess.run([dst], check=True)'
            )
            subprocess.run([sys.executable, '-B', '-c', command, str(ROOT / 'packaging'), work], check=True)

    @unittest.skipUnless(shutil.which('git'), 'Git clean-room tooling')
    def test_publisher_is_in_clean_git_revision(self):
        with tempfile.TemporaryDirectory() as work:
            repo = self.build('clean', Path(work) / 'staging')
            snapshot = subprocess.check_output(['git', '-C', repo, 'show', 'HEAD:PERSONA_PUBLISHER.pem'])
            self.assertEqual((ROOT / 'PERSONA_PUBLISHER.pem').read_bytes(), snapshot)
            self.assertEqual(b'', subprocess.check_output(['git', '-C', repo, 'status', '--porcelain']))

    def test_zip_repeatable_and_portable_contains_shared_runtime(self):
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            a = self.build('zip', work / 'a')
            b = self.build('zip', work / 'b')
            self.assertEqual(hashlib.sha256(a.read_bytes()).digest(), hashlib.sha256(b.read_bytes()).digest())
            self.assertEqual(f'SCHROEDINGER-ABSURDUM-{VERSION}-Source.zip', a.name)
            port = self.build('portable', work / 'c')
            with ZipFile(port) as z:
                self.assertEqual(48, sum('/personas/' in p and '/templates/' not in p and p.endswith('/queries.md')
                                         for p in z.namelist()))
                self.assertTrue(any(p.endswith('/snapshot_manager.py') for p in z.namelist()))
                self.assertTrue(any(p.endswith('/source_feed.py') for p in z.namelist()))
                self.assertTrue(any(p.endswith('/launchers/installed.cmd') for p in z.namelist()))
                self.assertFalse(any('custom_personas' in p for p in z.namelist()))

    @unittest.skipUnless(shutil.which('dpkg-deb') and sys.platform.startswith('linux'), 'Debian package tooling')
    def test_termux_contains_launcher_and_core(self):
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            deb = self.build('termux', work / 'packages')
            dst = work / 'unpacked'
            subprocess.run(['dpkg-deb', '-x', deb, dst], check=True)
            _, launcher, core = (subprocess.check_output(['dpkg-deb', '-f', deb, 'Package'], text=True),
                                 dst / 'data/data/com.termux/files/usr/bin/schroedinger',
                                 dst / 'data/data/com.termux/files/usr/lib/schroedinger/engine.py')
            self.assertTrue(launcher.is_file())
            self.assertTrue(core.is_file())

    @unittest.skipUnless(shutil.which('dpkg-deb') and sys.platform.startswith('linux'), 'Debian package tooling')
    def test_installed_launcher_keeps_bytecode_out_of_the_payload(self):
        with tempfile.TemporaryDirectory() as work:
            work = Path(work)
            deb = self.build('deb', work / 'packages')
            dst = work / 'unpacked'
            subprocess.run(['dpkg-deb', '-x', deb, dst], check=True)
            env = {**os.environ, 'SCHROEDINGER_DATA_DIR': str(work / 'profile')}
            env.pop('PYTHONDONTWRITEBYTECODE', None)
            env.pop('PYTHONPYCACHEPREFIX', None)
            subprocess.run([dst / 'usr/bin/schroedinger', 'lab', '--users', '40', '--seed', '193'],
                           env=env, stdout=subprocess.DEVNULL, check=True)
            self.assertEqual([], list((dst / 'usr/lib/schroedinger').rglob('*.pyc')))
