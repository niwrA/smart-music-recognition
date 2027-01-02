"""Original dictionary, policy and profile tests; no protected music fixtures."""
import json
import unittest
from unittest.mock import patch
from PIL import Image,ImageDraw
from smart_music_recognition.symbol_dictionary import DICTIONARY,DICTIONARY_VERSION,by_family
from smart_music_recognition.recognition_profile import *
from smart_music_recognition.profile_reader import read_opening_profile,HEAD
from smart_music_recognition.vision import detect_staffs
from test_auto_seed import fixture

SCOPE=EngravingScope("fixture-document","engraving-A")
def row(profile,symbol):
    return next(x for x in profile.summary()["symbols"] if x["symbol"]==symbol)
def observation(x,detector="generic",disposition="candidate",symbol=HEAD):
    return SymbolObservation(symbol,Region(1,1,(x,30,x+18,44)),detector,.90,
        ("independent-stem",),disposition,"review-log" if disposition!="candidate" else None)


class DictionaryTest(unittest.TestCase):
    def test_vocabulary_does_not_claim_unsupported_recognition(self):
        self.assertEqual(len(set(DICTIONARY)),len(DICTIONARY))
        self.assertGreaterEqual(len(by_family("rest")),6)
        self.assertEqual(DICTIONARY["rest.thirty_second"].recognition,"planned")
        self.assertEqual(DICTIONARY["notehead.filled"].adaptation,"consensus-shape")
        self.assertTrue(DICTIONARY_VERSION)
    def test_unknown_not_absent(self):
        p=RecognitionProfile(SCOPE)
        self.assertEqual(row(p,"accidental.double_sharp")["encounter"],"not-encountered")
        self.assertEqual(p.choose("accidental.double_sharp",RecognitionNeed(False),scope=SCOPE,
            spacing=16,page=1,staff=1,start_x=100).kind,"not-requested")
        self.assertEqual(p.choose("accidental.double_sharp",RecognitionNeed(True,"missing"),scope=SCOPE,
            spacing=16,page=1,staff=1,start_x=100).kind,"unsupported")
    def test_detector_agreement_not_independent_or_reviewed(self):
        p=RecognitionProfile(SCOPE);a=observation(50)
        p.record(a);p.record(a);p.record(observation(51,"second-detector"))
        d=row(p,HEAD)
        self.assertEqual(d["distinct_regions"],1)
        self.assertEqual(d["evidence_records"],2)
        self.assertEqual(d["reviewed_regions"],0)
        self.assertEqual(d["morphology"],"not-learned")
    def test_competing_symbols_retained_not_promoted(self):
        p=RecognitionProfile(SCOPE);p.record(observation(50))
        p.record(observation(50,"open-head",symbol="notehead.open"))
        p.record(observation(50,"stem",symbol="stem"))
        self.assertEqual(row(p,HEAD)["competing_regions"],1)
        self.assertEqual(row(p,"notehead.open")["competing_regions"],1)
        self.assertEqual(row(p,"stem")["competing_regions"],0)
        p.record(observation(50,"external-review","rejected","notehead.open"))
        self.assertEqual(row(p,HEAD)["competing_regions"],0)
    def test_comparison_requires_multiple_independent_symbol_classes(self):
        a,b,c=(RecognitionProfile(EngravingScope("fixture",name)) for name in ("A","B","C"))
        for i,sid in enumerate(("clef.g","clef.f","meter.4_4")):
            for n in (1,2):
                region=Region(1,n,(40+i*20,20,50+i*20,50))
                for profile,scale in ((a,1),(b,1),(c,1.3)):
                    profile.record(SymbolObservation(sid,region,"geometry",
                        geometry=(("width_staff_spaces",1.5*scale),("height_staff_spaces",3.*scale))))
            if i==0:
                self.assertEqual(compare_engraving_profiles(a,b).status,"insufficient-common-evidence")
        self.assertEqual(compare_engraving_profiles(a,b).relative_distance,0.)
        self.assertGreater(compare_engraving_profiles(a,c).relative_distance,0.)
        self.assertEqual(compare_engraving_profiles(a,b).status,"geometry-comparison")
        exported=json.loads(json.dumps(a.summary()))
        self.assertEqual(compare_engraving_summaries(exported,b.summary()).relative_distance,0.)
        exported["dictionary_version"]="unknown"
        self.assertEqual(compare_engraving_summaries(exported,b.summary()).status,"incompatible-dictionary-version")
    def test_no_review_without_reference(self):
        with self.assertRaises(ValueError):
            SymbolObservation(HEAD,Region(1,1,(10,10,20,20)),"generic",disposition="reviewed")


