"""Original independently drawn marks in isolated note contexts."""
from fractions import Fraction
import unittest
from PIL import ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.measure_reader import read_measure
from test_measure_reader import mixed


def marked(kind,s=16):
    im=mixed(("quarter-note",),s);d=ImageDraw.Draw(im);x=6*s;y=round(8.5*s)
    def line(points,w):
        d.line([(round(x+a*s),round(y+b*s)) for a,b in points],fill=0,width=max(1,round(w*s)),joint="curve")
    def dot(dx,dy):
        d.ellipse((round(x+(dx-.16)*s),round(y+(dy-.16)*s),round(x+(dx+.16)*s),round(y+(dy+.16)*s)),fill=0)
    if kind=="staccato":dot(0,1.3)
    if kind=="augmentation":dot(1.25,0)
    if kind=="tenuto":line([(-.51,1.25),(.51,1.25)],.16)
    if kind=="accent":line([(-.57,1.1),(.56,1.42),(-.57,1.7)],.105)
    if kind=="sharp":
        for dx in (-1.6,-1.15):line([(dx,-1.05),(dx,.98)],.11)
        for dy in (-.34,.34):line([(-1.86,dy+.13),(-.89,dy-.13)],.19)
    if kind=="natural":
        line([(-1.62,-1.17),(-1.62,.57)],.12)
        line([(-1.14,-.58),(-1.14,1.17)],.12)
        for dy in (-.43,.34):line([(-1.62,dy+.13),(-1.14,dy-.13)],.18)
    if kind=="flat":
        line([(-1.55,-1.43),(-1.55,.63)],.105)
        line([(-1.55,.12),(-1.32,-.20),(-1.04,-.24),(-.88,-.03),(-.96,.24),(-1.21,.47),(-1.55,.69)],.15)
    return im

class MarkTests(unittest.TestCase):
    def read(self,kind,s=16):
        im=marked(kind,s);st=detect_staffs(im)[0]
        return read_measure(im,st,st.left,st.right+1,3 if kind=="augmentation" else 2)
    def test_articulation_candidates(self):
        for kind in ("staccato","tenuto","accent"):
            for s in (12,16,24):
                with self.subTest(kind=kind,s=s):
                    r=self.read(kind,s)
                    self.assertEqual(r.status,"complete-candidate")
                    self.assertEqual(r.decoding.best_complete.events[0].hypothesis.articulations,(kind,))
    def test_dotted_duration(self):
        for s in (12,16,24):
            r=self.read("augmentation",s)
            self.assertEqual(r.status,"complete-candidate")
            h=r.decoding.best_complete.events[0].hypothesis
            self.assertEqual(h.duration,Fraction(3))
            self.assertEqual(h.augmentation_dots,1)
    def test_accidental_candidates(self):
        for kind in ("sharp","natural","flat"):
            for s in (12,16,24):
                with self.subTest(kind=kind,s=s):
                    r=self.read(kind,s)
                    self.assertEqual(r.status,"complete-candidate")
                    self.assertEqual(r.decoding.best_complete.events[0].effective_accidental,kind)

    def test_flat_competing_hollow_lobe_remains_in_trace(self):
        r=self.read("flat",24)
        self.assertTrue(r.steps[0].competing_events)
        self.assertEqual(r.steps[0].competing_events[0].family,"hollow")
        self.assertEqual(r.decoding.best_complete.events[0].effective_accidental,"flat")


    def test_wrong_position_dot_does_not_change_rhythm(self):
        im=mixed(("quarter-note",));d=ImageDraw.Draw(im)
        d.ellipse((6*16+20-3,10*16-3,6*16+20+3,10*16+3),fill=0)
        st=detect_staffs(im)[0];r=read_measure(im,st,st.left,st.right+1,2)
        self.assertEqual(r.status,"unresolved-image-evidence")
        self.assertTrue(all(h.augmentation_dots==0 for o in r.observations for h in o.alternatives))

    def test_multiple_articulations_share_event(self):
        im=marked("tenuto");d=ImageDraw.Draw(im);s=16;x=6*s;y=round(8.5*s)
        d.ellipse((x-2,y+round(1.95*s)-2,x+2,y+round(1.95*s)+2),fill=0)
        st=detect_staffs(im)[0];r=read_measure(im,st,st.left,st.right+1,2)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual(r.decoding.best_complete.events[0].hypothesis.articulations,("staccato","tenuto"))

    def test_tall_heavy_sharp_variant(self):
        for s in (12,16,24):
            im=mixed(("quarter-note",),s);d=ImageDraw.Draw(im);x=round(4.6*s);y=round(8.5*s)
            def line(pts,w):
                d.line([(round(x+a*s),round(y+b*s)) for a,b in pts],fill=0,
                       width=max(1,round(w*s)),joint="curve")
            line([(-.24,-1.23),(-.24,1.39)],.11)
            line([(.24,-1.37),(.24,1.23)],.11)
            for cy in (-.48,.48):line([(-.52,cy+.18),(.52,cy-.18)],.31)
            st=detect_staffs(im)[0];r=read_measure(im,st,st.left,st.right+1,2)
            self.assertEqual(r.status,"complete-candidate",r)
            self.assertEqual(r.decoding.best_complete.events[0].effective_accidental,"sharp")
            self.assertTrue(any(m.model.startswith("engraved") for q in r.steps for m in q.marks if m.symbol=="accidental.sharp"))
