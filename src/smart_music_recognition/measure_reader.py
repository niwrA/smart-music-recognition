"""Experimental sequential reader for isolated, conventional monophonic events.

Source windows are located from non-staff ink, not from rhythmic spacing.
Musical feasibility orders searches but never suppresses visible evidence.
No arbitrary unsupported glyph or empty region is converted to a rest.
"""
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from .vision import _ink, _runs
from .measure_evidence import note_observations
from .hollow_heads import hollow_head_candidates
from .block_rests import block_rest_candidates, rest_observation
from .short_rests import short_rest_candidates, short_rest_observation
from .predictive import Hypothesis, Observation, Result, decode_measure

FAMILIES = {
    "filled": (Fraction(1), Fraction(2)),
    "hollow": (Fraction(4), Fraction(8)),
    "block-rest": (Fraction(4), Fraction(8)),
    "short-rest": (Fraction(1, 2), Fraction(1), Fraction(2)),
}


@dataclass(frozen=True)
class Evidence:
    family: str
    x: int
    box: tuple[int, int, int, int]
    alternatives: tuple[Hypothesis, ...]
    detail: object
    support_boxes: tuple[tuple[int, int, int, int], ...]


@dataclass(frozen=True)
class SearchStep:
    interval: tuple[int, int]
    remaining_before: tuple[Fraction, ...]
    search_order: tuple[str, ...]
    evidence: tuple[Evidence, ...]
    unsupported: tuple[object, ...]
    observation: Observation | None
    issue: str | None
    residual_pixels: int | None = None


@dataclass(frozen=True)
class MeasureRead:
    status: str
    steps: tuple[SearchStep, ...]
    observations: tuple[Observation, ...]
    decoding: Result


def _nonstaff_ink(image, staff, start, end):
    """The observation band and shared line mask, in original coordinates."""
    s = staff.spacing
    ink = _ink(image)
    y0 = max(staff.crop[1], round(staff.lines_y[0] - 3.5*s))
    y1 = min(staff.crop[3], round(staff.lines_y[-1] + 3.5*s)+1)
    local = ink[y0:y1, start:end].copy()
    for line in staff.lines_y:
        for y in range(max(y0, round(line-.15*s)), min(y1, round(line+.15*s)+1)):
            if ink[y, staff.left:staff.right+1].mean() >= .65:
                local[y-y0] = False
    return local, y0


def _ink_windows(local, start, s):
    """Project non-staff ink conservatively."""
    # Even small marks can be evidence of an unsupported symbol. Do not
    # discard isolated dots simply because the rhythm otherwise fits.
    runs = _runs(np.flatnonzero(local.any(axis=0)))
    groups = []
    for r in runs:
        a, b = int(r[0])+start, int(r[-1])+start+1
        if groups and a-groups[-1][1] <= .36*s:
            groups[-1] = (groups[-1][0], b)
        else:
            groups.append((a, b))
    return groups


def _order(remaining, capacity, whole_measure_context):
    def rank(family):
        durations = FAMILIES[family]
        if family == "block-rest" and whole_measure_context:
            durations = (*durations, capacity)
        return sum(any(d <= r for d in durations) for r in remaining)
    # Stable ties preserve default preference, not a claimed style prior.
    return tuple(sorted(FAMILIES, key=lambda f: -rank(f)))


def _search(image, staff, a, b, order, capacity, whole_measure_context):
    s = staff.spacing
    evidence, unsupported = [], []
    for family in order:
        if family == "filled":
            obs, diag, missing = note_observations(image, staff, a, b)
            unsupported.extend(missing)
            # Diagnostics may contain additional same-x heads. Match by identity.
            for o in obs:
                d = next(e for e in diag if e.x == o.x and e.step == o.alternatives[0].step)
                box = (round(d.x-.8*s), min(d.stem_top, round(d.y-.6*s)),
                       max(round(d.x+.8*s)+1, d.flag_box[2]), round(d.y+.6*s)+1)
                head = (round(d.x-.8*s), round(d.y-.6*s),
                        round(d.x+.8*s)+1, round(d.y+.6*s)+1)
                stem = (round(d.stem_x-.18*s), d.stem_top,
                        round(d.stem_x+.18*s)+1, d.y+1)
                evidence.append(Evidence(family, o.x, box, o.alternatives, d,
                                         (head, stem, d.flag_box)))
        elif family == "hollow":
            for h in hollow_head_candidates(image, staff, a, b):
                c = h.candidate
                # Stem supported -> half candidate. Missing stem alone is
                # insufficient to exclude a half; preserve both hypotheses.
                score = min(1., (h.ring_coverage+h.minimum_arc_coverage)/2)
                if h.stem_supported:
                    hs = (Hypothesis("note", Fraction(4), score, c.staff_step_from_top),)
                else:
                    hs = (Hypothesis("note", Fraction(8), score, c.staff_step_from_top),
                          Hypothesis("note", Fraction(4), score*.85, c.staff_step_from_top))
                supports = [h.box]
                if h.stem_supported:
                    # Only extend on the side where long vertical ink is
                    # independently present, using the same stem criterion.
                    ink = _ink(image)
                    for direction in (-1, 1):
                        y0 = max(staff.crop[1], round(c.y+min(direction*.45*s,direction*2.15*s)))
                        y1 = min(staff.crop[3], round(c.y+max(direction*.45*s,direction*2.15*s)))
                        sx = c.x-direction*.52*s
                        lo, hi = max(0,round(sx-.30*s)), min(image.width,round(sx+.30*s)+1)
                        if y1-y0>=1.15*s and hi>lo and ink[y0:y1,lo:hi].mean(0).max()>=.78:
                            supports.append((lo, round(c.y+min(0,direction*3.8*s)),
                                             hi, round(c.y+max(0,direction*3.8*s))+1))
                evidence.append(Evidence(family, c.x, h.box, hs, h, tuple(supports)))
        elif family == "block-rest":
            for r in block_rest_candidates(image, staff, a, b):
                o = rest_observation(r, measure_capacity=capacity,
                                     whole_measure_context=whole_measure_context)
                evidence.append(Evidence(family, r.x, r.box, o.alternatives, r, (r.box,)))
        else:
            for r in short_rest_candidates(image, staff, a, b):
                o = short_rest_observation((r,))
                evidence.append(Evidence(family, r.x, r.box, o.alternatives, r, (r.box,)))
    return evidence, unsupported


