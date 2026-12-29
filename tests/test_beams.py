"""Independent filled-head and beam fixtures."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.beams import beam_group
from smart_music_recognition.measure_reader import read_measure


def fixture(s=16,direction=-1,count=1,connected=True):
    im=Image.new("L",(28*s,16*s),255);d=ImageDraw.Draw(im);top=6*s
    for i in range(5):d.line((2*s,top+i*s,26*s,top+i*s),fill=0,width=max(1,round(.065*s)))
    stems=[]
    for i in range(3):
        x=(7+5*i)*s; y=top+(1.5+i*.5 if direction<0 else 2.5+i*.5)*s
        pts=[]
        for j in range(80):
            a=2*math.pi*j/80;u=.69*math.cos(a);v=.44*math.sin(a)
            pts.append((round(x+s*(u*.955+v*.296)),round(y+s*(-u*.296+v*.955))))
        d.polygon(pts,fill=0)
        sx=round(x-direction*.55*s);tip=round(y+direction*3.1*s);stems.append((sx,tip))
        d.line((sx,round(y),sx,tip),fill=0,width=max(1,round(.1*s)))
    for k in range(count):
        off=round(-direction*k*.65*s)
        a,b=stems[0],stems[-1]
        if connected:d.line((a[0],a[1]+off,b[0],b[1]+off),fill=0,width=max(3,round(.34*s)))
        else:d.line((a[0]+s,a[1]+off,b[0]-s,b[1]+off),fill=0,width=max(3,round(.34*s)))
    return im

class BeamTests(unittest.TestCase):
    def test_uniform_beams_across_directions_and_scales(self):
        for s in (12,16,24):
            for direction in (-1,1):
                for count in (1,2):
                    with self.subTest(s=s,direction=direction,count=count):
                        im=fixture(s,direction,count);st=detect_staffs(im)[0]
                        group=beam_group(im,st,st.left,st.right+1)
                        self.assertIsNotNone(group)
                        self.assertEqual(group.count,count)
                        self.assertEqual(len(group.observations),3)
    def test_disconnected_stroke_is_not_beam(self):
        im=fixture(connected=False);st=detect_staffs(im)[0]
        self.assertIsNone(beam_group(im,st,st.left,st.right+1))
    def test_reader_preserves_group_events(self):
        im=fixture();st=detect_staffs(im)[0]
        r=read_measure(im,st,st.left,st.right+1,3)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual(len(r.observations),3)
        self.assertEqual(r.steps[0].beam.count,1)
