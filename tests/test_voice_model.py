"""Original rhythmic grammar fixtures; no protected music."""
import unittest
from fractions import Fraction
from smart_music_recognition.voice_model import *

def col(x,*hs):
    return OnsetColumn(x,tuple(EventObservation(f"{x}-{i}",x,(h,)) for i,h in enumerate(hs)))

def note(d,step,voice=(),staff=1):
    return EventHypothesis(d,(Head(staff,step),),.96,voice)
def rest(d,voice=()):
    return EventHypothesis(d,(),.95,voice)
def chord(d,steps,voice=(),staff=1):
    return EventHypothesis(d,tuple(Head(staff,k) for k in steps),.95,voice)

class VoiceModelTests(unittest.TestCase):
    def test_chord_advances_once(self):
        r=decode_voices([col(10,chord(2,(0,2,4))),col(20,rest(2)),col(30,chord(4,(1,3)))],(8,))
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual(r.strongest.cursors,(8,))
        self.assertEqual([e.onset for e in r.strongest.events],[0,2,4])
        self.assertEqual([len(e.hypothesis.heads) for e in r.strongest.events],[3,0,2])
    def test_parallel_voices_independent_rhythm(self):
        cols=[col(10,chord(4,(1,3),(0,)),note(2,6,(1,))),
              col(20,note(2,7,(1,))),col(30,note(4,2,(0,)),note(2,5,(1,))),
              col(40,rest(2,(1,)))]
        r=decode_voices(cols,(8,8))
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual([(e.voice,e.onset) for e in r.strongest.events],[(0,0),(1,0),(1,2),(0,4),(1,4),(1,6)])
    def test_distinct_columns_cannot_share_onset(self):
        r=decode_voices([col(10,note(4,2,(0,))),col(20,note(4,3,(1,)))],(4,4))
        self.assertIsNone(r.best_complete)
    def test_no_invented_gap_or_rest(self):
        r=decode_voices([col(10,note(4,2,(0,)),note(2,3,(1,)))],(4,4))
        self.assertIsNone(r.best_complete)
        self.assertEqual(r.strongest.cursors,(4,2))
    def test_voice_permutations_preserve_ambiguity(self):
        r=decode_voices([col(10,note(4,2),note(4,6))],(4,4))
        self.assertEqual(r.status,"ambiguous")
        self.assertIsNotNone(r.best_complete)
    def test_fractional_duration_and_backtracking(self):
        o=EventObservation("a",10,(note(2,1,(0,)),EventHypothesis(Fraction(2,3),(Head(1,1),),.90,(0,))))
        r=decode_voices([OnsetColumn(10,(o,)),col(20,note(Fraction(4,3),2,(0,)))],(2,))
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual(r.strongest.events[0].hypothesis.duration,Fraction(2,3))
    def test_extra_ink_cannot_be_clean(self):
        r=decode_voices([col(10,note(2,0)),col(20,note(2,2))],(2,))
        self.assertNotEqual(r.status,"complete-candidate")
        self.assertTrue(r.best_complete.unresolved)
    def test_cross_staff_head_identity_is_retained(self):
        h=EventHypothesis(4,(Head(1,4),Head(2,4,"flat")),.9,(0,))
        r=decode_voices([col(10,h)],(4,))
        self.assertEqual(r.strongest.events[0].hypothesis.heads,h.heads)
    def test_branch_bound_abstains(self):
        r=decode_voices([col(10,note(4,2),note(4,6))],(4,4),max_column_branches=2)
        self.assertTrue(r.search_truncated)
        self.assertNotEqual(r.status,"complete-candidate")
