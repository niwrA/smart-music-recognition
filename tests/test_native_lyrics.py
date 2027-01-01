import unittest
from dataclasses import replace
from types import SimpleNamespace
from smart_music_recognition.glyph_evidence import GlyphKey, GlyphOccurrence, GlyphOutline
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.native_articulations import ArticulationAnchor
from smart_music_recognition.native_lyrics import calibrate_lyric_lane, read_native_lyrics, lyric_scope_claims

DOC = 'a'*64

def glyph(i, c, x, *, page=2, y=100, font=2):
    return GlyphOccurrence(page,i,GlyphKey(DOC,font,i),'text',c,(x,y),20,20,
                           GlyphOutline('b'*64,1,(0,-.5,.25,0)))

def scope(page, measure, left, right, part='voice'):
    return MeasureScope(page,0,part,(0,),measure, (left,10,right,120),(),())

def anchor(i,x,measure=0):
    return ArticulationAnchor(2,0,measure,(i,), (x-2,45,x+2,55), x,None,None)

class NativeLyricTests(unittest.TestCase):
    def setUp(self):
        self.staff = SimpleNamespace(bottom=60,spacing=10)
        self.scopes = (scope(2,0,0,50),scope(2,1,50,100))
        self.profile = calibrate_lyric_lane(
           [glyph(i,c,x,page=1) for i,c,x in ((1,'a',5),(2,'b',11),(3,'c',17))],
           self.staff, scope(1,0,0,50))
        self.gs = (glyph(1,'l',10),glyph(2,'a',16),glyph(3,'-',35),
                   glyph(4,'l',60),glyph(5,'a',66),glyph(6,'-',80))
        self.anchors = (anchor(20,15.5), anchor(21,65.5,1))

    def read(self,gs=None,anchors=None,scopes=None):
        return read_native_lyrics(self.profile,self.gs if gs is None else gs,
           self.scopes if scopes is None else scopes,(self.staff,),
           self.anchors if anchors is None else anchors,page=2,document=DOC)

    def test_literal_attached_tokens_and_bounded_hyphen(self):
        ts, ss = self.read()
        self.assertEqual([(t.text,t.head_ids,t.glyph_ids) for t in ts],
                         [('la',(20,),(1,2)),('la',(21,),(4,5))])
        self.assertEqual([(s.glyph_id,s.left_heads,s.right_heads) for s in ss],
                         [(3,(20,),(21,))])
        self.assertEqual(lyric_scope_claims(self.scopes[0],(ts,ss),document=DOC),
                         ('glyph:1','glyph:2','glyph:3'))
        self.assertEqual(lyric_scope_claims(self.scopes[1],(ts,ss),document=DOC),
                         ('glyph:4','glyph:5'))

    def test_ambiguity_or_missing_anchor(self):
        self.assertEqual(self.read(anchors=self.anchors+(anchor(22,16),)),((),()))
        self.assertEqual(self.read(anchors=self.anchors[:1]),((),()))

    def test_wrong_role_unknown_and_other_part(self):
        self.assertEqual(self.read(gs=self.gs+(glyph(7,None,13),)),((),()))
        self.assertEqual(self.read(gs=self.gs+(glyph(7,'x',13,font=3),)),((),()))
        self.assertEqual(self.read(scopes=(scope(2,0,0,50,'piano'),scope(2,1,50,100,'piano'))),((),()))
        self.assertEqual(self.read(gs=tuple(replace(g,origin=(g.origin[0],128)) for g in self.gs)),((),()))

    def test_no_invented_separator(self):
        ts,ss = self.read(gs=self.gs[:2]+self.gs[3:5])
        self.assertEqual(len(ts),2)
        self.assertEqual(ss,())

    def test_invalid_training_and_holdout(self):
        with self.assertRaises(ValueError):
            calibrate_lyric_lane([glyph(1,'a',5)]*3,self.staff,scope(2,0,0,50))
        with self.assertRaises(ValueError):
            read_native_lyrics(replace(self.profile,page=2),self.gs,self.scopes,
                               (self.staff,),self.anchors,page=2,document=DOC)
        with self.assertRaises(ValueError):
            read_native_lyrics(self.profile,self.gs,self.scopes,(self.staff,),
                               self.anchors,page=2,document='c'*64)

    def test_syllabic_requires_both_observed_neighbors(self):
        gs=(glyph(1,'a',5),glyph(2,'b',25),glyph(3,'-',35),
            glyph(4,'c',45),glyph(5,'-',55),glyph(6,'d',65),glyph(7,'e',85))
        anchors=(anchor(20,7.5),anchor(21,27.5),anchor(22,47.5),
                 anchor(23,67.5,1),anchor(24,87.5,1))
        ts,ss=self.read(gs=gs,anchors=anchors)
        self.assertEqual([t.syllabic for t in ts],[None,'begin','middle','end',None])
        self.assertEqual([s.glyph_id for s in ss],[3,5])
        ts,_=self.read(gs=gs,anchors=anchors[:-1])
        self.assertEqual([t.syllabic for t in ts],[None,'begin','middle',None])

    def test_repeated_separator_glyphs_and_exclusive_scopes(self):
        gs=(glyph(1,'a',5),glyph(2,'-',25),glyph(3,'-',35),
            glyph(4,'-',55),glyph(5,'b',75))
        anchors=(anchor(20,7.5),anchor(21,77.5,1))
        ts,ss=self.read(gs=gs,anchors=anchors)
        self.assertEqual(len(ts),2)
        self.assertEqual([(s.glyph_id,s.left_heads,s.right_heads) for s in ss],
                         [(2,(20,),(21,)),(3,(20,),(21,)),(4,(20,),(21,))])
        self.assertEqual(lyric_scope_claims(self.scopes[0],(ts,ss),document=DOC),
                         ('glyph:1','glyph:2','glyph:3'))
        self.assertEqual(lyric_scope_claims(self.scopes[1],(ts,ss),document=DOC),
                         ('glyph:4','glyph:5'))

    def test_repeated_separator_refuses_partial_or_overlapping_run(self):
        gs=(glyph(1,'a',5),glyph(2,'-',25),glyph(3,'-',48),glyph(4,'b',75))
        anchors=(anchor(20,7.5),anchor(21,77.5,1))
        ts,ss=self.read(gs=gs,anchors=anchors)
        self.assertEqual(len(ts),2)
        self.assertEqual(ss,())
        ts,ss=self.read(gs=(gs[0],gs[1],glyph(3,'-',27),gs[3]),anchors=anchors)
        self.assertEqual(ss,())
