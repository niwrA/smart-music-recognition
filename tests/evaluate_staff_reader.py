"""Reproducible original generated benchmark; no real-score material.

Generated truth is independent of recognizer outputs. These fixtures probe
explicit headers, staff boundaries, pitch/duration and two-staff pairing;
they are not a representative held-out real-score or polyphony benchmark.
"""
from collections import Counter
import json
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.staff_reader import read_staff,read_grand_staff
from test_staff_reader import exercise,grand,comparison

def evaluate():
    groups={}
    def add(group,r,truth,bars):
        c=groups.setdefault(group,Counter())
        c["staves"]+=1
        c["reference_measures"]+=len(truth)
        c["boundary_matches"]+=sum(any(abs(b.x-x)<=1 for b in r.boundaries) for x in bars)
        c["predicted_boundaries"]+=len(r.boundaries)
        c["complete_staff_candidates"]+=r.status=="complete-staff-candidate"
        c["complete_measure_candidates"]+=sum(m.reading is not None and m.reading.status=="complete-candidate" for m in r.measures)
        for q in comparison(r,truth):
            for field in ("reference_events","prediction_events","exact_events","pitch_matches","duration_matches","substitutions","insertions","deletions","unknown_pitch"):
                c[field]+=getattr(q,field)
    for i in range(8):
        im,t,bars=exercise(14000+i*29,12,"treble" if i%2 else "bass",6)
        add("single_staff",read_staff(im,detect_staffs(im)[0]),t,bars)
    for i in range(4):
        im,t,bars=grand(27000+i*37,12,6)
        r=read_grand_staff(im,*detect_staffs(im))
        for st,truth in zip((r.upper,r.lower),t):add("grand_staff",st,truth,bars)
        groups["grand_staff"]["systems"]+=1
        groups["grand_staff"]["paired_candidates"]+=r.status=="paired-monophonic-candidate"
    return {k:dict(v) for k,v in groups.items()}

if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
