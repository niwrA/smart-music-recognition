import unittest
from dataclasses import replace
from smart_music_recognition.native_header_consensus import *
from smart_music_recognition.vector_notes import PlacedHead,PositionEvidence
from smart_music_recognition.vector_context import ClefCandidate,ClefContext
from smart_music_recognition.vector_evidence import Rule,VectorStaff
from test_glyph_relations import gm

class HeaderConsensusTests(unittest.TestCase):
    def fixture(self):
        staves=[];matches=[];heads=[];contexts=[]
        for i in range(3):
            y=100*i+10
            staves.append(VectorStaff(0,200,tuple(Rule(0,y+j*10,200,y+j*10,f'{i}:{j}',.6) for j in range(5)),10))
            c=gm(i*10+1,'clef.g',(5,y-9,16,y+46),(5,y+20))
            # F sharp on top line
            k=gm(i*10+2,'accidental.sharp',(20,y-8,26,y+8),(20,y))
            h=gm(i*10+3,'notehead.filled',(60,y+16,72,y+24))
            matches.extend((c,k,h))
            heads.append(PlacedHead(h,(PositionEvidence(i,4,0.,(),None,0,()),)))
            contexts.append(ClefContext(i,(ClefCandidate(i,'treble-clef',c,0.,1,i),),(),()))
        return matches,heads,staves,contexts
    def read(self,fixture):
        return propose_continuation_fences(*fixture,page=2,boundaries=(0,190))
    def test_consensus_and_body_accidental(self):
        f=self.fixture()
        f[0].append(gm(99,'accidental.natural',(48,22,55,42),(48,30)))
        r=self.read(f)
        self.assertEqual(len(r),3)
        self.assertEqual(r[0].signature.key.fifths,1)
        self.assertEqual(r[0].corroborating_staffs,(0,1,2))
        self.assertLess(r[0].left,48)
        self.assertEqual(r[0].rest_interval().measure,0)
    def test_wrong_pitch_unknown_and_no_peer_abstain(self):
        f=self.fixture()
        f[0][1]=replace(f[0][1],occurrence=replace(f[0][1].occurrence,origin=(20,15)))
        self.assertFalse(self.read(f))
        f=self.fixture()
        f[0].append(gm(99,'meter.digit',(35,12,43,30)))
        self.assertFalse(self.read(f))
        f=self.fixture()
        f[0][1]=replace(f[0][1],preferred=None,status='unresolved')
        self.assertFalse(self.read(f))
    def test_column_disagreement_and_source_scope(self):
        f=self.fixture()
        m=f[0][1]
        f[0][1]=replace(m,box=(25,m.box[1],31,m.box[3]),occurrence=replace(m.occurrence,origin=(25,m.occurrence.origin[1])))
        self.assertFalse(self.read(f))
        f=self.fixture()
        r=self.read(f)
        from types import SimpleNamespace
        scope=SimpleNamespace(page=2,measure=0,staffs=(0,))
        self.assertEqual(header_scope_claims(scope,r,document=f[0][0].occurrence.key.document),('glyph:2',))
        self.assertEqual(header_scope_claims(SimpleNamespace(page=2,measure=1,staffs=(0,)),r,document=f[0][0].occurrence.key.document),())
        with self.assertRaises(ValueError):header_scope_claims(scope,r,document='different')

    def test_slash_starts_supply_header_fence(self):
        from smart_music_recognition.native_rhythmic_slashes import SlashRead,SlashPlacement
        f=self.fixture()
        h=f[1].pop(0); m=replace(h.match,preferred='notehead.slash')
        f[0][2]=m
        r=SlashRead(m,(SlashPlacement('fixture',0,0,'stem','down',66),))
        self.assertFalse(self.read(f))
        self.assertEqual(len(propose_continuation_fences(*f,page=2,boundaries=(0,190),slash_reads=(r,))),3)
        self.assertFalse(propose_continuation_fences(*f,page=2,boundaries=(0,190),slash_reads=(replace(r,conflict='ambiguous'),)))
