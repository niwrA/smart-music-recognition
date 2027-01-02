import importlib.util
import io
import unittest
import tempfile
from pathlib import Path
from dataclasses import FrozenInstanceError, replace
from smart_music_recognition.glyph_evidence import *
from smart_music_recognition.recognition_profile import EngravingScope

DOC="1"*64
SCOPE=EngravingScope("fixture","normal")

def occurrence(page=1,id=1,*,font=11,cid=5,doc=DOC,origin=(20,30),em=40,hint="A"):
    return GlyphOccurrence(page,id,GlyphKey(doc,font,cid),"Fixture",hint,origin,em,em)

class GlyphProfileTests(unittest.TestCase):
    def test_exact_identity_with_calibrated_geometry(self):
        e=ReviewedGlyph("notehead.filled",occurrence(),10,"original fixture",(20,25,32,35))
        bank=FrozenGlyphProfile(SCOPE,[e])
        a=occurrence(2,2,origin=(100,150),em=80,hint="not the same Unicode")
        m=bank.match(a,20,scope=SCOPE)
        self.assertEqual((m.status,m.preferred,m.box),("preferred","notehead.filled",(100,140,124,160)))
        self.assertEqual(m.alternatives,(("notehead.filled",0,1,1),))
        self.assertEqual(bank.match(replace(a,key=GlyphKey(DOC,12,5)),20,scope=SCOPE).status,"unresolved")
        self.assertEqual(bank.match(replace(a,key=GlyphKey(DOC,11,6)),20,scope=SCOPE).status,"unresolved")
        self.assertEqual(bank.match(a,10,scope=SCOPE).status,"unresolved")
        with self.assertRaises(ValueError):bank.match(replace(a,key=GlyphKey("2"*64,11,5)),20,scope=SCOPE)
        with self.assertRaises(ValueError):bank.match(a,20,scope=EngravingScope("other","normal"))
        with self.assertRaises(ValueError):bank.match(e.occurrence,10,scope=SCOPE)
        with self.assertRaises(FrozenInstanceError):bank.scale_tolerance=.2

    def test_ambiguous_label_and_geometry_independence(self):
        a=ReviewedGlyph("notehead.filled",occurrence(),10,"fixture")
        b=ReviewedGlyph("rest.quarter",occurrence(id=2),10,"fixture")
        m=FrozenGlyphProfile(SCOPE,[a,b]).match(occurrence(2),10,scope=SCOPE)
        self.assertEqual(m.status,"ambiguous")
        self.assertIsNone(m.box)
        m=FrozenGlyphProfile(SCOPE,[a]).match(occurrence(2),10,scope=SCOPE)
        self.assertEqual(m.preferred,"notehead.filled")
        self.assertIsNone(m.box)
        a=replace(a,ink_box=(20,25,30,35))
        b=replace(a,occurrence=occurrence(id=2),ink_box=(20,15,40,35))
        m=FrozenGlyphProfile(SCOPE,[a,b]).match(occurrence(2),10,scope=SCOPE)
        self.assertEqual(m.preferred,"notehead.filled")
        self.assertIsNone(m.box)

    def test_calibrated_glyph_enters_shared_head_geometry(self):
        from smart_music_recognition.vector_notes import place_vector_heads
        from smart_music_recognition.vector_evidence import Rule,VectorStaff
        from smart_music_recognition.vector_shapes import VectorShapeMatch
        e=ReviewedGlyph("notehead.filled",occurrence(),10,"fixture",(20,25,32,35))
        bank=FrozenGlyphProfile(SCOPE,[e])
        a=occurrence(2,2,origin=(20,30))
        m=bank.match(a,10,scope=SCOPE)
        lines=tuple(Rule(0,10+i*10,100,10+i*10,str(i),.6) for i in range(5))
        s=VectorStaff(0,100,lines,10)
        stem=Rule(32,5,32,30,"stem",.6)
        h=place_vector_heads([m],[stem],[s],page=2)[0]
        self.assertEqual(h.position.step,4)
        self.assertEqual(h.position.stems[0].rule,stem)
        uncalibrated=FrozenGlyphProfile(SCOPE,[replace(e,ink_box=None)]).match(a,10,scope=SCOPE)
        self.assertEqual(place_vector_heads([uncalibrated],[stem],[s],page=2),())
        vector=VectorShapeMatch(2,3,(20,25,32,35),"preferred","notehead.filled",())
        with self.assertRaises(ValueError):place_vector_heads([m,vector],[stem],[s],page=2)

    def test_no_training_duplication_or_cross_pdf(self):
        a=ReviewedGlyph("notehead.filled",occurrence(),10,"fixture")
        with self.assertRaises(ValueError):FrozenGlyphProfile(SCOPE,[a,a])
        b=replace(a,occurrence=occurrence(id=2,doc="2"*64))
        with self.assertRaises(ValueError):FrozenGlyphProfile(SCOPE,[a,b])


