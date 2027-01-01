import unittest
from dataclasses import replace
from types import SimpleNamespace
from smart_music_recognition.native_spanning_annotations import *
from smart_music_recognition.native_pdf_inventory import PaintOperation,RegionReplay
from smart_music_recognition.native_coverage import CoverageAudit
from smart_music_recognition.native_measure_scopes import MeasureScope,SourceCrossing
from test_native_annotations import shape,D

class SpanTests(unittest.TestCase):
    def setUp(self):
        self.a=MeasureScope(1,0,'P',(0,),0,(-1,0,10,30),((-.55,5,9.55,18),),())
        self.b=MeasureScope(1,0,'P',(0,),1,(10,0,30,30),((10.45,5,29.55,18),),())
        self.path=shape(((20,10),(0,8),(0,8.5),(17.5,10.25),(0,12),(0,12.5),(20,10.5)))
        self.scopes=(self.a,self.b)
    def propose(self,scopes=None):
        return propose_annotation_spans(self.scopes if scopes is None else scopes,(SimpleNamespace(spacing=3),),(),(self.path,),document=D,page=1)
    def replay(self,scope,op,accounted=True):
        return RegionReplay(D,1,scope.region,3,(op,),(op.id,) if accounted else (),
                            CoverageAudit('complete-mask-candidate',0,0,(),(),'fixture'),0,1)
    def test_span_positive_and_atomic(self):
        cs=self.propose();self.assertEqual(len(cs),1)
        self.assertEqual(spanning_scope_claims(self.a,cs,document=D),('paint:1',))
        op=PaintOperation('o','f','path',('paint:1',))
        cross=SourceCrossing('o',(self.a.id,self.b.id),('P',),'cross-measure')
        def read(p,accounted=True):
            rows=((self.a.id,self.replay(self.a,p)),(self.b.id,self.replay(self.b,p,accounted)))
            return classify_annotation_crossings(self.scopes,rows,(cross,),cs)
        self.assertEqual(read(op).explained,(cross,))
        self.assertEqual(read(op,False).unresolved,(cross,))
        self.assertEqual(read(replace(op,members=('paint:1','glyph:2'))).unresolved,(cross,))
    def test_local_stroke_pair_and_missing_lane(self):
        strokes=(('line:1',((11,10),(28,8)),.3),('line:2',((11,10),(28,12)),.3))
        # A valid local pair does not require the neighboring lane.
        cs=propose_annotation_spans((replace(self.a,annotation_lanes=()),self.b),(SimpleNamespace(spacing=3),),(),(),document=D,page=1,strokes=strokes)
        self.assertEqual(len(cs),1)
        self.assertEqual(cs[0].scope_ids,(self.b.id,))
        self.assertEqual(spanning_scope_claims(self.b,cs,document=D),('line:1','line:2'))
        # Joining a lane across an actual missing interval is prohibited.
        c=replace(self.b,measure=2,region=(30,0,50,30),annotation_lanes=((30.45,5,49.55,18),))
        middle=replace(self.b,annotation_lanes=())
        self.assertFalse(propose_annotation_spans((self.a,middle,c),(SimpleNamespace(spacing=3),),(),(self.path,),document=D,page=1))
    def test_competing_roles_are_not_claimed(self):
        a=self.propose()[0]
        self.assertFalse(exclusive_annotation_spans((a,replace(a,role='unresolved-linear-connection'))))
    def test_part_and_lane_fences(self):
        self.assertFalse(self.propose((self.a,replace(self.b,part_id='Q'))))
        self.assertFalse(self.propose((self.a,replace(self.b,annotation_lanes=()))))
        cs=self.propose()
        op=PaintOperation('o','f','path',('paint:1',))
        cross=SourceCrossing('o',(self.a.id,self.b.id),('P','Q'),'cross-part')
        rows=((self.a.id,self.replay(self.a,op)),(self.b.id,self.replay(self.b,op)))
        self.assertEqual(classify_annotation_crossings(self.scopes,rows,(cross,),cs).unresolved,(cross,))

    def test_embedded_dynamic_spans_and_exclusive_lane(self):
        from smart_music_recognition.glyph_evidence import GlyphMatch
        from test_native_annotations import glyph
        g=replace(glyph(11,'\ue522',8),origin=(8,12))
        m=GlyphMatch(g,'preferred','dynamic.f',(),g.outline_box)
        def propose(scopes,mark=m):
            return propose_annotation_spans(scopes,(SimpleNamespace(spacing=3),),(),(),
                              document=D,page=1,dynamic_matches=(mark,))
        spans=propose(self.scopes)
        self.assertEqual(len(spans),1)
        self.assertEqual(spans[0].role,'dynamic:f')
        self.assertEqual(spans[0].scope_ids,(self.a.id,self.b.id))
        self.assertFalse(propose((self.a,replace(self.b,part_id='Q'))))
        local=replace(m,box=(12,8,16,12))
        self.assertEqual(propose(self.scopes,local)[0].scope_ids,(self.b.id,))

    def test_performance_label_local_and_spanning(self):
        from test_native_annotations import glyph
        gs=[replace(glyph(i+1,c,2+4*i),origin=(2+4*i,12)) for i,c in enumerate('SOLI')]
        kw=dict(document=D,page=1,text_font_objects=(1,))
        out=propose_annotation_spans(self.scopes,(SimpleNamespace(spacing=3),),gs,(),**kw)
        self.assertEqual(len(out),1);self.assertEqual(out[0].role,'performance:SOLI')
        self.assertEqual(out[0].scope_ids,(self.a.id,self.b.id))
        self.assertFalse(propose_annotation_spans((self.a,replace(self.b,part_id='Q')),(SimpleNamespace(spacing=3),),gs,(),**kw))
