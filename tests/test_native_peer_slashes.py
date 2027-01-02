"""Original source geometry for independently derived slash/rest clocks."""
import unittest
from dataclasses import replace
from fractions import Fraction as F

from test_glyph_relations import gm
from test_native_peer_clocks import fixture,add_op
from smart_music_recognition.native_pdf_inventory import PaintOperation
from smart_music_recognition.native_peer_auxiliary import (PeerAttachmentSources,
    derive_peer_slash_reads,derive_peer_auxiliary_roles)
from smart_music_recognition.native_peer_clocks import review_timing_from_page
from smart_music_recognition.native_timing_consensus import ScopedSlashTiming,review_staff_timing
from smart_music_recognition.native_slash_rhythm import screen_slash_rhythm
from smart_music_recognition.vector_evidence import Rule,VectorStaff,BarBoundary
from smart_music_recognition.vector_notes import place_vector_heads


def slash_fixture(*,mark=True):
    a=fixture()
    rows=list(a['results']); sid,r=rows[1]; rows[1]=(sid,replace(r,accounted_rules=r.accounted_rules+('barline',))); a['results']=tuple(rows)
    old={g.operation_id:g for g in a['matches']}
    rules=[];staves=[]
    for i in range(3):
        top=i*100+(14 if i==1 else 34)
        lines=tuple(Rule(0,top+j*10,140,top+j*10,f'staff-{i}-{j}',.5) for j in range(5))
        staves.append(VectorStaff(0,140,lines,10));rules.extend(lines)
    for e in a['event_read'].events:
        g=old[e.head_ids[0]];x=e.x;y=100*e.staff
        if e.staff==1:
            old[g.operation_id]=gm(g.operation_id,'notehead.slash',(x,y+26,x+8,y+42))
            rules.append(Rule(x+8,y+5,x+8,y+26,e.stem,.6))
            for f in e.rhythm.flag_sources: old[f]=gm(f,'flag.eighth',(x+8,y+5,x+15,y+25),(x+8,y+5))
        else:
            rules.append(Rule(x+8,y+10,x+8,y+34,e.stem,.6))
    if mark:
        old[777]=gm(777,'articulation.staccato',(12,145,16,149))
        a=add_op(a,1,PaintOperation('slash-mark','Tj','text',('glyph:777',)))
    a.update(matches=tuple(old.values()),event_read=replace(a['event_read'],events=tuple(
        e for e in a['event_read'].events if e.staff!=1)))
    bounds={i:(BarBoundary(0,(),'left-edge'),BarBoundary(140,(),'right-edge')) for i in range(3)}
    heads=place_vector_heads(a['matches'],rules,staves,page=2,boundaries=bounds)
    return a,PeerAttachmentSources(tuple(heads),tuple(staves),tuple(rules))


def mixed_fixture(*,pitched=(102,)):
    a,sources=slash_fixture(mark=False)
    ordinary={e.head_ids[0]:e for e in fixture()['event_read'].events if e.staff==1}
    matches={g.operation_id:g for g in a['matches']};rules={r.source:r for r in sources.rules}
    events=[]
    for i in pitched:
        event=ordinary[i];x=event.x
        matches[i]=gm(i,'notehead.filled',(x,130,x+8,138))
        rules[event.stem]=replace(rules[event.stem],y1=134)
        events.append(replace(event,heads=(replace(event.heads[0],step=4),)))
    a.update(matches=tuple(matches.values()),event_read=replace(a['event_read'],
        events=a['event_read'].events+tuple(events)))
    bounds={i:(BarBoundary(0,(),'left-edge'),BarBoundary(140,(),'right-edge')) for i in range(3)}
    heads=place_vector_heads(a['matches'],tuple(rules.values()),sources.staves,page=2,boundaries=bounds)
    return a,replace(sources,heads=tuple(heads),rules=tuple(rules.values()))


