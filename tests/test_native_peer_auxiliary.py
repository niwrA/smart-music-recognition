"""Original source-geometry fixtures for positive auxiliary written-clock roles."""
import unittest
from dataclasses import replace
from fractions import Fraction as F

from test_glyph_relations import gm
from test_native_peer_clocks import fixture,add_op
from smart_music_recognition.native_pdf_inventory import PaintOperation
from smart_music_recognition.native_peer_auxiliary import (PeerAttachmentSources,derive_peer_auxiliary_roles)
from smart_music_recognition.native_peer_clocks import (review_timing_from_page,propose_peer_timing_overlaps)
from smart_music_recognition.native_owned_overlap import confirm_owned_overlaps
from smart_music_recognition.vector_evidence import Rule,VectorStaff,BarBoundary
from smart_music_recognition.vector_notes import PlacedHead,place_vector_heads


def geometry_fixture(*, ledger_steps=1, mark=True, dynamic=True):
    a=fixture()
    # Peer P's first head is above the staff top by one or
    # two complete staff spaces. All other heads occupy their staff top.
    ledger_rules=tuple(Rule(3,134-10*k,25,134-10*k,f'ledger-{k}',.6)
                       for k in range(1,ledger_steps+1))
    mark_by={m.operation_id:m for m in a['matches']}
    if ledger_steps:
        mark_by[101]=replace(mark_by[101],box=(10,130-10*ledger_steps,18,138-10*ledger_steps))
    events=tuple(replace(e,heads=(replace(e.heads[0],step=-2*ledger_steps),))
                 if e.head_ids==(101,) else e for e in a['event_read'].events)
    a.update(matches=tuple(mark_by.values()),event_read=replace(a['event_read'],events=events))
    rules=[];staves=[]
    for i in range(3):
        top=100*i+34
        lines=tuple(Rule(0,top+j*10,140,top+j*10,f'staff-{i}-{j}',.5) for j in range(5))
        staves.append(VectorStaff(0,140,lines,10));rules.extend(lines)
    for e in events:
        h=mark_by[e.head_ids[0]]
        l,t,r,b=h.box;cy=(t+b)/2
        rules.append(Rule(r,cy-24,r,cy,e.stem,.6))
    rules.extend(ledger_rules)
    aliases=dict(a['rule_members'])
    for k,r in enumerate(ledger_rules,1):
        aliases[r.source]=f'paint:{800+k}'
        a=add_op(a,1,PaintOperation(f'ledger-{k}','f','path',(aliases[r.source],)))
    a['rule_members']=aliases
    if mark:
        # Positive staccato close below the independently placed peer head.
        cy=134-10*ledger_steps
        g=gm(700,'articulation.staccato',(12,cy+6,16,cy+10))
        a=add_op(a,1,PaintOperation('mark','Tj','text',('glyph:700',)))
        a['matches']+= (g,)
    if dynamic:
        g=gm(701,'dynamic.f',(65,184,80,192))
        a=add_op(a,1,PaintOperation('dynamic','Tj','text',('glyph:701',)))
        a['matches']+=(g,)
        a['scopes']=(a['scopes'][0],replace(a['scopes'][1],annotation_lanes=((2,180,138,198),)),a['scopes'][2])
    boundaries={i:(BarBoundary(0,(),'left-edge'),BarBoundary(140,(),'right-edge')) for i in range(3)}
    heads=place_vector_heads(a['matches'],rules,staves,page=2,boundaries=boundaries)
    return a,PeerAttachmentSources(tuple(heads),tuple(staves),tuple(rules))


def derive(a,sources):
    return derive_peer_auxiliary_roles(*(a[k] for k in ('scopes','event_read','rest_read','matches','placements')),
                                       sources,rule_members=a['rule_members'])


