"""Original synthetic local paint inventories; no score-derived fixtures."""
import unittest
from dataclasses import replace
from fractions import Fraction

from smart_music_recognition.glyph_evidence import (
    FrozenGlyphProfile, GlyphKey, GlyphMatch, GlyphOccurrence, GlyphOutline, ReviewedGlyph)
from smart_music_recognition.native_coverage import CoverageAudit
from smart_music_recognition.native_events import NativeEvent, NativeEventRead, WrittenRhythm
from smart_music_recognition.native_local_roles import (
    confirm_local_dynamic_replay, propose_local_dynamic_replay)
from smart_music_recognition.native_pdf_inventory import PaintOperation, RegionReplay, RegionRequest
from smart_music_recognition.native_rests import NativeRestRead, RestPlacement
from smart_music_recognition.recognition_profile import EngravingScope

DOC = 'c' * 64
REGION = (0., 0., 100., 50.)
SCOPE = EngravingScope('original test', 'regular')
REFERENCE = 'original synthetic local source'


def occurrence(i, *, cid=7, page=2, x=30, em=10, doc=DOC):
    return GlyphOccurrence(page, i, GlyphKey(doc, 4, cid), 'original fixture',
                           None, (x, 20), em, em,
                           GlyphOutline('d' * 64, cid, (0., -.5, .4, 0.)))


def setup(*, mixed=False, unknown=False, conflict=False, clipped=False, outside=False, wrong_scale=False):
    a = occurrence(1, page=1)
    examples = [ReviewedGlyph('dynamic.f', a, 10, REFERENCE, a.outline_box)]
    if conflict:
        q = occurrence(2, page=1)
        examples.append(ReviewedGlyph('flag.eighth', q, 10, REFERENCE, q.outline_box))
    p = FrozenGlyphProfile(SCOPE, examples)
    mark = p.match(occurrence(10, x=110 if outside else 98 if clipped else 30, em=5 if wrong_scale else 10),
                   10, scope=SCOPE)
    other = p.match(occurrence(11, cid=8), 10, scope=SCOPE)
    ops = [PaintOperation('stem', 'S', 'path', ('paint:1',)),
           PaintOperation('dynamic', 'Tj', 'text',
                          ('glyph:10', 'glyph:11') if mixed else ('glyph:10',))]
    if unknown:
        ops.append(PaintOperation('unknown', 'Tj', 'text', ('glyph:11',)))
    missing = tuple(op.id for op in ops[1:])
    request = RegionRequest('bounded-local', REGION, ('stroke:1',), REFERENCE)
    replay = RegionReplay(DOC, 2, REGION, 2., tuple(ops), ('stem',),
                          CoverageAudit('unresolved', 12, 0, (), missing, REFERENCE),
                          12, 4, ('stroke:1',))
    return dict(request=request, baseline=replay, matches=(mark, other), profile=p,
                event_read=NativeEventRead(2, (), (), (), ()), rest_read=NativeRestRead(2, ()),
                rule_members={'stroke:1': 'paint:1'}, spacing=10)


def recheck(a, *, complete=True):
    r = a['baseline']
    missing = tuple(op.id for op in r.inventory if op.id not in ('stem', 'dynamic'))
    return replace(r, accounted=('stem', 'dynamic'),
                   audit=CoverageAudit('complete-mask-candidate' if complete else 'unresolved',
                                       0 if complete else 3, 0, (), missing, REFERENCE),
                   differing_pixels=0 if complete else 3, render_count=r.render_count + 1)


