"""Original synthetic PDF paths: source provenance, not musical content."""
import importlib.util
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from smart_music_recognition.native_strokes import StraightStroke,read_straight_strokes
from smart_music_recognition.native_pdf_inventory import PdfPaintReplay

AVAILABLE=all(importlib.util.find_spec(m) for m in ('pdfminer','fitz','pypdf','pdfplumber'))

@unittest.skipUnless(AVAILABLE,'optional PDF dependencies')
class NativeStraightStrokeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'original-strokes.pdf'
    def tearDown(self):self.tmp.cleanup()

    def write(self,stream,*,nested=False,extstate=False):
        from pypdf import PdfWriter
        from pypdf.generic import (DecodedStreamObject,NameObject,DictionaryObject,
                                   ArrayObject,NumberObject,BooleanObject,FloatObject)
        writer=PdfWriter();page=writer.add_blank_page(150,150)
        if nested:
            form=DecodedStreamObject();form.set_data(b'0 G 1 w 40 115 m 60 105 l S')
            form.update({NameObject('/Type'):NameObject('/XObject'),NameObject('/Subtype'):NameObject('/Form'),
                         NameObject('/BBox'):ArrayObject([NumberObject(x) for x in (0,0,150,150)]),
                         NameObject('/Resources'):DictionaryObject()})
            page[NameObject('/Resources')]=DictionaryObject({NameObject('/XObject'):DictionaryObject({
                NameObject('/Nested'):writer._add_object(form)})})
        if extstate:
            neutral=DictionaryObject({NameObject('/Type'):NameObject('/ExtGState'),
                NameObject('/CA'):NumberObject(1),NameObject('/ca'):NumberObject(1),
                NameObject('/AIS'):BooleanObject(False),NameObject('/SA'):BooleanObject(True),
                NameObject('/SM'):FloatObject(.02),NameObject('/SMask'):NameObject('/None')})
            width_change=DictionaryObject({NameObject('/LW'):NumberObject(3)})
            alpha_change=DictionaryObject({NameObject('/CA'):FloatObject(.2)})
            page[NameObject('/Resources')][NameObject('/ExtGState')]=DictionaryObject({
                NameObject('/Neutral'):writer._add_object(neutral),NameObject('/Width'):writer._add_object(width_change),
                NameObject('/Alpha'):writer._add_object(alpha_change)})
        s=DecodedStreamObject();s.set_data(stream);page[NameObject('/Contents')]=writer._add_object(s)
        writer.write(self.path)

    def read(self):
        page,strokes=next(read_straight_strokes(self.path));self.assertEqual(page,1)
        return strokes

    def test_exact_signed_endpoints_ordinals_width_and_replay(self):
        self.write(b'0 g 3 3 2 2 re f 0 G .5 w 10 110 m 40 100 l S '
                   b'q 2 0 0 2 5 5 cm 1 w 25 40 m 45 45 l S Q')
        strokes=self.read();self.assertEqual([s.member for s in strokes],['paint:2','paint:3'])
        self.assertEqual(strokes[0].points,((10,40),(40,50)))
        self.assertEqual(strokes[1].points,((55,65),(95,55)))
        self.assertEqual([s.width for s in strokes],[.5,2])
        self.assertEqual(strokes[0].document,sha256(self.path.read_bytes()).hexdigest())
        with PdfPaintReplay(self.path,page=1,region=(5,25,120,90),scale=2) as replay:
            r=replay.audit(tuple(s.member for s in strokes),reference='original stroke fixture')
        self.assertTrue(r.audit.eligible)
        self.assertEqual({m for op in r.inventory for m in op.members},{s.member for s in strokes})
        self.assertTrue(all(op.operator=='S' for op in r.inventory))

    def test_reject_unsupported_shape_style_color_and_transform(self):
        self.write(b'0 G 1 w 10 110 m 20 100 l 30 95 l S '
                   b'10 110 m 20 100 l f 1 G 10 110 m 40 100 l S '
                   b'0 G [2 3] 0 d 10 110 m 40 100 l S [] 0 d '
                   b'q 2 0 0 1 0 0 cm 10 110 m 40 100 l S Q '
                   b'q 2 J 10 110 m 40 100 l S Q '
                   b'q 0 w 10 110 m 40 100 l S Q '
                   b'10 110 m 40 100 l S')
        strokes=self.read();self.assertEqual([s.operation_id for s in strokes],[6,8])
        self.assertEqual([s.cap for s in strokes],[2,0])

    def test_nested_and_clipped_strokes_never_claim_direct_paint(self):
        self.write(b'0 G 1 w /Nested Do q 0 0 30 30 re W n 10 110 m 40 100 l S Q '
                   b'10 90 m 40 80 l S',nested=True)
        strokes=self.read();self.assertEqual([s.operation_id for s in strokes],[3])
        with PdfPaintReplay(self.path,page=1,region=(5,55,50,80),scale=2) as replay:
            result=replay.audit([strokes[0].member],reference='direct stroke after nested and clipped paint')
        self.assertTrue(result.audit.eligible)
        self.assertEqual(result.inventory[0].members,('paint:3',))

    def test_verified_neutral_graphics_state_only(self):
        self.write(b'0 G 1 w /Neutral gs 10 110 m 40 100 l S '
                   b'q /Width gs 10 100 m 40 90 l S Q '
                   b'q /Alpha gs 10 90 m 40 80 l S Q 10 80 m 40 70 l S',extstate=True)
        self.assertEqual([s.operation_id for s in self.read()],[1,4])

    def test_transform_changes_during_path_and_raw_width_at_paint_time(self):
        self.write(b'0 G 1 w 10 110 m 1 0 0 1 5 0 cm 40 100 l S '
                   b'q 2 0 0 2 0 0 cm 10 40 m 40 35 l S Q')
        strokes=self.read()
        self.assertEqual([s.operation_id for s in strokes],[2])
        self.assertEqual(strokes[0].width,2)
        self.assertEqual(strokes[0].points,((25,70),(85,80)))

    def test_cross_bar_single_atom_has_independent_replay_in_both_regions(self):
        self.write(b'0 G .7 w 45 100 m 90 85 l S')
        stroke=self.read()[0]
        left=(30,35,75,80);right=(75,35,115,80)
        seen=[]
        for crop in (left,right):
            with PdfPaintReplay(self.path,page=1,region=crop,scale=2) as replay:
                r=replay.audit([stroke.member],reference='same source across adjoining crops')
            self.assertTrue(r.audit.eligible)
            self.assertEqual(len(r.inventory),1)
            seen.extend(r.inventory)
        self.assertEqual(seen[0],seen[1])
        self.assertEqual(seen[0].members,(stroke.member,))

    def test_invalid_source_record_does_not_pass(self):
        for doc,points,width in [('bad',((1,2),(2,3)),1),('a'*64,((1,2),(1,2)),1),
                                 ('a'*64,((1,2),(float('nan'),2)),1),('a'*64,((1,2),(2,3)),0)]:
            with self.assertRaises(ValueError):StraightStroke(doc,1,1,points,width)
