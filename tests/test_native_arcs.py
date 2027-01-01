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

    def test_long_baseline_and_steep_rotated_ribbon(self):
        from math import cos,sin,pi
        def transform(fn):
            return replace(self.arc,commands=tuple((op,tuple(fn(x,y) for x,y in pts))
                           for op,pts in self.arc.commands))
        long=transform(lambda x,y: (26+10*(x-26),y))
        self.assertIsNotNone(filled_arc_ribbon(long,10))
        self.assertIsNone(filled_arc_ribbon(transform(lambda x,y:(26+15*(x-26),y)),10))
        angle=pi/3
        steep=transform(lambda x,y:(26+(x-26)*cos(angle)-(y-32)*sin(angle),
                                   32+(x-26)*sin(angle)+(y-32)*cos(angle)))
        ribbon=filled_arc_ribbon(steep,10)
        self.assertIsNotNone(ribbon)
        self.assertEqual(ribbon.side,-1)
        # Its endpoints are ordered but its controls need not be monotone
        # along the page x axis. A broad crossing/cap still fails.
        bad=replace(steep,commands=steep.commands[:2]+(('l',((150,150),)),)+steep.commands[3:])
        self.assertIsNone(filled_arc_ribbon(bad,10))

    def test_inward_whole_head_edges_require_same_written_step(self):
        def transform(x,y):return 37+(x-26)*28/50,y+8
        arc=replace(self.arc,commands=tuple((op,tuple(transform(x,y) for x,y in pts))
                    for op,pts in self.arc.commands))
        heads=tuple(replace(h,match=replace(h.match,preferred='notehead.whole')) for h in self.heads)
        read=read_native_arcs((arc,),heads,self.scopes,self.staves,document=self.doc,page=2)
        self.assertEqual(read[0].preferred.alternatives,('tie','slur'))
        other=replace(heads[1],positions=(replace(heads[1].position,step=heads[1].position.step+1),))
        read=read_native_arcs((arc,),(heads[0],other),self.scopes,self.staves,document=self.doc,page=2)
        self.assertIsNone(read[0].preferred)
        read=read_native_arcs((arc,),self.heads,self.scopes,self.staves,document=self.doc,page=2)
        self.assertIsNone(read[0].preferred)

    def test_stemmed_inward_edge_and_competing_placements(self):
        from smart_music_recognition.vector_evidence import Rule
        h=place([gm(1,'notehead.filled',(20,36,32,44))],[Rule(32,5,32,40,'stem',.6)])[0]
        h=replace(h,positions=(replace(h.position,measure=0),))
        # Left endpoint x=37, i.e. half a staff space past the head edge.
        arc=replace(self.arc,commands=tuple((op,tuple((37+(x-26)*39/50,y) for x,y in pts))
                    for op,pts in self.arc.commands))
        read=read_native_arcs((arc,),(h,self.heads[1]),self.scopes,self.staves,document=self.doc,page=2)
        self.assertIsNotNone(read[0].preferred)
        amb=replace(h,positions=(h.position,h.position))
        read=read_native_arcs((arc,),(amb,self.heads[1]),self.scopes,self.staves,document=self.doc,page=2)
        self.assertIsNone(read[0].preferred)
