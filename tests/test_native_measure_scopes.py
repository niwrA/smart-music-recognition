import unittest
from test_native_layout import fixture
from smart_music_recognition.native_layout import *
from smart_music_recognition.native_measure_scopes import *
from smart_music_recognition.vector_notes import PlacedHead,PositionEvidence
from test_glyph_relations import gm

class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.rules,self.staves,labels=fixture()
        self.layout=analyze_native_layout(self.rules,self.staves,labels,page=1)[0]
        self.own=bind_layout(self.layout,part_ids=('V1','V2','B','P'))
        self.scopes=propose_measure_scopes(self.layout,self.staves,self.rules,self.own,page_size=(300,280))
    def test_measure_and_part_fences(self):
        self.assertEqual(len(self.scopes),12)
        by={(s.part_id,s.measure):s for s in self.scopes}
        self.assertEqual(by['B',0].region[3],by['P',0].region[1])
        self.assertEqual(by['P',0].region[2],by['P',1].region[0])
        self.assertEqual(by['B',0].staffs,(2,3))
        self.assertEqual(len(by['B',0].annotation_lanes),3)
        self.assertTrue(set(by['P',0].structural_rules)&set(by['B',0].structural_rules))
    def test_ambiguous_heads_not_claimed(self):
        b=next(s for s in self.scopes if s.part_id=='B' and s.measure==1)
        def pos(i,m=1):return PositionEvidence(i,0,0,(),None,m,())
        def head(i,*ps):return PlacedHead(gm(i,'notehead.filled',(100,120,104,124),page=1),ps)
        heads=(head(1,pos(2)),head(2,pos(3),pos(4)),head(3,pos(4)),head(4,pos(2,2)))
        self.assertEqual(head_scope_claims(b,heads,self.own,document=heads[0].match.occurrence.key.document),('glyph:1',))

    def test_partial_pitch_not_counted_as_match(self):
        from smart_music_recognition.native_parity import compare_coverage_parity
        a={('B',1):1,('P',1):2};b={('B',1):2,('P',1):1}
        rp={('B',1):{('C',4):2},('P',1):{('D',4):1}}
        op={('B',1):{('C',4):1},('P',1):{('D',4):1}}
        x=compare_coverage_parity(a,b,op,rp,{('B',1):'complete-mask-candidate'},
                                  aligned_measures=(1,),part_ids=('B','P'),unresolved_source_heads=2)
        self.assertEqual(x.pitch_comparable,1)
        self.assertEqual(x.complete_visual_disagreements,1)
        self.assertEqual(x.comparisons[1].coverage_status,'not-audited')
        self.assertIsNone(x.comparisons[1].written_pitch_match)

    def test_event_claims_do_not_claim_competing_marks(self):
        from smart_music_recognition.native_events import NativeEventRead,NativeEvent,NativeHead,WrittenRhythm
        from smart_music_recognition.native_rests import NativeRestRead
        from fractions import Fraction
        b=next(s for s in self.scopes if s.part_id=='B' and s.measure==1)
        gs=[gm(i,'notehead.filled',(100,120,104,124),page=1).occurrence for i in (1,2,3)]
        rhythm=WrittenRhythm((Fraction(1),),(0,1),'filled-head-with-stem',(2,),(),(),(3,),())
        e=NativeEvent(1,2,1,100,(NativeHead(1,0,None,None,(),False),),'line:stem','up',rhythm)
        a=NativeEventRead(1,(e,),(),(3,),())
        result=event_scope_claims(b,a,NativeRestRead(1,()),glyphs=gs,document=gs[0].key.document)
        self.assertEqual(result,('glyph:1','glyph:2','line:stem'))

    def test_crossings_block_local_complete_scope_status(self):
        from types import SimpleNamespace
        a=self.scopes[0];b=self.scopes[3]
        result=lambda s: SimpleNamespace(page=s.page,document='local',region=s.region,scale=3,inventory=(SimpleNamespace(id='op:1'),),audit=SimpleNamespace(eligible=True))
        results=((a.id,result(a)),(b.id,result(b)))
        crossings=audit_source_crossings((a,b),results,structural_operation_ids=())
        self.assertEqual(crossings[0].kind,'cross-part')
        self.assertEqual(scope_coverage_status((a,b),results,crossings),
                         {a.id:'unresolved-crossing',b.id:'unresolved-crossing'})
        self.assertEqual(audit_source_crossings((a,b),results,structural_operation_ids=('op:1',)),())

    def test_part_group_cannot_alias_another_instrument_or_reverse_staffs(self):
        from dataclasses import replace
        for bindings in (
                tuple(replace(b,part_id='V1',part_staff=2) if b.part_id=='V2' else b for b in self.own.bindings),
                tuple(replace(b,part_staff=3-b.part_staff) if b.part_id=='B' else b for b in self.own.bindings)):
            with self.assertRaisesRegex(ValueError,'ordered complete'):
                propose_measure_scopes(self.layout,self.staves,self.rules,StaffOwnership(bindings),page_size=(300,280))

    def test_missing_and_duplicate_replays_do_not_certify_ownership(self):
        from types import SimpleNamespace as N
        a,b=self.scopes[:2]
        replay=lambda s: N(page=s.page,document='local',region=s.region,scale=3,
                            inventory=(N(id='op:1'),),audit=N(eligible=True))
        partial=((a.id,replay(a)),)
        with self.assertRaisesRegex(ValueError,'complete scope'):
            audit_source_crossings((a,b),partial,structural_operation_ids=())
        self.assertEqual(scope_coverage_status((a,b),partial,()),
                         {a.id:'unresolved-incomplete-page',b.id:'not-audited'})
        with self.assertRaisesRegex(ValueError,'distinct matching page'):
            audit_source_crossings((a,b),partial+partial,structural_operation_ids=())
        with self.assertRaisesRegex(ValueError,'distinct matching page'):
            audit_source_crossings((a,a),partial,structural_operation_ids=())
        repeated=replay(a);repeated.inventory+=repeated.inventory
        with self.assertRaisesRegex(ValueError,'regional inventory'):
            audit_source_crossings((a,b),((a.id,repeated),(b.id,replay(b))),structural_operation_ids=())
        changed=replay(b);changed.inventory=(N(id='op:1',operator='different'),)
        with self.assertRaisesRegex(ValueError,'changed across scopes'):
            audit_source_crossings((a,b),((a.id,replay(a)),(b.id,changed)),structural_operation_ids=())
