"""Original isolated unisons with distinct directional beam/stem durations."""
import unittest
from fractions import Fraction
from test_parallel_beams import fixture,recognize,events

class SharedBeamTests(unittest.TestCase):
    def test_one_beamed_and_one_quarter_voice(self):
        for reverse in (False,True):
            im,t=fixture(mode="quarter",reverse=reverse,shared_at=2)
            r=recognize(im)
            self.assertEqual(events(r),sorted(t),r.status)
            self.assertEqual(r.status,"complete-candidate",r.image_issues)
            shared=[e for e in r.visual_events if isinstance(e.evidence,tuple) and e.evidence[0]=="shared-head"]
            self.assertEqual(len(shared),2)
            self.assertEqual({e.observation.alternatives[0].duration for e in shared},{1,2})
            self.assertEqual(sum(bool(e.observation.beam_group) for e in shared),1)
    def test_two_independent_beams_share_head(self):
        im,t=fixture(mode="both",shared_at=2);r=recognize(im)
        self.assertEqual(events(r),sorted(t),r.status)
        self.assertEqual(r.status,"complete-candidate",r.image_issues)
        shared=[e for e in r.visual_events if isinstance(e.evidence,tuple) and e.evidence[0]=="shared-head"]
        self.assertEqual(len(shared),2)
        self.assertEqual(len({e.observation.beam_group for e in shared}),2)
    def test_shared_head_independent_secondary_beam_duration(self):
        for mode,other in (("mixed-quarter",2),("mixed-both",1)):
            for reverse in (False,True):
                with self.subTest(mode=mode,reverse=reverse):
                    im,t=fixture(12,mode=mode,reverse=reverse,shared_at=2)
                    r=recognize(im)
                    self.assertEqual(events(r),sorted(t),r.status)
                    self.assertEqual(r.status,"complete-candidate",r.image_issues)
                    shared=[e for e in r.visual_events if isinstance(e.evidence,tuple) and e.evidence[0]=="shared-head"]
                    self.assertEqual(len(shared),2)
                    self.assertEqual({e.observation.alternatives[0].duration for e in shared},{Fraction(1,2),other})
                    self.assertEqual(len({e.observation.id for e in shared}),2)
    def test_broken_shared_beam_is_not_clean(self):
        im,t=fixture(mode="quarter",shared_at=0,broken=True);r=recognize(im)
        self.assertNotEqual(r.status,"complete-candidate")
