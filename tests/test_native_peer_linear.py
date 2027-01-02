"""Original synthetic clocks and source-stroke evidence (not score excerpts)."""
from dataclasses import replace
from fractions import Fraction as F
import unittest

from test_native_peer_clocks import fixture,add_op
from test_glyph_relations import DOC,gm
from smart_music_recognition.native_peer_clocks import (PeerArcSources,propose_peer_linear_spans,
                                                        review_timing_from_page)
from smart_music_recognition.native_pdf_inventory import PaintOperation
from smart_music_recognition.native_strokes import StraightStroke
from smart_music_recognition.vector_notes import PlacedHead,PositionEvidence
from smart_music_recognition.vector_evidence import Rule,VectorStaff


def example(cross_bar=False):
    a=fixture()
    if cross_bar:
        b=fixture(bar=1)
        a.update(scopes=a['scopes']+b['scopes'],results=a['results']+b['results'],
                 matches=a['matches']+b['matches'],
                 event_read=replace(a['event_read'],events=a['event_read'].events+b['event_read'].events))
    first,last=(103,1101) if cross_bar else (101,102)
    changed=next(m for m in a['matches'] if m.operation_id==last)
    l,t,r,b=changed.box
    a['matches']=tuple(replace(m,box=(l,t+10,r,b+10)) if m==changed else m for m in a['matches'])
    a['event_read']=replace(a['event_read'],events=tuple(replace(e,heads=(replace(e.heads[0],step=2),))
                 if e.head_ids==(last,) else e for e in a['event_read'].events))
    xend=280 if cross_bar else 140
    staves=tuple(VectorStaff(0,xend,tuple(Rule(0,i*100+34+j*10,xend,i*100+34+j*10,
                    f'staff-{i}-{j}',.5) for j in range(5)),10) for i in range(3))
    by={h.id:(e,h) for e in a['event_read'].events for h in e.heads}
    heads=tuple(PlacedHead(m,(PositionEvidence(by[m.operation_id][0].staff,by[m.operation_id][1].step,0,
          (),None,by[m.operation_id][0].measure,()),)) for m in a['matches'] if m.operation_id in by)
    stroke=StraightStroke(DOC,2,888,((107,134+80/55),(146,144-80/55)) if cross_bar else ((21,136),(42,142)),1)
    sources=PeerArcSources((),heads,staves,(stroke,))
    atom=PaintOperation('connector','S','path',(stroke.member,))
    a=add_op(a,1,atom)
    if cross_bar:a=add_op(a,4,atom)
    return a,sources,first,last


def propose(a,sources):
    return propose_peer_linear_spans(a['scopes'],a['event_read'],a['matches'],sources,
                              rule_members=a['rule_members'],placements=a['placements'])


def rewrite_atom(a,index,fn):
    rows=list(a['results']);sid,r=rows[index]
    rows[index]=(sid,replace(r,inventory=tuple(fn(op) if op.id=='connector' else op for op in r.inventory)))
    return a|{'results':tuple(rows)}


class PeerLinearTests(unittest.TestCase):
    def test_local_and_cross_bar_restore_peer_without_changing_written_duration(self):
        for cross in (False,True):
            with self.subTest(cross=cross):
                a,sources,_,_=example(cross)
                q=propose(a,sources);self.assertEqual(len(q),1)
                self.assertEqual(q[0].scope_ids,tuple(a['scopes'][i].id for i in ((1,4) if cross else (1,))))
                self.assertEqual(q[0].role,'unresolved-linear-connection')
                self.assertEqual(review_timing_from_page(**a).peers[0].status,
                                 'unresolved-crossing' if cross else 'unresolved-source-role')
                r=review_timing_from_page(**a,arc_sources=sources)
                self.assertEqual(r.status,'conditional-peer-preference')
                self.assertEqual(r.peers[0].clock.screen.paths[0].elapsed,(F(1,2),F(1),F(1)))

    def test_missing_or_unaccounted_second_region_keeps_uncertainty(self):
        a,sources,_,_=example(True)
        sid,r=a['results'][4]
        for inventory in (r.inventory,tuple(op for op in r.inventory if op.id!='connector')):
            broken=replace(r,inventory=inventory,accounted=tuple(x for x in r.accounted if x!='connector'))
            b=a|{'results':a['results'][:4]+((sid,broken),)+a['results'][5:]}
            p=review_timing_from_page(**b,arc_sources=sources).peers[0]
            self.assertIsNone(p.clock)
            self.assertIn(p.status,('unresolved-crossing','unresolved-source-role'))

    def test_compound_or_nonstroke_operation_is_not_confirmation(self):
        a,sources,_,_=example()
        for fn in (lambda op:replace(op,operator='f'),lambda op:replace(op,members=('paint:888','paint:889'))):
            b=rewrite_atom(a,1,fn)
            p=review_timing_from_page(**b,arc_sources=sources).peers[0]
            self.assertEqual(p.status,'unresolved-source-role')

    def test_any_foreign_observation_vetoes_connector(self):
        a,sources,_,_=example(True)
        atom=next(op for op in a['results'][1][1].inventory if op.id=='connector')
        a=add_op(a,0,atom)
        self.assertEqual(review_timing_from_page(**a,arc_sources=sources).status,'unresolved-target-crossing')

    def test_structural_rhythmic_and_source_alias_competitors_veto(self):
        a,sources,_,_=example()
        p=a['scopes'][1]
        cases=(a|{'scopes':(a['scopes'][0],replace(p,structural_rules=p.structural_rules+('rule-rival',)),a['scopes'][2]),
                  'rule_members':a['rule_members']|{'rule-rival':'paint:888'}},
               a|{'event_read':replace(a['event_read'],unresolved_beams=(888,))},
               a|{'event_read':replace(a['event_read'],events=tuple(replace(e,stem='paint:888')
                         if e.head_ids==(101,) else e for e in a['event_read'].events))},
               a|{'rule_members':a['rule_members']|{'paint:888':'paint:889'}})
        for b in cases:self.assertFalse(propose(b,sources))

    def test_endpoint_must_match_unique_event_and_measured_lattice(self):
        a,sources,first,last=example()
        h=next(h for h in sources.heads if h.match.operation_id==last)
        for p in (replace(h.position,residual=.5),replace(h.position,step=h.position.step-1)):
            b=replace(sources,heads=tuple(replace(q,positions=(p,)) if q==h else q for q in sources.heads))
            self.assertFalse(propose(a,b))
        b=a|{'event_read':replace(a['event_read'],unresolved_heads=(first,))}
        self.assertFalse(propose(b,sources))
        b=replace(sources,heads=tuple(replace(q,positions=q.positions*2) if q==h else q for q in sources.heads))
        self.assertFalse(propose(a,b))

    def test_possible_unplaced_head_or_slash_prevents_claim(self):
        a,sources,_,_=example()
        for kind in ('notehead.filled','notehead.slash'):
            m=gm(700,kind,(29,135,37,143))
            b=a|{'matches':a['matches']+(m,)}
            geo=replace(sources,heads=sources.heads+(PlacedHead(m,()),)) if kind=='notehead.filled' else sources
            self.assertFalse(propose(b,geo))

    def test_foreign_document_or_duplicate_stroke_is_rejected(self):
        a,sources,_,_=example();stroke=sources.strokes[0]
        for ss in ((replace(stroke,document='0'*64),),(replace(stroke,page=3),),(stroke,stroke)):
            with self.assertRaises(ValueError):propose(a,replace(sources,strokes=ss))
