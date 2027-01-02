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


def fixture(*, tuplet=False, opposite=False, multistaff=False, bar=0):
    scopes=[]; regions=[]; matches=[]; notes=[]; rests=[]; placements=[]; bindings=[]
    for i, part in enumerate(('T','P1','P2','Q') if multistaff else ('T','P','Q')):
        y=i*100; start=1000*bar+100*i+1; peer=i>0
        s=MeasureScope(2,0,part,(i,),bar,(140*bar,y,140*(bar+1),y+100),(),('barline',))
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
            x+=140*bar
            k=start+j
            if tuplet and j==0:
                g=mark(k,'rest.eighth',(x,y+30,x+8,y+40))
                rhythm=WrittenRhythm((F(1,2),),(0,1) if peer else (0,),'rest-glyph',(),(),(),(),())
                e=NativeEvent(2,i,bar,x,(),None,None,rhythm,k,'rest.eighth','original interval')
                rests.append(RestPlacement(g,((i,bar,'original interval'),),e,None));local.append(e);continue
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
            e=NativeEvent(2,i,bar,x,(NativeHead(k,0,None,None,(),False),),stem,'up',rhythm)
            notes.append(e);local.append(e)
        if tuplet:
            mark(start+8,'tuplet.number',(45+140*bar,y+3,50+140*bar,y+10));paint(start+30);paint(start+31)
            placements.append(BracketPlacement(s.id,i,bar,start+8,(start+30,start+31),
                            tuple(range(start,start+3)),3,(2,),tuple(e.rhythm.durations for e in local[:3]),DOC))
        if not peer:ops.append(PaintOperation('target-opaque' if bar==0 else f'target-opaque-{bar}','Do','xobject',()))
        audit=CoverageAudit('complete-mask-candidate' if peer else 'unresolved',0 if peer else 8,0,(),() if peer else (('target-opaque' if bar==0 else f'target-opaque-{bar}'),),'independent fixture replay')
        accounted=tuple(op.id for op in ops if not op.id.startswith('target-opaque'))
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

