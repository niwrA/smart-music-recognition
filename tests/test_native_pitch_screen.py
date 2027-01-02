import unittest
from dataclasses import replace
from types import SimpleNamespace
from fractions import Fraction as F
from test_glyph_relations import gm
import test_native_rhythm_screen as rhythm_fixtures
from smart_music_recognition.native_pitch_screen import *
from smart_music_recognition.native_rhythm_screen import RhythmScreen
from smart_music_recognition.pitch_context import Pitch,KeySignature

class PitchScreenTests(unittest.TestCase):
    def setUp(self):
        fixture=rhythm_fixtures.RhythmScreenTests();fixture.setUp()
        self.scope=fixture.scope;self.mark=fixture.mark;self.replay=fixture.replay
        h=replace(fixture.event.heads[0],pitch=Pitch('B',4,None))
        self.event=replace(fixture.event,heads=(h,))
        self.rhythm=RhythmScreen('unique-ordinary-candidate',(self.event,),(F(1),),'original')
        self.fence=SimpleNamespace(page=2,staff=0,document=self.mark.occurrence.key.document,
                  signature=SimpleNamespace(key=KeySignature(-1),glyph_ids=(99,)))
    def screen(self,marks=None,rhythm=None,fence=True):
        marks=(self.mark,) if marks is None else marks
        return screen_native_pitch(self.scope,self.replay(marks),self.rhythm if rhythm is None else rhythm,
                    marks,self.fence if fence else None,reference='original')
    def test_key_and_missing_key(self):
        x=self.screen();self.assertTrue(x.unique);self.assertEqual(x.pitches[0].pitch,Pitch('B',4,-1))
        self.assertEqual(self.screen(fence=False).status,'unresolved-key')
    def test_explicit_accidental_requires_membership(self):
        mark=gm(2,'accidental.natural',(12,20,18,40))
        self.assertEqual(self.screen(marks=(self.mark,mark)).status,'unresolved-accidental-membership')
        h=replace(self.event.heads[0],explicit_accidental='natural',accidental_sources=(2,))
        r=replace(self.rhythm,events=(replace(self.event,heads=(h,)),))
        x=self.screen(marks=(self.mark,mark),rhythm=r)
        self.assertEqual(x.pitches[0].pitch,Pitch('B',4,0))
    def test_conflict_abstains(self):
        h=replace(self.event.heads[0],accidental_conflict=True)
        r=replace(self.rhythm,events=(replace(self.event,heads=(h,)),))
        self.assertEqual(self.screen(rhythm=r).status,'unresolved-accidental-ownership')

    def test_parallel_staff_keys_are_separate(self):
        scope=replace(self.scope,staffs=(0,1))
        m2=gm(2,'notehead.filled',(20,46,32,54))
        e2=replace(self.event,staff=1,heads=(replace(self.event.heads[0],id=2),),stem='stem2')
        from smart_music_recognition.native_rhythm_screen import ParallelStaffScreen
        parallel=ParallelStaffScreen('unique-parallel-staff-candidate',
                 ((0,self.rhythm),(1,replace(self.rhythm,events=(e2,)))),'fixture')
        f2=SimpleNamespace(page=2,staff=1,document=self.fence.document,signature=SimpleNamespace(key=KeySignature(0),glyph_ids=()))
        r=screen_native_parallel_pitch(scope,self.replay((self.mark,m2)),parallel,(self.mark,m2),(self.fence,f2),reference='fixture')
        self.assertTrue(r.unique);self.assertEqual([p.pitch.alter for p in r.pitches],[-1,0])
        r=screen_native_parallel_pitch(scope,self.replay((self.mark,m2)),parallel,(self.mark,m2),(self.fence,),reference='fixture')
        self.assertEqual(r.status,'unresolved-key')

    def test_simultaneous_polyphonic_pitch_context(self):
        from smart_music_recognition.native_polyphonic_screen import (PolyphonicScreen,StaffVoicePath,TimedNativeEvent)
        m2=gm(2,'notehead.filled',(20,46,32,54))
        e2=replace(self.event,heads=(replace(self.event.heads[0],id=2,pitch=Pitch('C',5,None)),))
        path=StaffVoicePath(0,2,(TimedNativeEvent(self.event,0,F(0),F(1)),TimedNativeEvent(e2,1,F(0),F(1))))
        poly=PolyphonicScreen('unique-polyphonic-candidate',((path,),),'fixture')
        r=screen_native_polyphonic_pitch(self.scope,self.replay((self.mark,m2)),poly,(self.mark,m2),(self.fence,),reference='fixture')
        self.assertTrue(r.unique)
        self.assertEqual(tuple(p.pitch for p in r.pitches),(Pitch('B',4,-1),Pitch('C',5,0)))
        for foreign in (replace(poly,scope_id='another-cell'),
                        replace(poly,document='b'*64)):
            self.assertEqual(screen_native_polyphonic_pitch(self.scope,self.replay((self.mark,m2)),
                         foreign,(self.mark,m2),(self.fence,),reference='fixture').status,'unresolved-rhythm')
        e2=replace(e2,heads=(replace(e2.heads[0],pitch=Pitch('B',4,None)),))
        poly=replace(poly,candidates=((replace(path,events=(path.events[0],replace(path.events[1],event=e2))),),))
        r=screen_native_polyphonic_pitch(self.scope,self.replay((self.mark,m2)),poly,(self.mark,m2),(self.fence,),reference='fixture')
        self.assertEqual(r.status,'unresolved-simultaneous-pitch-slots')

    def test_mixed_slash_does_not_change_pitch_state(self):
        from smart_music_recognition.native_slash_rhythm import SlashDuration,SlashRhythmScreen
        scope=replace(self.scope,staffs=(0,1));slash=gm(2,'notehead.slash',(20,46,32,54))
        doc=self.fence.document
        rows=(SlashDuration(None,None,F(0),F(1),None,doc,2,scope.id,staff=0,native=self.event),
              SlashDuration(2,'stem2',F(0),F(1),None,doc,2,scope.id,staff=1,direction='up'))
        r=SlashRhythmScreen('unique-mixed-slash-candidate',rows,'fixture')
        marks=(self.mark,slash)
        q=screen_native_mixed_pitch(scope,self.replay(marks),r,marks,(self.fence,),reference='fixture')
        self.assertTrue(q.unique);self.assertEqual(q.pitches[0].pitch,Pitch('B',4,-1))
        self.assertEqual(screen_native_mixed_pitch(scope,self.replay(marks),r,marks,(),reference='fixture').status,'unresolved-key')
        self.assertEqual(screen_native_mixed_pitch(scope,self.replay(marks),replace(r,events=rows[:1]),marks,(self.fence,),reference='fixture').status,'unresolved-rhythm')
