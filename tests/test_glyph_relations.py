import unittest
from smart_music_recognition.glyph_relations import *
from smart_music_recognition.glyph_evidence import GlyphKey,GlyphOccurrence
from smart_music_recognition.vector_evidence import Rule
from smart_music_recognition.vector_notes import place_vector_heads

DOC="1"*64
def gm(id,label,box,origin=None,page=2,doc=DOC):
    x,y,a,b=box
    o=GlyphOccurrence(page,id,GlyphKey(doc,1,id),"Synthetic",None,
                      origin or (x,(y+b)/2),40,40)
    return GlyphMatch(o,"preferred",label,(),box)

def staff():
    return VectorStaff(0,200,tuple(Rule(0,10+i*10,200,10+i*10,"line"+str(i),.6) for i in range(5)),10)

def place(matches,rules=()):
    return place_vector_heads(matches,rules,[staff()],page=2)

class GlyphRelationTests(unittest.TestCase):
    def test_up_and_down_flags_shared_stem(self):
        heads=[gm(1,"notehead.filled",(20,26,32,34)),gm(2,"notehead.filled",(20,36,32,44)),
               gm(3,"notehead.filled",(80,26,92,34))]
        rules=[Rule(32,5,32,40,"up",.6),Rule(80,30,80,65,"down",.6)]
        marks=[gm(4,"flag.eighth",(32,5,40,25),(32,5)),
               gm(5,"flag.sixteenth",(80,40,88,65),(80,65)),
               gm(6,"flag.eighth",(100,5,108,25),(100,5))]
        rel=associate_glyph_marks(marks,place(heads,rules),[staff()],page=2)
        self.assertEqual(rel[0].preferred.head_ids,(1,2))
        self.assertEqual(rel[1].preferred.stem,"down")
        self.assertEqual(rel[2].status,"unresolved")
        rel=associate_glyph_marks(marks,place(heads,rules),[staff()],page=2,beamed_stems=["up"])
        self.assertEqual(rel[0].conflict,"beam-and-flag")
        self.assertIsNone(rel[0].preferred)

    def test_accidental_and_dot_body_scope(self):
        h=gm(1,"notehead.filled",(40,26,52,34))
        sharp=gm(2,"accidental.sharp",(30,18,37,42),(30,30))
        dot=gm(3,"dot.augmentation",(55,23,57,27),(55,25))
        marks=[sharp,dot]
        self.assertTrue(all(r.status=="unresolved" for r in associate_glyph_marks(marks,place([h]),[staff()],page=2)))
        body={0:[EventInterval(28,100,"confirmed fixture body")]}
        rel=associate_glyph_marks(marks,place([h]),[staff()],page=2,event_intervals=body)
        self.assertTrue(all(r.preferred.head_ids==(1,) for r in rel))
        self.assertEqual(rel[0].preferred.interval_reference,"confirmed fixture body")
        rel=associate_glyph_marks(marks,place([h]),[staff()],page=2,event_intervals={0:[EventInterval(38,100,"header excluded")]})
        self.assertEqual(rel[0].status,"unresolved")
        self.assertEqual(rel[1].status,"preferred")
        # A confirmed bar boundary may not be crossed.
        rel=associate_glyph_marks(marks,place([h]),[staff()],page=2,event_intervals={0:[EventInterval(28,39,"first"),EventInterval(39,100,"second")]})
        self.assertEqual(rel[0].status,"unresolved")

    def test_competing_heads_and_mark_ownership(self):
        a=gm(1,"notehead.filled",(40,26,52,34));b=gm(2,"notehead.filled",(50,26,62,34))
        sharp=gm(3,"accidental.sharp",(30,18,37,42),(30,30))
        natural=gm(4,"accidental.natural",(31,20,37,40),(31,30))
        body={0:[EventInterval(0,100,"fixture")]}
        rel=associate_glyph_marks([sharp],place([a,b]),[staff()],page=2,event_intervals=body)[0]
        self.assertEqual(rel.status,"ambiguous")
        rel=associate_glyph_marks([sharp,natural],place([a]),[staff()],page=2,event_intervals=body)
        self.assertTrue(all(r.conflict=="competing-marks" for r in rel))

    def test_ambiguous_head_placement_is_not_silently_discarded(self):
        from dataclasses import replace
        a=place([gm(1,"notehead.filled",(40,26,52,34))])[0]
        a=replace(a,positions=(a.position,replace(a.position,staff=1)))
        sharp=gm(2,"accidental.sharp",(30,18,37,42),(30,30))
        body={0:[EventInterval(0,100,"fixture")]}
        rel=associate_glyph_marks([sharp],[a],[staff(),staff()],page=2,event_intervals=body)[0]
        self.assertEqual(rel.conflict,"ambiguous-head-placement")
        self.assertIsNone(rel.preferred)

    def test_wrong_pitch_and_articulation_not_dot(self):
        h=gm(1,"notehead.filled",(40,26,52,34))
        wrong=gm(2,"accidental.flat",(30,23,37,47),(30,35))
        art=gm(3,"articulation.staccato",(55,23,57,27),(55,25))
        dot=gm(4,"dot.augmentation",(55,18,57,22),(55,20))
        rel=associate_glyph_marks([wrong,art,dot],place([h]),[staff()],page=2,event_intervals={0:[EventInterval(0,100,"fixture")]})
        self.assertEqual([r.status for r in rel],["unresolved","unresolved"])

    def test_scope_validation(self):
        h=gm(1,"notehead.filled",(40,26,52,34))
        with self.assertRaises(ValueError):
            associate_glyph_marks([gm(2,"flag.eighth",(10,10,20,30),doc="2"*64)],place([h]),[staff()],page=2)
        with self.assertRaises(ValueError):
            associate_glyph_marks([],place([h]),[staff()],page=2,event_intervals={0:[EventInterval(0,100,"a"),EventInterval(90,110,"b")]})

