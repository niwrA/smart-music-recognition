import unittest
from dataclasses import replace
from fractions import Fraction as F
import xml.etree.ElementTree as ET
from smart_music_recognition.native_slash_rhythm import SlashDuration,SlashRhythmScreen
from smart_music_recognition.native_slash_export import SlashExcerptMeasure,slash_rhythm_musicxml_bytes
from smart_music_recognition.native_measure_scopes import MeasureScope


class SlashExportTests(unittest.TestCase):
    def fixture(self):
        scope=MeasureScope(2,0,'P',(4,5),0,(0,0,100,100),(),())
        rest=SlashDuration(None,None,F(0),F(2),None,'doc',2,scope.id,1,4,True)
        a=SlashDuration(2,'a',F(0),F(1),None,'doc',2,scope.id,staff=5,direction='down')
        b=replace(a,head=3,stem='b',onset=F(1))
        r=SlashRhythmScreen('unique-ordinary-slash-candidate',(rest,a,b),'fixture')
        return SlashExcerptMeasure('1',scope,r)

    def export(self,m=None):
        return slash_rhythm_musicxml_bytes((m or self.fixture(),),part_id='P',part_name='Fixture',
                   clefs=('treble-clef','bass-clef'),meter=(2,4),fifths=0,review_reference='synthetic')

    def test_notation_only_no_pitch_or_instrument(self):
        root=ET.fromstring(self.export())
        self.assertEqual(root.findall('.//pitch'),[])
        self.assertEqual(root.findall('.//midi-instrument'),[])
        self.assertEqual(len(root.findall('.//unpitched')),2)
        self.assertEqual([x.text for x in root.findall('.//notehead')],['slash','slash'])
        self.assertEqual([x.text for x in root.findall('.//stem')],['down','down'])
        self.assertEqual([x.get('dynamics') for x in root.findall('.//note')],[None,'0','0'])
        self.assertEqual(root.find('.//rest').get('measure'),'yes')
        self.assertEqual(root.findtext('.//backup/duration'),'2')
        self.assertEqual([x.text for x in root.findall('.//note/staff')],['1','2','2'])

    def test_refuses_partial_or_reused_source(self):
        m=self.fixture();r=m.rhythm;e=r.events
        for bad in ((e[0],e[1]),(e[0],e[1],replace(e[2],head=2)),
                    (e[0],e[1],replace(e[2],direction=None)),
                    (e[0],e[1],replace(e[2],scope_id='wrong'))):
            with self.assertRaises(ValueError):self.export(replace(m,rhythm=replace(r,events=bad)))
        with self.assertRaises(ValueError):self.export(replace(m,rhythm=replace(r,status='meter-mismatch')))

    def test_independent_serialized_cursor_check(self):
        from smart_music_recognition.native_slash_export import validate_slash_projection
        m=self.fixture()
        root=ET.fromstring(self.export(m))
        root.find('.//backup/duration').text='1'
        with self.assertRaises(ValueError):
            validate_slash_projection(ET.tostring(root),(m,),clefs=('treble-clef','bass-clef'),capacity=2,part_id='P')
        root=ET.fromstring(self.export(m))
        root.find('.//notehead').text='normal'
        with self.assertRaises(ValueError):
            validate_slash_projection(ET.tostring(root),(m,),clefs=('treble-clef','bass-clef'),capacity=2,part_id='P')
