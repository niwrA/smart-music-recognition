"""Original mixed cross-staff primary and secondary beam geometry."""
import math
import unittest
from fractions import Fraction
from PIL import Image,ImageDraw
from test_cross_staff import recognize,events

def fixture(s=16,gap=6,pattern=(1,2,1),side=1,reverse=False,slope=0,*,third=False):
    left=3*s;upper=4*s;lower=upper+(4+gap)*s;base=6*s
    # Four groups, each of two sixteenths and an eighth.
    rhythms=(1,Fraction(1,2),Fraction(1,2)) if reverse else (Fraction(1,2),Fraction(1,2),1)
    right=base+46*s;im=Image.new("L",(right+3*s,lower+9*s),255);d=ImageDraw.Draw(im)
    for top in (upper,lower):
        for j in range(5):d.line((left,top+j*s,right,top+j*s),fill=0,width=max(1,round(.065*s)))
    truth=[];onset=Fraction(0)
    for g in range(4):
        stems=[]
        for j,(staff,dur) in enumerate(zip(pattern,rhythms)):
            direction=1 if staff==1 else -1;step=8 if staff==1 else 0
            x=base+(12*g+3.5*j)*s;y=(upper if staff==1 else lower)+step*s/2;t=-.30
            pts=[]
            for i in range(80):
                a=i*2*math.pi/80;u=.69*math.cos(a);v=.44*math.sin(a)
                pts.append((round(x+s*(u*math.cos(t)-v*math.sin(t))),round(y+s*(u*math.sin(t)+v*math.cos(t)))))
            d.polygon(pts,fill=0)
            sx=round(x-direction*.53*s);centre=round(upper+(4+gap/2)*s+slope*(sx-base-(12*g+3.5)*s))
            tip=centre
            if dur==Fraction(1,2) and side==direction:tip+=round(side*(1.3 if third else .65)*s)
            d.line((sx,round(y),sx,tip),fill=0,width=max(1,round(.10*s)))
            stems.append((sx,centre,dur));truth.append((0,onset,dur,staff,step));onset+=dur
        for a,b in zip(stems,stems[1:]):
            d.line((a[0],a[1],b[0],b[1]),fill=0,width=max(3,round(.34*s)))
            if a[2]==b[2]==Fraction(1,2):
                off=round(side*.65*s)
                d.line((a[0],a[1]+off,b[0],b[1]+off),fill=0,width=max(3,round(.34*s)))
                if third:d.line((a[0],a[1]+2*off,b[0],b[1]+2*off),fill=0,width=max(3,round(.34*s)))
    return im,truth

class CrossStaffMixedTests(unittest.TestCase):
    def test_primary_secondary_link(self):
        for side in (-1,1):
            for reverse in (False,True):
                im,t=fixture(side=side,reverse=reverse);r=recognize(im)
                self.assertEqual(events(r),t,r.image_issues)
                self.assertEqual(r.status,"complete-candidate")
                self.assertTrue(all(g.stem_counts==((1,2,2) if reverse else (2,2,1)) for g in r.groups))
    def test_three_beams_not_two(self):
        im,t=fixture(third=True);r=recognize(im)
        self.assertNotEqual(r.status,"complete-candidate")
