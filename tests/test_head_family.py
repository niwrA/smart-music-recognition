"""Original geometric family fixtures, separated training and test regions."""
import unittest
import numpy as np
from PIL import Image,ImageDraw
from smart_music_recognition.vision import Candidate, detect_staffs
from smart_music_recognition.head_family import *

def fixture(s=16):
    im=Image.new("L",(66*s,14*s),255);d=ImageDraw.Draw(im);top=4*s
    for i in range(5):d.line((2*s,top+i*s,64*s,top+i*s),fill=0,width=max(1,round(.06*s)))
    def oval(x,y,rx,ry,a,fill):
        t=np.linspace(0,2*np.pi,100)
        u=rx*s*np.cos(t);v=ry*s*np.sin(t)
        d.polygon(list(zip(np.round(x+u*np.cos(a)-v*np.sin(a)).astype(int),np.round(y+u*np.sin(a)+v*np.cos(a)).astype(int))),fill=fill)
    seeds=[];hollow=[]
    for k,(units,step,kind) in enumerate(((7,3,"filled"),(14,5,"filled"),(21,7,"filled"),
                                        (30,3,"open"),(38,4,"open"),(46,5,"whole"),(54,5,"filled"))):
        x=units*s;y=round(top+step*s/2)
        rx,ry,ang=(.91,.45,0.) if kind=="whole" else (.69,.43,-.35)
        oval(x,y,rx,ry,ang,0)
        if kind!="filled":
            if kind=="whole":oval(x,y,.44,.40,.8,255)
            else:oval(x,y,.47,.19,-.5,255)
            for i in range(5):
                ly=top+i*s
                if abs(ly-y)<s/2:d.line((x-round(rx*s),ly,x+round(rx*s),ly),fill=0,width=max(1,round(.06*s)))
        if kind!="whole":
            sx=round(x+.6*s);d.line((sx,y,sx,y-3*s),fill=0,width=max(1,round(.09*s)))
        c=Candidate(x,y,step,1.)
        if k<3:seeds.append(c)
        if kind!="filled":hollow.append((c,kind))
    return im,seeds,hollow

class FamilyTest(unittest.TestCase):
    def test_transfer_separated_regions(self):
        for size in (12,16,24):
            with self.subTest(s=size):
                im,seeds,hollow=fixture(size);st=detect_staffs(im)[0]
                p=fit_filled_family(im,st,seeds,context="A")
                self.assertIsNotNone(p)
                self.assertEqual(p.examples,3)
                found=search_family(im,st,p,context="A",start_x=25*size,end_x=60*size)
                self.assertEqual(len(found),3,[(f.shape.family,f.candidate.x) for f in found])
                for f,(c,kind) in zip(found,hollow):
                    self.assertEqual(f.shape.family,kind)
                    self.assertLessEqual(abs(f.candidate.x-c.x),.3*size)
                    self.assertEqual(f.candidate.staff_step_from_top,c.staff_step_from_top)
    def test_abstain_on_insufficient_independent_examples(self):
        im,seeds,_=fixture();st=detect_staffs(im)[0]
        self.assertIsNone(fit_filled_family(im,st,seeds[:2],context="A"))
        self.assertIsNone(fit_filled_family(im,st,[seeds[0]]*3,context="A"))
    def test_scope_and_review(self):
        im,seeds,hollow=fixture();st=detect_staffs(im)[0];p=fit_filled_family(im,st,seeds,context="A")
        with self.assertRaises(ValueError):search_family(im,st,p,context="B",start_x=400,end_x=900)
        with self.assertRaises(ValueError):calibrate_hollow_examples(im,st,p,[hollow[0][0]],context="A",family="open")
    def test_records_family_evidence_in_document_scope(self):
        from smart_music_recognition.head_reader import family_context, scan_transferred_heads
        from smart_music_recognition.recognition_profile import EngravingScope, RecognitionProfile
        im,seeds,hollow=fixture();st=detect_staffs(im)[0];scope=EngravingScope("fixture","A")
        p=fit_filled_family(im,st,seeds,context=family_context(scope))
        inv=RecognitionProfile(scope)
        found=scan_transferred_heads(im,st,inv,p,scope=scope,page=1,staff_index=1,start_x=400,end_x=960)
        self.assertEqual(len(found),3)
        rows={r["symbol"]:r for r in inv.summary()["symbols"]}
        self.assertEqual(rows["notehead.open"]["distinct_regions"],3)
        self.assertEqual(rows["notehead.whole"]["competing_regions"],1)
        self.assertEqual(rows["notehead.open"]["reviewed_regions"],0)
    def test_first_hollow_example_predicts_later_head(self):
        im,seeds,hollow=fixture();st=detect_staffs(im)[0];p=fit_filled_family(im,st,seeds,context="A")
        cal=calibrate_hollow_examples(im,st,p,[hollow[0][0]],context="A",family="open",reviewed=True)
        self.assertIsNotNone(cal)
        self.assertEqual(cal.status,"provisional")
        self.assertGreater(cal.thickness_min,0)
        self.assertLess(cal.thickness_min,cal.thickness_max)
        found=search_calibrated(im,st,p,cal,context="A",start_x=34*16,end_x=44*16)
        self.assertEqual(len(found),1)
        self.assertLess(abs(found[0].candidate.x-hollow[1][0].x),5)
