import errno
import subprocess
import sys
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import engine
import persona_sources
import snapshot_updates as updates
import snapshot_verify


class SnapshotLifecycle(unittest.TestCase):
    def setUp(self):
        from cryptography.hazmat.primitives import serialization as s
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = self.root / '.snapshots'
        self.secret, self.public = (self.root / name for name in ('dev.key', 'dev.pub'))
        key = Ed25519PrivateKey.generate()
        self.secret.write_bytes(key.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()))
        self.public.write_bytes(key.public_key().public_bytes(s.Encoding.PEM, s.PublicFormat.SubjectPublicKeyInfo))
        self.first = self.package('0.8.1')

    def package(self, version, base=None):
        p = self.root / (version + '.zip')
        manifest, signature = p.with_suffix('.json'), p.with_suffix('.sig')
        with ZipFile(p, 'w') as archive:
            if base:
                href = 'personas/BASS/bio.md'
                archive.writestr(href, (updates.ROOT / href).read_bytes() + b'\nFiktive Notiz.\n')
            else:
                for folder in sorted((updates.ROOT / 'personas').iterdir()):
                    for entry in snapshot_verify.CAP:
                        file = folder / entry
                        archive.write(file, file.relative_to(updates.ROOT).as_posix())
        kwargs = {'base_manifest': base[1], 'base_signature': base[2]} if base else {}
        updates.sign(p, manifest, signature, self.secret, version, **kwargs)
        return p, manifest, signature

    def test_signed_delta_checks_base_and_preserves_layered_index(self):
        persona_sources.studio(self.root, 'EIGENE_TEST', 'Fiktive Bio', 'Fiktive Story', 'Bunte Papiersterne falten')
        a = updates.activate(*self.first, self.public, self.store)
        self.assertIn('EIGENE_TEST', engine.catalog_ids(engine.ROOT, self.root, snapshot=updates.active_snapshot(self.store)))
        delta = self.package('0.8.2', self.first)
        b = updates.activate(*delta, self.public, self.store)
        self.assertEqual('0.8.2', b['version'])
        self.assertIn('Fiktive Notiz.', (updates.active_snapshot(self.store) / 'personas/BASS/bio.md').read_text(encoding='utf-8'))
        self.assertIn('EIGENE_TEST', engine.catalog_ids(engine.ROOT, self.root, snapshot=updates.active_snapshot(self.store)))
        self.assertEqual(b['active'], updates.activate(*delta, self.public, self.store)['active'])
        with self.assertRaisesRegex(ValueError, 'base|version'):
            updates.activate(*self.package('0.8.3', self.first), self.public, self.store)
        self.assertEqual(a['active'], updates.rollback(self.store)['active'])
        self.assertIn('EIGENE_TEST', engine.catalog_ids(engine.ROOT, self.root, snapshot=updates.active_snapshot(self.store)))

    def test_enospc_at_publication_leaves_active_and_can_retry(self):
        a = updates.activate(*self.first, self.public, self.store)
        delta = self.package('0.8.2', self.first)
        with patch.object(Path, 'rename', side_effect=OSError(errno.ENOSPC, 'injected at publish')):
            with self.assertRaises(OSError) as exc:
                updates.activate(*delta, self.public, self.store)
            self.assertEqual(errno.ENOSPC, exc.exception.errno)
        self.assertEqual(a['active'], updates.active_snapshot(self.store).name)
        self.assertEqual('0.8.2', updates.activate(*delta, self.public, self.store)['version'])

    def cli(self, package):
        return [sys.executable, str(updates.ROOT / 'snapshot_updates.py'), '--store', str(self.store),
                'activate', *map(str, package), '--key', str(self.public)]

    def test_two_real_starts_commit_one_activation(self):
        updates.activate(*self.first, self.public, self.store)
        delta = self.package('0.8.2', self.first)
        args = self.cli(delta)
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as a,              subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as b:
            import json
            results = []
            for run in (a, b):
                out, err = run.communicate(timeout=25)
                self.assertEqual(0, run.returncode, err)
                results.append(json.loads(out))
        self.assertEqual(results[0]['active'], results[1]['active'])
        self.assertEqual([False, True], sorted(r['changed'] for r in results))

    def test_writer_interruption_before_publish_recovers_last_snapshot(self):
        before = updates.activate(*self.first, self.public, self.store)
        delta = self.package('0.8.2', self.first)
        code = """
import os
import sys
import snapshot_updates as updates
from pathlib import Path
def stop(_):
    os._exit(73)
updates.sync_tree = stop
updates.activate(*map(Path, sys.argv[1:]))
"""
        ctl = subprocess.run([sys.executable, '-c', code, *map(str, delta), str(self.public), str(self.store)],
                             cwd=updates.ROOT, timeout=25)
        self.assertEqual(73, ctl.returncode)
        self.assertEqual(before['active'], updates.active_snapshot(self.store).name)
        self.assertEqual('0.8.2', updates.activate(*delta, self.public, self.store)['version'])
        self.assertEqual(before['active'], updates.rollback(self.store)['active'])

    def test_tampered_base_is_not_used_for_delta(self):
        a = updates.activate(*self.first, self.public, self.store)
        delta = self.package('0.8.2', self.first)
        p = updates.active_snapshot(self.store) / 'personas/CAT/bio.md'
        old = p.read_bytes()
        p.write_bytes(bytes([old[0] ^ 1]) + old[1:])
        with self.assertRaisesRegex(ValueError, 'base|checksum|hash'):
            updates.activate(*delta, self.public, self.store)
        self.assertEqual(a['active'], updates.active_snapshot(self.store).name)
