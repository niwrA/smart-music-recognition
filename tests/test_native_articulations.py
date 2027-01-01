import unittest
from types import SimpleNamespace
from smart_music_recognition.native_articulations import *
from test_glyph_relations import gm

class ArticulationTests(unittest.TestCase):
    def setUp(self):
        self.staves=(SimpleNamespace(spacing=10),SimpleNamespace(spacing=10))
        self.anchor=ArticulationAnchor(2,0,1,(1,),(10,50,20,60),15,(20,25),'up')
    def test_head_and_stem_side(self):
        above=gm(2,'articulation.staccato',(14,20,17,23))
        below=gm(3,'articulation.accent',(9,62,21,68))
        rs=associate_articulations((above,below),(self.anchor,),self.staves,page=2)
        self.assertEqual([r.preferred.anchor for r in rs],['stem-tip','head-envelope'])
        self.assertEqual([r.preferred.side for r in rs],['above','below'])
    def test_ambiguity_and_duplicate_not_claimed(self):
        a=gm(2,'articulation.staccato',(14,20,17,23))
        rival=ArticulationAnchor(2,1,1,(4,),(10,50,20,60),15,(20,25),'up')
        r=associate_articulations((a,),(self.anchor,rival),self.staves,page=2)[0]
        self.assertIsNone(r.preferred)
        duplicate=gm(3,'articulation.staccato',(14,20,17,23))
        self.assertTrue(all(r.preferred is None for r in associate_articulations((a,duplicate),(self.anchor,),self.staves,page=2)))
    def test_augmentation_dot_not_reinterpreted(self):
        a=gm(2,'dot.augmentation',(14,20,17,23))
        self.assertEqual(associate_articulations((a,),(self.anchor,),self.staves,page=2),())
        a=gm(2,'articulation.staccato',(14,30,17,33)) # inside stem span
        self.assertIsNone(associate_articulations((a,),(self.anchor,),self.staves,page=2)[0].preferred)

    def test_grouping_preserves_shared_stem(self):
        from dataclasses import replace
        from test_glyph_relations import place
        from smart_music_recognition.native_events import assemble_native_events
        from smart_music_recognition.vector_evidence import Rule
        hs=place([gm(1,"notehead.filled",(20,26,32,34)),gm(2,"notehead.filled",(20,36,32,44))],
                 [Rule(32,5,32,40,"up",.6)])
        hs=tuple(replace(h,positions=(replace(h.position,measure=1),)) for h in hs)
        events=assemble_native_events(hs,page=2).events
        aa=articulation_anchors(events,hs,(),page=2)
        self.assertEqual(len(aa),1)
        self.assertEqual(aa[0].head_ids,(1,2))
        self.assertEqual(aa[0].stem_tip,(32,5))
        self.assertEqual(aa[0].box,(20,26,32,44))

    def test_scope_and_document(self):
        from test_glyph_relations import DOC
        a=gm(2,'articulation.staccato',(14,20,17,23))
        read=associate_articulations((a,),(self.anchor,),self.staves,page=2)
        scope=SimpleNamespace(page=2,staffs=(0,),measure=1)
        self.assertEqual(articulation_scope_claims(scope,read,document=DOC),('glyph:2',))
        self.assertEqual(articulation_scope_claims(SimpleNamespace(page=2,staffs=(1,),measure=1),read,document=DOC),())
        with self.assertRaises(ValueError):articulation_scope_claims(scope,read,document='different')

    def test_fermata_positive_identity_and_unique_ownership(self):
        fermata=gm(7,'ornament.fermata',(4,13,26,22))
        r=associate_articulations((fermata,),(self.anchor,),self.staves,page=2)
        self.assertEqual(r[0].preferred.symbol,'ornament.fermata')
        rival=ArticulationAnchor(2,1,1,(4,),(10,50,20,60),15,(20,25),'up')
        self.assertIsNone(associate_articulations((fermata,),(self.anchor,rival),self.staves,page=2)[0].preferred)
        self.assertFalse(associate_articulations((gm(8,'ornament.other',(4,13,26,22)),),(self.anchor,),self.staves,page=2))
