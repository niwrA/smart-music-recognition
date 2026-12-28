"""Predictive, local staff-opening hypotheses, not a transcription.

Every decision is geometrically anchored in staff-space units. Unsupported or
conflicting evidence is retained; no missing key/meter/clef is fabricated.
"""
from dataclasses import dataclass, asdict, replace
from typing import Optional
import numpy as np
from PIL import Image
from .layout import staff_line_span
from .vision import Staff, Candidate, _ink, filled_head_candidates

Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class SymbolEvidence:
    kind: str
    box: Box
    features: dict
    status: str = "candidate"


@dataclass(frozen=True)
class HeadEvidence:
    candidate: Candidate
    stem_supported: bool


@dataclass(frozen=True)
class Opening:
    anchor_x: int
    spacing: float
    clef_search_box: Box
    clef: Optional[SymbolEvidence]
    clef_alternatives: tuple[SymbolEvidence, ...]
    header_search_from_x: Optional[int]
    meter: Optional[SymbolEvidence]
    key_status: str
    meter_status: str
    event_search_from_x: Optional[int]
    event_search_to_x: Optional[int]
    first_filled_head: Optional[Candidate]
    preceding_ink: tuple[SymbolEvidence, ...]
    event_status: str
    # Inheritance is a separate document-level operation, never implicit.
    clef_status: str
    head_hypotheses: tuple[HeadEvidence, ...] = ()


def _groups(mask, spacing, min_columns=0.12, bridge=0.22):
    xs = np.flatnonzero(mask.sum(0) >= max(1, round(min_columns*spacing)))
    return [g for g in np.split(xs, np.flatnonzero(np.diff(xs)>max(1,round(bridge*spacing))+1)+1) if len(g)]


def _box(mask, g, left, top):
    yy, xx = np.where(mask[:,g[0]:g[-1]+1])
    return (left+int(g[0]+xx.min()),top+int(yy.min()),
            left+int(g[0]+xx.max()+1),top+int(yy.max()+1))


def _masked(ink, staff, box):
    x0,y0,x1,y1=box
    a=ink[y0:y1,x0:x1].copy()
    # Long staff lines create false bridges. Only mask their local row bands.
    for y in staff.lines_y:
        c=round(y)-y0
        r=max(1,round(staff.spacing*.07))
        lo=max(0,c-r); hi=min(a.shape[0],c+r+1)
        if lo<hi:
            a[lo:hi,:]=False
    return a


