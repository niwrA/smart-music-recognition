import unittest
from dataclasses import replace
from fractions import Fraction as F
import xml.etree.ElementTree as ET
from smart_music_recognition.native_hybrid import (
    attach_native_lyric_tokens,timing_rows,verify_hybrid_xml)
from smart_music_recognition.native_lyrics import LyricToken
from test_native_hybrid import fixture,export

class NativeLyricExportTests(unittest.TestCase):
    def setUp(self):
        self.parts,self.own=fixture()
        self.m=self.parts[0].measures[0]
        self.a=LyricToken(1,'synthetic',self.m.scope.id,(1,),(21,22),'lé',(0,0,1,1),'begin')
        self.b=LyricToken(1,'synthetic',self.m.scope.id,(4,5),(23,),'à',(0,0,1,1))
    def parts_with(self,m):
        return (replace(self.parts[0],measures=(m,)),self.parts[1])
    def test_roundtrip_exact_chord_anchor_and_literal_text(self):
        m,unresolved=attach_native_lyric_tokens(self.m,(self.a,self.b))
        self.assertEqual(unresolved,())
        self.assertEqual(timing_rows(m,2)[0],timing_rows(self.m,2)[0])
        self.assertEqual(timing_rows(m,2)[1],timing_rows(self.m,2)[1]|{21,22,23})
        parts=self.parts_with(m);xml=export(parts,self.own)
        notes=ET.fromstring(xml).findall('.//part[@id="P"]/measure/note')
        self.assertEqual([(n.findtext('lyric/text'),n.findtext('lyric/syllabic')) for n in notes if n.find('lyric') is not None],[('lé','begin'),('à',None)])
        self.assertIsNone(notes[4].find('lyric'))
        self.assertTrue(export(parts,self.own,True).startswith(b'PK'))
    def test_incomplete_or_duplicate_anchors_remain_unresolved(self):
        for bad in (replace(self.a,head_ids=(2,)),replace(self.a,head_ids=(6,)),replace(self.b,head_ids=(4,)),replace(self.a,glyph_ids=(7,))):
            m,unresolved=attach_native_lyric_tokens(self.m,(bad,))
            self.assertEqual(m.lyrics,())
            self.assertEqual(unresolved,(bad,))
        for a,b in ((self.a,replace(self.a,glyph_ids=(25,))),
                    (self.a,replace(self.b,glyph_ids=(21,)))):
            m,unresolved=attach_native_lyric_tokens(self.m,(a,b))
            self.assertEqual(m.lyrics,())
            self.assertEqual(unresolved,(a,b))
    def test_scope_and_invalid_text(self):
        for bad in (replace(self.a,document='foreign'),replace(self.a,page=2),replace(self.a,scope_id='other'),replace(self.a,text=''),replace(self.a,syllabic='guessed')):
            with self.assertRaises(ValueError):attach_native_lyric_tokens(self.m,(bad,))
    def test_verifier_rejects_mutation(self):
        m,_=attach_native_lyric_tokens(self.m,(self.a,self.b))
        parts=self.parts_with(m)
        xml=export(parts,self.own).decode()
        for old,new in (('<syllabic>begin','<syllabic>end'),('<text>lé','<text>la'),
                        ('<lyric>','<lyric number="2">'),('<text>à</text>','<text>à</text><extend/>')):
            self.assertIn(old,xml)
            with self.assertRaises(ValueError):verify_hybrid_xml(xml.replace(old,new,1),parts)
        root=ET.fromstring(xml);notes=root.findall('.//part[@id="P"]/measure/note')
        lyric=notes[3].find('lyric');notes[3].remove(lyric);notes[4].append(lyric)
        with self.assertRaises(ValueError):verify_hybrid_xml(ET.tostring(root),parts)
    def test_guard_rejects_source_glyph_reuse_even_without_adapter(self):
        with self.assertRaises(ValueError):timing_rows(replace(self.m,lyrics=(replace(self.a,glyph_ids=(7,)),)),2)
        with self.assertRaises(ValueError):timing_rows(replace(self.m,lyrics=(self.a,self.a)),2)
