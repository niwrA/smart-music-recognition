"""Independent original short-rest constructions, not source-score crops."""
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.short_rests import short_rest_candidates, short_rest_observation

def fixture(s=16):
    im=Image.new("L",(54*s,14*s),255);d=ImageDraw.Draw(im);top=4*s;cy=6*s
    for i in range(5):d.line((2*s,top+i*s,52*s,top+i*s),fill=0,width=max(1,round(.06*s)))
    def poly(x,points):d.polygon([(round(x+a*s),round(cy+b*s)) for a,b in points],fill=0)
    def line(x,points,w):d.line([(round(x+a*s),round(cy+b*s)) for a,b in points],fill=0,width=max(1,round(w*s)),joint="curve")
    poly(9*s,[(-.30,-1.60),(.43,-.72),(-.07,.04),(.45,.74),(.10,.59),(-.42,-.33),(-.01,-.87)])
    poly(9*s,[(.45,.74),(.02,.40),(-.28,.44),(-.47,.66),(-.40,.95),(-.10,1.30),(.10,1.40),(-.18,1.02),(-.16,.85),(.10,.69)])
    for xpos,n in ((19,1),(29,2)):
        x=xpos*s;y=-.60-(n-1)*.84;tip=.42+(n-1)*.28
        line(x,[(tip,y),(-.25,1.03)],.10)
        for k in range(n):
            yy=y+k*.84;right=tip-k*.31
            l=right-.73
            d.ellipse((round(x+(l-.22)*s),round(cy+(yy-.13)*s),round(x+(l+.22)*s),round(cy+(yy+.27)*s)),fill=0)
            line(x,[(l,yy+.23),(right-.43,yy+.31),(right-.18,yy+.18),(right,yy)],.09)
    # Negative controls: filled notehead with straight stem; unattached bar.
    d.ellipse((39*s-round(.62*s),cy-round(.4*s),39*s+round(.62*s),cy+round(.4*s)),fill=0)
    d.line((39*s+round(.55*s),cy,39*s+round(.55*s),cy-3*s),fill=0,width=max(1,round(.10*s)))
    d.rectangle((45*s,cy-round(.4*s),46*s,cy),fill=0)
    return im

class ShortRestTest(unittest.TestCase):
    def test_scales_three_types_and_decoys(self):
        for s in (12,16,24):
            im=fixture(s);st=detect_staffs(im)[0];r=short_rest_candidates(im,st,st.left,st.right+1)
            for x,symbol in ((9,"rest.quarter"),(19,"rest.eighth"),(29,"rest.sixteenth")):
                self.assertTrue(any(abs(q.x-x*s)<.50*s and q.symbol==symbol for q in r),[(q.x,q.symbol,q.score) for q in r])
            self.assertFalse(any(q.x>35*s for q in r))
    def test_bounded_expected_and_decoder(self):
        from smart_music_recognition.predictive import decode_measure
        im=fixture();st=detect_staffs(im)[0];r=short_rest_candidates(im,st,15*16,24*16,expected=("rest.eighth",))
        self.assertEqual(len(r),1)
        self.assertEqual(decode_measure([short_rest_observation(r)],1).status,"complete-candidate")
    def test_plain_staff_no_candidate(self):
        im=Image.new("L",(600,220),255);d=ImageDraw.Draw(im)
        for i in range(5):d.line((30,60+16*i,570,60+16*i),fill=0)
        st=detect_staffs(im)[0]
        self.assertEqual(short_rest_candidates(im,st,st.left,st.right+1),[])
    def test_profile_and_alternative_location(self):
        from dataclasses import replace
        from smart_music_recognition.recognition_profile import EngravingScope,RecognitionProfile
        from smart_music_recognition.short_rests import scan_short_rest_region
        from smart_music_recognition.symbol_dictionary import DICTIONARY
        im=fixture();st=detect_staffs(im)[0];scope=EngravingScope("fixture","A")
        p=RecognitionProfile(scope)
        r=scan_short_rest_region(im,st,p,scope=scope,page=1,staff_index=1,start_x=st.left,end_x=st.right+1)
        self.assertEqual(DICTIONARY["rest.sixteenth"].recognition,"short-rest-hypothesis")
        self.assertTrue(all(next(v for v in p.summary()["symbols"] if v["symbol"]==s)["distinct_regions"]>=1 for s in ("rest.quarter","rest.eighth","rest.sixteenth")))
        e=next(q for q in r if q.symbol=="rest.eighth")
        q=next(q for q in r if q.symbol=="rest.quarter")
        with self.assertRaises(ValueError):short_rest_observation((e,q))
        a=replace(e,symbol="rest.sixteenth",hooks=2)
        self.assertEqual({v.duration for v in short_rest_observation((e,a)).alternatives},{1,.5})