class LocalDynamicRoleTests(unittest.TestCase):
    def test_exact_role_only_replay(self):
        a = setup()
        req = propose_local_dynamic_replay(**a)
        self.assertEqual(req.region, REGION)
        self.assertEqual(set(req.accepted_members), {'stroke:1', 'glyph:10'})
        self.assertIn('ownership unresolved', req.reference)
        r = confirm_local_dynamic_replay(**a, rechecked=recheck(a))
        self.assertEqual(r.status, 'complete-local-role-diagnostic')
        self.assertEqual(r.explained_operations, ('dynamic',))
        self.assertEqual(r.remaining_operations, ())
        self.assertEqual(r.clipped_operations, ())
        # No upgraded event or coverage object; baseline remains unresolved.
        self.assertFalse(a['baseline'].audit.eligible)
        self.assertFalse(hasattr(r, 'events'))
        self.assertFalse(hasattr(r, 'coverage'))

    def test_outward_pixel_alignment_only(self):
        a = setup()
        a['request'] = replace(a['request'], region=(.2, .2, 99.8, 49.8))
        req = propose_local_dynamic_replay(**a)
        self.assertEqual(req.region, a['request'].region)
        self.assertEqual(confirm_local_dynamic_replay(**a, rechecked=recheck(a)).region, REGION)
        for crop in ((-.1, 0, 100, 50), (1, 0, 100, 50)):
            with self.assertRaises(ValueError):
                propose_local_dynamic_replay(**(a | {'request': replace(a['request'], region=crop)}))

    def test_unknown_compound_conflict_outside_and_wrong_scale_abstain(self):
        for opts in ({'mixed': True}, {'conflict': True}, {'outside': True}, {'wrong_scale': True}):
            with self.subTest(opts=opts):
                self.assertIsNone(propose_local_dynamic_replay(**setup(**opts)))

    def test_clipped_dynamic_is_explicit_local_only(self):
        a = setup(clipped=True)
        self.assertIsNotNone(propose_local_dynamic_replay(**a))
        r = confirm_local_dynamic_replay(**a, rechecked=recheck(a))
        self.assertEqual(r.status, 'complete-local-role-diagnostic')
        self.assertEqual(r.clipped_operations, ('dynamic',))
        self.assertFalse(hasattr(r, 'coverage'))

    def test_forged_dynamic_match_cannot_override_profile(self):
        a = setup(wrong_scale=True)
        other = a['matches'][0]
        fake = replace(other, preferred='dynamic.f', status='preferred',
                       alternatives=(('dynamic.f', 0., 1, 1),), box=other.occurrence.outline_box)
        self.assertIsNone(propose_local_dynamic_replay(**(a | {'matches': (fake, a['matches'][1])})))

    def test_rhythmic_reservations_block_paint_claim(self):
        a = setup()
        for read in (replace(a['event_read'], unresolved_heads=(10,)),
                     replace(a['event_read'], unresolved_relations=(10,))):
            self.assertIsNone(propose_local_dynamic_replay(**(a | {'event_read': read})))
        mark = a['matches'][0]
        e = NativeEvent(2, 0, 0, 30, (), None, None,
                        WrittenRhythm((Fraction(1),), (0, 1), 'rest-glyph', (), (), (), (), ()),
                        10, 'rest.quarter', REFERENCE)
        reserves = NativeRestRead(2, (RestPlacement(mark, ((0, 0, REFERENCE),), e, None),))
        self.assertIsNone(propose_local_dynamic_replay(**(a | {'rest_read': reserves})))

    def test_partial_role_progress_does_not_close_mask(self):
        a = setup(unknown=True)
        r = confirm_local_dynamic_replay(**a, rechecked=recheck(a, complete=False))
        self.assertEqual(r.status, 'unresolved-local-role-diagnostic')
        self.assertEqual(r.remaining_operations, ('unknown',))
        # Even a claimed complete status cannot override an unresolved atom.
        bad = recheck(a)
        self.assertEqual(confirm_local_dynamic_replay(**a, rechecked=bad).status,
                         'unresolved-local-role-diagnostic')

    def test_exact_pixels_still_required(self):
        a = setup()
        post = replace(recheck(a), differing_pixels=1)
        self.assertEqual(confirm_local_dynamic_replay(**a, rechecked=post).status,
                         'unresolved-local-role-diagnostic')

    def test_stale_changed_and_overclaimed_replays_rejected(self):
        a = setup(unknown=True)
        good = recheck(a, complete=False)
        for bad in (replace(good, document='e' * 64),
                    replace(good, scale=3.),
                    replace(good, inventory=good.inventory[:-1],
                            audit=replace(good.audit, unresolved_sources=())),
                    replace(good, accounted=('stem', 'dynamic', 'unknown'),
                            audit=replace(good.audit, unresolved_sources=()))):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    confirm_local_dynamic_replay(**a, rechecked=bad)

    def test_real_independent_pixel_replay_of_original_fixture(self):
        import importlib.util
        if not all(importlib.util.find_spec(m) for m in ('fitz', 'pypdf', 'pdfplumber')):
            self.skipTest('optional native coverage dependencies')
        from hashlib import sha256
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject
        from smart_music_recognition.native_pdf_inventory import PdfPaintReplay
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'original.pdf'
            writer = PdfWriter()
            font = writer._add_object(DictionaryObject({
                NameObject('/Type'): NameObject('/Font'),
                NameObject('/Subtype'): NameObject('/Type1'),
                NameObject('/BaseFont'): NameObject('/Helvetica')}))
            for _ in range(2):
                page = writer.add_blank_page(100, 100)
                page[NameObject('/Resources')] = DictionaryObject({
                    NameObject('/Font'): DictionaryObject({NameObject('/F1'): font})})
                stream = DecodedStreamObject()
                stream.set_data(b'0 G 1 w 10 80 m 70 80 l S BT /F1 10 Tf 30 55 Td (f) Tj ET')
                page[NameObject('/Contents')] = writer._add_object(stream)
            writer.write(path)
            doc = sha256(path.read_bytes()).hexdigest()
            # This deliberately drawn original character has explicit
            # fixture-only reviewed geometry and identity on page one.
            first = GlyphOccurrence(1, 1, GlyphKey(doc, font.idnum, ord('f')),
                                    'synthetic explicitly reviewed', 'f', (30, 45), 10, 10)
            target = replace(first, page=2)
            profile = FrozenGlyphProfile(SCOPE, (ReviewedGlyph('dynamic.f', first, 10,
                                                                REFERENCE, (30, 37, 34, 45)),))
            matches = (profile.match(target, 10, scope=SCOPE),)
            request = RegionRequest('original-local', (.2, .2, 99.8, 49.8),
                                    ('paint:1',), REFERENCE)
            with PdfPaintReplay(path, page=2, region=REGION, scale=2) as replay:
                baseline = dict(replay.audit_regions((request,)).regions)[request.id]
                self.assertFalse(baseline.audit.eligible)
                kwargs = dict(request=request, baseline=baseline, matches=matches,
                              profile=profile, event_read=NativeEventRead(2, (), (), (), ()),
                              rest_read=NativeRestRead(2, ()), spacing=10,
                              rule_members=replay.rule_members)
                extended = propose_local_dynamic_replay(**kwargs)
                self.assertIsNotNone(extended)
                post = dict(replay.audit_regions((extended,)).regions)[extended.id]
                r = confirm_local_dynamic_replay(**kwargs, rechecked=post)
                self.assertEqual(r.status, 'complete-local-role-diagnostic')
                self.assertEqual(len(r.explained_operations), 1)
                self.assertEqual(r.clipped_operations, ())
                self.assertEqual(post.differing_pixels, 0)

    def test_atom_alias_and_inconsistent_baseline_rejected(self):
        a = setup()
        r = a['baseline']
        bad = replace(r, inventory=r.inventory + (PaintOperation('alias', 'Tj', 'text', ('glyph:10',)),),
                      audit=replace(r.audit, unresolved_sources=('dynamic', 'alias')))
        with self.assertRaises(ValueError):
            propose_local_dynamic_replay(**(a | {'baseline': bad}))
        with self.assertRaises(ValueError):
            propose_local_dynamic_replay(**(a | {'request': replace(a['request'], accepted_members=())}))

    def test_same_page_training_and_foreign_matches_rejected(self):
        a = setup()
        o = occurrence(13, page=2)
        p = FrozenGlyphProfile(SCOPE, (ReviewedGlyph('dynamic.f', o, 10, REFERENCE),))
        with self.assertRaises(ValueError):
            propose_local_dynamic_replay(**(a | {'profile': p}))
        foreign = GlyphMatch(occurrence(11, doc='e' * 64), 'unresolved', None, (), None)
        with self.assertRaises(ValueError):
            propose_local_dynamic_replay(**(a | {'matches': (a['matches'][0], foreign)}))
