"""Conventional filled-head stem/flag hypotheses in both directions.

The same detector reads the stem in head-to-tip coordinates, retaining source
geometry. Flags remain on the right of either stem; evidence is heuristic.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
import numpy as np
from .vision import _ink, filled_head_candidates, _runs
from .predictive import Hypothesis, Observation


@dataclass(frozen=True)
class FlagEvidence:
    x: int
    y: int
    step: int
    stem_x: int
    stem_top: int   # backward-compatible: the free end, use stem_tip below
    flag_box: tuple[int,int,int,int]
    flag_columns_fraction: float
    head_score: float
    direction: int = -1

    @property
    def stem_tip(self):
        return self.stem_top

    @property
    def stem_span(self):
        return min(self.y,self.stem_tip),max(self.y,self.stem_tip)+1


def stem_evidence(ink, staff, h, start_x, end_x):
    """Test conventional sides, in the same oriented coordinates.

    If both directions look plausible retain both: a chord/voice or
    neighboring stem must not be silently reduced to one.
    """
    s=staff.spacing
    out=[]
    for direction in (-1,1):
        cx=h.x-direction*.52*s
        lo=max(start_x,round(cx-.32*s));hi=min(end_x,round(cx+.32*s)+1)
        if direction<0:
            top=max(staff.crop[1],round(h.y-3.85*s));bot=round(h.y-.6*s)
        else:
            top=round(h.y+.6*s);bot=min(staff.crop[3],round(h.y+3.85*s)+1)
        if hi<=lo or bot-top<2*s:continue
        region=ink[top:bot,lo:hi]
        if direction>0:region=region[::-1]
        density=region.mean(axis=0)
        sx=lo+int(density.argmax())
        if density.max()<.62:continue
        runs=[run for run in _runs(np.flatnonzero(region[:,sx-lo]))
              if run[-1]>=len(region)-max(2,round(.3*s))]
        if not runs or len(runs[-1])<1.6*s:continue
        sy=top+int(runs[-1][0]) if direction<0 else bot-1-int(runs[-1][0])
        x0=min(end_x,sx+max(2,round(.33*s)));x1=min(end_x,sx+round(1.55*s)+1)
        y0=max(staff.crop[1],sy if direction<0 else sy-round(2.1*s))
        y1=min(staff.crop[3],sy+round(2.1*s) if direction<0 else sy+1)
        if x1<=x0 or y1<=y0:continue
        patch=ink[y0:y1,x0:x1].copy()
        for y in staff.lines_y:
            row=round(y)-y0;r=max(1,round(.07*s))
            a,b=max(0,row-r),min(len(patch),row+r+1)
            if a<b:patch[a:b,:]=False
        fraction=float((patch.sum(axis=0)>=max(1,round(.12*s))).mean())
        out.append(FlagEvidence(h.x,h.y,h.staff_step_from_top,sx,sy,(x0,y0,x1,y1),
                                fraction,h.match_score,direction))
    return out


def note_observations(image, staff, start_x, end_x):
    """Return visual alternatives for isolated filled notes with a unique stem.

    A right-of-tip flag search is not a general flag classifier. Connected
    beams, multiple flags, chords and competing stems need separate evidence.
    """
    if not staff.left <= start_x < end_x <= staff.right+1:
        raise ValueError('invalid measure candidate bounds')
    ink=_ink(image)
    bounded=replace(staff,left=start_x,right=end_x-1)
    heads=filled_head_candidates(image,bounded,min_match=.80)
    observations=[]; diagnostic=[]; unsupported=[]
    for h in heads:
        stems=stem_evidence(ink,staff,h,start_x,end_x)
        diagnostic.extend(stems)
        if len(stems)!=1 or (observations and observations[-1].x==h.x):
            unsupported.append(h);continue
        d=stems[0]
        quarter=.56+.40*(1-d.flag_columns_fraction)
        eighth=.56+.40*d.flag_columns_fraction
        factor=min(1.,h.match_score/.85)
        hypotheses=(Hypothesis('note',Fraction(2),quarter*factor,h.staff_step_from_top),
                    Hypothesis('note',Fraction(1),eighth*factor,h.staff_step_from_top))
        observations.append(Observation(f'head-{h.x}-{h.y}',h.x,hypotheses))
    return observations,diagnostic,unsupported
