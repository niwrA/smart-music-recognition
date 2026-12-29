import unittest
from unittest.mock import patch
from PIL import Image,ImageDraw
from smart_music_recognition.sharp_profile import SharpFit,learn_sharp_profile
from smart_music_recognition.recognition_profile import EngravingScope,Region
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.measure_reader import read_measure
from test_marks import marked
from smart_music_recognition import marks

SCOPE=EngravingScope("original-fixture","engraver-a","normal")

def fits():
    return tuple(SharpFit(Region(1,1,(20+i*50,20,40+i*50,60)),"engraved",.95,1.02,1.10,
                          f"review-{i}",SCOPE) for i in range(3))

class SharpProfileTests(unittest.TestCase):
    def test_scoped_frozen_consensus(self):
        samples=fits();p=learn_sharp_profile(SCOPE,16,samples,(1,1,160))
        self.assertIsNotNone(p)
        self.assertTrue(p.variants_for(scope=SCOPE,spacing=16,page=1,staff=1,start_x=160))
        self.assertFalse(p.variants_for(scope=SCOPE,spacing=16,page=1,staff=1,start_x=159))
        self.assertFalse(p.variants_for(scope=EngravingScope("other","engraver-a","normal"),spacing=16,page=2,staff=1,start_x=0))
        self.assertFalse(p.variants_for(scope=SCOPE,spacing=20,page=2,staff=1,start_x=0))
        self.assertIsNone(learn_sharp_profile(SCOPE,16,(samples[0],)*3,(1,1,160)))
        self.assertIsNone(learn_sharp_profile(SCOPE,16,samples,(1,1,100)))
    def test_generic_strong_does_not_search_refinement(self):
        im=marked("sharp");st=detect_staffs(im)[0];p=learn_sharp_profile(SCOPE,16,fits(),(1,1,160))
        with patch.object(marks,"_accidental_model",wraps=marks._accidental_model) as model:
            r=read_measure(im,st,st.left,st.right+1,2,sharp_profile=p,scope=SCOPE,page=2,staff_index=1)
            self.assertEqual(r.status,"complete-candidate")
            self.assertTrue(all(m.channel=="generic" for q in r.steps for m in q.marks))
            self.assertNotIn(("sharp",.95,1.02,1.10,"engraved"),
                             [(c.args[1],*c.args[2:]) for c in model.call_args_list])
    def test_fit_requires_same_reviewed_source_region(self):
        im=marked("sharp");st=detect_staffs(im)[0];r=read_measure(im,st,st.left,st.right+1,2)
        m=next(m for q in r.steps for m in q.marks if m.symbol=="accidental.sharp")
        fit=SharpFit.from_mark(m,Region(1,1,m.box),"review-source",SCOPE)
        self.assertEqual(fit.style,m.model)
        with self.assertRaises(ValueError):
            SharpFit.from_mark(m,Region(1,1,(0,0,10,10)),"review-source",SCOPE)
    def test_independent_later_shape_refines_weak_match_and_not_blank(self):
        import numpy as np
        s=32;x=y=80
        im=Image.new("L",(180,180));d=ImageDraw.Draw(im)
        # Original narrow-stroke, tall/wide accidental, drawn independently
        # of the matcher's template generation code.
        for side in (-1,1):
            xx=round(x+side*9.62); yy=y-side*3.38
            d.line((xx,round(yy-52),xx,round(yy+52)),fill=255,width=2)
        for off in (-20.15,20.15):
            d.line((round(x-20.28),round(y+off+7.02),
                    round(x+20.28),round(y+off-7.02)),fill=255,width=8)
        arr=np.asarray(im)>0
        samples=tuple(SharpFit(e.region,"engraved",1.3,1.3,.7,e.review_reference,SCOPE) for e in fits())
        p=learn_sharp_profile(SCOPE,s,samples,(1,1,160))
        opts=dict(centers_x=(x,),centers_y=(y,))
        valid=np.ones_like(arr)
        generic=marks._accidentals(arr,valid,0,0,130,y,s,**opts)
        variants=p.variants_for(scope=SCOPE,spacing=s,page=2,staff=1,start_x=0)
        refined=marks._accidentals(arr,valid,0,0,130,y,s,sharp_variants=variants,**opts)
        self.assertEqual(refined[0].symbol,"accidental.sharp")
        self.assertEqual(refined[0].channel,"profile")
        self.assertGreater(refined[0].score,generic[0].score)
        self.assertFalse(marks._accidentals(np.zeros_like(arr),valid,0,0,130,y,s,sharp_variants=variants,**opts))
