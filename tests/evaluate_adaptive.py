"""Generated geometry challenge: trusted seed, subsequent independent pixels."""
import json
from test_adaptive import fixture
from smart_music_recognition.vision import Candidate,detect_staffs,filled_head_candidates,_ink
from smart_music_recognition.adaptive import learn_head_profile,adaptive_head_candidates
from smart_music_recognition.opening import _stem_support


def run():
    rows=[]
    for rx,ry in [(.42,.34),(.48,.36),(.52,.40),(.68,.44),(.78,.43)]:
        n=g=a=fp_g=fp_a=0
        for s in (12,16,24):
            im,ct=fixture(rx,ry,s);st=detect_staffs(im)[0];seed=Candidate(*ct[0],.95)
            p=learn_head_profile(im,st,seed,trusted=True)
            generic=[h for h in filled_head_candidates(im,st) if h.x>ct[0][0]+2*s and _stem_support(_ink(im),st,h)]
            adaptive=adaptive_head_candidates(im,st,p,start_x=ct[0][0]+2*s) if p else []
            def hit(h,c):return abs(h.x-c[0])<=.35*s and h.staff_step_from_top==c[2]
            n+=len(ct[1:]);g+=sum(any(hit(h,c) for h in generic) for c in ct[1:]);a+=sum(any(hit(h,c) for h in adaptive) for c in ct[1:]);fp_g+=sum(not any(hit(h,c) for c in ct[1:]) for h in generic);fp_a+=sum(not any(hit(h,c) for c in ct[1:]) for h in adaptive)
        rows.append(dict(radius_x=rx,radius_y=ry,expected=n,generic_detected=g,adaptive_detected=a,generic_extra=fp_g,adaptive_extra=fp_a))
    return rows

if __name__=='__main__':print(json.dumps(run(),indent=2))
