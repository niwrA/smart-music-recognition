import unittest
from smart_music_recognition.native_annotations import *
from smart_music_recognition.glyph_evidence import GlyphOccurrence,GlyphOutline

D='a'*64
def shape(points):
    return PaintedPath(1,1,tuple(('m' if i==0 else 'l',(p,)) for i,p in enumerate(points)),'nonzero')

def glyph(i,c,x,font=1):
    return GlyphOccurrence(1,i,GlyphKey(D,font,i),'test',c,(x,20),6,6,
                           GlyphOutline('b'*64,i,(0,-.8,.65,.1)))

class AnnotationTests(unittest.TestCase):
    def test_hairpin_and_mirror(self):
        points=((20,10),(0,8),(0,8.5),(17.5,10.25),(0,12),(0,12.5),(20,10.5))
        a=filled_hairpin(shape(points),spacing=3,region=(-1,0,30,20))
        self.assertEqual(a.direction,'diminuendo')
        b=filled_hairpin(shape(tuple((20-x,y) for x,y in points)),spacing=3,region=(-1,0,30,20))
        self.assertEqual(b.direction,'crescendo')
        self.assertIsNone(filled_hairpin(shape(tuple((x*.2,y*.2) for x,y in points)),spacing=3,region=(-1,0,30,20)))
        self.assertIsNone(filled_hairpin(shape(points[:4]),spacing=3,region=(-1,0,30,20)))

    def test_label_with_explicit_slash(self):
        gs=[glyph(1,'F',10),glyph(2,'m',14),glyph(3,'7',18),glyph(4,None,22,2),glyph(5,'C',26)]
        kw=dict(document=D,page=1,region=(0,10,40,30),text_font_objects=(1,))
        self.assertEqual(chord_label_candidates(gs,**kw),())
        a=chord_label_candidates(gs,**kw,slash_keys=(gs[3].key,))
        self.assertEqual(a[0].label,'Fm7/C')
        self.assertEqual(a[0].glyph_ids,(1,2,3,4,5))
        self.assertEqual(chord_label_candidates([glyph(1,'A',10)],**kw),())

    def test_incomplete_row_not_accepted(self):
        from dataclasses import replace
        gs=[glyph(1,'F',10),glyph(2,'m',14),glyph(3,'7',18)]
        kw=dict(document=D,page=1,region=(0,10,20,30),text_font_objects=(1,))
        self.assertEqual(chord_label_candidates(gs,**kw),())
        kw['region']=(0,10,40,30)
        gs.append(replace(glyph(4,'C',22),outline=None))
        self.assertEqual(chord_label_candidates(gs,**kw),())

    def test_slash_geometry_and_ordinary_text_roles(self):
        self.assertTrue(slash_outline(((0,0),(1,0),(5,14),(4,14))))
        self.assertFalse(slash_outline(((0,0),(1,0),(1,14),(0,14))))
        self.assertFalse(slash_outline(((0,14),(1,14),(5,0),(4,0))))
        ordinary=[glyph(i+1,c,10+i) for i,c in enumerate('Abcdef123 ABC')]
        music=[glyph(i+20,'\ue100',10+i,2) for i in range(15)]
        self.assertEqual(discover_text_font_objects(ordinary+music,document=D),(1,))

    def test_extended_chords_dynamics_and_stroked_hairpin(self):
        kw=dict(document=D,page=1,region=(0,10,90,30),text_font_objects=(1,))
        gs=[glyph(i+1,c,5+4*i) for i,c in enumerate('Cm7b5')]
        self.assertEqual(chord_label_candidates(gs,**kw)[0].label,'Cm7b5')
        ds=[glyph(1,'m',10),glyph(2,'f',14)]
        self.assertEqual(dynamic_label_candidates(ds,**kw)[0].label,'mf')
        self.assertEqual(chord_label_candidates(ds,**kw),())
        strokes=[('line:1',((0,10),(20,8)),.3),('line:2',((0,10),(20,12)),.3)]
        self.assertEqual(stroked_hairpins(strokes,spacing=3,region=(-1,0,30,20))[0].direction,'crescendo')
        self.assertFalse(stroked_hairpins(strokes+[('line:3',((0,10),(20,12.1)),.3)],spacing=3,region=(-1,0,30,20)))

    def test_reject_prose_and_unknown_font(self):
        kw=dict(document=D,page=1,region=(0,10,60,30),text_font_objects=(1,))
        self.assertEqual(chord_label_candidates([glyph(i+1,c,10+4*i) for i,c in enumerate('Fine')],**kw),())
        self.assertEqual(chord_label_candidates([glyph(1,'A',10,2),glyph(2,'7',14)],**kw),())

    def test_embedded_dynamic_requires_positive_reviewed_identity(self):
        from dataclasses import replace
        from smart_music_recognition.glyph_evidence import GlyphMatch
        g=glyph(1,'\ue522',10)
        m=GlyphMatch(g,'preferred','dynamic.mf',(),g.outline_box)
        kw=dict(document=D,page=1,region=(0,10,40,30),spacing=3)
        self.assertEqual(embedded_dynamic_candidates([m],**kw)[0].label,'mf')
        for bad in (replace(m,status='ambiguous'),replace(m,preferred='dynamic.text'),
                    replace(m,preferred='notehead.filled'),replace(m,box=None),
                    replace(m,box=(0,0,10,10)),replace(m,box=(10,20,10.1,20.1))):
            self.assertFalse(embedded_dynamic_candidates([bad],**kw))
        with self.assertRaises(ValueError):embedded_dynamic_candidates([m,m],**kw)

    def test_performance_label_requires_whole_known_text(self):
        kw=dict(document=D,page=1,region=(0,10,60,30),text_font_objects=(1,))
        gs=[glyph(i+1,c,10+4*i) for i,c in enumerate('SOLI')]
        self.assertEqual(performance_label_candidates(gs,**kw)[0].label,'SOLI')
        self.assertEqual(performance_label_candidates(gs+[glyph(5,'X',26)],**kw),())
        self.assertEqual(performance_label_candidates(gs,**(kw|{'text_font_objects':()})),())
        self.assertEqual(performance_label_candidates(gs,**(kw|{'region':(0,10,23,30)})),())

