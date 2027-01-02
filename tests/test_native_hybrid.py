import unittest
from dataclasses import replace
from fractions import Fraction as F
import xml.etree.ElementTree as ET
from smart_music_recognition.native_hybrid import (
    HybridEvent,TupletGroup,HybridMeasure,HybridPart,timing_rows,
    hybrid_musicxml_bytes,hybrid_mxl_bytes,verify_hybrid_xml,from_slash_candidate)
from smart_music_recognition.native_score import StaffBinding,StaffOwnership
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.pitch_context import Pitch
from smart_music_recognition.native_slash_rhythm import SlashDuration,SlashRhythmScreen


def fixture():
    scope=MeasureScope(1,0,'P',(0,1),0,(0,0,100,100),(),())
    events=(HybridEvent(0,(1,),F(1,2),(Pitch('C',4,0),),(None,)),
            HybridEvent(0,(2,),F(1,2),slash=True,stem='up'),
            HybridEvent(0,(3,),F(1,2),(Pitch('D',4,0),),(None,)),
            HybridEvent(0,(4,5),F(1),(Pitch('E',4,0),Pitch('G',4,0)),(None,None)),
            HybridEvent(1,(6,),F(2),whole_rest=True))
    m=HybridMeasure('1','synthetic',scope,events,(TupletGroup(0,(1,2,3),7,3,2,'reviewed',True),),'fixture')
    qscope=replace(scope,part_id='Q',staffs=(2,))
    q=HybridMeasure('1','synthetic',qscope,(HybridEvent(2,(8,),F(2),whole_rest=True),),reference='fixture')
    own=StaffOwnership(tuple(StaffBinding(1,0,s,p,i,'fixture') for s,p,i in ((0,'P',1),(1,'P',2),(2,'Q',1))))
    parts=(HybridPart('P','Piano',('treble-clef','bass-clef'),0,(2,4),(m,)),HybridPart('Q','Other',('bass-clef',),0,(2,4),(q,)))
    return parts,own


def export(parts,own,mxl=False):
    return (hybrid_mxl_bytes if mxl else hybrid_musicxml_bytes)(parts,own,measure_numbers=('1',),expected_part_ids=('P','Q'),reference='fixture')


