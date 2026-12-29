"""Experimental cross-symbol geometric transfer, with explicit provenance.

Fit an outer ellipse to independently supplied filled-head examples. Predict
hollow models from that geometry, but never assume hollow/whole glyphs share
the exact same silhouette. Ignore staff/possible ledger rows rather than
altering their ink. Keep this detector independent of existing ring evidence.
"""
from dataclasses import dataclass
from itertools import product
import numpy as np
from scipy import ndimage as ndi, signal
from .vision import Candidate, _ink, Staff
from .opening import _stem_support

@dataclass(frozen=True)
class Outer:
    rx: float
    ry: float
    angle: float

@dataclass(frozen=True)
class Shape:
    outer: Outer
    inner_rx: float
    inner_ry: float
    inner_angle: float
    family: str

@dataclass(frozen=True)
class FamilyProfile:
    context: str
    spacing: float
    outer: Outer
    examples: int

@dataclass(frozen=True)
class FamilyMatch:
    candidate: Candidate
    shape: Shape
    ring: float
    white: float
    outside: float
    stem: bool

def _grid(s):
    y,x=np.mgrid[-round(.9*s):round(.9*s)+1,-round(1.45*s):round(1.45*s)+1]
    return x/s,y/s

def _ellipse(x,y,rx,ry,angle):
    u=x*np.cos(angle)+y*np.sin(angle);v=-x*np.sin(angle)+y*np.cos(angle)
    return (u/rx)**2+(v/ry)**2

def _valid_rows(staff,y,ledger_depth=2):
    # At likely ledger positions, do not presume ink is part of the glyph.
    # This masks a few pixels even if no actual ledger line exists; it is a
    # conservative observability model, not line-removal or reconstruction.
    s=staff.spacing
    lines=[*staff.lines_y,*[staff.lines_y[0]-k*s for k in range(1,ledger_depth+1)],
           *[staff.lines_y[-1]+k*s for k in range(1,ledger_depth+1)]]
    return np.min(np.abs(np.asarray(y)[...,None]-lines),axis=-1) > max(.75,.075*s)

def fit_filled_family(image,staff,seeds,*,context):
    """Fit robust medians from >=3 independent, stem-supported seed regions.
    Caller supplies independent evidence; no claim that automatic seeds are true.
    """
    s=staff.spacing;ink=_ink(image);xg,yg=_grid(s);hy,hx=np.array(xg.shape)//2
    masks=[]
    for rx,ry,ang in product(np.arange(.48,.84,.04),np.arange(.32,.54,.035),(-.5,-.35,-.2,0.)):
        e=_ellipse(xg,yg,rx,ry,ang)
        masks.append((Outer(round(float(rx),3),round(float(ry),3),ang),e<=1))
    found=[];seen=[]
    for c in seeds:
        if any(abs(c.x-x)<1.3*s for x in seen):continue
        if not _stem_support(ink,staff,c):continue
        if c.x-hx<0 or c.x+hx>=ink.shape[1] or c.y-hy<staff.crop[1] or c.y+hy>=staff.crop[3]:continue
        pg=ink[c.y-hy:c.y+hy+1,c.x-hx:c.x+hx+1]
        valid=_valid_rows(staff,np.arange(c.y-hy,c.y+hy+1))[:,None] & (abs(yg)<.63)
        # Compare silhouette overlap, not just foreground density. The model
        # can retain mild stem contamination and limited center quantization.
        targets=pg&valid
        best=None
        for g,m in masks:
            a=m&valid
            score=2*np.count_nonzero(a&targets)/max(1,a.sum()+targets.sum())
            if best is None or score>best[0]:best=(score,g)
        if best and best[0]>=.77:
            found.append(best[1]);seen.append(c.x)
        if len(found)==12:break
    if len(found)<3:return None
    vals=np.array([(f.rx,f.ry,f.angle) for f in found])
    med=np.median(vals,axis=0)
    # Reject incompatible mixtures rather than silently averaging engravings.
    compatible=(np.abs(vals-med)<=np.array([.12,.09,.23])).all(axis=1)
    if compatible.sum()<3 or compatible.mean()<.75:return None
    med=np.median(vals[compatible],axis=0)
    return FamilyProfile(context,s,Outer(*map(float,med)),int(compatible.sum()))

def predicted_shapes(profile,*,whole=True):
    """Independently variable inner geometry; whole note is a related family,
    not simply a filled head with its center erased."""
    o=profile.outer
    variants=[]
    for scale,irx,iry in product((1.,1.12),(.63,.77),(.35,.55)):
        variants.append(Shape(Outer(o.rx*scale,o.ry,o.angle),o.rx*scale*irx,o.ry*iry,o.angle-.15,"open"))
    if whole:
        for scale,irx,ang in product((1.28,1.48),(.42,.52),(.55,1.0)):
            outer=Outer(o.rx*scale,o.ry*1.04,0.)
            variants.append(Shape(outer,outer.rx*irx,outer.ry*.94,ang,"whole"))
    return tuple(variants)

