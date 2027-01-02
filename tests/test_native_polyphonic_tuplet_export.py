import unittest
from dataclasses import replace
from fractions import Fraction as F
import xml.etree.ElementTree as ET
import test_native_tuplet_voices as voices
from smart_music_recognition.native_tuplet_voices import search_native_tuplet_voices,TupletPolyphonicScreen
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.native_score import StaffOwnership,StaffBinding
from smart_music_recognition.native_hybrid import (
    from_polyphonic_tuplet_candidate,HybridPart,hybrid_musicxml_bytes,
    hybrid_mxl_bytes,verify_hybrid_xml,timing_rows)
from smart_music_recognition.pitch_context import Pitch


class PolyphonicTupletExportTests(unittest.TestCase):
    def fixture(self):
        es,p=voices.TupletVoicesTests().fixture()
        pitches={1:Pitch('C',3,0),2:Pitch('E',4,0),3:Pitch('F',4,0),4:Pitch('G',4,0)}
        es=tuple(replace(e,heads=(replace(e.heads[0],pitch=pitches[e.head_ids[0]]),)) for e in es)
        scope=MeasureScope(2,0,'P',(0,),1,(0,0,100,100),(),())
        p=replace(p,scope_id=scope.id)
        r=search_native_tuplet_voices(es,(p,),2,spacing=10,reference='original fixture')
        self.assertEqual(r.status,'unique')
        rhythm=TupletPolyphonicScreen('unique-polyphonic-tuplet-candidate',(r.paths,),scope.id,'fixture','original')
        own=StaffOwnership((StaffBinding(2,0,0,'P',1,'fixture'),))
        return scope,rhythm,pitches,own
    def measure(self,r=None):
        scope,rhythm,pitches,own=self.fixture()
        m=from_polyphonic_tuplet_candidate('1',scope,rhythm if r is None else r,document='fixture',
                                          pitches=pitches,capacity=2,reference='reviewed fixture')
        return m,own
    def export(self,m,own):
        parts=(HybridPart('P','Original exercise',('treble-clef',),0,(2,4),(m,)),)
        kw=dict(measure_numbers=('1',),expected_part_ids=('P',),reference='original fixture')
        return hybrid_musicxml_bytes(parts,own,**kw),parts,kw
    def test_exact_two_voice_xml_and_mxl(self):
        m,own=self.measure();xml,parts,kw=self.export(m,own)
        root=ET.fromstring(xml);ns=root.findall('.//note')
        self.assertEqual([n.findtext('voice') for n in ns],['1','2','2','2'])
        self.assertEqual([n.findtext('staff') for n in ns],['1']*4)
        self.assertEqual([n.findtext('duration') for n in ns],['6','2','2','2'])
        self.assertEqual(root.findtext('.//backup/duration'),'6')
        self.assertEqual(len(root.findall('.//time-modification')),3)
        self.assertEqual([x.get('number') for x in root.findall('.//tuplet')],['2','2'])
        self.assertEqual([r[2] for r in timing_rows(m,2)[0]],[F(2),F(2,3),F(2,3),F(2,3)])
        self.assertTrue(hybrid_mxl_bytes(parts,own,**kw).startswith(b'PK'))
        for a,b in ((b'<voice>2',b'<voice>1'),(b'<backup><duration>6',b'<backup><duration>3'),
                    (b'number="2" bracket',b'number="1" bracket')):
            self.assertIn(a,xml)
            with self.assertRaises(ValueError):verify_hybrid_xml(xml.replace(a,b,1),parts)
    def test_cross_voice_group_and_missing_voice_abstain(self):
        m,_=self.measure()
        with self.assertRaises(ValueError):timing_rows(replace(m,tuplets=(replace(m.tuplets[0],glyphs=(1,3,4)),)),2)
        with self.assertRaises(ValueError):timing_rows(replace(m,events=m.events[1:]),2)
        with self.assertRaises(ValueError):timing_rows(replace(m,events=m.events[:-1]),2)
    def test_candidate_elapsed_timing_guard(self):
        _,r,_,_=self.fixture();q=r.candidates[0][0];ts=q.timeline.events
        bad=replace(q,timeline=replace(q.timeline,events=ts[:-1]+(replace(ts[-1],onset=F(1)),)))
        with self.assertRaises(ValueError):self.measure(replace(r,candidates=((bad,),)))
        with self.assertRaises(ValueError):self.measure(replace(r,document='other'))
    def test_two_staff_lane_numbers_stable(self):
        m,own=self.measure()
        from smart_music_recognition.native_hybrid import HybridEvent
        scope=replace(m.scope,staffs=(0,1))
        m=replace(m,scope=scope,events=m.events+(HybridEvent(1,(99,),F(2),whole_rest=True),))
        own=StaffOwnership(own.bindings+(StaffBinding(2,0,1,'P',2,'fixture'),))
        part=HybridPart('P','Original grand staff',('treble-clef','bass-clef'),0,(2,4),(m,))
        xml=hybrid_musicxml_bytes((part,),own,measure_numbers=('1',),expected_part_ids=('P',),reference='fixture')
        root=ET.fromstring(xml)
        self.assertEqual([x.text for x in root.findall('.//note/voice')],['1','3','3','3','2'])
        self.assertEqual(len(root.findall('.//backup')),2)

    def test_ordinary_polyphonic_adapter_uses_bound_scope(self):
        from smart_music_recognition.native_polyphonic_screen import PolyphonicScreen,search_native_staff_voices
        from smart_music_recognition.native_hybrid import from_ordinary_polyphonic_candidate
        scope,r,pitches,own=self.fixture()
        events=tuple(t.event for t in r.candidates[0][0].timeline.events)
        events=events[:2]
        events=(events[0],replace(events[1],rhythm=replace(events[1].rhythm,base_options=(F(2),))))
        result=search_native_staff_voices(events,2,spacing=10)
        self.assertEqual(result.status,'unique')
        poly=PolyphonicScreen('unique-polyphonic-candidate',(result.paths,), 'fixture',(),scope.id,'fixture')
        kw=dict(document='fixture',pitches={k:pitches[k] for k in (1,2)},capacity=2,reference='reviewed')
        m=from_ordinary_polyphonic_candidate('1',scope,poly,**kw)
        self.assertEqual([e.voice for e in m.events],[1,2])
        self.assertFalse(m.tuplets)
        with self.assertRaises(ValueError):from_ordinary_polyphonic_candidate('1',scope,replace(poly,document='foreign'),**kw)
