"""Reproduce the displaced-rest/partial-voice geometric stress matrix."""
import json
from collections import Counter
from test_voice_assignment import fixture,recognize,events
from test_parallel_rests import PATTERNS

def evaluate():
    statuses=Counter();failures=[];total=matched=extra=0
    for s in (12,16,24):
        for offset in (-.35,0,.35):
            for key,pattern in PATTERNS.items():
                im,truth=fixture(s,round(offset*s),patterns=pattern)
                r=recognize(im);pred=events(r) if r.decoding else []
                statuses[r.status]+=1;total+=len(truth)
                matched+=len(set(truth)&set(pred));extra+=len(set(pred)-set(truth))
                expected="partial-voice-candidate" if key in ("late-entry","early-exit","middle") else "complete-candidate"
                if sorted(truth)!=pred or r.status!=expected:
                    failures.append(dict(scale=s,offset=offset,pattern=key,status=r.status,
                                         exact=sorted(truth)==pred))
    return dict(measures=sum(statuses.values()),expected_events=total,matched_events=matched,
                extra_events=extra,statuses=dict(statuses),failures=failures)

if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
