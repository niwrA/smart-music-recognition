"""Experimental single-voice chord recovery from existing visual traces."""
from dataclasses import dataclass
from .voice_model import OnsetColumn,VoiceResult,from_monophonic,from_chord,decode_voices
from .measure_reader import _nonstaff_ink,_residual,Evidence

@dataclass(frozen=True)
class ChordMeasureRead:
    status: str
    columns: tuple[OnsetColumn,...]
    decoding: VoiceResult
    image_issues: tuple[tuple[int,int,str],...]

def read_chord_measure(image,staff,start,end,capacity,reading,chords):
    """Recover isolated distinct chord windows, retaining unresolved ink.

    No replacement of competing multi-centre/marked observations; the caller
    retains the original monophonic trace and chord evidence. Chord accidentals
    and articulation are not decoded by this adapter.
    """
    columns=[];issues=[];used=set();s=staff.spacing
    local,y0,_=_nonstaff_ink(image,staff,start,end)
    for step in reading.steps:
        a,b=step.interval
        matches=[(i,c) for i,c in enumerate(chords) if a<=c.x<b]
        if (len(matches)==1 and step.observation is None and not step.group_observations
                and step.issue in ("multiple-note-steps","unexplained-filled-head","no-supported-event","multiple-event-centres")):
            i,c=matches[0]
            # Do not silently hide distinct supported notes/rests or unknown
            # filled centres outside the shared stem's pitch set.
            def matches_head(x,k):return any(abs(h.x-x)<=.55*s and h.staff_step_from_top==k for h in c.heads)
            if (all(e.family=="filled" and all(h.kind=="note" and matches_head(e.x,h.step) for h in e.alternatives) for e in step.evidence)
                and all(matches_head(h.x,h.staff_step_from_top) for h in step.unsupported)):
                o=from_chord(c)
                columns.append(OnsetColumn(o.x,(o,)));used.add(i)
                envelope=Evidence("chord",c.x,(a,y0,b,y0+len(local)),(),c,c.support_boxes)
                residual=_residual(local,start,y0,a,b,(envelope,),s)
                if residual>=max(2,round(.055*s*s)):issues.append((a,b,"outside-chord-envelope"))
                continue
        if step.issue:issues.append((a,b,step.issue))
        for o in step.group_observations or ((step.observation,) if step.observation else ()):
            q=from_monophonic(o);columns.append(OnsetColumn(q.x,(q,)))
    for i,c in enumerate(chords):
        if i not in used:issues.append((c.x,c.x+1,"unresolved-chord-candidate"))
    columns.sort(key=lambda c:c.x)
    result=decode_voices(columns,(capacity,))
    return ChordMeasureRead("unresolved-image-evidence" if issues else result.status,tuple(columns),result,tuple(issues))
