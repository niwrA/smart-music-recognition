"""Original cross-staff rhythm with an independently stemmed outer voice."""
import math
import unittest
from PIL import ImageDraw
from test_cross_staff import fixture as eighth,recognize,events
from test_cross_staff_mixed import fixture as mixed

def fixture(s=16,gap=6,staff=2,duration=2,offset=0,mode="eighth",*,missing=False,extra=False,header=False):
    im,t=(eighth(s,gap,header=header) if mode=="eighth" else mixed(s,gap))
    d=ImageDraw.Draw(im);top=(4 if staff==1 else 8+gap)*s
    direction=-1 if staff==1 else 1
    for onset in range(0,8,duration):
        if missing and onset==4:continue
        x=round(((13 if header else 6)+(4 if mode=="eighth" else 6)*onset+offset)*s)
        step=1 if staff==1 else 7;y=top+step*s/2;t0=-.30
        def oval(rx,ry,fill):
            pts=[]
            for j in range(80):
                a=j*2*math.pi/80;u=rx*math.cos(a);v=ry*math.sin(a)
                pts.append((round(x+s*(u*math.cos(t0)-v*math.sin(t0))),round(y+s*(u*math.sin(t0)+v*math.cos(t0)))))
            d.polygon(pts,fill=fill)
        oval(.69,.44,0)
        if duration==4:oval(.38,.25,255)
        sx=round(x-direction*.53*s);d.line((sx,round(y),sx,round(y+direction*3.1*s)),fill=0,width=max(1,round(.1*s)))
        t.append((1,onset,duration,staff,step))
    if extra:d.rectangle((round(9*s),s,round(9.5*s),round(1.5*s)),fill=0)
    return im,sorted(t)

class AccompanimentTests(unittest.TestCase):
    def test_exact_independent_cursors(self):
        for staff in (1,2):
            for duration in (2,4):
                im,t=fixture(staff=staff,duration=duration);r=recognize(im)
                self.assertEqual(r.status,"complete-candidate",r.image_issues)
                self.assertEqual(sorted(events(r)),t)
                self.assertEqual(r.decoding.strongest.cursors,(8,8))
    def test_missing_accompaniment_not_padded(self):
        im,t=fixture(missing=True);r=recognize(im)
        self.assertNotEqual(r.status,"complete-candidate")
    def test_extra_ink_does_not_disappear(self):
        im,t=fixture(extra=True);r=recognize(im)
        self.assertNotEqual(r.status,"complete-candidate")
    def test_paired_staff_integration(self):
        from smart_music_recognition.staff_reader import read_grand_staff
        from smart_music_recognition.vision import detect_staffs
        im,t=fixture(12,staff=2,header=True);r=read_grand_staff(im,*detect_staffs(im))
        self.assertEqual(len(r.cross_staff_readings),1)
        q=r.cross_staff_readings[0].reading
        self.assertEqual(q.status,"complete-candidate",q.image_issues)
        self.assertEqual(sorted(events(q)),t)
    def test_mixed_beams_with_displaced_accompaniment(self):
        for staff in (1,2):
            im,t=fixture(12,staff=staff,duration=4,offset=.35,mode="mixed");r=recognize(im)
            self.assertEqual(r.status,"complete-candidate",r.image_issues)
            self.assertEqual(sorted(events(r)),t)
