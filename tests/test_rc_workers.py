from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import engine
import weekly_worker as worker

ROW = {'topic': 'Sternkarte aus Papierresten für die Katze falten',
       'story': 'Eine erfundene Katze faltet eine Sternkarte aus alten Papierresten.'}

class WorkerReleaseTests(unittest.TestCase):
    def test_budget_includes_probe_and_stops_before_generation(self):
        with TemporaryDirectory() as temp:
            now = [0.0]
            def probe(timeout):
                self.assertLessEqual(timeout, 2)
                now[0] = 3.0
                return 'test-digest'
            with patch.object(worker.time, 'monotonic', side_effect=lambda: now[0]):
                result = worker.run(Path(temp), engine.ROOT / 'personas', 1, 2, 20,
                                    lambda *args: self.fail('budget exhausted'), probe)
            self.assertEqual(result['pending_review'], 0)
            self.assertEqual(result['status'], 'budget_exhausted')

    def test_duplicate_content_not_saved_for_second_persona(self):
        with TemporaryDirectory() as temp:
            result = worker.run(Path(temp), engine.ROOT / 'personas', 2, 10, 1,
                                lambda *args: dict(ROW), lambda _: 'test-digest')
            self.assertEqual(result['pending_review'], 1)
            self.assertEqual(result['duplicate_content'], 1)

    def test_invalid_adapter_result_is_not_checkpointed(self):
        with TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                worker.run(Path(temp), engine.ROOT / 'personas', 1, 10, 1,
                           lambda *args: {'topic': 'https://private.invalid', 'story': ROW['story']},
                           lambda _: 'test-digest')
            with closing(sqlite3.connect(Path(temp) / 'proposals.sqlite3')) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM proposals').fetchone()[0], 0)

    def test_export_requires_content_bound_approval(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            result = worker.run(root, engine.ROOT / 'personas', 1, 10, 1,
                                lambda *args: dict(ROW), lambda _: 'test-digest')
            with self.assertRaisesRegex(ValueError, 'review|Review'):
                worker.export(root, engine.ROOT / 'personas', result['edition'], 'test-digest', root / 'unreviewed.zip')
            with closing(sqlite3.connect(root / 'proposals.sqlite3')) as db:
                persona = db.execute('SELECT persona FROM proposals').fetchone()[0]
            worker.review(root, result['edition'], 'test-digest', persona, True,
                          'Hermes-maintainer', 'Schema, Fiction, safety and repetition checked locally.')
            target = root / 'approved.zip'
            worker.export(root, engine.ROOT / 'personas', result['edition'], 'test-digest', target)
            with ZipFile(target) as archive:
                self.assertIn(ROW['topic'], archive.read(f'personas/{persona}/queries.md').decode())
            with closing(sqlite3.connect(root / 'proposals.sqlite3')) as db, db:
                db.execute('UPDATE proposals SET content=?', (json.dumps({**ROW, 'story': 'Eine andere Szene ohne erneute inhaltliche Prüfung.'}),))
            with self.assertRaisesRegex(ValueError, 'review|Review'):
                worker.export(root, engine.ROOT / 'personas', result['edition'], 'test-digest', root / 'changed.zip')

    def test_supervisor_does_not_promote(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            result = worker.run(root, engine.ROOT / 'personas', 1, 10, 1,
                                lambda *args: dict(ROW), lambda _: 'test-digest')
            result = worker.supervise(root)
            self.assertEqual(result['awaiting_review'], 1)
            self.assertFalse(result['automatic_promotion'])

    def test_interrupted_job_keeps_committed_row_and_stable_seed(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            calls = []
            def interrupted(persona, section, seed, timeout, words):
                calls.append((persona, seed))
                if len(calls) == 2:
                    raise TimeoutError('simulated lost worker connection')
                return {**ROW, 'topic': f'Papierstern für die erfundene Figur {persona} falten'}
            with self.assertRaises(TimeoutError):
                worker.run(root, engine.ROOT / 'personas', 2, 10, 1, interrupted, lambda _: 'test-digest')
            def resumed(persona, section, seed, timeout, words):
                self.assertEqual((persona, seed), calls[-1])
                return {**ROW, 'topic': f'Papierstern für die erfundene Figur {persona} falten'}
            result = worker.run(root, engine.ROOT / 'personas', 1, 10, 1, resumed, lambda _: 'test-digest')
            self.assertEqual(result['pending_review'], 2)
            self.assertEqual(result['duplicates_skipped'], 1)
