"""Original source fixtures; no protected music or downloaded fonts."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from smart_music_recognition.native_pdf_inventory import PdfPaintReplay, UnsupportedReplay

AVAILABLE=all(importlib.util.find_spec(m) for m in ('fitz','pypdf','pdfplumber'))

@unittest.skipUnless(AVAILABLE,'optional PDF coverage dependencies')
class TestPaintReplay(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'original.pdf'

    def tearDown(self):
        self.temp.cleanup()

    def fixture(self,stream):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject
        w=PdfWriter(); p=w.add_blank_page(100,100)
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),
            NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        p[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):
            DictionaryObject({NameObject('/F1'):w._add_object(font)})})
        s=DecodedStreamObject();s.set_data(stream);p[NameObject('/Contents')]=w._add_object(s)
        w.write(self.path)

    def test_exact_and_omission(self):
        # A horizontal staff-like line, hollow ring-like rectangle, outside rect.
        self.fixture(b'0 G 1 w 10 80 m 70 80 l S 0 g 25 70 12 5 re 28 71 4 3 re f* 90 5 5 5 re f')
        with PdfPaintReplay(self.path,page=1,region=(5,10,75,40)) as p:
            a=p.audit(['paint:1','paint:2'],reference='synthetic')
            self.assertTrue(a.audit.eligible)
            self.assertEqual(len(a.inventory),2)
            self.assertEqual(a.differing_pixels,0)
            b=p.audit(['paint:1'],reference='synthetic')
            self.assertFalse(b.audit.eligible)
            self.assertGreater(b.audit.unexplained_pixels,0)
            self.assertEqual(len(b.audit.unresolved_sources),1)
            alias=next(k for k,v in p.rule_members.items() if v=='paint:1')
            self.assertTrue(p.audit([alias,'paint:2'],reference='synthetic').audit.eligible)

    def test_overlapping_identical_paths(self):
        # Pixel equality cannot prove that both identical paint sources are explained.
        self.fixture(b'0 g 20 70 8 8 re f 20 70 8 8 re f')
        with PdfPaintReplay(self.path,page=1,region=(10,10,40,40),scale=2) as p:
            a=p.audit(['paint:2'],reference='overlap')
            self.assertEqual(a.differing_pixels,0)
            self.assertEqual(a.audit.unexplained_pixels,0)
            self.assertEqual(len(a.audit.unresolved_sources),1)
            self.assertFalse(a.audit.eligible)

    def test_white_occluder(self):
        self.fixture(b'0 g 20 70 10 10 re f 1 g 22 72 4 4 re f')
        with PdfPaintReplay(self.path,page=1,region=(10,10,40,40)) as p:
            a=p.audit(['paint:1'],reference='white is still paint')
            self.assertEqual(len(a.inventory),2)
            self.assertGreater(a.audit.unsupported_pixels,0)
            self.assertFalse(a.audit.eligible)

    def test_text_advance_and_atomic_members(self):
        self.fixture(b'BT /F1 12 Tf 10 80 Td (AB) Tj (C) Tj ET')
        with PdfPaintReplay(self.path,page=1,region=(0,5,80,40)) as p:
            a=p.audit(['glyph:1','glyph:2','glyph:3'],reference='complete text')
            self.assertTrue(a.audit.eligible)
            self.assertEqual([o.members for o in a.inventory],[('glyph:1','glyph:2'),('glyph:3',)])
            b=p.audit(['glyph:1','glyph:3'],reference='missing second member')
            self.assertFalse(b.audit.eligible)
            self.assertEqual(len(b.audit.unresolved_sources),1)
            self.assertEqual(b.audit.unsupported_pixels,0) # C did not shift
            c=p.audit(['glyph:3'],reference='later glyph alone')
            self.assertEqual(b.differing_pixels,c.differing_pixels)

    def test_clipping_survives_suppression(self):
        self.fixture(b'q 10 60 20 30 re W f 0 g 0 0 100 100 re f Q')
        with PdfPaintReplay(self.path,page=1,region=(0,0,50,50)) as p:
            a=p.audit(['paint:2'],reference='clipped painter')
            self.assertFalse(a.audit.eligible)
            self.assertEqual(a.audit.unsupported_pixels,0)
            self.assertEqual(len(a.inventory),2)

    def test_unknown_text_clip_abstention(self):
        self.fixture(b'BT /F1 12 Tf 10 80 Td 7 Tr (A) Tj ET')
        with self.assertRaises(UnsupportedReplay):
            PdfPaintReplay(self.path,page=1,region=(0,0,50,50))

    def test_event_bridge_checks_positive_members_and_scope(self):
        from fractions import Fraction
        from dataclasses import replace
        from smart_music_recognition.native_events import NativeEvent, NativeHead, WrittenRhythm, apply_native_rhythm_coverage
        from smart_music_recognition.native_pdf_inventory import replay_event_rhythm_coverage
        self.fixture(b'BT /F1 12 Tf 10 80 Td (A) Tj ET 0 G 1 w 17 70 m 17 88 l S')
        with PdfPaintReplay(self.path,page=1,region=(0,0,50,50)) as p:
            a=p.audit(['glyph:1','paint:1'],reference='synthetic semantic evidence')
            stem=next(k for k,v in p.rule_members.items() if v=='paint:1')
            event=NativeEvent(1,0,0,13,(NativeHead(1,0,None,None,(),False),),stem,'up',
                WrittenRhythm((Fraction(1),Fraction(1,2)),(0,1),'filled-head-with-stem',(),(),(),(),()))
            c=replay_event_rhythm_coverage(event,a,document=p.document,scope_reference='synthetic complete mark scope')
            self.assertEqual(apply_native_rhythm_coverage(event,c).rhythm.durations,(Fraction(1),))
            for wrong in (replace(event,page=2),replace(event,stem='line:99'),
                          replace(event,heads=(replace(event.heads[0],id=99),))):
                with self.assertRaises(ValueError):
                    replay_event_rhythm_coverage(wrong,a,document=p.document,scope_reference='wrong')
            with self.assertRaises(ValueError):
                replay_event_rhythm_coverage(event,a,document='0'*64,scope_reference='wrong document')
            with self.assertRaises(ValueError):
                replay_event_rhythm_coverage(event,p.audit(['glyph:1'],reference='partial'),
                                             document=p.document,scope_reference='partial')

    def test_batch_shared_inventory_and_missed_hint(self):
        from smart_music_recognition.native_pdf_inventory import RegionRequest
        self.fixture(b'0 g 10 70 8 8 re f 10 70 8 8 re f 70 70 8 8 re f 10 70 70 1 re f')
        reqs=(RegionRequest('left',(0,10,40,40),('paint:1','paint:2','paint:4'),'left'),
              RegionRequest('right',(60,10,100,40),('paint:3','paint:4'),'right'))
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100)) as p:
            b=p.audit_regions(reqs)
            self.assertFalse(b.fallback_regions)
            self.assertTrue(all(x.audit.eligible for _,x in b.regions))
            self.assertEqual([len(x.inventory) for _,x in b.regions],[3,2])
            self.assertGreater(b.unscoped_ink_pixels,0)
            self.assertEqual(b.unscoped_operation_candidates,())
            # Deliberately omit a coincident operation from the spatial hint.
            # Excluded-painter alpha catches it even when final pixels match.
            p._hints[0]=(90,90,99,99)
            c=p.audit_regions(reqs)
            self.assertEqual(c.fallback_regions,('left',))
            self.assertEqual([tuple(o.id for o in x.inventory) for _,x in c.regions],
                             [tuple(o.id for o in x.inventory) for _,x in b.regions])
            omitted=RegionRequest('left',(0,10,40,40),('paint:2','paint:4'),'omission')
            a=p.audit_regions((omitted,)).regions[0][1]
            self.assertFalse(a.audit.eligible)
            self.assertEqual(a.differing_pixels,0)

    def test_budget_and_unknown_claim(self):
        self.fixture(b'0 g 20 70 10 10 re f')
        with PdfPaintReplay(self.path,page=1,region=(0,0,50,50),max_renders=3) as p:
            with self.assertRaises(UnsupportedReplay):p.inventory()
        with PdfPaintReplay(self.path,page=1,region=(0,0,50,50)) as p:
            with self.assertRaises(ValueError):p.audit(['glyph:99'],reference='invalid')

    def test_owned_overlap_two_pass_real_pdf(self):
        from smart_music_recognition.native_measure_scopes import MeasureScope, audit_source_crossings
        from smart_music_recognition.native_pdf_inventory import RegionRequest
        from smart_music_recognition.native_owned_overlap import (propose_owned_overlaps,
            extend_overlap_requests, confirm_owned_overlaps, foreign_overlap_members)
        # One vertical stroke extends across the part fence, with local paint
        # on each side. All geometry is original and unrelated to any score.
        self.fixture(b'0 G 1 w 25 65 m 25 45 l S 0 g 8 75 4 4 re f 8 25 4 4 re f')
        a=MeasureScope(1,0,'A',(0,),0,(0,0,100,50),(),())
        b=MeasureScope(1,0,'B',(1,),0,(0,50,100,100),(),())
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100)) as p:
            alias=next(k for k,v in p.rule_members.items() if v=='paint:1')
            claims={a.id:(alias,'paint:2'),b.id:('paint:3',)}
            reqs=tuple(RegionRequest(s.id,s.region,claims[s.id],'fixture') for s in (a,b))
            initial=p.audit_regions(reqs)
            crossings=audit_source_crossings((a,b),initial.regions,structural_operation_ids=())
            proposals=propose_owned_overlaps((a,b),initial.regions,crossings,claims,rule_members=p.rule_members)
            self.assertEqual(len(proposals),1)
            self.assertFalse(dict(initial.regions)[b.id].audit.eligible)
            second=p.audit_regions(extend_overlap_requests(reqs,proposals))
            read=confirm_owned_overlaps((a,b),second.regions,crossings,proposals)
            self.assertFalse(read.unresolved)
            self.assertTrue(all(r.audit.eligible for _,r in second.regions))
            self.assertEqual(foreign_overlap_members(b,dict(second.regions)[b.id],read),{'paint:1',alias})
            self.assertEqual(dict(initial.regions)[b.id].inventory,dict(second.regions)[b.id].inventory)

if __name__=='__main__':unittest.main()
