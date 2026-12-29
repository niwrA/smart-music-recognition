"""Reproducible original cross-staff primary beam matrix."""
import json
from collections import Counter
from test_cross_staff import fixture,recognize,events

def evaluate():
    statuses=Counter();failures=[];total=matched=extra=groups=0
    for s in (12,16,24):
        for gap in (5,6):
            for pattern in ((1,2,1,2),(2,1,2,1),(1,1,2,2),(2,2,1,1)):
                for slope in (0,-.03,.03):
                    im,t=fixture(s,gap,pattern,slope,varied=bool(slope));r=recognize(im);p=events(r)
                    statuses[r.status]+=1;total+=len(t)
                    matched+=len(set(t)&set(p));extra+=len(set(p)-set(t))
                    groups+=sum({n.staff for n in g.members}=={1,2} for g in r.groups)
                    if p!=t or r.status!="complete-candidate" or len(r.groups)!=2:
                        failures.append(dict(case=[s,gap,pattern,slope],status=r.status,exact=p==t,groups=len(r.groups)))
    return dict(measures=sum(statuses.values()),expected_events=total,matched_events=matched,extra_events=extra,
                confirmed_cross_staff_groups=groups,statuses=dict(statuses),failures=failures)
if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
