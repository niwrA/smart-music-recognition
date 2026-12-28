"""Original geometric ink fixtures, never copied from a published score."""
import math
import unittest
from unittest.mock import patch
from PIL import Image, ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.opening import locate_opening, SymbolEvidence


def fixture(spacing=16, left=45, clef="bass", meter=False, note=True, extra=False,
            dynamic=False):
    s=spacing; y=round(4*s)
    im=Image.new("L",(left+round(33*s),round(12*s)),255)
    d=ImageDraw.Draw(im)
    def xy(x,z): return (round(left+x*s),round(y+z*s))
    def line(points,w=.15): d.line([xy(x,z) for x,z in points],fill=0,width=max(1,round(w*s)),joint="curve")
    def oval(x,z,rx,ry): d.ellipse([xy(x-rx,z-ry),xy(x+rx,z+ry)],fill=0)
    for i in range(5): line([(0,i),(32,i)],.065)
    # Disconnected label / system connector must not shift the staff anchor.
    if left>2*s: line([(-1.3,0),(-1.3,4)],.13)
    if clef=="bass":
        # Curled upper-staff body and separate pair of dots.
        d.arc([xy(.80,.02),xy(2.77,3.10)],start=170,end=425,fill=0,width=max(2,round(.33*s)))
        oval(1.05,.72,.28,.30)
        oval(3.43,.50,.20,.20);oval(3.43,1.50,.20,.20)
        if dynamic: line([(3.2,-1.7),(3.45,-1.1),(3.65,-2.0)],.2)
    if clef=="treble":
        # Broad loop and crossed upright ascender, plus a curved lower tail.
        line([(2.63,-1.8),(2.15,-1.1),(2.48,.3),(2.75,2.2),(2.85,4.7),(2.5,5.4),(1.6,5.2)],.21)
        line([(2.63,-1.8),(3.02,-1),(2.5,.1),(1.1,1.4),(.85,2.5),
              (1.3,3.8),(2.5,4.0),(3.5,3.25),(3.5,2.15),(2.75,1.8),(1.85,2.3),(1.8,3.05)],.25)
        oval(1.45,5.15,.42,.42)
    if meter:
        # Original constructed numeral geometry, not a font/score template.
        for offset in (0,2):
            line([(5.12,offset+.10),(4.59,offset+1.24),(6.12,offset+1.24)],.21)
            line([(5.78,offset+.46),(5.78,offset+1.88)],.30)
            line([(5.43,offset+1.84),(6.10,offset+1.84)],.15)
    if extra:
        # Unsupported printed sign before the first full-sized note.
        line([(5.2,1.1),(5.1,2.8)],.12)
        line([(5.6,.9),(5.5,2.7)],.12)
        line([(4.9,1.65),(5.8,1.4)],.12)
        line([(4.9,2.2),(5.8,1.95)],.12)
    head_x=9.0 if meter or extra else 6.7
    if note:
        theta=-.30
        pts=[]
        for i in range(80):
            a=2*math.pi*i/80;x=.6875*math.cos(a);z=.444*math.sin(a)
            pts.append(xy(head_x+x*math.cos(theta)-z*math.sin(theta),
                          2.5+x*math.sin(theta)+z*math.cos(theta)))
        d.polygon(pts,fill=0)
        line([(head_x+.54,2.5),(head_x+.54,-.6)],.12)
    return im,round(left+head_x*s)


class OpeningTest(unittest.TestCase):
    def locate(self, **kw):
        im,x=fixture(**kw)
        staffs=detect_staffs(im)
        self.assertEqual(len(staffs),1)
        return locate_opening(im,staffs[0]),x

    def test_scale_and_offset(self):
        for s in (12,16,24):
            for left in (35,75):
                with self.subTest(s=s,left=left):
                    o,x=self.locate(spacing=s,left=left)
                    self.assertLessEqual(abs(o.anchor_x-left),1)
                    self.assertEqual(o.clef.kind,"bass-clef")
                    self.assertEqual(o.clef_status,"candidate")
                    self.assertIsNone(o.meter)
                    self.assertEqual(o.key_status,"unresolved")
                    self.assertIsNotNone(o.first_filled_head)
                    self.assertLess(abs(o.first_filled_head.x-x),.35*s)
                    self.assertGreater(o.event_search_from_x,o.anchor_x)
                    self.assertTrue(any(h.stem_supported and h.candidate==o.first_filled_head
                                        for h in o.head_hypotheses))

    def test_treble_and_meter(self):
        o,x=self.locate(clef="treble",meter=True)
        self.assertEqual(o.clef.kind,"treble-clef")
        self.assertEqual(o.meter.kind,"meter-4/4")
        self.assertEqual(o.event_search_from_x,o.meter.box[2])
        self.assertLess(abs(o.first_filled_head.x-x),5)

    def test_nearby_dynamic_not_bass_dots(self):
        o,_=self.locate(dynamic=True)
        self.assertEqual(o.clef.kind,"bass-clef")

    def test_unknown_sign_does_not_become_key_or_meter(self):
        o,x=self.locate(extra=True)
        self.assertIsNone(o.meter)
        self.assertEqual(o.key_status,"unresolved")
        self.assertTrue(o.preceding_ink)
        self.assertEqual(o.event_status,"candidate-with-unresolved-prefix")
        self.assertLess(abs(o.first_filled_head.x-x),5)

    def test_missing_clef_does_not_force_interpretation(self):
        o,_=self.locate(clef=None)
        self.assertIsNone(o.clef)
        self.assertIsNone(o.event_search_from_x)
        self.assertEqual(o.head_hypotheses,())
        self.assertIsNone(o.first_filled_head)
        self.assertEqual(o.event_status,"unresolved-clef")

    def test_competing_clef_hypotheses_do_not_force_interpretation(self):
        im,_=fixture()
        st=detect_staffs(im)[0]
        # Inject conflicting recognizer outputs to verify the decision policy
        # independently of the shape classifier.
        alternatives=(SymbolEvidence("treble-clef",(55,20,90,120),{}),
                      SymbolEvidence("bass-clef",(55,45,90,90),{}))
        with patch("smart_music_recognition.opening._clefs",return_value=alternatives):
            o=locate_opening(im,st)
        self.assertEqual(o.clef_alternatives,alternatives)
        self.assertIsNone(o.clef)
        self.assertIsNone(o.event_search_from_x)
        self.assertEqual(o.event_status,"unresolved-clef")

    def test_missing_note_does_not_force_note(self):
        o,_=self.locate(note=False)
        self.assertIsNotNone(o.clef)
        self.assertIsNone(o.first_filled_head)
        self.assertEqual(o.event_status,"unresolved-no-filled-head")


if __name__=="__main__":
    unittest.main()
