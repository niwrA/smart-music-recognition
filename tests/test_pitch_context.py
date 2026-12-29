"""Original key signature fixtures; no reference score material."""
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.pitch_context import *
from smart_music_recognition.predictive import Hypothesis,Observation,decode_measure
from fractions import Fraction


def fixture(sign=1,steps=(0,3,6),s=16):
    im=Image.new("L",(28*s,14*s),255);d=ImageDraw.Draw(im);top=5*s
    for i in range(5):d.line((2*s,top+i*s,26*s,top+i*s),fill=0,width=max(1,round(.065*s)))
    for i,k in enumerate(steps):
        x=(6+2*i)*s;y=top+k*s/2
        def line(pts,w):
            d.line([(round(x+a*s),round(y+b*s)) for a,b in pts],fill=0,
                   width=max(1,round(w*s)),joint="curve")
        if sign>0:
            for a in (-.22,.22):line([(a,-1.05),(a,.98)],.11)
            for b in (-.34,.34):line([(-.48,b+.13),(.48,b-.13)],.19)
        else:
            line([(-.27,-1.43),(-.27,.63)],.105)
            line([(-.27,.12),(-.04,-.20),(.24,-.24),(.40,-.03),(.32,.24),(.07,.47),(-.27,.69)],.15)
    return im

class PitchContextTests(unittest.TestCase):
    def test_pitch_and_unknown_key(self):
        self.assertEqual(staff_pitch("treble-clef",0),Pitch("F",5,None))
        self.assertEqual(staff_pitch("bass-clef",8,KeySignature(0)),Pitch("G",2,0))
        self.assertEqual(staff_pitch("treble-clef",0,KeySignature(1)).midi,78)
        self.assertEqual(staff_pitch("treble-clef",0,KeySignature(1),"natural").midi,77)
    def test_signature_read_and_wrong_order(self):
        for clef,sign,steps in (("treble-clef",1,(0,3,-1)),("bass-clef",-1,(6,3,7))):
            for s in (16,24):
                im=fixture(sign,steps,s);st=detect_staffs(im)[0]
                r=read_key_signature(im,st,4*s,13*s,clef)
                self.assertEqual(r.status,"candidate",r)
                self.assertEqual(r.candidates[0].fifths,sign*3)
        im=fixture(1,(3,0));st=detect_staffs(im)[0]
        self.assertEqual(read_key_signature(im,st,4*16,13*16,"treble-clef").status,"unresolved")
    def test_blank_not_automatic_key(self):
        im=fixture(1,());st=detect_staffs(im)[0]
        self.assertEqual(read_key_signature(im,st,4*16,13*16,"treble-clef").status,"blank-region-candidate")
        self.assertIsNone(staff_pitch("treble-clef",0).alter)
    def test_accidental_scope_precedes_signature(self):
        obs=[Observation(str(i),10+i*20,(Hypothesis("note",Fraction(1),.98,step,acc),))
             for i,(step,acc) in enumerate(((0,"natural"),(0,None),(7,None)))]
        state=decode_measure(obs,3).best_complete
        self.assertEqual([p.alter for p in state_pitches(state,"treble-clef",KeySignature(1))],[0,0,1])

    def test_header_detects_key_before_meter(self):
        from test_opening import fixture as opening_fixture
        from smart_music_recognition.opening import locate_opening
        s=16;left=45
        im,_=opening_fixture(s,left,clef="treble",meter=True)
        # Move the supplied synthetic meter and head four spaces right,
        # then place two independently drawn accidentals in the gap.
        patch=im.crop((left+4*s,0,im.width-4*s,im.height))
        d=ImageDraw.Draw(im);d.rectangle((left+4*s,0,im.width-1,im.height-1),fill=255)
        im.paste(patch,(left+8*s,0))
        for i in range(5):d.line((left,(4+i)*s,left+32*s,(4+i)*s),fill=0,width=1)
        source=fixture(1,(0,3),s)
        for srcx,dstx in ((6,5),(8,7)):
            im.paste(source.crop(((srcx-1)*s,4*s,(srcx+1)*s,12*s)),
                     (left+(dstx-1)*s,3*s))
        st=detect_staffs(im)[0];o=locate_opening(im,st)
        r=read_header_context(im,st,o)
        self.assertEqual(r.status,"candidate",r)
        self.assertEqual(r.key.candidates[0].fifths,2)
        self.assertEqual(r.meter.kind,"meter-4/4")

class EngravedFlatTests(unittest.TestCase):
    @staticmethod
    def close_flats(s,steps):
        # Original parametric thin stems and asymmetric thick curved bowls.
        im=Image.new("L",(20*s,12*s),255);d=ImageDraw.Draw(im);top=4*s
        for i in range(5):d.line((2*s,top+i*s,18*s,top+i*s),fill=0,width=max(1,round(.08*s)))
        for i,k in enumerate(steps):
            x=(5+1.02*i)*s;y=top+k*s/2
            def coords(pts):return [(round(x+a*s),round(y+b*s)) for a,b in pts]
            d.line(coords([(0,-1.7),(0,.75)]),fill=0,width=max(1,round(.12*s)))
            d.polygon(coords([(0,-.24),(.22,-.54),(.61,-.58),(.82,-.38),(.82,-.05),(.64,.26),(.31,.56),(0,.75),(0,.53),(.34,.24),(.45,-.04),(.38,-.29),(.17,-.28),(0,-.07)]),fill=0)
        return im

    def test_close_flats_consumed_in_order(self):
        for s in (16,20,24):
            im=self.close_flats(s,(4,1,5));st=detect_staffs(im)[0]
            r=read_key_signature(im,st,4*s,9*s,"treble-clef")
            self.assertEqual(r.status,"candidate",r)
            self.assertEqual(r.candidates[0].fifths,-3)
            self.assertEqual(r.candidates[0].steps,(4,1,5))
            self.assertEqual(len(r.candidates[0].marks),3)

    def test_extra_ink_and_wrong_order_not_a_signature(self):
        s=20
        for steps in ((1,4,5),(4,1,4)):
            im=self.close_flats(s,steps);st=detect_staffs(im)[0]
            self.assertNotEqual(read_key_signature(im,st,4*s,9*s,"treble-clef").status,"candidate")
        im=self.close_flats(s,(4,1,5));d=ImageDraw.Draw(im)
        d.rectangle((round(8.5*s),round(4.5*s),round(8.8*s),round(7.5*s)),fill=0)
        st=detect_staffs(im)[0]
        self.assertNotEqual(read_key_signature(im,st,4*s,10*s,"treble-clef").status,"candidate")
