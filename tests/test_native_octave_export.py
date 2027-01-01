import unittest
from dataclasses import replace
from fractions import Fraction as F
import xml.etree.ElementTree as ET
from smart_music_recognition.native_hybrid import *
from smart_music_recognition.native_octave_export import *
from smart_music_recognition.native_octave_shifts import OctaveSegment,OctavePitchCandidate
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.native_score import StaffOwnership,StaffBinding
from smart_music_recognition.pitch_context import Pitch

DOC='synthetic'
def note(staff,ids,pitches,w=1):
    return HybridEvent(staff,tuple(ids),F(w),tuple(pitches),tuple(None for p in pitches))

def fixture(octaves=-1):
    p1=Pitch('C',4,0);p2=Pitch('F',3,1);p3=Pitch('G',3,0);p4=Pitch('A',3,0)
    scope=MeasureScope(1,0,'P',(0,1),0,(0,0,100,100),(),())
    m1=HybridMeasure('1',DOC,scope,(note(0,(1,),(p1,),2),
                        note(1,(2,),(p4,)),note(1,(3,4),(p2,p3))),reference='fixture')
    scope2=replace(scope,page=2)
    m2=HybridMeasure('2',DOC,scope2,(note(0,(1,),(p1,),2),
                        note(1,(2,),(p4,)),note(1,(3,),(p3,))),reference='fixture')
    a=OctaveSegment(DOC,1,0,'P',1,1,(20,),'line:20',None,False,octaves,60,99,(3,4),False)
    b=OctaveSegment(DOC,2,0,'P',1,1,(20,21,22),'line:20','line:21',True,octaves,20,50,(2,),True)
    candidates=tuple(OctavePitchCandidate(DOC,seg.page,1,i,p,replace(p,octave=p.octave+octaves),octaves,seg)
                       for seg,i,p in ((a,3,p2),(a,4,p3),(b,2,p4)))
    span=HybridOctaveSpan((a,b),candidates,'reviewed complete source boundaries')
    part=HybridPart('P','Piano',('treble-clef','bass-clef'),0,(2,4),(m1,m2),(span,))
    own=StaffOwnership(tuple(StaffBinding(p,0,s,'P',i,'fixture') for p in (1,2) for s,i in ((0,1),(1,2))))
    return part,own

def export(part,own,mxl=False):
    return (hybrid_mxl_bytes if mxl else hybrid_musicxml_bytes)((part,),own,
             measure_numbers=tuple(m.number for m in part.measures),expected_part_ids=('P',),reference='fixture')

class OctaveExportTests(unittest.TestCase):
    def test_staff_local_cross_system_sounding_and_written(self):
        part,own=fixture()
        xml=export(part,own)
        root=ET.fromstring(xml);bars=root.findall('part/measure')
        self.assertEqual([[n.findtext('pitch/octave') for n in b.findall('note')] for b in bars],
                         [['4','3','2','2'],['4','2','3']])
        directions=[(d.get('placement'),d.findtext('staff'),d.find('direction-type/octave-shift').attrib)
                    for d in root.findall('.//direction')]
        self.assertEqual(directions,[('below','2',{'type':'up','size':'8','number':'2'}),
                                     ('below','2',{'type':'stop','size':'8','number':'2'})])
        self.assertEqual(part.measures[0].events[-1].pitches[0],Pitch('F',3,1))
        self.assertTrue(export(part,own,True).startswith(b'PK'))
        self.assertEqual(root.find('.//pitch[alter="1"]/octave').text,'2')
    def test_15ma_direction_is_inverse_printing_shift(self):
        part,own=fixture(2);root=ET.fromstring(export(part,own))
        d=root.find('.//direction')
        self.assertEqual(d.get('placement'),'above')
        self.assertEqual(d.find('direction-type/octave-shift').attrib,{'type':'down','size':'15','number':'2'})
        self.assertEqual(root.findall('.//measure')[0].findall('note')[-1].findtext('pitch/octave'),'5')
    def test_invalid_missing_partial_and_reused_evidence(self):
        part,own=fixture();span=part.octave_spans[0]
        for bad in (replace(span,segments=span.segments[:1]),
                    replace(span,pitches=span.pitches[1:]),
                    replace(span,pitches=span.pitches[:2]),
                    replace(span,pitches=span.pitches+(span.pitches[0],)),
                    replace(span,pitches=(replace(span.pitches[0],octaves=1),)+span.pitches[1:]),
                    replace(span,reference='')):
            with self.assertRaises(ValueError):export(replace(part,octave_spans=(bad,)),own)
        with self.assertRaises(ValueError):export(replace(part,octave_spans=(span,span)),own)
        with self.assertRaises(ValueError):export(replace(part,measures=part.measures[:1]),own)
        with self.assertRaises(ValueError):export(replace(part,measures=(part.measures[0],replace(part.measures[1],number='3'))),own)
    def test_unreviewed_pitched_event_in_middle_rejected(self):
        part,own=fixture();m=part.measures[0];es=list(m.events)
        es[-1]=replace(es[-1],written=F(1,2))
        es.append(note(1,(5,),(Pitch('C',3,0),),F(1,2)))
        with self.assertRaises(ValueError):export(replace(part,measures=(replace(m,events=tuple(es)),part.measures[1])),own)
    def test_serialized_sounding_pitch_and_direction_mutations(self):
        part,own=fixture();xml=export(part,own).decode()
        for old,new in (('type="up"','type="down"'),('placement="below"','placement="above"'),
                        ('size="8"','size="15"'),('<octave>2</octave>','<octave>3</octave>')):
            self.assertIn(old,xml)
            with self.assertRaises(ValueError):verify_hybrid_xml(xml.replace(old,new,1),(part,))
        root=ET.fromstring(xml);bar=root.find('part/measure');direction=bar.find('direction')
        bar.remove(direction);bar.append(direction)
        with self.assertRaises(ValueError):verify_hybrid_xml(ET.tostring(root),(part,))
    def test_reject_stroke_or_glyph_alias(self):
        part,own=fixture();span=part.octave_spans[0];a,b=span.segments
        # Alias a real source note with the annotation label even if the
        # candidate's other evidence is coherent.
        aa=replace(a,label_ids=(3,))
        pp=tuple(replace(c,segment=aa) if c.segment==a else c for c in span.pitches)
        with self.assertRaises(ValueError):export(replace(part,octave_spans=(replace(span,segments=(aa,b),pitches=pp),)),own)
