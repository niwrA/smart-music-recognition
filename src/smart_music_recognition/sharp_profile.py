"""Frozen, reviewed sharp-model fit consensus for independent later regions.

Only original parametric model values are kept; no pixel masks or glyph crops.
A fitted parameter is not a measured physical dimension or a probability.
"""
from dataclasses import dataclass
from statistics import median
from math import isfinite
from itertools import product
from .recognition_profile import EngravingScope, Region, _same_region

STYLES=("compact","engraved","engraved-light")


@dataclass(frozen=True)
class SharpFit:
    region: Region
    style: str
    scale_x: float
    scale_y: float
    weight: float
    review_reference: str
    scope: EngravingScope

    def __post_init__(self):
        if self.style not in STYLES or not self.review_reference.strip():
            raise ValueError("reviewed sharp style required")
        if not all(isfinite(q) and .65<=q<=1.40 for q in (self.scale_x,self.scale_y,self.weight)):
            raise ValueError("invalid normalized fit")

    @classmethod
    def from_mark(cls, mark, region, review_reference, scope):
        if mark.symbol!="accidental.sharp" or mark.model not in STYLES or mark.fit is None:
            raise ValueError("parametric sharp fit required")
        if mark.box!=region.box:
            raise ValueError("review region must identify the fitted glyph")
        return cls(region,mark.model,*mark.fit,review_reference,scope)


@dataclass(frozen=True)
class SharpProfile:
    scope: EngravingScope
    spacing: float
    style: str
    fit: tuple[float,float,float]
    examples: tuple[SharpFit,...]
    through: tuple[int,int,int]

    def variants_for(self,*,scope,spacing,page,staff,start_x):
        """Refuse other scopes/scales or training pixels, always."""
        if (scope!=self.scope or not .9<=spacing/self.spacing<=1.1 or
                (page,staff,start_x)<self.through):
            return ()
        # Narrow, original model parameter refinements around consensus.
        axes=[tuple(sorted({round(a,3) for a in (v-.075,v,v+.075) if .65<=a<=1.40})) for v in self.fit]
        return tuple((self.style,*v) for v in product(*axes))


def learn_sharp_profile(scope,spacing,examples,through):
    """Three distinct reviewed agreeing fits or abstain; no recognition labels fabricated."""
    examples=tuple(examples)
    if not isfinite(spacing) or spacing<=0 or len(examples)<3:return None
    if len(through)!=3 or min(through[:2])<1 or through[2]<0:return None
    if any(e.scope!=scope for e in examples):return None
    for i,e in enumerate(examples):
        if any(_same_region(e.region,p.region) for p in examples[:i]):return None
        if (e.region.page,e.region.staff,e.region.box[2])>through:return None
    if len({e.style for e in examples})!=1:return None
    values=tuple(tuple(getattr(e,k) for e in examples) for k in ("scale_x","scale_y","weight"))
    if any(max(v)-min(v)>.23 for v in values):return None
    fit=tuple(float(median(v)) for v in values)
    return SharpProfile(scope,spacing,examples[0].style,fit,examples,through)
