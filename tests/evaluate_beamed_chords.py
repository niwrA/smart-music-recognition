"""Original visual chord stacks and shared-head recognition matrix."""
import json
from collections import Counter
from test_beamed_chords import fixture,recognize,events
from test_voice_assignment import fixture as shared_fixture,recognize as shared_recognize

def evaluate():
    statuses=Counter();failures=[];total=matched=extra=heads=matched_heads=0
    def check(r,truth,tag):
        nonlocal total,matched,extra,heads,matched_heads
        pred=events(r);statuses[r.status]+=1;total+=len(truth)
        match=set(truth)&set(pred)
        matched+=len(match);extra+=len(set(pred)-set(truth))
        heads+=sum(len(e[3]) for e in truth);matched_heads+=sum(len(e[3]) for e in match)
        if sorted(truth)!=pred or r.status!="complete-candidate":
            failures.append(dict(case=tag,status=r.status,exact=sorted(truth)==pred))
    for s in (12,16,24):
        for offset in (-.35,0,.35):
            for mode,chord in (("eighth","all"),("mixed","all"),("both","both"),("quarter","all")):
                for reverse in (False,True):
                    im,t=fixture(s,round(offset*s),mode=mode,reverse=reverse,chord_mode=chord)
                    check(recognize(im),t,[s,offset,mode,reverse])
        quarters=tuple((j,2,False) for j in (0,2,4,6))
        for onset in (0,2,4,6):
            im,t=shared_fixture(s,patterns=(quarters,quarters),shared_at=onset)
            check(shared_recognize(im),[(v,o,d,(k,)) for v,o,d,k in t],[s,"shared",onset])
    return dict(measures=sum(statuses.values()),expected_events=total,matched_events=matched,extra_events=extra,
                expected_head_memberships=heads,matched_head_memberships=matched_heads,
                statuses=dict(statuses),failures=failures)

if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
