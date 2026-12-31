import unittest
from dataclasses import replace
from types import SimpleNamespace
import test_native_arcs as arc_fixtures
from smart_music_recognition.native_linear_connections import read_linear_connections

class LinearConnectionTests(unittest.TestCase):
    def setUp(self):
        f=arc_fixtures.ArcTests();f.setUp()
        self.scopes=f.scopes;self.staves=f.staves;self.doc=f.doc
        h,g=f.heads
        # A descending notehead with a line joining the centers when
        # extrapolated, but not touching either head.
        m=replace(g.match,box=(70,46,82,54))
        self.heads=(h,replace(g,match=m,positions=(replace(g.position,step=g.position.step+2),)))
        self.stroke=('line:4',((35,41.8),(67,48.2)),1)
    def read(self,strokes=None,heads=None,scopes=None):
        return read_linear_connections((self.stroke,) if strokes is None else strokes,
                  self.heads if heads is None else heads,self.scopes if scopes is None else scopes,
                  self.staves,document=self.doc,page=2)
    def test_connector_and_span(self):
        r=self.read();self.assertEqual(len(r),1)
        self.assertEqual(r[0].span.scope_ids,tuple(s.id for s in self.scopes))
        self.assertEqual(r[0].span.role,'unresolved-linear-connection')
    def test_not_horizontal_or_beam_or_too_thick(self):
        self.assertFalse(self.read((('line:4',((35,40),(67,40)),1),)))
        self.assertFalse(self.read((('line:4',((35,20),(67,26)),1),)))
        self.assertFalse(self.read((('line:4',self.stroke[1],3),)))
    def test_part_and_placement_ambiguity(self):
        self.assertFalse(self.read(scopes=(self.scopes[0],replace(self.scopes[1],part_id='Q'))))
        h,g=self.heads
        self.assertFalse(self.read(heads=(replace(h,positions=(h.position,h.position)),g)))
    def test_structural_rule_not_claimed(self):
        self.assertFalse(self.read(scopes=(replace(self.scopes[0],structural_rules=('line:4',)),self.scopes[1])))
