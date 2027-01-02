"""Original synthetic direct-PDF paint fixtures, not musical excerpts."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
import test_native_pdf_inventory as fixture_module
AVAILABLE=fixture_module.AVAILABLE
from smart_music_recognition.native_pdf_inventory import PdfPaintReplay, RegionRequest, UnsupportedReplay
from smart_music_recognition.native_residuals import collect_page_residuals, rank_residual_groups, UNSCOPED_REGION


@unittest.skipUnless(AVAILABLE, 'optional PDF coverage dependencies')
class UnscopedReplayTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'original.pdf'
        self.requests=(RegionRequest('local',(0,0,40,40),('paint:1','paint:2'),'local'),)
        # Inside only, spanning the fence, white outside, two overlapping
        # outside operations, and a fully clipped operation.
        fixture_module.TestPaintReplay.fixture(self,b'0 g 5 80 5 5 re f 15 75 55 2 re f '
            b'1 g 70 15 5 5 re f 0 g 75 10 5 5 re f 75 10 5 5 re f '
            b'q 0 0 2 2 re W n 60 60 5 5 re f Q')

    def test_independent_complement_counts_distinct_sources(self):
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100),scale=2) as p:
            ordinary=p.audit_regions(self.requests)
            self.assertIsNone(ordinary.unscoped_replay)
            b=p.audit_regions(self.requests,identify_unscoped=True)
            self.assertTrue(b.regions[0][1].audit.eligible)
            proof=b.unscoped_replay
            self.assertEqual(proof.document,p.document)
            self.assertEqual(proof.frame,(0,0,100,100))
            self.assertEqual(proof.fences,tuple((sid,r.region) for sid,r in b.regions))
            self.assertEqual([o.members for o in proof.inventory],[(f'paint:{i}',) for i in (2,3,4,5)])
            self.assertEqual(proof.shared_operation_ids,(proof.inventory[0].id,))
            self.assertGreater(proof.paint_pixels,proof.ink_pixels)
            self.assertEqual((proof.paint_pixels,proof.ink_pixels),(b.unscoped_paint_pixels,b.unscoped_ink_pixels))
            self.assertEqual(set(ordinary.unscoped_operation_candidates),{o.id for o in p.operations[2:]})
            ops=collect_page_residuals(b.regions,unscoped=proof)
            self.assertEqual(len(ops),4)
            shared=next(o for o in ops if o.members==('paint:2',))
            self.assertEqual(shared.accounted_regions,('local',))
            self.assertEqual(shared.unresolved_regions,(UNSCOPED_REGION,))
            self.assertEqual(sum(g.wholly_unexplained_sources for g in rank_residual_groups(ops)),3)
            self.assertEqual(collect_page_residuals(b.regions),())

    def test_empty_complement_and_absence_of_paint_are_distinct(self):
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100)) as p:
            req=RegionRequest('full',(0,0,100,100),(),'full')
            b=p.audit_regions((req,),identify_unscoped=True)
            self.assertEqual(b.unscoped_replay.inventory,())
            self.assertEqual(b.unscoped_replay.paint_pixels,0)
        # A partial frame can contain no outside paint, even if the PDF
        # contains other paint beyond that frame. Do not claim page coverage.
        with PdfPaintReplay(self.path,page=1,region=(0,0,12,40)) as p:
            req=RegionRequest('inside',(0,10,12,25),('paint:1',),'inside')
            b=p.audit_regions((req,),identify_unscoped=True)
            self.assertEqual(b.unscoped_replay.inventory,())
            self.assertEqual(b.unscoped_replay.paint_pixels,0)
            self.assertEqual(b.unscoped_replay.frame,(0,0,12,40))

    def test_wrong_document_fences_or_inventory_rejected(self):
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100)) as p:
            b=p.audit_regions(self.requests,identify_unscoped=True)
            proof=b.unscoped_replay
            for bad in (replace(proof,document='0'*64),replace(proof,page=2),
                        replace(proof,scale=proof.scale+1),replace(proof,fences=()),
                        replace(proof,frame=(1,1,100,100)),replace(proof,paint_pixels=0),
                        replace(proof,shared_operation_ids=()),
                        replace(proof,inventory=proof.inventory+proof.inventory[:1])):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    collect_page_residuals(b.regions,unscoped=bad)

    def test_budget_does_not_create_empty_proof(self):
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100)) as p:
            budget=p.audit_regions(self.requests).render_count
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100),max_renders=budget) as p:
            with self.assertRaisesRegex(UnsupportedReplay,'budget'):
                p.audit_regions(self.requests,identify_unscoped=True)

    def test_rank_rejects_source_aliases_between_separate_batches(self):
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100)) as p:
            b=p.audit_regions(self.requests,identify_unscoped=True)
            ops=collect_page_residuals(b.regions,unscoped=b.unscoped_replay)
            o=ops[0]
            for bad in (replace(o,operation_id='other'),replace(o,members=o.members+o.members),
                        replace(o,signature=('other-document',)+o.signature[1:])):
                with self.assertRaises(ValueError):rank_residual_groups((o,bad))
            # Direct source ordinals are page-local, never globally unique.
            self.assertEqual(sum(g.distinct_sources for g in rank_residual_groups((o,replace(o,page=2)))),2)

    def test_disjoint_fences_union_not_bounding_rectangle(self):
        fixture_module.TestPaintReplay.fixture(self,b'0 g 10 70 8 8 re f 70 70 8 8 re f 10 70 70 1 re f')
        reqs=(RegionRequest('left',(0,10,40,40),('paint:1','paint:3'),'left'),
              RegionRequest('right',(60,10,100,40),('paint:2','paint:3'),'right'))
        with PdfPaintReplay(self.path,page=1,region=(0,0,100,100)) as p:
            b=p.audit_regions(reqs,identify_unscoped=True)
            self.assertTrue(all(r.audit.eligible for _,r in b.regions))
            self.assertEqual(b.unscoped_operation_candidates,())
            self.assertEqual([o.members for o in b.unscoped_replay.inventory],[('paint:3',)])
            op,=collect_page_residuals(b.regions,unscoped=b.unscoped_replay)
            self.assertEqual(op.accounted_regions,('left','right'))
            self.assertEqual(op.unresolved_regions,(UNSCOPED_REGION,))
            self.assertTrue(op.partially_accounted)
