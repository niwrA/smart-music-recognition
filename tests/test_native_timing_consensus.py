"""Original synthetic timing ambiguity, no private score fixtures."""
import unittest
from dataclasses import replace
from fractions import Fraction as F
from test_glyph_relations import gm,DOC
from smart_music_recognition.native_events import NativeEvent,NativeHead,WrittenRhythm
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.native_tuplets import BracketPlacement
from smart_music_recognition.native_tuplet_screen import _decode
from smart_music_recognition.native_timing_consensus import ScopedTiming,review_staff_timing


def lane(staff,part,*,reviewed=False,swap=False):
    start=10*staff+1;y=staff*100
    scope=MeasureScope(2,0,part,(staff,),0,(0,y,120,y+100),(),())
    def rhythm(base,dots=(0,)):
        return WrittenRhythm(tuple(base),dots,'reviewed' if reviewed else 'provisional',(),(),(),(),())
    rhythms=(rhythm((F(1,2),)),
             rhythm((F(1,2),),(int(swap),) if reviewed else (0,1)),
             rhythm((F(1,4) if swap else F(1,2),) if reviewed else (F(1,2),F(1,4))),
             rhythm((F(1),)))
    events=[];matches=[]
    for j,(x,rh) in enumerate(zip((10,35,60,95),rhythms)):
        k=start+j
        h=() if j==0 else (NativeHead(k,0,None,None,(),False),)
        label='notehead.filled' if h else 'rest.eighth'
        events.append(NativeEvent(2,staff,0,x,h,f'stem{k}' if h else None,'up' if h else None,rh,
                                  None if h else k,None if h else label))
        matches.append(gm(k,label,(x,y+30,x+8,y+38)))
    numeral=start+4;matches.append(gm(numeral,'tuplet.number',(35,y+10,40,y+18)))
    p=BracketPlacement(scope.id,staff,0,numeral,(start+5,start+6),(start,start+1,start+2),3,(2,),tuple(r.durations for r in rhythms[:3]),DOC)
    screen=_decode(staff,events,(p,),F(2),'original fixture',1000,128)
    return ScopedTiming(scope,DOC,screen,'independent fixture source review' if reviewed else 'unresolved candidates'),tuple(matches)


def proportional_lane(staff,part,*,written=None):
    # Two distinct written triplet encodings can describe the very same
    # elapsed vector: three unit values at 3:2, or three half units at 3:4.
    start=20*staff+1;y=staff*100
    scope=MeasureScope(2,0,part,(staff,),0,(0,y,120,y+100),(),())
    events=[];matches=[]
    for j,x in enumerate((10,35,60,95)):
        k=start+j
        if j==3:options,dots=(F(1),),(0,)
        elif written is None:options,dots=(F(1,2),F(1)),(0,)
        elif written[j]==F(3,2):options,dots=(F(1),),(1,)
        else:options,dots=(written[j],),(0,)
        rh=WrittenRhythm(options,dots,'synthetic source',(),(),(),(),())
        events.append(NativeEvent(2,staff,0,x,(NativeHead(k,0,None,None,(),False),),f'stem{k}','up',rh))
        matches.append(gm(k,'notehead.filled',(x,y+30,x+8,y+38)))
    numeral=start+4;matches.append(gm(numeral,'tuplet.number',(35,y+10,40,y+18)))
    p=BracketPlacement(scope.id,staff,0,numeral,(start+5,start+6),(start,start+1,start+2),3,(2,4),
                       tuple(e.rhythm.durations for e in events[:3]),DOC)
    screen=_decode(staff,events,(p,),F(3),'original proportional fixture',1000,128)
    return ScopedTiming(scope,DOC,screen,'independent fixture source review'),tuple(matches)


