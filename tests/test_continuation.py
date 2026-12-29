"""Original continuation systems and explicit scope controls."""
import unittest
from PIL import ImageDraw
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.staff_reader import read_staff,read_staff_sequence
from smart_music_recognition.continuation import context_from_header,InheritedMeter
from test_staff_reader import exercise,comparison

def item(seed,meter=True,clef="treble"):
    im,truth,_=exercise(seed,12,clef,2,meter=meter)
    return im,detect_staffs(im)[0],truth

class ContinuationTests(unittest.TestCase):
    def test_explicit_then_continuation_with_provenance(self):
        im,s,t=item(2);im2,s2,t2=item(18,False)
        a,b=read_staff_sequence([("system-1",im,s),("system-2",im2,s2)],scope="fixture-part")
        self.assertEqual(a.status,"complete-staff-candidate")
        self.assertEqual(b.status,"complete-staff-candidate")
        self.assertEqual(b.header.status,"continuation-candidate")
        self.assertEqual(b.header.meter,InheritedMeter("meter-4/4","system-1"))
        self.assertTrue(all(c.exact_measure for c in comparison(b,t2)))
    def test_no_context_across_scope(self):
        im,s,_=item(2);im2,s2,_=item(18,False)
        r=read_staff(im,s);c=context_from_header(r.header,scope="A",source="first")
        self.assertEqual(read_staff(im2,s2,context=c,scope="B").status,"unresolved-header")
    def test_unknown_prefix_does_not_disappear(self):
        im,s,_=item(2);im2,s2,_=item(18,False)
        r=read_staff(im,s);c=context_from_header(r.header,scope="A",source="first")
        ImageDraw.Draw(im2).rectangle((9*12,5*12,9*12+4,7*12),fill=0)
        self.assertEqual(read_staff(im2,s2,context=c,scope="A").status,"unresolved-header")
    def test_unresolved_system_breaks_context(self):
        im,s,_=item(2);im2,s2,_=item(18,False);im3,s3,_=item(19,False)
        ImageDraw.Draw(im2).rectangle((9*12,5*12,9*12+4,7*12),fill=0)
        r=read_staff_sequence([("a",im,s),("b",im2,s2),("c",im3,s3)],scope="A")
        self.assertEqual([x.status for x in r],["complete-staff-candidate","unresolved-header","unresolved-header"])

    def test_repeated_nonzero_signature_and_conflict(self):
        from test_pitch_context import fixture
        from smart_music_recognition.continuation import ContinuationContext,read_continuation_header
        s=12;im,_,_=item(18,False)
        source=fixture(1,(0,3),s)
        for srcx,dstx in ((6,8),(8,10)):
            im.paste(source.crop(((srcx-1)*s,3*s,(srcx+1)*s,11*s)),((dstx-1)*s,2*s))
        st=detect_staffs(im)[0]
        good=ContinuationContext("A",InheritedMeter("meter-4/4","source"),2)
        bad=ContinuationContext("A",InheritedMeter("meter-4/4","source"),1)
        self.assertEqual(read_continuation_header(im,st,good,scope="A").status,"continuation-candidate")
        self.assertEqual(read_continuation_header(im,st,bad,scope="A").status,"unresolved-header")

    def test_short_prefix_ink_is_retained_in_measure(self):
        from smart_music_recognition.continuation import read_continuation_header
        im,s,_=item(2);im2,s2,_=item(18,False)
        c=context_from_header(read_staff(im,s).header,scope="A",source="first")
        ImageDraw.Draw(im2).line((11.3*12,4*12-18,12*12,4*12-18),fill=0,width=1)
        h=read_continuation_header(im2,s2,c,scope="A")
        self.assertEqual(h.status,"continuation-candidate")
        self.assertEqual(h.key.status,"non-key-prefix-candidate")
        self.assertTrue(h.key.unexplained_groups)
        self.assertLess(h.event_start,h.key.unexplained_groups[0][0])
