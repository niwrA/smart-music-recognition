import unittest
from dataclasses import replace
from smart_music_recognition.glyph_attachment_profile import ReviewedAttachment,FrozenAttachmentProfile
from smart_music_recognition.glyph_evidence import ReviewedGlyph
from smart_music_recognition.glyph_relations import associate_glyph_marks,EventInterval
from smart_music_recognition.recognition_profile import EngravingScope
from smart_music_recognition.vector_notes import place_vector_heads
from smart_music_recognition.vector_evidence import Rule
from test_glyph_relations import gm,staff,place

SCOPE=EngravingScope("fixture","normal")

def training(id,x,tip=5,origin_y=15):
    sf=staff()
    h=gm(id+1,"notehead.filled",(x-12,36,x,44),page=1)
    r=Rule(x,tip,x,40,"r"+str(id),.6)
    head=place_vector_heads([h],[r],[sf],page=1)[0]
    m=gm(id,"flag.eighth",(x,0,x+8,27),(x,origin_y),page=1)
    # Distinct glyph operations share encoded identity.
    m=replace(m,occurrence=replace(m.occurrence,key=replace(m.occurrence.key,cid=500)))
    review=ReviewedGlyph(m.preferred,m.occurrence,10,"reviewed identity",m.box)
    return ReviewedAttachment.from_head(review,head,sf,reference="visual attachment")

def target():
    h=gm(20,"notehead.filled",(80,36,92,44))
    r=Rule(92,5,92,40,"target",.6)
    m=gm(21,"flag.eighth",(92,0,100,27),(92,15))
    m=replace(m,occurrence=replace(m.occurrence,key=replace(m.occurrence.key,cid=500)))
    return m,place([h],[r])

class AttachmentProfileTests(unittest.TestCase):
    def setUp(self):
        self.examples=[training(1,30),training(3,60)]
        self.profile=FrozenAttachmentProfile(SCOPE,self.examples)
    def test_learned_origin_offset_with_provenance(self):
        m,heads=target()
        self.assertEqual(associate_glyph_marks([m],heads,[staff()],page=2)[0].status,"unresolved")
        a=associate_glyph_marks([m],heads,[staff()],page=2,attachment_profile=self.profile,scope=SCOPE)[0].preferred
        self.assertEqual(a.stem,"target")
        self.assertEqual(a.residual_y,0)
        self.assertEqual(len(a.anchor_references),2)
        r=associate_glyph_marks([m],heads,[staff()],page=2,attachment_profile=self.profile,scope=SCOPE,beamed_stems=["target"])[0]
        self.assertEqual(r.conflict,"beam-and-flag")
    def test_single_review_size_identity_direction_gates(self):
        m,_=target()
        single=FrozenAttachmentProfile(SCOPE,self.examples[:1])
        self.assertEqual(single.fit(m,10,"up",scope=SCOPE).status,"untrained")
        self.assertEqual(self.profile.fit(m,6,"up",scope=SCOPE).status,"untrained")
        self.assertEqual(self.profile.fit(m,10,"down",scope=SCOPE).status,"untrained")
        another=replace(m,occurrence=replace(m.occurrence,key=replace(m.occurrence.key,cid=501)))
        self.assertEqual(self.profile.fit(another,10,"up",scope=SCOPE).status,"untrained")
        # Physically scaled target at the same em/staff ratio.
        scaled=replace(m,occurrence=replace(m.occurrence,origin=(184,30),em_width=80,em_height=80))
        self.assertEqual(self.profile.fit(scaled,20,"up",scope=SCOPE).y,10)
    def test_inconsistent_calibration_abstains(self):
        m,heads=target()
        p=FrozenAttachmentProfile(SCOPE,[training(1,30),training(3,60,tip=9)])
        self.assertEqual(p.fit(m,10,"up",scope=SCOPE).status,"conflicting")
        r=associate_glyph_marks([m],heads,[staff()],page=2,attachment_profile=p,scope=SCOPE)[0]
        self.assertIsNone(r.preferred)
        self.assertEqual(r.conflict,"conflicting-anchor-calibration")
    def test_training_scope_is_frozen(self):
        m,_=target()
        for bad in (replace(m,occurrence=replace(m.occurrence,page=1)),
                    replace(m,occurrence=replace(m.occurrence,key=replace(m.occurrence.key,document="2"*64)))):
            with self.assertRaises(ValueError):self.profile.fit(bad,10,"up",scope=SCOPE)
        with self.assertRaises(ValueError):self.profile.fit(m,10,"up",scope=EngravingScope("other","normal"))
        with self.assertRaises(ValueError):FrozenAttachmentProfile(SCOPE,[self.examples[0]]*2)
    def test_accidental_vertical_anchor_without_learning_horizontal_spacing(self):
        def example(id,x):
            h=gm(id+1,"notehead.filled",(x,26,x+12,34),page=1)
            p=place_vector_heads([h],[],[staff()],page=1)[0]
            m=gm(id,"accidental.flat",(x-13,15,x-3,36),(x-13,25),page=1)
            m=replace(m,occurrence=replace(m.occurrence,key=replace(m.occurrence.key,cid=600)))
            return ReviewedAttachment.from_head(ReviewedGlyph(m.preferred,m.occurrence,10,"reviewed mark",m.box),p,staff(),reference="body note")
        profile=FrozenAttachmentProfile(SCOPE,[example(1,30),example(3,70)])
        h=gm(20,"notehead.filled",(80,26,92,34))
        m=gm(21,"accidental.flat",(60,15,68,36),(60,25))
        m=replace(m,occurrence=replace(m.occurrence,key=replace(m.occurrence.key,cid=600)))
        body={0:[EventInterval(50,100,"confirmed body")]}
        self.assertIsNone(associate_glyph_marks([m],place([h]),[staff()],page=2,event_intervals=body)[0].preferred)
        a=associate_glyph_marks([m],place([h]),[staff()],page=2,event_intervals=body,attachment_profile=profile,scope=SCOPE)[0].preferred
        self.assertEqual(a.head_ids,(20,))
        self.assertEqual(len(a.anchor_references),2)
        # Header exclusion survives learned calibration.
        self.assertIsNone(associate_glyph_marks([m],place([h]),[staff()],page=2,attachment_profile=profile,scope=SCOPE)[0].preferred)

if __name__=="__main__":unittest.main()
