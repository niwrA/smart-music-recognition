"""Original shapes and controlled negative cases, no score or font asset."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.auto_seed import automatic_seed,detect_after_seed,bank_candidates,scan_after_seed,progressive_seed
from test_opening import fixture as opening_fixture


def fixture(rx=.52,ry=.39,s=16,*,clef="bass",seed_count=3,other_shapes=None,decoy=False):
    base,_=opening_fixture(spacing=s,left=3*s,clef=clef,note=False)
    im=Image.new("L",(66*s,12*s),255);im.paste(base,(0,0));d=ImageDraw.Draw(im)
    for k in range(5):d.line((35*s,(4+k)*s,64*s,(4+k)*s),fill=0,width=max(1,round(.065*s)))
    pts=[];left=3*s
    # Three distinct heads in the fixed training window, four strictly outside.
    locations=[(7,5),(13,7),(19,3),(30,5),(38,7),(46,3),(54,5)]
    for i,(x,step) in enumerate(locations):
        if i<3 and i>=seed_count:continue
        x=round(left+x*s);y=round((4+step/2)*s)
        r1,r2=(other_shapes[i] if other_shapes and i<3 else (rx,ry))
        polygon=[]
        for k in range(80):
            a=2*math.pi*k/80;xx=r1*math.cos(a);yy=r2*math.sin(a);t=-.25
            polygon.append((round(x+s*(xx*math.cos(t)-yy*math.sin(t))),round(y+s*(xx*math.sin(t)+yy*math.cos(t)))))
        d.polygon(polygon,fill=0);sx=round(x+.52*s)
        d.line((sx,y,sx,round(y-3*s)),fill=0,width=max(1,round(.11*s)))
        pts.append((x,y,step))
    if decoy:
        # Unattached full-ish note-like blobs within training and test zones.
        for x in (10,34):
            x=round(left+x*s);y=round(5.5*s)
            d.ellipse((x-round(rx*s),y-round(ry*s),x+round(rx*s),y+round(ry*s)),fill=0)
    return im,pts


class AutoSeedTest(unittest.TestCase):
    def test_scale_and_frozen_prefix(self):
        for s in (12,16,24):
            with self.subTest(s=s):
                im,pts=fixture(s=s,decoy=True)
                st=detect_staffs(im)[0];r=automatic_seed(im,st)
                self.assertEqual(r.status,"profile-candidate",r.reason)
                self.assertEqual(len(r.seeds),3)
                self.assertTrue(all(h.x<r.end_x for h in r.seeds))
                found=detect_after_seed(im,st,r)
                self.assertEqual(len(found),4)
                self.assertTrue(all(abs(h.x-x)<=.4*s and h.staff_step_from_top==step for h,(x,y,step) in zip(found,pts[3:])))
    def test_no_clef_refuses(self):
        im,_=fixture(clef=None);st=detect_staffs(im)[0]
        self.assertEqual(automatic_seed(im,st).status,"unresolved-opening")
    def test_insufficient_prefix_refuses(self):
        im,_=fixture(seed_count=2,decoy=True);st=detect_staffs(im)[0]
        r=automatic_seed(im,st)
        self.assertIsNone(r.profile)
        self.assertEqual(detect_after_seed(im,st,r),[])
        evidence=scan_after_seed(im,st,r)
        self.assertEqual(evidence.status,"generic-only")
        self.assertEqual(len(evidence.generic),4)
        self.assertEqual(evidence.adaptive,())
    def test_incompatible_prefix_refuses(self):
        im,_=fixture(other_shapes=[(.42,.34),(.78,.46),(.52,.39)])
        st=detect_staffs(im)[0];r=automatic_seed(im,st)
        self.assertIsNone(r.profile)
    def test_post_prefix_pixels_cannot_change_training(self):
        im,_=fixture();st=detect_staffs(im)[0];r=automatic_seed(im,st)
        self.assertIsNotNone(r.profile)
        altered=im.copy()
        d=ImageDraw.Draw(altered)
        # Alter later pixels only, retaining the original staff coordinates.
        d.rectangle((r.end_x+2*st.spacing,0,im.width-1,im.height-1),fill=255)
        second=automatic_seed(altered,st)
        self.assertEqual(r.seeds,second.seeds)
        self.assertEqual(r.profile.seed,second.profile.seed)
        self.assertTrue((r.profile.positive==second.profile.positive).all())

    def test_bounded_expansion_does_not_test_on_training_pixels(self):
        im,pts=fixture(seed_count=2)
        st=detect_staffs(im)[0];r=progressive_seed(im,st)
        self.assertEqual(r.initial.status,"insufficient-consensus")
        self.assertEqual(r.final.status,"profile-candidate")
        self.assertGreater(r.final.end_x,r.initial.end_x)
        self.assertTrue(all(h.x<r.final.end_x for h in r.final.seeds))
        self.assertTrue(all(h.x>=r.final.end_x for h in detect_after_seed(im,st,r.final)))

    def test_competing_consensus_stops_expansion(self):
        s=16;im,_=fixture(.78,.46,s);d=ImageDraw.Draw(im)
        for xx,step in [(10,3),(16,5),(22,7)]:
            x=(xx+3)*s;y=round((4+step/2)*s)
            d.ellipse((x-round(.42*s),y-round(.34*s),x+round(.42*s),y+round(.34*s)),fill=0)
            d.line((x+round(.52*s),y,x+round(.52*s),y-round(3*s)),fill=0,width=max(1,round(.11*s)))
        st=detect_staffs(im)[0];r=progressive_seed(im,st)
        self.assertEqual(r.initial.status,"ambiguous-consensus")
        self.assertIsNone(r.final.profile)
        self.assertEqual(len(r.attempts),1)

    def test_training_is_repeatable(self):
        im,_=fixture();st=detect_staffs(im)[0];a=automatic_seed(im,st);b=automatic_seed(im,st)
        self.assertEqual(a.seeds,b.seeds)
        self.assertEqual(a.status,b.status)

if __name__=="__main__":unittest.main()