def _masks(s,g):
    x,y=_grid(s);o=g.outer
    outer=_ellipse(x,y,o.rx,o.ry,o.angle)
    inner=_ellipse(x,y,g.inner_rx,g.inner_ry,g.inner_angle)
    ring=(outer<=1.05)&(inner>=1.0);hole=inner<=.8
    outside=(outer>=1.3)&(outer<=1.9)&(abs(y)<.62)
    theta=np.arctan2(y,x)
    arcs=tuple(ring & (abs(np.angle(np.exp(1j*(theta-a))))<=np.pi/4) for a in (0,np.pi/2,np.pi,-np.pi/2))
    return ring,hole,outside,arcs

def search_family(image,staff,profile,*,context,start_x,end_x,shapes=None,staff_steps=None):
    """Search only in the requested region; no rhythm guessed or forced.
    All scores are heuristic, each contrast is normalized by visible pixels."""
    if context!=profile.context or not .9<=staff.spacing/profile.spacing<=1.1:raise ValueError("incompatible engraving context")
    if not staff.left<=start_x<end_x<=staff.right+1:raise ValueError("invalid interval")
    s=staff.spacing;ink=_ink(image);top=staff.lines_y[0]
    steps=tuple(range(-5,15)) if staff_steps is None else tuple(sorted(set(staff_steps)))
    if not steps:return []
    if min(steps)<-14 or max(steps)>22:raise ValueError("bounded staff step range")
    depth=2 if staff_steps is None else max(2,(-min(steps))//2,(max(steps)-8)//2)
    if staff_steps is None:
        ymin=max(staff.crop[1],round(top-2.85*s));ymax=min(staff.crop[3],round(staff.lines_y[-1]+3.1*s))
    else:
        ymin=max(staff.crop[1],round(top+(min(steps)/2-.4)*s))
        ymax=min(staff.crop[3],round(top+(max(steps)/2+.4)*s)+1)
    if ymin>=ymax:return []
    pad=round(1.5*s);lo=max(0,start_x-pad);hi=min(ink.shape[1],end_x+pad)
    yl=max(staff.crop[1],ymin-pad);yh=min(staff.crop[3],ymax+pad)
    visible=np.broadcast_to(_valid_rows(staff,np.arange(yl,yh),depth)[:,None],(yh-yl,hi-lo)).astype(float)
    sample=ink[yl:yh,lo:hi]*visible
    view=(slice(ymin-yl,ymax-yl),slice(start_x-lo,end_x-lo))
    lattice=np.zeros((ymax-ymin,end_x-start_x),bool)
    for k in steps:
        y=round(top+k*s/2-ymin)
        if 0<=y<len(lattice):lattice[max(0,y-1):y+2]=True
    proposals=[]
    def corr(a,k):return signal.correlate(a,k.astype(float),mode="same",method="fft")[view]
    for g in predicted_shapes(profile) if shapes is None else shapes:
        p,h,n,arcs=_masks(s,g)
        if not (p.any() and h.any() and n.any()):continue
        def coverage(mask):
            count=corr(visible,mask)
            return np.where(count>=max(2,.22*mask.sum()),corr(sample,mask)/np.maximum(count,1),np.nan)
        ring=coverage(p);hole=coverage(h);outside=coverage(n)
        score=ring-.70*hole-.25*outside
        score=np.round(np.where(lattice & np.isfinite(score),score,-1.),6)
        maxima=(score==ndi.maximum_filter(score,size=(max(1,round(.7*s)),max(1,round(.9*s)))))&(score>=.57)
        hy,hx=np.array(p.shape)//2
        for yy,xx in zip(*np.where(maxima)):
            x,y=int(xx+start_x),int(yy+ymin)
            if x-hx<lo or x+hx>=hi or y-hy<yl or y+hy>=yh:continue
            if ring[yy,xx]<.65 or hole[yy,xx]>.20 or outside[yy,xx]>.38:continue
            local=sample[y-hy-yl:y+hy-yl+1,x-hx-lo:x+hx-lo+1]
            vis=visible[y-hy-yl:y+hy-yl+1,x-hx-lo:x+hx-lo+1]
            # Require opposite sides, not merely an edge of a filled note.
            arc_cov=[(local*a).sum()/(vis*a).sum() if (vis*a).sum()>=max(2,.25*a.sum()) else None for a in arcs]
            observed=[v for v in arc_cov if v is not None]
            if len(observed)<2 or min(observed)<.35 or arc_cov[0] is None or arc_cov[2] is None:continue
            c=Candidate(x,y,round((y-top)/(s/2)),float(score[yy,xx]))
            stem=_stem_support(ink,staff,c)
            if g.family=="open" and not stem:continue
            if g.family=="whole" and stem:continue
            if g.family=="whole" and (score[yy,xx]<.69 or min(observed)<.5):continue
            proposals.append(FamilyMatch(c,g,float(ring[yy,xx]),float(1-hole[yy,xx]),float(outside[yy,xx]),stem))
    kept=[]
    for q in sorted(proposals,key=lambda q:(-q.candidate.match_score,q.candidate.x,q.candidate.y)):
        c=q.candidate
        if not any(abs(c.x-k.candidate.x)<.7*s and abs(c.y-k.candidate.y)<.4*s for k in kept):kept.append(q)
    return sorted(kept,key=lambda q:(q.candidate.x,q.candidate.y))

def radial_thickness(shape,angles=32):
    """Model implied radial wall thickness in staff spaces, not a direct
    measurement of every stroke pixel. Noteheads need not have uniform width."""
    a=np.linspace(0,2*np.pi,angles,endpoint=False)
    x,y=np.cos(a),np.sin(a);o=shape.outer
    outer=1/np.sqrt(_ellipse(x,y,o.rx,o.ry,o.angle))
    inner=1/np.sqrt(_ellipse(x,y,shape.inner_rx,shape.inner_ry,shape.inner_angle))
    return outer-inner

@dataclass(frozen=True)
class HollowCalibration:
    context: str
    spacing: float
    shape: Shape
    examples: int
    # A single exemplar offers a provisional hypothesis, not a verified font.
    status: str
    thickness_min: float
    thickness_median: float
    thickness_max: float

def calibrate_hollow_examples(image,staff,profile,seeds,*,context,family,reviewed=False):
    """Refine inner/outer ellipse geometry from independently reviewed examples.
    Fits only supplied source regions; caller must use different regions for
    evaluation. Never auto-promote a search hit into a training example."""
    if not reviewed:raise ValueError("reviewed hollow examples required")
    if context!=profile.context or not .9<=staff.spacing/profile.spacing<=1.1:raise ValueError("incompatible engraving context")
    if family not in ("open","whole"):raise ValueError("invalid family")
    s=staff.spacing;ink=_ink(image);xg,yg=_grid(s);hy,hx=np.array(xg.shape)//2
    models=[]
    for base in predicted_shapes(profile):
        if base.family!=family:continue
        for sx,sy,ix,iy,delta in product((.94,1.,1.06),(.94,1.,1.06),(.87,1.,1.13),(.87,1.,1.13),(-.15,0.,.15)):
            o=base.outer
            g=Shape(Outer(o.rx*sx,o.ry*sy,o.angle),base.inner_rx*ix,base.inner_ry*iy,base.inner_angle+delta,family)
            if np.min(radial_thickness(g))<.025:continue
            p,h,n,_=_masks(s,g)
            if p.any() and h.any() and n.any():models.append((g,p,h,n))
    fits=[];seen=[]
    for c in seeds:
        if any(abs(c.x-x)<1.3*s for x in seen):continue
        if c.x-hx<0 or c.x+hx>=ink.shape[1] or c.y-hy<staff.crop[1] or c.y+hy>=staff.crop[3]:continue
        pg=ink[c.y-hy:c.y+hy+1,c.x-hx:c.x+hx+1]
        valid=_valid_rows(staff,np.arange(c.y-hy,c.y+hy+1))[:,None]
        best=None
        for g,p,h,n in models:
            pos=p&valid;hole=h&valid;neg=n&valid
            if min(pos.sum(),hole.sum(),neg.sum())<3:continue
            ring=pg[pos].mean();white=1-pg[hole].mean();outside=pg[neg].mean()
            if ring<.67 or white<.72 or outside>.35:continue
            # Penalize unused ink and unfilled predicted pixels equally; avoid
            # choosing a tiny hole merely because its center is white.
            valid_head=valid & (abs(yg)<.63)
            target=pg&valid_head
            estimate=pos&valid_head
            f1=2*(target&estimate).sum()/max(1,target.sum()+estimate.sum())
            score=f1+.18*white-.12*outside
            if best is None or score>best[0]:best=(score,g)
        if best and best[0]>=.75:
            fits.append(best[1]);seen.append(c.x)
    if not fits:return None
    vals=np.array([(f.outer.rx,f.outer.ry,f.outer.angle,f.inner_rx,f.inner_ry,f.inner_angle) for f in fits])
    med=np.median(vals,axis=0)
    good=(np.abs(vals-med)<=np.array([.12,.08,.20,.12,.08,.30])).all(axis=1)
    if good.mean()<.75:return None
    selected=[f for f,k in zip(fits,good) if k]
    # Retain an actual fitted exemplar as medoid rather than invent geometry.
    distances=np.abs(vals[good]-med).sum(axis=1)
    g=selected[int(np.argmin(distances))]
    t=radial_thickness(g)
    return HollowCalibration(context,s,g,len(selected),"consensus" if len(selected)>=3 else "provisional",
                             float(t.min()),float(np.median(t)),float(t.max()))

def search_calibrated(image,staff,profile,calibration,*,context,start_x,end_x):
    if calibration.context!=context or not .9<=staff.spacing/calibration.spacing<=1.1:raise ValueError("incompatible calibration")
    return search_family(image,staff,profile,context=context,start_x=start_x,end_x=end_x,shapes=(calibration.shape,))
