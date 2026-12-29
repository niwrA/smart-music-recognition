"""Original integrated chord evidence and rhythmic candidate tests."""
import unittest
from PIL import ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.staff_reader import read_staff
from test_staff_reader import exercise
from test_chords import fixture

def generated(unknown=False):
    s=12;im,_,_=exercise(3,s,measures=2);source=fixture(s,(2,4,6),-1)
    im.paste(source.crop((7*s,2*s,11*s,14*s)),(11*s,0))
    if unknown:
        # Distinct unclassified ink next to the chord remains visible.
        ImageDraw.Draw(im).rectangle((14*s,9*s,14*s+4,9*s+4),fill=0)
    return im

class ChordMeasureTests(unittest.TestCase):
    def test_staff_retains_separate_chord_and_mono_readings(self):
        im=generated();r=read_staff(im,detect_staffs(im)[0])
        m=r.measures[0];q=m.chord_reading
        self.assertIsNotNone(q)
        self.assertEqual(q.status,"complete-candidate")
        self.assertEqual(q.decoding.strongest.cursors,(8,))
        self.assertEqual([len(e.hypothesis.heads) for e in q.decoding.strongest.events],[3,1,1,1])
        self.assertEqual([e.onset for e in q.decoding.strongest.events],[0,2,4,6])
        self.assertNotEqual(m.reading.status,"complete-candidate")
    def test_unknown_ink_not_cleared_by_rhythm(self):
        im=generated(True);r=read_staff(im,detect_staffs(im)[0]);q=r.measures[0].chord_reading
        self.assertIsNotNone(q)
        self.assertEqual(q.status,"unresolved-image-evidence")
        self.assertTrue(q.image_issues)
