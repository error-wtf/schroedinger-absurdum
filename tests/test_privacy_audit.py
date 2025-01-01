import unittest, privacy_audit as p
class TestAudit(unittest.TestCase):
 def test_entropy(self):
  self.assertAlmostEqual(p.entropy([1,1]),1)
  self.assertEqual(p.entropy([0,0]),0)
 def test_mi(self):
  self.assertAlmostEqual(p.mutual_information([(0,0),(1,1)]),1)
  self.assertAlmostEqual(p.mutual_information([(0,0),(0,1),(1,0),(1,1)]),0)
 def test_reproducibility(self):
  a=p.experiment(42,100);self.assertEqual(a,p.experiment(42,100));self.assertEqual(a['external_requests'],0)
  self.assertLess(a['results']['MINIMIZATION']['mean_observed_events'],a['results']['CONTROL']['mean_observed_events'])
