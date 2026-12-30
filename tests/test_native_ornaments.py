import unittest,tempfile,xml.etree.ElementTree as ET
from pathlib import Path
from dataclasses import replace
from fractions import Fraction as F
from test_glyph_relations import gm,staff
from test_native_pipeline import event,rest
from smart_music_recognition.native_ornaments import *
from smart_music_recognition.native_events import *
from smart_music_recognition.native_score import *
from smart_music_recognition.native_export import *
from smart_music_recognition.native_parity import *
from smart_music_recognition.polyphonic_evaluation import musicxml_poly_measure
from smart_music_recognition.vector_notes import PlacedHead,PositionEvidence,StemEvidence
from smart_music_recognition.vector_evidence import Rule
from smart_music_recognition.glyph_relations import Attachment,GlyphRelation

def head(i,x,step,sf=0,small=False,stem=None,whole=True):
    y=10+step*5
    m=gm(i,"notehead.whole" if whole else "notehead.filled",(x,y-3,x+12,y+3))
    if small:m=replace(m,occurrence=replace(m.occurrence,em_width=24,em_height=24))
    p=PositionEvidence(sf,step,0,(),Pitch("CDEFGAB"[step%7],4+step//7,0),0,
                       (StemEvidence("up",stem),) if stem else ())
    return PlacedHead(m,(p,))

class NativeOrnamentTests(unittest.TestCase):
    def setUp(self):
        self.stem=Rule(32,3,32,40,"stem",.6)
        self.slash=Rule(27,3,37,12,"slash",.7)
        self.hs=(head(1,20,2,small=True,stem=self.stem,whole=False),
                 head(2,20,4,small=True,stem=self.stem,whole=False),
                 head(3,40,0),head(4,40,2),head(5,54,3),head(6,54,5))
        flag=gm(7,"flag.eighth",(32,3,38,21))
        self.rel=(GlyphRelation(flag,(Attachment(0,0,(1,2),"stem",0,0),)),)
        self.staves=(staff(),staff())
        self.own=StaffOwnership((StaffBinding(2,0,0,"P",1,"RH fixture"),StaffBinding(2,0,1,"P",2,"LH fixture")))
    def groups(self):
        r=propose_whole_stacks(self.hs,self.staves,page=2)
        return r,tuple(ReviewedWholeGroup(s.head_ids,"reviewed original fixture") for s in r.stacks)
    def events(self):
        r,g=self.groups()
        v=assemble_native_events(self.hs,self.rel,page=2,whole_groups=g)
        # Exact negative mark coverage confirmed on fixture.
        return tuple(apply_native_rhythm_coverage(e,RhythmCoverage(2,e.staff,0,e.head_ids,e.rest_id,True,True,"fixture coverage")) for e in v.events)
    def proposals(self,es,rules=None):
        return propose_grace_groups(es,self.hs,(self.stem,self.slash) if rules is None else rules,self.staves,
                         normal_em_height={0:40},scale_reference="independent fixture head scale")
    def test_whole_stacks_and_adjacent_displacement_retained(self):
        a,b=self.groups()
        self.assertEqual([s.head_ids for s in a.stacks],[(3,4),(5,6)])
        self.assertEqual(a.adjacent_stacks,(((3,4),(5,6)),))
        es=self.events()
        self.assertEqual([e.head_ids for e in es],[(1,2),(3,4),(5,6)])
        self.assertEqual(es[1].rhythm.durations,(F(4),))
        with self.assertRaises(ValueError):assemble_native_events(self.hs,self.rel,page=2,whole_groups=(ReviewedWholeGroup((3,4),"a"),ReviewedWholeGroup((4,5),"b")))
        bad=replace(self.hs[-1],positions=(replace(self.hs[-1].position,staff=1),))
        with self.assertRaises(ValueError):assemble_native_events(self.hs[:-1]+(bad,),self.rel,page=2,whole_groups=(ReviewedWholeGroup((5,6),"cross-staff"),))
    def test_grace_candidate_positive_flag_slash_and_scale(self):
        es=self.events();p=self.proposals(es)[0]
        self.assertEqual(p.status,"slashed-grace-candidate")
        self.assertEqual(p.head_ids,(1,2));self.assertAlmostEqual(p.scale_ratio,.6)
        self.assertEqual(p.anchors,(source_id(es[1]),));self.assertEqual(p.written_options,(F(1,2),))
        self.assertEqual(self.proposals(es,(self.stem,))[0].status,"unresolved-small-note")
    def test_grace_solver_and_export_roundtrip(self):
        es=self.events();p=self.proposals(es)[0]
        lower=rest(20,1,40,duration=F(4))
        all_events=es+(lower,)
        # Two independent RH voices supported by review; LH one voice.
        voices=(VoiceSpec("1",(1,),F(4)),VoiceSpec("2",(1,),F(4)),VoiceSpec("3",(2,),F(4)))
        # Restrict to one reviewed merged whole-head group to exercise
        # exact two-voice solve; distinct equal-duration voices are
        # otherwise legitimately ambiguous.
        merged=assemble_native_events(self.hs,self.rel,page=2,whole_groups=(ReviewedWholeGroup((3,4,5,6),"reviewed displaced chord fixture"),)).events
        merged=tuple(apply_native_rhythm_coverage(e,RhythmCoverage(2,e.staff,0,e.head_ids,e.rest_id,True,True,"fixture coverage")) for e in merged)
        all_events=merged+(lower,)
        p=self.proposals(merged)[0]
        link=GraceLink(p.source,p.anchors[0],F(1,2),True,p.slash_sources,"reviewed fixture grace")
        kwargs=dict(part_id="P",measure_number="1",voices=(voices[0],voices[2]),scope_reference="complete original fixture",
                    spacing=10,columns=((source_id(merged[1]),source_id(lower)),))
        no=resolve_ornamented_parallel(all_events,self.own,proposals=(p,),review_reference="fixture",**kwargs)
        self.assertEqual(no.status,"unresolved-small-note")
        yes=resolve_ornamented_parallel(all_events,self.own,proposals=(p,),grace_links=(link,),review_reference="fixture",**kwargs)
        self.assertEqual(yes.status,"complete-candidate")
        m=yes.measure
        self.assertEqual(len(m.graces),1);self.assertEqual(m.graces[0].duration,0)
        self.assertEqual(len(m.events),2);self.assertEqual(m.events[0].duration,4)
        part=ExportPart("P","Pno.",("treble-clef","bass-clef"),0,(4,4),(m,))
        xml=musicxml_bytes((part,),measure_numbers=("1",),expected_part_ids=("P",),scope_reference="fixture")
        root=ET.fromstring(xml);ns=root.findall(".//note")
        self.assertEqual(sum(n.find("grace") is not None for n in ns),2)
        self.assertTrue(all(n.find("duration") is None for n in ns[:2]))
        self.assertEqual(ns[1].find("grace").get("slash"),"yes")
        self.assertIsNotNone(ns[1].find("chord"))
        with tempfile.TemporaryDirectory() as d:
            fp=Path(d)/"score.musicxml";fp.write_bytes(xml)
            reference=musicxml_poly_measure(fp,part_id="P",measure_number="1")
            self.assertTrue(compare_polyphonic(reference,owned_poly_events(m)).exact_measure)
        with self.assertRaises(ValueError):
            resolve_ornamented_parallel(all_events,self.own,proposals=(p,),grace_links=(replace(link,anchor=source_id(lower)),),review_reference="fixture",**kwargs)
        with self.assertRaises(ValueError):validate_part_measure(replace(m,graces=(replace(m.graces[0],onset=F(1)),)))
    def test_grace_reference_order_and_duration_distinct(self):
        g=PolyEvent("1",0,0,(PolyHead(1,Pitch("D",4,0)),),None,True,1,True,0)
        h=replace(g,written_duration=F(1,2))
        self.assertFalse(compare_polyphonic((g,),(h,)).exact_measure)
        with self.assertRaises(ValueError):replace(g,duration=1)
    def test_same_staff_voice_constraints_are_explicit_and_leave_unreviewed_symmetry(self):
        es=self.events();p=self.proposals(es)[0]
        lower=rest(20,1,40,duration=F(4))
        all_events=es+(lower,)
        link=GraceLink(p.source,p.anchors[0],F(1,2),True,p.slash_sources,"fixture grace")
        kwargs=dict(part_id="P",measure_number="1",voices=(VoiceSpec("1",(1,),4),VoiceSpec("2",(1,),4),VoiceSpec("3",(2,),4)),
                    scope_reference="complete fixture",spacing=10,columns=((source_id(es[1]),source_id(es[2]),source_id(lower)),))
        r=resolve_ornamented_parallel(all_events,self.own,proposals=(p,),grace_links=(link,),review_reference="fixture",**kwargs)
        self.assertEqual(r.status,"ambiguous")
        r=resolve_ornamented_parallel(all_events,self.own,proposals=(p,),grace_links=(link,),review_reference="fixture",
               voice_constraints={source_id(es[1]):("1",),source_id(es[2]):("2",)},voice_reference="reviewed voice assignment",**kwargs)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual(r.measure.graces[0].voice,"1")
        self.assertEqual([e.voice for e in r.measure.events],["1","2","3"])
        with self.assertRaises(ValueError):
            resolve_ornamented_parallel(all_events,self.own,proposals=(p,),grace_links=(link,),review_reference="fixture",
               voice_constraints={source_id(es[1]):("1",)},**kwargs)
    def test_displaced_stacks_propose_both_onset_placements(self):
        es=self.events();p=self.proposals(es)[0];stacks,_=self.groups()
        q=propose_displaced_onsets(es,stacks,spacing=10,excluded_graces=(p.source,))
        self.assertEqual(len(q),2)
        self.assertEqual(len(q[0].columns),2)
        self.assertEqual(len(q[1].columns),1)
        self.assertEqual(q[1].displaced_pairs,((source_id(es[1]),source_id(es[2])),))
        self.assertEqual(propose_displaced_onsets(es,stacks,spacing=10,excluded_graces=(p.source,),max_hypotheses=1),())
