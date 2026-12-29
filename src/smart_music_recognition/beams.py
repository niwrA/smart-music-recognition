"""Conventional full beam groups, validated between independently found stems.

For now support uniform one/two continuous beams on same-side stems. Partial,
mixed, cross-staff, grace and overlapping voice beams remain unresolved.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
import numpy as np
from .vision import _ink, filled_head_candidates
from .measure_evidence import FlagEvidence, stem_evidence
from .predictive import Hypothesis, Observation


@dataclass(frozen=True)
class BeamGroup:
    stems: tuple[FlagEvidence,...]
    count: int
    coverage: tuple[float,...]
    observations: tuple[Observation,...]
    support_boxes: tuple[tuple[int,int,int,int],...]


def beam_group(image, staff, start_x, end_x):
    if not staff.left<=start_x<end_x<=staff.right+1:
        raise ValueError("invalid beam interval")
    s=staff.spacing
    ink=_ink(image)
    heads=filled_head_candidates(image,replace(staff,left=start_x,right=end_x-1),min_match=.80)
    if not 2<=len(heads)<=12:return None
    if any(not 1.15*s<=b.x-a.x<=7*s for a,b in zip(heads,heads[1:])):return None
    stem_sets=[stem_evidence(ink,staff,h,start_x,end_x) for h in heads]
    if any(len(z)!=1 for z in stem_sets):return None
    stems=tuple(z[0] for z in stem_sets)
    direction=stems[0].direction
    if any(z.direction!=direction for z in stems):return None
    valid=np.ones(ink.shape[0],bool)
    for line in staff.lines_y:
        for y in range(max(0,round(line-.13*s)),min(len(valid),round(line+.13*s)+1)):
            if ink[y,staff.left:staff.right+1].mean()>=.65:valid[y]=False
    counts=[];qualities=[];boxes=[]
    for a,b in zip(stems,stems[1:]):
        if abs(b.stem_tip-a.stem_tip)>.45*(b.stem_x-a.stem_x):return None
        xs=np.arange(a.stem_x,b.stem_x+1)
        if len(xs)<s:return None
        ys=np.linspace(a.stem_tip,b.stem_tip,len(xs))
        interior=(xs>a.stem_x+.25*s)&(xs<b.stem_x-.25*s)
        def band(offset):
            centres=ys-direction*offset*s
            # A beam must have continuous, thick nonstaff ink, not a hairline.
            hits=[]
            for x,y in zip(xs[interior],centres[interior]):
                lo=max(0,round(y-.17*s));hi=min(len(valid),round(y+.17*s)+1)
                hits.append(int((ink[lo:hi,x]&valid[lo:hi]).sum())>=max(2,round(.16*s)))
            return float(np.mean(hits)) if hits else 0.
        primary=max((band(o),o) for o in (.08,.16,.24))
        if primary[0]<.86:return None
        # A second continuous stripe toward the heads, with white separation.
        secondary=max((band(o),o) for o in (.52,.64,.76,.88))
        third=max(band(o) for o in (1.05,1.20,1.35))
        if third>.35:return None
        if secondary[0]>=.86:
            gap=band((primary[1]+secondary[1])/2)
            if gap>.35:return None
            count=2;offsets=(primary[1],secondary[1]);quality=min(primary[0],secondary[0])
        elif secondary[0]>.25:return None
        else:count=1;offsets=(primary[1],);quality=primary[0]
        counts.append(count);qualities.append(quality)
        for offset in offsets:
            for x,y in zip(xs,ys-direction*offset*s):
                boxes.append((int(x),round(y-.25*s),int(x)+1,round(y+.25*s)+1))
    if len(set(counts))!=1:return None
    count=counts[0]
    duration=Fraction(1,2**(count-1))
    score=min(qualities)
    obs=tuple(Observation(f"beam-head-{d.x}-{d.y}",d.x,
        (Hypothesis("note",duration,min(score,d.head_score),d.step),)) for d in stems)
    for d in stems:
        boxes.extend(((round(d.x-.8*s),round(d.y-.6*s),round(d.x+.8*s)+1,round(d.y+.6*s)+1),
                      (round(d.stem_x-.18*s),d.stem_span[0],round(d.stem_x+.18*s)+1,d.stem_span[1])))
    return BeamGroup(stems,count,tuple(qualities),obs,tuple(boxes))
