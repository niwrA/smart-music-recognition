import unittest
from dataclasses import replace
from smart_music_recognition.native_hybrid_matrix import HybridPartContext,inspect_hybrid_matrix
from smart_music_recognition.native_hybrid import hybrid_musicxml_bytes
from test_native_hybrid import fixture


class HybridMatrixTests(unittest.TestCase):
    def fixture(self):
        parts,own=fixture()
        contexts=tuple(HybridPartContext(p.id,p.name,p.clefs,p.fifths,p.meter) for p in parts)
        cells=[]
        for n in (1,2,3,4):
            for p in parts:
                m=p.measures[0];offset=100*n
                cells.append(replace(m,number=str(n),scope=replace(m.scope,measure=n-1),
                            events=tuple(replace(e,glyphs=tuple(i+offset for i in e.glyphs)) for e in m.events),
                            tuplets=tuple(replace(g,glyphs=tuple(i+offset for i in g.glyphs),numeral=g.numeral+offset) for g in m.tuplets)))
        return contexts,tuple(cells),own
    def test_explicit_partial_matrix_and_contiguous_runs(self):
        contexts,cells,own=self.fixture()
        m=inspect_hybrid_matrix(contexts,('1','2','3','4'),cells[:3]+cells[4:])
        self.assertEqual(m.missing,(('Q','2'),));self.assertEqual(m.complete_runs,(('1',),('3','4')))
        with self.assertRaises(ValueError):m.parts()
        with self.assertRaises(ValueError):m.parts(('1','3'))
        parts=m.parts(('3','4'))
        xml=hybrid_musicxml_bytes(parts,own,measure_numbers=('3','4'),expected_part_ids=('P','Q'),reference='fixture')
        self.assertIn(b'measure number="4"',xml);self.assertNotIn(b'measure number="2"',xml)
    def test_duplicate_unaligned_or_reused_source_rejected(self):
        ctx,cells,_=self.fixture()
        def run(cs):return inspect_hybrid_matrix(ctx,('1','2','3','4'),cs)
        self.assertTrue(run(cells).complete)
        with self.assertRaises(ValueError):run(cells+(cells[0],))
        with self.assertRaises(ValueError):run((replace(cells[0],scope=replace(cells[0].scope,measure=8)),)+cells[1:])
        reused=replace(cells[1],events=(replace(cells[1].events[0],glyphs=cells[0].events[0].glyphs),))
        with self.assertRaises(ValueError):run((cells[0],reused)+cells[2:])

    def test_octave_span_preserved_and_clipped_run_rejected(self):
        from smart_music_recognition.native_hybrid_matrix import MatrixOctaveSpan
        from test_native_octave_export import fixture as octave_fixture, export
        p,own=octave_fixture()
        ctx=HybridPartContext(p.id,p.name,p.clefs,p.fifths,p.meter)
        bound=MatrixOctaveSpan(p.id,('1','2'),p.octave_spans[0])
        matrix=inspect_hybrid_matrix((ctx,),('1','2'),p.measures,octave_spans=(bound,))
        self.assertEqual(matrix.complete_runs,(('1','2'),))
        self.assertEqual(matrix.parts(),(p,))
        self.assertEqual(export(matrix.parts()[0],own),export(p,own))
        for selection in (('1',),('2',)):
            with self.assertRaises(ValueError):matrix.parts(selection)
        with self.assertRaises(ValueError):
            inspect_hybrid_matrix((ctx,),('1','2'),p.measures[:1],octave_spans=(bound,))
        with self.assertRaises(ValueError):
            inspect_hybrid_matrix((ctx,),('1','2'),p.measures,octave_spans=(bound,bound))

    def test_ensemble_gap_blocks_complete_octave_span_not_just_missing_column(self):
        from smart_music_recognition.native_hybrid_matrix import MatrixOctaveSpan
        from test_native_octave_export import fixture as octave_fixture
        p,_=octave_fixture()
        ctx=HybridPartContext(p.id,p.name,p.clefs,p.fifths,p.meter)
        qctx=replace(ctx,id='Q')
        bound=MatrixOctaveSpan(p.id,('1','2'),p.octave_spans[0])
        m=p.measures[0]
        q1=replace(m,scope=replace(m.scope,part_id='Q',staffs=(2,3)),
                   events=tuple(replace(e,staff=e.staff+2,glyphs=tuple(g+100 for g in e.glyphs)) for e in m.events))
        matrix=inspect_hybrid_matrix((ctx,qctx),('1','2'),p.measures+(q1,),octave_spans=(bound,))
        self.assertEqual(matrix.missing,(('Q','2'),))
        self.assertEqual(matrix.complete_runs,())
        with self.assertRaises(ValueError):matrix.parts(('1',))