class ProfileTest(unittest.TestCase):
    def learn(self):
        im,_=fixture(.52,.39)
        st=detect_staffs(im)[0];p=RecognitionProfile(SCOPE)
        result=read_opening_profile(im,st,p,scope=SCOPE,page=1,staff_index=1,
            need=RecognitionNeed(True,"weak",reason="independent head evidence needed"))
        return im,st,p,result
    def test_strong_evidence_never_invokes_learner(self):
        im,_=fixture(.6875,.444)
        st=detect_staffs(im)[0];p=RecognitionProfile(SCOPE)
        with patch("smart_music_recognition.profile_reader.progressive_seed") as learn:
            result=read_opening_profile(im,st,p,scope=SCOPE,page=1,staff_index=1,
                need=RecognitionNeed(True,"strong"))
        learn.assert_not_called()
        self.assertEqual(result.strategy.kind,"generic-only")
        self.assertEqual(row(p,"clef.f")["encounter"],"observed-candidate")
        self.assertEqual(row(p,HEAD)["morphology"],"not-learned")
    def test_missing_head_not_automatically_expected(self):
        im,_=fixture(seed_count=0)
        st=detect_staffs(im)[0];p=RecognitionProfile(SCOPE)
        with patch("smart_music_recognition.profile_reader.progressive_seed") as learn:
            result=read_opening_profile(im,st,p,scope=SCOPE,page=1,staff_index=1)
        learn.assert_not_called()
        self.assertEqual(result.strategy.kind,"not-requested")
        self.assertEqual(row(p,HEAD)["encounter"],"not-encountered")
    def test_learn_and_reuse_only_on_demand(self):
        im,st,p,r=self.learn()
        self.assertEqual(r.strategy.kind,"learn-if-supported")
        self.assertIsNotNone(r.training.final.profile)
        self.assertEqual(row(p,HEAD)["morphology"],"profile-candidate")
        self.assertEqual(row(p,HEAD)["reviewed_regions"],0)
        self.assertEqual(len(r.adaptive),4)
        with patch("smart_music_recognition.profile_reader.progressive_seed") as learn:
            other=read_opening_profile(im,st,p,scope=SCOPE,page=2,staff_index=1,
                need=RecognitionNeed(True,"competing",musical_conflict=True))
        learn.assert_not_called()
        self.assertEqual(other.strategy.kind,"reuse-profile")
        self.assertGreaterEqual(len(other.adaptive),3)
        # Inventory includes evidence metadata but no raw training image/masks.
        s=json.dumps(p.summary())
        self.assertNotIn("positive",s);self.assertNotIn("payload",s)
    def test_scope_scale_boundary_and_rejection_fences(self):
        im,st,p,r=self.learn()
        args=dict(symbol=HEAD,scope=SCOPE,spacing=st.spacing,page=1,staff=1,start_x=r.training.final.end_x)
        self.assertIsNotNone(p.template_for(**args))
        for change in (dict(start_x=0),dict(scope=EngravingScope("other","engraving-A")),dict(spacing=st.spacing*1.3)):
            self.assertIsNone(p.template_for(**{**args,**change}))
        t=p.template_for(**args)
        p.record(SymbolObservation(HEAD,t.training_regions[0],"external-review",disposition="rejected",review_reference="audit"))
        self.assertIsNone(p.template_for(**args))
        self.assertEqual(row(p,HEAD)["morphology"],"invalidated")
    def test_competing_new_evidence_invalidates_template(self):
        im,st,p,r=self.learn()
        args=dict(symbol=HEAD,scope=SCOPE,spacing=st.spacing,page=2,staff=1,start_x=100)
        t=p.template_for(**args)
        p.record(SymbolObservation("rest.quarter",t.training_regions[0],"rest-candidate"))
        self.assertIsNone(p.template_for(**args))
        self.assertEqual(row(p,HEAD)["morphology"],"invalidated")
    def test_different_context_cannot_share_observations(self):
        im,_=fixture();p=RecognitionProfile(SCOPE)
        with self.assertRaises(ValueError):
            read_opening_profile(im,detect_staffs(im)[0],p,scope=EngravingScope("fixture-document","engraving-B"),page=1,staff_index=1)
        self.assertEqual(p.observations,())
    def test_template_cannot_use_unobserved_or_duplicate_examples(self):
        p=RecognitionProfile(SCOPE);a=observation(50);p.record(a)
        t=FrozenTemplate(HEAD,SCOPE,"head-consensus-v1",16,(a.region,)*3,(1,1,100),(("width",1.3),),object())
        with self.assertRaises(ValueError):p.install(t)
        t=FrozenTemplate(HEAD,SCOPE,"head-consensus-v1",16,tuple(observation(x).region for x in (50,100,150)),(1,1,200),(("width",1.3),),object())
        with self.assertRaises(ValueError):p.install(t)

if __name__=="__main__":unittest.main()
