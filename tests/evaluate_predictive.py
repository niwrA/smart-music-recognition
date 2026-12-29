"""Small generated development challenge. No external music material."""
from collections import Counter
from itertools import product
import json
from test_measure_evidence import fixture
from smart_music_recognition.vision import detect_staffs
from smart_music_recognition.measure_evidence import note_observations
from smart_music_recognition.predictive import decode_measure, greedy_measure


def run():
    out={}
    for weak in (False,True):
        c=Counter()
        for s,durations in product((12,16,24), ((2,2,2,2),(2,1,2,1,2),(1,2,2,1,2),(2,2,1,2,1),(1,1,2,2,2),(2,1,2),(1,2,1,2))):
            flags=[i for i,d in enumerate(durations) if d==1]
            if weak and not flags: continue
            idx=flags[len(flags)//2] if weak else None
            im=fixture(durations,s,weak_index=idx); st=detect_staffs(im)[0]
            obs,diag,unknown=note_observations(im,st,st.left,st.right+1)
            r=decode_measure(obs,sum(durations),beam_per_position=128);g=greedy_measure(obs,sum(durations))
            def exact(state):
                return state is not None and not state.unresolved and not unknown and tuple(x.hypothesis.duration for x in state.events)==durations
            c['cases']+=1;c['greedy_exact']+=exact(g);c['predictive_complete_exact']+=exact(r.best_complete)
            c['predictive_top_exact']+=exact(r.strongest);c['status_'+r.status]+=1
        out['weak_flag' if weak else 'clear_flags']=dict(c)
    return out

if __name__=='__main__': print(json.dumps(run(),indent=2))
