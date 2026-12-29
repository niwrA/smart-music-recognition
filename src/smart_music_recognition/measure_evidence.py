"""Narrow original geometric experiment: isolated upward-stem filled heads.

Search the predicted flag region relative to each observed stem; use a fuzzy
heuristic to propose quarter/eighth alternatives. Beams, rests, chords and
non-upward stems are outside scope. A caller supplies the candidate measure
region; the result is evidence, not a fully segmented or recognized measure.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
import numpy as np
from .vision import _ink, filled_head_candidates
from .predictive import Hypothesis, Observation


@dataclass(frozen=True)
class FlagEvidence:
    x: int
    y: int
    step: int
    stem_x: int
    stem_top: int
    flag_box: tuple[int,int,int,int]
    flag_columns_fraction: float
    head_score: float


def note_observations(image, staff, start_x, end_x):
    """Return local pixel evidence and ranked exclusive duration alternatives.

    This is not a general flag classifier. The right-of-stem search region is
    merely a predicted location. Other ink can produce false positive support.
    No absence of a candidate is interpreted as a rest or complete measure.
    """
    if not staff.left <= start_x < end_x <= staff.right+1:
        raise ValueError('invalid measure candidate bounds')
    s=staff.spacing; ink=_ink(image)
    bounded=replace(staff,left=start_x,right=end_x-1)
    heads=filled_head_candidates(image,bounded,min_match=.80)
    observations=[]; diagnostic=[]; unsupported=[]
    for h in heads:
        lo=max(start_x,round(h.x+.20*s)); hi=min(end_x,round(h.x+.85*s)+1)
        top=max(staff.crop[1],round(h.y-3.85*s)); bot=round(h.y-.6*s)
        if hi<=lo or bot-top<2*s:
            unsupported.append(h);continue
        region=ink[top:bot,lo:hi]
        density=region.mean(axis=0)
        sx=lo+int(density.argmax())
        if density.max()<.62:
            unsupported.append(h);continue
        column=ink[top:bot,sx]
        # Earliest row of a long connected stem which reaches the head region.
        runs=np.split(np.flatnonzero(column),np.flatnonzero(np.diff(np.flatnonzero(column))>1)+1)
        runs=[run for run in runs if len(run) and run[-1]>=len(column)-max(2,round(.3*s))]
        if not runs or len(runs[-1])<1.6*s:
            unsupported.append(h); continue
        sy=top+int(runs[-1][0])
        box=(min(end_x,sx+max(2,round(.33*s))),sy,min(end_x,sx+round(1.55*s)+1),min(staff.crop[3],sy+round(2.1*s)))
        x0,y0,x1,y1=box
        if x1<=x0 or y1<=y0:
            unsupported.append(h);continue
        patch=ink[y0:y1,x0:x1].copy()
        for y in staff.lines_y:
            row=round(y)-y0; r=max(1,round(.07*s))
            a,b=max(0,row-r),min(len(patch),row+r+1)
            if a<b:
                patch[a:b,:]=False
        fraction=float((patch.sum(axis=0)>=max(1,round(.12*s))).mean())
        # Both options survive weak/partial flags. Strong support can dominate.
        # Values are uncalibrated visual heuristic utilities, not probabilities.
        quarter=.56+.40*(1-fraction)
        eighth=.56+.40*fraction
        factor=min(1.,h.match_score/.85)
        diagnostic.append(FlagEvidence(h.x,h.y,h.staff_step_from_top,sx,sy,box,fraction,h.match_score))
        hypotheses=(Hypothesis('note',Fraction(2),quarter*factor,h.staff_step_from_top),Hypothesis('note',Fraction(1),eighth*factor,h.staff_step_from_top))
        if observations and observations[-1].x==h.x:
            # Same x may be a chord; don't coerce it to monophonic.
            unsupported.append(h);continue
        observations.append(Observation(f'head-{h.x}-{h.y}',h.x,hypotheses))
    return observations,diagnostic,unsupported
