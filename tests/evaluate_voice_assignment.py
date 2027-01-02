"""Reproduce the original geometric two-voice recognition stress matrix."""
import json
from collections import Counter
from test_voice_assignment import fixture,recognize,events

def evaluate():
    statuses=Counter();failures=[];exact=0;total=0
    for s in (12,16,24):
        for offset in (-.35,0,.35):
            for reverse in (False,True):
                for variant in (0,1,2):
                    im,truth=fixture(s,round(offset*s),reverse=reverse,variant=variant)
                    r=recognize(im);pred=events(r) if r.decoding is not None else []
                    statuses[r.status]+=1;total+=len(truth)
                    exact+=len(set(truth)&set(pred))
                    if sorted(truth)!=pred or r.status!="complete-candidate":
                        failures.append(dict(scale=s,offset=offset,reverse=reverse,variant=variant,
                            status=r.status,exact=sorted(truth)==pred))
    return dict(measures=sum(statuses.values()),expected_events=total,matched_events=exact,
                statuses=dict(statuses),failures=failures)

if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
