from fractions import Fraction as F
import unittest
from smart_music_recognition.predictive import Hypothesis as H, Observation as O, decode_measure, greedy_measure


def note(duration, score, step=4, **kw):
    return H('note', F(duration), score, step, **kw)


def group(i, *hs):
    return O(str(i), i*20+10, hs)


class PredictiveTests(unittest.TestCase):
    def test_backtracks_from_locally_preferred_duration(self):
        obs=[group(0,note(2,.92),note(1,.83)),group(1,note(2,.95),note(1,.65)),group(2,note(1,.96))]
        g=greedy_measure(obs,4)
        self.assertTrue(g.unresolved)
        r=decode_measure(obs,4)
        self.assertEqual(r.best_complete.used,4)
        self.assertEqual([x.hypothesis.duration for x in r.best_complete.events],[1,2,1])
        self.assertEqual(r.best_complete.unresolved,())
    def test_no_invented_rest(self):
        r=decode_measure([group(0,note(1,.99))],4)
        self.assertIsNone(r.best_complete)
        self.assertEqual(r.status,'unresolved')
    def test_weak_evidence_not_forced(self):
        r=decode_measure([group(0,note(1,.98),note(4,.25))],4)
        self.assertIsNone(r.best_complete)
        self.assertEqual(r.strongest.used,1)
    def test_complete_but_weaker_than_incomplete(self):
        r=decode_measure([group(0,note(1,.98),note(4,.60))],4)
        self.assertEqual(r.status,'unresolved')
        self.assertEqual(r.best_complete.used,4)
        self.assertEqual(r.strongest.used,1)
    def test_tied_legal_paths(self):
        r=decode_measure([group(0,note(1,.9),note(2,.9)),group(1,note(2,.9),note(1,.9))],3)
        self.assertEqual(r.status,'ambiguous')
    def test_unexplained_ink(self):
        r=decode_measure([group(0,note(4,.95)),group(1,note(1,.7))],4)
        self.assertEqual(r.status,'candidate-with-unexplained-evidence')
        self.assertEqual(r.best_complete.unresolved,('1',))
    def test_exact_onset_and_accidental_scope(self):
        obs=[group(0,note(F(1,3),.95,accidental='sharp')),group(1,note(F(2,3),.95))]
        r=decode_measure(obs,1)
        self.assertEqual(r.best_complete.events[1].onset,F(1,3))
        self.assertEqual(r.best_complete.events[1].effective_accidental,'sharp')
        r2=decode_measure([group(0,note(1,.95))],1)
        self.assertIsNone(r2.best_complete.events[0].effective_accidental)
    def test_order_and_exclusivity(self):
        with self.assertRaises(ValueError):
            decode_measure([group(1,note(1,.8)),group(0,note(1,.8))],2)
        r=decode_measure([group(0,note(1,.9),note(2,.9))],3)
        self.assertIsNone(r.best_complete)
    def test_truncation_not_certified(self):
        obs=[group(i,note(1,.9),note(1,.8,step=5),note(1,.7,step=6)) for i in range(5)]
        r=decode_measure(obs,5,beam_per_position=2)
        self.assertTrue(r.search_truncated)
        self.assertNotEqual(r.status,'complete-candidate')
