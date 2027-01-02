"""Original procedural same-staff two-voice geometry."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.voice_assignment import *
from smart_music_recognition.voice_model import Head,EventHypothesis,EventObservation

def fixture(s=16,offset=0,unknown=False,only_upper=False,reverse=False,variant=0,header=False,patterns=None,shared_at=None):
    shift=8 if header else 0
    im=Image.new("L",((26+shift)*s,16*s),255);d=ImageDraw.Draw(im);top=6*s
    if header:
        from test_opening import fixture as opening_fixture
        prefix,_=opening_fixture(s,2*s,meter=True,note=False)
        im.paste(prefix.crop((0,0,10*s,prefix.height)),(0,2*s))
    for k in range(5):d.line((2*s,top+k*s,(24+shift)*s,top+k*s),fill=0,width=max(1,round(.065*s)))
    truth=[]
    def note(x,k,hollow,direction,onset,voice):
        y=top+k*s/2;t=-.3
        def oval(rx,ry,fill):
            pts=[]
            for j in range(80):
                a=j*2*math.pi/80;u=rx*math.cos(a);v=ry*math.sin(a)
                pts.append((round(x+s*(u*math.cos(t)-v*math.sin(t))),round(y+s*(u*math.sin(t)+v*math.cos(t)))))
            d.polygon(pts,fill=fill)
        oval(.69,.44,0)
        if hollow:
            oval(.38,.25,255)
            if k%2==0:d.line((round(x-.7*s),round(y),round(x+.7*s),round(y)),fill=0,width=1)
        sx=round(x-direction*.53*s)
        d.line((sx,round(y),sx,round(y+direction*3.1*s)),fill=0,width=max(1,round(.1*s)))
        truth.append((voice,onset,4 if hollow else 2,k))
    if patterns is None:
        patterns=(tuple((j*(4 if reverse else 2),4 if reverse else 2,False)
            for j in range(2 if reverse else 4)),
            tuple((j*(2 if reverse else 4),2 if reverse else 4,False)
            for j in range(4 if reverse else 2)) if not only_upper else ())
    def draw_rest(x,duration,voice,onset):
        if duration==4:
            line=top+(1 if voice==0 else 4)*s
            d.rectangle((round(x-.58*s),round(line-.44*s),round(x+.58*s),line),fill=0)
        elif duration==2:
            cy=top+(0.5 if voice==0 else 3.5)*s
            def poly(points):d.polygon([(round(x+a*s),round(cy+b*s)) for a,b in points],fill=0)
            poly([(-.30,-1.60),(.43,-.72),(-.07,.04),(.45,.74),(.10,.59),(-.42,-.33),(-.01,-.87)])
            poly([(.45,.74),(.02,.40),(-.28,.44),(-.47,.66),(-.40,.95),(-.10,1.30),(.10,1.40),(-.18,1.02),(-.16,.85),(.10,.69)])
        else:raise ValueError("fixture rest duration")
        truth.append((voice,onset,duration,None))
    for voice,pattern in enumerate(patterns):
        for j,(onset,duration,is_rest) in enumerate(pattern):
            x=(5+shift+2.5*onset)*s+(offset if voice else 0)
            if is_rest:draw_rest(x,duration,voice,onset)
            else:note(x,4 if onset==shared_at else (1 if voice==0 else 6)+((j+variant)%3),duration==4,-1 if voice==0 else 1,onset,voice)
    if header:d.line(((24+shift)*s,top,(24+shift)*s,top+4*s),fill=0,width=max(1,round(.1*s)))
    if unknown:d.rectangle((12*s,top-3*s,12*s+4,top-3*s+4),fill=0)
    return im,truth

def recognize(im):
    st=detect_staffs(im)[0];return read_parallel_measure(im,st,st.left,st.right+1,8)

def events(r):
    return sorted((e.voice,e.onset,e.hypothesis.duration,e.hypothesis.heads[0].step if e.hypothesis.heads else None) for e in r.decoding.strongest.events)

class VoiceAssignmentTests(unittest.TestCase):
    def test_independent_voices_directly_from_image(self):
        for s in (12,16,24):
            with self.subTest(s=s):
                im,t=fixture(s);r=recognize(im)
                self.assertEqual(events(r),sorted(t),r)
                self.assertEqual(r.status,"complete-candidate")
    def test_offset_columns_reconsidered(self):
        im,t=fixture(16,offset=6);r=recognize(im)
        self.assertEqual(events(r),sorted(t))
        self.assertGreater(r.layouts_examined,1)
        self.assertEqual(r.status,"complete-candidate")
    def test_unknown_ink_stays_unresolved(self):
        im,t=fixture(unknown=True);r=recognize(im)
        self.assertEqual(events(r),sorted(t))
        self.assertEqual(r.status,"unresolved-image-evidence")
    def test_staff_retains_parallel_candidate(self):
        from smart_music_recognition.staff_reader import read_staff
        im,t=fixture(header=True);r=read_staff(im,detect_staffs(im)[0])
        self.assertEqual(len(r.measures),1,r.header.status)
        self.assertEqual(r.status,"unresolved-staff")
        self.assertEqual(events(r.measures[0].parallel_reading),sorted(t))
    def test_no_invented_second_voice(self):
        im,_=fixture(only_upper=True);r=recognize(im)
        self.assertEqual(r.status,"unsupported-voice-structure")
        self.assertIsNone(r.decoding)
