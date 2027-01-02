import unittest
from dataclasses import replace
from types import SimpleNamespace
from smart_music_recognition.native_octave_shifts import *
from smart_music_recognition.glyph_evidence import GlyphOccurrence,GlyphOutline
from smart_music_recognition.native_articulations import ArticulationAnchor
from smart_music_recognition.native_measure_scopes import MeasureScope

DOC='a'*64
def key(i):return GlyphKey(DOC,1,i)
def glyph(i,c,x,page=2,width=10):
    return GlyphOccurrence(page,i,key(c),'synthetic',None,(x,100),20,20,
                           GlyphOutline('b'*64,1,(0,-.8,width/20,0)))
def line(i,a,b,dash=()):
    return OctaveStroke('line:'+str(i),(a,b),1,tuple(dash))
def anchor(i,x,page=2):
    return ArticulationAnchor(page,0,0,(i,),(x-2,45,x+2,55),x,None,None)
def scope(page=2):
    return MeasureScope(page,0,'P',(0,),0,(0,0,100,120),(),())
class OctaveTests(unittest.TestCase):
    def setUp(self):
        self.profile=OctaveLaneProfile('P',0,key(1),(key(2),key(3),key(4)),-1,1,'reviewed')
        self.staff=SimpleNamespace(top=20,bottom=60,left=0,right=100,spacing=10)
        self.start=glyph(1,1,10,width=20)
        self.dash=line(1,(32,100),(99,100),(7,7))
        self.hook=line(2,(79,100),(79,90))
    def read(self,gs,strokes,anchors,page=2):
        return read_native_octave_segments(self.profile,gs,strokes,(scope(page),),(self.staff,),anchors,page=page,document=DOC)
    def test_start_requires_dashed_source_and_anchor(self):
        seg=self.read((self.start,),(self.dash,),(anchor(10,20),))
        self.assertEqual(len(seg),1);self.assertFalse(seg[0].closed);self.assertFalse(seg[0].continuation)
        self.assertEqual(seg[0].head_ids,(10,))
        self.assertEqual(self.read((self.start,),(replace(self.dash,dash=()),),(anchor(10,20),)),())
        self.assertEqual(self.read((self.start,),(self.dash,),(anchor(10,20),anchor(11,25))),())
        self.assertEqual(self.read((replace(self.start,key=key(9)),),(self.dash,),(anchor(10,20),)),())
        self.assertEqual(self.read((self.start,),(replace(self.dash,points=((32,100),(80,100))),),(anchor(10,20),)),())
    def test_continuation_hook_and_state(self):
        start=self.read((self.start,),(self.dash,),(anchor(10,20),))[0]
        gs=(glyph(2,2,10,3,5),glyph(3,3,15,3,10),glyph(4,4,25,3,5))
        strokes=(line(3,(32,100),(80,100),(7,7)),self.hook)
        end=self.read(gs,strokes,(anchor(11,20,3),),page=3)[0]
        self.assertTrue(end.continuation);self.assertTrue(end.closed)
        self.assertEqual(resolve_octave_chains((start,end),systems=((2,0),(3,0))).resolved,((start,end),))
        self.assertEqual(resolve_octave_chains((end,),systems=((2,0),(3,0))).unresolved,(end,))
        self.assertEqual(resolve_octave_chains((start,),systems=((2,0),(3,0))).unresolved,(start,))
        with self.assertRaises(ValueError):resolve_octave_chains((start,replace(end,page=4)),systems=((2,0),(4,0)))
        self.assertEqual(self.read(gs,strokes,(anchor(12,5,3),anchor(11,20,3)),page=3),())
    def test_closed_short_line_needs_hook(self):
        st=line(3,(32,100),(45,100))
        self.assertEqual(self.read((self.start,),(st,),(anchor(10,20),)),())
        seg=self.read((self.start,),(st,line(4,(45,100),(45,90))),(anchor(10,20),))
        self.assertEqual(len(seg),1);self.assertTrue(seg[0].closed)
    def test_conflicting_segments_not_resolved(self):
        st=line(3,(32,100),(45,100));hook=line(4,(45,100),(45,90))
        seg=self.read((self.start,),(st,hook),(anchor(10,20),))[0]
        other=replace(seg,line_source='line:5',octaves=1)
        r=resolve_octave_chains((seg,other),systems=((2,0),))
        self.assertEqual(r.resolved,());self.assertEqual(set(r.unresolved),{seg,other})
    def test_pitch_projection_preserves_spelling_and_pending(self):
        from smart_music_recognition.pitch_context import Pitch
        st=line(3,(32,100),(45,100));hook=line(4,(45,100),(45,90))
        a=anchor(10,20);b=anchor(11,40);c=anchor(12,60)
        seg=self.read((self.start,),(st,hook),(a,b,c))[0]
        read=resolve_octave_chains((seg,),systems=((2,0),))
        ps={(2,10):Pitch('F',3,1),(2,11):Pitch('B',2,-1),(2,12):Pitch('C',4,0)}
        result=octave_pitch_candidates(read,(a,b,c),ps,document=DOC)
        self.assertEqual([(r.head_id,r.written,r.sounding) for r in result],
                         [(10,ps[2,10],Pitch('F',2,1)),(11,ps[2,11],Pitch('B',1,-1))])
        self.assertEqual(octave_pitch_candidates(read,(b,c),ps,document=DOC),())
        pending=resolve_octave_chains((replace(seg,closed=False,hook_source=None),),systems=((2,0),))
        self.assertEqual(octave_pitch_candidates(pending,(a,b,c),ps,document=DOC),())
    def test_short_edge_fragment_requires_later_continuation(self):
        gs=(glyph(1,1,65,width=20),)
        seg=self.read(gs,(line(3,(87,100),(99,100)),),(anchor(10,75),))[0]
        self.assertFalse(seg.closed)
        self.assertEqual(resolve_octave_chains((seg,),systems=((2,0),)).resolved,())
        cont=replace(seg,page=3,line_source='line:4',continuation=True,closed=True,hook_source='line:5')
        self.assertEqual(resolve_octave_chains((seg,cont),systems=((2,0),(3,0))).resolved,((seg,cont),))
