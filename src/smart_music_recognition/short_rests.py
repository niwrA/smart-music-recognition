"""Conventional short-rest hypotheses, with a shared hook family.

Original parametric geometry, not extracted glyph templates. Staff-line rows
are unobservable; matching never establishes rhythm or voice by itself.
"""
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import numpy as np
from scipy import ndimage as ndi, signal
from PIL import Image,ImageDraw
from .vision import _ink

DURATIONS={"rest.quarter":Fraction(2),"rest.eighth":Fraction(1),"rest.sixteenth":Fraction(1,2)}
@dataclass(frozen=True)
class ShortRest:
    symbol: str
    x: int
    y: int
    box: tuple[int,int,int,int]
    score: float
    foreground: float
    explained_ink: float
    visible_fraction: float
    hooks: int

def _model(s,symbol,scale_x=1.,scale_y=1.,weight=1.):
    """Rasterize original normalized construction at the requested staff size."""
    hx,hy=round(1.25*s),round(2.15*s)
    im=Image.new("L",(2*hx+1,2*hy+1));d=ImageDraw.Draw(im)
    def coord(x,y):return round(hx+x*s*scale_x),round(hy+y*s*scale_y)
    def polygon(pts):d.polygon([coord(*p) for p in pts],fill=1)
    def stroke(pts,w):d.line([coord(*p) for p in pts],fill=1,width=max(1,round(w*s*weight)),joint="curve")
    def oval(x,y,rx,ry):
        d.ellipse((*coord(x-rx*weight,y-ry*weight),*coord(x+rx*weight,y+ry*weight)),fill=1)
    if symbol=="rest.quarter":
        # Angular central stroke and separately shaped curved lower hook.
        polygon([(-.32,-1.62),(-.20,-1.52),(.42,-.75),(.41,-.62),
                 (.10,-.15),(-.02,.04),(.43,.64),(.49,.76),
                 (.16,.64),(-.20,.12),(-.43,-.30),
                 (-.10,-.76),(.01,-.96)])
        # Crescent rather than a solid loop; approximate arc with widening.
        polygon([(.40,.66),(.06,.36),(-.24,.39),(-.43,.57),(-.47,.84),
                 (-.34,1.10),(-.01,1.39),(.09,1.39),(-.14,1.10),
                 (-.16,.90),(-.03,.72),(.18,.67),(.46,.79)])
    else:
        n=1 if symbol=="rest.eighth" else 2
        # The same descending diagonal carries one or two curved hooks.
        top=-.62-(n-1)*.86
        tipx=.42+(n-1)*.28
        stroke([(tipx,top-.03),(-.24,1.02)],.095)
        for k in range(n):
            yy=top+k*.85;right=tipx-k*.31
            oval(right-.72,yy+.07,.235,.21)
            stroke([(right-.69,yy+.24),(right-.43,yy+.30),
                    (right-.19,yy+.22),(right,yy-.03)],.095)
    return np.asarray(im)>0