def _clefs(ink, staff, left, box):
    s=staff.spacing
    y0=staff.lines_y[0]
    a=_masked(ink,staff,box)
    x0,top,_,_=box
    groups=_groups(a,s)
    found=[]
    for i,g in enumerate(groups):
        b=_box(a,g,x0,top)
        start=(b[0]-left)/s
        w=(b[2]-b[0])/s
        t=(b[1]-y0)/s
        bottom=(b[3]-y0)/s
        if not (.15<=start<=1.65):
            continue
        feats={"start_staff_spaces":round(start,3),"width_staff_spaces":round(w,3),
               "top_staff_spaces":round(t,3),"bottom_staff_spaces":round(bottom,3)}
        # G-clef: prominent ascender, descender and wide central loop.
        if 1.65<=w<=3.7 and t<=-1.0 and bottom>=4.75:
            mid=a[max(0,round(y0+1.6*s)-top):min(a.shape[0],round(y0+4.0*s)-top),
                  g[0]:g[-1]+1]
            occupied=(mid.sum(0)>0).sum()/max(1,len(g)) if mid.size else 0
            if occupied>=.65:
                found.append(SymbolEvidence("treble-clef",b,{**feats,"central_width_fraction":round(float(occupied),3)}))
    # F-clef evidence is confined to the upper staff. Nearby dynamics above
    # the staff must not become part of the dot pair or obscure its evidence.
    bass_box=(x0,max(top,round(y0-.55*s)),box[2],min(box[3],round(y0+3.9*s)))
    if bass_box[1]>=bass_box[3]:
        return tuple(found)
    a=_masked(ink,staff,bass_box)
    top=bass_box[1]
    groups=_groups(a,s)
    for i,g in enumerate(groups[:-1]):
        b=_box(a,g,x0,top)
        start=(b[0]-left)/s
        w=(b[2]-b[0])/s
        t=(b[1]-y0)/s
        bottom=(b[3]-y0)/s
        feats={"start_staff_spaces":round(start,3),"width_staff_spaces":round(w,3),
               "top_staff_spaces":round(t,3),"bottom_staff_spaces":round(bottom,3)}
        if .15<=start<=1.65 and 1.15<=w<=2.85 and -.55<=t<=.65 and 2.4<=bottom<=3.8:
            dots=_box(a,groups[i+1],x0,top)
            dx=(dots[0]-b[2])/s
            dw=(dots[2]-dots[0])/s
            if -.05<=dx<=.85 and .12<=dw<=.72:
                dots_a=a[:,groups[i+1][0]:groups[i+1][-1]+1]
                ys=np.flatnonzero(dots_a.any(1))
                runs=[r for r in np.split(ys,np.flatnonzero(np.diff(ys)>1)+1) if len(r)]
                centers=[(r.mean()+top-y0)/s for r in runs]
                if (len(runs)==2 and .16<=centers[0]<=.85 and
                    1.15<=centers[1]<=1.85 and all(.10<=len(r)/s<=.65 for r in runs)):
                    found.append(SymbolEvidence("bass-clef",(b[0],min(b[1],dots[1]),dots[2],max(b[3],dots[3])),
                                 {**feats,"dot_centers_staff_spaces":[round(float(v),3) for v in centers]}))
    return tuple(found)


def _four(ink, staff, box, top_line):
    """Conservative upright 4 topology: paired limbs, crossbar, right foot.

    Does not compare to a score-derived template. False positives are possible;
    the resulting label remains a hypothesis and not a verified time signature.
    """
    s=staff.spacing
    x0,_,x1,_=box
    y0=round(top_line); y1=round(top_line+2*s)
    a=ink[y0:y1,x0:x1]
    if a.shape[0]<8 or a.shape[1]<4:
        return False
    rows=[]
    for r,row in enumerate(a):
        u=r/(2*s)
        if min(abs(u-v) for v in (0,.5,1))<.055:
            continue
        inds=np.flatnonzero(row)
        if len(inds):
            chunks=np.split(inds,np.flatnonzero(np.diff(inds)>1)+1)
            rows.append((u,inds,len(chunks)))
    w=a.shape[1]
    mid=[(u,g,n) for u,g,n in rows if .23<=u<=.53]
    cross=[(u,g,n) for u,g,n in rows if .54<=u<=.78]
    foot=[(u,g,n) for u,g,n in rows if .80<=u<=.94]
    return (any(n>=2 and g[0]<.47*w and g[-1]>.58*w for _,g,n in mid)
            and any(n==1 and len(g)>=.79*w for _,g,n in cross)
            and bool(foot) and np.median([g.mean()/w for _,g,n in foot])>.53)


def _meter(ink,staff,clef_end,limit):
    s=staff.spacing; y=staff.lines_y[0]
    # Time signatures occupy the two halves of the staff, not ledger regions.
    box=(clef_end,max(0,round(y)),limit,min(ink.shape[0],round(y+4*s)+1))
    a=_masked(ink,staff,box)
    for g in _groups(a,s,bridge=.16):
        b=_box(a,g,box[0],box[1])
        # Only the first suitable symbol is considered. Never jump over ink
        # and silently call it a time signature.
        if (b[0]-clef_end)/s>1.8:
            return None
        w=(b[2]-b[0])/s
        if 1.0<=w<=2.15 and b[1]<=y+.40*s and b[3]>=y+3.6*s:
            expanded=(max(clef_end,b[0]-1),b[1],min(limit,b[2]+1),b[3])
            if _four(ink,staff,expanded,y) and _four(ink,staff,expanded,y+2*s):
                return SymbolEvidence("meter-4/4",b,{"digit_test":"paired-four-topology"})
        return None
    return None


