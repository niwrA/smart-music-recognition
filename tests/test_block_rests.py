"""Synthetic conventional rectangular-rest family with decoys."""
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.block_rests import block_rest_candidates

def fixture(s=16):
    im=Image.new("L",(54*s,14*s),255);d=ImageDraw.Draw(im);top=4*s
    for i in range(5):d.line((2*s,top+i*s,52*s,top+i*s),fill=0,width=max(1,round(.06*s)))
    for x,line,sign in ((10*s,top+s,1),(20*s,top+2*s,-1)):
        y=line+round(sign*.44*s)
        d.rectangle((x-round(.58*s),min(y,line),x+round(.58*s),max(y,line)),fill=0)
    # Similar-length ellipse and tall vertical line in the same regions.
    d.ellipse((30*s-round(.6*s),top+s-round(.15*s),30*s+round(.6*s),top+s+round(.6*s)),fill=0)
    d.line((40*s,top,40*s,top+4*s),fill=0,width=max(1,round(.13*s)))
    return im

class BlockRestTest(unittest.TestCase):
    def test_scale_and_directions(self):
        for s in (12,16,24):
            im=fixture(s);st=detect_staffs(im)[0]
            rs=block_rest_candidates(im,st,st.left,st.right+1)
            self.assertEqual([r.symbol for r in rs],["rest.whole","rest.half"])
            self.assertEqual([r.direction for r in rs],[1,-1])
    def test_bounded_and_expected(self):
        im=fixture();st=detect_staffs(im)[0]
        self.assertEqual(len(block_rest_candidates(im,st,st.left,st.right+1,expected=("rest.half",))),1)
        self.assertEqual(block_rest_candidates(im,st,17*16,24*16,expected=("rest.whole",)),[])
    def test_profile_and_decoder_keep_whole_bar_semantics_explicit(self):
        from smart_music_recognition.block_rests import rest_observation,scan_block_rest_region
        from smart_music_recognition.recognition_profile import EngravingScope,RecognitionProfile
        from smart_music_recognition.predictive import decode_measure
        from smart_music_recognition.symbol_dictionary import DICTIONARY
        im=fixture();st=detect_staffs(im)[0];scope=EngravingScope("fixture","A")
        p=RecognitionProfile(scope)
        w,h=scan_block_rest_region(im,st,p,scope=scope,page=1,staff_index=1,start_x=st.left,end_x=st.right+1)
        self.assertEqual(DICTIONARY["rest.whole"].recognition,"block-rest-hypothesis")
        self.assertEqual(decode_measure([rest_observation(w)],6).status,"unresolved")
        explicit=rest_observation(w,measure_capacity=6,whole_measure_context=True)
        self.assertEqual({q.duration for q in explicit.alternatives},{6,8})
        self.assertEqual(decode_measure([explicit],6).status,"complete-candidate")
        self.assertEqual(decode_measure([rest_observation(h)],4).status,"complete-candidate")
        self.assertEqual(next(r for r in p.summary()["symbols"] if r["symbol"]=="rest.whole")["distinct_regions"],1)
    def test_plain_staff_no_rest(self):
        im=Image.new("L",(600,220),255);d=ImageDraw.Draw(im)
        for i in range(5):d.line((30,60+16*i,570,60+16*i),fill=0)
        st=detect_staffs(im)[0]
        self.assertEqual(block_rest_candidates(im,st,st.left,st.right+1),[])
