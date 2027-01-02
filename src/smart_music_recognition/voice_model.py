"""Bounded chord-aware rhythmic inference from visual observation columns.

A chord consumes one duration on one voice cursor, regardless of head count.
Columns express externally supported onset grouping, not a conversion of x
distance into time. Voice count/capacities are supplied constraints; no rests,
notes or silent gaps are invented. Scores are heuristic utilities.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

@dataclass(frozen=True)
class Head:
    staff: int
    step: int
    accidental: str | None = None

    def __post_init__(self):
        if not isinstance(self.staff,int) or self.staff<1 or not isinstance(self.step,int):
            raise ValueError("invalid staff pitch coordinate")
        if self.accidental not in (None,"sharp","flat","natural","double_sharp","double_flat"):
            raise ValueError("unsupported explicit accidental")

@dataclass(frozen=True)
class EventHypothesis:
    duration: Fraction
    heads: tuple[Head,...]
    evidence_score: float
    eligible_voices: tuple[int,...] = ()
    prior: float = 0.
    articulations: tuple[str,...] = ()
    augmentation_dots: int = 0

    def __post_init__(self):
        object.__setattr__(self,"duration",Fraction(self.duration))
        if self.duration<=0 or not isfinite(self.evidence_score) or not 0<=self.evidence_score<=1:
            raise ValueError("invalid duration or evidence")
        if len({(h.staff,h.step) for h in self.heads})!=len(self.heads):
            raise ValueError("duplicate pitch coordinate within chord")
        if len(set(self.eligible_voices))!=len(self.eligible_voices) or any(not isinstance(v,int) or v<0 for v in self.eligible_voices):
            raise ValueError("invalid voice constraints")
        if not isfinite(self.prior) or abs(self.prior)>.25 or self.augmentation_dots not in (0,1):
            raise ValueError("invalid prior or dot count")

    @property
    def kind(self):return "rest" if not self.heads else "note" if len(self.heads)==1 else "chord"

@dataclass(frozen=True)
class EventObservation:
    id: str
    x: int
    alternatives: tuple[EventHypothesis,...]
    beam_group: str | None = None

    def __post_init__(self):
        if not self.id or self.x<0 or not self.alternatives:raise ValueError("invalid event observation")

@dataclass(frozen=True)
class OnsetColumn:
    x: int
    observations: tuple[EventObservation,...]

    def __post_init__(self):
        if self.x<0 or not self.observations:raise ValueError("nonempty source column required")

@dataclass(frozen=True)
class VoiceEvent:
    observation_id: str
    x: int
    voice: int
    onset: Fraction
    hypothesis: EventHypothesis

@dataclass(frozen=True)
class VoiceState:
    cursors: tuple[Fraction,...]
    last_onset: Fraction | None = None
    events: tuple[VoiceEvent,...] = ()
    unresolved: tuple[str,...] = ()
    visual_utility: float = 0.
    prior_utility: float = 0.

    @property
    def utility(self):return self.visual_utility+self.prior_utility

@dataclass(frozen=True)
class UnnotatedBoundary:
    """Provisional boundary coverage, not an observed rest or silent note."""
    voice: int
    start: Fraction
    end: Fraction

@dataclass(frozen=True)
class VoiceResult:
    status: str
    strongest: VoiceState
    best_complete: VoiceState | None
    alternatives: tuple[VoiceState,...]
    search_truncated: bool
    unnotated_boundaries: tuple[UnnotatedBoundary,...] = ()

def from_monophonic(observation, *, staff=1, eligible_voices=()):
    """Lossless rhythmic/head adapter, before effective accidental mapping."""
    return EventObservation(observation.id,observation.x,tuple(EventHypothesis(
        h.duration, (Head(staff,h.step,h.accidental),) if h.kind=="note" else (),
        h.evidence_score,eligible_voices,h.prior,h.articulations,h.augmentation_dots)
        for h in observation.alternatives))

def from_chord(chord, *, staff=1, eligible_voices=()):
    """A shared-stem candidate; individual accidentals remain unread."""
    score=min(chord.stem_coverage,*(h.match_score for h in chord.heads),1.)
    return EventObservation(f"chord-{staff}-{chord.x}",chord.x,(EventHypothesis(
        chord.duration,tuple(Head(staff,h.staff_step_from_top) for h in chord.heads),
        score,eligible_voices),))

def decode_voices(columns, capacities, *, min_evidence=.55, max_states=4096,
                  beam_per_position=32, max_column_branches=10000, ambiguity_margin=.12,
                  partial_voice=None,require_all=False):
    """Bounded left-to-right search over exact parallel rhythmic cursors.

    Each retained event in a column must start at the same onset; distinct
    columns must advance time. Chords advance only their own voice once.
    Skips are explicit unresolved evidence; no voice is padded to capacity.
    Optionally one secondary voice may enter at a simultaneous onset
    anchored by a full voice. It must remain contiguous until its last
    observed event. No leading/trailing rests are generated.
    Voice names are caller identities, so unconstrained permutations can
    remain ambiguous. Not a calibrated classifier or automatic voice count.
    """
    columns=tuple(columns);caps=tuple(Fraction(c) for c in capacities)
    if not 1<=len(caps)<=4 or any(c<=0 for c in caps) or not 0<=min_evidence<=1 or min(max_states,beam_per_position,max_column_branches)<2 or ambiguity_margin<0:
        raise ValueError("invalid voice decoder constraints")
    if partial_voice is not None and (len(caps)!=2 or partial_voice not in (0,1) or caps[0]!=caps[1]):
        raise ValueError("partial voice requires two equal measure capacities")
    if any(b.x<=a.x for a,b in zip(columns,columns[1:])):raise ValueError("ordered distinct columns required")
    obs=tuple(o for col in columns for o in col.observations)
    if len({o.id for o in obs})!=len(obs):raise ValueError("duplicate observation identity")
    if any(v>=len(caps) for o in obs for h in o.alternatives for v in h.eligible_voices):raise ValueError("unknown voice")
    if any(len(col.observations)>8 for col in columns):raise ValueError("column exceeds supported bound")
    # A validated physical beam links consecutive notes of one voice;
    # stem direction itself is still only a soft prior.
    previous={};last_member={}
    for o in obs:
        if o.beam_group is not None:
            if any(not h.heads for h in o.alternatives):raise ValueError("beam member must be a note")
            previous[o.id]=last_member.get(o.beam_group)
            last_member[o.beam_group]=o.id
    active=[VoiceState(tuple(Fraction(0) for _ in caps))];truncated=False
    for col in columns:
        prior_active=active
        buckets={}
        retained=0
        def keep(nxt):
            nonlocal retained,truncated,buckets
            key=(nxt.cursors,nxt.last_onset)
            bucket=buckets.setdefault(key,[])
            if nxt in bucket:return
            bucket.append(nxt);retained+=1
            if len(bucket)>beam_per_position:
                bucket.sort(key=lambda q:(-q.utility,repr(q)))
                bucket.pop();retained-=1;truncated=True
            # Keep memory bounded during generation, not only after
            # generating the Cartesian product of all active states.
            if retained>2*max_states:
                ranked=sorted((q for b in buckets.values() for q in b),
                              key=lambda q:(-q.utility,repr(q)))[:max_states]
                buckets={}
                for q in ranked:buckets.setdefault((q.cursors,q.last_onset),[]).append(q)
                retained=len(ranked);truncated=True
        for state in active:
            branches=0
            def walk(i,cursors,events,skips,visual,prior,onset,used):
                nonlocal branches,truncated
                if branches>=max_column_branches:
                    truncated=True;return
                branches+=1
                if i==len(col.observations):
                    if partial_voice is not None and state.cursors[partial_voice]==0 and partial_voice in used and len(used)!=2:
                        return  # first event must share a supported onset with the full voice
                    nxt=VoiceState(cursors,onset if onset is not None else state.last_onset,
                                   state.events+events,state.unresolved+skips,visual,prior)
                    keep(nxt)
                    return
                o=col.observations[i]
                # Evidence-bearing branches before skip, so a branch cap
                # does not systematically prefer ignoring every observation.
                for h in sorted(o.alternatives,key=lambda a:-(a.evidence_score+a.prior)):
                    if h.evidence_score<min_evidence:continue
                    for v in h.eligible_voices or tuple(range(len(caps))):
                        t=cursors[v]
                        if v==partial_voice and state.cursors[v]==0 and v not in used:
                            # An exact anchor, never a guess based on x distance.
                            t=onset if onset is not None else state.cursors[1-v]
                        if v in used or (onset is not None and t!=onset) or (state.last_onset is not None and t<=state.last_onset) or t+h.duration>caps[v]:continue
                        predecessor=previous.get(o.id)
                        if predecessor is not None:
                            prev=next((e for e in state.events if e.observation_id==predecessor),None)
                            if prev is None or prev.voice!=v or prev.onset+prev.hypothesis.duration!=t:continue
                        c=list(cursors);c[v]=t+h.duration
                        walk(i+1,tuple(c),events+(VoiceEvent(o.id,o.x,v,t,h),),skips,
                             visual+h.evidence_score,prior+h.prior,t,used|{v})
                if not require_all:
                    walk(i+1,cursors,events,skips+(o.id,),visual-.7*max(h.evidence_score for h in o.alternatives),prior,onset,used)
            walk(0,state.cursors,(),(),state.visual_utility,state.prior_utility,None,set())
        active=[]
        for states in buckets.values():
            # Deduplicate identical paths; duplicate alternatives are not
            # independent evidence or a reason to report ambiguity.
            unique=sorted(set(states),key=lambda q:(-q.utility,repr(q)))
            if len(unique)>beam_per_position:truncated=True
            active.extend(unique[:beam_per_position])
        active.sort(key=lambda q:(-q.utility,repr(q)))
        if len(active)>max_states:truncated=True;active=active[:max_states]
        if not active:
            # In evidence-essential search, grammar may rule out a
            # prefix without any search truncation. Preserve that prefix.
            if require_all:
                q=prior_active[0];seen={e.observation_id for e in q.events}
                q=VoiceState(q.cursors,q.last_onset,q.events,tuple(o.id for o in obs if o.id not in seen),q.visual_utility,q.prior_utility)
                return VoiceResult("candidate-search-truncated" if truncated else "unresolved",q,None,(),truncated)
            # A deliberately tiny branch budget can exhaust the search.
            return VoiceResult("candidate-search-truncated",state,None,(),True)
    strongest=active[0]
    def completed(q):
        if partial_voice is None:return q.cursors==caps
        # A partial candidate must contain a real secondary event and
        # an unnotated boundary span, not just another full-voice path.
        secondary=[e for e in q.events if e.voice==partial_voice]
        return (q.cursors[1-partial_voice]==caps[1-partial_voice] and bool(secondary)
                and (secondary[0].onset>0 or q.cursors[partial_voice]<caps[partial_voice]))
    complete=[q for q in active if completed(q)]
    best=complete[0] if complete else None
    if not best or strongest!=best:status="unresolved"
    elif best.unresolved:status="candidate-with-unexplained-evidence"
    elif len(complete)>1 and best.utility-complete[1].utility<=ambiguity_margin:status="ambiguous"
    elif truncated:status="candidate-search-truncated"
    else:status="complete-candidate" if partial_voice is None else "partial-voice-candidate"
    boundaries=[]
    if partial_voice is not None and best==strongest and not strongest.unresolved:
        first=next(e.onset for e in strongest.events if e.voice==partial_voice)
        end=strongest.cursors[partial_voice]
        if first>0:boundaries.append(UnnotatedBoundary(partial_voice,Fraction(0),first))
        if end<caps[partial_voice]:boundaries.append(UnnotatedBoundary(partial_voice,end,caps[partial_voice]))
    return VoiceResult(status,strongest,best,tuple(active[:5]),truncated,tuple(boundaries))