if __name__=='__main__':unittest.main()

class EmbeddedChordAccidentalsTests(unittest.TestCase):
    def test_reviewed_chord_accidental_not_unicode_inference(self):
        gs=[glyph(1,'B',10),glyph(2,'\ue000',14,2),glyph(3,'7',18)]
        kw=dict(document=D,page=1,region=(0,10,40,30),text_font_objects=(1,))
        self.assertEqual(chord_label_candidates(gs,**kw),())
        got=chord_label_candidates(gs,**kw,accidental_keys={gs[1].key:'♭'})
        self.assertEqual((got[0].label,got[0].glyph_ids),('B♭7',(1,2,3)))
        self.assertFalse(chord_label_candidates(gs+[glyph(4,'z',22)],**kw,accidental_keys={gs[1].key:'♭'}))
        for bad in ({gs[1].key:'x'},{gs[0].key:'♭'},{GlyphKey('f'*64,2,2):'♭'}):
            with self.assertRaises(ValueError):chord_label_candidates(gs,**kw,accidental_keys=bad)

class LongHairpinTests(unittest.TestCase):
    def test_long_closed_shape_and_lane_fence(self):
        points=((130,10),(0,8),(0,8.5),(114,10.25),(0,12),(0,12.5),(130,10.5))
        a=filled_hairpin(shape(points),spacing=3,region=(-1,0,131,20))
        self.assertEqual(a.direction,'diminuendo')
        self.assertIsNone(filled_hairpin(shape(points),spacing=3,region=(-1,0,120,20)))
        self.assertIsNone(filled_hairpin(shape(tuple((x*2,y) for x,y in points)),spacing=3,region=(-1,0,261,20)))
        distorted=list(points);distorted[3]=(114,11.8)
        self.assertIsNone(filled_hairpin(shape(tuple(distorted)),spacing=3,region=(-1,0,131,20)))
