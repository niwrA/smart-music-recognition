import unittest
from smart_music_recognition.vector_rhythm import *
from smart_music_recognition.vector_shapes import VectorShapeMatch
from smart_music_recognition.vector_notes import place_vector_heads
from smart_music_recognition.vector_evidence import Rule,VectorStaff

def band(key,x,y,a,b,t=5):
    return PaintedPath(2,key,(("m",((x,y),)),("l",((a,b),)),("l",((a,b+t),)),("l",((x,y+t),)),("h",())),"nonzero")

def setup(direction="up",symbol="notehead.filled"):
    staff=VectorStaff(0,200,tuple(Rule(0,20+i*10,200,20+i*10,str(i),.6) for i in range(5)),10)
    if direction=="up":
        rules=(Rule(30,18,30,50,"a",.6),Rule(60,22,60,55,"b",.6),Rule(90,26,90,60,"c",.6))
        xs=[24,54,84]
    else:
        rules=(Rule(30,25,30,58,"a",.6),Rule(60,30,60,62,"b",.6),Rule(90,35,90,66,"c",.6))
        xs=[36,66,96]
    ys=(50,55,60) if direction=="up" else (25,30,35)
    heads=place_vector_heads([VectorShapeMatch(2,i+1,(x-6,y-4,x+6,y+4),"preferred",symbol,()) for i,(x,y) in enumerate(zip(xs,ys))],rules,[staff],page=2)
    return heads,[staff]

class VectorRhythmTests(unittest.TestCase):
    def test_primary_and_secondary_subset(self):
        heads,staff=setup()
        a=band(10,30,17,90,25);b=band(11,60,30,90,34)
        links=find_vector_beams([a,b],heads,staff,page=2)
        self.assertEqual(len(links),1)
        self.assertEqual(links[0].stems,("a","b","c"))
        self.assertEqual(links[0].secondary,((11,("b","c")),))

    def test_explicit_and_implicit_fill_closure(self):
        heads,staff=setup()
        a=band(10,30,17,90,25)
        from dataclasses import replace
        variants=(a,replace(a,commands=a.commands[:-1]),replace(a,commands=a.commands[:-1]+(("l",a.commands[0][1]),)),
                  replace(a,commands=a.commands[:-1]+(("l",a.commands[0][1]),("h",()))))
        for p in variants:
            self.assertEqual(find_vector_beams([p],heads,staff,page=2)[0].stems,("a","b","c"))
        bad=replace(a,commands=a.commands[:-1]+(("l",((35,35),)),("h",())))
        self.assertIsNone(beam_band(bad,10))
        compound=replace(a,commands=a.commands+a.commands)
        self.assertIsNone(beam_band(compound,10))

    def test_down_beam(self):
        heads,staff=setup("down")
        links=find_vector_beams([band(10,30,53,90,61)],heads,staff,page=2)
        self.assertEqual(len(links),1)
        self.assertEqual(links[0].direction,"down")

    def test_no_hairpins_hooks_or_hollow_association(self):
        heads,staff=setup()
        paths=[band(10,30,18,90,26,t=1), band(11,30,18,42,20),band(12,30,3,90,11)]
        self.assertEqual(find_vector_beams(paths,heads,staff,page=2),())
        hollow,staff=setup(symbol="notehead.open")
        self.assertEqual(find_vector_beams([band(10,30,18,90,26)],hollow,staff,page=2),())

    def test_self_crossing_polygon_is_not_band(self):
        p=PaintedPath(2,1,(("m",((10,20),)),("l",((40,25),)),("l",((40,20),)),("l",((10,25),)),("h",())),"nonzero")
        self.assertIsNone(beam_band(p,10))
