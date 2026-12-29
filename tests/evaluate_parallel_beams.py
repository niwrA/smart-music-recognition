"""Reproduce the original directed-beam visual stress matrix."""
import json
from collections import Counter
from test_parallel_beams import fixture,recognize,events

def evaluate():
    statuses=Counter();failures=[];total=matched=extra=0;artifacts=0
    for s in (12,16,24):
        for offset in (-.35,0,.35):
            for mode in ("eighth","quarter","both","mixed"):
                for reverse in (False,True):
                    im,truth=fixture(s,round(offset*s),mode,reverse)
                    r=recognize(im);pred=events(r) if r.decoding is not None else []
                    statuses[r.status]+=1;total+=len(truth)
                    matched+=len(set(truth)&set(pred));extra+=len(set(pred)-set(truth))
                    artifacts+=len(r.explained_artifacts)
                    if sorted(truth)!=pred or r.status!="complete-candidate":
                        failures.append(dict(scale=s,offset=offset,mode=mode,reverse=reverse,
                            status=r.status,exact=sorted(truth)==pred))
    return dict(measures=sum(statuses.values()),expected_events=total,matched_events=matched,
                extra_events=extra,statuses=dict(statuses),explained_artifacts=artifacts,failures=failures)

if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
