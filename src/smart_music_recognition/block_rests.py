"""Experimental shared rectangular geometry for conventional half/whole rests.

Position relative to the staff line distinguishes the two hypotheses. A printed
whole-rest-shaped glyph may mean a whole measure of silence in other meters;
this module deliberately does not assign that semantic duration.
"""
from dataclasses import dataclass
import numpy as np
from scipy import ndimage as ndi
from .vision import _ink

@dataclass(frozen=True)
class BlockRest:
    symbol: str
    x: int
    box: tuple[int,int,int,int]
    staff_line_index: int
    direction: int
    width_spaces: float
    height_spaces: float
    fill: float
    score: float

def block_rest_candidates(image,staff,start_x,end_x,*,expected=("rest.whole","rest.half"),shifted=False):
    """Bounded x search; optionally allow voice-displaced staff-line attachments."""
    if not staff.left<=start_x<end_x<=staff.right+1:raise ValueError("invalid interval")
    if any(v not in ("rest.whole","rest.half") for v in expected):raise ValueError("unsupported block rest")
    s=staff.spacing
    if s<8:return []
    ink=_ink(image)
    result=[]
    placements=(("rest.whole",1,1),("rest.half",2,-1))
    if shifted:placements=tuple((symbol,i,direction) for symbol,direction in (("rest.whole",1),("rest.half",-1)) for i in range(5))
    for symbol,line_index,direction in placements:
        if symbol not in expected:continue
        line=staff.lines_y[line_index]
        # Determine actual line thickness from its long run; a note/rest may
        # cross it, but only the near-continuous horizontal rows are masked.
        cy=round(line)
        rows=[y for y in range(max(0,cy-round(.18*s)),min(image.height,cy+round(.18*s)+1))
              if ink[y,staff.left:staff.right+1].mean()>=.7]
        if not rows:continue
        edge=max(rows) if direction>0 else min(rows)
        near=edge+direction
        far=round(line+direction*.80*s)
        lo,hi=(near,far+1) if direction>0 else (far,near+1)
        if lo<0 or hi>image.height or hi<=lo:continue
        # The line is removed from this narrow observation band, not from
        # source pixels; components should retain the block's straight sides.
        local=ink[lo:hi,start_x:end_x]
        labels,n=ndi.label(local)
        for k,sl in enumerate(ndi.find_objects(labels),1):
            if sl is None:continue
            ysl,xsl=sl
            w=xsl.stop-xsl.start;h=ysl.stop-ysl.start
            if not (.75<=w/s<=1.65 and .24<=h/s<=.65):continue
            if direction>0 and ysl.start>1:continue
            if direction<0 and ysl.stop<len(local)-1:continue
            if xsl.start==0 or xsl.stop==local.shape[1]:continue
            if direction>0 and ysl.stop==len(local) or direction<0 and ysl.start==0:continue
            block=labels[sl]==k
            fill=float(block.mean())
            # Nearly equal row width and straight horizontal edges separate a
            # rectangular rest from most rounded heads and accidental strokes.
            row_width=block.sum(1);col_height=block.sum(0)
            linearity=min(row_width.min()/w,col_height.min()/h)
            if fill<.90 or linearity<.72:continue
            x0,x1=start_x+xsl.start,start_x+xsl.stop;y0,y1=lo+ysl.start,lo+ysl.stop
            # Outside the rectangle, on its free side, there must be a short
            # white band. Extend laterally to reject a stem crossing the block.
            margin=max(1,round(.20*s))
            xa=max(0,x0-margin);xb=min(image.width,x1+margin)
            a,b=(y1,min(image.height,y1+margin)) if direction>0 else (max(0,y0-margin),y0)
            if a==b or ink[a:b,xa:xb].mean()>.14:continue
            score=float(.6*fill+.4*linearity)
            result.append(BlockRest(symbol,round((x0+x1-1)/2),(x0,y0,x1,y1),line_index,direction,w/s,h/s,fill,score))
    return sorted(result,key=lambda r:(r.x,r.symbol))


def scan_block_rest_region(image,staff,profile,*,scope,page,staff_index,start_x,end_x,
                           expected=("rest.whole","rest.half")):
    """Store visible block geometry and support, not a decoded duration."""
    from .recognition_profile import Region,SymbolObservation
    if profile.scope!=scope or min(page,staff_index)<1:raise ValueError("invalid scope or source indices")
    found=block_rest_candidates(image,staff,start_x,end_x,expected=expected)
    for r in found:
        profile.record(SymbolObservation(r.symbol,Region(page,staff_index,r.box),
            "rectangular-rest",r.score,("rectangular-ink","staff-line-attachment"),
            geometry=(("visible_width_staff_spaces",r.width_spaces),
                      ("visible_height_staff_spaces",r.height_spaces))))
    return tuple(found)


def rest_observation(rest,*,measure_capacity=None,whole_measure_context=False):
    """Adapt observed block to monophonic decoder's eighth-note units.
    The whole-measure reading is only offered if the caller separately
    established a whole-bar rest context. No duration is invented from empty
    pixels. Dots and nonstandard voice placement are not supported here.
    """
    from fractions import Fraction
    from .predictive import Hypothesis,Observation
    if rest.symbol not in ("rest.whole","rest.half"):raise ValueError("unsupported rest")
    ordinary=Fraction(8 if rest.symbol=="rest.whole" else 4)
    durations=[ordinary]
    if whole_measure_context:
        if measure_capacity is None or Fraction(measure_capacity)<=0:raise ValueError("confirmed measure capacity required")
        if rest.symbol=="rest.whole" and Fraction(measure_capacity)!=ordinary:
            durations.append(Fraction(measure_capacity))
    return Observation(f"block-rest-{rest.x}-{rest.staff_line_index}",rest.x,
                       tuple(Hypothesis("rest",d,rest.score) for d in durations))
