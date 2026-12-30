import unittest,tempfile,zipfile
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from test_glyph_relations import gm,staff
from smart_music_recognition.native_events import NativeEvent,NativeHead,WrittenRhythm
from smart_music_recognition.native_score import *
from smart_music_recognition.native_export import *
from smart_music_recognition.native_parity import *
from smart_music_recognition.native_coverage import *
from smart_music_recognition.native_opening import *
from smart_music_recognition.vector_context import ClefCandidate,ClefContext
from smart_music_recognition.polyphonic_evaluation import musicxml_poly_measure

def event(i,staff,x,letter="C",duration=F(1),octave=4):
    h=NativeHead(i,0,Pitch(letter,octave,0),None,(),False)
    r=WrittenRhythm((duration,),(0,),"fixture",(),(),(),(),())
    return NativeEvent(2,staff,0,x,(h,),str(i),"up",r)

def rest(i,staff,x,duration=F(1)):
    r=WrittenRhythm((duration,),(0,),"rest-glyph",(),(),(),(),())
    return NativeEvent(2,staff,0,x,(),None,None,r,i,"rest.quarter","fixture")

class NativePipelineTests(unittest.TestCase):
    def setUp(self):
        self.map=StaffOwnership((StaffBinding(2,0,0,"B",1,"bandoneon fixture"),
                      StaffBinding(2,0,1,"P",1,"piano RH fixture"),
                      StaffBinding(2,0,2,"P",2,"piano LH fixture")))
        self.voices=(VoiceSpec("1",(1,),F(2)),VoiceSpec("2",(2,),F(2)))
        self.events=(event(1,1,20,"C"),event(2,2,20,"E"),
                     rest(3,1,40),event(4,2,40,"F"))
        self.cols=((source_id(self.events[0]),source_id(self.events[1])),
                   (source_id(self.events[2]),source_id(self.events[3])))
    def resolve(self,events=None,columns=None):
        return resolve_native_parallel(self.events if events is None else events,self.map,
                 part_id="P",measure_number="1",voices=self.voices,scope_reference="complete fixture",
                 spacing=10,columns=self.cols if columns is None else columns)
    def test_owner_fence_and_parallel_rhythm(self):
        r=self.resolve()
        self.assertEqual(r.status,"complete-candidate")
        self.assertEqual([(e.voice,e.onset,e.duration) for e in r.measure.events],
                         [("1",F(0),F(1)),("2",F(0),F(1)),("1",F(1),F(1)),("2",F(1),F(1))])
        bad=(replace(self.events[0],staff=0),)+self.events[1:]
        with self.assertRaises(ValueError):self.resolve(bad)
        with self.assertRaises(ValueError):StaffOwnership(self.map.bindings+(StaffBinding(2,0,0,"P",3,"bad"),))
        auto=resolve_native_parallel(self.events,self.map,part_id="P",measure_number="1",voices=self.voices,
                                 scope_reference="fixture",spacing=10)
        self.assertEqual(auto.status,"geometry-candidate")
        with self.assertRaises(ValueError):validate_part_measure(auto.measure)
        self.assertIsNone(propose_onset_columns((self.events[0],replace(self.events[1],x=23)),10))
    def test_export_and_roundtrip_parity(self):
        r=self.resolve().measure
        p=ExportPart("P","Pno.",("treble-clef","bass-clef"),0,(2,4),(r,))
        kwargs=dict(measure_numbers=("1",),expected_part_ids=("P",),scope_reference="complete original fixture")
        with tempfile.TemporaryDirectory() as d:
            xml=Path(d)/"score.musicxml";mxl=Path(d)/"score.mxl"
            write_native_score(xml,(p,),**kwargs);write_native_score(mxl,(p,),**kwargs)
            ref=musicxml_poly_measure(xml,part_id="P",measure_number="1")
            self.assertTrue(compare_polyphonic(ref,owned_poly_events(r)).exact_measure)
            aligned=compare_aligned_files(xml,mxl,parts=(PartAlignment("P","P"),),
                    measure_pairs=(("1","1"),),alignment_basis="same original fixture")
            self.assertTrue(aligned[0].comparison.per_part[0][1].exact_measure)
            with self.assertRaises(ValueError):
                compare_aligned_files(xml,mxl,parts=(PartAlignment("P","P"),),
                    measure_pairs=(("1","1"),("1","2")),alignment_basis="invalid duplicate")
            with zipfile.ZipFile(mxl) as z:
                self.assertEqual(z.read("score.musicxml"),xml.read_bytes())
                self.assertEqual(z.namelist()[0],"mimetype")
        with self.assertRaises(ValueError):musicxml_bytes((p,),**{**kwargs,"expected_part_ids":("B","P")})
        with self.assertRaises(ValueError):musicxml_bytes((p,),**{**kwargs,"measure_numbers":("1","2")})
        bad=replace(r,events=(replace(r.events[0],pitches=(Pitch("C",4,None),)),)+r.events[1:])
        with self.assertRaises(ValueError):musicxml_bytes((replace(p,measures=(bad,)),),**kwargs)
    def test_cross_part_parity_diagnostic(self):
        e=PolyEvent("1",F(0),F(2),(PolyHead(1,Pitch("G",4,0)),))
        r=compare_owned_parts({"B":(e,),"P":()},{"B":(),"P":(e,)})
        self.assertEqual((r.exact_owned_heads,r.exact_heads_ignoring_part,r.part_disagreement_candidates),(0,1,1))
    def test_exact_coverage_cannot_hide_unknown_or_coarse_masks(self):
        im=np.zeros((20,20),bool);im[5:9,5:9]=True
        a=audit_ink_coverage(im,im,source_inventory=("glyph:1",),accounted_sources=("glyph:1",),reference="fixture")
        self.assertFalse(a.eligible)
        a=audit_ink_coverage(im,im,source_inventory=("glyph:1","glyph:2"),accounted_sources=("glyph:1",),exact_masks=True,reference="fixture")
        self.assertEqual(a.unresolved_sources,("glyph:2",))
        observed=im.copy();observed[14,14]=True
        a=audit_ink_coverage(observed,im,source_inventory=("glyph:1",),accounted_sources=("glyph:1",),exact_masks=True,reference="fixture")
        self.assertFalse(a.eligible);self.assertEqual(a.residual_boxes,((14,14,15,15),))
        a=audit_ink_coverage(im,im,source_inventory=("glyph:1",),accounted_sources=("glyph:1",),exact_masks=True,reference="fixture")
        self.assertTrue(event_rhythm_coverage(self.events[0],a,scope_reference="complete local fixture").dots_complete)
    def test_coarse_inventory_retains_unlocated_and_residual(self):
        im=np.zeros((20,20),bool);im[2:4,2:4]=True;im[15,16]=True
        a=audit_box_coverage(im,(("a",(1,1,6,6)),("b",None)),accounted_sources=("a","b"),reference="fixture")
        self.assertEqual(a.unresolved_sources,("b",))
        self.assertEqual(a.unexplained_pixels,1)
        self.assertFalse(a.eligible)
    def test_opening_candidates_preserve_body_accidental_and_unknown_meter(self):
        sf=staff();clef=gm(90,"clef.g",(5,1,16,56),(5,30))
        ctx=ClefContext(0,(ClefCandidate(0,"treble-clef",clef,0.,1,1),),(),())
        sharp=gm(1,"accidental.sharp",(20,2,26,18),(20,10))
        head=gm(2,"notehead.filled",(50,26,62,34))
        r=propose_native_opening([clef,sharp,head],sf,ctx,page=2)
        self.assertEqual(r.candidates[0].key.key.fifths,1);self.assertIsNone(r.candidates[0].meter)
        nearby=gm(3,"accidental.sharp",(40,18,47,42),(40,30))
        r=propose_native_opening([clef,sharp,nearby,head],sf,ctx,page=2)
        self.assertEqual(r.status,"ambiguous")
        blank=propose_native_opening([clef,head],sf,ctx,page=2)
        self.assertIsNone(blank.candidates[0].key)
        digit=gm(4,"meter.digit",(30,10,40,30))
        self.assertEqual(propose_native_opening([clef,digit,head],sf,ctx,page=2).status,"unresolved")
