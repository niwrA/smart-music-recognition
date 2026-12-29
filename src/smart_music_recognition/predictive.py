"""Experimental left-to-right monophonic hypothesis decoder.

The input lattice represents visual observations, not recognized notes. Scores
are heuristic utilities; no musical events can be generated without evidence.
The caller must supply confirmed measure capacity and region boundaries.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite


@dataclass(frozen=True)
class Hypothesis:
    kind: str  # note, rest
    duration: Fraction
    evidence_score: float
    step: int | None = None  # staff lattice coordinate, not absolute pitch
    accidental: str | None = None
    prior: float = 0.0  # separately authored, soft and bounded
    articulations: tuple[str, ...] = ()
    augmentation_dots: int = 0

    def __post_init__(self):
        if self.kind not in ("note", "rest") or self.duration <= 0:
            raise ValueError("unsupported kind or non-positive duration")
        if (self.kind == "note") != (self.step is not None):
            raise ValueError("note needs staff step; rest must not have one")
        if not isfinite(self.evidence_score) or not 0 <= self.evidence_score <= 1:
            raise ValueError("evidence score must be within [0,1]")
        if self.augmentation_dots not in (0,1):
            raise ValueError("unsupported augmentation count")
        if not isfinite(self.prior) or abs(self.prior) > .25:
            raise ValueError("prior must be bounded within [-.25,.25]")


@dataclass(frozen=True)
class Observation:
    id: str
    x: int
    alternatives: tuple[Hypothesis, ...]

    def __post_init__(self):
        if not self.id or self.x < 0 or not self.alternatives:
            raise ValueError("observation requires identity, source position and alternatives")


@dataclass(frozen=True)
class Selected:
    observation_id: str
    x: int
    onset: Fraction
    hypothesis: Hypothesis
    effective_accidental: str | None


@dataclass(frozen=True)
class State:
    used: Fraction = Fraction(0)
    visual_utility: float = 0.0
    prior_utility: float = 0.0
    events: tuple[Selected, ...] = ()
    unresolved: tuple[str, ...] = ()
    accidentals: tuple[tuple[int, str], ...] = ()

    @property
    def utility(self):
        return self.visual_utility + self.prior_utility


@dataclass(frozen=True)
class Result:
    status: str
    strongest: State
    best_complete: State | None
    alternatives: tuple[State, ...]
    search_truncated: bool


def _take(state, obs, hypo):
    alter = dict(state.accidentals)
    effective = None
    if hypo.kind == "note":
        if hypo.accidental is not None:
            alter[hypo.step] = hypo.accidental
        effective = alter.get(hypo.step)  # unknown/default key not invented
    item = Selected(obs.id, obs.x, state.used, hypo, effective)
    return State(state.used+hypo.duration, state.visual_utility+hypo.evidence_score,
                 state.prior_utility+hypo.prior, state.events+(item,),
                 state.unresolved, tuple(sorted(alter.items())))


def _skip(state, obs):
    # Skips represent unexplained image evidence, not proof it is irrelevant.
    return State(state.used, state.visual_utility-.7*max(h.evidence_score for h in obs.alternatives),
                 state.prior_utility, state.events, state.unresolved+(obs.id,), state.accidentals)


def decode_measure(observations, capacity, *, min_evidence=.55, beam_per_position=12,
                   max_states=4096, ambiguity_margin=.12, alternatives=5):
    """Predict durations that fit remaining rhythmic capacity; reconsider prior choices.

    Each observation is one exclusive choice (or unexplained evidence). Use
    exact rational positions; preserve incomplete and complete paths separately.
    Per-position beams reduce premature pruning of globally legal durations.
    No inferred pickup, partial voice, rests, or missing symbols are created.
    A complete path is only a candidate, particularly if it skips evidence or
    loses to an incomplete path. Capacity is required, not inferred from ink.
    """
    capacity = Fraction(capacity)
    if capacity <= 0 or not 0 <= min_evidence <= 1 or beam_per_position < 2 or max_states < 2 or alternatives < 1 or ambiguity_margin < 0:
        raise ValueError("invalid decoder settings")
    observations = tuple(observations)
    if len({o.id for o in observations}) != len(observations) or any(b.x <= a.x for a,b in zip(observations,observations[1:])):
        raise ValueError("observations must have unique identities and strictly ordered x; group competing glyphs first")
    active = [State()]
    truncated = False
    for obs in observations:
        by_position = {}
        for state in active:
            # Prediction-driven feasibility before considering candidate evidence.
            next_states = [_skip(state, obs)]
            remaining = capacity-state.used
            for hypo in obs.alternatives:
                if hypo.duration <= remaining and hypo.evidence_score >= min_evidence:
                    next_states.append(_take(state, obs, hypo))
            for nxt in next_states:
                by_position.setdefault(nxt.used, []).append(nxt)
        active=[]
        for states in by_position.values():
            states.sort(key=lambda s:s.utility, reverse=True)
            if len(states)>beam_per_position: truncated=True
            active.extend(states[:beam_per_position])
        active.sort(key=lambda s:s.utility, reverse=True)
        if len(active)>max_states: truncated=True
        active=active[:max_states]
    strongest = active[0]
    full = [s for s in active if s.used==capacity]
    best = full[0] if full else None
    if not best or strongest is not best:
        status = "unresolved"
    elif best.unresolved:
        status = "candidate-with-unexplained-evidence"
    elif len(full)>1 and best.utility-full[1].utility<=ambiguity_margin:
        status = "ambiguous"
    elif truncated:
        status = "candidate-search-truncated"
    else:
        status = "complete-candidate"
    # Include ranked alternatives even if incomplete; best complete separately.
    return Result(status,strongest,best,tuple(active[:alternatives]),truncated)


def greedy_measure(observations, capacity, *, min_evidence=.55):
    """Local visual-only comparator: no backtracking, same evidence threshold."""
    state=State()
    for obs in observations:
        supported=[h for h in obs.alternatives if h.evidence_score>=min_evidence]
        if not supported:
            state=_skip(state,obs); continue
        hypo=max(supported,key=lambda h:h.evidence_score)
        if state.used+hypo.duration>Fraction(capacity):
            state=_skip(state,obs)
        else:
            state=_take(state,obs,hypo)
    return state
