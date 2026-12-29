"""Original filled-head seconds with a continuous shared stem."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.chords import shared_stem_chords,chord_candidates

def fixture(s=16,steps=(3,4),direction=-1,*,opposing=False,disconnected=False,flag=False):
    im=Image.new("L",(22*s,16*s),255);d=ImageDraw.Draw(im);top=6*s;sx=9*s
    for i in range(5):d.line((2*s,top+i*s,20*s,top+i*s),fill=0,width=max(1,round(.065*s)))
    order=sorted(steps,reverse=direction<0)
    prior=None;side=1;centres=[]
    for k in order:
        side=-side if prior is not None and abs(k-prior)==1 else 1
        x=round(sx+direction*side*.53*s);y=round(top+k*s/2)
        pts=[]
        for i in range(80):
            a=2*math.pi*i/80;u=.69*math.cos(a);v=.44*math.sin(a)
            pts.append((round(x+s*(u*.955+v*.296)),round(y+s*(-u*.296+v*.955))))
        d.polygon(pts,fill=0);centres.append((x,y,side));prior=k
    far=centres[0][1];near=centres[-1][1];tip=round(near+direction*3.1*s)
    if opposing:
        for x,y,side in centres:
            q=direction*side;xx=round(x-q*.53*s)
            d.line((xx,y,xx,round(y+q*3.1*s)),fill=0,width=max(1,round(.1*s)))
    else:
        d.line((sx,near if disconnected else far,sx,tip),fill=0,width=max(1,round(.1*s)))
    if flag:
        d.line((sx,tip,sx+round(.9*s),tip-direction*s,sx+round(.9*s),tip-direction*round(1.7*s)),fill=0,width=max(2,round(.22*s)))
    return im

def recognize(im):
    st=detect_staffs(im)[0];return shared_stem_chords(im,st,st.left,st.right+1)

class DisplacedSecondTests(unittest.TestCase):
    def test_isolated_seconds_and_alternating_triples(self):
        for s in (12,16,24):
            for direction in (-1,1):
                for steps in ((3,4),(2,3),(2,3,5),(2,3,4)):
                    with self.subTest(s=s,direction=direction,steps=steps):
                        im=fixture(s,steps,direction);st=detect_staffs(im)[0]
                        cs,bad=shared_stem_chords(im,st,st.left,st.right+1)
                        self.assertEqual(len(cs),1,(cs,bad))
                        self.assertFalse(bad)
                        self.assertEqual(cs[0].as_chord(2).steps,steps)
                        self.assertEqual(cs[0].stem.direction,direction)
                        self.assertEqual(len(chord_candidates(im,st,st.left,st.right+1)),1)
                        self.assertEqual(chord_candidates(im,st,st.left,st.right+1)[0].steps,steps)
    def test_staff_reader_recovers_isolated_second(self):
        from test_staff_reader import exercise
        from smart_music_recognition.staff_reader import read_staff
        s=12;im,_,_=exercise(3,s,measures=2)
        source=fixture(s,(2,3),-1)
        im.paste(source.crop((7*s,2*s,11*s,14*s)),(11*s,0))
        m=read_staff(im,detect_staffs(im)[0]).measures[0]
        self.assertEqual(m.chord_reading.status,"complete-candidate")
        es=m.chord_reading.decoding.strongest.events
        self.assertEqual(tuple(sorted(h.step for h in es[0].hypothesis.heads)),(2,3))
        self.assertEqual([e.onset for e in es],[0,2,4,6])
        self.assertNotEqual(m.reading.status,"complete-candidate")
    def test_opposing_strokes_are_not_shared(self):
        for direction in (-1,1):
            im=fixture(direction=direction,opposing=True)
            cs,bad=recognize(im)
            self.assertFalse(cs)
    def test_flag_is_not_quarter_duration(self):
        for direction in (-1,1):
            im=fixture(direction=direction,flag=True);st=detect_staffs(im)[0]
            cs,bad=recognize(im)
            self.assertEqual(len(cs),1)
            self.assertGreater(cs[0].stem.flag_columns_fraction,.20)
            self.assertFalse(chord_candidates(im,st,st.left,st.right+1))
    def test_independent_beams_and_seconds(self):
        from test_parallel_beams import fixture as parallel_fixture,recognize as parallel_recognize
        from test_beamed_chords import events
        for mode,chord in (("mixed","all"),("both","both"),("quarter","all")):
            for reverse in (False,True):
                im,t=parallel_fixture(12,mode=mode,chord_mode=chord,reverse=reverse,second_chords=True)
                r=parallel_recognize(im)
                self.assertEqual(events(r),sorted(t),r.status)
                self.assertEqual(r.status,"complete-candidate",r.image_issues)
    def test_broken_second_chord_beam_remains_unresolved(self):
        from test_parallel_beams import fixture as parallel_fixture,recognize as parallel_recognize
        im,t=parallel_fixture(16,mode="eighth",chord_mode="all",second_chords=True,broken=True)
        self.assertNotEqual(parallel_recognize(im).status,"complete-candidate")

if __name__=="__main__":unittest.main()
