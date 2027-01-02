"""Generated independent hollow-ring and filled-head fixtures."""
import math
import numpy as np
import unittest
from unittest.mock import patch
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.hollow_heads import hollow_head_candidates, _enclosed_hole
from smart_music_recognition.head_reader import scan_head_region
from smart_music_recognition.recognition_profile import EngravingScope,RecognitionProfile
from smart_music_recognition.symbol_dictionary import DICTIONARY


def fixture(s=16,variant=0):
    im=Image.new("L",(52*s,14*s),255);d=ImageDraw.Draw(im)
    left=2*s;y0=4*s
    for i in range(5):d.line((left,y0+i*s,50*s,y0+i*s),fill=0,width=max(1,round(.065*s)))
    expected=[];negative=[]
    shapes=[(.66,.44,-.25,.53,.58),(.73,.45,-.35,.61,.62),(.86,.47,0,.43,.64)]
    def ellipse(x,y,rx,ry,angle,fill):
        pts=[]
        for i in range(80):
            a=2*math.pi*i/80
            X,Y=rx*s*math.cos(a),ry*s*math.sin(a)
            pts.append((round(x+X*math.cos(angle)-Y*math.sin(angle)), round(y+X*math.sin(angle)+Y*math.cos(angle))))
        d.polygon(pts,fill=fill)
    for i,(units,step,kind,direction) in enumerate([(7,3,"open",-1),(14,6,"open",1),(21,4,"whole",0),(28,5,"filled",-1),(35,2,"filled",1),(42,3,"whole",0)]):
        x=units*s;y=round(y0+step*s/2)
        rx,ry,angle,ix,iy=shapes[2 if kind=="whole" else variant%2]
        ellipse(x,y,rx,ry,angle,0)
        if kind!="filled":
            ellipse(x,y,rx*ix,ry*iy,angle,255)
            # Restore lines through a hollow note just as printed notation.
            for line_y in [y0+i*s for i in range(5)]:
                if abs(line_y-y)<=ry*s:
                    d.line((x-round(rx*s),line_y,x+round(rx*s),line_y),fill=0,width=max(1,round(.065*s)))
            expected.append((x,y,step,kind))
        else:negative.append((x,y,step))
        if direction:
            sx=round(x-direction*.53*s)
            d.line((sx,y,sx,round(y+direction*3*s)),fill=0,width=max(1,round(.10*s)))
    return im,expected,negative


class HollowHeadTest(unittest.TestCase):
    def test_scale_and_shape_variants(self):
        for s in (12,16,24):
            for variant in (0,1):
                with self.subTest(s=s,variant=variant):
                    im,ct,neg=fixture(s,variant);st=detect_staffs(im)[0];r=hollow_head_candidates(im,st,st.left,st.right+1)
                    self.assertEqual(len(r),len(ct),[(a.candidate.x,a.candidate.y) for a in r])
                    for h,(x,y,step,kind) in zip(r,ct):
                        self.assertLessEqual(abs(h.candidate.x-x),.40*s)
                        self.assertEqual(h.candidate.staff_step_from_top,step)
                        self.assertEqual(h.stem_supported,kind=="open")
                        self.assertIn("notehead."+kind,h.alternatives)
                        if kind=="whole":self.assertIn("notehead.open",h.alternatives)
    def test_interval_excludes_other_heads(self):
        im,ct,_=fixture();s=16;st=detect_staffs(im)[0]
        r=hollow_head_candidates(im,st,12*s,18*s)
        self.assertEqual(len(r),1)
        self.assertEqual(r[0].candidate.staff_step_from_top,ct[1][2])
    def test_dictionary_records_competing_stemless_identities(self):
        im,ct,_=fixture();st=detect_staffs(im)[0];scope=EngravingScope("fixture","A")
        p=RecognitionProfile(scope)
        r=scan_head_region(im,st,p,scope=scope,page=1,staff_index=1,start_x=st.left,end_x=st.right+1,
                           expected_symbols=("notehead.open",))
        self.assertEqual(len(r.hollow),4)
        self.assertEqual(r.filled,())
        counts={x["symbol"]:x for x in p.summary()["symbols"]}
        self.assertEqual(counts["notehead.open"]["distinct_regions"],4)
        self.assertEqual(counts["notehead.whole"]["distinct_regions"],2)
        self.assertEqual(counts["notehead.whole"]["competing_regions"],2)
        self.assertEqual(counts["notehead.open"]["reviewed_regions"],0)
        self.assertEqual(DICTIONARY["notehead.open"].recognition,"hollow-head-hypothesis")
    def test_no_hollow_search_if_not_requested(self):
        im,ct,_=fixture();st=detect_staffs(im)[0];scope=EngravingScope("fixture","A")
        p=RecognitionProfile(scope)
        with patch("smart_music_recognition.head_reader.hollow_head_candidates") as search:
            r=scan_head_region(im,st,p,scope=scope,page=1,staff_index=1,start_x=st.left,end_x=st.right+1,
                               expected_symbols=("notehead.filled",))
        search.assert_not_called()
        self.assertEqual(r.hollow,())
    def test_open_wedge_not_a_hollow_head(self):
        im=Image.new("L",(600,220),255);d=ImageDraw.Draw(im);s=16;y=100
        for i in range(5):d.line((30,68+i*s,570,68+i*s),fill=0)
        for x in (180,280,380):
            d.line((x-10,y-6,x+9,y,x-10,y+6),fill=0,width=2)
        st=detect_staffs(im)[0]
        self.assertEqual(hollow_head_candidates(im,st,st.left,st.right+1),[])
    def test_thin_diagonal_counter_survives_without_closing(self):
        for s in (12,16,24):
            y,x=np.mgrid[-s:s+1,-s:s+1]
            u=.866*x-.5*y;v=.5*x+.866*y
            outer=(u/(.72*s))**2+(v/(.43*s))**2<=1
            thin=(u/(.47*s))**2+(v/(.105*s))**2<=1
            self.assertGreater(_enclosed_hole(outer & ~thin,s),0)
            self.assertEqual(_enclosed_hole(outer,s),0)
    def test_plain_staff_no_heads(self):
        im=Image.new("L",(600,200),255);d=ImageDraw.Draw(im)
        for i in range(5):d.line((30,60+i*16,570,60+i*16),fill=0)
        st=detect_staffs(im)[0]
        self.assertEqual(hollow_head_candidates(im,st,st.left,st.right+1),[])

if __name__=="__main__":unittest.main()