def short_rest_candidates(image,staff,start_x,end_x,*,expected=tuple(DURATIONS),center_offsets=(0,)):
    """Find short rests at supplied staff-relative centre offsets (spaces)."""
    if not staff.left<=start_x<end_x<=staff.right+1:raise ValueError("invalid interval")
    if any(v not in DURATIONS for v in expected):raise ValueError("unsupported short rest")
    s=staff.spacing
    if s<8:return []
    ink=_ink(image);cy=round(staff.lines_y[2]);hy=round(2.15*s);hx=round(1.25*s)
    offsets=tuple(center_offsets)
    if not offsets or any(not -2<=v<=2 for v in offsets):raise ValueError("invalid rest centre offsets")
    centers=tuple(cy+round(v*s) for v in offsets)
    margin=max(1,round(.16*s));lo=max(0,start_x-hx);hi=min(image.width,end_x+hx)
    yl=max(staff.crop[1],min(centers)-hy-margin);yh=min(staff.crop[3],max(centers)+hy+margin+1)
    if yh-yl<2*hy+1:return []
    raw=ink[yl:yh,lo:hi]
    valid=np.ones_like(raw,bool)
    for line in staff.lines_y:
        for y in range(max(yl,round(line-.13*s)),min(yh,round(line+.13*s)+1)):
            # Mask actual extended line only, not nearby visible symbol pixels.
            if ink[y,staff.left:staff.right+1].mean()>.65:valid[y-yl]=False
    visible=raw&valid
    # Correlation yields local hypotheses cheaply. The subsequent pixel checks
    # distinguish foreground and explained local ink rather than treating a
    # matching fragment as a complete symbol.
    radius=max(1,round(.065*s))
    near=ndi.binary_dilation(visible,iterations=radius)&valid
    proposals=[]
    for symbol in dict.fromkeys(expected):
        for sx,sy,weight in product((.85,1.,1.15),(.92,1.08),(.90,1.10)):
            p=_model(s,symbol,sx,sy,weight)
            py,px=np.where(p);y0,y1=py.min(),py.max()+1;x0,x1=px.min(),px.max()+1
            near_model=ndi.binary_dilation(p,iterations=radius)
            support_box=np.zeros_like(p)
            a=max(0,y0-radius-1);b=min(len(p),y1+radius+2);l=max(0,x0-radius-1);r=min(p.shape[1],x1+radius+2)
            support_box[a:b,l:r]=True
            neg=support_box&~near_model
            if not neg.any():continue
            # Correlate all candidate y shifts in one operation. Denominators
            # depend on visible staff rows, not on horizontal position.
            po=signal.correlate(near.astype(float),p.astype(float),mode="valid",method="fft")
            no=signal.correlate(visible.astype(float),neg.astype(float),mode="valid",method="fft")
            pc=np.correlate(valid[:,0].astype(int),p.sum(1),mode="valid")
            nc=np.correlate(valid[:,0].astype(int),neg.sum(1),mode="valid")
            utility=po/np.maximum(pc[:,None],1)-.55*no/np.maximum(nc[:,None],1)
            utility=np.round(utility,6)
            utility[(pc<.5*p.sum())|(nc<3),:]=-1
            peaks=(utility==ndi.maximum_filter(utility,size=(3,max(1,round(.65*s)))))&(utility>=.78)
            for a0,k in zip(*np.where(peaks)):
                x=int(k+lo+hx);y=int(a0+yl+hy);a1=a0+2*hy+1
                if not start_x<=x<end_x or min(abs(y-c) for c in centers)>margin:continue
                vg=valid[a0:a1,k:k+p.shape[1]]
                pm=p&vg
                local=visible[a0:a1,k:k+p.shape[1]]
                observed=local&support_box
                if not observed.any():continue
                recall=float((near[a0:a1,k:k+p.shape[1]]&pm).sum()/pm.sum())
                explained=float((observed&near_model).sum()/observed.sum())
                density=observed.sum()/max(1,pm.sum())
                if recall<.79 or explained<.79 or not .55<=density<=1.65:continue
                combined=.5*recall+.5*explained
                box=(x-hx+int(x0),y-hy+int(y0),x-hx+int(x1),y-hy+int(y1))
                proposals.append(ShortRest(symbol,x,y,box,float(combined),recall,explained,
                              float(pm.sum()/p.sum()),0 if symbol=="rest.quarter" else 1 if symbol=="rest.eighth" else 2))
    # Retain one peak per symbol/location, keeping plausible competing types.
    kept=[]
    for q in sorted(proposals,key=lambda q:(-q.score,q.x,q.y,q.symbol)):
        if not any(q.symbol==r.symbol and abs(q.x-r.x)<.75*s and abs(q.y-r.y)<.8*s for r in kept):kept.append(q)
    return sorted(kept,key=lambda q:(q.x,q.symbol))

def short_rest_observation(candidates):
    """Exclusive alternatives for one physical rest region in eighth units."""
    from .predictive import Hypothesis,Observation
    q=tuple(candidates)
    if not q:raise ValueError("no visual rest evidence")
    if len({r.symbol for r in q})!=len(q):raise ValueError("duplicate symbol alternatives")
    if max(r.box[0] for r in q)>=min(r.box[2] for r in q) or max(r.box[1] for r in q)>=min(r.box[3] for r in q):
        raise ValueError("alternatives must overlap at one physical location")
    x=round(float(np.median([r.x for r in q])))
    return Observation(f"short-rest-{x}",x,tuple(Hypothesis("rest",DURATIONS[r.symbol],r.score) for r in q))


def scan_short_rest_region(image,staff,profile,*,scope,page,staff_index,start_x,end_x,
                           expected=tuple(DURATIONS)):
    """Record predicted shape bounds and visible support, not measured glyph geometry."""
    from .recognition_profile import Region,SymbolObservation
    if profile.scope!=scope or min(page,staff_index)<1:
        raise ValueError("invalid scope or source indices")
    found=short_rest_candidates(image,staff,start_x,end_x,expected=expected)
    for r in found:
        profile.record(SymbolObservation(r.symbol,Region(page,staff_index,r.box),
            "parametric-short-rest",r.score,("visible-foreground","local-ink-explanation")))
    return tuple(found)