class IndependentSlashPeerTests(unittest.TestCase):
    def test_slash_part_supplies_independent_clock_without_pitch(self):
        a,sources=slash_fixture()
        self.assertEqual(len([s for s in derive_peer_slash_reads(*(a[k] for k in ('scopes','event_read','matches','placements')),sources,rule_members=a['rule_members']) if s.preferred]),3)
        self.assertFalse(review_timing_from_page(**a).peers[0].clock)
        r=review_timing_from_page(**a,attachment_sources=sources)
        self.assertEqual(r.status,'conditional-peer-preference')
        clock=r.peers[0].clock
        self.assertIsInstance(clock,ScopedSlashTiming)
        self.assertEqual([(e.onset,e.duration) for e in clock.screen.events],[(F(0),F(1,2)),(F(1,2),F(1)),(F(3,2),F(1))])
        self.assertTrue(all(e.native is None for e in clock.screen.events))
        self.assertEqual(r.target.screen.paths[r.review.preferred_index].elapsed,(F(1,2),F(1),F(1)))
        with self.assertRaises(ValueError):
            review_staff_timing(r.target,(clock,),a['matches'],capacity=a['capacity'],spacing=a['spacing'])

    def test_slash_articulation_positive_owner(self):
        a,sources=slash_fixture()
        roles=derive_peer_auxiliary_roles(*(a[k] for k in ('scopes','event_read','rest_read','matches','placements')),
            sources,rule_members=a['rule_members'])
        self.assertEqual([(r.role,r.head_ids) for r in roles],[('articulation.staccato',(101,))])

    def test_unknown_paint_or_incomplete_replay_prevents_clock(self):
        a,sources=slash_fixture()
        for accounted in (True,False):
            b=add_op(a,1,PaintOperation('unknown','f','path',('paint:888',)),accounted=accounted)
            r=review_timing_from_page(**b,attachment_sources=sources)
            self.assertIsNone(r.peers[0].clock)
            self.assertIsNone(r.review.preferred_index)

    def test_competing_slash_or_stem_role_blocks_clock(self):
        a,sources=slash_fixture(mark=False)
        b=a|{'matches':tuple(replace(g,alternatives=(('notehead.filled',.8),)) if g.operation_id==101 else g for g in a['matches'])}
        self.assertIsNone(review_timing_from_page(**b,attachment_sources=sources).peers[0].clock)
        rival=Rule(18,106,18,126,'rival',.6)
        self.assertIsNone(review_timing_from_page(**a,attachment_sources=replace(sources,rules=sources.rules+(rival,))).peers[0].clock)

    def test_unassigned_rhythm_mark_blocks_clock(self):
        a,sources=slash_fixture(mark=False)
        a=add_op(a,1,PaintOperation('unknown-dot','Tj','text',('glyph:777',)))
        a['matches']+=(gm(777,'dot.augmentation',(20,131,22,133)),)
        self.assertIsNone(review_timing_from_page(**a,attachment_sources=sources).peers[0].clock)

    def test_one_slash_part_cannot_supply_two_independent_votes(self):
        a,sources=slash_fixture(mark=False)
        # One slash part alone may not establish a preference; the second
        # instrument is removed from the independent page layout as well.
        a.update(scopes=a['scopes'][:2],results=a['results'][:2],
                 ownership=replace(a['ownership'],bindings=a['ownership'].bindings[:2]),
                 event_read=replace(a['event_read'],events=tuple(e for e in a['event_read'].events if e.staff!=2)),
                 matches=tuple(g for g in a['matches'] if g.operation_id<201))
        sources=replace(sources,staves=sources.staves[:2],heads=tuple(h for h in sources.heads if h.match.operation_id<201))
        r=review_timing_from_page(**a,attachment_sources=sources)
        self.assertIsInstance(r.peers[0].clock,ScopedSlashTiming)
        self.assertIsNone(r.review.preferred_index)

    def test_complete_slash_part_with_companion_whole_rest(self):
        from smart_music_recognition.native_rests import RestPlacement
        from smart_music_recognition.native_score import StaffBinding
        a,sources=slash_fixture(mark=False)
        t,p,q=a['scopes'];p=replace(p,staffs=(1,3),region=(0,100,140,300))
        q=replace(q,region=(0,300,140,400));a['scopes']=(t,p,q)
        rows=list(a['results'])
        for i,sc in ((1,p),(2,q)):
            sid,r=rows[i];rows[i]=(sid,replace(r,region=sc.region))
        a['results']=tuple(rows)
        rest=gm(778,'rest.whole',(65,234,75,238))
        a=add_op(a,1,PaintOperation('companion-rest','Tj','text',('glyph:778',)))
        a['rest_read']=replace(a['rest_read'],placements=(RestPlacement(rest,((3,0,'synthetic'),),
            None,'unresolved-whole-or-multimeasure-rest'),))
        def moved(g):
            if g.operation_id<201:return g
            # The third instrument now occupies the next physical band.
            l,t,r,b=g.box;x,y=g.occurrence.origin
            return gm(g.operation_id,g.preferred,(l,t+100,r,b+100),(x,y+100))
        a['matches']=tuple(moved(g) for g in a['matches'])+(rest,)
        a['ownership']=replace(a['ownership'],bindings=a['ownership'].bindings+(
            StaffBinding(2,0,3,'P',2,'original companion staff'),))
        def shift(rule):
            return replace(rule,y0=rule.y0+100,y1=rule.y1+100) if rule.y0>=200 else rule
        rules=tuple(shift(r) for r in sources.rules)
        staves=sources.staves[:2]+(replace(sources.staves[2],lines=tuple(shift(r) for r in sources.staves[2].lines)),)
        companion=tuple(Rule(0,214+j*10,140,214+j*10,f'companion-{j}',.5) for j in range(5))
        rules+=companion;staves+=(VectorStaff(0,140,companion,10),)
        bounds={i:(BarBoundary(0,(),'left-edge'),BarBoundary(140,(),'right-edge')) for i in range(4)}
        heads=place_vector_heads(a['matches'],rules,staves,page=2,boundaries=bounds)
        sources=PeerAttachmentSources(tuple(heads),staves,rules)
        out=review_timing_from_page(**a,attachment_sources=sources)
        self.assertEqual(out.status,'conditional-peer-preference')
        self.assertIsInstance(out.peers[0].clock,ScopedSlashTiming)
        events=out.peers[0].clock.screen.events
        self.assertEqual((events[-1].staff,events[-1].whole_measure_rest,events[-1].duration),(3,True,F(5,2)))
        self.assertTrue(all(len({p for p,_ in e.peers})==2 for e in out.review.audits[out.review.preferred_index]))
        a['rest_read']=replace(a['rest_read'],placements=())
        self.assertIsNone(review_timing_from_page(**a,attachment_sources=sources).peers[0].clock)

    def test_mixed_part_supplies_independent_clock_with_slash_or_pitched_flag(self):
        for pitched in ((102,),(101,),(101,103)):
            with self.subTest(pitched=pitched):
                a,sources=mixed_fixture(pitched=pitched)
                r=review_timing_from_page(**a,attachment_sources=sources)
                self.assertEqual(r.status,'conditional-peer-preference')
                clock=r.peers[0].clock
                self.assertIsInstance(clock,ScopedSlashTiming)
                self.assertEqual(clock.screen.status,'unique-mixed-slash-candidate')
                self.assertEqual([(e.onset,e.duration) for e in clock.screen.events],
                                 [(F(0),F(1,2)),(F(1,2),F(1)),(F(3,2),F(1))])
                self.assertEqual(tuple(e.native.head_ids[0] for e in clock.screen.events if e.native),pitched)
                self.assertTrue(all(e.native is None for e in clock.screen.events if e.head is not None))
                self.assertTrue(all(h.pitch is None for e in clock.screen.events if e.native for h in e.native.heads))
                self.assertEqual(r.target.screen.paths[r.review.preferred_index].elapsed,(F(1,2),F(1),F(1)))

    def test_mixed_pitched_geometry_must_agree_with_event(self):
        a,sources=mixed_fixture()
        ev=a['event_read'];events=tuple(replace(e,heads=(replace(e.heads[0],step=5),))
            if e.staff==1 else e for e in ev.events)
        a['event_read']=replace(ev,events=events)
        r=review_timing_from_page(**a,attachment_sources=sources)
        self.assertIsNone(r.peers[0].clock)
        self.assertEqual(r.peers[0].status,'unresolved-mixed-head-ownership')

    def test_mixed_ordinary_flag_must_be_exclusively_owned(self):
        a,sources=mixed_fixture(pitched=(101,))
        # Preserve positive identity and replay but move the flag to the next slash tip.
        a['matches']=tuple(gm(g.operation_id,g.preferred,(53,105,60,125),(53,105))
            if g.operation_id==111 else g for g in a['matches'])
        r=review_timing_from_page(**a,attachment_sources=sources)
        self.assertIsNone(r.peers[0].clock)
        self.assertEqual(r.peers[0].status,'unresolved-slash-competing-flag')

    def test_mixed_part_abstains_on_missing_or_unrecognized_pitched_event(self):
        a,sources=mixed_fixture()
        a['event_read']=replace(a['event_read'],events=tuple(e for e in a['event_read'].events if e.staff!=1))
        r=review_timing_from_page(**a,attachment_sources=sources)
        self.assertIsNone(r.peers[0].clock)
        self.assertIsNone(r.review.preferred_index)

    def test_mixed_clock_accepts_positive_pitched_dot_only_with_exclusive_role(self):
        a,sources=mixed_fixture()
        dot=gm(777,'dot.augmentation',(56,128,58,130))
        flag=gm(778,'flag.eighth',(103,105,110,125),(103,105))
        a['matches']+=(dot,flag)
        a=add_op(a,1,PaintOperation('positive-dot','Tj','text',('glyph:777',)))
        a=add_op(a,1,PaintOperation('positive-slash-flag','Tj','text',('glyph:778',)))
        read=a['event_read'];a['event_read']=replace(read,events=tuple(
            replace(e,rhythm=replace(e.rhythm,dots=(1,),dot_sources=(777,))) if e.staff==1 else e
            for e in read.events))
        result=review_timing_from_page(**a,attachment_sources=sources)
        clock=result.peers[0].clock
        self.assertIsInstance(clock,ScopedSlashTiming)
        self.assertEqual([e.duration for e in clock.screen.events],[F(1,2),F(3,2),F(1,2)])
        # The second instrument disagrees at the final attack. That column
        # supplies no consensus evidence; the independent clock is not altered.
        self.assertIn(3,result.review.uncorroborated)
        a['event_read']=replace(a['event_read'],unresolved_relations=(777,))
        self.assertIsNone(review_timing_from_page(**a,attachment_sources=sources).peers[0].clock)

    def test_mixed_pitched_beam_group_requires_complete_positive_membership(self):
        a,sources=mixed_fixture(pitched=(102,103))
        a['matches']=tuple(g for g in a['matches'] if g.operation_id!=111)
        sid,r=a['results'][1];r=replace(r,inventory=tuple(o for o in r.inventory if o.id!='g111'),
                                      accounted=tuple(i for i in r.accounted if i!='g111'))
        a['results']=(a['results'][0],(sid,r),a['results'][2])
        for i,x in ((777,56),(778,106)):
            a['matches']+=(gm(i,'dot.augmentation',(x,128,x+2,130)),)
            a=add_op(a,1,PaintOperation(f'positive-dot-{i}','Tj','text',(f'glyph:{i}',)))
        a=add_op(a,1,PaintOperation('positive-beam','f','path',('paint:880',)))
        ev=a['event_read'];stems=tuple(e.stem for e in ev.events if e.staff==1)
        a['event_read']=replace(ev,events=tuple(
            replace(e,rhythm=replace(e.rhythm,base_options=(F(1,2),F(1,4)),dots=(1,),
                basis='beam-lower-bound',primary_beams=(880,),primary_members=((880,stems),),
                dot_sources=(777 if e.head_ids==(102,) else 778,))) if e.staff==1 else e
            for e in ev.events))
        result=review_timing_from_page(**a,attachment_sources=sources)
        clock=result.peers[0].clock
        self.assertIsInstance(clock,ScopedSlashTiming)
        self.assertEqual([e.duration for e in clock.screen.events],[F(1),F(3,4),F(3,4)])
        self.assertIsNone(result.review.preferred_index)
        a['event_read']=replace(a['event_read'],events=tuple(replace(e,rhythm=replace(e.rhythm,
            primary_members=((880,(e.stem,)),))) if e.head_ids==(103,) else e for e in a['event_read'].events))
        self.assertIsNone(review_timing_from_page(**a,attachment_sources=sources).peers[0].clock)

    def test_mixed_clock_cannot_invent_written_values_to_fill_capacity(self):
        a,sources=mixed_fixture(pitched=(102,103))
        ev=a['event_read'];events=[]
        for e in ev.events:
            if e.staff==1:
                # No positive flags or dots: replacing two quarter values
                # by an eighth and a dotted quarter still totals two beats.
                rhythm=replace(e.rhythm,base_options=(F(1,2),) if e.head_ids==(102,) else (F(1),),
                               dots=(0,) if e.head_ids==(102,) else (1,))
                e=replace(e,rhythm=rhythm)
            events.append(e)
        a['event_read']=replace(ev,events=tuple(events))
        r=review_timing_from_page(**a,attachment_sources=sources)
        self.assertIsNone(r.peers[0].clock)
        self.assertEqual(r.peers[0].status,'unresolved-slash-clock-source')

    def test_mixed_parallel_staves_count_as_one_part(self):
        a,sources=slash_fixture(mark=False)
        t,p,q=a['scopes'];p=replace(p,staffs=(1,2),region=(0,100,140,300))
        a['scopes']=(t,p)
        (sid0,r0),(sid1,r1),(sid2,r2)=a['results']
        # The structural bar atom is shared by the two original fences;
        # it appears once in the joined complete part inventory.
        r=replace(r1,region=p.region,inventory=r1.inventory+r2.inventory[1:],
                  accounted=r1.accounted+r2.accounted[1:],accounted_rules=r1.accounted_rules+r2.accounted_rules)
        a['results']=((sid0,r0),(p.id,r))
        a['ownership']=replace(a['ownership'],bindings=tuple(replace(b,part_id='P',part_staff=2)
            if b.staff==2 else b for b in a['ownership'].bindings))
        # Positive flag geometry for the pitched companion's stem tip.
        a['matches']=tuple(gm(g.operation_id,g.preferred,(18,210,25,230),(18,210))
            if g.operation_id==211 else g for g in a['matches'])
        result=review_timing_from_page(**a,attachment_sources=sources)
        self.assertIsNone(result.review.preferred_index)
        clock=result.peers[0].clock
        self.assertIsInstance(clock,ScopedSlashTiming)
        self.assertEqual(clock.scope.staffs,(1,2))
        self.assertEqual([e.staff for e in clock.screen.events if e.native],[2,2,2])
        # Missing one physical companion event prevents that part voting.
        a['event_read']=replace(a['event_read'],events=tuple(e for e in a['event_read'].events if e.head_ids!=(202,)))
        self.assertIsNone(review_timing_from_page(**a,attachment_sources=sources).peers[0].clock)

    def test_public_slash_screen_does_not_accept_confirmed_override(self):
        with self.assertRaises(TypeError):
            screen_slash_rhythm(None,None,(),(),(),(),spacing=10,capacity=4,rule_members={},
                filled_slash_ids=(),reference='synthetic',_confirmed_auxiliary=('paint:1',))


if __name__=='__main__':unittest.main()
