"""Original synthetic events; no score or external transcription fixtures."""
import unittest
from dataclasses import replace
from smart_music_recognition.paired_adjudication import compare_adjudicated_cell
from smart_music_recognition.polyphonic_evaluation import PolyEvent, PolyHead
from smart_music_recognition.pitch_context import Pitch


def note(step, onset, *, voice='a', staff=1, alter=0):
    return PolyEvent(voice, onset, 2, (PolyHead(staff, Pitch(step, 4, alter)),))


def compare(r, a, b):
    return compare_adjudicated_cell(r, a, b, source_basis='original synthetic fixture')


class PairedAdjudicationTests(unittest.TestCase):
    def test_four_outcomes_and_shared_extras(self):
        c, d, e, f = (note(s, 2*i) for i, s in enumerate('CDEF'))
        wrong = note('G', 6)
        q = compare([c,d,e,f], [c,d,wrong], [c,e,wrong])
        self.assertEqual((q.both_correct,q.smr_only_correct,q.comparator_only_correct,q.neither_correct), (1,1,1,1))
        self.assertEqual((q.smr_extra,q.comparator_extra,q.shared_extra), (1,1,1))
        self.assertFalse(q.smr_exact_measure)
        self.assertFalse(q.comparator_exact_measure)

    def test_voice_staff_chord_rest_remain_distinct(self):
        c = note('C',0)
        chord = replace(c, heads=c.heads+note('E',0,staff=2).heads)
        rest = PolyEvent('b', 0, 2, rest_staff=2)
        q = compare([chord,rest], [c,rest], [replace(chord,voice='b'), replace(rest,rest_staff=1)])
        self.assertEqual((q.both_correct,q.smr_only_correct,q.comparator_only_correct,q.neither_correct),(0,1,0,1))
        self.assertEqual((q.smr_extra,q.comparator_extra,q.shared_extra),(1,2,0))

    def test_multiplicity_and_unknown_not_shared(self):
        c = note('C',0); unknown = note('D',2,alter=None)
        q = compare([c], [c,c,unknown], [c,c,c,unknown])
        self.assertEqual((q.both_correct,q.smr_extra,q.comparator_extra,q.shared_extra),(1,2,3,1))
        self.assertEqual((q.smr_unknown,q.comparator_unknown),(1,1))
        with self.assertRaisesRegex(ValueError,'unresolved'):
            compare([unknown],[],[])

    def test_exactness_and_source_basis(self):
        c = note('C',0)
        q = compare([c],[c],[])
        self.assertTrue(q.smr_exact_measure)
        self.assertFalse(q.comparator_exact_measure)
        with self.assertRaisesRegex(ValueError,'basis'):
            compare_adjudicated_cell([c],[c],[c],source_basis=' ')
