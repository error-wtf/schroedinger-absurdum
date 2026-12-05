"""Gate checks for misleading paths and byte streams containing synthetic secrets."""

import importlib.util
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile


MODULE = Path(__file__).resolve().parents[1] / 'packaging/release_audit.py'
SPEC = importlib.util.spec_from_file_location('release_audit_test_module', MODULE)
assert SPEC is not None and SPEC.loader is not None
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


class ReleaseSecurity(unittest.TestCase):
    def test_noncanonical_path_names_are_rejected(self):
        self.assertTrue(AUDIT.safe_name('core/README.md'))
        for name in ('core//README.md', 'core/./README.md', 'core\\README.md', 'core/../README.md',
                     'core/aux.txt', 'core/Foo. ', 'core/a\n.txt', 'core/.profiles/private.json'):
            with self.subTest(name=name):
                self.assertFalse(AUDIT.safe_name(name))

    def test_release_schema_is_audited_as_a_real_asset(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            staged = root / 'expanded'
            staged.mkdir()
            schema = root / 'PERSONA_SCHEMA.json'
            schema.write_text('{"type":"object","properties":{}}', encoding='utf-8')
            self.assertTrue(AUDIT.expand(schema, staged, root))
            self.assertEqual(schema.read_bytes(), (staged / schema.name).read_bytes())
            schema.write_text('[]', encoding='utf-8')
            self.assertFalse(AUDIT.expand(schema, staged, root))

    def test_nested_zip_and_utf16_synthetic_secret_without_echo(self):
        from io import BytesIO

        synthetic = 'ghp' + '_' + 'AB3cdEF45Gh6iJ7klm8NOP9qrSTuVwX0123456'
        inner = BytesIO()
        with ZipFile(inner, 'w') as archive:
            archive.writestr('metadata.bin', ('Auth: ' + synthetic).encode('utf-16-le'))
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            with ZipFile(root / 'outer.zip', 'w') as archive:
                archive.writestr('payload.zip', inner.getvalue())
            reports = AUDIT.inspect(root)
            self.assertTrue(any(r['rule'] == 'token' and r['path'].endswith('metadata.bin') for r in reports))
            self.assertNotIn(synthetic, str(reports))
