"""Original isolated shared-head visual cases; not a real-score benchmark."""
import json
from collections import Counter
from test_parallel_beams import fixture,recognize,events

def evaluate():
    statuses=Counter();failures=[]
    total=matched=extra=shared_pairs=0
    for s in (12,16,24):
        for mode in ("quarter","both","mixed-quarter","mixed-both"):
            for reverse in (False,True):
                for onset in (0,2):
                    im,truth=fixture(s,mode=mode,reverse=reverse,shared_at=onset)
                    r=recognize(im)
                    pred=events(r) if r.decoding is not None else []
                    statuses[r.status]+=1;total+=len(truth)
                    matched+=len(set(truth)&set(pred))
                    extra+=len(set(pred)-set(truth))
                    shared=[e for e in r.visual_events if isinstance(e.evidence,tuple) and e.evidence[0]=="shared-head"]
                    pair=(len(shared)==2 and len({e.observation.id for e in shared})==2
                          and {e.direction for e in shared}=={-1,1})
                    shared_pairs+=pair
                    if sorted(truth)!=pred or r.status!="complete-candidate" or not pair:
                        failures.append(dict(case=[s,mode,reverse,onset],status=r.status,
                                             exact=sorted(truth)==pred,shared_pair=pair))
    return dict(measures=sum(statuses.values()),expected_events=total,matched_events=matched,
                extra_events=extra,confirmed_shared_pairs=shared_pairs,statuses=dict(statuses),failures=failures)

if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
