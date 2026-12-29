"""Original development matrix of independently linked secondary beams."""
import json
from collections import Counter
from test_cross_staff_mixed import fixture
from test_cross_staff import recognize,events

def evaluate():
    statuses=Counter();failures=[];total=matched=extra=confirmed=0
    for s in (12,16,24):
        for gap in (5,6):
            for side in (-1,1):
                for reverse in (False,True):
                    for pattern,slope in (((1,2,1),0),((2,1,2),0),((1,1,2),.03),((2,2,1),-.03)):
                        im,t=fixture(s,gap,pattern,side,reverse,slope)
                        r=recognize(im);p=events(r);statuses[r.status]+=1;total+=len(t)
                        matched+=len(set(t)&set(p));extra+=len(set(p)-set(t))
                        correct=tuple((1,2,2) if reverse else (2,2,1))
                        confirmed+=sum(g.stem_counts==correct for g in r.groups)
                        if p!=t or r.status!="complete-candidate" or len(r.groups)!=4:
                            failures.append(dict(case=[s,gap,side,reverse,pattern,slope],status=r.status,exact=p==t,groups=len(r.groups)))
    return dict(measures=sum(statuses.values()),expected_events=total,matched_events=matched,extra_events=extra,
                confirmed_mixed_groups=confirmed,statuses=dict(statuses),failures=failures)
if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