def _combine(evidence, unsupported, s, index):
    if not evidence:
        return None, "no-supported-event"
    # Several distinct centres or note steps are not one exclusive event.
    # Do not coerce chords, beamed groups or tightly spaced events into one.
    if max(e.x for e in evidence)-min(e.x for e in evidence) > .85*s:
        return None, "multiple-event-centres"
    steps = {h.step for e in evidence for h in e.alternatives if h.kind == "note"}
    if len(steps) > 1:
        return None, "multiple-note-steps"
    for h in unsupported:
        if not any(e.box[0]-.2*s <= h.x <= e.box[2]+.2*s and
                   e.box[1]-.2*s <= h.y <= e.box[3]+.2*s and
                   (not steps or h.staff_step_from_top in steps)
                   for e in evidence):
            return None, "unexplained-filled-head"
    # Duplicate semantic identities from independent detectors must not
    # double count visual utility. Keep the highest score, raw evidence intact.
    unique = {}
    for e in evidence:
        for h in e.alternatives:
            key = h.kind, h.duration, h.step, h.accidental
            if key not in unique or h.evidence_score > unique[key].evidence_score:
                unique[key] = h
    x = round(float(np.median([e.x for e in evidence])))
    alternatives = tuple(sorted(unique.values(), key=lambda h: -h.evidence_score))
    return Observation(f"region-{index}", x, alternatives), None



def _residual(local, start, y0, lo, hi, evidence, s):
    """Conservative outside-envelope ink count, not pixel segmentation.

    Test each alternative separately; don't let the union of incompatible
    shapes hide unsupported marks. Staff rows are already unobservable.
    """
    patch = local[:, lo-start:hi-start]
    margin = max(1, round(.18*s))
    counts = []
    for e in evidence:
        check = patch.copy()
        for x0, top, x1, bottom in e.support_boxes:
            a, b = max(0,x0-lo-margin), min(check.shape[1],x1-lo+margin)
            c, d = max(0,top-y0-margin), min(check.shape[0],bottom-y0+margin)
            if a<b and c<d:
                check[c:d,a:b] = False
        counts.append(int(check.sum()))
    return min(counts) if counts else int(patch.sum())

def read_measure(image, staff, start_x, end_x, capacity, *,
                 whole_measure_context=False, min_evidence=.55):
    """Read an explicitly bounded single-voice measure in eighth-note units.

    All detector families are searched in each isolated window, feasible
    families first. This intentionally does not early-exit on a rhythm fit.
    Trace reachable prefix capacities without skips only until that frontier
    is exhausted; final decoder keeps unresolved/skip alternatives independently.
    Wide connected ink, chords, and unsupported windows block a clean status.
    """
    cap = Fraction(capacity)
    if cap <= 0 or not 0 <= min_evidence <= 1:
        raise ValueError("invalid capacity or evidence threshold")
    if not staff.left <= start_x < end_x <= staff.right+1:
        raise ValueError("invalid measure bounds")
    local, y0 = _nonstaff_ink(image, staff, start_x, end_x)
    windows = _ink_windows(local, start_x, staff.spacing)
    remaining = {cap}
    steps, observations = [], []
    s = staff.spacing
    for i, (lo, hi) in enumerate(windows):
        before = tuple(sorted(remaining))
        whole = whole_measure_context and len(windows) == 1
        order = _order(before, cap, whole)
        # Pad to let the full candidate shape be measured without importing
        # adjacent window ink. Use midpoint between disjoint windows.
        a = max(start_x, lo-round(.9*s), (windows[i-1][1]+lo)//2 if i else start_x)
        b = min(end_x, hi+round(.9*s), (hi+windows[i+1][0])//2 if i+1<len(windows) else end_x)
        if hi-lo > 3.5*s:
            steps.append(SearchStep((lo, hi), before, (), (), (), None, "connected-or-wide-ink"))
            remaining = set()
            continue
        ev, unsupported = _search(image, staff, a, b, order, cap, whole)
        obs, issue = _combine(ev, unsupported, s, i)
        residual = _residual(local, start_x, y0, lo, hi, ev, s)
        if obs is not None and residual >= max(2,round(.055*s*s)):
            issue = "outside-symbol-envelope"
        if obs is not None:
            observations.append(obs)
            remaining = {r-h.duration for r in remaining for h in obs.alternatives
                         if h.duration <= r and h.evidence_score >= min_evidence} if not issue else set()
        else:
            remaining = set()
        steps.append(SearchStep((lo, hi), before, order, tuple(ev), tuple(unsupported), obs, issue, residual))
    result = decode_measure(observations, cap, min_evidence=min_evidence)
    status = "unresolved-image-evidence" if any(t.issue for t in steps) else result.status
    return MeasureRead(status, tuple(steps), tuple(observations), result)
