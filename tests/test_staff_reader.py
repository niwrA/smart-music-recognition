"""Original geometric exercises, never copied from scores."""
import math
import random
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.staff_reader import read_staff,read_grand_staff
from smart_music_recognition.evaluation import Event,compare_events,state_events
from smart_music_recognition.pitch_context import Pitch
from test_opening import fixture as opening_fixture

def exercise(seed=0,s=12,clef="treble",measures=4,*,chord=False,meter=True,rhythm_offset=0):
    rng=random.Random(seed);left=3*s;top=4*s
    right=left+(10+measures*18)*s
    im=Image.new("L",(right+3*s,12*s),255)
    prefix,_=opening_fixture(s,left,clef=clef,meter=meter,note=False)
    im.paste(prefix.crop((0,0,left+8*s,im.height)),(0,0))
    d=ImageDraw.Draw(im)
    for k in range(5):d.line((left,top+k*s,right,top+k*s),fill=0,width=max(1,round(.065*s)))
    truth=[];bars=[]
    def note(x,k,hollow=False,direction=-1):
        y=top+k*s/2;t=-.30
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
    for i in range(measures):
        base=left+(10+i*18)*s
        durations=(2,2,2,2) if (i+rhythm_offset)%3!=1 else (4,2,2)
        ref=[]
        for j,dur in enumerate(durations):
            k=rng.randrange(1,8)
            x=base+j*4*s
            note(x,k,dur==4,direction=-1 if k>=4 else 1)
            if chord and i==0 and j==0:
                note(x,k+2 if k<=5 else k-2,direction=-1 if k>=4 else 1)
            # Independent staff pitch oracle (top F5 or A3).
            base_pitch=38 if clef=="treble" else 26
            octave,letter=divmod(base_pitch-k,7)
            ref.append(Event("note",dur,Pitch("CDEFGAB"[letter],octave,0)))
        bar=base+16*s
        d.line((bar,top,bar,top+4*s),fill=0,width=max(1,round(.10*s)))
        truth.append(tuple(ref));bars.append(bar)
    # End at the final explicit bar, not a trailing incomplete region.
    im=im.crop((0,0,bars[-1]+3*s,im.height))
    d=ImageDraw.Draw(im)
    d.rectangle((bars[-1]+1,0,im.width-1,im.height-1),fill=255)
    return im,truth,bars

def grand(seed=0,s=12,measures=4,*,connected=True,chord=False,mismatch=False,polyphonic=False,independent_rhythm=False,meter=True):
    a,at,bars=exercise(seed,s,"treble",measures,chord=chord,meter=meter)
    b,bt,lowerbars=exercise(seed+7919,s,"bass",measures,rhythm_offset=1 if independent_rhythm else 0,meter=meter)
    offset=14*s
    im=Image.new("L",(a.width,a.height+offset),255);im.paste(a,(0,0));im.paste(b,(0,offset))
    d=ImageDraw.Draw(im)
    if polyphonic:
        # A second simultaneous voice with independent hollow half heads
        # and opposing stem direction, extending across two quarter events.
        # This is deliberately outside the supported monophonic grammar.
        for j in (0,2):
            x=(13+j*4)*s;y=4*s
            d.ellipse((round(x-.68*s),round(y-.44*s),round(x+.68*s),round(y+.44*s)),fill=0)
            d.ellipse((round(x-.36*s),round(y-.20*s),round(x+.36*s),round(y+.20*s)),fill=255)
            d.line((round(x-.68*s),y,round(x+.68*s),y),fill=0)
            sx=round(x+.55*s)
            d.line((sx,y,sx,y-3*s),fill=0,width=max(1,round(.1*s)))
    if mismatch:
        x=lowerbars[0];d.rectangle((x,offset+4*s,x,offset+8*s),fill=255)
        for k in range(5):d.point((x,offset+(4+k)*s),fill=0)
    if connected:
        for x in (3*s,*bars):
            if mismatch and x==bars[0]:continue
            d.line((x,8*s,x,offset+4*s),fill=0)
    return im,(at,bt),bars