def _stem_support(ink,staff,h):
    """Long vertical ink adjacent to a filled head is independent evidence."""
    s=staff.spacing
    for direction in (-1,1):
        cy=h.y
        y0=max(staff.crop[1],round(cy+min(direction*.45*s,direction*2.15*s)))
        y1=min(staff.crop[3],round(cy+max(direction*.45*s,direction*2.15*s)))
        # conventional upward stem is on right, downward on left
        sx=h.x-direction*.52*s
        lo=max(0,round(sx-.30*s));hi=min(ink.shape[1],round(sx+.30*s)+1)
        if y1-y0>=1.15*s and hi>lo and ink[y0:y1,lo:hi].mean(0).max()>=.78:
            return True
    return False


def locate_opening(image: Image.Image, staff: Staff, *, event_window_spaces: float=26.) -> Opening:
    """Locate a printed opening and predict the bounded next search.

    Current supported hypotheses: normally positioned G/F clefs, stacked 4/4
    and conventional filled heads with stems. Grace notes, rests, other clefs,
    other meters and key signatures are unresolved. No pitch/rhythm inferred.
    """
    if event_window_spaces<=4.22:
        raise ValueError("event_window_spaces must extend beyond the clef search")
    ink=_ink(image)
    span=staff_line_span(image,staff)
    s=staff.spacing; y=staff.lines_y[0]; left=span.left
    top=max(staff.crop[1],round(y-2.25*s))
    bottom=min(staff.crop[3],round(y+5.9*s)+1)
    right=min(span.right+1,round(left+4.22*s))
    box=(left,top,right,bottom)
    alternatives=_clefs(ink,staff,left,box)
    if len(alternatives)!=1:
        return Opening(left,s,box,None,alternatives,None,None,"unresolved","unresolved",
                       None,None,None,(),"unresolved-clef","unresolved")
    clef=alternatives[0]
    header_start=clef.box[2]
    limit=min(span.right+1,round(left+event_window_spaces*s))
    meter_limit=min(limit,round(header_start+4*s))
    meter=_meter(ink,staff,header_start,meter_limit) if meter_limit>header_start else None
    event_start=meter.box[2] if meter else header_start
    # Restrict the search to a local window; preserve the full page coordinates.
    local_staff=replace(staff,left=left,right=limit-1)
    heads=filled_head_candidates(image,local_staff,skip_staff_spaces=max(0,(event_start-left)/s),min_match=.80)
    # Candidates can be digits, decorations or accidentals: require independent
    # stem evidence, but retain an unresolved opening if other marks precede it.
    hypotheses=tuple(HeadEvidence(h,_stem_support(ink,staff,h)) for h in heads
                     if h.x>=event_start+.40*s)
    first=next((h.candidate for h in hypotheses if h.stem_supported),None)
    stop=min(limit,round(first.x-.80*s)) if first else limit
    prefix=[]
    if stop>event_start:
        # Keep only meaningful ink; small marks outside staff may be
        # articulations/ledger lines. Do not equate absence with a C-major key.
        pbox=(event_start,max(staff.crop[1],round(y-2.85*s)),stop,
              min(staff.crop[3],round(y+6.85*s)+1))
        a=_masked(ink,staff,pbox)
        for g in _groups(a,s,bridge=.20):
            b=_box(a,g,pbox[0],pbox[1])
            if (b[2]-b[0])>=.2*s and (b[3]-b[1])>=.45*s:
                prefix.append(SymbolEvidence("unclassified-prefix-ink",b,{},"unresolved"))
    status=("unresolved-no-filled-head" if first is None else
            "candidate-with-unresolved-prefix" if prefix else "filled-head-candidate")
    return Opening(left,s,box,clef,alternatives,header_start,meter,
                   "unresolved", "candidate" if meter else "not-read",
                   event_start,limit,first,tuple(prefix),status,"candidate",hypotheses)


def opening_record(opening: Opening) -> dict:
    return asdict(opening)
