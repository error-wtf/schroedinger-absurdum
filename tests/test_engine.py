import unittest, sqlite3, engine
from contextlib import closing
class TestEngine(unittest.TestCase):
 def test_filter(self):
  self.assertTrue(engine.blocked('PＯRN',['porn']))
  self.assertFalse(engine.blocked('Astrophysik',['porn']))
 def test_index_and_rotation(self):
  db=sqlite3.connect(':memory:');self.addCleanup(db.close);engine.index(db,['porn','casino'])
  self.assertEqual(db.execute('select count(distinct persona) from fragments').fetchone()[0],48)
  prev=None
  for _ in range(100):
   x=engine.generate(db,['porn','casino'],prev);self.assertNotEqual(prev,x['persona']);self.assertFalse(engine.blocked(x['query'],['porn','casino']));prev=x['persona']

 def test_anti_manipulation_all_personas(self):
  db=sqlite3.connect(':memory:');self.addCleanup(db.close);engine.index(db,['porn','casino'])
  self.assertEqual(db.execute("select count(distinct persona) from fragments where section='anti_manipulation'").fetchone()[0],43)
  self.assertGreaterEqual(db.execute("select count(*) from fragments where section='anti_manipulation'").fetchone()[0],43*21)
  original_personas = db.execute(
   "select distinct persona from fragments where section='anti_manipulation'"
  )
  for (persona,) in original_personas:
   folder = engine.ROOT / 'personas' / persona
   for name in ('bio.md', 'stories.md'):
    self.assertIn('Gaslighting', (folder / name).read_text(encoding='utf-8'))

 def test_pencil_maker_phrases(self):
  with closing(sqlite3.connect(':memory:')) as db:
   engine.index(db, [])
   db.execute("DELETE FROM fragments WHERE persona != 'BLEISTIFTFABRIKANT'")
   self.assertGreaterEqual(db.execute("SELECT COUNT(*) FROM fragments").fetchone()[0], 5)
   vals = [r[0] for r in db.execute("SELECT value FROM fragments").fetchall()]
   self.assertTrue(any('alternative hanfprodukte' in v for v in vals))
   self.assertTrue(any('zum bleistift' in v for v in vals))
   queries = {engine.generate(db, [])['query'] for _ in range(10)}
   self.assertGreaterEqual(len(queries), 5)


 def test_browser_pool_excludes_persona_content(self):
  from observable import APPROVED
  for _ in range(30):
   self.assertIn(engine.browser_phrase([]), APPROVED)

 def test_rate_limit_survives_new_connection(self):
  import tempfile
  from pathlib import Path
  from unittest.mock import patch
  with tempfile.TemporaryDirectory() as folder:
   path = Path(folder) / 'limit.sqlite3'
   with closing(sqlite3.connect(path)) as db, patch('engine.time.time', return_value=100):
    engine.reserve_external_search(db)
   with closing(sqlite3.connect(path)) as db, patch('engine.time.time', return_value=159):
    with self.assertRaises(SystemExit):
     engine.reserve_external_search(db)
   with closing(sqlite3.connect(path)) as db, patch('engine.time.time', return_value=160):
    engine.reserve_external_search(db)