class PositiveAuxiliaryClockTests(unittest.TestCase):
    def test_complete_ledger_articulation_and_dynamic_restore_peer(self):
        a,sources=geometry_fixture()
        roles=derive(a,sources)
        self.assertEqual({r.role for r in roles},{'ledger','articulation.staccato','dynamic:f'})
        self.assertEqual({r.scope_id for r in roles},{a['scopes'][1].id})
        self.assertEqual(review_timing_from_page(**a).peers[0].status,'unresolved-source-role')
        review=review_timing_from_page(**a,attachment_sources=sources)
        self.assertEqual(review.status,'conditional-peer-preference')
        self.assertEqual(review.peers[0].clock.screen.paths[0].elapsed,(F(1,2),F(1),F(1)))
        self.assertEqual(review.target_unexplained_operations,('target-opaque',))

    def test_missing_intervening_ledger_or_competing_stroke_not_accepted(self):
        a,sources=geometry_fixture(ledger_steps=2,mark=False,dynamic=False)
        self.assertEqual(len([x for x in derive(a,sources) if x.role=='ledger']),2)
        missing=replace(sources,rules=tuple(r for r in sources.rules if r.source!='ledger-1'))
        self.assertFalse(derive(a,missing))
        # Two distinct atomic strokes at a required lattice level veto the
        # complete ledger sequence, even if a caller retains a stale choice.
        duplicate=Rule(3,124,25,124,'rival',.6)
        b=a|{'rule_members':a['rule_members']|{'rival':'paint:898'}}
        self.assertFalse(derive(b,replace(sources,rules=sources.rules+(duplicate,))))

    def test_unmatched_and_ambiguous_head_cannot_authorize_ledger(self):
        a,sources=geometry_fixture(mark=False,dynamic=False)
        h=next(h for h in sources.heads if h.match.operation_id==101)
        amb=replace(h,positions=h.positions+(replace(h.position,staff=0),))
        changed=replace(sources,heads=tuple(amb if q==h else q for q in sources.heads))
        self.assertFalse(derive(a,changed))
        b=a|{'event_read':replace(a['event_read'],unresolved_heads=(101,))}
        self.assertFalse(derive(b,sources))

    def test_ledger_aliasing_structure_or_rhythm_is_not_a_positive_role(self):
        a,sources=geometry_fixture(mark=False,dynamic=False)
        b=a|{'rule_members':a['rule_members']|{'ledger-1':'paint:999'}}
        self.assertFalse(derive(b,sources))
        stem=next(e.stem for e in a['event_read'].events if e.head_ids==(101,))
        b=a|{'rule_members':a['rule_members']|{'ledger-1':stem}}
        self.assertFalse(derive(b,sources))

    def test_rhythmic_alternative_and_nearby_unresolved_head_veto_articulation(self):
        a,sources=geometry_fixture(ledger_steps=0,dynamic=False)
        self.assertEqual([x.role for x in derive(a,sources)],['articulation.staccato'])
        b=a|{'matches':tuple(replace(m,alternatives=(('dot.augmentation',0.,1,1),))
                               if m.operation_id==700 else m for m in a['matches'])}
        self.assertFalse(derive(b,sources))
        h=gm(799,'notehead.filled',(12,143,20,151))
        b=a|{'matches':a['matches']+(h,)}
        self.assertFalse(derive(b,replace(sources,heads=sources.heads+(PlacedHead(h,()),))))
        with self.assertRaises(ValueError):derive(a,replace(sources,heads=sources.heads[:-1]))

    def test_rhythmic_slash_anchor_prevents_misattributed_articulation(self):
        a,sources=geometry_fixture(ledger_steps=0,dynamic=False)
        self.assertEqual([x.role for x in derive(a,sources)],['articulation.staccato'])
        slash=gm(799,'notehead.slash',(12,143,20,151))
        b=a|{'matches':a['matches']+(slash,)}
        self.assertFalse(derive(b,sources))

    def test_dynamic_must_be_in_one_nonstaff_lane(self):
        a,sources=geometry_fixture(ledger_steps=0,mark=False)
        self.assertEqual([x.role for x in derive(a,sources)],['dynamic:f'])
        p=a['scopes'][1]
        for lanes in ((),((2,140,138,198),),p.annotation_lanes*2):
            b=a|{'scopes':(a['scopes'][0],replace(p,annotation_lanes=lanes),a['scopes'][2])}
            self.assertFalse(derive(b,sources))

    def test_owned_auxiliary_crossing_needs_exact_second_replay(self):
        a,sources=geometry_fixture(mark=False,dynamic=False)
        atom=next(op for op in a['results'][1][1].inventory if op.id=='ledger-1')
        a=add_op(a,0,atom,accounted=False)
        crossings,proposals=propose_peer_timing_overlaps(*(a[k] for k in (
            'scopes','results','event_read','rest_read','matches','placements')),
            rule_members=a['rule_members'],attachment_sources=sources)
        self.assertEqual(len(proposals),1)
        self.assertEqual(proposals[0].owner,a['scopes'][1].id)
        first=confirm_owned_overlaps(a['scopes'],a['results'],crossings,proposals)
        self.assertFalse(first.explained)
        self.assertEqual(review_timing_from_page(**a,attachment_sources=sources,
                                                 owned_overlaps=first).status,'unresolved-target-crossing')
        sid,r=a['results'][0]
        results=((sid,replace(r,accounted=r.accounted+(atom.id,))),*a['results'][1:])
        proven=confirm_owned_overlaps(a['scopes'],results,crossings,proposals)
        b=a|{'results':results}
        self.assertEqual(review_timing_from_page(**b,attachment_sources=sources,
                                                 owned_overlaps=proven).status,'conditional-peer-preference')
        with self.assertRaises(ValueError):review_timing_from_page(**b,owned_overlaps=proven)

    def test_positive_auxiliary_role_must_appear_in_independent_inventory(self):
        a,sources=geometry_fixture(mark=False,dynamic=False)
        sid,r=a['results'][1]
        cropped=replace(r,inventory=tuple(o for o in r.inventory if o.id!='ledger-1'),
                        accounted=tuple(i for i in r.accounted if i!='ledger-1'))
        a['results']=(a['results'][0],(sid,cropped),a['results'][2])
        review=review_timing_from_page(**a,attachment_sources=sources)
        self.assertEqual(review.peers[0].status,'unresolved-clock-source')
        self.assertIsNone(review.review.preferred_index)
