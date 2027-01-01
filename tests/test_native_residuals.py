import unittest
from types import SimpleNamespace
from smart_music_recognition.native_residuals import *
from smart_music_recognition.native_pdf_inventory import PaintOperation
from smart_music_recognition.glyph_evidence import GlyphOccurrence,GlyphKey
from smart_music_recognition.vector_shapes import PaintedPath

D='a'*64
def glyph(i,cid,page=1):
    return GlyphOccurrence(page,i,GlyphKey(D,5,cid),'Synthetic',None,(10,10),10,10)
def result(ops,claimed=(),page=1):
    return SimpleNamespace(document=D,page=page,inventory=tuple(ops),accounted=tuple(claimed))
class ResidualTests(unittest.TestCase):
    def test_count_sources_not_claimed_incidences(self):
        a,b,c=(PaintOperation('op:'+str(i),'Tj','text',('glyph:'+str(i),)) for i in range(1,4))
        gs=[glyph(1,5),glyph(2,5),glyph(3,6)]
        ops=collect_page_residuals((('left',result((a,b,c),('op:1',))),('right',result((a,b),('op:2',)))),glyphs=gs,known_symbols={gs[0].key:'rest.whole'})
        groups=rank_residual_groups(ops)
        self.assertEqual(groups[0].family,'unmapped-glyph')
        self.assertEqual(groups[0].wholly_unexplained_sources,1)
        self.assertEqual(groups[1].family,'known-glyph')
        self.assertEqual((groups[1].distinct_sources,groups[1].unresolved_incidences,groups[1].partially_accounted_sources),(2,2,2))
        with self.assertRaises(ValueError):rank_residual_groups(ops+ops)
    def test_atomic_mixed_glyph_and_path(self):
        a=PaintOperation('a','Tj','text',('glyph:1','glyph:2'))
        b=PaintOperation('b','f','path',('paint:1',))
        p=PaintedPath(1,1,(('m',((0,0),)),('l',((3,0),)),('l',((0,3),))),'nonzero')
        ops=collect_page_residuals((('r',result((a,b))),),glyphs=(glyph(1,5),),paths=(p,))
        self.assertEqual(ops[0].family,'opaque-text')
        self.assertEqual(ops[1].family,'filled-polygon')
        with self.assertRaises(ValueError):collect_page_residuals((('r',result((a,))),),glyphs=(glyph(1,5,2),))

    def test_many_regional_aliases_do_not_outrank_distinct_sources(self):
        a,b,c=(PaintOperation(str(i),'Tj','text',('glyph:'+str(i),)) for i in range(1,4))
        regions=tuple((str(i),result((a,))) for i in range(10))+(('other',result((b,c))),)
        ops=collect_page_residuals(regions,glyphs=(glyph(1,5),glyph(2,6),glyph(3,6)))
        groups=rank_residual_groups(ops)
        self.assertEqual((groups[0].wholly_unexplained_sources,groups[0].unresolved_incidences),(2,2))
        self.assertEqual((groups[1].wholly_unexplained_sources,groups[1].unresolved_incidences),(1,10))
        self.assertEqual(groups,rank_residual_groups(ops[::-1]))

    def test_invalid_manual_residual_incidence_rejected(self):
        from dataclasses import replace
        a=PaintOperation('a','Tj','text',('glyph:1',))
        op,=collect_page_residuals((('r',result((a,))),),glyphs=(glyph(1,5),))
        for malformed in (replace(op,unresolved_regions=()),
                          replace(op,accounted_regions=('r',)),
                          replace(op,unresolved_regions=('r','r'))):
            with self.assertRaisesRegex(ValueError,'region accounting'):
                rank_residual_groups((malformed,))

    def test_member_aliases_across_disjoint_regions_are_not_new_sources(self):
        a=PaintOperation('a','Tj','text',('glyph:1',))
        b=PaintOperation('b','TJ','text',('glyph:1','glyph:2'))
        with self.assertRaisesRegex(ValueError,'aliases distinct paint'):
            collect_page_residuals((('left',result((a,),('a',))),('right',result((b,)))))

    def test_duplicate_members_and_claims_are_invalid(self):
        a=PaintOperation('a','Tj','text',('glyph:1','glyph:1'))
        with self.assertRaisesRegex(ValueError,'duplicate atomic'):
            collect_page_residuals((('r',result((a,))),))
        b=PaintOperation('b','Tj','text',('glyph:1',))
        with self.assertRaisesRegex(ValueError,'inventory or claims'):
            collect_page_residuals((('r',result((b,),('b','b'))),))

    def test_distinct_opaque_operations_without_members_stay_unresolved(self):
        a,b=(PaintOperation(i,'Do','xobject',()) for i in ('a','b'))
        ops=collect_page_residuals((('r',result((a,b))),))
        self.assertEqual(rank_residual_groups(ops)[0].wholly_unexplained_sources,2)
