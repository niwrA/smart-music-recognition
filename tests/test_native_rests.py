import unittest
from dataclasses import replace
from fractions import Fraction as F
from test_glyph_relations import gm,staff,place
from smart_music_recognition.native_events import assemble_native_events,native_monophonic_candidates
from smart_music_recognition.native_rests import RestInterval,read_native_rests,resolve_whole_measure_rest
from smart_music_recognition.vector_evidence import Rule

class NativeRestTests(unittest.TestCase):
    def setUp(self):
        self.sf=staff()
        self.body={0:[RestInterval(10,100,0,"reviewed body")]}
    def test_scoped_rest_placement(self):
        marks=[gm(1,"rest.quarter",(30,17,38,43)),gm(2,"rest.eighth",(50,18,58,43)),
               gm(3,"rest.whole",(70,23,80,28)),gm(4,"rest.quarter",(105,17,113,43))]
        r=read_native_rests(marks,[self.sf],self.body,page=2)
        self.assertEqual([e.rest_id for e in r.events],[1,2])
        self.assertEqual(r.events[0].kind,"rest")
        self.assertEqual(r.events[0].rhythm.durations,(F(3,2),F(1)))
        self.assertEqual(r.events[1].rhythm.base_options,(F(1,2),))
        self.assertEqual(r.unresolved,(3,4))
        self.assertEqual(r.placements[2].reason,"unresolved-whole-or-multimeasure-rest")
    def test_ambiguous_staves_and_header_excluded(self):
        m=gm(1,"rest.quarter",(30,17,38,43))
        r=read_native_rests([m],[self.sf,self.sf],{0:self.body[0],1:self.body[0]},page=2)
        self.assertEqual(len(r.placements[0].candidates),2)
        self.assertFalse(r.events)
        self.assertFalse(read_native_rests([m],[self.sf],{},page=2).events)
    def test_measure_solver_counts_rest_time(self):
        hs=place([gm(1,"notehead.filled",(20,26,32,34))],[Rule(32,5,32,30,"stem",.6)])
        note=replace(assemble_native_events(hs,page=2).events[0],measure=0)
        rest=read_native_rests([gm(2,"rest.quarter",(50,17,58,43))],[self.sf],self.body,page=2).events[0]
        r=native_monophonic_candidates([note,rest],F(3),scope_reference="complete note and rest fixture")
        self.assertEqual(r.status,"unique-bounded-candidate")
        self.assertEqual(r.paths[0].durations,(F(3,2),F(3,2)))
        with self.assertRaises(ValueError):native_monophonic_candidates([note,replace(rest,rest_id=1)],F(3),scope_reference="fixture")
    def test_whole_rest_uses_reviewed_measure_capacity(self):
        m=gm(1,"rest.whole",(30,23,40,28))
        p=read_native_rests([m],[self.sf],self.body,page=2).placements[0]
        self.assertIsNone(p.event)
        r=resolve_whole_measure_rest(p,F(3),scope_reference="complete 3/4 whole-rest bar")
        self.assertEqual(r.rhythm.durations,(F(3),))
        self.assertEqual(native_monophonic_candidates([r],F(3),scope_reference="reviewed").status,"unique-bounded-candidate")
        self.assertEqual(native_monophonic_candidates([r],F(4),scope_reference="reviewed").status,"unresolved-whole-rest-scope")
        extra=replace(r,x=r.x+20,rest_id=2)
        self.assertEqual(native_monophonic_candidates([r,extra],F(6),scope_reference="reviewed").status,"unresolved-whole-rest-scope")
        with self.assertRaises(ValueError):resolve_whole_measure_rest(p,F(3),scope_reference="")
        with self.assertRaises(ValueError):resolve_whole_measure_rest(replace(p,candidates=()),F(3),scope_reference="reviewed")

    def test_unresolved_rest_identity(self):
        m=gm(1,"rest.quarter",(30,17,38,43))
        m=replace(m,preferred=None,status="ambiguous",alternatives=(("rest.quarter",0.,1,1),("rest.eighth",0.,1,2)))
        r=read_native_rests([m],[self.sf],self.body,page=2)
        self.assertEqual(r.unresolved,(1,))

    def test_visual_whole_rest_claim_is_not_a_timed_event(self):
        from types import SimpleNamespace
        from smart_music_recognition.native_measure_scopes import visual_rest_scope_claims
        mark=gm(1,"rest.whole",(30,23,40,28))
        read=read_native_rests([mark],[self.sf],self.body,page=2)
        scope=SimpleNamespace(page=2,staffs=(0,),measure=0,region=(10,0,100,100))
        doc=mark.occurrence.key.document
        self.assertEqual(visual_rest_scope_claims(scope,read,document=doc),("glyph:1",))
        self.assertFalse(read.events)
        ambiguous=read_native_rests([mark],[self.sf,self.sf],{0:self.body[0],1:self.body[0]},page=2)
        self.assertEqual(visual_rest_scope_claims(scope,ambiguous,document=doc),())
        with self.assertRaises(ValueError):visual_rest_scope_claims(scope,read,document="another")
