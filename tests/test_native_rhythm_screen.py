import unittest
from dataclasses import replace
from fractions import Fraction as F
from types import SimpleNamespace
from test_glyph_relations import gm,staff
from smart_music_recognition.native_rhythm_screen import *
from smart_music_recognition.native_measure_scopes import MeasureScope,SourceCrossing
from smart_music_recognition.native_pdf_inventory import PaintOperation,RegionReplay
from smart_music_recognition.native_coverage import CoverageAudit
from smart_music_recognition.native_events import NativeEventRead,NativeEvent,NativeHead,WrittenRhythm
from smart_music_recognition.native_rests import read_native_rests,RestInterval,NativeRestRead

class RhythmScreenTests(unittest.TestCase):
    def setUp(self):
        self.scope=MeasureScope(2,0,'P',(0,),1,(10,0,180,60),(),())
        self.mark=gm(1,'notehead.filled',(20,26,32,34))
        self.event=NativeEvent(2,0,1,20,(NativeHead(1,0,None,None,(),False),),'stem','up',
                 WrittenRhythm((F(1),F(1,2),F(1,4)),(0,1),'filled-head-with-stem',(),(),(),(),()))
        self.read=NativeEventRead(2,(self.event,),(),(),())
    def replay(self,marks):
        ops=tuple(PaintOperation(f'op:{m.operation_id}','Tj','text',(f'glyph:{m.operation_id}',)) for m in marks)
        a=CoverageAudit('complete-mask-candidate',0,0,(),(),'fixture')
        return RegionReplay(self.mark.occurrence.key.document,2,self.scope.region,3,ops,tuple(o.id for o in ops),a,0,1,('stem',))
    def screen(self,*,marks=None,read=None,rests=None,replay=None,crossings=(),cap=1):
        marks=(self.mark,) if marks is None else marks
        return screen_native_rhythm(self.scope,replay if replay is not None else self.replay(marks),
                  crossings,self.read if read is None else read,
                  NativeRestRead(2,()) if rests is None else rests,marks,capacity=cap,reference='original fixture')
    def test_exact_coverage_narrows_not_invents(self):
        r=self.screen()
        self.assertTrue(r.unique);self.assertEqual(r.durations,(F(1),))
        self.assertEqual(self.screen(cap=2).status,'no-complete-candidate')
        self.assertEqual(self.screen(replay=replace(self.replay((self.mark,)),accounted_rules=())).status,'unresolved-positive-source-membership')
        self.assertEqual(self.screen(marks=(self.mark,gm(2,'dot.augmentation',(34,24,36,26)))).status,'unresolved-event-membership')
        self.assertEqual(self.screen(read=replace(self.read,unresolved_heads=(1,))).status,'unresolved-event-membership')
    def test_incomplete_or_crossing_abstains(self):
        a=self.replay((self.mark,))
        self.assertEqual(self.screen(replay=replace(a,accounted=())).status,'unresolved-visual')
        c=SourceCrossing('op:1',(self.scope.id,'neighbor'),('P','Q'),'cross-part')
        self.assertEqual(self.screen(crossings=(c,)).status,'unresolved-crossing')
    def test_whole_rest_only(self):
        m=gm(2,'rest.whole',(60,23,70,28))
        reads=read_native_rests((m,),(staff(),),{0:(RestInterval(10,180,1,'fixture'),)},page=2)
        r=self.screen(marks=(m,),read=NativeEventRead(2,(),(),(),()),rests=reads,cap=3)
        self.assertTrue(r.unique);self.assertEqual(r.durations,(F(3),))
        self.assertEqual(self.screen(marks=(self.mark,m),rests=reads,cap=4).status,'unresolved-rest-membership')

    def test_parallel_staffs_joint_inventory_and_capacity(self):
        scope=replace(self.scope,staffs=(0,1))
        m2=gm(2,'notehead.filled',(20,46,32,54))
        e2=replace(self.event,staff=1,heads=(replace(self.event.heads[0],id=2),),stem='stem2')
        read=replace(self.read,events=(self.event,e2))
        replay=replace(self.replay((self.mark,m2)),accounted_rules=('stem','stem2'))
        def screen(r=read,p=replay,capacity=1):
            return screen_native_parallel_staffs(scope,p,(),r,NativeRestRead(2,()),(self.mark,m2),
                        capacity=capacity,spacing=10,reference='joint fixture')
        self.assertTrue(screen().unique)
        self.assertEqual(screen(capacity=2).status,'unresolved-staff-rhythm')
        self.assertEqual(screen(r=replace(read,events=(self.event,))).status,'unresolved-no-events')
        self.assertEqual(screen(p=replace(replay,accounted_rules=('stem',))).status,'unresolved-positive-source-membership')
        self.assertEqual(screen(r=replace(read,events=(self.event,replace(e2,x=45)))).status,
                         'unresolved-parallel-onset-geometry')

    def test_slash_must_not_pass_pitched_rhythm_screen(self):
        slash=gm(2,'notehead.slash',(80,20,92,40))
        self.assertEqual(self.screen(marks=(self.mark,slash)).status,'unsupported-rhythmic-slash')

    def test_tuplet_must_not_pass_ordinary_rhythm_screen(self):
        mark=gm(2,'tuplet.number',(80,20,92,40))
        self.assertEqual(self.screen(marks=(self.mark,mark)).status,'unsupported-tuplet')
