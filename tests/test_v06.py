import unittest, tempfile, zipfile
from pathlib import Path
import privacy_lab, snapshot_verify, engine
class TestV06(unittest.TestCase):
    def test_lab(self):
        a=privacy_lab.run(42,100);self.assertEqual(a,privacy_lab.run(42,100));self.assertEqual(a['external_requests'],0);self.assertEqual(a['results']['0']['mean_observed_events'],0)
    def test_posterior(self):
        m=privacy_lab.train_nb(privacy_lab.population(1,100,10));self.assertAlmostEqual(sum(privacy_lab.posterior(m,[1,2])),1)
    def test_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('personas/TEST/bio.md','test')
            self.assertFalse(snapshot_verify.verify(p)['activated'])
            with zipfile.ZipFile(p,'w') as z:z.writestr('../bad','bad')
            with self.assertRaises(ValueError):snapshot_verify.verify(p)
    def test_format_filter(self):self.assertTrue(engine.blocked('po\u200brn',['porn']))
