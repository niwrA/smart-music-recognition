"""Experimental two-voice image evidence and competing onset-column inference.

Support isolated filled/hollow heads, shared-stem chords, displaced rests,
independent beam chains and isolated shared heads with separate stem directions.
Stem direction is a bounded voice prior, not a hard assignment. Horizontal
proximity proposes onset grouping; exact rhythmic cursors decide feasibility.
No inferred rests or cross-staff voice assignment.
"""
from dataclasses import dataclass,replace
from fractions import Fraction
from .vision import _ink,filled_head_candidates
from .measure_evidence import stem_evidence
from .hollow_heads import hollow_head_candidates
from .chords import shared_stem_chords
from .beams import directed_beam_groups
from .block_rests import block_rest_candidates
from .short_rests import short_rest_candidates,DURATIONS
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
    explained_artifacts: tuple[object,...] = ()

def _voice_priors(o,direction):
    # Conventional upper voice prefers upward stems, lower voice downward.
    # Neither direction is excluded; rhythm can override a weak preference.
    preferred=0 if direction<0 else 1 if direction>0 else None
    return replace(o,alternatives=tuple(replace(h,eligible_voices=(v,),
        prior=min(.25,max(-.25,h.prior+(0 if preferred is None else .12 if v==preferred else -.06))))
        for h in o.alternatives for v in (0,1)))

