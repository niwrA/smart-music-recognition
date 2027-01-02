"""Original bounded chord labels and physical lanes, no private score data."""
from dataclasses import replace
import unittest

from test_native_peer_text import letter,example
from test_native_peer_auxiliary import geometry_fixture
from test_native_peer_clocks import add_op
from test_glyph_relations import DOC
from smart_music_recognition.glyph_evidence import GlyphMatch,GlyphKey
from smart_music_recognition.native_chord_lanes import (
    ReviewedChordLabel,ReviewedChordLane,calibrate_chord_lane,read_chord_lane)
from smart_music_recognition.native_peer_text import PeerTextSources,propose_peer_text_spans
from smart_music_recognition.native_peer_clocks import review_timing_from_page
from smart_music_recognition.native_pdf_inventory import PaintOperation


def special(i,x,page=2,y=194):
    return replace(letter(i,'\ue001',x,page=page,y=y,font=21),key=GlyphKey(DOC,21,1))


def example_chords():
    a,geo=geometry_fixture(ledger_steps=0,mark=False,dynamic=False)
    s=a['scopes'][1]
    staff=geo.staves[1]
    train_s=(replace(s,page=1,region=(0,100,70,200)),
             replace(s,page=1,measure=1,region=(70,100,140,200)))
    train=ReviewedChordLane((
        ReviewedChordLabel((letter(1,'E',10,page=1),letter(2,'7',15,page=1)),train_s[0],(staff,)),
        ReviewedChordLabel((letter(3,'G',80,page=1),special(4,85,page=1),
                            letter(5,'m',90,page=1)),train_s[1],(staff,))),
        (20,),(),((special(4,85,page=1).key,'♯'),),'reviewed original chord examples')
    marks=(letter(700,'E',10),letter(701,'7',15),letter(702,'G',80),
           special(703,85),letter(704,'m',90))
    for g in marks:
        a['matches']+=(GlyphMatch(g,'unresolved',None,(),None),)
        a=add_op(a,1,PaintOperation(f'letter-{g.operation_id}','Tj','text',(f'glyph:{g.operation_id}',)))
    return a,geo,train,marks


def proposals(a,geo,training):
    return propose_peer_text_spans(*(a[k] for k in ('scopes','event_read','rest_read','matches','placements')),
                                   geo,PeerTextSources(chord_lanes=(training,)))


class ChordLaneTests(unittest.TestCase):
    def test_exact_mixed_font_chords_restore_peer(self):
        a,geo,t,_=example_chords()
        got=proposals(a,geo,t)
        self.assertEqual(len(got),2)
        self.assertEqual({q.role for q in got},{'chord-label'})
        self.assertEqual(sum(len(q.members) for q in got),5)
        self.assertEqual({q.literal for q in got},{'E7','G♯m'})
        self.assertFalse(any(q.anchor_heads for q in got))
        self.assertEqual(review_timing_from_page(**a).peers[0].status,'unresolved-rhythmic-identity')
        result=review_timing_from_page(**a,attachment_sources=geo,text_sources=PeerTextSources(chord_lanes=(t,)))
        self.assertEqual(result.status,'conditional-peer-preference')

    def test_single_label_or_unaligned_baselines_abstain(self):
        a,geo,t,gs=example_chords()
        p=calibrate_chord_lane(t,page=2,document=DOC)
        eligible={g.operation_id for g in gs}
        def read(x):
            return read_chord_lane(p,x,a['scopes'],geo.staves,eligible,page=2,document=DOC)
        self.assertFalse(read(gs[:2]))
        self.assertFalse(read(gs[:2]+tuple(replace(g,origin=(g.origin[0],186)) for g in gs[2:])))
        self.assertFalse(read(tuple(replace(g,origin=(g.origin[0],120)) for g in gs)))

    def test_unknown_intervening_glyph_and_rhythmic_competitor_abstain(self):
        a,geo,t,gs=example_chords()
        u=letter(799,'?',13,font=22)
        p=calibrate_chord_lane(t,page=2,document=DOC)
        self.assertFalse(read_chord_lane(p,gs+(u,),a['scopes'],geo.staves,
                         {g.operation_id for g in gs},page=2,document=DOC))
        b=a|{'matches':tuple(replace(m,alternatives=(('notehead.filled',0.,1,1),))
                               if m.operation_id==703 else m for m in a['matches'])}
        self.assertFalse(proposals(b,geo,t))

    def test_training_must_match_document_scope_and_reviewed_keys(self):
        a,geo,t,gs=example_chords()
        for bad in (replace(t,labels=t.labels[:1]),replace(t,reference=''),
                    replace(t,accidental_keys=((GlyphKey(DOC,21,99),'♯'),)),
                    replace(t,labels=(t.labels[0],replace(t.labels[1],scope=replace(t.labels[1].scope,page=2))))):
            with self.assertRaises(ValueError):calibrate_chord_lane(bad,page=2,document=DOC)

    def test_crossing_text_must_be_accounted_in_expected_regions(self):
        a,geo,t,gs=example_chords()
        a=add_op(a,0,PaintOperation('letter-700','Tj','text',('glyph:700',)))
        result=review_timing_from_page(**a,attachment_sources=geo,text_sources=PeerTextSources(chord_lanes=(t,)))
        self.assertEqual(result.status,'unresolved-target-crossing')