class TimingConsensusTests(unittest.TestCase):
    def fixture(self):
        t,tm=lane(0,'T');p,pm=lane(1,'P',reviewed=True);q,qm=lane(2,'Q',reviewed=True)
        return t,(p,q),tm+pm+qm
    def run_review(self,t,p,m):return review_staff_timing(t,p,m,capacity=2,spacing=10)
    def test_selects_only_with_positive_contradiction(self):
        t,p,m=self.fixture();self.assertEqual(len(t.screen.paths),2)
        a=self.run_review(t,p,m)
        self.assertEqual(a.status,'conditional-peer-preference')
        self.assertEqual(t.screen.paths[a.preferred_index].elapsed,(F(1,3),F(1,3),F(1,3),F(1)))
        self.assertEqual(len(a.audits),2)
        self.assertEqual(a.equivalence.viable_indices,(a.preferred_index,))
        self.assertTrue(a.equivalence.peer_supported_elapsed_unique)
        self.assertTrue(a.equivalence.written_notation_unique)
        self.assertTrue(any(x.onset!=x.peer_onset for i,row in enumerate(a.audits) if i!=a.preferred_index for x in row))
    def test_equivalent_elapsed_vectors_do_not_pick_written_notation(self):
        t,tm=proportional_lane(0,'T');p,pm=proportional_lane(1,'P',written=(F(1),)*3)
        q,qm=proportional_lane(2,'Q',written=(F(1,2),)*3)
        self.assertEqual(len(t.screen.paths),2)
        self.assertEqual(len({x.elapsed for x in t.screen.paths}),1)
        r=review_staff_timing(t,(p,q),tm+pm+qm,capacity=3,spacing=10)
        e=r.equivalence
        self.assertEqual(r.status,'unresolved');self.assertIsNone(r.preferred_index)
        self.assertEqual(e.viable_indices,(0,1));self.assertEqual(e.elapsed_classes,((0,1),))
        self.assertTrue(e.elapsed_unique);self.assertTrue(e.peer_supported_elapsed_unique)
        self.assertFalse(e.written_values_unique);self.assertFalse(e.written_notation_unique)
        self.assertEqual(len(e.written_notation_classes),2)
        sparse=review_staff_timing(t,(p,),tm+pm,capacity=3,spacing=10).equivalence
        self.assertTrue(sparse.elapsed_unique);self.assertFalse(sparse.peer_supported_elapsed_unique)
        self.assertEqual(sparse.corroborated_attacks,0)

    def test_all_positively_contradicted_has_no_equivalence_class(self):
        t,tm=proportional_lane(0,'T');written=(F(1,2),F(1),F(3,2))
        p,pm=proportional_lane(1,'P',written=written);q,qm=proportional_lane(2,'Q',written=written)
        r=review_staff_timing(t,(p,q),tm+pm+qm,capacity=3,spacing=10)
        self.assertEqual(r.status,'all-contradicted');self.assertIsNone(r.preferred_index)
        self.assertEqual(r.equivalence.viable_indices,());self.assertEqual(r.equivalence.elapsed_classes,())
        self.assertFalse(r.equivalence.elapsed_unique);self.assertFalse(r.equivalence.written_notation_unique)

    def test_missing_or_conflicting_peers_do_not_vote(self):
        t,p,m=self.fixture();self.assertIsNone(self.run_review(t,p[:1],m).preferred_index)
        q,qm=lane(2,'Q',reviewed=True,swap=True)
        a=self.run_review(t,(p[0],q),m[:10]+qm)
        self.assertIsNone(a.preferred_index);self.assertIn(3,a.uncorroborated)
    def test_one_peer_attack_cannot_correspond_to_two_close_target_events(self):
        t,p,m=self.fixture();event=t.screen.events[2]
        moved=replace(event,x=38)
        t=replace(t,screen=replace(t.screen,events=(*t.screen.events[:2],moved,*t.screen.events[3:])))
        m=tuple(replace(g,box=(38,30,46,38)) if g.operation_id==event.head_ids[0] else g for g in m)
        r=self.run_review(t,p,m)
        self.assertEqual(r.status,'unresolved')
        self.assertIsNone(r.preferred_index)
        self.assertTrue({2,3} <= set(r.uncorroborated))
        self.assertTrue(all(not any(e.glyph in (2,3) for e in audit) for audit in r.audits))

    def test_truncated_or_nonunique_peer_rejected(self):
        t,p,m=self.fixture()
        for bad in (replace(p[0],screen=replace(p[0].screen,status='truncated')),replace(p[0],basis='')):
            with self.assertRaises(ValueError):self.run_review(t,(bad,p[1]),m)
        with self.assertRaises(ValueError):self.run_review(replace(t,screen=replace(t.screen,status='truncated')),p,m)
    def test_foreign_part_and_unverified_geometry_rejected(self):
        t,p,m=self.fixture()
        with self.assertRaises(ValueError):self.run_review(t,(replace(p[0],scope=replace(p[0].scope,part_id='T')),p[1]),m)
        with self.assertRaises(ValueError):self.run_review(t,p,(replace(m[0],box=(11,30,18,38)),*m[1:]))
    def test_timing_mutation_and_source_reuse_rejected(self):
        t,p,m=self.fixture();path=t.screen.paths[0];bad=replace(path,elapsed=(F(1),F(1,2),F(1,4),F(1,4)))
        with self.assertRaises(ValueError):self.run_review(replace(t,screen=replace(t.screen,paths=(bad,t.screen.paths[1]))),p,m)
        e=t.screen.events[1];r=replace(e.rhythm,dot_sources=(t.screen.events[0].rest_id,))
        with self.assertRaises(ValueError):self.run_review(replace(t,screen=replace(t.screen,events=(t.screen.events[0],replace(e,rhythm=r),*t.screen.events[2:]))),p,m)


