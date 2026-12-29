"""Probe what happens when distinctly sized supported glyphs coexist.

Small attached glyphs are a different geometric class, NOT asserted to be
false notes. They may correspond to grace notes or other supported symbols.
Neither generic nor adaptive evidence is discarded.
"""
import json, math
from PIL import ImageDraw
from test_auto_seed import fixture
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.auto_seed import automatic_seed,scan_after_seed


def run():
    totals={}
    for s in (12,16,24):
        im,ct=fixture(.68,.44,s,decoy=True)
        d=ImageDraw.Draw(im);small=[]
        for x,step in [(34,4),(42,6),(50,4)]:
            x=(x+3)*s;y=round((4+step/2)*s)
            # Attached small-shape family, not representative of a particular font.
            d.ellipse((x-round(.36*s),y-round(.29*s),x+round(.36*s),y+round(.29*s)),fill=0)
            d.line((x+round(.32*s),y,x+round(.32*s),y-round(2.1*s)),fill=0,width=max(1,round(.08*s)))
            small.append((x,y,step))
        st=detect_staffs(im)[0];r=automatic_seed(im,st);e=scan_after_seed(im,st,r)
        def score(heads,expected):return sum(any(abs(h.x-x)<=.4*s and h.staff_step_from_top==step for h in heads) for x,y,step in expected)
        for label,heads in [("fixed-bank",e.generic),("adaptive",e.adaptive)]:
            t=totals.setdefault(label,{"main_family":0,"small_family":0,"candidates":0})
            t["main_family"]+=score(heads,ct[3:]);t["small_family"]+=score(heads,small);t["candidates"]+=len(heads)
    return {"main_family_expected":12,"small_family_expected":9,"comparison":totals}

if __name__=="__main__":print(json.dumps(run(),indent=2))