def _visual_candidates(image,staff,start,end):
    s=staff.spacing;ink=_ink(image)
    bounded=replace(staff,left=start,right=end-1)
    filled=filled_head_candidates(image,bounded,min_match=.80)
    hollow=hollow_head_candidates(image,staff,start,end)
    chords,competing_chords=shared_stem_chords(image,staff,start,end,heads=filled)
    events=[];issues=[];explained=[]
    def is_same(a,b):
        return abs(a.x-b.x)<=.55*s and a.staff_step_from_top==b.staff_step_from_top
    def stem_key(d):return d.x,d.y,d.direction
    def continuous(d):
        a,b=d.stem_span
        return a>=staff.crop[1] and b<=staff.crop[3] and ink[a:b,d.stem_x].mean()>=.90
    def shared_stems(h,ds):
        # The two stems must be anchored to the same isolated physical head.
        # Flag/beam ink is assessed later, independently for each direction.
        nearby=[f for f in (*filled,*(q0.candidate for q0 in hollow))
                if not is_same(h,f) and abs(f.x-h.x)<=1.5*s]
        return (len(ds)==2 and not nearby and {d.direction for d in ds}=={-1,1}
                and ds[0].stem_x-ds[1].stem_x>=.65*s and all(continuous(d) for d in ds))
    def add(h,q,handled=()):
        ds=stem_evidence(ink,staff,h,start,end)
        shared=shared_stems(h,ds)
        if len(ds)!=1 and not shared:
            issues.append((h.x,h.x+1,"unsupported-or-competing-stem"));return
        headbox=q.box if q else (round(h.x-.8*s),round(h.y-.6*s),round(h.x+.8*s)+1,round(h.y+.6*s)+1)
        ring_score=(q.ring_coverage+q.minimum_arc_coverage)/2 if q is not None else 0.
        score=min(1.,h.match_score if q is None else max(ring_score,.8*ring_score+.2*.78))
        for i,d in enumerate(ds):
            if stem_key(d) in handled:continue
            if d.flag_columns_fraction>.20:
                issues.append((h.x,h.x+1,"unsupported-or-competing-stem"));continue
            if not continuous(d):
                issues.append((h.x,h.x+1,"disconnected-stem"));continue
            a,b=d.stem_span
            stembox=(round(d.stem_x-.16*s),a,round(d.stem_x+.16*s)+1,b)
            o=EventObservation(f"parallel-{h.x}-{h.y}-{d.direction}",h.x,(EventHypothesis(
                Fraction(2 if q is None else 4),(Head(1,h.staff_step_from_top),),score),))
            raw=("shared-head",h,q,tuple(ds)) if shared else (h,q,d)
            events.append(VisualEvent(_voice_priors(o,d.direction),d.direction,
                                      ((headbox,) if i==0 else ())+ (stembox,),raw))
    consumed=tuple(h for c in (*chords,*competing_chords) for h in c.heads)
    chord_by_anchor={};shared_by_anchor={};stems=[]
    for c in competing_chords:
        issues.append((c.x,c.x+1,"competing-shared-stem-ownership"))
    for c in chords:
        if any(is_same(h,q.candidate) for h in c.heads for q in hollow):
            issues.append((c.x,c.x+1,"competing-filled-hollow-chord"));continue
        d=c.stem;chord_by_anchor[stem_key(d)]=c;stems.append(d)
    # A validated chord stem is one graph node, not one node per head.
    eligible=[h for h in filled if not any(is_same(h,q) for q in consumed)
              and not any(is_same(h,q.candidate) for q in hollow)]
    for h in eligible:
        ds=stem_evidence(ink,staff,h,start,end)
        if len(ds)==1 and continuous(ds[0]):stems.append(ds[0])
        elif shared_stems(h,ds):
            for d in ds:
                stems.append(d)
                shared_by_anchor[stem_key(d)]=(h,tuple(ds))
    groups,rejected=directed_beam_groups(image,staff,stems)
    beam_heads=set()
    for chain in rejected:
        issues.append((chain[0].x,chain[-1].x+1,"unsupported-beam-chain"))
        beam_heads.update(stem_key(d) for d in chain)
    for g in groups:
        gid=f"parallel-beam-{g.stems[0].direction}-{g.stems[0].x}-{g.stems[0].y}"
        for i,(d,obs) in enumerate(zip(g.stems,g.observations)):
            key=stem_key(d);beam_heads.add(key)
            h=obs.alternatives[0];c=chord_by_anchor.get(key)
            if c is None:
                o=EventObservation(obs.id,obs.x,(EventHypothesis(h.duration,(Head(1,h.step),),h.evidence_score),),gid)
                extra=();raw=g
                if key in shared_by_anchor:
                    head,ds=shared_by_anchor[key]
                    o=replace(o,id=f"parallel-shared-beam-{d.x}-{d.y}-{d.direction}")
                    raw=("shared-head",head,None,ds,g)
            else:
                chord=c.as_chord(h.duration)
                o=from_chord(chord)
                o=replace(o,id=f"parallel-chord-{d.x}-{d.y}-{d.direction}",beam_group=gid,alternatives=tuple(replace(q,evidence_score=min(q.evidence_score,h.evidence_score)) for q in o.alternatives))
                extra=c.support_boxes;raw=(g,c)
            events.append(VisualEvent(_voice_priors(o,d.direction),d.direction,
                                      (g.support_boxes if i==0 else ())+extra,raw))
    for key,c in chord_by_anchor.items():
        if key in beam_heads:continue
        if c.stem.flag_columns_fraction>.20:
            issues.append((c.x,c.x+1,"unsupported-chord-flag-or-beam"));continue
        o=replace(from_chord(c.as_chord(2)),id=f"parallel-chord-{c.stem.x}-{c.stem.y}-{c.stem.direction}")
        events.append(VisualEvent(_voice_priors(o,c.stem.direction),c.stem.direction,c.support_boxes,c))
    for h in filled:
        if any(is_same(h,q) for q in consumed):continue
        if any(is_same(h,q.candidate) for q in hollow):
            issues.append((h.x,h.x+1,"competing-filled-hollow"));continue
        # A shared head may have two distinct graph nodes; a beamed stem
        # must not consume the other stem's independent duration.
        ds=stem_evidence(ink,staff,h,start,end)
        if ds and all(stem_key(d) in beam_heads for d in ds):continue
        add(h,None,beam_heads)
    for q in hollow:
        h=q.candidate
        # A double beam can mimic an open head. Reject only a weak,
        # non-enclosed ring whose entire ink belongs to a validated beam
        # and whose apparent stem actually belongs to that same chain.
        if q.enclosed_hole_area==0 and h.match_score<.70:
            ds=stem_evidence(ink,staff,h,start,end)
            x0,y0,x1,y1=q.box
            x0,y0=max(0,x0),max(0,y0);x1,y1=min(image.width,x1),min(image.height,y1)
            for g in groups:
                if not any(abs(d.stem_x-b.stem_x)<=.2*s for d in ds for b in g.stems):continue
                patch=ink[y0:y1,x0:x1].copy()
                if not patch.any():continue
                for a,b,c,d in g.support_boxes:
                    a,c=max(a,x0),min(c,x1);b,d=max(b,y0),min(d,y1)
                    if a<c and b<d:patch[b-y0:d-y0,a-x0:c-x0]=False
                if not patch.any():
                    explained.append((q,g));break
            else:
                g=None
            if g is not None:continue
        if any(is_same(h,f) for f in filled):continue
        if not q.stem_supported:
            issues.append((h.x,h.x+1,"unsupported-stemless-head"));continue
        add(h,q)
    seen=set();unique=[]
    for e in sorted(events,key=lambda e:(e.observation.x,e.observation.id)):
        boxes=tuple(b for b in e.support_boxes if b not in seen)
        seen.update(boxes);unique.append(replace(e,support_boxes=boxes))
    return unique,issues,tuple(explained)

