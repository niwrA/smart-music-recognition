"""Original isolated semantic examples, not source-score excerpts."""
import io
import unittest
from dataclasses import replace
from smart_music_recognition.polyphonic_evaluation import PolyEvent,PolyHead,compare_polyphonic,musicxml_poly_measure
from smart_music_recognition.pitch_context import Pitch

XML="""<score-partwise><part id="P"><measure number="1"><attributes><divisions>2</divisions></attributes>
<note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><voice>1</voice><staff>1</staff></note>
<note><chord/><pitch><step>E</step><octave>3</octave></pitch><duration>2</duration><voice>1</voice><staff>2</staff></note>
<note><pitch><step>G</step><octave>3</octave></pitch><duration>2</duration><voice>1</voice><staff>2</staff></note>
<backup><duration>4</duration></backup>
<note><rest/><duration>4</duration><voice>2</voice><staff>1</staff></note>
</measure></part></score-partwise>"""

class PolyEvaluationTests(unittest.TestCase):
    def reference(self):
        return musicxml_poly_measure(io.StringIO(XML),part_id="P",measure_number=1,voice_map={"1":"a","2":"b"})
    def test_chord_backup_and_staff_independent(self):
        es=self.reference()
        self.assertEqual([(e.voice,e.onset,e.duration) for e in es],[("a",0,2),("a",2,2),("b",0,4)])
        self.assertEqual(tuple(h.staff for h in es[0].heads),(1,2))
        self.assertEqual(es[2].rest_staff,1)
        self.assertTrue(compare_polyphonic(es,reversed(es)).exact_measure)
    def test_wrong_voice_does_not_match_exactly(self):
        es=self.reference();p=(replace(es[0],voice="b"),*es[1:])
        c=compare_polyphonic(es,p)
        self.assertEqual((c.exact_events,c.exact_ignoring_voice,c.missing_events,c.extra_events),(2,3,1,1))
    def test_missing_head_and_unknown_pitch_counted(self):
        es=self.reference()
        p=(replace(es[0],heads=es[0].heads[:1]),replace(es[1],heads=(PolyHead(2,Pitch("G",3,None)),)),es[2])
        c=compare_polyphonic(es,p)
        self.assertEqual((c.exact_events,c.exact_note_memberships,c.unknown_pitch_events),(1,1,1))
    def test_unmapped_voice_is_not_guessed(self):
        with self.assertRaises(ValueError):
            musicxml_poly_measure(io.StringIO(XML),part_id="P",measure_number=1,voice_map={"1":"a"})
