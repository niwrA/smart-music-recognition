import unittest
from dataclasses import replace
from types import SimpleNamespace
from test_glyph_relations import gm,place
from smart_music_recognition.native_arcs import *
from smart_music_recognition.vector_shapes import PaintedPath
from smart_music_recognition.native_measure_scopes import MeasureScope

class ArcTests(unittest.TestCase):
    def setUp(self):
        self.staves=(SimpleNamespace(spacing=10),)
        self.scopes=(MeasureScope(2,0,'P',(0,),0,(0,0,50,100),(),()),
                     MeasureScope(2,0,'P',(0,),1,(50,0,100,100),(),()))
        self.heads=place([gm(1,'notehead.filled',(20,36,32,44)),gm(2,'notehead.filled',(70,36,82,44))])
        self.heads=tuple(replace(h,positions=(replace(h.position,measure=i),)) for i,h in enumerate(self.heads))
        self.doc=self.heads[0].match.occurrence.key.document
        self.arc=PaintedPath(2,1,(('m',((26,32),)),('c',((34,23),(68,23),(76,32))),
            ('l',((76,31),)),('c',((68,20),(34,20),(26,31))),('l',((26,32),)),('h',())),'nonzero')
    def test_ribbon_and_same_step_ambiguity(self):
        r=filled_arc_ribbon(self.arc,10);self.assertIsNotNone(r);self.assertEqual(r.side,-1)
        read=read_native_arcs((self.arc,),self.heads,self.scopes,self.staves,document=self.doc,page=2)
        link=read[0].preferred
        self.assertEqual(link.alternatives,('tie','slur'))
        self.assertEqual(link.span.scope_ids,tuple(s.id for s in self.scopes))
    def test_wrong_owner_and_ambiguous_endpoint(self):
        s=(self.scopes[0],replace(self.scopes[1],part_id='Q'))
        read=read_native_arcs((self.arc,),self.heads,s,self.staves,document=self.doc,page=2)
        self.assertIsNone(read[0].preferred)
        h=replace(self.heads[0],positions=(self.heads[0].position,self.heads[0].position))
        read=read_native_arcs((self.arc,),(h,self.heads[1]),self.scopes,self.staves,document=self.doc,page=2)
        self.assertIsNone(read[0].preferred)
        self.assertEqual(len(read[0].left_candidates),2)
        self.assertEqual(len(read[0].right_candidates),1)
    def test_non_curve_and_unattached(self):
        bad=replace(self.arc,commands=self.arc.commands[:4])
        self.assertIsNone(filled_arc_ribbon(bad,10))
        read=read_native_arcs((self.arc,),self.heads[:1],self.scopes,self.staves,document=self.doc,page=2)
        self.assertIsNone(read[0].preferred)
