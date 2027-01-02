"""Deterministic original semantic benchmark, independent of image recognition.

Known onset groups and eligible voices are supplied. One duration alternative
per measure has a higher visual utility than truth; grammar must resolve it.
"""
import json
import random
from collections import Counter
from fractions import Fraction
from smart_music_recognition.voice_model import Head,EventHypothesis,EventObservation,OnsetColumn,decode_voices

def evaluate():
    rng=random.Random(82631)
    totals=dict(measures=0,voices=0,events=0,chords=0,heads=0,exact_events=0,
                complete_candidates=0,unresolved=0,insertions=0,deletions=0,
                higher_scoring_duration_decoys=0)
    statuses=Counter()
    for count,voices in ((24,1),(48,2)):
        for _ in range(count):
            truth={};groups={};first=True
            for v in range(voices):
                t=Fraction(0)
                while t<8:
                    dur=Fraction(rng.choice([d for d in (1,2,4) if d<=8-t]))
                    heads=tuple(Head(1,k) for k in sorted(rng.sample(range(1,9),rng.choice((0,1,1,2,3)))))
                    ident=f"{v}-{t}";h=EventHypothesis(dur,heads,.90,(v,))
                    alts=(h,)
                    if first:
                        alts=(EventHypothesis(dur+1,heads,.98,(v,)),h)
                        first=False;totals["higher_scoring_duration_decoys"]+=1
                    groups.setdefault(t,[]).append(EventObservation(ident,20+round(t*20),alts))
                    truth[ident]=(v,t,dur,heads)
                    t+=dur
            cols=tuple(OnsetColumn(20+round(t*20),tuple(groups[t])) for t in sorted(groups))
            r=decode_voices(cols,(8,)*voices)
            pred={e.observation_id:(e.voice,e.onset,e.hypothesis.duration,e.hypothesis.heads) for e in r.strongest.events}
            statuses[r.status]+=1
            totals["measures"]+=1;totals["voices"]+=voices;totals["events"]+=len(truth)
            totals["chords"]+=sum(len(t[3])>1 for t in truth.values());totals["heads"]+=sum(len(t[3]) for t in truth.values())
            totals["exact_events"]+=sum(pred.get(id)==t for id,t in truth.items())
            totals["complete_candidates"]+=r.status=="complete-candidate"
            totals["unresolved"]+=r.status!="complete-candidate"
            totals["insertions"]+=len(set(pred)-set(truth));totals["deletions"]+=len(set(truth)-set(pred))
    return {**totals,"statuses":dict(statuses)}

if __name__=="__main__":print(json.dumps(evaluate(),indent=2))
