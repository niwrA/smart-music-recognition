"""Original geometric rest and anchored partial-voice controls."""
import unittest
from test_voice_assignment import fixture,recognize,events
from test_voice_model import col,note,rest
from smart_music_recognition.voice_model import decode_voices

QUARTERS=tuple((j,2,False) for j in (0,2,4,6))
PATTERNS={
    "lower-rest":(QUARTERS,((0,2,False),(2,2,True),(4,4,False))),
    "upper-rest":(((0,2,False),(2,2,True),(4,4,False)),QUARTERS),
    "lower-half-rest":(QUARTERS,((0,4,False),(4,4,True))),
    "upper-half-rest":(((0,4,True),(4,4,False)),QUARTERS),
    "late-entry":(QUARTERS,((2,2,False),(4,4,False))),
    "early-exit":(QUARTERS,((0,2,False),(2,2,False))),
    "middle":(QUARTERS,((2,2,False),(4,2,False))),
}
class ParallelRestTests(unittest.TestCase):
    def test_explicit_rests(self):
        for key in ("lower-rest","upper-rest","lower-half-rest","upper-half-rest"):
            with self.subTest(key=key):
                im,t=fixture(patterns=PATTERNS[key]);r=recognize(im)
                self.assertEqual(events(r),sorted(t),r.status)
                self.assertEqual(r.status,"complete-candidate",r.image_issues)
    def test_partial_voice(self):
        for key in ("late-entry","early-exit","middle"):
            with self.subTest(key=key):
                im,t=fixture(patterns=PATTERNS[key]);r=recognize(im)
                self.assertEqual(events(r),sorted(t),r.status)
                self.assertEqual(r.status,"partial-voice-candidate",r.image_issues)
                self.assertTrue(all(e.hypothesis.heads for e in r.decoding.strongest.events))
                expected={"late-entry":[(1,0,2)],"early-exit":[(1,4,8)],
                          "middle":[(1,0,2),(1,6,8)]}[key]
                self.assertEqual([(b.voice,b.start,b.end) for b in r.decoding.unnotated_boundaries],expected)
    def test_entry_without_anchor_is_not_completed(self):
        # The second voice has a later image position but no co-onset
        # primary note, so the exact entry time cannot be established.
        r=decode_voices([col(10,note(4,1,(0,))),col(20,note(2,7,(1,))),
                         col(30,note(4,2,(0,)))],(8,8),partial_voice=1)
        self.assertNotEqual(r.status,"partial-voice-candidate")
    def test_no_invented_internal_gap(self):
        cols=[col(10,note(2,1,(0,)),note(2,7,(1,))),col(20,note(2,2,(0,))),
              col(30,note(2,1,(0,)),note(2,7,(1,))),col(40,note(2,2,(0,)))]
        r=decode_voices(cols,(8,8),partial_voice=1)
        self.assertNotEqual(r.status,"partial-voice-candidate")
    def test_either_voice_can_enter_after_start(self):
        # The primary event may be listed before or after a secondary event.
        for reverse in (False,True):
            notes=(note(2,1,(0,)),note(2,7,(1,)))
            if reverse:notes=notes[::-1]
            r=decode_voices([col(10,note(2,7,(1,))),col(20,*notes),
                col(30,note(4,6,(1,)))],(8,8),partial_voice=0)
            self.assertEqual(r.status,"partial-voice-candidate")
            self.assertEqual([(b.voice,b.start,b.end) for b in r.unnotated_boundaries],[(0,0,2),(0,4,8)])
    def test_explicit_internal_rest(self):
        cols=[col(10,note(2,1,(0,)),note(2,7,(1,))),col(20,note(2,2,(0,)),rest(2,(1,))),
              col(30,note(2,1,(0,)),note(4,7,(1,))),col(40,note(2,2,(0,)))]
        r=decode_voices(cols,(8,8))
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual([e.onset for e in r.strongest.events if e.hypothesis.kind=="rest"],[2])
