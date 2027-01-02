"""Independent original arcs and triplet bracket fixtures."""
import unittest
from fractions import Fraction
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.relations import *
from smart_music_recognition.predictive import Observation,Hypothesis


def fixture(s=16,steps=(2,2,2),arc=False,bracket=False,number=False):
    im=Image.new("L",(26*s,16*s),255);d=ImageDraw.Draw(im);top=6*s
    for k in range(5):d.line((2*s,top+k*s,24*s,top+k*s),fill=0,width=max(1,round(.065*s)))
    anchors=[]
    for i,k in enumerate(steps):
        x=(7+5*i)*s;y=round(top+k*s/2);anchors.append(Anchor(str(i),x,y,k))
        d.ellipse((x-round(.62*s),y-round(.38*s),x+round(.62*s),y+round(.38*s)),fill=0)
        d.line((x+round(.50*s),y,x+round(.50*s),y-round(3*s)),fill=0,width=max(1,round(.1*s)))
    if arc:
        a,b=anchors[0],anchors[1];l=round(a.x+.45*s);r=round(b.x-.45*s)
        pts=[]
        for x in range(l,r+1):
            t=(x-l)/(r-l);y=(1-t)*(a.y+.75*s)+t*(b.y+.75*s)+.75*s*4*t*(1-t)
            pts.append((x,round(y)))
        d.line(pts,fill=0,width=max(1,round(.105*s)))
    if number:
        x=anchors[1].x;y=round(min(q.y for q in anchors)+2.65*s)
        pts=[(-.33,-.52),(-.1,-.60),(.22,-.54),(.31,-.34),(.23,-.12),(-.03,0),
             (.24,.10),(.35,.34),(.25,.54),(-.05,.63),(-.36,.51)]
        d.line([(round(x+a*s),round(y+b*s)) for a,b in pts],fill=0,width=max(1,round(.12*s)),joint="curve")
        if bracket:
            l,r=anchors[0].x,anchors[-1].x
            d.line((l,y-round(.38*s),l,y,x-round(.65*s),y),fill=0,width=max(1,round(.09*s)))
            d.line((x+round(.65*s),y,r,y,r,y-round(.38*s)),fill=0,width=max(1,round(.09*s)))
    return im,tuple(anchors)

class RelationTests(unittest.TestCase):
    def test_equal_step_arc_retains_tie_and_slur(self):
        for s in (12,16,24):
            im,anchors=fixture(s,arc=True);st=detect_staffs(im)[0]
            r=arc_candidates(im,st,anchors)
            self.assertTrue(any(q.start_id=="0" and q.end_id=="1" and q.alternatives==("tie","slur") for q in r),r)
    def test_unequal_step_slur_and_absence(self):
        im,anchors=fixture(steps=(2,3,4),arc=True);st=detect_staffs(im)[0]
        self.assertTrue(any(q.alternatives==("slur",) for q in arc_candidates(im,st,anchors)))
        im,anchors=fixture();st=detect_staffs(im)[0]
        self.assertEqual(arc_candidates(im,st,anchors),())
    def test_triplet_has_bracket_and_changes_duration_exactly(self):
        for s in (12,16,24):
            im,anchors=fixture(s,bracket=True,number=True);st=detect_staffs(im)[0]
            t=triplet_candidate(im,st,anchors);self.assertIsNotNone(t)
            obs=tuple(Observation(a.id,a.x,(Hypothesis("note",Fraction(1),.98,a.step),)) for a in anchors)
            self.assertEqual([o.alternatives[0].duration for o in triplet_observations(obs,t)],[Fraction(2,3)]*3)
    def test_unassociated_digit_not_triplet(self):
        im,a=fixture(number=True);st=detect_staffs(im)[0]
        self.assertIsNone(triplet_candidate(im,st,a))

    def test_measure_reader_preserves_relation_and_triplet(self):
        from smart_music_recognition.measure_reader import read_measure
        for cfg,capacity,expected in ((dict(arc=True),6,"unresolved-image-evidence"),
            (dict(steps=(2,3,4),arc=True),6,"complete-candidate"),
            (dict(bracket=True,number=True),4,"complete-candidate")):
            im,anchors=fixture(**cfg);st=detect_staffs(im)[0]
            r=read_measure(im,st,st.left,st.right+1,capacity)
            self.assertEqual(r.status,expected)
            self.assertEqual(len(r.observations),3)
            if cfg.get("bracket"):
                self.assertIsNotNone(r.steps[0].tuplet)
                self.assertEqual([e.hypothesis.duration for e in r.decoding.best_complete.events],[Fraction(4,3)]*3)
            else:
                self.assertTrue(r.steps[0].arcs)