class HybridTests(unittest.TestCase):
    def test_complete_mixed_matrix(self):
        parts,own=fixture();xml=export(parts,own);root=ET.fromstring(xml)
        self.assertEqual(root.findtext('.//divisions'),'3')
        self.assertEqual([q.text for q in root.findall('.//part[@id="P"]/measure/note/duration')],['1','1','1','3','3','6'])
        self.assertEqual(len(root.findall('.//time-modification')),3)
        self.assertEqual([q.get('type') for q in root.findall('.//tuplet')],['start','stop'])
        self.assertEqual(root.findtext('.//notehead'),'slash')
        self.assertEqual(len(root.findall('.//chord')),1)
        self.assertTrue(export(parts,own,True).startswith(b'PK'))
    def test_missing_numeral_never_inferred(self):
        parts,_=fixture();m=parts[0].measures[0]
        for g in ((),(replace(m.tuplets[0],numeral=1),),(replace(m.tuplets[0],glyphs=(1,3,4)),),
                  (replace(m.tuplets[0],staff=1),),(replace(m.tuplets[0],normal=1),)):
            with self.assertRaises(ValueError):timing_rows(replace(m,tuplets=g),2)
    def test_foreign_staff_and_physical_alias(self):
        parts,own=fixture();q=parts[1];m=q.measures[0]
        with self.assertRaises(ValueError):export((parts[0],replace(q,measures=(replace(m,scope=replace(m.scope,staffs=(1,))),))),own)
        with self.assertRaises(ValueError):export((parts[0],replace(q,measures=(replace(m,events=(replace(m.events[0],glyphs=(1,)),)),))),own)
        with self.assertRaises(ValueError):export((parts[0],replace(q,measures=(replace(m,scope=replace(m.scope,measure=1)),))),own)
    def test_serialized_mutations(self):
        parts,own=fixture();xml=export(parts,own).decode()
        for a,b in (('<actual-notes>3','<actual-notes>4'),('type="start"','type="stop"'),('<notehead filled="yes">slash','<notehead filled="yes">normal'),('<staff>2','<staff>1'),('<duration>6</duration></backup>','<duration>3</duration></backup>'),('<step>C','<step>A')):
            self.assertIn(a,xml)
            with self.assertRaises(ValueError):verify_hybrid_xml(xml.replace(a,b,1),parts)
    def test_nested_and_context_mutations_are_not_silently_ignored(self):
        parts,own=fixture();xml=export(parts,own)
        mutations=((b'<step>C</step>',b'<step>C</step><step>D</step>'),
                   (b'<rest measure="yes"',b'<rest measure="yes" print-object="no"'),
                   (b'</attributes>',b'<transpose><chromatic>2</chromatic></transpose></attributes>'),
                   (b'<sign>G</sign>',b'<sign>G</sign><clef-octave-change>1</clef-octave-change>'),
                   (b'<duration>6</duration></backup>',b'<duration>6</duration><duration>3</duration></backup>'),
                   (b'<display-step>',b'<display-step font-size="8">'),
                   (b'<notehead filled="yes">',b'<notehead filled="yes" parentheses="yes">'),
                   (b'</part-name>',b'</part-name><score-instrument id="other"><instrument-name>Other</instrument-name></score-instrument>'),
                   (b'<measure number="1">',b'<measure number="1" implicit="yes">'))
        for before,after in mutations:
            with self.subTest(after=after):
                self.assertIn(before,xml)
                with self.assertRaises(ValueError):verify_hybrid_xml(xml.replace(before,after,1),parts)

    def test_slash_adapter_and_incomplete_timing(self):
        parts,_=fixture();s=parts[0].measures[0].scope
        rows=(SlashDuration(1,'a',F(0),F(1),None,'doc',1,s.id,staff=0,direction='up'),
              SlashDuration(2,'b',F(1),F(1),None,'doc',1,s.id,staff=0,direction='down'),
              SlashDuration(None,None,F(0),F(2),None,'doc',1,s.id,rest=3,staff=1,whole_measure_rest=True))
        r=SlashRhythmScreen('unique-ordinary-slash-candidate',rows,'fixture')
        m=from_slash_candidate('1',s,r,pitches={},reference='fixture');self.assertEqual(len(timing_rows(m,2)[0]),3)
        with self.assertRaises(ValueError):from_slash_candidate('1',s,replace(r,events=(rows[1],rows[2])),pitches={},reference='fixture')
    def test_quintuplet_exact_timing(self):
        parts,_=fixture();m=parts[0].measures[0];s=replace(m.scope,staffs=(0,))
        es=tuple(HybridEvent(0,(i,),F(1,2),slash=True,stem='up') for i in range(1,6))
        m=HybridMeasure('1','synthetic',s,es,(TupletGroup(0,(1,2,3,4,5),6,5,4,'reviewed'),),'fixture')
        self.assertEqual([r[2] for r in timing_rows(m,2)[0]],[F(2,5)]*5)

if __name__=='__main__':unittest.main()

class TupletProposalTests(unittest.TestCase):
    def test_positive_group_only(self):
        from smart_music_recognition.native_hybrid import propose_tuplet_group
        m=fixture()[0][0].measures[0]
        args=dict(staff=0,numeral=7,numeral_x=20,actual=3,normal=2,spacing=10,supports=(((1,2,3),True),),reference='reviewed numeral and bracket')
        xs={1:10,2:20,3:30,4:40}
        self.assertEqual(propose_tuplet_group(m.events,xs,**args),replace(m.tuplets[0],reference=args['reference']))
        for extra in ({'supports':()},{'numeral_x':40},{'supports':(((1,2,3),False),((1,2,3),True))}):
            self.assertIsNone(propose_tuplet_group(m.events,xs,**(args|extra)))

