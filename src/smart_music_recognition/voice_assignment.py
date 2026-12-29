"""Experimental two-voice image evidence and competing onset-column inference.

Support isolated unflagged filled/hollow heads and shared-stem quarter chords.
Stem direction is a bounded voice prior, not a hard assignment. Horizontal
proximity proposes onset grouping; exact rhythmic cursors decide feasibility.
No inferred rests, polyphonic beaming or cross-staff voice assignment.
"""
from dataclasses import dataclass,replace
from fractions import Fraction
from .vision import _ink,filled_head_candidates
from .measure_evidence import stem_evidence
from .hollow_heads import hollow_head_candidates
from .chords import chord_candidates
from .measure_reader import _nonstaff_ink,_ink_windows,_residual,Evidence
from .voice_model import Head,EventHypothesis,EventObservation,OnsetColumn,VoiceResult,decode_voices,from_chord

@dataclass(frozen=True)
class VisualEvent:
    observation: EventObservation
    direction: int
    support_boxes: tuple[tuple[int,int,int,int],...]
    evidence: object

@dataclass(frozen=True)
class VoiceAssignmentRead:
    status: str
    visual_events: tuple[VisualEvent,...]
    columns: tuple[OnsetColumn,...]
    decoding: VoiceResult | None
    image_issues: tuple[tuple[int,int,str],...]
    layouts_examined: int
    grouping_truncated: bool
    alternate_decodings: tuple[VoiceResult,...] = ()
    alternate_columns: tuple[tuple[OnsetColumn,...],...] = ()

def _voice_priors(o,direction):
    # Conventional upper voice prefers upward stems, lower voice downward.
    # Neither direction is excluded; rhythm can override a weak preference.
    preferred=0 if direction<0 else 1
    return replace(o,alternatives=tuple(replace(h,eligible_voices=(v,),
        prior=min(.25,max(-.25,h.prior+(.12 if v==preferred else -.06))))
        for h in o.alternatives for v in (0,1)))

def _visual_candidates(image,staff,start,end):
    s=staff.spacing;ink=_ink(image)
    bounded=replace(staff,left=start,right=end-1)
    filled=filled_head_candidates(image,bounded,min_match=.80)
    hollow=hollow_head_candidates(image,staff,start,end)
    chords=chord_candidates(image,staff,start,end)
    events=[];issues=[]
    def is_same(a,b):
        return abs(a.x-b.x)<=.55*s and a.staff_step_from_top==b.staff_step_from_top
    def add(h,q):
        ds=stem_evidence(ink,staff,h,start,end)
        # A flagged or beamed stem is outside this narrow experiment.
        if len(ds)!=1 or ds[0].flag_columns_fraction>.20:
            issues.append((h.x,h.x+1,"unsupported-or-competing-stem"));return
        d=ds[0];a,b=d.stem_span
        if a<staff.crop[1] or b>staff.crop[3] or ink[a:b,d.stem_x].mean()<.90:
            issues.append((h.x,h.x+1,"disconnected-stem"));return
        headbox=q.box if q else (round(h.x-.8*s),round(h.y-.6*s),round(h.x+.8*s)+1,round(h.y+.6*s)+1)
        stembox=(round(d.stem_x-.16*s),a,round(d.stem_x+.16*s)+1,b)
        ring_score=(q.ring_coverage+q.minimum_arc_coverage)/2 if q is not None else 0.
        score=min(1.,h.match_score if q is None else max(ring_score,.8*ring_score+.2*.78))
        o=EventObservation(f"parallel-{h.x}-{h.y}",h.x,(EventHypothesis(
            Fraction(2 if q is None else 4),(Head(1,h.staff_step_from_top),),score),))
        events.append(VisualEvent(_voice_priors(o,d.direction),d.direction,(headbox,stembox),(h,q,d)))
    consumed=tuple(h for c in chords for h in c.heads)
    for c in chords:
        if any(is_same(h,q.candidate) for h in c.heads for q in hollow):
            issues.append((c.x,c.x+1,"competing-filled-hollow-chord"));continue
        o=from_chord(c)
        events.append(VisualEvent(_voice_priors(o,c.direction),c.direction,c.support_boxes,c))
    for h in filled:
        if any(is_same(h,q) for q in consumed):continue
        if any(is_same(h,q.candidate) for q in hollow):
            issues.append((h.x,h.x+1,"competing-filled-hollow"));continue
        add(h,None)
    for q in hollow:
        h=q.candidate
        if any(is_same(h,f) for f in filled):continue
        if not q.stem_supported:
            issues.append((h.x,h.x+1,"unsupported-stemless-head"));continue
        add(h,q)
    return sorted(events,key=lambda e:(e.observation.x,e.observation.id)),issues

