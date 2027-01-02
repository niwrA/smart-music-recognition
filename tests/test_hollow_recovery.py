"""Original independently drawn fixtures for preserving hollow evidence."""
import unittest
from PIL import ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.measure_reader import read_measure
from test_measure_reader import mixed
from test_beams import fixture as beam_fixture
from test_hollow_heads import fixture as head_fixture

def read(im,capacity):
    st=detect_staffs(im)[0]
    return read_measure(im,st,st.left,st.right+1,capacity)

class HollowRecoveryTests(unittest.TestCase):
    def test_isolated_ring_with_unexplained_expression(self):
        for s in (12,16,24):
            im=mixed(("half-note",),s)
            d=ImageDraw.Draw(im)
            d.line((6*s,11*s,10*s,round(10.7*s)),fill=0,width=max(1,round(.08*s)))
            r=read(im,4)
            self.assertEqual(len(r.observations),1)
            self.assertEqual(r.decoding.strongest.used,4)
            self.assertEqual(r.status,"unresolved-image-evidence")
            self.assertTrue(any(q.residual_pixels and q.issue for q in r.steps))

    def test_beam_plus_independent_hollow_in_same_projection(self):
        s=16
        im=beam_fixture(s)
        source=head_fixture(s)[0]
        # Independent ring fixture placed beyond the beam.
        patch=source.crop((5*s,0,9*s,12*s))
        im.paste(patch,(20*s,2*s))
        d=ImageDraw.Draw(im)
        for k in range(5):d.line((2*s,(6+k)*s,26*s,(6+k)*s),fill=0)
        # Unknown stroke brings the distinct events into one ink window.
        d.line((17*s,12*s,22*s,12*s),fill=0,width=2)
        r=read(im,7)
        self.assertEqual([o.alternatives[0].duration for o in r.observations],[1,1,1,4])
        self.assertEqual(r.decoding.strongest.used,7)
        self.assertTrue(any(q.beam and any(e.family=="hollow" for e in q.evidence) for q in r.steps))
        self.assertEqual(r.status,"unresolved-image-evidence")
    def test_unknown_stroke_alone_cannot_invent_missing_hollow(self):
        s=16;im=beam_fixture(s)
        ImageDraw.Draw(im).line((17*s,12*s,22*s,12*s),fill=0,width=2)
        r=read(im,7)
        self.assertEqual(len(r.observations),3)
        self.assertIsNone(r.decoding.best_complete)
        self.assertEqual(r.status,"unresolved-image-evidence")

    def test_independent_stem_support_recovers_weak_ring(self):
        import math
        from PIL import Image
        from smart_music_recognition.hollow_heads import hollow_head_candidates
        s=24;top=5*s;x=7*s;y=top+2*s
        im=Image.new("L",(15*s,14*s),255);d=ImageDraw.Draw(im)
        angle=-.25
        def ellipse(a,b,fill):
            pts=[]
            for i in range(80):
                t=i*2*math.pi/80
                pts.append((round(x+s*(a*math.cos(t)*math.cos(angle)-b*math.sin(t)*math.sin(angle))),
                            round(y+s*(a*math.cos(t)*math.sin(angle)+b*math.sin(t)*math.cos(angle)))))
            d.polygon(pts,fill=fill)
        ellipse(.65,.39,0);ellipse(.65*.76,.39*.71,255)
        for k in range(5):d.line((2*s,top+k*s,13*s,top+k*s),fill=0,width=2)
        d.line((x-round(.5*s),y,x-round(.5*s),y+3*s),fill=0,width=2)
        st=detect_staffs(im)[0];hs=hollow_head_candidates(im,st,st.left,st.right+1)
        self.assertEqual(len(hs),1)
        self.assertTrue(hs[0].stem_supported)
        self.assertLess((hs[0].ring_coverage+hs[0].minimum_arc_coverage)/2,.55)
        r=read_measure(im,st,st.left,st.right+1,4)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual(r.decoding.strongest.used,4)
