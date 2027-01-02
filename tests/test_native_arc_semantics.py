import unittest
from dataclasses import replace
from fractions import Fraction as F
import test_native_arcs as arc_fixtures
from smart_music_recognition.native_arcs import read_native_arcs
from smart_music_recognition.native_arc_semantics import *
from smart_music_recognition.native_events import NativeEvent,NativeHead,WrittenRhythm
from smart_music_recognition.native_pitch import EffectivePitch
from smart_music_recognition.native_pdf_inventory import PaintOperation
from smart_music_recognition.native_coverage import CoverageAudit

class ArcSemanticTests(unittest.TestCase):
    def setUp(self):
        f=arc_fixtures.ArcTests();f.setUp()
        self.a,self.b=f.scopes;self.doc=f.doc
        self.link=read_native_arcs((f.arc,),f.heads,f.scopes,f.staves,document=f.doc,page=2)[0].preferred
    def measure(self,scope,rows,*,capacity=None,valid=True):
        events=[];pitches=[];ops=[PaintOperation('arc','f','path',(f'paint:{self.link.ribbon.operation_id}',)),PaintOperation('arc2','f','path',('paint:99',))]
        for i,x,d,p,basis,explicit in rows:
            h=NativeHead(i,0,replace(p,alter=None),explicit,(100+i,) if explicit else (),False) if p else None
            event=NativeEvent(scope.page,0,scope.measure,x,(h,) if h else (),None,None,
                  WrittenRhythm((F(d),),(0,),'original',(),(),(),(),()),rest_id=i if h is None else None)
            events.append(event);ops.append(PaintOperation(str(i),'Tj','text',(f'glyph:{i}',)))
            if h:pitches.append(EffectivePitch(i,p,basis))
        r=RegionReplay(self.doc,scope.page,scope.region,3,tuple(ops),tuple(o.id for o in ops) if valid else (),
                    CoverageAudit('complete-mask-candidate',0,0,(),(),'fixture'),0,1)
        rhythm=RhythmScreen('unique-ordinary-candidate',tuple(events),tuple(F(r[2]) for r in rows),'fixture')
        pitch=PitchScreen('unique-pitch-candidate' if pitches else 'rest-only',tuple(pitches),'fixture')
        return bind_arc_measure(scope,r,0,rhythm,pitch,capacity=sum(rhythm.durations) if capacity is None else capacity)
    def pair(self,p=Pitch('B',4,0),q=Pitch('B',4,0),basis='key-signature',explicit=None):
        a=self.measure(self.a,[(1,26,4,p,'explicit-accidental','natural' if p.alter==0 else 'sharp')])
        b=self.measure(self.b,[(2,76,4,q,basis,explicit)])
        return a,b
    def read(self,rows,link=None):
        return interpret_native_arcs((self.link if link is None else link,),rows)[0]
    def test_same_pitch_keeps_slur(self):
        r=self.read(self.pair())
        self.assertEqual(r.status,'tie-favored-ambiguous')
        self.assertEqual([a.kind for a in r.alternatives],['tie','slur'])
        self.assertEqual(r.favored.kind,'tie')
    def test_carry_is_conditional_not_mutation(self):
        a,b=self.pair(Pitch('B',4,1),Pitch('B',4,0))
        r=self.read((a,b))
        self.assertEqual(r.status,'tie-carry-ambiguous')
        self.assertIsNone(r.favored)
        self.assertEqual([a.right_pitch.alter for a in r.alternatives],[1,0])
        self.assertEqual(b.pitch.pitches[0].pitch.alter,0)
    def test_differing_explicit_pitch_and_rest(self):
        self.assertEqual(self.read(self.pair(Pitch('B',4,1),Pitch('B',4,0),'explicit-accidental','natural')).status,'slur-only-candidate')
        a,b=self.pair();p=Pitch('B',4,0)
        a=self.measure(self.a,[(1,26,3,p,'key-signature',None),(3,39,1,None,'',None)])
        self.assertEqual(self.read((a,b)).status,'slur-only-candidate')
    def test_missing_coverage_and_foreign_document(self):
        a,b=self.pair()
        self.assertEqual(self.read((a,)).status,'unresolved-voice-coverage')
        self.assertEqual(self.read((a,replace(b,document='different'))).status,'unresolved-voice-coverage')
        self.assertIsNone(self.measure(self.a,[(1,26,4,Pitch('B',4,0),'key-signature',None)],valid=False))
    def test_voice_adjacency_can_refine_visual_only_prior(self):
        l=replace(self.link,alternatives=('slur',))
        self.assertEqual(self.read(self.pair(),l).status,'tie-favored-ambiguous')
    def test_carry_chain_remains_unresolved(self):
        a,b=self.pair(Pitch('B',4,1),Pitch('B',4,0))
        c=replace(self.b,measure=2,region=(100,0,150,100))
        third=self.measure(c,[(3,126,4,Pitch('B',4,0),'key-signature',None)])
        l=replace(self.link,ribbon=replace(self.link.ribbon,operation_id=99),left_head=2,right_head=3,measures=(1,2),
                  span=replace(self.link.span,members=('paint:99',),scope_ids=(self.b.id,c.id)))
        r=interpret_native_arcs((l,self.link),(a,b,third))
        self.assertEqual(r[0].status,'unresolved-chain-pitch')
        self.assertEqual(r[1].status,'tie-carry-ambiguous')
    def test_source_membership_required(self):
        a,b=self.pair()
        self.assertEqual(self.read((a,replace(b,source_members=frozenset()))).status,'unresolved-arc-source-membership')
    def test_competing_ties_do_not_favor(self):
        a,b=self.pair()
        l=replace(self.link,ribbon=replace(self.link.ribbon,operation_id=99),span=replace(self.link.span,members=('paint:99',)))
        reads=interpret_native_arcs((self.link,l),(a,b))
        self.assertTrue(all(r.status=='competing-tie-links' and r.favored is None for r in reads))
