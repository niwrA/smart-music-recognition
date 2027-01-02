import unittest
from smart_music_recognition.vector_evidence import Rule, detect_vector_staffs, paired_bar_boundaries, page_rules

def h(y,i,x0=20,x1=280):
    return Rule(x0,y-.1,x1,y+.1,f"h{i}",.2)
def v(x,y0,y1,i,w=.3):
    return Rule(x-w/2,y0,x+w/2,y1,f"v{i}",w)

class VectorEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.rules=[h(y,i) for i,y in enumerate([20,24,28,32,36,64,68,72,76,80])]
    def test_exact_lattices_and_pair_boundaries(self):
        rules=self.rules+[h(24,99),v(20,0,100,0),v(90,20,80,1),v(160,20,80,2),v(162,20,80,3),v(280,20,80,4),v(120,20,36,5),v(130,30,70,6)]
        a,b=detect_vector_staffs(rules,300)
        self.assertEqual((a.top,b.bottom,a.spacing),(20,80,4))
        boundaries=paired_bar_boundaries(rules,a,b)
        self.assertEqual([x.role for x in boundaries],["left-edge","internal","internal","right-edge"])
        self.assertEqual(len(boundaries[2].rules),2)
        self.assertEqual(boundaries[2].x,161)
    def test_ambiguous_six_line_group_abstains(self):
        self.assertEqual(detect_vector_staffs([h(y,i) for i,y in enumerate(range(20,44,4))],300),())
    def test_short_fragment_does_not_create_lattice(self):
        self.assertEqual(detect_vector_staffs([h(y,i,x1=45) for i,y in enumerate(range(20,40,4))],300),())
    def test_incompatible_staffs(self):
        a,b=detect_vector_staffs(self.rules,300)
        with self.assertRaises(ValueError):paired_bar_boundaries(self.rules,b,a)
    def test_adapter_dark_filled_or_stroked_only(self):
        class P:
            rects=[dict(x0=10,x1=200,top=20,bottom=20.2,fill=True,non_stroking_color=0),dict(x0=10,x1=200,top=24,bottom=24.2,fill=True,non_stroking_color=1)]
            lines=[dict(x0=10,x1=200,top=28,bottom=28,stroke=True,stroking_color=(0,0,0),linewidth=.2),dict(x0=10,x1=200,top=32,bottom=32,stroke=False,stroking_color=0)]
        self.assertEqual([r.source for r in page_rules(P())],["rect:0","line:0"])
