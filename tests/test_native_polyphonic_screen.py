import unittest
from dataclasses import replace
from fractions import Fraction as F
import test_native_rhythm_screen as fixtures
from smart_music_recognition.native_polyphonic_screen import *
from smart_music_recognition.native_events import NativeHead,WrittenRhythm
from smart_music_recognition.native_rests import NativeRestRead
from smart_music_recognition.native_ornaments import WholeStack,WholeStackRead
from smart_music_recognition.native_polyphonic_screen import _group_aligned_wholes

class NativePolyphonicTests(unittest.TestCase):
    def setUp(self):
        f=fixtures.RhythmScreenTests();f.setUp();self.f=f
    def note(self,i,x,d,direction='up',step=0):
        e=self.f.event
        return replace(e,x=x,heads=(NativeHead(i,step,None,None,(),False),),
                       stem=f'stem:{i}',direction=direction,
                       rhythm=WrittenRhythm((F(d),),(0,),'original',(),(),(),(),()))
    def test_exact_two_voice_path_modulo_names(self):
        es=(self.note(1,20,4,'down',6),self.note(2,20,1),self.note(3,35,1),
            self.note(4,50,1),self.note(5,65,1))
        r=search_native_staff_voices(es,4,spacing=10)
        self.assertEqual(r.status,'unique')
        self.assertEqual(r.paths[0].voices,2)
        by={e.event.head_ids[0]:(e.voice,e.onset,e.duration) for e in r.paths[0].events}
        self.assertEqual(by[1][1:],(F(0),F(4)))
        self.assertEqual([by[i][1] for i in (2,3,4,5)],[0,1,2,3])
        self.assertEqual(len({by[i][0] for i in (2,3,4,5)}),1)
    def test_ambiguity_not_hidden_by_identical_stem_directions(self):
        es=(self.note(1,20,2),self.note(2,20,2,'down',6),
            self.note(3,50,2),self.note(4,50,2,'down',6))
        r=search_native_staff_voices(es,4,spacing=10)
        self.assertEqual(r.status,'ambiguous')
        self.assertEqual(len(r.paths),2)
        self.assertEqual(search_native_staff_voices(es,4,spacing=10,max_nodes=2).status,'truncated')
    def test_not_invent_voice_padding_or_distant_simultaneity(self):
        es=(self.note(1,20,4,'down'),self.note(2,45,4))
        self.assertEqual(search_native_staff_voices(es,4,spacing=10).status,'no-complete-candidate')
        es=(self.note(1,20,2),self.note(2,40,1))
        self.assertEqual(search_native_staff_voices(es,4,spacing=10).status,'no-complete-candidate')
    def test_beam_links_distinguish_voices(self):
        a,b,c,d=(self.note(1,20,2),self.note(2,20,2,'down',6),
                 self.note(3,50,2),self.note(4,50,2,'down',6))
        def beam(e):return replace(e,rhythm=replace(e.rhythm,primary_beams=(10,),primary_members=((10,(a.stem,c.stem)),)))
        r=search_native_staff_voices((beam(a),b,beam(c),d),4,spacing=10)
        self.assertEqual(r.status,'unique')
        self.assertEqual(r.paths[0].events[0].voice,r.paths[0].events[2].voice)
    def test_whole_stack_grouping_is_source_preserving_and_conditional(self):
        def whole(i,step):
            e=self.note(i,20,4,step=step)
            return replace(e,stem=None,direction=None,rhythm=replace(e.rhythm,basis='whole-head'))
        es=(whole(1,0),whole(2,2),whole(3,4))
        stack=WholeStack(2,0,1,(1,2,3),20,(18,15,28,40),(0,2,4))
        read=WholeStackRead((stack,),(),())
        grouped,ids=_group_aligned_wholes(es,read,())
        self.assertEqual(ids,((1,2,3),))
        self.assertEqual(len(grouped),1)
        self.assertEqual(grouped[0].head_ids,(1,2,3))
        self.assertIn('provisional',grouped[0].group_reference)
        self.assertEqual(_group_aligned_wholes(es,read,((1,2,3),)),(es,()))
        self.assertEqual(_group_aligned_wholes(es,replace(read,unresolved_heads=(2,)),()),(es,()))
    def test_prepared_scope_guard(self):
        f=self.f
        r=screen_native_polyphony(f.scope,f.replay((f.mark,)),(),f.read,NativeRestRead(2,()),(f.mark,),
                    capacity=1,spacing=10,reference='fixture')
        self.assertTrue(r.unique)
        p=replace(f.replay((f.mark,)),accounted=())
        self.assertEqual(screen_native_polyphony(f.scope,p,(),f.read,NativeRestRead(2,()),(f.mark,),
                    capacity=1,spacing=10,reference='fixture').status,'unresolved-visual')

    def test_candidate_projection_preserves_sources_and_refuses_export(self):
        from smart_music_recognition.native_score import StaffOwnership,StaffBinding,validate_part_measure
        from smart_music_recognition.native_pitch_screen import PitchScreen
        from smart_music_recognition.native_pitch import EffectivePitch
        from smart_music_recognition.pitch_context import Pitch
        a=self.note(1,20,1);b=self.note(2,20,1,'down',3)
        p=Pitch('C',4,0);q=Pitch('E',4,0)
        a=replace(a,heads=(replace(a.heads[0],pitch=p),))
        b=replace(b,heads=(replace(b.heads[0],pitch=q),))
        r=search_native_staff_voices((a,b),1,spacing=10)
        self.assertEqual(r.status,'unique')
        poly=PolyphonicScreen('unique-polyphonic-candidate',((r.paths[0],),),'fixture')
        ps=PitchScreen('unique-pitch-candidate',(EffectivePitch(1,p,'fixture'),EffectivePitch(2,q,'fixture')),'fixture')
        own=StaffOwnership((StaffBinding(2,0,0,'P',1,'fixture'),))
        m=project_polyphonic_candidate(self.f.scope,poly,ps,own,measure_number='1',capacity=1,reference='fixture')
        self.assertEqual(m.onset_basis,'geometry-provisional')
        self.assertEqual({e.source.head_ids for e in m.events},{(1,),(2,)})
        self.assertEqual(len(m.voices),2)
        with self.assertRaises(ValueError):validate_part_measure(m)
        with self.assertRaises(ValueError):project_polyphonic_candidate(self.f.scope,poly,replace(ps,pitches=ps.pitches[:1]),own,measure_number='1',capacity=1,reference='fixture')