class HybridMultiBarTests(unittest.TestCase):
    def test_multiple_contiguous_declared_bars(self):
        parts,own=fixture();next_parts=[]
        for p in parts:
            m=p.measures[0]
            second=replace(m,number='2',scope=replace(m.scope,measure=1),
                           events=tuple(replace(e,glyphs=tuple(i+20 for i in e.glyphs)) for e in m.events),
                           tuplets=tuple(replace(g,glyphs=tuple(i+20 for i in g.glyphs),numeral=g.numeral+20) for g in m.tuplets))
            next_parts.append(replace(p,measures=(m,second)))
        kwargs=dict(measure_numbers=('1','2'),expected_part_ids=('P','Q'),reference='fixture')
        root=ET.fromstring(hybrid_musicxml_bytes(next_parts,own,**kwargs))
        self.assertEqual(len(root.findall('part/measure')),4)
        self.assertIsNone(root.find('part/measure[@number="2"]/attributes/time'))
        with self.assertRaises(ValueError): hybrid_musicxml_bytes((next_parts[0],parts[1]),own,**kwargs)

    def test_strict_owned_pitched_adapter(self):
        from smart_music_recognition.native_events import NativeEvent,NativeHead,WrittenRhythm
        from smart_music_recognition.native_score import OwnedEvent,VoiceSpec,ResolvedPartMeasure
        from smart_music_recognition.native_hybrid import from_pitched_measure
        p,own=fixture();scope=p[1].measures[0].scope;b=own.bindings[-1]
        head=NativeHead(42,4,Pitch('D',3,0),None,(),False)
        n=NativeEvent(1,2,0,20,(head,),'stem','up',WrittenRhythm((F(2),),(0,),'fixture',(),(),(),(),()))
        e=OwnedEvent(n,b,'1',F(0),F(2),(head.pitch,))
        reviewed=ResolvedPartMeasure('Q','1',(VoiceSpec('1',(1,),F(2)),),(e,),'fixture')
        m=from_pitched_measure(scope,reviewed,document='synthetic',reference='fixture')
        self.assertEqual(timing_rows(m,2)[0][0][3].pitches,(head.pitch,))
        with self.assertRaises(ValueError):from_pitched_measure(replace(scope,staffs=(1,)),reviewed,document='synthetic',reference='fixture')

class MixedValueTupletTests(unittest.TestCase):
    def test_explicit_mixed_written_value_unit(self):
        parts,own=fixture();p=parts[0];m=p.measures[0]
        # Two members occupying three written eighth subdivisions, elapsed one quarter.
        a,b,c,ch,rest=m.events
        a=replace(a,written=F(1));g=replace(m.tuplets[0],glyphs=(1,2),unit=F(1,2))
        m=replace(m,events=(a,b,ch,rest),tuplets=(g,));parts=(replace(p,measures=(m,)),parts[1])
        xml=export(parts,own);root=ET.fromstring(xml)
        self.assertEqual([x.text for x in root.findall('.//normal-type')],['eighth','eighth'])
        self.assertEqual([q.get('type') for q in root.findall('.//tuplet')],['start','stop'])
        self.assertEqual([r[2] for r in timing_rows(m,2)[0]][:2],[F(2,3),F(1,3)])
        for bad in (replace(g,unit=None),replace(g,unit=F(1,4))):
            with self.assertRaises(ValueError):timing_rows(replace(m,tuplets=(bad,)),2)
        with self.assertRaises(ValueError):verify_hybrid_xml(xml.replace(b'<normal-type>eighth',b'<normal-type>quarter',1),parts)

class OpenSlashExportTests(unittest.TestCase):
    def test_written_open_head_roundtrip_and_mutation(self):
        parts,own=fixture()
        q=parts[1];m=q.measures[0]
        e=HybridEvent(2,(8,),F(2),slash=True,stem='down',slash_open=True)
        changed=(parts[0],replace(q,measures=(replace(m,events=(e,)),)))
        xml=export(changed,own)
        note=ET.fromstring(xml).find('.//part[@id="Q"]/measure/note')
        self.assertEqual(note.findtext('type'),'half')
        self.assertEqual(note.find('notehead').get('filled'),'no')
        self.assertEqual(note.findtext('notehead'),'slash')
        self.assertTrue(export(changed,own,True).startswith(b'PK'))
        with self.assertRaises(ValueError):verify_hybrid_xml(xml.replace(b'filled="no"',b'filled="yes"'),changed)
        for bad in (replace(e,slash_open=False),replace(e,written=F(1)),replace(e,slash=False,stem=None)):
            with self.assertRaises(ValueError):timing_rows(replace(m,events=(bad,)),2)
