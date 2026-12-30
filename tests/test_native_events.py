import unittest
from dataclasses import replace
from fractions import Fraction as F
from test_glyph_relations import gm,staff,place
from test_vector_rhythm import band
from smart_music_recognition.native_events import *
from smart_music_recognition.glyph_relations import associate_glyph_marks,EventInterval
from smart_music_recognition.vector_notes import place_vector_heads
from smart_music_recognition.vector_rhythm import find_vector_beams
from smart_music_recognition.vector_evidence import Rule
from smart_music_recognition.pitch_context import Pitch

class NativeEventsTests(unittest.TestCase):
    def test_flag_chord_pitch_and_dots(self):
        heads=[gm(1,"notehead.filled",(20,26,32,34)),gm(2,"notehead.filled",(20,36,32,44))]
        hs=place_vector_heads(heads,[Rule(32,5,32,40,"up",.6)],[staff()],page=2,clefs={0:"treble-clef"})
        marks=[gm(3,"flag.eighth",(32,5,40,25),(32,5)),
               gm(4,"accidental.sharp",(10,18,17,42),(10,30)),
               gm(5,"dot.augmentation",(35,23,37,27),(35,25)),
               gm(6,"dot.augmentation",(35,43,37,47),(35,45))]
        rel=associate_glyph_marks(marks,hs,[staff()],page=2,event_intervals={0:[EventInterval(5,100,"fixture body")]})
        read=assemble_native_events(hs,rel,page=2)
        self.assertEqual(len(read.events),1)
        e=read.events[0]
        self.assertEqual(e.head_ids,(1,2))
        self.assertEqual(e.rhythm.durations,(F(3,4),))
        self.assertEqual(e.heads[0].pitch,Pitch("B",4,1))
        self.assertIsNone(e.heads[1].pitch.alter)
        self.assertEqual(read.unresolved_relations,())
        self.assertEqual(e.rhythm.flag_sources,(3,))
        self.assertEqual(e.rhythm.dot_sources,(5,6))

    def test_partial_dots_and_competing_accidental_abstain(self):
        hs=place([gm(1,"notehead.filled",(20,26,32,34)),gm(2,"notehead.filled",(20,36,32,44))],
                 [Rule(32,5,32,40,"up",.6)])
        marks=[gm(3,"dot.augmentation",(35,23,37,27),(35,25)),
               gm(4,"accidental.sharp",(10,18,17,42),(10,30)),
               gm(5,"accidental.natural",(11,18,17,42),(11,30))]
        rel=associate_glyph_marks(marks,hs,[staff()],page=2,event_intervals={0:[EventInterval(5,100,"fixture body")]})
        r=assemble_native_events(hs,rel,page=2)
        self.assertEqual(r.events[0].rhythm.durations,())
        self.assertTrue(r.events[0].heads[0].accidental_conflict)
        self.assertEqual(r.unresolved_relations,(3,4,5))

    def test_beam_is_lower_bound_not_exact_duration(self):
        matches=[gm(1,"notehead.filled",(18,36,30,44)),gm(2,"notehead.filled",(48,36,60,44)),
                 gm(3,"notehead.filled",(78,36,90,44))]
        hs=place(matches,[Rule(x,10,x,40,str(x),.6) for x in (30,60,90)])
        bs=find_vector_beams([band(10,30,10,90,10),band(11,60,18,90,18)],hs,[staff()],page=2)
        self.assertEqual(len(bs),1)
        e=assemble_native_events(hs,beams=bs,page=2).events
        self.assertEqual(e[0].rhythm.base_options,(F(1,2),F(1,4),F(1,8)))
        self.assertEqual(e[1].rhythm.base_options,(F(1,4),F(1,8)))
        self.assertEqual(e[1].rhythm.secondary_beams,(11,))
        self.assertEqual(e[0].rhythm.dots,(0,1))
        bad=replace(bs[0],heads=(1,2))
        r=assemble_native_events(hs,beams=[bad],page=2)
        self.assertEqual(r.unresolved_beams,(10,))
        self.assertTrue(all(not q.rhythm.durations for q in r.events))
        r=assemble_native_events(hs,beams=[bs[0],replace(bs[0],band=replace(bs[0].band,path=band(12,30,10,90,10)))],page=2)
        self.assertEqual(r.unresolved_beams,(10,12))
        self.assertTrue(all(not q.rhythm.durations for q in r.events))
        subset=tuple(replace(q,measure=0) for q in e[:2])
        self.assertEqual(native_monophonic_candidates(subset,F(1,2),scope_reference="fixture").status,"unresolved-beam-scope")

    def test_unflagged_and_hollow_and_unplaced(self):
        hs=place([gm(1,"notehead.filled",(20,26,32,34)),gm(2,"notehead.open",(60,26,72,34)),
                  gm(3,"notehead.whole",(100,26,114,34)),gm(4,"notehead.filled",(150,26,162,34))],
                 [Rule(32,5,32,30,"a",.6),Rule(72,5,72,30,"b",.6)])
        r=assemble_native_events(hs,page=2)
        self.assertEqual(r.events[0].rhythm.base_options,FILLED_BASES)
        self.assertEqual(r.events[1].rhythm.base_options,(F(2),))
        self.assertEqual(r.events[2].rhythm.base_options,(F(4),))
        self.assertEqual(r.unresolved_heads,(4,))

    def test_ambiguous_stem_blocks_whole_group(self):
        hs=place([gm(1,"notehead.filled",(20,26,32,34)),gm(2,"notehead.filled",(20,36,32,44))],
                 [Rule(32,5,32,40,"up",.6)])
        hs=(hs[0],replace(hs[1],positions=(hs[1].position,replace(hs[1].position,staff=1))))
        r=assemble_native_events(hs,page=2)
        self.assertFalse(r.events)
        self.assertEqual(r.unresolved_heads,(1,2))

    def test_measure_search_unique_and_ambiguous_and_truncation(self):
        hs=place([gm(1,"notehead.filled",(20,26,32,34)),gm(2,"notehead.filled",(70,26,82,34))],
                 [Rule(32,5,32,30,"a",.6),Rule(82,5,82,30,"b",.6)])
        events=tuple(replace(e,measure=0) for e in assemble_native_events(hs,page=2).events)
        with self.assertRaises(ValueError):native_monophonic_candidates(events,F(3),scope_reference="")
        with self.assertRaises(ValueError):native_monophonic_candidates(events[::-1],F(3),scope_reference="fixture")
        r=native_monophonic_candidates(events,F(3),scope_reference="complete fixture")
        self.assertEqual(r.status,"unique-bounded-candidate")
        self.assertEqual(r.paths[0].durations,(F(3,2),F(3,2)))
        self.assertEqual(native_monophonic_candidates(events,F(1),scope_reference="fixture").status,"ambiguous")
        self.assertEqual(native_monophonic_candidates(events,F(1),scope_reference="fixture",max_nodes=2).status,"truncated")
        self.assertEqual(native_monophonic_candidates(events,F(4),scope_reference="fixture").status,"no-complete-candidate")

    def test_negative_rhythm_evidence_requires_exact_coverage(self):
        hs=place([gm(1,"notehead.filled",(20,26,32,34))],[Rule(32,5,32,30,"a",.6)])
        e=replace(assemble_native_events(hs,page=2).events[0],measure=0)
        c=RhythmCoverage(2,0,0,(1,),None,True,True,"independent visual mark coverage")
        closed=apply_native_rhythm_coverage(e,c)
        self.assertEqual(closed.rhythm.durations,(F(1),))
        self.assertEqual(closed.rhythm.coverage_references,(c.reference,))
        self.assertEqual(len(e.rhythm.durations),8)
        with self.assertRaises(ValueError):apply_native_rhythm_coverage(e,replace(c,measure=1))
        conflict=replace(e,rhythm=replace(e.rhythm,conflicts=("fixture",)))
        self.assertEqual(apply_native_rhythm_coverage(conflict,c),conflict)
        positive=replace(e,rhythm=replace(e.rhythm,dots=(1,)))
        self.assertEqual(apply_native_rhythm_coverage(positive,c).rhythm.durations,(F(3,2),))

    def test_wrong_document_and_page(self):
        h=place([gm(1,"notehead.filled",(20,26,32,34))])
        with self.assertRaises(ValueError):assemble_native_events(h,page=3)
        bad=GlyphRelation(gm(3,"flag.eighth",(20,5,30,25),doc="2"*64),())
        with self.assertRaises(ValueError):assemble_native_events(h,[bad],page=2)

if __name__=="__main__":unittest.main()
