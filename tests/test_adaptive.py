"""Synthetic printed shapes vary from the generic template."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import Candidate,detect_staffs,filled_head_candidates
from smart_music_recognition.adaptive import learn_head_profile,adaptive_head_candidates


def fixture(rx=.52,ry=.40,spacing=16):
    s=spacing;left=2*s;y0=4*s; image=Image.new('L',(36*s,13*s),255);d=ImageDraw.Draw(image)
    for i in range(5):d.line((left,y0+i*s,34*s,y0+i*s),fill=0,width=max(1,round(.06*s)))
    centers=[]
    for i,(x,step) in enumerate(((6,5),(12,7),(18,3),(24,5))):
        x=round((x+1)*s);y=round(y0+step*s/2);centers.append((x,y,step));pts=[]
        for k in range(80):
            a=2*math.pi*k/80;xx=rx*math.cos(a);yy=ry*math.sin(a);t=-.25
            pts.append((round(x+s*(xx*math.cos(t)-yy*math.sin(t))),round(y+s*(xx*math.sin(t)+yy*math.cos(t)))))
        d.polygon(pts,fill=0);sx=round(x+.52*s)
        d.line((sx,y,sx,round(y-3*s)),fill=0,width=max(1,round(.11*s)))
    # Unattached shape, similar in footprint but lacks a stem.
    x=30*s;y=round(y0+2.5*s);d.ellipse((x-round(rx*s),y-round(ry*s),x+round(rx*s),y+round(ry*s)),fill=0)
    return image,centers


class AdaptiveTest(unittest.TestCase):
    def test_seed_gate(self):
        im,ct=fixture();staff=detect_staffs(im)[0];seed=Candidate(*ct[0],.95)
        self.assertIsNone(learn_head_profile(im,staff,seed))
        self.assertIsNone(learn_head_profile(im,staff,Candidate(30*16,round(6.5*16),5,.95),trusted=True))
    def test_reuse_geometry(self):
        for s in (12,16,24):
            with self.subTest(s=s):
                im,ct=fixture(spacing=s);st=detect_staffs(im)[0]
                p=learn_head_profile(im,st,Candidate(*ct[0],.95),trusted=True)
                self.assertIsNotNone(p)
                candidates=adaptive_head_candidates(im,st,p,start_x=ct[0][0]+2*s)
                self.assertEqual(len(candidates),3)
                self.assertTrue(all(abs(h.x-x)<=.35*s and h.staff_step_from_top==step for h,(x,y,step) in zip(candidates,ct[1:])))
