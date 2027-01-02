import unittest
from types import SimpleNamespace
from dataclasses import replace
from smart_music_recognition.native_group_brackets import *
from smart_music_recognition.vector_evidence import Rule
from smart_music_recognition.native_measure_scopes import MeasureScope
from test_glyph_relations import gm,DOC

class GroupBracketTests(unittest.TestCase):
    def setUp(self):
        self.layout=SimpleNamespace(page=2,index=0,staffs=(0,1,2))
        self.staves=tuple(SimpleNamespace(left=50,top=y,bottom=y+40,spacing=10) for y in (50,120,190))
        self.top=gm(1,'structure.bracket.top',(40,36,59,45))
        self.bottom=gm(2,'structure.bracket.bottom',(40,235,59,244))
        self.rule=Rule(42,45,42,235,'shaft',5)
    def read(self,ms=None,rs=None):
        return read_group_brackets(self.layout,self.staves,(self.rule,) if rs is None else rs,
                                  (self.top,self.bottom) if ms is None else ms,document=DOC)
    def test_pair_and_scope(self):
        bs=self.read();self.assertEqual(len(bs),1)
        self.assertEqual((bs[0].first_staff,bs[0].last_staff),(0,2))
        for st,i in ((0,1),(2,2)):
            s=MeasureScope(2,0,str(st),(st,),0,(50,0,100,250),(),())
            self.assertEqual(group_bracket_scope_claims(s,bs,document=DOC),(f'glyph:{i}',))
            self.assertFalse(group_bracket_scope_claims(replace(s,measure=1),bs,document=DOC))
        s=MeasureScope(2,0,'middle',(1,),0,(50,0,100,250),(),())
        self.assertFalse(group_bracket_scope_claims(s,bs,document=DOC))
    def test_missing_or_ambiguous_evidence(self):
        self.assertFalse(self.read(rs=()))
        self.assertFalse(self.read(ms=(self.top,)))
        self.assertFalse(self.read(rs=(self.rule,replace(self.rule,source='rival'))))
        self.assertFalse(self.read(ms=(self.top,self.bottom,gm(3,'structure.bracket.top',(40,36,59,45)))))
    def test_reject_wrong_location_or_shape(self):
        self.assertFalse(self.read(ms=(gm(1,'structure.bracket.top',(70,36,89,45)),self.bottom)))
        self.assertFalse(self.read(ms=(gm(1,'articulation.accent',(40,36,59,45)),self.bottom)))
        self.assertFalse(self.read(rs=(replace(self.rule,y1=200),)))
