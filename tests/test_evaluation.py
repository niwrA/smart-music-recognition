"""Original artificial MusicXML reference, no source-score transcription."""
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from smart_music_recognition.evaluation import *
from smart_music_recognition.pitch_context import Pitch

class EvaluationTests(unittest.TestCase):
    def test_note_level_comparison_unknown_and_missing(self):
        a=Event("note",Fraction(2),Pitch("C",4,0));b=Event("note",Fraction(1),Pitch("D",4,1))
        c=Event("note",Fraction(1),Pitch("D",4,None))
        r=compare_events((a,b,Event("rest",Fraction(1),None)),(a,c))
        self.assertEqual((r.exact_events,r.pitch_matches,r.duration_matches),(1,1,2))
        self.assertEqual((r.substitutions,r.deletions,r.unknown_pitch),(1,1,1))
        self.assertFalse(r.exact_measure)
    def test_musicxml_requires_explicit_stream_and_divisions(self):
        xml='''<score-partwise><part id="P"><measure number="1"><attributes><divisions>12</divisions></attributes>
        <note><pitch><step>G</step><alter>-1</alter><octave>4</octave></pitch><duration>6</duration><voice>1</voice><staff>1</staff></note>
        <backup><duration>6</duration></backup><note><rest/><duration>6</duration><voice>2</voice><staff>2</staff></note></measure></part></score-partwise>'''
        with TemporaryDirectory() as d:
            p=Path(d)/"generated.xml";p.write_text(xml)
            with self.assertRaises(ValueError):musicxml_measure(p,part_id="P",measure_number=1)
            a=musicxml_measure(p,part_id="P",measure_number=1,staff=1,voice=1)
            self.assertEqual(a,(Event("note",Fraction(1),Pitch("G",4,-1)),))
            self.assertTrue(compare_events(a,a).exact_measure)
