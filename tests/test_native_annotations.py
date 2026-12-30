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

    def test_reject_prose_and_unknown_font(self):
        kw=dict(document=D,page=1,region=(0,10,60,30),text_font_objects=(1,))
        self.assertEqual(chord_label_candidates([glyph(i+1,c,10+4*i) for i,c in enumerate('Fine')],**kw),())
        self.assertEqual(chord_label_candidates([glyph(1,'A',10,2),glyph(2,'7',14)],**kw),())

if __name__=='__main__':unittest.main()