class MixedTupletExportTests(unittest.TestCase):
    def test_exact_mixed_written_values_and_mxl_guard(self):
        import xml.etree.ElementTree as ET
        import zipfile
        from io import BytesIO
        from smart_music_recognition.native_hybrid import (HybridEvent,HybridMeasure,HybridPart,TupletGroup,
            hybrid_musicxml_bytes,hybrid_mxl_bytes,verify_hybrid_xml)
        from smart_music_recognition.native_score import StaffOwnership,StaffBinding
        from smart_music_recognition.pitch_context import Pitch
        scope=MeasureScope(2,0,'P',(0,),0,(0,0,120,100),(),())
        events=(HybridEvent(0,(1,),F(1,2)),HybridEvent(0,(2,),F(1),(Pitch('D',4,0),),(None,)),
                HybridEvent(0,(3,),F(1),(Pitch('A',4,0),),(None,)))
        group=TupletGroup(0,(1,2),4,3,2,'original unequal fixture',True,F(1,2))
        measure=HybridMeasure('1',DOC,scope,events,(group,),'original synthetic measure')
        parts=(HybridPart('P','Exercise',('treble-clef',),0,(2,4),(measure,)),)
        own=StaffOwnership((StaffBinding(2,0,0,'P',1,'fixture'),))
        kw=dict(measure_numbers=('1',),expected_part_ids=('P',),reference='fixture')
        xml=hybrid_musicxml_bytes(parts,own,**kw);root=ET.fromstring(xml)
        notes=root.findall('.//note')
        self.assertEqual([n.findtext('duration') for n in notes],['1','2','3'])
        self.assertEqual([n.findtext('type') for n in notes],['eighth','quarter','quarter'])
        self.assertEqual([n.findtext('time-modification/normal-type') for n in notes],['eighth','eighth',None])
        self.assertIsNotNone(notes[0].find('rest'))
        data=hybrid_mxl_bytes(parts,own,**kw)
        with zipfile.ZipFile(BytesIO(data)) as z:
            manifest=ET.fromstring(z.read('META-INF/container.xml'))
            self.assertEqual(z.read(manifest.find('rootfiles/rootfile').get('full-path')),xml)
        for a,b in ((b'</time-modification>',b'</time-modification><time-modification><actual-notes>3</actual-notes><normal-notes>2</normal-notes></time-modification>'),
                    (b'<normal-type>eighth',b'<normal-type font-size="9">eighth'),
                    (b'bracket="yes"',b'bracket="yes" line-shape="curved"'),
                    (b'<duration>1</duration>',b'<duration>1</duration><duration>2</duration>'),
                    (b'<note><rest',b'<note attack="1"><rest')):
            self.assertIn(a,xml)
            with self.assertRaises(ValueError):verify_hybrid_xml(xml.replace(a,b,1),parts)
