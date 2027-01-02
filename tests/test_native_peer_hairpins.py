"""Original source-path geometry, not score-derived examples."""
from dataclasses import replace
import unittest

from test_native_peer_auxiliary import geometry_fixture
from test_native_peer_clocks import add_op,fixture
from test_glyph_relations import gm
from smart_music_recognition.native_peer_clocks import (
    PeerArcSources,propose_peer_hairpin_spans,review_timing_from_page)
from smart_music_recognition.native_pdf_inventory import PaintOperation
from smart_music_recognition.vector_shapes import PaintedPath


def hairpin(shift=20,operation=888):
    points=((20,10),(0,8),(0,8.5),(17.5,10.25),(0,12),(0,12.5),(20,10.5))
    return PaintedPath(2,operation,tuple(('m' if i==0 else 'l',
              ((4*x+shift,4*y+148),)) for i,(x,y) in enumerate(points)),'nonzero')


def example():
    a,geo=geometry_fixture(ledger_steps=0,mark=False,dynamic=False)
    s=a['scopes'][1]
    a['scopes']=(a['scopes'][0],replace(s,annotation_lanes=((1.5,179,138.5,199),)),a['scopes'][2])
    a=add_op(a,1,PaintOperation('hairpin','f','path',('paint:888',)))
    return a,PeerArcSources((hairpin(),),geo.heads,geo.staves)


def propose(a,sources):
    return propose_peer_hairpin_spans(a['scopes'],a['event_read'],a['matches'],sources,
                              rule_members=a['rule_members'],placements=a['placements'])


class PeerHairpinTests(unittest.TestCase):
    def test_local_hairpin_restores_peer_only_with_positive_shape(self):
        a,sources=example()
        spans=propose(a,sources)
        self.assertEqual(len(spans),1)
        self.assertEqual((spans[0].role,spans[0].members,spans[0].scope_ids),
                         ('hairpin',('paint:888',),(a['scopes'][1].id,)))
        self.assertEqual(review_timing_from_page(**a).peers[0].status,'unresolved-source-role')
        review=review_timing_from_page(**a,arc_sources=sources)
        self.assertEqual(review.status,'conditional-peer-preference')
        self.assertEqual(review.target_unexplained_operations,('target-opaque',))

    def test_distorted_or_missing_shape_does_not_waive_paint(self):
        a,sources=example()
        for paths in ((),(replace(hairpin(),commands=hairpin().commands[:4]),)):
            src=replace(sources,paths=paths)
            self.assertFalse(propose(a,src))
            self.assertEqual(review_timing_from_page(**a,arc_sources=src).peers[0].status,
                             'unresolved-source-role')

    def test_lane_must_be_independent_and_exact(self):
        a,sources=example()
        s=a['scopes'][1]
        for lanes in ((),((1.5,125,138.5,199),),((30,179,138.5,199),),
                      s.annotation_lanes*2,((1.5,179,138.5,201),)):
            b=a|{'scopes':(a['scopes'][0],replace(s,annotation_lanes=lanes),a['scopes'][2])}
            self.assertFalse(propose(b,sources))

    def test_structural_and_rhythmic_competitors_veto(self):
        a,sources=example()
        s=a['scopes'][1]
        b=a|{'scopes':(a['scopes'][0],replace(s,structural_rules=s.structural_rules+('paint:888',)),a['scopes'][2])}
        self.assertFalse(propose(b,sources))
        b=a|{'event_read':replace(a['event_read'],unresolved_beams=(888,))}
        self.assertFalse(propose(b,sources))
        e=a['event_read'].events[3]
        b=a|{'event_read':replace(a['event_read'],events=tuple(replace(x,stem='paint:888') if x==e else x for x in a['event_read'].events))}
        self.assertFalse(propose(b,sources))

    def test_exact_replay_not_just_shape_and_partial_atomic_operation(self):
        a,sources=example()
        sid,r=a['results'][1]
        partial=replace(r,inventory=tuple(replace(op,members=('paint:888','paint:889'))
                         if op.id=='hairpin' else op for op in r.inventory))
        b=a|{'results':(a['results'][0],(sid,partial),a['results'][2])}
        self.assertEqual(review_timing_from_page(**b,arc_sources=sources).peers[0].status,
                         'unresolved-source-role')
        missing=replace(r,accounted=tuple(x for x in r.accounted if x!='hairpin'))
        b=a|{'results':(a['results'][0],(sid,missing),a['results'][2])}
        self.assertEqual(review_timing_from_page(**b,arc_sources=sources).peers[0].status,
                         'unresolved-visual')

    def test_cross_bar_shape_requires_all_joined_lanes(self):
        a,sources=example()
        p=a['scopes'][1]
        next_scope=replace(p,measure=1,region=(140,100,280,200),
                           annotation_lanes=((141.5,179,278.5,199),))
        b=a|{'scopes':a['scopes']+(next_scope,)}
        src=replace(sources,paths=(hairpin(100),))
        self.assertEqual(propose(b,src)[0].scope_ids,(p.id,next_scope.id))
        self.assertFalse(propose(b|{'scopes':a['scopes']+(replace(next_scope,annotation_lanes=()),)},src))
        # Cross-part ownership cannot be turned into a same-part lane.
        self.assertFalse(propose(b|{'scopes':a['scopes']+(replace(next_scope,part_id='other'),)},src))
