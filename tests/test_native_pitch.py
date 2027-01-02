import unittest
from dataclasses import replace
from fractions import Fraction
from test_glyph_relations import gm,staff
from smart_music_recognition.native_pitch import *
from smart_music_recognition.native_events import NativeHead,NativeEvent,WrittenRhythm

def mark(i,kind,x,step):
    y=10+step*5
    return gm(i,"accidental."+kind,(x,y-8,x+6,y+8),(x,y))

def event(i,x,letter,octave,acc=None,conflict=False,measure=0,alter=None):
    pitch=Pitch(letter,octave,alter) if letter else None
    h=NativeHead(i,0,pitch,acc,(100+i,) if acc or conflict else (),conflict)
    return NativeEvent(2,0,measure,x,(h,),str(i),"up",
                       WrittenRhythm((Fraction(1),),(0,),"fixture",(),(),(),(),()))

class NativePitchTests(unittest.TestCase):
    def setUp(self):
        self.sf=staff()
        self.interval=SignatureInterval(10,60,"reviewed header")
    def read(self,marks,clef="treble-clef"):
        return read_native_signature(marks,self.sf,clef,self.interval,page=2)
    def test_ordered_sharps_and_flats(self):
        r=self.read([mark(1,"sharp",20,0),mark(2,"sharp",30,3)])
        self.assertEqual((r.status,r.key.fifths,r.steps,r.glyph_ids),("candidate",2,(0,3),(1,2)))
        flat=self.read([mark(1,"flat",20,4),mark(2,"flat",30,1)])
        self.assertEqual(flat.key.fifths,-2)
        bass=self.read([mark(1,"sharp",20,2)],"bass-clef")
        self.assertEqual(bass.key.fifths,1)
    def test_unknown_glyph_and_wrong_order_and_region(self):
        a,b=mark(1,"sharp",20,0),mark(2,"sharp",30,3)
        unknown=replace(b,status="unresolved",preferred=None,box=None)
        for marks in ([a,unknown],[mark(1,"sharp",20,3),mark(2,"sharp",30,0)],
                      [a,mark(2,"flat",30,4)],[mark(1,"sharp",8,0)]):
            self.assertIsNone(self.read(marks).key)
        self.assertEqual(self.read([]).status,"confirmed-empty-region")
        self.assertEqual(self.read([]).key.fifths,0)
        with self.assertRaises(ValueError):SignatureInterval(10,60,"")
        with self.assertRaises(ValueError):self.read([replace(a,occurrence=replace(a.occurrence,page=3))])
    def test_octave_local_override_and_reset(self):
        es=[event(1,10,"F",5),event(2,20,"F",5,"natural",alter=0),
            event(3,30,"F",5),event(4,40,"F",4)]
        r=apply_native_accidental_state(es,KeySignature(1),scope_reference="complete measure")
        self.assertEqual([p.pitch.alter for p in r.pitches],[1,0,0,1])
        self.assertEqual(r.pitches[2].source_accidentals,(102,))
        self.assertEqual(apply_native_accidental_state([event(5,10,"F",5,measure=1)],KeySignature(1),scope_reference="next measure").pitches[0].pitch.alter,1)
    def test_unknown_key_and_conflicts_do_not_invent_naturals(self):
        es=[event(1,10,"C",4),event(2,20,"C",4,"sharp",alter=1),
            event(3,30,"C",4,conflict=True),event(4,40,"C",4),
            event(5,50,"C",4,"natural",alter=0),event(6,60,"C",4)]
        r=apply_native_accidental_state(es,None,scope_reference="reviewed")
        self.assertEqual([p.pitch.alter for p in r.pitches],[None,1,None,None,0,0])
        self.assertEqual(r.pitches[3].basis,"unresolved-accidental-state")
        r=apply_native_accidental_state([event(1,10,None,None,"sharp"),event(2,20,"F",5)],KeySignature(1),scope_reference="reviewed")
        self.assertIsNone(r.pitches[1].pitch.alter)
        with self.assertRaises(ValueError):apply_native_accidental_state(es[::-1],None,scope_reference="reviewed")
        with self.assertRaises(ValueError):apply_native_accidental_state(es,None,scope_reference="")
