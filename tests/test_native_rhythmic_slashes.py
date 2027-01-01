import unittest
from dataclasses import replace
from test_glyph_relations import gm, staff, DOC
from smart_music_recognition.vector_evidence import Rule
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.native_rhythmic_slashes import read_native_slashes


class SlashTests(unittest.TestCase):
    def setUp(self):
        self.scope=MeasureScope(2,0,'P',(0,),1,(10,0,180,90),(),())
        self.mark=gm(1,'notehead.slash',(40,20,54,40))
        self.down=Rule(40,37,40,61,'down',.8)
        self.up=Rule(54,0,54,23,'up',.8)

    def read(self,marks=None,rules=None,scopes=None,**kw):
        return read_native_slashes((self.mark,) if marks is None else marks,
                   (self.down,) if rules is None else rules,
                   (self.scope,) if scopes is None else scopes,(staff(),),
                   page=2,document=DOC,**kw)

    def test_corner_attach_in_both_directions(self):
        a=self.read()[0].preferred
        self.assertEqual((a.staff,a.measure,a.stem,a.direction),(0,1,'down','down'))
        self.assertEqual(self.read(rules=(self.up,))[0].preferred.direction,'up')
        self.assertIsNone(self.read(rules=(self.up,self.down))[0].preferred)

    def test_no_invented_scope_or_stem(self):
        self.assertIsNone(self.read(rules=())[0].preferred)
        self.assertIsNone(self.read(occupied_stems=('down',))[0].preferred)
        self.assertIsNone(self.read(scopes=(replace(self.scope,structural_rules=('down',)),))[0].preferred)
        self.assertIsNone(self.read(marks=(replace(self.mark,box=(40,12,54,32)),))[0].preferred)
        self.assertIsNone(self.read(marks=(replace(self.mark,status='ambiguous'),))[0].preferred)
        self.assertFalse(self.read(marks=(replace(self.mark,preferred='notehead.filled'),)))

    def test_competing_stem_and_wrong_document(self):
        other=gm(2,'notehead.slash',(41,20,55,40))
        rs=self.read(marks=(self.mark,other))
        self.assertTrue(all(r.conflict=='competing-slash-stem' and not r.preferred for r in rs))
        with self.assertRaises(ValueError):self.read(marks=(gm(2,'notehead.slash',(40,20,54,40),doc='2'*64),))

    def test_slash_claims_and_close_accent(self):
        from smart_music_recognition.native_rhythmic_slashes import slash_scope_claims,slash_articulation_anchors
        from smart_music_recognition.native_articulations import associate_articulations
        reads=self.read()
        self.assertEqual(slash_scope_claims(self.scope,reads,document=DOC),('down','glyph:1'))
        self.assertFalse(slash_scope_claims(replace(self.scope,measure=2),reads,document=DOC))
        anchors=slash_articulation_anchors(reads,(self.down,),page=2,document=DOC)
        self.assertEqual(anchors[0].kind,'rhythmic-slash')
        mark=gm(2,'articulation.accent',(42,15,52,19.9))
        r=associate_articulations((mark,),anchors,(staff(),),page=2)
        self.assertEqual(r[0].preferred.head_ids,(1,))
        self.assertIsNone(associate_articulations((mark,),(replace(anchors[0],kind='ordinary'),),(staff(),),page=2)[0].preferred)
        with self.assertRaises(ValueError):slash_scope_claims(self.scope,reads,document='different')

    def test_open_slash_has_distinct_width_and_identity(self):
        mark=gm(7,'notehead.slash.open',(40,20,71,40))
        reading=self.read(marks=(mark,))[0]
        self.assertEqual(reading.preferred.stem,'down')
        self.assertIsNone(self.read(marks=(replace(mark,preferred='notehead.slash'),))[0].preferred)
        self.assertIsNone(self.read(marks=(replace(mark,box=(40,20,54,40)),))[0].preferred)
