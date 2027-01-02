import unittest
from dataclasses import replace
from fractions import Fraction as F
from test_glyph_relations import gm,staff
from smart_music_recognition.native_events import NativeEventRead,NativeEvent,NativeHead,WrittenRhythm
from smart_music_recognition.native_rests import read_native_rests,RestInterval
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.native_pdf_inventory import PaintOperation,RegionReplay
from smart_music_recognition.native_coverage import CoverageAudit
from smart_music_recognition.native_tuplets import BracketPlacement
from smart_music_recognition.native_tuplet_screen import screen_native_tuplet_measure


class TupletScreenTests(unittest.TestCase):
    def fixture(self):
        scope=MeasureScope(2,0,'P',(0,),1,(0,0,180,80),(),())
        marks=(gm(1,'rest.quarter',(20,20,28,40)),
               gm(2,'notehead.filled',(50,26,62,34)),
               gm(3,'notehead.filled',(80,26,92,34)),
               gm(4,'tuplet.number',(50,1,55,8)))
        events=tuple(NativeEvent(2,0,1,x,(NativeHead(i,0,None,None,(),False),),f'stem{i}','up',
                    WrittenRhythm((F(1),F(1,2)),(0,1),'filled-head-with-stem',(),(),(),(),()))
                    for i,x in ((2,50),(3,80)))
        rest=read_native_rests(marks,(staff(),),{0:(RestInterval(10,110,1,'original fixture'),)},page=2)
        read=NativeEventRead(2,events,(),(),())
        ops=tuple(PaintOperation(f'op:{m.operation_id}','Tj','text',(f'glyph:{m.operation_id}',)) for m in marks)
        ops+=tuple(PaintOperation(f'path:{i}','f','path',(f'paint:{i}',)) for i in (10,11))
        audit=CoverageAudit('complete-mask-candidate',0,0,(),(),'fixture')
        replay=RegionReplay(marks[0].occurrence.key.document,2,scope.region,3,ops,tuple(o.id for o in ops),
                            audit,0,1,('stem2','stem3'))
        placement=BracketPlacement(scope.id,0,1,4,(10,11),(1,2,3),3,(2,4),tuple(e.rhythm.durations for e in (*rest.events,*events)),replay.document)
        return dict(scope=scope,replay=replay,crossings=(),event_read=read,rest_read=rest,matches=marks,
                    placements=(placement,),capacity=2,spacing=10,reference='original fixture')
    def test_exact_ratio_and_rest(self):
        a=self.fixture();r=screen_native_tuplet_measure(**a)
        self.assertTrue(r.unique)
        p=r.staffs[0].paths[0]
        self.assertEqual(p.written,(F(1),)*3);self.assertEqual(p.elapsed,(F(2,3),)*3)
        self.assertEqual(p.groups[0].normal,2)
        self.assertEqual(p.groups[0].glyphs,(1,2,3))
        self.assertEqual(screen_native_tuplet_measure(**(a|{'capacity':4})).staffs[0].paths[0].groups[0].normal,4)
        self.assertEqual(screen_native_tuplet_measure(**(a|{'capacity':3})).staffs[0].status,'no-complete-candidate')
    def test_bracket_and_inventory_exclusivity(self):
        a=self.fixture();p=a['placements'][0]
        self.assertEqual(screen_native_tuplet_measure(**(a|{'placements':(replace(p,document='foreign'),)})).status,'unresolved-tuplet-placement')
        r=screen_native_tuplet_measure(**(a|{'placements':(replace(p,halves=(10,99)),)}))
        self.assertEqual(r.status,'unresolved-bracket-source-membership')
        self.assertEqual(screen_native_tuplet_measure(**(a|{'placements':(p,p)})).status,'unresolved-tuplet-placement')
        self.assertEqual(screen_native_tuplet_measure(**(a|{'placements':(replace(p,event_glyphs=(1,3)),)})).staffs[0].status,'unresolved-tuplet-membership')
        replay=replace(a['replay'],accounted=())
        self.assertEqual(screen_native_tuplet_measure(**(a|{'replay':replay})).status,'unresolved-visual')
    def test_budget_is_not_uniqueness(self):
        a=self.fixture()
        self.assertEqual(screen_native_tuplet_measure(**a,max_nodes=2).staffs[0].status,'truncated')
    def test_no_ratio_outside_supplied_options(self):
        a=self.fixture();p=a['placements'][0]
        r=screen_native_tuplet_measure(**(a|{'placements':(replace(p,normal_options=(4,)),)}))
        self.assertEqual(r.staffs[0].status,'no-complete-candidate')
    def test_two_groups_with_competing_ratios_remain_ambiguous(self):
        from smart_music_recognition.native_tuplet_screen import _decode
        a=self.fixture();r=screen_native_tuplet_measure(**a);es=r.staffs[0].events
        more=tuple(replace(e,x=e.x+100,heads=tuple(replace(h,id=h.id+10) for h in e.heads),
                           rest_id=e.rest_id+10 if e.rest_id else None,stem=e.stem+'b' if e.stem else None) for e in es)
        p=a['placements'][0];q=replace(p,numeral=14,halves=(20,21),event_glyphs=(11,12,13))
        r=_decode(0,es+more,(p,q),F(6),'fixture',1000,128)
        self.assertEqual(r.status,'ambiguous');self.assertEqual(len(r.paths),2)
        self.assertEqual({tuple(g.normal for g in x.groups) for x in r.paths},{(2,4),(4,2)})

    def test_conditional_export_retains_written_and_elapsed(self):
        from smart_music_recognition.pitch_context import Pitch
        from smart_music_recognition.native_hybrid import from_tuplet_candidate,timing_rows
        a=self.fixture(); read=a['event_read']; pitch=Pitch('C',4,0)
        read=replace(read,events=tuple(replace(e,heads=tuple(replace(h,pitch=pitch) for h in e.heads)) for e in read.events))
        r=screen_native_tuplet_measure(**(a|{'event_read':read}))
        m=from_tuplet_candidate('1',a['scope'],r,document=a['replay'].document,pitches={2:pitch,3:pitch},reference='reviewed fixture')
        rows,_=timing_rows(m,F(2))
        self.assertEqual(tuple(x[2] for x in rows),(F(2,3),)*3)
        self.assertEqual(tuple(event.written for event in m.events),(F(1),)*3)
        self.assertFalse(m.events[0].pitches)
        with self.assertRaises(ValueError):
            from_tuplet_candidate('1',a['scope'],r,document=a['replay'].document,pitches={2:pitch},reference='incomplete')
