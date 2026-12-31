import unittest
from dataclasses import replace
from fractions import Fraction as F
from test_glyph_relations import gm,staff
import test_native_ornaments as ornament_fixture
from test_native_pipeline import rest,event
from smart_music_recognition.native_ornaments import *
from smart_music_recognition.native_score import *
from smart_music_recognition.native_voice_evidence import *

class NativeVoiceEvidenceTests(unittest.TestCase):
    def setUp(self):
        fixture=ornament_fixture.NativeOrnamentTests();fixture.setUp()
        self.fixture=fixture
        self.es=fixture.events();self.stacks=fixture.groups()[0]
        self.own=fixture.own
        self.low=rest(20,1,40,duration=F(4))
        self.events=self.es+(self.low,)
        p=fixture.proposals(self.es)[0]
        self.link=GraceLink(p.source,p.anchors[0],F(1,2),True,p.slash_sources,"fixture reviewed grace")
        self.accents=(gm(50,"articulation.accent",(43,0,49,4)),
                      gm(51,"articulation.accent",(57,40,63,45)))
    def plans(self):
        p=propose_single_displaced_pair_plans(self.events,self.stacks,self.own,part_id="P",
                                             capacity=4,spacing=10,grace_links=(self.link,))
        self.assertEqual(p.status,"geometry-hypotheses")
        return p.plans
    def pairs(self,marks=None):
        rs=associate_whole_accents(self.accents if marks is None else marks,self.stacks.stacks,self.fixture.staves,page=2)
        return opposed_accent_pairs(self.stacks,rs)
    def test_accent_relation_and_split_preference(self):
        p=self.pairs()
        self.assertEqual(len(p),1)
        self.assertEqual((p[0].upper_heads,p[0].lower_heads,p[0].above_mark,p[0].below_mark),((3,4),(5,6),50,51))
        r=rank_native_plans(self.plans(),self.own,part_id="P",measure_number="1",spacing=10,
                            scope_reference="source fixture",opposed_pairs=p)
        self.assertEqual(r.status,"preferred-evidence-candidate")
        self.assertEqual(r.preferred.plan_id,"parallel-stacks-2")
        self.assertEqual(r.preferred.structural_support,1)
        m=r.preferred.read.measure
        self.assertIsNotNone(m)
        self.assertEqual({source_id(e.source):e.voice for e in m.events}[source_id(self.es[1])],"1.upper")
        self.assertEqual(m.graces[0].voice,"1.upper")
        with self.assertRaises(ValueError):validate_part_measure(m)
        self.assertTrue(any(c.kind=="opposed-accents" for c in r.preferred.prior_contributions))
    def test_no_accents_no_automatic_selection(self):
        r=rank_native_plans(self.plans(),self.own,part_id="P",measure_number="1",spacing=10,scope_reference="fixture")
        self.assertEqual(r.status,"ambiguous")
        self.assertFalse(self.pairs(self.accents[:1]))
    def test_competing_accent_attachment_stays_ambiguous(self):
        a,b=self.stacks.stacks
        other=replace(a,staff=1,head_ids=(100,101))
        rs=associate_whole_accents(self.accents,(a,b,other),self.fixture.staves,page=2)
        self.assertEqual(len(rs[0].candidates),2)
        self.assertIsNone(rs[0].preferred)
        self.assertEqual(opposed_accent_pairs(self.stacks,rs),())
    def test_source_inventory_and_budget_guards(self):
        plans=self.plans()
        bad=replace(plans[0],events=plans[0].events[:-1])
        with self.assertRaises(ValueError):rank_native_plans((bad,plans[1]),self.own,part_id="P",measure_number="1",spacing=10,scope_reference="fixture")
        r=rank_native_plans(plans,self.own,part_id="P",measure_number="1",spacing=10,scope_reference="fixture",max_plans=1)
        self.assertEqual(r.status,"candidate-search-truncated")
    def test_continuity_is_weak_and_scoped(self):
        plans=self.plans()
        boundary=VoiceBoundary("P",3,"treble/bass",(("1.upper",1,F(1)),("1.lower",1,F(4))),"reviewed previous bar")
        r=rank_native_plans(plans,self.own,part_id="P",measure_number="4",spacing=10,scope_reference="fixture",
                            boundary=boundary,ordinal=4,context="treble/bass")
        self.assertEqual(r.status,"ambiguous") # weak prior alone cannot choose structure
        self.assertTrue(any(c.kind=="preceding-measure" for p in r.candidates for c in p.prior_contributions))
        r=rank_native_plans(plans,self.own,part_id="P",measure_number="5",spacing=10,scope_reference="fixture",
                            boundary=boundary,ordinal=5,context="treble/bass")
        self.assertFalse(any(c.kind=="preceding-measure" for p in r.candidates for c in p.prior_contributions))
    def test_opposed_stems_rank_roles_only_for_simultaneous_events(self):
        up=event(101,0,20,"C",duration=F(4))
        down=replace(event(102,0,20,"E",duration=F(4)),direction="down")
        plan=InterpretationPlan("parallel",(up,down),(VoiceSpec("u",(1,),4),VoiceSpec("l",(1,),4)),
                                ((source_id(up),source_id(down)),),(VoiceRole("u",1,"upper"),VoiceRole("l",1,"lower")))
        r=rank_native_plans((plan,),self.own,part_id="P",measure_number="1",spacing=10,scope_reference="fixture")
        self.assertEqual(r.status,"unique-feasible-candidate")
        self.assertEqual(r.preferred.read.measure.events[0].voice,"u")
        self.assertTrue(any(c.kind=="opposed-stems" for c in r.preferred.prior_contributions))
    def test_unresolved_alternative_is_not_treated_as_impossible(self):
        p=self.plans()
        bad=replace(p[0],events=tuple(replace(e,rhythm=replace(e.rhythm,conflicts=("unknown mark",))) if e is self.es[1] else e for e in p[0].events))
        r=rank_native_plans((bad,*p[1:]),self.own,part_id="P",measure_number="1",spacing=10,
                            scope_reference="fixture",opposed_pairs=self.pairs())
        self.assertEqual(r.status,"unresolved-alternative-evidence")
        self.assertIsNone(r.preferred)
    def test_source_pitches_cannot_change_between_plans(self):
        p=self.plans()
        bad=replace(p[0],events=tuple(replace(e,heads=(replace(e.heads[0],step=99),)+e.heads[1:]) if e is self.es[1] else e for e in p[0].events))
        with self.assertRaises(ValueError):rank_native_plans((bad,p[1]),self.own,part_id="P",measure_number="1",spacing=10,scope_reference="fixture")
    def test_boundary_requires_reviewed_measure(self):
        r=rank_native_plans(self.plans(),self.own,part_id="P",measure_number="1",spacing=10,scope_reference="fixture",opposed_pairs=self.pairs())
        with self.assertRaises(ValueError):
            reviewed_voice_boundary(r.preferred.read.measure,ordinal=1,context="same clef",reference="not yet reviewed")
        plan=next(p for p in self.plans() if p.id=="displaced-merged-chord")
        reviewed=resolve_native_parallel(plan.events,self.own,part_id="P",measure_number="1",spacing=10,scope_reference="reviewed fixture",
                       columns=plan.columns,voices=plan.voices,grace_links=plan.grace_links).measure
        b=reviewed_voice_boundary(reviewed,ordinal=1,context="same clef",reference="reviewed fixture")
        self.assertEqual(b.part_id,"P");self.assertEqual(len(b.last_steps),1)
    def test_vertically_split_stack_requires_two_marks_and_unique_gap(self):
        # Original fixture: one x-column containing separated registers;
        # one displaced second fits lower component only.
        a=WholeStack(2,0,0,(1,2,3,4,5,6),40,(40,10,52,75),(-2,0,2,9,11,13))
        b=WholeStack(2,0,0,(7,),53,(53,64,65,70),(10,))
        read=WholeStackRead((a,b),((a.head_ids,b.head_ids),),())
        marks=(gm(50,"articulation.accent",(43,0,49,5)),gm(51,"articulation.accent",(43,79,49,85)))
        accent=associate_whole_accents(marks,read.stacks,self.fixture.staves,page=2)
        r=propose_vertical_stack_partitions(read,accent)
        self.assertEqual(len(r),1)
        self.assertEqual(r[0].evidence.upper_heads,(1,2,3))
        self.assertEqual(r[0].evidence.lower_heads,(4,7,5,6))
        self.assertEqual(r[0].gap_steps,7)
        self.assertEqual(r[0].displaced_heads,(7,))
        self.assertFalse(propose_vertical_stack_partitions(read,accent[:1]))
        normal=replace(a,steps=(-2,0,2,4,6,8))
        self.assertFalse(propose_vertical_stack_partitions(WholeStackRead((normal,b),read.adjacent_stacks,()),accent))
    def test_missing_bound_staff_is_not_silently_removed(self):
        r=propose_single_displaced_pair_plans(self.es,self.stacks,self.own,part_id="P",
                  capacity=4,spacing=10,grace_links=(self.link,))
        self.assertEqual(r.status,"unresolved-staff-coverage")

    def test_competing_stack_group_marks_block_merging(self):
        from types import SimpleNamespace
        st=self.stacks.stacks[0]
        a=SimpleNamespace(head_ids=st.head_ids)
        good=SimpleNamespace(preferred=a,candidates=(a,))
        unknown=SimpleNamespace(preferred=None,candidates=(a,))
        self.assertEqual(competing_whole_stack_groups(self.stacks,(good,)),())
        self.assertEqual(competing_whole_stack_groups(self.stacks,(good,good)),(st.head_ids,))
        self.assertEqual(competing_whole_stack_groups(self.stacks,(unknown,)),(st.head_ids,))