def onset_layouts(events,spacing,*,limit=32):
    """Enumerate bounded split/merge alternatives for close distinct x groups.

    Exact same x observations share a column. Near x positions may either
    share a column or advance time; a group cannot span more than .75 spaces.
    No duration is inferred from spatial distance.
    """
    if spacing<=0 or limit<1:raise ValueError("invalid layout bounds")
    groups=[]
    for e in sorted(events,key=lambda e:(e.observation.x,e.observation.id)):
        x=e.observation.x
        if groups and groups[-1][0].x==x:groups[-1].append(e.observation)
        else:groups.append([e.observation])
    layouts=[];truncated=False
    def walk(i,cols):
        nonlocal truncated
        if len(layouts)>=limit:truncated=True;return
        if i==len(groups):layouts.append(tuple(cols));return
        obs=[]
        for j in range(i,min(i+2,len(groups))):
            if groups[j][0].x-groups[i][0].x>.75*spacing:break
            obs+=groups[j]
            if j>i and len(obs)>2:break
            walk(j+1,cols+[OnsetColumn(obs[0].x,tuple(obs))])
    walk(0,[])
    return tuple(layouts),truncated

def assign_voices(events,spacing,capacity,*,layout_limit=32):
    """Try alternative geometrical columns with two independent cursors."""
    layouts,truncated=onset_layouts(events,spacing,limit=layout_limit)
    results=[(cols,decode_voices(cols,(capacity,capacity))) for cols in layouts]
    results.sort(key=lambda t:(-t[1].strongest.utility,repr(t[0])))
    cols,decoding=results[0]
    # Two distinct viable groupings can be ambiguous even when each
    # individual rhythmic path is unambiguous.
    competing=any(abs(decoding.strongest.utility-r.strongest.utility)<=.12 and
                  decoding.strongest.events!=r.strongest.events for _,r in results[1:])
    status=decoding.status
    if status=="complete-candidate" and competing:status="ambiguous-onset-grouping"
    if status=="complete-candidate" and (truncated or any(r.search_truncated for _,r in results)):
        status="candidate-search-truncated"
    return status,cols,decoding,tuple(r for _,r in results[1:]),tuple(c for c,_ in results[1:]),truncated

def read_parallel_measure(image,staff,start,end,capacity):
    """Narrow two-voice recovery; require observed opposing concurrent stems."""
    if not staff.left<=start<end<=staff.right+1:raise ValueError("invalid measure bounds")
    events,issues=_visual_candidates(image,staff,start,end);s=staff.spacing
    if not any(a.direction!=b.direction and abs(a.observation.x-b.observation.x)<=.75*s
               for i,a in enumerate(events) for b in events[i+1:]):
        return VoiceAssignmentRead("unsupported-voice-structure",tuple(events),(),None,tuple(issues),0,False)
    local,y0,_=_nonstaff_ink(image,staff,start,end)
    boxes=tuple(box for e in events for box in e.support_boxes)
    envelope=Evidence("parallel",start,(start,y0,end,y0+len(local)),(),None,boxes)
    for a,b in _ink_windows(local,start,s):
        if _residual(local,start,y0,a,b,(envelope,),s)>=max(2,round(.055*s*s)):
            issues.append((a,b,"outside-parallel-envelope"))
    # Crowded or long intervals can be missegmented; abstain before decoding
    # beyond the supported search envelope.
    if len(events)>32 or any(sum(f.observation.x==e.observation.x for f in events)>8 for e in events):
        return VoiceAssignmentRead("unsupported-voice-density",tuple(events),(),None,tuple(issues),0,True)
    status,cols,decoding,others,other_cols,truncated=assign_voices(events,s,capacity)
    if issues:status="unresolved-image-evidence"
    return VoiceAssignmentRead(status,tuple(events),cols,decoding,tuple(issues),1+len(others),truncated,others,other_cols)
