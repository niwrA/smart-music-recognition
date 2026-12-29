"""Original bounded two-voice cross-staff measures."""
import json
from collections import Counter
from test_cross_staff_accompaniment import fixture
from test_cross_staff import recognize,events

def evaluate():
    statuses=Counter();failures=[];total=matched=extra=accompaniment=ac_exact=0
    for s in (12,16,24):
        for staff in (1,2):
            for duration in (2,4):
                for offset in (-.35,0,.35):
                    for mode in ("eighth","mixed"):
                        im,t=fixture(s,6,staff,duration,offset,mode)
                        r=recognize(im);p=sorted(events(r));statuses[r.status]+=1
                        total+=len(t);m=set(t)&set(p);matched+=len(m);extra+=len(set(p)-set(t))
                        accompaniment+=sum(e[0]==1 for e in t);ac_exact+=sum(e[0]==1 for e in m)
                        if p!=t or r.status!="complete-candidate":
                            failures.append(dict(case=[s,staff,duration,offset,mode],status=r.status,exact=p==t,issues=r.image_issues))
    return dict(measures=sum(statuses.values()),expected_events=total,matched_events=matched,extra_events=extra,
                expected_accompaniment=accompaniment,matched_accompaniment=ac_exact,statuses=dict(statuses),failures=failures)
if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
