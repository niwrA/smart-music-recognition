"""Original synthetic page inventories, not private score excerpts."""
import unittest
from dataclasses import replace
from fractions import Fraction as F
from test_glyph_relations import gm, DOC
from smart_music_recognition.native_events import NativeEvent, NativeEventRead, NativeHead, WrittenRhythm
from smart_music_recognition.native_rests import NativeRestRead, RestPlacement
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.native_pdf_inventory import PaintOperation, RegionReplay
from smart_music_recognition.native_coverage import CoverageAudit
from smart_music_recognition.native_score import StaffOwnership, StaffBinding
from smart_music_recognition.native_tuplets import BracketPlacement
from smart_music_recognition.native_peer_clocks import review_timing_from_page


def fixture(*, tuplet=False, opposite=False, multistaff=False):
    scopes=[]; regions=[]; matches=[]; notes=[]; rests=[]; placements=[]; bindings=[]
    for i, part in enumerate(('T','P1','P2','Q') if multistaff else ('T','P','Q')):
        y=i*100; start=100*i+1; peer=i>0
        s=MeasureScope(2,0,part,(i,),0,(0,y,140,y+100),(),('barline',))
        scopes.append(s);bindings.append(StaffBinding(2,0,i,part,1,'original instrument layout'))
        ops=[PaintOperation('shared-bar','S','path',('paint:999',))];stems=[];local=[]
        def mark(k,label,box):
            g=gm(k,label,box);matches.append(g)
            ops.append(PaintOperation(f'g{k}','Tj','text',(f'glyph:{k}',)))
            return g
        def paint(k):
            member=f'paint:{k}';ops.append(PaintOperation(f'p{k}','f','path',(member,)))
            return member
        xs=(10,40,70,100) if tuplet else (10,45,95)
        for j,x in enumerate(xs):
            k=start+j
            if tuplet and j==0:
                g=mark(k,'rest.eighth',(x,y+30,x+8,y+40))
                rhythm=WrittenRhythm((F(1,2),),(0,1) if peer else (0,),'rest-glyph',(),(),(),(),())
                e=NativeEvent(2,i,0,x,(),None,None,rhythm,k,'rest.eighth','original interval')
                rests.append(RestPlacement(g,((i,0,'original interval'),),e,None));local.append(e);continue
            mark(k,'notehead.filled',(x,y+30,x+8,y+38))
            stem=paint(start+20+j);stems.append(stem)
            # Target lacks independent negative-mark evidence. Peers have
            # positive flags and complete replay, not manually supplied clocks.
            flagged=peer and (j in (1,2) if tuplet else j==(1 if opposite and i==2 else 0))
            if flagged:
                f=start+10+j;mark(f,'flag.eighth',(x+8,y+12,x+16,y+32))
                rhythm=WrittenRhythm((F(1,2),),(0,1),'flag',(f,),(),(),(),())
            elif peer:
                rhythm=WrittenRhythm((F(1),F(1,2),F(1,4)),(0,1),'filled-head-with-stem',(),(),(),(),())
            else:
                bases=((F(1,2),) if j==1 else (F(1,2),F(1,4)) if j==2 else (F(1),)) if tuplet else ((F(1),F(1,2)) if j<2 else (F(1),))
                rhythm=WrittenRhythm(bases,(0,1) if tuplet and j==1 else (0,),
                                     'filled-head-with-stem',(),(),(),(),())
            e=NativeEvent(2,i,0,x,(NativeHead(k,0,None,None,(),False),),stem,'up',rhythm)
            notes.append(e);local.append(e)
        if tuplet:
            mark(start+8,'tuplet.number',(45,y+3,50,y+10));paint(start+30);paint(start+31)
            placements.append(BracketPlacement(s.id,i,0,start+8,(start+30,start+31),
                            tuple(range(start,start+3)),3,(2,),tuple(e.rhythm.durations for e in local[:3]),DOC))
        if not peer:ops.append(PaintOperation('target-opaque','Do','xobject',()))
        audit=CoverageAudit('complete-mask-candidate' if peer else 'unresolved',0 if peer else 8,0,(),() if peer else ('target-opaque',),'independent fixture replay')
        accounted=tuple(op.id for op in ops if op.id!='target-opaque')
        regions.append((s.id,RegionReplay(DOC,2,s.region,3,tuple(ops),accounted,audit,0,1,tuple(stems))))
    if multistaff:
        left,right=scopes[1:3]; s=replace(left,part_id='P',staffs=(1,2),region=(0,100,140,300))
        _,a=regions[1]; _,b=regions[2]
        # The structural bar is one physical source, even in a two-staff part.
        merged=replace(a,region=s.region,inventory=a.inventory+b.inventory[1:],
                       accounted=a.accounted+b.accounted[1:],accounted_rules=a.accounted_rules+b.accounted_rules)
        scopes[1:3]=[s];regions[1:3]=[(s.id,merged)]
        bindings[1:3]=[replace(bindings[1],part_id='P'),replace(bindings[2],part_id='P',part_staff=2)]
        placements=[replace(p,scope_id=s.id) if p.scope_id in (left.id,right.id) else p for p in placements]
    return dict(target_scope=scopes[0],scopes=tuple(scopes),results=tuple(regions),ownership=StaffOwnership(tuple(bindings)),
                event_read=NativeEventRead(2,tuple(notes),(),(),()),rest_read=NativeRestRead(2,tuple(rests)),matches=tuple(matches),placements=tuple(placements),
                capacity=F(2) if tuplet else F(5,2),spacing=10,rule_members={'barline':'paint:999'},reference='original synthetic source')


