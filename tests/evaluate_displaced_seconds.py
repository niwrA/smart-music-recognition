"""Generated displaced-second visual matrix; complete head-set comparisons."""
import json
from collections import Counter
from test_displaced_seconds import fixture as single_fixture,recognize as single_recognize
from test_parallel_beams import fixture,recognize
from test_beamed_chords import events

def evaluate():
    statuses=Counter();failures=[];total=matched=extra=heads=matched_heads=0
    isolated=isolated_exact=0
    for s in (12,16,24):
        for direction in (-1,1):
            for steps in ((3,4),(2,3),(2,3,5),(2,3,4)):
                cs,bad=single_recognize(single_fixture(s,steps,direction))
                isolated+=1
                correct=len(cs)==1 and not bad and cs[0].as_chord(2).steps==steps and cs[0].stem.direction==direction
                isolated_exact+=correct
                if not correct:failures.append(dict(case=[s,direction,steps],type="isolated"))
        for mode,chord in (("eighth","all"),("mixed","all"),("both","both"),("quarter","all")):
            for reverse in (False,True):
                for offset in (-.35,0,.35):
                    im,t=fixture(s,round(offset*s),mode=mode,chord_mode=chord,reverse=reverse,second_chords=True)
                    r=recognize(im);p=events(r)
                    statuses[r.status]+=1;total+=len(t)
                    match=set(t)&set(p);matched+=len(match);extra+=len(set(p)-set(t))
                    heads+=sum(len(e[3]) for e in t);matched_heads+=sum(len(e[3]) for e in match)
                    if p!=sorted(t) or r.status!="complete-candidate":
                        failures.append(dict(case=[s,mode,reverse,offset],status=r.status,exact=p==sorted(t)))
    return dict(isolated_cases=isolated,isolated_exact=isolated_exact,measures=sum(statuses.values()),
                expected_events=total,matched_events=matched,extra_events=extra,
                expected_head_memberships=heads,matched_head_memberships=matched_heads,statuses=dict(statuses),failures=failures)

if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