class ConfirmedPeerOverlapTests(unittest.TestCase):
    def propose(self, a):
        from smart_music_recognition.native_peer_clocks import propose_peer_timing_overlaps
        return propose_peer_timing_overlaps(*(a[k] for k in ('scopes','results','event_read','rest_read','matches','placements')),
                                            rule_members=a['rule_members'])

    def crossing_fixture(self, *, tuplet=False, multistaff=False):
        a=fixture(tuplet=tuplet,multistaff=multistaff)
        # One positively owned peer stem paints in the target crop. An
        # independent target stem also extends into the peer's crop.
        t,p=map(lambda row:row[1],a['results'][:2])
        tstem=next(o for o in t.inventory if o.members==(t.accounted_rules[0],))
        pstem=next(o for o in p.inventory if o.members==(p.accounted_rules[0],))
        return add_op(add_op(a,0,pstem,accounted=False),1,tstem,accounted=False)

    def confirmed(self,a):
        from smart_music_recognition.native_owned_overlap import confirm_owned_overlaps
        from smart_music_recognition.native_owned_overlap import extend_overlap_requests
        from smart_music_recognition.native_pdf_inventory import RegionRequest
        crossings,proposals=self.propose(a)
        self.assertEqual(len(proposals),2)
        reqs=tuple(RegionRequest(s.id,s.region,(),'fixture') for s in a['scopes'])
        extended=extend_overlap_requests(reqs,proposals)
        self.assertEqual(tuple(len(q.accepted_members) for q in extended),(1,1,0))
        denied=confirm_owned_overlaps(a['scopes'],a['results'],crossings,proposals)
        self.assertEqual(denied.unresolved,crossings)
        # Synthetic post-replay records simulate the independently observed
        # extra coverage. Only the original target-opaque residual remains.
        results=tuple((sid,replace(r,accounted=tuple(o.id for o in r.inventory if o.id!='target-opaque')))
                      for sid,r in a['results'])
        confirmed=confirm_owned_overlaps(a['scopes'],results,crossings,proposals)
        self.assertFalse(confirmed.unresolved)
        return a|{'results':results,'owned_overlaps':confirmed}

    def test_confirmed_foreign_stems_restore_independent_clocks(self):
        for opts in ({},{'tuplet':True},{'multistaff':True}):
            with self.subTest(**opts):
                a=self.crossing_fixture(**opts)
                self.assertEqual(review_timing_from_page(**a).status,'unresolved-target-crossing')
                b=self.confirmed(a)
                r=review_timing_from_page(**b)
                self.assertEqual(r.status,'conditional-peer-preference')
                self.assertEqual(r.target_unexplained_operations,('target-opaque',))
                self.assertEqual(len([p for p in r.peers if p.clock]),2)
                self.assertEqual(review_timing_from_page(**(b|{'owned_overlaps':None})).status,
                                 'unresolved-target-crossing')

    def test_stale_mismatched_and_forged_proofs_fail_closed(self):
        a=self.confirmed(self.crossing_fixture())
        read=a['owned_overlaps']
        first=read.explained[0]
        for wrong in (replace(first,owner=next(i for i in first.crossing.scope_ids if i!=first.owner)),
                      replace(first,document='different-document'),
                      replace(first,aliases=('unrelated-paint',))):
            with self.assertRaises(ValueError):
                review_timing_from_page(**(a|{'owned_overlaps':replace(read,explained=(wrong,*read.explained[1:]))}))
        sid,r=a['results'][0]
        changed=((sid,replace(r,accounted=tuple(x for x in r.accounted
                   if x not in {p.operation.id for p in read.explained}))),*a['results'][1:])
        with self.assertRaises(ValueError):
            review_timing_from_page(**(a|{'results':changed}))

    def test_competing_event_owner_or_unresolved_mark_vetoes_proof(self):
        a=self.confirmed(self.crossing_fixture())
        t,p=a['event_read'].events[0],next(e for e in a['event_read'].events if e.staff==1)
        events=tuple(replace(e,stem=t.stem) if e==p else e for e in a['event_read'].events)
        with self.assertRaises(ValueError):
            review_timing_from_page(**(a|{'event_read':replace(a['event_read'],events=events)}))
        b=a|{'event_read':replace(a['event_read'],unresolved_beams=(int(t.stem.split(':')[1]),))}
        with self.assertRaises(ValueError):
            review_timing_from_page(**b)

    def test_arbitrary_crossing_not_explained_by_another_valid_proof(self):
        from smart_music_recognition.native_owned_overlap import confirm_owned_overlaps
        a=self.confirmed(self.crossing_fixture())
        extra=PaintOperation('unknown-cross','f','path',('paint:8888',))
        a=add_op(add_op(a,0,extra),1,extra)
        crossings,_=self.propose(a)
        read=confirm_owned_overlaps(a['scopes'],a['results'],crossings,a['owned_overlaps'].explained)
        self.assertEqual(len(read.unresolved),1)
        self.assertEqual(review_timing_from_page(**(a|{'owned_overlaps':read})).status,
                         'unresolved-target-crossing')

