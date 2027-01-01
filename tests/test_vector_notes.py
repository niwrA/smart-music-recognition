import unittest
from smart_music_recognition.vector_notes import place_vector_heads, shared_stems
from smart_music_recognition.vector_evidence import Rule,VectorStaff,BarBoundary
from smart_music_recognition.vector_shapes import VectorShapeMatch


def staff(top=10, prefix="s"):
    lines=tuple(Rule(0,top+i*10,200,top+i*10,f"{prefix}{i}",.6) for i in range(5))
    return VectorStaff(0,200,lines,10)


def match(id,x,y,symbol="notehead.filled",status="preferred",page=1):
    return VectorShapeMatch(page,id,(x-6,y-4,x+6,y+4),status,symbol,())


class VectorNotesTests(unittest.TestCase):
    def test_staff_step_and_confirmed_clef(self):
        s=staff()
        a=match(1,30,25)
        b=match(2,30,27.5)
        c=match(3,30,25,"rest.quarter")
        heads=place_vector_heads([a,b,c],s.lines,[s],page=1,clefs={0:"treble-clef"})
        self.assertEqual(len(heads),2)
        p=heads[0].position
        self.assertEqual((p.staff,p.step,p.pitch.letter,p.pitch.octave,p.pitch.alter),(0,3,"C",5,None))
        self.assertEqual(heads[1].positions,())
        self.assertIsNone(place_vector_heads([a],s.lines,[s],page=1)[0].position.pitch)

    def test_ledgers_required_and_intervening(self):
        s=staff()
        a=match(1,30,65)
        b=match(2,30,70)
        near=Rule(20,60,40,60,"ledger1",.6)
        far=Rule(20,70,40,70,"ledger2",.6)
        self.assertEqual(place_vector_heads([a,b],s.lines,[s],page=1)[0].positions,())
        h=place_vector_heads([a,b],[*s.lines,near],[s],page=1)
        self.assertEqual(h[0].position.ledgers,(near,))
        self.assertEqual(h[1].positions,())
        h=place_vector_heads([b],[far],[s],page=1)
        self.assertEqual(h[0].positions,())
        h=place_vector_heads([b],[far,near],[s],page=1)
        self.assertEqual(h[0].position.step,12)
        self.assertEqual(h[0].position.ledgers,(near,far))

    def test_competing_staff_assignments(self):
        a,b=staff(),staff(70,"b")
        r=Rule(20,60,40,60,"ledger",.5)
        h=place_vector_heads([match(1,30,60)],(r,),[a,b],page=1)[0]
        self.assertIsNone(h.position)
        self.assertEqual([(p.staff,p.step) for p in h.positions],[(0,10),(1,-2)])

    def test_stem_geometry_and_chord(self):
        s=staff()
        up=Rule(36,5,36.6,40,"up",.6)
        down=Rule(54,30,54.6,65,"down",.6)
        heads=place_vector_heads([match(1,30,30),match(2,30,40),match(3,60,30),
                                  match(4,30,30,"notehead.whole")],
                                 [up,down],[s],page=1)
        self.assertEqual([x.position.stems[0].direction for x in heads[:3]],["up","up","down"])
        self.assertEqual(heads[3].position.stems,())
        self.assertEqual(shared_stems(heads)[0].heads,(1,2))
        opposing=Rule(24,30,24.6,65,"opposing",.6)
        heads=place_vector_heads([match(1,30,30),match(2,30,40)],[up,opposing],[s],page=1)
        self.assertEqual(len(heads[0].position.stems),2)
        self.assertEqual(shared_stems(heads),())

    def test_long_stem_needs_terminal_anchor_and_no_cross_staff(self):
        s=staff()
        long=Rule(36,5,36.6,70,"long",.6)
        ledger1=Rule(20,60,40,60,"ledger1",.6)
        ledger2=Rule(20,70,40,70,"ledger2",.6)
        h=place_vector_heads([match(1,30,30)],[long],[s],page=1)
        self.assertEqual(h[0].position.stems,())
        h=place_vector_heads([match(1,30,30),match(2,30,70)],[long,ledger1,ledger2],[s],page=1)
        self.assertEqual(shared_stems(h)[0].heads,(1,2))
        lower=staff(70,"b")
        h=place_vector_heads([match(1,30,30),match(2,30,70)],[long,ledger1,ledger2],[s,lower],page=1)
        self.assertEqual(h[0].position.stems,())
        self.assertEqual(shared_stems(h),())

    def test_displaced_second_requires_existing_adjacent_anchor(self):
        s=staff()
        up=Rule(36,5,36.6,40,"up",.6)
        anchor=match(1,30,40)
        displaced=match(2,42,35)
        unrelated=match(3,42,30)
        h=place_vector_heads([anchor,displaced,unrelated],[up],[s],page=1)
        self.assertEqual(h[1].position.stems[0].anchor_heads,(1,))
        self.assertEqual(h[2].position.stems,())
        self.assertEqual(shared_stems(h)[0].heads,(2,1))
        self.assertEqual(place_vector_heads([displaced],[up],[s],page=1)[0].position.stems,())

    def test_measure_and_bar_rejection(self):
        s=staff()
        bar=Rule(36,10,36,50,"bar",.6)
        other=Rule(76,4,76,35,"stem",.6)
        bs=(BarBoundary(0,(),"left-edge"),BarBoundary(36,(bar,),"internal"),BarBoundary(200,(),"right-edge"))
        h=place_vector_heads([match(1,30,30),match(2,70,35)],[bar,other],[s],page=1,boundaries={0:bs})
        self.assertIsNone(h[0].position.measure)
        self.assertEqual(h[0].position.stems,())
        self.assertEqual(h[1].position.measure,1)
        self.assertEqual(h[1].position.stems[0].rule,other)
        self.assertEqual(place_vector_heads([match(1,30,30)],[bar],[s],page=1)[0].position.stems,())

    def test_unreviewed_and_mixed_page_evidence(self):
        s=staff()
        self.assertEqual(place_vector_heads([match(1,30,30,status="ambiguous")],[],[s],page=1),())
        with self.assertRaises(ValueError):place_vector_heads([match(1,30,30,page=2)],[],[s],page=1)
        with self.assertRaises(ValueError):place_vector_heads([match(1,30,30),match(1,30,40)],[],[s],page=1)


