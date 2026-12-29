"""Independent filled-head and beam fixtures."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.beams import beam_group
from smart_music_recognition.measure_reader import read_measure


def fixture(s=16,direction=-1,count=1,connected=True,secondary=None):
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
    if secondary:
        off=round(-direction*.65*s)
        for i,kind in enumerate(secondary):
            a,b=stems[i:i+2]
            if kind=="link":l,r=0.,1.
            elif kind=="left":l,r=0.,.24
            elif kind=="right":l,r=.76,1.
            else:continue
            d.line((round(a[0]+l*(b[0]-a[0])),round(a[1]+off+l*(b[1]-a[1])),
                    round(a[0]+r*(b[0]-a[0])),round(a[1]+off+r*(b[1]-a[1]))),
                   fill=0,width=max(3,round(.34*s)))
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
    def test_three_beams_abstain(self):
        for scale in (12,16,24):
            im=fixture(scale,count=3);st=detect_staffs(im)[0]
            self.assertIsNone(beam_group(im,st,st.left,st.right+1))
    def test_disconnected_stroke_is_not_beam(self):
        im=fixture(connected=False);st=detect_staffs(im)[0]
        self.assertIsNone(beam_group(im,st,st.left,st.right+1))
    def test_reader_preserves_group_events(self):
        im=fixture();st=detect_staffs(im)[0]
        r=read_measure(im,st,st.left,st.right+1,3)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual(len(r.observations),3)
        self.assertEqual(r.steps[0].beam.count,1)


    def test_mixed_and_partial_beams(self):
        for s in (12,16,24):
            for direction in (-1,1):
                for links,expected in ((("link","none"),(2,2,1)),
                                       (("left","none"),(2,1,1)),
                                       (("none","right"),(1,1,2))):
                    with self.subTest(s=s,direction=direction,links=links):
                        im=fixture(s,direction,secondary=links);st=detect_staffs(im)[0]
                        group=beam_group(im,st,st.left,st.right+1)
                        self.assertIsNotNone(group)
                        self.assertEqual(group.stem_counts,expected)
                        self.assertEqual(tuple(h.alternatives[0].duration for h in group.observations),
                                         tuple(1/n for n in expected))

    def test_mixed_reader_durations(self):
        im=fixture(secondary=("link","none"));st=detect_staffs(im)[0]
        r=read_measure(im,st,st.left,st.right+1,2)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual([o.alternatives[0].duration for o in r.observations],[.5,.5,1.])
