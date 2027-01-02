"""Generated grand-staff-like fixtures; no external music."""
import unittest
from PIL import Image,ImageDraw
import numpy as np
from test_head_family import fixture
from smart_music_recognition.vision import detect_staffs,Candidate
from smart_music_recognition.head_family import fit_filled_family,search_family,FamilyMatch,predicted_shapes
from smart_music_recognition.ledger_search import *

def gap_fixture(s=16,ledger=True,dual=False):
    im=Image.new("L",(54*s,23*s),255);d=ImageDraw.Draw(im)
    for top in (4*s,15*s):
        for i in range(5):d.line((2*s,top+i*s,52*s,top+i*s),fill=0,width=max(1,round(.06*s)))
    x,y=26*s,11*s
    t=np.linspace(0,2*np.pi,100);angle=-.35
    for rx,ry,fill in ((.69,.43,0),(.47,.19,255)):
        u=rx*s*np.cos(t);v=ry*s*np.sin(t)
        d.polygon(list(zip(np.round(x+u*np.cos(angle)-v*np.sin(angle)).astype(int),np.round(y+u*np.sin(angle)+v*np.cos(angle)).astype(int))),fill=fill)
    sx=round(x-.6*s);d.line((sx,y,sx,y+3*s),fill=0,width=max(1,round(.09*s)))
    if ledger:
        for i in (11,12,13,14):d.line((x-round(.94*s),i*s,x+round(.94*s),i*s),fill=0)
    if dual:
        for i in (9,10):d.line((x-round(.94*s),i*s,x+round(.94*s),i*s),fill=0)
    return im

class LedgerTest(unittest.TestCase):
    def setUp(self):
        im,seeds,_=fixture();st=detect_staffs(im)[0]
        self.profile=fit_filled_family(im,st,seeds,context="A")
    def test_recovers_beyond_original_staff_crop(self):
        im=gap_fixture();a,b=detect_staffs(im)
        self.assertGreater(b.crop[1],11*16)
        original=search_family(im,b,self.profile,context="A",start_x=20*16,end_x=32*16)
        self.assertEqual(len(original),0)
        matches=search_ledger_extension(im,b,self.profile,context="A",staff_index=2,start_x=20*16,end_x=32*16,above=a)
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0].match.candidate.staff_step_from_top,-8)
        self.assertEqual(tuple(l.step for l in matches[0].lines),(-2,-4,-6,-8))
        other=search_ledger_extension(im,a,self.profile,context="A",staff_index=1,start_x=20*16,end_x=32*16,below=b)
        self.assertEqual(other,())
    def test_abstains_without_supporting_ledger_chain(self):
        im=gap_fixture(ledger=False);a,b=detect_staffs(im)
        self.assertEqual(search_ledger_extension(im,b,self.profile,context="A",staff_index=2,start_x=20*16,end_x=32*16,above=a),())
    def test_ownership_preserves_competing_assignments(self):
        im=gap_fixture(dual=True);a,b=detect_staffs(im)
        g=predicted_shapes(self.profile)[0]
        x,y=26*16,11*16
        qa=FamilyMatch(Candidate(x,y,14,.9),g,.9,.9,.1,True)
        qb=FamilyMatch(Candidate(x,y,-8,.9),g,.9,.9,.1,True)
        ink=np.asarray(im)<170
        la=ledger_line_evidence(ink,a,qa);lb=ledger_line_evidence(ink,b,qb)
        self.assertTrue(la and lb)
        resolved=resolve_ledger_ownership([LedgerMatch(1,qa,la),LedgerMatch(2,qb,lb)],(a,b))
        self.assertEqual(len(resolved),1)
        self.assertEqual(resolved[0].status,"competing-staves")
        self.assertEqual(len(resolved[0].alternatives),2)
    def test_ledger_steps(self):
        self.assertEqual(expected_ledger_steps(-5),(-2,-4))
        self.assertEqual(expected_ledger_steps(13),(10,12))
        self.assertEqual(expected_ledger_steps(8),())