if __name__=="__main__":
    unittest.main()

class ExtendedLedgerTests(unittest.TestCase):
    def test_displaced_whole_pair_supports_full_wide_ledger(self):
        s=staff()
        # Two adjacent steps above staff and near-touching heads, each
        # centered in its own column. Actual wide ledger spans both.
        a=VectorShapeMatch(1,1,(30,-9,48,1),"preferred","notehead.whole",())
        b=VectorShapeMatch(1,2,(47,-14,65,-4),"preferred","notehead.whole",())
        # centers -4, -9 -> residual .1 to steps -3,-4.
        wide=Rule(26,0,69,0,"wide",.6)
        upper=Rule(43,-10,69,-10,"upper",.6)
        bounds={0:(BarBoundary(0,(),"left"),BarBoundary(200,(),"right"))}
        hs=place_vector_heads([a,b],[wide,upper],[s],page=1,boundaries=bounds)
        self.assertEqual([h.position.step for h in hs],[-3,-4])
        self.assertEqual([tuple(r.source for r in h.position.ledgers) for h in hs],
                         [("wide",),("wide","upper")])
        self.assertIsNone(place_vector_heads([a],[wide,upper],[s],page=1,boundaries=bounds)[0].position)
        self.assertTrue(all(h.position is None for h in place_vector_heads([a,b],[wide,upper],[s],page=1)))

    def test_wide_ledger_with_incompatible_geometry_abstains(self):
        a=VectorShapeMatch(1,1,(30,-9,48,1),"preferred","notehead.whole",())
        b=VectorShapeMatch(1,2,(47,-14,65,-4),"preferred","notehead.whole",())
        s=staff();bounds={0:(BarBoundary(0,(),"left"),BarBoundary(200,(),"right"))}
        for r in (Rule(20,0,69,0,"wide",.6),Rule(26,0,69,0,"wide",4),Rule(26,1.8,69,1.8,"wide",.6)):
            self.assertTrue(all(h.position is None for h in place_vector_heads([a,b],[r],[s],page=1,boundaries=bounds)))