class DisplacedWholeChordTests(unittest.TestCase):
    def setUp(self):
        from smart_music_recognition.native_ornaments import propose_whole_stacks
        from smart_music_recognition.vector_notes import place_vector_heads
        from smart_music_recognition.vector_evidence import BarBoundary,Rule
        from test_glyph_relations import gm,staff
        from smart_music_recognition.native_events import assemble_native_events,apply_native_rhythm_coverage,RhythmCoverage
        sf=staff()
        heads=[gm(1,"notehead.whole",(30,-9,48,1)),gm(2,"notehead.whole",(47,-14,65,-4)),
               gm(3,"notehead.whole",(47,10,65,20))]
        # staff top 10; heads align to steps -3,-4,+1.
        rules=(Rule(26,0,69,0,"wide",.6),Rule(43,-10,69,-10,"upper",.6))
        bs={0:(BarBoundary(0,(),"left"),BarBoundary(200,(),"right"))}
        self.heads=place_vector_heads(heads,rules,[sf],page=2,boundaries=bs)
        self.read=propose_whole_stacks(self.heads,[sf],page=2)
        es=assemble_native_events(self.heads,page=2).events
        self.events=tuple(apply_native_rhythm_coverage(e,RhythmCoverage(2,e.staff,0,e.head_ids,e.rest_id,True,True,"fixture coverage")) for e in es)

    def test_isolated_wide_ledger_pair_groups_without_losing_heads(self):
        self.assertEqual(len(self.read.wide_ledger_links),1)
        link=self.read.wide_ledger_links[0]
        self.assertEqual(link.anchor_heads,(1,2))
        self.assertEqual(link.ledger_sources,("wide",))
        result,groups=_group_aligned_wholes(self.events,self.read,())
        self.assertEqual(groups,((2,1,3),))
        self.assertEqual(result[0].head_ids,(2,1,3))
        self.assertEqual(result[0].rhythm.durations,(F(4),))
        self.assertIn('shared ledger wide',result[0].group_reference)

    def test_missing_shared_evidence_opposed_or_extra_event_abstains(self):
        self.assertEqual(_group_aligned_wholes(self.events,replace(self.read,wide_ledger_links=()),()),(self.events,()))
        self.assertEqual(_group_aligned_wholes(self.events,self.read,((1,2),)),(self.events,()))
        e=self.events[0]
        extra=replace(e,heads=(replace(e.heads[0],id=4,step=5),),x=100)
        self.assertEqual(_group_aligned_wholes(self.events+(extra,),self.read,()),(self.events+(extra,),()))
        self.assertEqual(_group_aligned_wholes(self.events,replace(self.read,unresolved_heads=(3,)),()),(self.events,()))
