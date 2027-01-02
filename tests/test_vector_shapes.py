import importlib.util
import tempfile
import unittest
from pathlib import Path
from math import inf
from dataclasses import FrozenInstanceError
from smart_music_recognition.recognition_profile import EngravingScope
from smart_music_recognition.vector_shapes import (
    PaintedPath, ReviewedPath, FrozenVectorProfile, fingerprint,
    shape_distance, read_painted_pages,
)


def polygon(points, close=True):
    commands=(("m",(points[0],)),)+tuple(("l",(p,)) for p in points[1:])
    return commands+(("h",()),) if close else commands


OUTER=((0,0),(4,1),(3,3),(0,2))
INNER=((1,1),(1,2),(2,2),(3,1.5))


def make_path(page=1, key=1, contours=(OUTER,), *, scale=1, shift=(0,0), rule="nonzero", close=True):
    return PaintedPath(page,key,tuple(segment for contour in contours for segment in polygon(
        tuple((x*scale+shift[0],y*scale+shift[1]) for x,y in contour),close)),rule)


class VectorShapeTests(unittest.TestCase):
    def test_scale_translation_start_and_order(self):
        a=make_path(contours=(OUTER,INNER))
        b=make_path(contours=(INNER[1:]+INNER[:1],OUTER[2:]+OUTER[:2]),scale=2,shift=(10,-7),close=False)
        self.assertAlmostEqual(shape_distance(fingerprint(a,4),fingerprint(b,8)),0)
        self.assertGreater(shape_distance(fingerprint(a,4),fingerprint(b,4)),.1)

    def test_empty_move_subpath_does_not_change_fingerprint(self):
        a=make_path()
        b=PaintedPath(2,1,a.commands+(("m",((1000,1000),)),),"nonzero")
        self.assertEqual(a.box,b.box)
        self.assertEqual(shape_distance(fingerprint(a,4),fingerprint(b,4)),0)

    def test_do_not_collapse_holes_fill_rules_or_winding(self):
        a=fingerprint(make_path(contours=(OUTER,INNER)),4)
        self.assertEqual(shape_distance(a,fingerprint(make_path(),4)),inf)
        self.assertEqual(shape_distance(a,fingerprint(make_path(contours=(OUTER,INNER),rule="evenodd"),4)),inf)
        self.assertGreater(shape_distance(a,fingerprint(make_path(contours=(OUTER,INNER[::-1])),4)),.1)
        shifted=tuple((x+.2,y) for x,y in INNER)
        self.assertAlmostEqual(shape_distance(a,fingerprint(make_path(contours=(OUTER,shifted)),4)),.05)

    def test_frozen_profile_transfer_and_abstention(self):
        scope=EngravingScope("synthetic","body","normal")
        solid=ReviewedPath("notehead.filled",make_path(),4,"fixture")
        ring=ReviewedPath("notehead.open",make_path(key=2,contours=(OUTER,INNER)),4,"fixture")
        bank=FrozenVectorProfile(scope,[solid,ring])
        target=make_path(page=2,key=8,scale=2,shift=(20,30))
        m=bank.match(target,8,scope=scope)
        self.assertEqual((m.status,m.preferred),("preferred","notehead.filled"))
        self.assertEqual(m.alternatives,(("notehead.filled",0.,1,1),))
        self.assertEqual(bank.match(make_path(page=2,contours=(OUTER,INNER)),4,scope=scope).preferred,"notehead.open")
        self.assertEqual(bank.match(target,4,scope=scope).status,"unresolved")
        with self.assertRaises(ValueError):bank.match(make_path(),4,scope=scope)
        with self.assertRaises(ValueError):bank.match(target,8,scope=EngravingScope("other","body","normal"))
        with self.assertRaises(ValueError):FrozenVectorProfile(scope,[solid,solid])
        with self.assertRaises(FrozenInstanceError):bank.max_distance=.5

    def test_competing_meanings_abstain(self):
        scope=EngravingScope("synthetic","body")
        bank=FrozenVectorProfile(scope,[ReviewedPath("notehead.filled",make_path(),4,"fixture"),
            ReviewedPath("rest.quarter",make_path(key=2),4,"fixture")])
        m=bank.match(make_path(page=2),4,scope=scope)
        self.assertEqual(m.status,"ambiguous")
        self.assertIsNone(m.preferred)
        self.assertEqual(len(m.alternatives),2)


def write_pdf(path,stream):
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
             b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] /Resources << >> /Contents 4 0 R >>",
             b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
    data=b"%PDF-1.4\n"; offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(data));data+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
    xref=len(data); data+=b"xref\n0 5\n0000000000 65535 f \n"
    for off in offsets[1:]: data+=f"{off:010d} 00000 n \n".encode()
    data+=f"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(data)


@unittest.skipUnless(importlib.util.find_spec("pdfminer"),"optional vector dependency")
class NativePathTests(unittest.TestCase):
    def test_paint_operations_not_individual_outlines(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"original.pdf"
            write_pdf(p,b"0 g 10 10 m 20 10 l 20 20 l h 13 13 m 15 15 l 15 13 l h f*\n"
                         b"30 30 m 40 30 l 40 40 l h f\n"
                         b"0 G 1 1 m 5 5 l S\n0.9 g 50 50 10 10 re f")
            rows=list(read_painted_pages(p,page_numbers=[1]))
            self.assertEqual(len(rows),1)
            n,paths=rows[0]
            self.assertEqual(n,1)
            self.assertEqual(len(paths),2)
            self.assertEqual(paths[0].box,(10,80,20,90))
            self.assertEqual(sum(op=="m" for op,_ in paths[0].commands),2)
            self.assertEqual([x.fill_rule for x in paths],["evenodd","nonzero"])
            self.assertEqual([x.operation_id for x in paths],[1,2])
            self.assertEqual(list(read_painted_pages(p,page_numbers=[2])),[])
