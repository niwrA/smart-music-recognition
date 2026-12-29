"""Original isolated shape fixtures with independent labels, no source score."""
import math
import unittest
from PIL import Image,ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.measure_evidence import note_observations
from smart_music_recognition.predictive import decode_measure,greedy_measure


def fixture(durations,spacing=16,weak_index=None,direction=-1):
    s=spacing;left=round(2*s);y0=round(5*s); w=round((8*len(durations)+4)*s)
    image=Image.new('L',(w,round(13*s)),255);d=ImageDraw.Draw(image)
    for i in range(5): d.line((left,y0+i*s,w-left,y0+i*s),fill=0,width=max(1,round(.07*s)))
    ys=[3.5,2.5,3.,4.]
    for i,duration in enumerate(durations):
        x=left+(4+8*i)*s; y=y0+ys[i%len(ys)]*s
        theta=-.30; pts=[]
        for j in range(80):
            a=2*math.pi*j/80;xx=.6875*math.cos(a);yy=.444*math.sin(a)
            pts.append((round(x+s*(xx*math.cos(theta)-yy*math.sin(theta))),round(y+s*(xx*math.sin(theta)+yy*math.cos(theta)))))
        d.polygon(pts,fill=0)
        sx=round(x-direction*.54*s);sy=round(y+direction*3.1*s)
        d.line((sx,sy,sx,round(y)),fill=0,width=max(1,round(.12*s)))
        if duration==1:
            length=.55 if i==weak_index else 1.4
            d.line([(sx,sy),(round(sx+length*s),round(sy-direction*.85*s)),(round(sx+(length-.1)*s),round(sy-direction*1.6*s))],fill=0,width=max(1,round(.21*s)))
    return image


class MeasureEvidenceTests(unittest.TestCase):
    def test_isolated_flags_across_scales(self):
        for s in (12,16,24):
            with self.subTest(s=s):
                im=fixture([2,1,1,2],s);st=detect_staffs(im)[0]
                obs,diag,unknown=note_observations(im,st,st.left,st.right+1)
                self.assertEqual(len(obs),4)
                self.assertFalse(unknown)
                self.assertGreater(diag[1].flag_columns_fraction,diag[0].flag_columns_fraction)
                r=decode_measure(obs,6,beam_per_position=128)
                self.assertEqual([e.hypothesis.duration for e in r.best_complete.events],[2,1,1,2])
    def test_visual_weak_flag_reconsideration(self):
        im=fixture([2,1,2],16,weak_index=1);st=detect_staffs(im)[0]
        obs,diag,unknown=note_observations(im,st,st.left,st.right+1)
        self.assertEqual(len(obs),3)
        self.assertFalse(unknown)
        g=greedy_measure(obs,5);r=decode_measure(obs,5,beam_per_position=128)
        self.assertEqual([e.hypothesis.duration for e in r.best_complete.events],[2,1,2])
        self.assertNotEqual([e.hypothesis.duration for e in g.events],[2,1,2])


    def test_downward_flags_across_scales(self):
        for s in (12,16,24):
            im=fixture([2,1,1,2],s,direction=1);st=detect_staffs(im)[0]
            obs,diag,unknown=note_observations(im,st,st.left,st.right+1)
            self.assertEqual(len(obs),4)
            self.assertFalse(unknown)
            self.assertTrue(all(d.direction==1 for d in diag))
            r=decode_measure(obs,6,beam_per_position=128)
            self.assertEqual([e.hypothesis.duration for e in r.best_complete.events],[2,1,1,2])
