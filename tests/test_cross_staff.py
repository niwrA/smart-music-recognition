"""Original inward-stem cross-staff beam diagrams."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.cross_staff import read_cross_staff_measure

def fixture(s=16,gap=5,pattern=(1,2,1,2),slope=0,*,broken=False,double=False,extra=False,header=False,varied=False):
    left=3*s;upper=4*s;lower=upper+(4+gap)*s
    base=(13 if header else 6)*s;right=base+34*s
    im=Image.new("L",(right+3*s,lower+9*s),255)
    if header:
        from test_opening import fixture as opening
        for y,clef in ((upper,"treble"),(lower,"bass")):
            prefix,_=opening(s,left,clef=clef,note=False,meter=True)
            im.paste(prefix.crop((0,0,left+8*s,12*s)),(0,y-4*s))
    d=ImageDraw.Draw(im);truth=[];stems=[]
    for top in (upper,lower):
        for j in range(5):d.line((left,top+j*s,right,top+j*s),fill=0,width=max(1,round(.065*s)))
    for i,staff in enumerate(pattern*2):
        step=(8 if staff==1 else 0)+((-1 if staff==1 else 1) if varied and i%3==0 else 0);direction=1 if staff==1 else -1
        x=base+i*4*s;y=(upper if staff==1 else lower)+step*s/2;t=-.30
        pts=[]
        for j in range(80):
            a=j*2*math.pi/80;u=.69*math.cos(a);v=.44*math.sin(a)
            pts.append((round(x+s*(u*math.cos(t)-v*math.sin(t))),round(y+s*(u*math.sin(t)+v*math.cos(t)))))
        d.polygon(pts,fill=0)
        sx=round(x-direction*.53*s);tip=round(upper+(4+gap/2)*s+slope*(sx-base-14*s))
        d.line((sx,round(y),sx,tip),fill=0,width=max(1,round(.1*s)))
        stems.append((sx,tip));truth.append((0,i,1,staff,step))
    for g in (stems[:4],stems[4:]):
        for i,(a,b) in enumerate(zip(g,g[1:])):
            if broken and i==0:continue
            d.line((*a,*b),fill=0,width=max(3,round(.34*s)))
            if double:
                off=round(.67*s);d.line((a[0],a[1]+off,b[0],b[1]+off),fill=0,width=max(3,round(.34*s)))
    if extra:d.rectangle((base+2*s,upper-2*s,base+2*s+round(.5*s),upper-2*s+round(.5*s)),fill=0)
    if header:
        for x in (left,right):d.line((x,upper,x,lower+4*s),fill=0,width=max(1,round(.1*s)))
    return im,truth

def recognize(im):
    u,l=detect_staffs(im);return read_cross_staff_measure(im,u,l,max(u.left,l.left),min(u.right,l.right)+1,8)

def events(r):
    return [(e.voice,e.onset,e.hypothesis.duration,e.hypothesis.heads[0].staff,e.hypothesis.heads[0].step)
            for e in r.decoding.strongest.events] if r.decoding else []

class CrossStaffTests(unittest.TestCase):
    def test_staff_identity_independent_of_voice(self):
        for s in (12,16,24):
            for pattern in ((1,2,1,2),(2,2,1,1)):
                im,t=fixture(s,5,pattern,.03,varied=True);r=recognize(im)
                self.assertEqual(r.status,"complete-candidate",r.image_issues)
                self.assertEqual(events(r),t)
                self.assertEqual(len(r.groups),2)
                self.assertTrue(all({n.staff for n in g.members}=={1,2} for g in r.groups))
    def test_orphan_stem_not_repaired_by_meter(self):
        im,t=fixture(broken=True);r=recognize(im)
        self.assertNotEqual(r.status,"complete-candidate")
        self.assertTrue(r.image_issues)
    def test_secondary_beam_not_misread_as_eighths(self):
        im,t=fixture(double=True);r=recognize(im)
        self.assertNotEqual(r.status,"complete-candidate")
    def test_unrelated_ink_blocks_clean_candidate(self):
        im,t=fixture(extra=True);r=recognize(im)
        self.assertEqual(r.status,"unresolved-image-evidence")
        self.assertEqual(events(r),t)
    def test_same_staff_chain_not_cross_staff(self):
        im,t=fixture(pattern=(1,1,1,1));r=recognize(im)
        self.assertFalse(r.groups)
    def test_wrong_capacity_not_padded(self):
        im,t=fixture();u,l=detect_staffs(im)
        r=read_cross_staff_measure(im,u,l,u.left,u.right+1,10)
        self.assertNotEqual(r.status,"complete-candidate")
    def test_connected_pair_retains_separate_cross_staff_candidate(self):
        from smart_music_recognition.staff_reader import read_grand_staff
        im,t=fixture(12,6,header=True);r=read_grand_staff(im,*detect_staffs(im))
        self.assertEqual(r.status,"unresolved-grand-staff")
        self.assertEqual(len(r.cross_staff_readings),1)
        q=r.cross_staff_readings[0].reading
        self.assertEqual(q.status,"complete-candidate",q.image_issues)
        self.assertEqual(events(q),t)
