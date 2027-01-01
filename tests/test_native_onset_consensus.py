import unittest
from dataclasses import replace
from fractions import Fraction as F
from smart_music_recognition.native_onset_consensus import audit_parallel_onsets
from smart_music_recognition.native_hybrid import HybridMeasure,HybridEvent
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.pitch_context import Pitch
from smart_music_recognition.glyph_evidence import GlyphKey,GlyphOccurrence,GlyphMatch

DOC='a'*64

def make(part,staff,base,durations,xs):
    scope=MeasureScope(1,0,part,(staff,),0,(0,0,100,100),(),())
    events=[];matches=[]
    for i,(d,x) in enumerate(zip(durations,xs),base):
        events.append(HybridEvent(staff,(i,),F(d),(Pitch('C',4,0),),(None,)))
        g=GlyphOccurrence(1,i,GlyphKey(DOC,1,1),'fixture',None,(x,10),1,1)
        matches.append(GlyphMatch(g,'preferred','notehead.filled',(),(x,10,x+1,11)))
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
        self.assertEqual(self.audit((self.b,c)).uncorroborated,(1,2))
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
