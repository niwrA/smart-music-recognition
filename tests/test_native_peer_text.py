"""Original source text/geometry tests; no protected score material."""
from dataclasses import replace
import unittest

from test_glyph_relations import DOC,gm
from test_native_peer_auxiliary import geometry_fixture
from test_native_peer_clocks import add_op
from smart_music_recognition.glyph_evidence import GlyphKey,GlyphOccurrence,GlyphOutline,GlyphMatch
from smart_music_recognition.native_peer_clocks import review_timing_from_page
from smart_music_recognition.native_peer_text import (
    ReviewedLyricLane,PeerTextSources,propose_peer_text_spans,confirmed_text_members)
from smart_music_recognition.native_pdf_inventory import PaintOperation


def letter(i,c,x,page=2,y=194,font=20):
    return GlyphOccurrence(page,i,GlyphKey(DOC,font,i),'original fixture',c,(x,y),10,10,
                           GlyphOutline('c'*64,1,(0,-.6,.4,0)))


def example():
    a,geo=geometry_fixture(ledger_steps=0,mark=False,dynamic=False)
    train=ReviewedLyricLane(tuple(letter(i,c,x,page=1) for i,c,x in ((1,'l',10),(2,'a',15),(3,'b',20))),
                            geo.staves[1],replace(a['scopes'][1],page=1),0,'reviewed original lyric letters')
    text=PeerTextSources((train,))
    # Two distinct literal tokens aligned with independently placed heads.
    # A hyphen is between them, not a dot or a beam.
    for i,c,x in ((700,'l',9),(701,'a',14),(702,'-',30),(703,'l',44),(704,'a',49)):
        g=letter(i,c,x)
        a['matches']+=(GlyphMatch(g,'unresolved',None,(),None),)
        a=add_op(a,1,PaintOperation(f'letter-{i}','Tj','text',(f'glyph:{i}',)))
    return a,geo,text


def propose(a,geo,text):
    return propose_peer_text_spans(*(a[k] for k in ('scopes','event_read','rest_read','matches','placements')),geo,text)


class NativePeerTextTests(unittest.TestCase):
    def test_exact_lyric_roles_restore_peer_without_modifying_glyph_matches(self):
        a,geo,text=example()
        spans=propose(a,geo,text)
        self.assertEqual({s.role for s in spans},{'lyric-token','lyric-separator'})
        self.assertEqual(sum(len(s.members) for s in spans),5)
        self.assertEqual({s.literal for s in spans},{'la','-'})
        self.assertTrue(all(s.anchor_heads for s in spans))
        self.assertEqual(review_timing_from_page(**a).peers[0].status,'unresolved-rhythmic-identity')
        result=review_timing_from_page(**a,attachment_sources=geo,text_sources=text)
        self.assertEqual(result.status,'conditional-peer-preference')
        self.assertEqual(result.target_unexplained_operations,('target-opaque',))
        self.assertTrue(all(m.preferred is None for m in a['matches'] if m.operation_id>=700))

    def test_music_identity_or_competing_candidate_cannot_be_excluded(self):
        a,geo,text=example()
        b=a|{'matches':tuple(replace(m,alternatives=(('rest.eighth',0.,1,1),))
                               if m.operation_id==700 else m for m in a['matches'])}
        roles=propose(b,geo,text)
        self.assertFalse(any('glyph:700' in s.members or s.role=='lyric-separator' for s in roles))
        self.assertNotEqual(review_timing_from_page(**b,attachment_sources=geo,text_sources=text).peers[0].status,
                            'independent-clock-candidate')

    def test_incomplete_atomic_operation_or_missing_replay_cannot_be_excluded(self):
        a,geo,text=example();spans=propose(a,geo,text)
        sid,r=a['results'][1]
        bad=replace(r,inventory=tuple(replace(op,members=('glyph:700','glyph:888'))
                      if op.id=='letter-700' else op for op in r.inventory))
        b=a|{'results':(a['results'][0],(sid,bad),a['results'][2])}
        self.assertNotIn('glyph:701',confirmed_text_members(spans,b['results'])[sid])
        self.assertNotEqual(review_timing_from_page(**b,attachment_sources=geo,text_sources=text).peers[0].status,
                            'independent-clock-candidate')
        bad=replace(r,accounted=tuple(x for x in r.accounted if x!='letter-700'))
        b=a|{'results':(a['results'][0],(sid,bad),a['results'][2])}
        self.assertNotIn('glyph:701',confirmed_text_members(spans,b['results'])[sid])
        self.assertEqual(review_timing_from_page(**b,attachment_sources=geo,text_sources=text).peers[0].status,
                         'unresolved-visual')

    def test_earlier_training_and_exact_scope_required(self):
        a,geo,text=example();t=text.lyric_lanes[0]
        for bad in (replace(t,scope=replace(t.scope,page=2)),
                    replace(t,reference=''),replace(t,scope=replace(t.scope,region=(0,100,140,186)))):
            with self.assertRaises(ValueError):propose(a,geo,PeerTextSources((bad,)))
        with self.assertRaises(ValueError):review_timing_from_page(**a,text_sources=text)

    def test_unresolved_anchor_and_foreign_lane_abstain(self):
        a,geo,text=example()
        b=a|{'event_read':replace(a['event_read'],unresolved_heads=(101,))}
        self.assertFalse(propose(b,geo,text))
        t=text.lyric_lanes[0]
        self.assertFalse(propose(a,geo,PeerTextSources((replace(t,scope=replace(t.scope,part_id='other')),))))

    def test_competing_slash_blocks_anchor(self):
        a,geo,text=example()
        slash=gm(799,'notehead.slash',(10,130,18,138))
        b=a|{'matches':a['matches']+(slash,)}
        self.assertFalse(propose(b,geo,text))

    def test_no_public_unknown_text_override_and_stale_replay(self):
        from smart_music_recognition.native_rhythm_screen import screen_native_rhythm
        a,geo,text=example();spans=propose(a,geo,text)
        sid,r=a['results'][1]
        with self.assertRaises(TypeError):
            screen_native_rhythm(a['scopes'][1],r,(),a['event_read'],a['rest_read'],a['matches'],
                                  capacity=a['capacity'],reference='fixture',_confirmed_text=('glyph:700',))
        stale=replace(r,document='f'*64)
        self.assertFalse(confirmed_text_members(spans,(a['results'][0],(sid,stale),a['results'][2]))[sid])

    def test_cross_part_observed_text_stays_unconfirmed(self):
        a,geo,text=example();spans=propose(a,geo,text)
        a=add_op(a,0,PaintOperation('letter-700','Tj','text',('glyph:700',)))
        got=confirmed_text_members(spans,a['results'])
        self.assertNotIn('glyph:700',got[a['scopes'][1].id])
        self.assertEqual(review_timing_from_page(**a,attachment_sources=geo,text_sources=text).status,
                         'unresolved-target-crossing')
