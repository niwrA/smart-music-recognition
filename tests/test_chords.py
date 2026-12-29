"""Independent original shared-stem chord and non-chord geometry."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.chords import chord_candidates

def fixture(s=16,steps=(2,4,6),direction=-1,*,opposing=False,disconnected=False,flag=False):
    im=Image.new("L",(22*s,16*s),255);d=ImageDraw.Draw(im);top=6*s;x=9*s
    for i in range(5):d.line((2*s,top+i*s,20*s,top+i*s),fill=0,width=max(1,round(.065*s)))
    ys=[round(top+k*s/2) for k in steps]
    for y in ys:
        pts=[]
        for i in range(80):
            a=2*math.pi*i/80;u=.69*math.cos(a);v=.44*math.sin(a)
            pts.append((round(x+s*(u*.955+v*.296)),round(y+s*(-u*.296+v*.955))))
        d.polygon(pts,fill=0)
    px=round(x-direction*.53*s)
    near=min(ys) if direction<0 else max(ys)
    far=max(ys) if direction<0 else min(ys)
    tip=round(near+direction*3.1*s)
    if opposing:
        for i,y in enumerate(ys):
            q=-1 if i%2==0 else 1;xx=round(x-q*.53*s)
            d.line((xx,y,xx,round(y+q*3.1*s)),fill=0,width=max(1,round(.10*s)))
    else:
        d.line((px,near if disconnected else far,px,tip),fill=0,width=max(1,round(.10*s)))
    if flag:
        d.line((px,tip,px+round(.9*s),tip-direction*s,px+round(.9*s),tip-direction*round(1.7*s)),fill=0,width=max(2,round(.22*s)))
    return im

def recognize(im):
    st=detect_staffs(im)[0];return chord_candidates(im,st,st.left,st.right+1)

class ChordTests(unittest.TestCase):
    def test_shared_stem_two_or_three_heads_both_directions(self):
        for s in (12,16,24):
            for direction in (-1,1):
                for steps in ((2,4),(2,4,6),(1,5,7)):
                    with self.subTest(s=s,direction=direction,steps=steps):
                        r=recognize(fixture(s,steps,direction))
                        self.assertEqual(len(r),1,r)
                        self.assertEqual(r[0].steps,steps)
                        self.assertEqual(r[0].direction,direction)
                        self.assertEqual(r[0].duration,2)
    def test_opposing_stems_not_reduced_to_chord(self):
        self.assertEqual(recognize(fixture(steps=(2,6),opposing=True)),())
    def test_disconnected_head_not_assigned(self):
        self.assertEqual(recognize(fixture(disconnected=True)),())
    def test_flagged_chord_abstains(self):
        self.assertEqual(recognize(fixture(flag=True)),())
    def test_single_note_not_chord(self):
        self.assertEqual(recognize(fixture(steps=(4,))),())

    def test_staff_retains_chord_evidence_without_flattening(self):
        from test_staff_reader import exercise
        from smart_music_recognition.staff_reader import read_staff
        s=12
        im,_,_=exercise(3,s,measures=2)
        source=fixture(s,(2,4,6),-1)
        im.paste(source.crop((7*s,2*s,11*s,14*s)),(11*s,0))
        st=detect_staffs(im)[0];r=read_staff(im,st)
        self.assertEqual(r.status,"unresolved-staff")
        self.assertTrue(any(c.steps==(2,4,6) for m in r.measures for c in m.chords))
