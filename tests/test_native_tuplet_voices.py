import unittest
from dataclasses import replace
from fractions import Fraction as F
import test_native_polyphonic_screen as poly_fixtures
from smart_music_recognition.native_tuplets import BracketPlacement
from smart_music_recognition.native_tuplet_voices import search_native_tuplet_voices

class TupletVoicesTests(unittest.TestCase):
    def fixture(self):
        f=poly_fixtures.NativePolyphonicTests();f.setUp()
        # One sustained voice and a positively bracketed three-in-two group.
        es=(f.note(1,20,2,'down',6),f.note(2,20,1),f.note(3,40,1),f.note(4,60,1))
        p=BracketPlacement('scope',0,1,20,(21,22),(2,3,4),3,(2,4),((F(1),),)*3,'fixture')
        return es,p
    def test_interleaved_voice_exact_duration(self):
        es,p=self.fixture()
        r=search_native_tuplet_voices(es,(p,),2,spacing=10,reference='fixture')
        self.assertEqual(r.status,'unique')
        q=r.paths[0];self.assertEqual(q.timeline.voices,2)
        self.assertEqual(q.written,(F(2),F(1),F(1),F(1)))
        self.assertEqual(tuple(t.duration for t in q.timeline.events),(F(2),F(2,3),F(2,3),F(2,3)))
        self.assertEqual(tuple(t.onset for t in q.timeline.events),(F(0),F(0),F(2,3),F(4,3)))
        self.assertEqual(q.groups[0].normal,2)
        self.assertEqual(tuple(t.event for t in q.timeline.events),es)
    def test_guarded_membership_and_budget(self):
        es,p=self.fixture()
        def run(ps=(p,),budget=50000):return search_native_tuplet_voices(es,ps,2,spacing=10,reference='fixture',max_nodes=budget)
        self.assertEqual(run((replace(p,event_glyphs=(1,3,99)),)).status,'unresolved-group-membership')
        self.assertEqual(run((p,p)).status,'unresolved-group-membership')
        self.assertEqual(run((replace(p,normal_options=(4,)),)).status,'no-complete-candidate')
        self.assertEqual(run(budget=2).status,'truncated')
    def test_cannot_interleave_other_events_in_group_voice(self):
        es,p=self.fixture()
        e=replace(es[2],x=30,heads=(replace(es[2].heads[0],id=5),),stem='extra')
        r=search_native_tuplet_voices(es+(e,),(p,),2,spacing=10,reference='fixture')
        self.assertEqual(r.status,'no-complete-candidate')

    def test_scoped_replay_and_document_membership(self):
        import test_native_tuplet_screen as fixtures
        from smart_music_recognition.native_tuplet_voices import screen_native_polyphonic_tuplets
        a=fixtures.TupletScreenTests().fixture()
        r=screen_native_polyphonic_tuplets(**a)
        self.assertTrue(r.unique)
        self.assertEqual(r.candidates[0][0].timeline.voices,1)
        self.assertEqual(r.candidates[0][0].written,(F(1),)*3)
        p=a['placements'][0]
        self.assertEqual(screen_native_polyphonic_tuplets(**(a|{'placements':(replace(p,document='wrong'),)})).status,'unresolved-tuplet-placement')
        self.assertEqual(screen_native_polyphonic_tuplets(**(a|{'replay':replace(a['replay'],accounted=())})).status,'unresolved-visual')

    def test_bracket_ink_cannot_be_reused_as_other_notation(self):
        es,p=self.fixture()
        chord=replace(es[0],heads=es[0].heads+(replace(es[0].heads[0],id=p.numeral,step=8),))
        dot=replace(es[0],rhythm=replace(es[0].rhythm,dot_sources=(p.numeral,)))
        flag=replace(es[0],rhythm=replace(es[0].rhythm,flag_sources=(p.numeral,)))
        accidental=replace(es[0],heads=(replace(es[0].heads[0],accidental_sources=(p.numeral,)),))
        beam=replace(es[0],rhythm=replace(es[0].rhythm,secondary_beams=(p.halves[0],)))
        for conflict in (chord,dot,flag,accidental,beam):
            with self.subTest(conflict=conflict):
                r=search_native_tuplet_voices((conflict,*es[1:]),(p,),2,spacing=10,reference='fixture')
                self.assertEqual((r.status,r.paths,r.nodes),('unresolved-group-membership',(),0))
