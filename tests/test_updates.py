import importlib.util
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import snapshot_updates as updates
import snapshot_verify


@unittest.skipUnless(importlib.util.find_spec('cryptography'), 'optional signature dependency')
class TestSignedUpdates(unittest.TestCase):
    def test_bad_signature_and_changed_zip_keep_previous_active(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        with tempfile.TemporaryDirectory() as working:
            root = Path(working)
            archive, manifest, signature = [root / name for name in ('data.zip', 'manifest.json', 'signature')]
            private_path, public_path, store = [root / name for name in ('private.pem', 'public.pem', 'store')]
            private = Ed25519PrivateKey.generate()
            private_path.write_bytes(private.private_bytes(serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            public_path.write_bytes(private.public_key().public_bytes(serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo))
            with ZipFile(archive, 'w') as package:
                for folder in (updates.ROOT / 'personas').iterdir():
                    for filename in snapshot_verify.CAP:
                        path = folder / filename
                        package.write(path, path.relative_to(updates.ROOT).as_posix())
            updates.sign(archive, manifest, signature, private_path, '0.8.1')
            first = updates.activate(archive, manifest, signature, public_path, store)
            self.assertEqual(updates.active_snapshot(store).name, first['active'])
            again = updates.activate(archive, manifest, signature, public_path, store)
            self.assertEqual(first['active'], again['active'])
            self.assertFalse(again['changed'])
            manifest, signature = root / 'second.json', root / 'second.sig'
            updates.sign(archive, manifest, signature, private_path, '0.8.2')
            second = updates.activate(archive, manifest, signature, public_path, store)
            self.assertNotEqual(first['active'], second['active'])
            original = signature.read_bytes()
            signature.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            with self.assertRaisesRegex(ValueError, 'trusted key'):
                updates.activate(archive, manifest, signature, public_path, store)
            self.assertEqual(updates.active_snapshot(store).name, second['active'])
            signature.write_bytes(original)
            with ZipFile(archive, 'a') as package:
                package.writestr('personas/TAMPER/bio.md', 'changed')
            with self.assertRaises(ValueError):
                updates.activate(archive, manifest, signature, public_path, store)
            self.assertEqual(updates.rollback(store)['active'], first['active'])
