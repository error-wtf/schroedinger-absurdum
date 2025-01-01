import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from data_rights import render

ROOT = Path(__file__).resolve().parents[1]


class DataRights(unittest.TestCase):
    def test_notice_distinguishes_recipients_from_upstream_controller(self):
        text = render('empfaenger-mitteilung')
        self.assertTrue(text.startswith('An [Verantwortlicher / Datenschutzkontakt]'))
        self.assertIn('Art. 19 Satz 2', text)
        self.assertIn('unverhältnismäßigem Aufwand', text)
        self.assertIn('durchgeführte Maßnahme', text)

    def test_cli_complaint_is_local_draft_addressed_to_regulator(self):
        with tempfile.TemporaryDirectory() as work:
            argv = [sys.executable, '-X', 'utf8', '-B', str(ROOT / 'data_rights.py')]
            env = {**os.environ, 'SCHROEDINGER_DATA_DIR': work}
            good = subprocess.run([*argv, 'beschwerde'], capture_output=True, check=True,
                                  cwd=work, env=env, encoding='utf-8', timeout=10)
            self.assertTrue(good.stdout.startswith('An [zuständige Datenschutzaufsichtsbehörde]'))
            self.assertIn('Art. 77 DSGVO', good.stdout)
            self.assertIn('[Rückkanal]', good.stdout)
            self.assertNotIn('Kontoreferenz', good.stdout)
            refused = subprocess.run([*argv, 'send'], capture_output=True, cwd=work,
                                     env=env, encoding='utf-8', timeout=10)
            self.assertEqual(2, refused.returncode)
            self.assertEqual('', refused.stdout)
            self.assertEqual([], list(Path(work).iterdir()))

    def test_restriction_names_a_condition_and_a_later_notice(self):
        text = render('einschraenkung')
        self.assertIn('Art. 18 Abs. 1', text)
        self.assertIn('bestrittene Richtigkeit', text)
        self.assertIn('bevor Sie sie aufheben', text)