def _rest_events(image,staff,start,end,notes):
    """Only independent, source-supported rest glyphs; never blank pixels."""
    s=staff.spacing
    local,y0,_=_nonstaff_ink(image,staff,start,end)
    boxes=tuple(b for e in notes for b in e.support_boxes)
    envelope=Evidence("parallel",start,(start,y0,end,y0+len(local)),(),None,boxes)
    if not any(_residual(local,start,y0,a,b,(envelope,),s)>=max(2,round(.055*s*s))
               for a,b in _ink_windows(local,start,s)):
        return [],[]
    def overlaps(a,b):
        return max(a[0],b[0])<min(a[2],b[2]) and max(a[1],b[1])<min(a[3],b[3])
    def independent(q):
        return not any(overlaps(q.box,b) for b in boxes)
    raw=[q for q in block_rest_candidates(image,staff,start,end,shifted=True) if independent(q)]
    raw += [q for q in short_rest_candidates(image,staff,start,end,
                center_offsets=tuple(i/2 for i in range(-4,5))) if independent(q)]
    groups=[];issues=[]
    for q in sorted(raw,key=lambda q:(-q.score,q.x,q.box)):
        matches=[g for g in groups if any(overlaps(q.box,r.box) for r in g)]
        if len(matches)>1:
            issues.append((q.box[0],q.box[2],"competing-rest-regions"));continue
        if matches:matches[0].append(q)
        else:groups.append([q])
    out=[]
    for g in groups:
        q=g[0];y=(q.box[1]+q.box[3]-1)/2
        # A displaced rest favours the nearby voice; conventional central
        # placement carries no voice preference. The rest has no stem.
        position=-1 if y<staff.lines_y[2]-.65*s else 1 if y>staff.lines_y[2]+.65*s else 0
        hs={}
        for r in g:
            duration=DURATIONS.get(r.symbol,4 if r.symbol=="rest.half" else 8)
            h=EventHypothesis(duration,(),r.score)
            if duration not in hs or h.evidence_score>hs[duration].evidence_score:hs[duration]=h
        o=EventObservation(f"parallel-rest-{q.x}-{q.box[1]}",q.x,tuple(hs.values()))
        out.append(VisualEvent(_voice_priors(o,position),0,(q.box,),tuple(g)))
    return out,issues

def onset_layouts(events,spacing,*,limit=32,feasible=None):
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
            candidate=cols+[OnsetColumn(obs[0].x,tuple(obs))]
            if feasible is None or feasible(tuple(candidate)):walk(j+1,candidate)
    walk(0,[])
    return tuple(layouts),truncated

