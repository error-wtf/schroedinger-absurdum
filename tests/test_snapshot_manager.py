import ctypes.util
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import ed25519_verify
import engine
import snapshot_manager as manager
from snapshot_catalog import OFFICIAL_MCP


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

    @unittest.skipUnless(ctypes.util.find_library('crypto'), 'requires an OpenSSL shared library')
    def test_native_eddsa_rfc8032_with_tamper_control(self):
        # RFC 8032 §7.1, test 1: empty signed message.
        public = bytes.fromhex('d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a')
        signature = bytes.fromhex('e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155'
                                  '5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b')
        library = ctypes.util.find_library('crypto')
        assert library is not None
        self.assertTrue(ed25519_verify.verify_openssl(b'', signature, public, library))
        self.assertFalse(ed25519_verify.verify_openssl(b'x', signature, public, library))