def add_op(a, index, op, *, accounted=True):
    rows=list(a['results']); sid,r=rows[index]
    rows[index]=(sid,replace(r,inventory=r.inventory+(op,),accounted=r.accounted+((op.id,) if accounted else ())))
    return a|{'results':tuple(rows)}


class IndependentPeerClockTests(unittest.TestCase):
    def test_derives_ordinary_clocks_without_manual_peer_timing(self):
        a=fixture();r=review_timing_from_page(**a)
        self.assertEqual(r.status,'conditional-peer-preference')
        self.assertEqual(len(r.target.screen.paths),2)
        self.assertEqual(r.target.screen.paths[r.review.preferred_index].elapsed,(F(1,2),F(1),F(1)))
        self.assertEqual(r.target_unexplained_operations,('target-opaque',))
        self.assertTrue(all(p.clock and p.source_operations for p in r.peers))
        self.assertTrue(all(p.clock.screen.events[0].rhythm.coverage_references for p in r.peers))

    def test_derives_tuplet_clocks_from_rest_flag_bracket_and_replay(self):
        r=review_timing_from_page(**fixture(tuplet=True))
        self.assertEqual(r.status,'conditional-peer-preference')
        self.assertEqual(len(r.target.screen.paths),2)
        self.assertEqual(r.target.screen.paths[r.review.preferred_index].elapsed,(F(1,3),F(1,3),F(1,3),F(1)))
        self.assertTrue(all(p.clock.screen.paths[0].groups[0].normal==2 for p in r.peers))
        self.assertTrue(all(p.clock.screen.events[0].rest_id for p in r.peers))

    def test_complete_multistaff_peer_is_one_independent_vote(self):
        a=fixture(multistaff=True)
        r=review_timing_from_page(**a)
        self.assertEqual(r.status,'conditional-peer-preference')
        self.assertEqual(tuple(s.staff for s in r.peers[0].clock.screens),(1,2))
        self.assertTrue(all(len({p for p,_ in e.peers})==2 for e in r.review.audits[r.review.preferred_index]))
        # Remove Q wholly from the layout and source inventory: two staffs
        # of P must never become two independent instrument votes.
        q=a['scopes'][-1]; staff=q.staffs[0]
        a.update(scopes=a['scopes'][:-1],results=a['results'][:-1],
                 ownership=StaffOwnership(tuple(b for b in a['ownership'].bindings if b.staff!=staff)))
        r=review_timing_from_page(**a)
        self.assertEqual(r.status,'unresolved');self.assertIsNone(r.review.preferred_index)
        self.assertEqual(len([p for p in r.peers if p.clock]),1)

    def test_incomplete_or_conflicting_multistaff_part_abstains(self):
        r=review_timing_from_page(**fixture(multistaff=True,opposite=True))
        self.assertEqual(r.status,'unresolved');self.assertIsNone(r.review.preferred_index)
        self.assertIsNone(r.peers[0].clock)
        a=fixture(multistaff=True)
        a['event_read']=replace(a['event_read'],events=tuple(e for e in a['event_read'].events if e.staff!=2))
        r=review_timing_from_page(**a)
        self.assertEqual(r.status,'unresolved');self.assertIsNone(r.peers[0].clock)

    def test_multistaff_tuplets_remain_independent_within_part(self):
        r=review_timing_from_page(**fixture(multistaff=True,tuplet=True))
        self.assertEqual(r.status,'conditional-peer-preference')
        self.assertEqual(tuple(s.staff for s in r.peers[0].clock.screens),(1,2))
        self.assertTrue(all(s.paths[0].groups[0].normal==2 for s in r.peers[0].clock.screens))

    def test_contradictory_independent_peers_abstain(self):
        r=review_timing_from_page(**fixture(opposite=True))
        self.assertEqual(r.status,'unresolved');self.assertIsNone(r.review.preferred_index)
        self.assertEqual(len([p for p in r.peers if p.clock]),2)

    def test_complete_visual_claim_cannot_hide_unknown_source(self):
        a=add_op(fixture(),1,PaintOperation('unknown','f','path',('paint:888',)))
        r=review_timing_from_page(**a)
        self.assertEqual(r.status,'unresolved');self.assertIsNone(r.review.preferred_index)
        self.assertEqual(r.peers[0].status,'unresolved-source-role')
        self.assertEqual(r.peers[0].unexplained_operations,('unknown',))

    def test_missing_replay_or_missing_part_is_not_independent(self):
        a=fixture()
        for b in (a|{'results':a['results'][:-1]},a|{'scopes':a['scopes'][:-1],'results':a['results'][:-1]}):
            with self.assertRaises(ValueError):review_timing_from_page(**b)

    def test_unknown_crossing_cannot_be_called_structure(self):
        a=fixture();op=PaintOperation('shared-glyph','Tj','text',('glyph:999',))
        a=add_op(add_op(a,0,op),1,op)
        scopes=tuple(replace(s,structural_rules=s.structural_rules+('glyph:999',)) for s in a['scopes'])
        r=review_timing_from_page(**(a|{'scopes':scopes,'target_scope':scopes[0]}))
        self.assertEqual(r.status,'unresolved-target-crossing')

    def test_atom_alias_and_unowned_scope_rejected(self):
        a=fixture()
        with self.assertRaisesRegex(ValueError,'aliased atomic'):
            review_timing_from_page(**add_op(a,1,PaintOperation('alias','Tj','text',('glyph:1',))))
        own=StaffOwnership(tuple(replace(b,part_id='other') if b.part_id=='P' else b for b in a['ownership'].bindings))
        with self.assertRaisesRegex(ValueError,'staff ownership'):
            review_timing_from_page(**(a|{'ownership':own}))

    def test_unassigned_known_rhythmic_target_ink_blocks_preference(self):
        a=add_op(fixture(),0,PaintOperation('extra-rest','Tj','text',('glyph:90',)),accounted=False)
        r=review_timing_from_page(**(a|{'matches':a['matches']+(gm(90,'rest.quarter',(115,30,123,40)),)}))
        self.assertEqual(r.status,'unresolved-target-rhythmic-membership');self.assertIsNone(r.review)
