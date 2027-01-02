"""Original beamed chord fixtures; compare complete head identity sets."""
import unittest
from test_parallel_beams import fixture,recognize
from smart_music_recognition.chords import shared_stem_chords
from smart_music_recognition.vision import detect_staffs

def events(r):
    return sorted((e.voice,e.onset,e.hypothesis.duration,tuple(sorted(h.step for h in e.hypothesis.heads)))
                  for e in r.decoding.strongest.events) if r.decoding else []

class BeamedChordTests(unittest.TestCase):
    def test_chord_geometry_without_duration(self):
        im,t=fixture(chord_mode="all");st=detect_staffs(im)[0]
        cs,bad=shared_stem_chords(im,st,st.left,st.right+1)
        self.assertEqual(len(cs),8)
        self.assertFalse(bad)
    def test_beamed_chords_with_other_voice(self):
        for reverse in (False,True):
            im,t=fixture(chord_mode="all",reverse=reverse);r=recognize(im)
            self.assertEqual(events(r),sorted(t),r.status)
            self.assertEqual(r.status,"complete-candidate",r.image_issues)
    def test_low_resolution_mixed_chord_beams(self):
        for reverse in (False,True):
            im,t=fixture(12,mode="mixed",reverse=reverse,chord_mode="all");r=recognize(im)
            self.assertEqual(events(r),sorted(t),r.status)
            self.assertEqual(r.status,"complete-candidate",r.image_issues)
    def test_simultaneous_chords(self):
        im,t=fixture(mode="both",chord_mode="both");r=recognize(im)
        self.assertEqual(events(r),sorted(t),r.status)
        self.assertEqual(r.status,"complete-candidate",r.image_issues)
    def test_shared_head_independent_stems(self):
        from test_voice_assignment import fixture as voice_fixture,recognize as voice_recognize
        quarters=tuple((j,2,False) for j in (0,2,4,6))
        for scale in (12,16,24):
            im,t=voice_fixture(scale,patterns=(quarters,quarters),shared_at=2)
            r=voice_recognize(im)
            self.assertEqual(events(r),sorted((v,o,d,(k,)) for v,o,d,k in t),r.status)
            self.assertEqual(r.status,"complete-candidate",r.image_issues)
            shared=[e for e in r.visual_events if isinstance(e.evidence,tuple) and e.evidence[0]=="shared-head"]
            self.assertEqual(len(shared),2)
    def test_broken_chord_beam_not_clean(self):
        im,t=fixture(chord_mode="all",broken=True);r=recognize(im)
        self.assertNotEqual(r.status,"complete-candidate")
