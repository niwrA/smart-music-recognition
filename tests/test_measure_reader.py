"""Original isolated notation fixtures, composed from independent shape generators."""
import unittest
from fractions import Fraction
from PIL import Image, ImageDraw

from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.measure_reader import read_measure
from test_measure_evidence import fixture as filled_fixture
from test_hollow_heads import fixture as hollow_fixture
from test_block_rests import fixture as block_fixture
from test_short_rests import fixture as short_fixture


def mixed(items, s=16):
    im = Image.new("L", (max(12,8*len(items)+4)*s, 14*s), 255)
    d = ImageDraw.Draw(im)
    for k in range(5):
        d.line((2*s, (5+k)*s, im.width-2*s, (5+k)*s), fill=0,
               width=max(1, round(.065*s)))
    sources = {
        "quarter-note": (filled_fixture([2],s), 6, 5),
        "eighth-note": (filled_fixture([1],s), 6, 5),
        "half-note": (hollow_fixture(s)[0], 7, 4),
        "whole-note": (hollow_fixture(s)[0], 21, 4),
        "whole-rest": (block_fixture(s), 10, 4),
        "half-rest": (block_fixture(s), 20, 4),
        "quarter-rest": (short_fixture(s), 9, 4),
        "eighth-rest": (short_fixture(s), 19, 4),
        "sixteenth-rest": (short_fixture(s), 29, 4),
    }
    for i, key in enumerate(items):
        source, x, top = sources[key]
        # Independent shapes use the same staff scale and different origin.
        patch = source.crop(((x-3)*s, (top-4)*s, (x+3)*s, (top+9)*s))
        im.paste(patch, ((3+8*i)*s, s))
    # Standardize staff line width across the independent patches.
    for k in range(5):
        d.line((2*s, (5+k)*s, im.width-2*s, (5+k)*s), fill=0,
               width=max(1, round(.07*s)))
    return im


class MeasureReaderTests(unittest.TestCase):
    def read(self, im, capacity, **opts):
        st = detect_staffs(im)[0]
        return read_measure(im, st, st.left, st.right+1, capacity, **opts)

    def test_mixed_families(self):
        for s in (12,16,24):
            im = mixed(("quarter-note","eighth-rest","half-note","quarter-rest"),s)
            r = self.read(im,9)
            self.assertEqual(len(r.steps),4)
            self.assertIsNotNone(r.decoding.best_complete)
            events = r.decoding.best_complete.events
            self.assertEqual([(e.hypothesis.kind,e.hypothesis.duration) for e in events],
                             [("note",2),("rest",1),("note",4),("rest",2)])
            self.assertFalse(any(q.issue for q in r.steps))

    def test_prediction_changes_search_order_but_checks_all_families(self):
        r = self.read(filled_fixture([2,1,2],weak_index=1),5)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual([e.hypothesis.duration for e in r.decoding.best_complete.events],[2,1,2])
        self.assertEqual(r.steps[0].remaining_before,(Fraction(5),))
        self.assertNotEqual(r.steps[0].search_order,r.steps[1].search_order)
        self.assertEqual(set(r.steps[0].search_order),set(r.steps[1].search_order))

    def test_no_invented_rest_on_empty_staff(self):
        r = self.read(mixed(()),8,whole_measure_context=True)
        self.assertEqual(r.observations,())
        self.assertEqual(r.status,"unresolved")

    def test_unknown_ink_prevents_clean_status(self):
        im = mixed(("quarter-note","quarter-rest"))
        d=ImageDraw.Draw(im)
        d.rectangle((10*16,6*16,10*16+3,6*16+5),fill=0)
        r=self.read(im,4)
        self.assertEqual(r.status,"unresolved-image-evidence")
        self.assertTrue(any(q.issue for q in r.steps))

    def test_whole_bar_semantics_explicit(self):
        im=mixed(("whole-rest",))
        self.assertEqual(self.read(im,6).status,"unresolved")
        r=self.read(im,6,whole_measure_context=True)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual(r.decoding.best_complete.events[0].hypothesis.duration,6)

    def test_extra_event_not_hidden_by_full_capacity(self):
        r=self.read(mixed(("quarter-note","quarter-rest")),2)
        self.assertNotEqual(r.status,"complete-candidate")
        self.assertEqual(len(r.steps),2)
        self.assertTrue(r.steps[-1].evidence)

    def test_connected_ink_not_one_note(self):
        im=mixed(("quarter-note","quarter-note"))
        d=ImageDraw.Draw(im)
        d.line((6*16,5*16,14*16,5*16),fill=0,width=5)
        # Add connector away from staff line; staff rows are masked.
        d.line((6*16,5*16-8,14*16,5*16-8),fill=0,width=5)
        r=self.read(im,4)
        self.assertEqual(r.status,"unresolved-image-evidence")
        self.assertTrue(any(q.issue=="connected-or-wide-ink" for q in r.steps))
        self.assertEqual(len(r.observations),2) # independently supported notes survive the unknown connector

    def test_attached_x_unknown_ink_prevents_clean_status(self):
        im=mixed(("quarter-note",))
        d=ImageDraw.Draw(im)
        d.rectangle((6*16-3,10*16-8,6*16+3,10*16+8),fill=0)
        r=self.read(im,2)
        self.assertEqual(len(r.steps),1)
        self.assertIsNotNone(r.decoding.best_complete)
        self.assertEqual(r.status,"unresolved-image-evidence")
        self.assertEqual(r.steps[0].issue,"outside-symbol-envelope")
        self.assertGreater(r.steps[0].residual_pixels,0)

    def test_rest_family_and_fractional_capacity(self):
        r=self.read(mixed(("half-rest","quarter-rest","eighth-rest","sixteenth-rest")),Fraction(15,2))
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual([e.hypothesis.duration for e in r.decoding.best_complete.events],
                         [Fraction(4),Fraction(2),Fraction(1),Fraction(1,2)])

    def test_stemless_hollow_preserves_half_alternative(self):
        r=self.read(mixed(("whole-note",)),8)
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual({h.duration for h in r.observations[0].alternatives},{4,8})
        self.assertEqual(r.decoding.best_complete.events[0].hypothesis.duration,8)

    def test_experience_only_changes_order_not_evidence(self):
        from smart_music_recognition.measure_reader import SearchExperience
        im=mixed(("quarter-note","quarter-rest"))
        normal=self.read(im,4)
        preferred=self.read(im,4,experience=SearchExperience((("short-rest",10),)))
        self.assertNotEqual(normal.steps[0].search_order,preferred.steps[0].search_order)
        self.assertEqual(preferred.steps[0].search_order[0],"short-rest")
        self.assertEqual(normal.observations,preferred.observations)
        self.assertGreater(dict(preferred.experience.counts)["short-rest"],10)