def assign_voices(events,spacing,capacity,*,layout_limit=32):
    """Try alternative geometrical columns with two independent cursors."""
    caps=(capacity,capacity);prefix_truncated=False
    def feasible(cols):
        nonlocal prefix_truncated
        r=decode_voices(cols,caps,require_all=True)
        prefix_truncated |= r.search_truncated
        return r.search_truncated or len(r.strongest.events)==sum(len(c.observations) for c in cols)
    # Dense alternating beams can produce exponentially many split/merge
    # layouts. Try the all-evidence grammar first and prune an impossible
    # prefix only after an untruncated rhythmic search establishes failure.
    strict=[]
    if any(e.observation.beam_group for e in events):
        layouts,truncated=onset_layouts(events,spacing,limit=layout_limit,feasible=feasible)
        strict=[(cols,decode_voices(cols,caps,require_all=True)) for cols in layouts]
        if any(r.best_complete is not None for _,r in strict):
            results=strict;truncated |= prefix_truncated
        else:strict=[]
    if not strict:
        layouts,truncated=onset_layouts(events,spacing,limit=layout_limit)
        results=[(cols,decode_voices(cols,caps)) for cols in layouts]
    # Try partial coverage only if no full candidate explains all glyphs.
    # Preserve full interpretations as alternatives; partial status never
    # claims that a missing boundary span is a printed rest.
    full=list(results)
    if not any(r.best_complete is not None and not r.best_complete.unresolved for _,r in full):
        partial=[(cols,decode_voices(cols,(capacity,capacity),partial_voice=v))
                 for cols in layouts for v in (0,1)]
        supported=[(cols,r) for cols,r in partial if r.best_complete==r.strongest and
                   r.best_complete is not None and not r.strongest.unresolved]
        if supported:
            results=supported+full+[t for t in partial if t not in supported]
    results.sort(key=lambda t:(-t[1].strongest.utility,
        t[1].status not in ("complete-candidate","partial-voice-candidate"),repr(t[0])))
    cols,decoding=results[0]
    # Two distinct viable groupings can be ambiguous even when each
    # individual rhythmic path is unambiguous.
    competing=any(abs(decoding.strongest.utility-r.strongest.utility)<=.12 and
                  decoding.strongest.events!=r.strongest.events for _,r in results[1:])
    status=decoding.status
    if status in ("complete-candidate","partial-voice-candidate") and competing:status="ambiguous-onset-grouping"
    if status in ("complete-candidate","partial-voice-candidate") and (truncated or any(r.search_truncated for _,r in results)):
        status="candidate-search-truncated"
    return status,cols,decoding,tuple(r for _,r in results[1:]),tuple(c for c,_ in results[1:]),truncated

def read_parallel_measure(image,staff,start,end,capacity):
    """Narrow two-voice recovery; require observed opposing concurrent stems."""
    if not staff.left<=start<end<=staff.right+1:raise ValueError("invalid measure bounds")
    events,issues,explained=_visual_candidates(image,staff,start,end);s=staff.spacing
    if not any(a.direction*b.direction==-1 and abs(a.observation.x-b.observation.x)<=.75*s
               for i,a in enumerate(events) for b in events[i+1:]):
        return VoiceAssignmentRead("unsupported-voice-structure",tuple(events),(),None,tuple(issues),0,False,explained_artifacts=explained)
    rests,rest_issues=_rest_events(image,staff,start,end,events)
    events=sorted(events+rests,key=lambda e:(e.observation.x,e.observation.id));issues+=rest_issues
    local,y0,_=_nonstaff_ink(image,staff,start,end)
    boxes=tuple(box for e in events for box in e.support_boxes)
    envelope=Evidence("parallel",start,(start,y0,end,y0+len(local)),(),None,boxes)
    for a,b in _ink_windows(local,start,s):
        if _residual(local,start,y0,a,b,(envelope,),s)>=max(2,round(.055*s*s)):
            issues.append((a,b,"outside-parallel-envelope"))
    # Crowded or long intervals can be missegmented; abstain before decoding
    # beyond the supported search envelope.
    if len(events)>32 or any(sum(f.observation.x==e.observation.x for f in events)>8 for e in events):
        return VoiceAssignmentRead("unsupported-voice-density",tuple(events),(),None,tuple(issues),0,True,explained_artifacts=explained)
    status,cols,decoding,others,other_cols,truncated=assign_voices(events,s,capacity)
    if issues:status="unresolved-image-evidence"
    return VoiceAssignmentRead(status,tuple(events),cols,decoding,tuple(issues),len(set((cols,*other_cols))),truncated,others,other_cols,explained)
