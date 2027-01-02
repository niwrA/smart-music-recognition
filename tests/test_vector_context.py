import unittest
from smart_music_recognition.vector_context import *
from smart_music_recognition.vector_notes import place_vector_heads
from smart_music_recognition.vector_shapes import PaintedPath, ReviewedPath, VectorShapeMatch
from smart_music_recognition.vector_evidence import Rule,VectorStaff
from smart_music_recognition.pitch_context import staff_pitch


def staff(top=10,prefix="staff"):
    return VectorStaff(0,200,tuple(Rule(0,top+i*10,200,top+i*10,prefix+str(i),.6) for i in range(5)),10)

def reference(symbol,clef,key,y,sf):
    # Original independent geometric stand-in, not a copied clef glyph.
    p=PaintedPath(1,key,(("m",((5,y-8),)),("l",((15,y-8),)),("l",((9,y+8),)),("h",())),"nonzero")
    return ClefReference.from_staff(ReviewedPath(symbol,p,10,"original fixture"),clef,sf)

def target(ref,key,x,y,status="preferred"):
    return VectorShapeMatch(2,key,(x,y-8,x+10,y+8),status,
        ref.reviewed.symbol if status=="preferred" else None,
        ((ref.reviewed.symbol,0,1,ref.reviewed.path.operation_id),))

class VectorContextTests(unittest.TestCase):
    def test_scoped_g_f_c_and_diatonic_pitch(self):
        staves=(staff(),staff(90,"b"),staff(170,"c"))
        refs=(reference("clef.g","treble-clef",1,28,staves[0]),
              reference("clef.f","bass-clef",2,106,staves[1]),
              reference("clef.c","alto-clef",3,190,staves[2]))
        matches=[target(r,i+1,7,y) for i,(r,y) in enumerate(zip(refs,(28,106,190)))]
        contexts=locate_vector_clefs(matches,staves,refs,page=2)
        self.assertEqual([c.preferred.clef for c in contexts],["treble-clef","bass-clef","alto-clef"])
        heads=place_vector_heads([VectorShapeMatch(2,10,(50,186,62,194),"preferred","notehead.open",())],
                                  (),staves,page=2)
        p=apply_opening_pitch_context(heads,contexts)[0].position.pitch
        self.assertEqual((p.letter,p.octave,p.alter),("C",4,None))
        self.assertEqual((staff_pitch("tenor-clef",2).letter,staff_pitch("tenor-clef",2).octave),("C",4))

    def test_wrong_line_unknown_and_later_change_barrier(self):
        s=staff()
        ref=reference("clef.c","alto-clef",1,30,s)
        wrong=target(ref,1,7,20)
        self.assertIsNone(locate_vector_clefs([wrong],[s],[ref],page=2)[0].preferred)
        opening=target(ref,1,7,30);change=target(ref,2,70,20)
        c=locate_vector_clefs([opening,change],[s],[ref],page=2)
        self.assertEqual(c[0].barriers,(change,))
        heads=place_vector_heads([VectorShapeMatch(2,10,(50,26,62,34),"preferred","notehead.open",()),
                                  VectorShapeMatch(2,11,(100,26,112,34),"preferred","notehead.open",())],(),[s],page=2)
        h=apply_opening_pitch_context(heads,c)
        self.assertIsNotNone(h[0].position.pitch)
        self.assertIsNone(h[1].position.pitch)

    def test_ambiguous_opening_does_not_propagate(self):
        s=staff();ref=reference("clef.g","treble-clef",1,28,s)
        a=target(ref,1,7,28);b=target(ref,2,18,28,status="ambiguous")
        c=locate_vector_clefs([a,b],[s],[ref],page=2)[0]
        self.assertIsNone(c.preferred)
        self.assertEqual(c.barriers,(b,))