class GlyphClefTests(unittest.TestCase):
    def test_native_glyph_clef_context(self):
        from smart_music_recognition.glyph_evidence import ReviewedGlyph,FrozenGlyphProfile
        from smart_music_recognition.recognition_profile import EngravingScope
        from smart_music_recognition.vector_context import ClefReference,locate_vector_clefs,apply_opening_pitch_context
        from dataclasses import replace
        sf=staff()
        train=gm(90,"clef.g",(5,1,16,56),origin=(5,30),page=1)
        review=ReviewedGlyph("clef.g",train.occurrence,10,"fixture",train.box)
        ref=ClefReference.from_staff(review,"treble-clef",sf)
        scope=EngravingScope("fixture","normal")
        bank=FrozenGlyphProfile(scope,[review])
        m=bank.match(replace(train.occurrence,page=2,operation_id=100),10,scope=scope)
        contexts=locate_vector_clefs([m],[sf],[ref],page=2)
        self.assertEqual(contexts[0].preferred.clef,"treble-clef")
        head=gm(1,"notehead.filled",(40,26,52,34))
        h=apply_opening_pitch_context(place([head]),contexts)[0]
        self.assertEqual((h.position.pitch.letter,h.position.pitch.octave,h.position.pitch.alter),("B",4,None))
        unresolved=replace(m,box=None)
        self.assertIsNone(locate_vector_clefs([unresolved],[sf],[ref],page=2)[0].preferred)

class CompleteChordDotTests(unittest.TestCase):
    def read(self,marks,extra_heads=()):
        hs=[gm(1,"notehead.open",(40,26,52,34)),
            gm(2,"notehead.open",(40,36,52,44))]
        hs+=list(extra_heads)
        placed=place(hs,[Rule(52,5,52,40,"shared",.6)])
        from dataclasses import replace
        placed=tuple(replace(h,positions=tuple(replace(p,measure=0) for p in h.positions)) for h in placed)
        return associate_glyph_marks(marks,placed,[staff()],page=2,
                   event_intervals={0:[EventInterval(10,100,"fixture body")]})

    def test_complete_joint_assignment_preserves_alternatives(self):
        a=gm(4,"dot.augmentation",(55,33,57,37))
        b=gm(5,"dot.augmentation",(55,23,57,27))
        rows=self.read([a,b])
        self.assertEqual([r.preferred.head_ids for r in rows],[(2,),(1,)])
        self.assertEqual({c.head_ids for c in rows[0].prior_candidates},{(1,),(2,)})
        self.assertEqual(rows[0].resolution,"unique-complete-chord-dot-assignment")

    def test_missing_or_multiple_complete_matchings_abstain(self):
        a=gm(4,"dot.augmentation",(55,33,57,37))
        self.assertIsNone(self.read([a])[0].preferred)
        b=gm(5,"dot.augmentation",(58,33,60,37))
        self.assertTrue(all(r.preferred is None for r in self.read([a,b])))

    def test_external_head_rival_prevents_joint_resolution(self):
        a=gm(4,"dot.augmentation",(55,33,57,37))
        b=gm(5,"dot.augmentation",(55,23,57,27))
        rows=self.read([a,b],(gm(3,"notehead.whole",(38,31,50,39)),))
        self.assertIsNone(rows[0].preferred)

class DisplacedAccidentalTests(unittest.TestCase):
    def test_long_gap_requires_supported_displaced_columns(self):
        from smart_music_recognition.vector_evidence import BarBoundary
        hs=[gm(1,"notehead.whole",(30,-9,48,1)),gm(2,"notehead.whole",(47,-14,65,-4)),
            gm(3,"notehead.whole",(47,10,65,20))]
        rs=(Rule(26,0,69,0,"wide",.6),Rule(43,-10,69,-10,"upper",.6))
        s=staff();bounds={0:(BarBoundary(0,(),"left"),BarBoundary(200,(),"right"))}
        a=gm(4,"accidental.sharp",(20,3,29,27),(20,15))
        def read(hs,rs):
            h=place_vector_heads(hs,rs,[s],page=2,boundaries=bounds)
            return associate_glyph_marks([a],h,[s],page=2,
                         event_intervals={0:[EventInterval(10,100,"fixture body")]})[0]
        self.assertEqual(read(hs,rs).preferred.head_ids,(3,))
        self.assertIsNone(read(hs[1:],rs).preferred)
        self.assertIsNone(read(hs,rs[1:]).preferred)
