import importlib.util
import unittest

if importlib.util.find_spec('sklearn') is None:
    raise unittest.SkipTest('Benchmark dependencies are optional for the snapshot.')

from benchmark import Event, ProfileTiltOptimizer, fingerprint_score
from observable import POOLS


class TiltControls(unittest.TestCase):
    def setUp(self):
        self.candidate = Event(POOLS['musik'][0], 'musik', 37, True)
        self.history = [
            Event(POOLS['astronomie'][i], 'astronomie', gap)
            for i, gap in enumerate((12, 19, 40, 76))
        ]
        self.optimizer = ProfileTiltOptimizer([self.history, [self.candidate]], {self.candidate.text: 0.1})

    def test_bad_text_is_penalized(self):
        good, terms = self.optimizer.score(self.history, self.candidate)
        self.assertGreater(terms['semantic_naturalness'], 0)
        for text, language in (
            ('der das baum tag oder papier', 'de'),
            (self.candidate.text, 'en'),
            (' '.join([self.candidate.text] * 16), 'de'),
        ):
            with self.subTest(text=text, language=language):
                bad, _ = self.optimizer.score(self.history, Event(text, 'musik', 37, True, language))
                self.assertLess(bad, good)

    def test_repetition_and_implausible_timing(self):
        repeated = [Event(self.candidate.text, 'musik', 37, True, persona='same')] * 6
        _, terms = self.optimizer.score(repeated, self.candidate)
        self.assertEqual(terms['repetition_penalty'], 6)
        self.assertGreater(fingerprint_score(repeated, self.optimizer.reference),
                           fingerprint_score(self.history, self.optimizer.reference))

    def test_rare_topics_have_a_cost(self):
        _, good = self.optimizer.score(self.history, self.candidate)
        _, rare = self.optimizer.score(self.history, Event(self.candidate.text, 'rare', 37, True))
        self.assertGreater(rare['fingerprint_uniqueness_penalty'], good['fingerprint_uniqueness_penalty'])
