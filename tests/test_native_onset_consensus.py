import unittest
from dataclasses import replace
from fractions import Fraction as F
from smart_music_recognition.native_onset_consensus import audit_parallel_onsets, review_parallel_candidates
from smart_music_recognition.native_hybrid import HybridMeasure,HybridEvent
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.pitch_context import Pitch
from smart_music_recognition.glyph_evidence import GlyphKey,GlyphOccurrence,GlyphMatch

DOC='a'*64

def make(part,staff,base,durations,xs):
    y=staff*30+10
    scope=MeasureScope(1,0,part,(staff,),0,(0,y-10,100,y+20),(),())
    events=[];matches=[]
    for i,(d,x) in enumerate(zip(durations,xs),base):
        events.append(HybridEvent(staff,(i,),F(d),(Pitch('C',4,0),),(None,)))
        g=GlyphOccurrence(1,i,GlyphKey(DOC,1,1),'fixture',None,(x,y),1,1)
        matches.append(GlyphMatch(g,'preferred','notehead.filled',(),(x,y,x+1,y+1)))
    return HybridMeasure('1',DOC,scope,tuple(events),reference='synthetic'),matches

class OnsetConsensusTests(unittest.TestCase):
    def setUp(self):
        self.target,t=make('A',0,1,[1,1],[10,30])
        self.b,b=make('B',1,11,[F(1,2),F(3,2)],[10.1,30.1])
        self.c,c=make('C',2,21,[F(1,2),F(3,2)],[10.2,29.9])
        self.matches=t+b+c
    def audit(self,peers=None,matches=None,target=None):
        return audit_parallel_onsets(target or self.target,
            (self.b,self.c) if peers is None else peers,
            self.matches if matches is None else matches,capacity=2,spacing=4)
    def test_exact_onset_agreement_and_conflict(self):
        r=self.audit()
        self.assertEqual(len(r.agreements),1)
        self.assertEqual([(e.target_glyph,e.target_onset,e.peer_onset) for e in r.contradictions],[(2,F(1),F(1,2))])
        self.assertEqual(r.uncorroborated,())
    def test_one_peer_or_disagreeing_peers_never_vote(self):
        self.assertEqual(self.audit((self.b,)).uncorroborated,(1,2))
        c,gs=make('C',2,21,[1,1],[10.2,29.9])
        r=self.audit((self.b,c),self.matches[:4]+gs)
        self.assertEqual(r.uncorroborated,(2,))
        self.assertFalse(r.contradictions)
    def test_whole_rest_never_votes(self):
        c=replace(self.c,events=(HybridEvent(2,(21,),F(2),whole_rest=True),))
        marks=self.matches[:4]+[replace(self.matches[4],preferred="rest.whole")]
        self.assertEqual(self.audit((self.b,c),marks).uncorroborated,(1,2))
    def test_geometry_and_ownership_guard(self):
        for peer in (replace(self.c,document='b'*64),replace(self.c,scope=replace(self.c.scope,measure=1)),replace(self.c,scope=replace(self.c.scope,staffs=(1,)))):
            with self.assertRaises(ValueError):self.audit((self.b,peer))
        with self.assertRaises(ValueError):self.audit(matches=self.matches[1:])
        with self.assertRaises(ValueError):self.audit((self.b,self.b))

    def test_candidate_preference_requires_positive_conflict(self):
        from smart_music_recognition.native_onset_consensus import review_parallel_candidates
        right=replace(self.target,events=tuple(replace(e,written=d) for e,d in
                                               zip(self.target.events,(F(1,2),F(3,2)))))
        def review(cs,peers=(None,None)):
            return review_parallel_candidates(cs,(self.b,self.c) if peers==(None,None) else peers,
                        self.matches,capacity=2,spacing=4)
        r=review((self.target,right))
        self.assertEqual((r.status,r.preferred_index),('conditional-peer-preference',1))
        self.assertEqual(review((self.target,right),(self.b,)).status,'unresolved')
        self.assertEqual(review((right,right)).status,'unresolved')
        self.assertEqual(review((self.target,self.target)).status,'all-contradicted')
        other=replace(right,events=(replace(right.events[0],glyphs=(9,)),right.events[1]))
        with self.assertRaises(ValueError):review((self.target,other))

    def test_no_peer_attack_reuse_in_neighboring_columns(self):
        target,t=make('A',0,1,[1,1],[29,31])
        b,bs=make('B',1,11,[1,1],[30,60])
        c,cs=make('C',2,21,[1,1],[30.1,60])
        r=self.audit((b,c),t+bs+cs,target)
        self.assertEqual(r.uncorroborated,(1,2))
        self.assertFalse(r.evidence)
        self.assertEqual([a.reason for a in r.abstentions],['ambiguous-target-column']*2)
        self.assertEqual(r.abstentions[0].peers,(('B',11),('C',21)))

    def test_full_chord_membership_and_geometry(self):
        second=replace(self.matches[0],occurrence=replace(self.matches[0].occurrence,operation_id=3),box=(9,12,10,13))
        chord=replace(self.target.events[0],glyphs=(1,3),pitches=(Pitch('C',4,0),Pitch('E',4,0)),accidentals=(None,None))
        target=replace(self.target,events=(chord,self.target.events[1]))
        self.assertEqual(len(self.audit(matches=self.matches+[second],target=target).agreements),1)
        for bad in (replace(second,preferred='rest.quarter'),replace(second,box=(9,40,10,41)),
                    replace(second,box=(90,12,91,13)),replace(second,alternatives=(('rest.quarter',0,1,3),))):
            with self.assertRaises(ValueError):self.audit(matches=self.matches+[bad],target=target)
        with self.assertRaises(ValueError):self.audit(target=target)

    def test_overlapping_regions_and_invalid_glyph_box(self):
        b=replace(self.b,scope=replace(self.b.scope,region=(0,29,100,60)))
        with self.assertRaises(ValueError):self.audit((b,self.c))
        for box in ((10,10,9,11),(10,10,11,float('nan')),(99,10,101,11)):
            with self.assertRaises(ValueError):self.audit(matches=[replace(self.matches[0],box=box)]+self.matches[1:])

    def test_rests_must_have_owned_written_evidence(self):
        b=replace(self.b,events=(HybridEvent(1,(11,),F(1,2)),self.b.events[1]))
        with self.assertRaises(ValueError):self.audit((b,self.c))
        marks=self.matches[:2]+[replace(self.matches[2],preferred='rest.eighth')]+self.matches[3:]
        self.assertEqual(self.audit((b,self.c),marks).uncorroborated,(1,))
        marks[2]=replace(marks[2],preferred='rest.quarter')
        with self.assertRaises(ValueError):self.audit((b,self.c),marks)

    def test_candidate_cannot_reassign_pitch_or_attachment_membership(self):
        changed=replace(self.target,events=(replace(self.target.events[0],pitches=(Pitch('D',4,0),)),self.target.events[1]))
        with self.assertRaises(ValueError):
            review_parallel_candidates((self.target,changed),(self.b,self.c),self.matches,capacity=2,spacing=4)
        marks=self.matches+[replace(self.matches[0],occurrence=replace(self.matches[0].occurrence,operation_id=3),preferred='dot.augmentation',box=(12,10,13,11))]
        a=replace(self.target,events=(replace(self.target.events[0],glyphs=(1,3)),self.target.events[1]))
        b=replace(self.target,events=(self.target.events[0],replace(self.target.events[1],glyphs=(2,3))))
        with self.assertRaises(ValueError):
            review_parallel_candidates((a,b),(self.b,self.c),marks,capacity=2,spacing=4)

    def test_reverse_physical_voice_order_cannot_vote(self):
        b=replace(self.b,events=tuple(reversed(self.b.events)))
        with self.assertRaises(ValueError):self.audit((b,self.c))
