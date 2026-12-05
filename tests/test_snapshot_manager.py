import base64
import ctypes.util
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import ed25519_verify
import engine
import snapshot_manager as manager
from snapshot_catalog import OFFICIAL_MCP


# RFC 8032 §7.1, test 1: empty signed message.
RFC_PUBLIC = bytes.fromhex('d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a')
RFC_SIGNATURE = bytes.fromhex('e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155'
                              '5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b')


class SnapshotManagerTest(unittest.TestCase):
    def test_isolated_layers_preserve_user_data_and_rollback(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertFalse(manager.sources(root)[0]['enabled'])
            self.assertEqual(OFFICIAL_MCP, manager.sources(root)[0]['location'])
            first = manager.import_local(root, engine.ROOT / 'templates', 'test-one')
            second = manager.import_local(root, engine.ROOT / 'templates', 'test-two')
            self.assertEqual((), manager.active_layers(root))
            self.assertEqual([first['id']], manager.activate(root, first['id'])['active'])
            self.assertEqual([second['id'], first['id']], manager.activate(root, second['id'], 'merge')['active'])
            self.assertIn('BEISPIEL', engine.catalog_ids(engine.ROOT, root))
            self.assertTrue(manager.set_network_offline(root, True))
            self.assertIn('BEISPIEL', engine.catalog_ids(engine.ROOT, root))
            with self.assertRaisesRegex(ValueError, 'Offline-Modus'):
                manager.connect(root, manager.OFFICIAL)
            self.assertEqual([first['id']], manager.rollback(root)['active'])
            self.assertEqual(1, manager.backup(root, root / 'backup.zip')['libraries'])

    def test_invalid_archive_cannot_install_or_change_selection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bad = root / 'bad.zip'
            with ZipFile(bad, 'x') as out:
                out.writestr('personas/UNSAFE/bio.md', 'Incomplete library')
            with self.assertRaisesRegex(ValueError, 'three Markdown'):
                manager.import_local(root, bad, 'one')
            self.assertEqual([], manager.installed(root))
            self.assertEqual((), manager.active_layers(root))

    def test_publisher_verifier_accepts_rfc8032_and_rejects_tampering(self):
        pem = (b'-----BEGIN PUBLIC KEY-----\n' + base64.b64encode(ed25519_verify.SPKI + RFC_PUBLIC)
               + b'\n-----END PUBLIC KEY-----\n')
        self.assertEqual(hashlib.sha256(RFC_PUBLIC).hexdigest(), ed25519_verify.verify(b'', RFC_SIGNATURE, pem))
        with self.assertRaisesRegex(ValueError, 'does not match'):
            ed25519_verify.verify(b'x', RFC_SIGNATURE, pem)

    @unittest.skipUnless(sys.platform == 'linux', 'the native provider probe uses Linux OpenSSL')
    def test_native_eddsa_rfc8032_with_tamper_control(self):
        # macOS can abort when a process dlopens its system libcrypto stub.
        # The portable test exercises the real desktop backend on all platforms.
        library = ctypes.util.find_library('crypto')
        if not library:
            self.skipTest('requires an OpenSSL shared library')
        self.assertTrue(ed25519_verify.verify_openssl(b'', RFC_SIGNATURE, RFC_PUBLIC, library))
        self.assertFalse(ed25519_verify.verify_openssl(b'x', RFC_SIGNATURE, RFC_PUBLIC, library))
