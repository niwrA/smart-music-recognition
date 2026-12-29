"""Original independently rasterized heads. No supplied musical content."""
import unittest
from math import cos,sin,pi
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from smart_music_recognition.staff_geometry import StaffGeometry,StaffObservation
from smart_music_recognition.capture_model import calibrate_capture,match_head,render_head
from smart_music_recognition.recognition_profile import EngravingScope,Region


def fixture(seed,spacing=4.5,blur=.65,contrast=205,num=12):
    rng=np.random.default_rng(seed)
    q=16;w,h=270,round(16*spacing)
    top=4.2*spacing;left,right=8,w-9
    # Draw independently at high resolution, then approximate a camera.
    im=Image.new("L",(w*q,h*q),0);d=ImageDraw.Draw(im)
    width=.12*spacing
    def pos(x,y):return (round((x+.5)*q-.5),round((y+.5)*q-.5))
    def ellipse(x,y,rx,ry,angle,fill):
        pts=[]
        for k in range(120):
            a=2*pi*k/120;u=rx*cos(a);v=ry*sin(a)
            pts.append(pos(x+u*cos(angle)-v*sin(angle),y+u*sin(angle)+v*cos(angle)))
        d.polygon(pts,fill=fill)
    labels=[]
    for i in range(num):
        x=103+i*13+rng.uniform(-.39,.39)
        if x+1.5*spacing>=right:break
        step=int(rng.integers(1,8));y=top+.5*step*spacing
        filled=i%2==0
        rx=rng.uniform(.65,.73)*spacing;ry=rng.uniform(.40,.46)*spacing;a=rng.uniform(-.40,-.22)
        ellipse(x,y,rx,ry,a,255)
        if not filled:ellipse(x,y,rng.uniform(.42,.50)*spacing,rng.uniform(.18,.24)*spacing,a-.13,0)
        box=(round(x-1.10*spacing),round(y-.78*spacing),round(x+1.10*spacing)+1,round(y+.78*spacing)+1)
        labels.append((Region(1,1,box),(round(x),round(y)),"filled" if filled else "open"))
    # Separate broad dark calibration mark, unrelated to any test glyph.
    d.rectangle((pos(78,2),pos(89,9)),fill=255)
    for k in range(5):
        d.line((pos(left,top+k*spacing),pos(right,top+k*spacing)),fill=255,width=max(1,round(width*q)))
    im=im.filter(ImageFilter.GaussianBlur(blur*q)).resize((w,h),Image.Resampling.BOX)
    gray=242-contrast*np.asarray(im,dtype=float)/255+rng.normal(0,1.1,(h,w))
    im=Image.fromarray(np.clip(gray,0,255).astype(np.uint8))
    def obs(x):return StaffObservation(x,left,right,top,spacing,0.,tuple(top+k*spacing for k in range(5)),(1.,)*5)
    geo=StaffGeometry((obs(40),obs(200)),left,right)
    scope=EngravingScope("synthetic-original",f"capture-{seed}")
    train=Region(1,1,(14,round(top-spacing),75,round(top+5*spacing)+1))
    ink=Region(1,1,(79,3,89,9))
    return im,geo,scope,train,ink,labels


def compare(seed,spacing,blur):
    im,geo,scope,train,ink,labels=fixture(seed,spacing,blur)
    p=calibrate_capture(im,geo,scope=scope,region=train,ink_region=ink)
    if p is None:raise AssertionError("calibration unresolved")
    out=[]
    for region,c,kind in labels:
        a=match_head(im,geo,p,scope=scope,region=region,center=c,ideal=True)
        b=match_head(im,geo,p,scope=scope,region=region,center=c)
        out.append((kind,a.preferred,b.preferred))
    return p,out


class CaptureModelTests(unittest.TestCase):
    def test_native_sampling_retains_partial_coverage(self):
        im,g,scope,train,ink,labels=fixture(2)
        p=calibrate_capture(im,g,scope=scope,region=train,ink_region=ink)
        self.assertIsNotNone(p)
        from smart_music_recognition.capture_model import _default_shapes
        region,c,_=labels[0]
        a=render_head(g,region.box,c,_default_shapes()[0],p.models[0])
        b=render_head(g,region.box,c,_default_shapes()[0],p.models[0],ideal=True)
        self.assertTrue(((a>0)&(a<1)).any())
        self.assertTrue(np.all((b==0)|(b==1)))

    def test_scope_and_training_separation(self):
        im,g,scope,train,ink,labels=fixture(3)
        p=calibrate_capture(im,g,scope=scope,region=train,ink_region=ink)
        self.assertIsNotNone(p)
        r,c,_=labels[0]
        with self.assertRaises(ValueError):
            match_head(im,g,p,scope=EngravingScope("other","capture"),region=r,center=c)
        with self.assertRaises(ValueError):
            match_head(im,g,p,scope=scope,region=train,center=(35,round(g.source_y(35,4))))

    def test_blank_calibration_abstains(self):
        im,g,scope,train,ink,_=fixture(4)
        self.assertIsNone(calibrate_capture(Image.new("L",im.size,240),g,scope=scope,region=train,ink_region=ink))

    def test_low_resolution_competing_head_evidence(self):
        p,rows=compare(23,4.5,.65)
        self.assertGreaterEqual(p.line_samples,15)
        self.assertGreaterEqual(len(p.models),1)
        correct=sum(y==b for y,a,b in rows)
        wrong=sum(b is not None and b!=y for y,a,b in rows)
        self.assertGreaterEqual(correct,8)
        self.assertLessEqual(wrong,1)

    def test_staff_only_is_not_a_note_and_unanchored_contrast_abstains(self):
        im,g,scope,train,ink,labels=fixture(8)
        p=calibrate_capture(im,g,scope=scope,region=train,ink_region=ink)
        self.assertIsNotNone(p)
        # A bare staff segment outside training and before any head.
        r=Region(1,1,(90,round(g.source_y(96,4))-3,101,round(g.source_y(96,4))+4))
        m=match_head(im,g,p,scope=scope,region=r,center=(95,round(g.source_y(95,4))))
        self.assertIsNone(m.preferred)
        unanchored=calibrate_capture(im,g,scope=scope,region=train)
        self.assertIsNotNone(unanchored)
        r,c,_=labels[0]
        self.assertIsNone(match_head(im,g,unanchored,scope=scope,region=r,center=c).preferred)
