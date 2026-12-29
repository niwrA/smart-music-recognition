"""Development comparison on generated held-back regions; no private data."""
import json
from test_auto_seed import fixture
from smart_music_recognition.vision import detect_staffs,filled_head_candidates,_ink
from smart_music_recognition.opening import _stem_support
from smart_music_recognition.auto_seed import automatic_seed,detect_after_seed,bank_candidates


def metrics(found,expected,s):
    def hit(h,c):return abs(h.x-c[0])<=.4*s and h.staff_step_from_top==c[2]
    return dict(matched=sum(any(hit(h,c) for h in found) for c in expected),
                extra=sum(not any(hit(h,c) for c in expected) for h in found))


def run():
    rows=[]
    for rx,ry in [(.42,.34),(.48,.36),(.52,.40),(.68,.44),(.78,.43)]:
        row=dict(radius_x=rx,radius_y=ry,fixtures=0,seeded=0,expected=0,
                 generic=dict(matched=0,extra=0),bank=dict(matched=0,extra=0),adaptive=dict(matched=0,extra=0),adaptive_or_generic=dict(matched=0,extra=0))
        for s in (12,16,24):
            im,ct=fixture(rx,ry,s,decoy=True);st=detect_staffs(im)[0];r=automatic_seed(im,st)
            row['fixtures']+=1;row['seeded']+=r.profile is not None
            expected=ct[3:];row['expected']+=len(expected)
            generic=[h for h in filled_head_candidates(im,st) if h.x>=r.end_x and _stem_support(_ink(im),st,h)]
            bank=bank_candidates(im,st,r.end_x,st.right+1)
            adaptive=detect_after_seed(im,st,r)
            union=generic+[h for h in adaptive if not any(abs(h.x-g.x)<.65*s and abs(h.y-g.y)<.4*s for g in generic)]
            for label,found in [('generic',generic),('bank',bank),('adaptive',adaptive),('adaptive_or_generic',union)]:
                m=metrics(found,expected,s)
                for k,v in m.items():row[label][k]+=v
        rows.append(row)
    return rows

if __name__=="__main__":print(json.dumps(run(),indent=2))
