import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import engine
import weekly_worker as worker


class TestModelMaintenance(unittest.TestCase):
    def test_checkpoint_resumes(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            # Resume must save distinct proposals; identical content is now rejected
            # across personas, so a constant mock is no longer a valid checkpoint fixture.
            adapter = Mock(side_effect=lambda persona, *args: {
                'topic': f'Neues Faltbuch für {persona} aus einem alten Kalender bauen',
                'story': f'Die Figur {persona} faltet aus dem Kalender ein winziges Buch.'})
            for _ in range(2):
                result = worker.run(root, engine.ROOT / 'personas', 1, 10, 1, adapter, lambda _: 'fake-local')
            self.assertEqual(result['pending_review'], 2)
            self.assertEqual(adapter.call_count, 2)
            self.assertNotEqual(adapter.call_args_list[0].args[0], adapter.call_args_list[1].args[0])
            self.assertFalse(result['externally_published'])

    def test_remote_backing_rejected(self):
        remote = [{'models': [{'name': worker.MODEL, 'digest': 'example'}]}, {'remote_model': 'cloud'}]
        with patch.object(worker, 'call_ollama', side_effect=remote):
            with self.assertRaisesRegex(ValueError, 'Remote-backed'):
                worker.verify_model(1)

    def test_active_job_lock_is_exclusive(self):
        with TemporaryDirectory() as folder:
            from contextlib import closing
            with closing(sqlite3.connect(Path(folder) / 'job.sqlite3')) as connection:
                connection.execute('BEGIN IMMEDIATE')
                with self.assertRaises(sqlite3.OperationalError):
                    worker.run(Path(folder), engine.ROOT / 'personas', 1, 10, 1)