def comparison(r,truth):
    # Compare corresponding automatic intervals; count absent intervals as
    # deletions and additional intervals as insertions. No reference geometry is passed to reader.
    out=[]
    for i in range(max(len(truth),len(r.measures))):
        ref=truth[i] if i<len(truth) else ()
        m=r.measures[i] if i<len(r.measures) else None
        pred=state_events(m.reading.decoding.strongest,r.header.clef,r.header.key.candidates[0]) if m and m.reading else ()
        out.append(compare_events(ref,pred))
    return out

class StaffReaderTests(unittest.TestCase):
    def test_explicit_header_and_boundaries(self):
        for clef in ("treble","bass"):
            im,truth,bars=exercise(1,12,clef,3)
            r=read_staff(im,detect_staffs(im)[0])
            self.assertEqual(r.header.clef,clef+"-clef")
            self.assertEqual([b.x for b in r.boundaries],bars)
            self.assertEqual(sum(c.exact_events for c in comparison(r,truth)),sum(map(len,truth)))
            self.assertEqual(r.status,"complete-staff-candidate")
    def test_no_meter_abstains(self):
        im,_,_=exercise(meter=False)
        self.assertEqual(read_staff(im,detect_staffs(im)[0]).status,"unresolved-header")
    def test_grand_staff_independent_parts(self):
        im,truth,bars=grand(4,12,3)
        r=read_grand_staff(im,*detect_staffs(im))
        self.assertEqual(r.status,"paired-monophonic-candidate")
        self.assertEqual([b.upper for b in r.shared_boundaries],bars)
        self.assertTrue(all(c.exact_measure for s,t in zip((r.upper,r.lower),truth) for c in comparison(s,t)))
    def test_unconnected_not_grand_staff(self):
        im,_,_=grand(connected=False,measures=2)
        self.assertEqual(read_grand_staff(im,*detect_staffs(im)).status,"unresolved-grand-staff")
    def test_mismatched_boundaries_not_aligned(self):
        im,_,_=grand(mismatch=True,measures=2)
        r=read_grand_staff(im,*detect_staffs(im))
        self.assertEqual(r.status,"unresolved-grand-staff")
        self.assertTrue(r.unmatched_upper)
    def test_chord_not_claimed_as_monophonic(self):
        im,_,_=grand(chord=True,measures=2)
        r=read_grand_staff(im,*detect_staffs(im))
        self.assertEqual(r.status,"unresolved-grand-staff")
    def test_overlapping_voices_do_not_claim_clean_grand_staff(self):
        im,_,_=grand(seed=5,measures=2,polyphonic=True)
        r=read_grand_staff(im,*detect_staffs(im))
        self.assertEqual(r.status,"unresolved-grand-staff")
        self.assertEqual(r.upper.status,"unresolved-staff")
    def test_paired_staves_can_have_different_event_counts(self):
        im,t,bars=grand(seed=11,measures=2,independent_rhythm=True)
        r=read_grand_staff(im,*detect_staffs(im))
        self.assertEqual(r.status,"paired-monophonic-candidate")
        self.assertNotEqual(len(t[0][0]),len(t[1][0]))
        self.assertTrue(all(c.exact_measure for s,truth in zip((r.upper,r.lower),t) for c in comparison(s,truth)))

    def test_scoped_grand_staff_continuation(self):
        from smart_music_recognition.continuation import context_from_header
        im,_,_=grand(seed=8,measures=2)
        r=read_grand_staff(im,*detect_staffs(im))
        u=context_from_header(r.upper.header,scope="upper",source="system-1")
        l=context_from_header(r.lower.header,scope="lower",source="system-1")
        im,truth,_=grand(seed=10,measures=2,meter=False)
        r=read_grand_staff(im,*detect_staffs(im),upper_context=u,lower_context=l,
                           upper_scope="upper",lower_scope="lower")
        self.assertEqual(r.status,"paired-monophonic-candidate")
        self.assertTrue(all(c.exact_measure for st,t in zip((r.upper,r.lower),truth) for c in comparison(st,t)))
        wrong=read_grand_staff(im,*detect_staffs(im),upper_context=u,lower_context=u,
                               upper_scope="upper",lower_scope="lower")
        self.assertEqual(wrong.lower.status,"unresolved-header")
        self.assertEqual(wrong.status,"unresolved-grand-staff")
