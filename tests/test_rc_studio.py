from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import engine
import persona_sources as studio


class StudioRoundTrip(unittest.TestCase):
    def test_save_edit_export_import_visible_in_real_catalog(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            origin, target = root / 'origin', root / 'target'
            studio.studio(origin, 'FALTFUCHS', 'Bio der Figur', 'Eine kleine Stoffgeschichte', 'Papierfuchs falten lernen')
            studio.studio(origin, 'FALTFUCHS', 'Neue Biografie', 'Ein neuer fiktiver Text', 'Bunte Papiersterne falten', replace=True)
            archive = root / 'export.zip'
            studio.export(origin, archive)
            self.assertEqual(['FALTFUCHS'], studio.import_archive(target, archive))
            self.assertIn('FALTFUCHS', engine.catalog_ids(engine.ROOT, target))
            self.assertEqual('Neue Biografie\n', (target / 'custom_personas/FALTFUCHS/bio.md').read_text(encoding='utf-8'))
            with self.assertRaises(FileExistsError):
                studio.import_archive(target, archive)
            self.assertIn('FALTFUCHS', engine.catalog_ids(engine.ROOT, target))

    def test_import_requires_three_valid_documents_before_creating(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            archive = root / 'invalid.zip'
            with ZipFile(archive, 'w') as package:
                package.writestr('personas/FIKTIV/bio.md', 'Nur eine Bio')
            with self.assertRaises(ValueError):
                studio.import_archive(root / 'data', archive)
            self.assertFalse((root / 'data/custom_personas/FIKTIV').exists())
