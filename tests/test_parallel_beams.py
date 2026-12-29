"""Original overlapping rhythm diagrams; no source-score material."""
import math
import unittest
from dataclasses import replace
from fractions import Fraction
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.voice_assignment import read_parallel_measure
from smart_music_recognition.voice_model import decode_voices
from test_voice_model import col,note
from test_voice_assignment import events

def fixture(s=16,offset=0,mode="eighth",reverse=False,broken=False,chord_mode=None,shared_at=None,second_chords=False):
    """One or two beamed voices, with independent note and duration oracle."""
    width=62 if second_chords else 46
    im=Image.new("L",(width*s,17*s),255);d=ImageDraw.Draw(im);top=6*s
    for i in range(5):d.line((2*s,top+i*s,(width-2)*s,top+i*s),fill=0,width=max(1,round(.065*s)))
    truth=[];stems={}
    def draw_note(voice,onset,dur,step,group=None):
        direction=-1 if voice==0 else 1
        x=round((5+(6 if second_chords else 4)*float(onset))*s)+(offset if voice else 0)
        chord=(group is not None and chord_mode is not None and
               (chord_mode=="both" or voice==(1 if reverse else 0)) and
               (chord_mode=="all" or int(onset*2)%4==0))
        if onset==shared_at:step=4
        if chord:step=1 if voice==0 else 7
        if chord and second_chords:
            # Standard head is farthest from the tip; the step nearer
            # the tip is on the other side of the common stroke.
            step=2 if voice==0 else 6
            steps=(step,step+direction)
        else:steps=(step,step-direction*2) if chord else (step,)
        y=top+step*s/2;t=-.3
        def oval(rx,ry,fill):
            pts=[]
            for j in range(80):
                a=j*2*math.pi/80;u=rx*math.cos(a);v=ry*math.sin(a)
                pts.append((round(x+s*(u*math.cos(t)-v*math.sin(t))),round(y+s*(u*math.sin(t)+v*math.cos(t)))))
            d.polygon(pts,fill=fill)
        origin=x
        for i,k in enumerate(steps):
            x=origin-round(direction*1.06*s) if chord and second_chords and i==1 else origin
            y=top+k*s/2;oval(.69,.44,0)
        x=origin
        y=top+step*s/2
        if dur==4:
            oval(.38,.25,255)
            if step%2==0:d.line((round(x-.7*s),round(y),round(x+.7*s),round(y)),fill=0,width=1)
        sx=round(x-direction*.53*s);tip=round(y+direction*3.1*s)
        if shared_at is not None and group is not None:tip=round(top+(-1.6 if voice==0 else 5.6)*s)
        d.line((sx,round(top+(steps[0] if chord and second_chords else steps[-1])*s/2),sx,tip),fill=0,width=max(1,round(.1*s)))
        if group is not None:stems.setdefault((voice,group),[]).append((sx,tip,dur))
        truth.append((voice,Fraction(onset),Fraction(dur),tuple(sorted(steps)) if chord_mode else step))
    fast=1 if reverse else 0;slow=1-fast
    def step(v,j):return (2 if v==0 else 6) if shared_at is not None else (1 if v==0 else 6)+(j%2)
    if mode in ("mixed","mixed-quarter","mixed-both"):
        # Four eighth units: two sixteenths then an eighth, twice.
        # Repeat in second half of a 4/4 bar for eight units.
        for g in range(4):
            for j,(t,dur) in enumerate(((0,Fraction(1,2)),(Fraction(1,2),Fraction(1,2)),(1,1))):
                draw_note(fast,2*g+t,dur,step(fast,j),g)
    else:
        for j in range(8):draw_note(fast,j,1,step(fast,j//4),j//4)
    if mode in ("both","mixed-both"):
        for j in range(8):draw_note(slow,j,1,step(slow,j//4),j//4)
    elif mode in ("quarter","mixed-quarter"):
        for j in range(4):draw_note(slow,j*2,2,step(slow,j))
    else:
        for j in range(2):draw_note(slow,j*4,4,step(slow,j))
    for (v,g),chain in stems.items():
        direction=-1 if v==0 else 1
        for i,(a,b) in enumerate(zip(chain,chain[1:])):
            for level in range(2 if a[2]==b[2]==Fraction(1,2) else 1):
                off=round(-direction*level*.65*s)
                if broken and i==0 and g==0:
                    d.line((a[0]+s,a[1]+off,b[0]-s,b[1]+off),fill=0,width=max(3,round(.34*s)))
                else:d.line((a[0],a[1]+off,b[0],b[1]+off),fill=0,width=max(3,round(.34*s)))
    return im,truth

def recognize(im):
    st=detect_staffs(im)[0];return read_parallel_measure(im,st,st.left,st.right+1,8)

class ParallelBeamTests(unittest.TestCase):
    def test_eighths_against_half_notes(self):
        im,t=fixture();r=recognize(im)
        self.assertEqual(events(r),sorted(t),r.status)
        self.assertEqual(r.status,"complete-candidate",r.image_issues)
        self.assertEqual(len({e.observation.beam_group for e in r.visual_events if e.observation.beam_group}),2)
    def test_two_displaced_beamed_voices(self):
        im,t=fixture(offset=6,mode="both");r=recognize(im)
        self.assertEqual(events(r),sorted(t),r.status)
        self.assertEqual(r.status,"complete-candidate")
        self.assertFalse(r.grouping_truncated)
        self.assertEqual(len({e.observation.beam_group for e in r.visual_events}),4)
    def test_mixed_beams_both_directions(self):
        for direction in (False,True):
            with self.subTest(reverse=direction):
                im,t=fixture(24,mode="mixed",reverse=direction);r=recognize(im)
                self.assertEqual(events(r),sorted(t),r.status)
                self.assertEqual(r.status,"complete-candidate",r.image_issues)
                self.assertTrue(r.explained_artifacts)
                self.assertTrue(all(q.enclosed_hole_area==0 for q,g in r.explained_artifacts))
    def test_impossible_prefix_does_not_invent_skips(self):
        r=decode_voices((col(10,note(1,1,(0,)),note(1,2,(0,))),),(4,4),require_all=True)
        self.assertFalse(r.search_truncated)
        self.assertEqual(r.status,"unresolved")
        self.assertEqual(len(r.strongest.unresolved),2)
    def test_beam_group_cannot_switch_voice(self):
        b=col(10,note(1,1,(0,)),note(2,7,(1,)))
        c=col(20,note(1,2,(1,))) # would require switching
        d=col(30,note(1,3,(0,)))
        b=replace(b,observations=(replace(b.observations[0],beam_group="g"),b.observations[1]))
        c=replace(c,observations=(replace(c.observations[0],beam_group="g"),))
        r=decode_voices((b,c,d),(2,2))
        self.assertNotEqual(r.status,"complete-candidate")
    def test_beam_group_cannot_skip_time(self):
        cs=[col(10,note(1,1,(0,))),col(20,note(1,2,(0,))),col(30,note(1,3,(0,)))]
        for i in (0,2):cs[i]=replace(cs[i],observations=(replace(cs[i].observations[0],beam_group="g"),))
        self.assertNotEqual(decode_voices(cs,(3,)).status,"complete-candidate")
    def test_broken_beam_not_clean(self):
        im,t=fixture(broken=True);r=recognize(im)
        self.assertNotEqual(r.status,"complete-candidate")