class PositiveArcClockTests(unittest.TestCase):
    def sources(self,a):
        from smart_music_recognition.native_peer_clocks import PeerArcSources
        from smart_music_recognition.vector_notes import PlacedHead,PositionEvidence
        from smart_music_recognition.vector_shapes import PaintedPath
        from types import SimpleNamespace
        by={h.id:e for e in a['event_read'].events for h in e.heads}
        heads=tuple(PlacedHead(m,(PositionEvidence(by[m.operation_id].staff,0,0,(),None,0,()),))
                    for m in a['matches'] if m.operation_id in by)
        # Original synthetic positive arc ribbon between two P event heads.
        ribbon=PaintedPath(2,888,(
            ('m',((14,126),)),('c',((20,117),(42,117),(49,126))),
            ('l',((49,125),)),('c',((42,114),(20,114),(14,125))),
            ('l',((14,126),)),('h',())),'nonzero')
        return PeerArcSources((ribbon,),heads,tuple(SimpleNamespace(spacing=10) for _ in range(3)))

    def test_positive_local_arc_accounts_for_paint_without_semantic_tie(self):
        from smart_music_recognition.native_peer_clocks import propose_peer_arc_spans
        a=add_op(fixture(),1,PaintOperation('arc','f','path',('paint:888',)))
        sources=self.sources(a)
        spans=propose_peer_arc_spans(a['scopes'],a['event_read'],a['matches'],sources,
                                    rule_members=a['rule_members'])
        self.assertEqual(len(spans),1)
        self.assertEqual(spans[0].role,'unresolved-arc')
        self.assertEqual(review_timing_from_page(**a).peers[0].status,'unresolved-source-role')
        review=review_timing_from_page(**(a|{'arc_sources':sources}))
        self.assertEqual(review.status,'conditional-peer-preference')
        self.assertEqual(tuple(review.peers[0].clock.screen.paths[0].elapsed),(F(1,2),F(1),F(1)))

    def test_uncertain_endpoint_or_incomplete_head_matrix_not_accepted(self):
        a=add_op(fixture(),1,PaintOperation('arc','f','path',('paint:888',)))
        sources=self.sources(a); first=next(h for h in sources.heads if h.match.operation_id==101)
        amb=replace(first,positions=(first.position,first.position))
        ambiguous=replace(sources,heads=tuple(amb if h==first else h for h in sources.heads))
        r=review_timing_from_page(**(a|{'arc_sources':ambiguous}))
        self.assertEqual(r.peers[0].status,'unresolved-source-role')
        with self.assertRaises(ValueError):
            review_timing_from_page(**(a|{'arc_sources':replace(sources,heads=sources.heads[:-1])}))

    def test_cross_part_arc_paint_stays_blocked(self):
        a=add_op(add_op(fixture(),0,PaintOperation('arc','f','path',('paint:888',))),
                 1,PaintOperation('arc','f','path',('paint:888',)))
        self.assertEqual(review_timing_from_page(**(a|{'arc_sources':self.sources(a)})).status,
                         'unresolved-target-crossing')

    def test_confirmed_same_part_arc_crossing_can_restore_peer(self):
        from smart_music_recognition.native_peer_clocks import PeerArcSources,propose_peer_arc_spans
        from smart_music_recognition.vector_notes import PlacedHead,PositionEvidence
        from smart_music_recognition.vector_shapes import PaintedPath
        from types import SimpleNamespace
        a,b=fixture(),fixture(bar=1)
        a.update(scopes=a['scopes']+b['scopes'],results=a['results']+b['results'],
                 matches=a['matches']+b['matches'],
                 event_read=replace(a['event_read'],events=a['event_read'].events+b['event_read'].events))
        by={h.id:e for e in a['event_read'].events for h in e.heads}
        heads=tuple(PlacedHead(m,(PositionEvidence(by[m.operation_id].staff,0,0,(),None,by[m.operation_id].measure,()),))
                    for m in a['matches'] if m.operation_id in by)
        # Curve connects the last P head of bar 0 to the first of bar 1;
        # genuinely spans the physical x=140 bar boundary.
        ribbon=PaintedPath(2,888,(
            ('m',((99,126),)),('c',((109,117),(144,117),(154,126))),
            ('l',((154,125),)),('c',((144,114),(109,114),(99,125))),
            ('l',((99,126),)),('h',())),'nonzero')
        sources=PeerArcSources((ribbon,),heads,tuple(SimpleNamespace(spacing=10) for _ in range(3)))
        atom=PaintOperation('arc','f','path',('paint:888',))
        a=add_op(add_op(a,1,atom),4,atom)
        self.assertEqual(review_timing_from_page(**a).peers[0].status,'unresolved-crossing')
        spans=propose_peer_arc_spans(a['scopes'],a['event_read'],a['matches'],sources,
                                    rule_members=a['rule_members'])
        self.assertEqual(len(spans),1)
        self.assertEqual(len(spans[0].scope_ids),2)
        r=review_timing_from_page(**(a|{'arc_sources':sources}))
        self.assertEqual(r.status,'conditional-peer-preference')
        sid,rr=a['results'][4]
        broken=a['results'][:4]+((sid,replace(rr,accounted=tuple(x for x in rr.accounted if x!='arc'))),)+a['results'][5:]
        r=review_timing_from_page(**(a|{'results':broken,'arc_sources':sources}))
        self.assertEqual(r.peers[0].status,'unresolved-crossing')
