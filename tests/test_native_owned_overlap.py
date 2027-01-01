import unittest
from dataclasses import replace
from smart_music_recognition.native_owned_overlap import *
from smart_music_recognition.native_measure_scopes import MeasureScope, audit_source_crossings
from smart_music_recognition.native_pdf_inventory import RegionReplay, RegionRequest
from smart_music_recognition.native_coverage import CoverageAudit
from smart_music_recognition.native_rhythm_screen import screen_native_rhythm
from smart_music_recognition.native_events import NativeEventRead, NativeEvent, NativeHead, WrittenRhythm
from smart_music_recognition.native_rests import NativeRestRead
from test_glyph_relations import gm
from fractions import Fraction as F


class OwnedOverlapTests(unittest.TestCase):
    def setUp(self):
        self.a=MeasureScope(2,0,'A',(0,),1,(10,0,180,60),(),())
        self.b=MeasureScope(2,0,'B',(1,),1,(10,60,180,120),(),())
        self.atom=PaintOperation('op:1','Tj','text',('glyph:1',))
        self.local=PaintOperation('op:2','Tj','text',('glyph:2',))
        self.mark=gm(1,'notehead.filled',(20,53,32,63))
        self.local_mark=gm(2,'notehead.filled',(20,76,32,84))
        self.doc=self.mark.occurrence.key.document
        self.audit=CoverageAudit('complete-mask-candidate',0,0,(),(),'original fixture')
        self.ra=RegionReplay(self.doc,2,self.a.region,3,(self.atom,),('op:1',),self.audit,0,1)
        self.rb=RegionReplay(self.doc,2,self.b.region,3,(self.atom,self.local),('op:2',),
                        replace(self.audit,status='unresolved',unresolved_sources=('op:1',)),5,1,('stem',))
        self.scopes=(self.a,self.b)
        self.claims={self.a.id:('glyph:1',),self.b.id:('glyph:2',)}
        self.crossings=audit_source_crossings(self.scopes,self.results(),structural_operation_ids=())

    def results(self, a=None, b=None):
        return ((self.a.id,a or self.ra),(self.b.id,b or self.rb))

    def propose(self, results=None, claims=None, rules=None, scopes=None):
        return propose_owned_overlaps(scopes or self.scopes,results or self.results(),self.crossings,
                       claims or self.claims,rule_members=rules or {})

    def test_require_second_replay_and_exclude_only_receiver(self):
        ps=self.propose()
        self.assertEqual(len(ps),1)
        self.assertEqual(ps[0].owner,self.a.id)
        reqs=(RegionRequest(self.a.id,self.a.region,('glyph:1',),'fixture'),
              RegionRequest(self.b.id,self.b.region,('glyph:2',),'fixture'))
        self.assertEqual(extend_overlap_requests(reqs,ps)[1].accepted_members,('glyph:1','glyph:2'))
        self.assertEqual(confirm_owned_overlaps(self.scopes,self.results(),self.crossings,ps).unresolved,self.crossings)
        b=replace(self.rb,accounted=('op:1','op:2'),audit=self.audit,differing_pixels=0)
        read=confirm_owned_overlaps(self.scopes,self.results(b=b),self.crossings,ps)
        self.assertFalse(read.unresolved)
        self.assertEqual(foreign_overlap_members(self.b,b,read),{'glyph:1'})
        self.assertEqual(foreign_overlap_members(self.a,self.ra,read),set())
        with self.assertRaises(ValueError):foreign_overlap_members(self.b,self.rb,read)
        with self.assertRaises(ValueError):foreign_overlap_members(self.b,replace(b,document='different'),read)

    def test_ambiguous_partial_structural_and_unaccounted(self):
        self.assertFalse(self.propose(claims={**self.claims,self.b.id:('glyph:1','glyph:2')}))
        self.assertFalse(self.propose(results=self.results(a=replace(self.ra,accounted=()))))
        compound=replace(self.atom,members=('glyph:1','glyph:3'))
        opaque=replace(self.atom,members=('opaque:1',))
        for atom in (compound,opaque):
            self.assertFalse(self.propose(results=self.results(a=replace(self.ra,inventory=(atom,)),
                                   b=replace(self.rb,inventory=(atom,self.local)))))
        self.assertFalse(self.propose(scopes=(replace(self.a,structural_rules=('line:4',)),self.b),
                                      rules={'line:4':'glyph:1'}))
        self.assertFalse(self.propose(results=self.results(b=replace(self.rb,inventory=(self.local,)))))
        self.assertFalse(self.propose(results=self.results(b=replace(self.rb,inventory=(replace(self.atom,operator='TJ'),self.local)))))

    def test_rhythm_membership_not_borrowed(self):
        b=replace(self.rb,accounted=('op:1','op:2'),audit=self.audit,differing_pixels=0)
        read=confirm_owned_overlaps(self.scopes,self.results(b=b),self.crossings,self.propose())
        event=NativeEvent(2,1,1,20,(NativeHead(2,0,None,None,(),False),),'stem','up',
                     WrittenRhythm((F(1),F(1,2)),(0,1),'filled-head-with-stem',(),(),(),(),()))
        def screen(e,overlap):
            return screen_native_rhythm(self.b,b,(),NativeEventRead(2,(e,),(),(),()),NativeRestRead(2,()),
                        (self.mark,self.local_mark),capacity=1,reference='fixture',owned_overlaps=overlap)
        self.assertTrue(screen(event,read).unique)
        self.assertEqual(screen(event,None).status,'unresolved-event-membership')
        self.assertEqual(screen(replace(event,heads=(replace(event.heads[0],id=1),)),read).status,
                         'unresolved-event-membership')

    def test_foreign_accidental_cannot_change_local_pitch(self):
        from types import SimpleNamespace
        from smart_music_recognition.native_pitch_screen import screen_native_pitch
        from smart_music_recognition.native_rhythm_screen import RhythmScreen
        from smart_music_recognition.pitch_context import Pitch, KeySignature
        b=replace(self.rb,accounted=('op:1','op:2'),audit=self.audit,differing_pixels=0)
        read=confirm_owned_overlaps(self.scopes,self.results(b=b),self.crossings,self.propose())
        mark=gm(1,'accidental.sharp',(10,53,18,63))
        h=NativeHead(2,0,Pitch('C',4,None),None,(),False)
        event=NativeEvent(2,1,1,20,(h,),'stem','up',
                     WrittenRhythm((F(1),),(0,),'fixture',(),(),(),(),()))
        fence=SimpleNamespace(page=2,staff=1,document=self.doc,
                   signature=SimpleNamespace(key=KeySignature(0),glyph_ids=()))
        def screen(e,overlap):
            rhythm=RhythmScreen('unique-ordinary-candidate',(e,),(F(1),),'fixture')
            return screen_native_pitch(self.b,b,rhythm,(mark,self.local_mark),fence,
                        reference='fixture',owned_overlaps=overlap)
        self.assertEqual(screen(event,None).status,'unresolved-accidental-membership')
        self.assertEqual(screen(event,read).pitches[0].pitch,Pitch('C',4,0))
        borrowed=replace(event,heads=(replace(h,explicit_accidental='sharp',accidental_sources=(1,)),))
        self.assertEqual(screen(borrowed,read).status,'unresolved-accidental-membership')

    def test_adjacent_bar_glyph_not_spanning_path(self):
        a=replace(self.a,region=(10,0,90,60))
        b=replace(a,measure=2,region=(90,0,180,60))
        ra=replace(self.ra,region=a.region)
        rb=replace(self.rb,region=b.region)
        scopes=(a,b);results=((a.id,ra),(b.id,rb))
        claims={a.id:('glyph:1',),b.id:('glyph:2',)}
        cs=audit_source_crossings(scopes,results,structural_operation_ids=())
        self.assertEqual(cs[0].kind,'cross-measure')
        self.assertFalse(propose_owned_overlaps(scopes,results,cs,claims,rule_members={}))
        ps=propose_owned_overlaps(scopes,results,cs,claims,rule_members={},allow_adjacent_measure=True)
        self.assertEqual(len(ps),1)
        rb2=replace(rb,accounted=('op:1','op:2'),audit=self.audit,differing_pixels=0)
        read=confirm_owned_overlaps(scopes,((a.id,ra),(b.id,rb2)),cs,ps)
        self.assertEqual(foreign_overlap_members(b,rb2,read),{'glyph:1'})
        path=replace(self.atom,kind='path',members=('paint:1',))
        res=((a.id,replace(ra,inventory=(path,))),(b.id,replace(rb,inventory=(path,self.local))))
        self.assertFalse(propose_owned_overlaps(scopes,res,cs,{a.id:('paint:1',),b.id:('glyph:2',)},
                          rule_members={},allow_adjacent_measure=True))
        far=replace(b,measure=3)
        fcs=audit_source_crossings((a,far),((a.id,ra),(far.id,rb)),structural_operation_ids=())
        self.assertFalse(propose_owned_overlaps((a,far),((a.id,ra),(far.id,rb)),fcs,
                         {a.id:('glyph:1',),far.id:('glyph:2',)},rule_members={},allow_adjacent_measure=True))