def original_ttf():
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    fb=FontBuilder(1000,isTTF=True)
    fb.setupGlyphOrder([".notdef","A"])
    fb.setupCharacterMap({65:"A"})
    pen=TTGlyphPen(None);pen.moveTo((0,-100));pen.lineTo((600,-100));pen.lineTo((300,400));pen.closePath()
    glyph=pen.glyph()
    fb.setupGlyf({".notdef":TTGlyphPen(None).glyph(),"A":glyph})
    fb.setupHorizontalMetrics({".notdef":(600,0),"A":(600,0)})
    fb.setupHorizontalHeader(ascent=800,descent=-200)
    fb.setupNameTable({"familyName":"OriginalFixture","styleName":"Regular","uniqueFontIdentifier":"OriginalFixture-Regular","fullName":"OriginalFixture Regular","psName":"OriginalFixture-Regular"})
    fb.setupOS2(sTypoAscender=800,sTypoDescender=-200,usWinAscent=800,usWinDescent=200)
    fb.setupPost()
    buf=io.BytesIO();fb.save(buf);return buf.getvalue()

def write_pdf(path,content,*,composite=False):
    font=original_ttf()
    def stream(data,extra=b""):
        return b"<< /Length "+str(len(data)).encode()+b" "+extra+b" >>\nstream\n"+data+b"\nendstream"
    fontspec=b"<< /Type /Font /Subtype /TrueType /BaseFont /OriginalFixture-Regular /Encoding /WinAnsiEncoding /FirstChar 65 /LastChar 65 /Widths [600] /FontDescriptor 7 0 R >>"
    if composite:
        fontspec=b"<< /Type /Font /Subtype /Type0 /BaseFont /OriginalFixture-Regular /Encoding /Identity-H /DescendantFonts [10 0 R] >>"
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources << /Font << /F1 5 0 R /F2 6 0 R /F3 9 0 R >> >> /Contents 4 0 R >>",
        stream(content),fontspec,fontspec,
        b"<< /Type /FontDescriptor /FontName /OriginalFixture-Regular /Flags 32 /FontBBox [0 -100 600 400] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 400 /StemV 70 /FontFile2 8 0 R >>",
        stream(font,b"/Length1 "+str(len(font)).encode()),b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    if composite:
        objects.append(b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /OriginalFixture-Regular /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor 7 0 R /CIDToGIDMap /Identity /DW 600 /W [1 [600]] >>")
    data=b"%PDF-1.4\n";offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(data));data+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
    xref=len(data);data+=f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    for off in offsets[1:]:data+=f"{off:010d} 00000 n \n".encode()
    data+=f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(data)

@unittest.skipUnless(importlib.util.find_spec("pdfminer") and importlib.util.find_spec("fontTools"),"optional vector/font fixture dependencies")
class GlyphAdapterTests(unittest.TestCase):
    def test_explicit_cid_to_gid_outline_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"original.pdf"
            write_pdf(p,b"0 g BT /F1 20 Tf 1 0 0 1 10 100 Tm <0001> Tj ET",composite=True)
            _,gs=next(read_glyph_pages(p,outline_geometry=True))
            self.assertEqual(len(gs),1)
            g=gs[0]
            self.assertEqual(g.outline.glyph_index,1)
            self.assertEqual(g.outline.em_box,(0,-.4,.6,.1))
            self.assertEqual(g.outline_box,(10,92,22,102))
            e=ReviewedGlyph("notehead.filled",g,5,"original fixture")
            bank=FrozenGlyphProfile(SCOPE,[e])
            m=bank.match(replace(g,page=2,origin=(20,50)),5,scope=SCOPE)
            self.assertEqual(m.box,(20,42,32,52))
            self.assertIsNone(next(read_glyph_pages(p))[1][0].outline)

    def test_indirect_embedded_identity_and_native_position(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"original.pdf"
            write_pdf(p,b"0 g BT /F1 20 Tf 1 0 0 1 10 100 Tm [(A) -100 (A)] TJ "
                     b"/F2 20 Tf 1 0 0 1 30 80 Tm (A) Tj "
                     b"3 Tr (A) Tj 0 Tr /F3 20 Tf (A) Tj "
                     b"/F1 20 Tf 0 1 -1 0 40 60 Tm (A) Tj ET")
            n,gs=next(read_glyph_pages(p,page_numbers=[1]))
            self.assertEqual(n,1)
            self.assertEqual(len(gs),3)
            self.assertEqual([g.key.font_object for g in gs],[5,5,6])
            self.assertEqual([g.key.cid for g in gs],[65,65,65])
            self.assertEqual(gs[0].origin,(10,100))
            self.assertAlmostEqual(gs[1].origin[0],24)
            self.assertEqual(gs[2].origin,(30,120))
            self.assertEqual(gs[0].em_height,20)
            self.assertEqual(gs[0].key.document,sha256(p.read_bytes()).hexdigest())
            self.assertEqual(list(read_glyph_pages(p,page_numbers=[2])),[])

class ExplicitOccurrencePartitionTests(unittest.TestCase):
    def test_same_page_partition_is_disjoint_and_opt_in(self):
        e=ReviewedGlyph('notehead.filled',occurrence(),10,'fixture')
        bank=FrozenGlyphProfile(SCOPE,[e])
        target=occurrence(page=1,id=2)
        with self.assertRaises(ValueError):bank.match(target,10,scope=SCOPE)
        r=bank.match_partition(target,10,scope=SCOPE,heldout_occurrences=((1,2),))
        self.assertEqual(r.preferred,'notehead.filled')
        self.assertEqual(r.alternatives[0][2:],(1,1))
        for bad in ((),((1,1),(1,2)),((1,3),),((1,2),(1,2))):
            with self.assertRaises(ValueError):bank.match_partition(target,10,scope=SCOPE,heldout_occurrences=bad)
