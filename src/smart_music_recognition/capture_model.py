"""Experimental native-pixel symbol matching with an explicit capture profile.

Estimate feasible line-width/blur/contrast combinations on independently
selected staff-line regions. These parameters need not be uniquely identifiable.
Render competing original head geometries at source pixel resolution, rather
than upsampling the source. No candidate position or duration is inferred.
"""
from dataclasses import dataclass
from itertools import product
import numpy as np
from scipy import ndimage as ndi
from scipy.special import ndtr
from .head_family import Outer, Shape, _ellipse
from .recognition_profile import EngravingScope, Region


@dataclass(frozen=True)
class CaptureModel:
    line_width_spaces: float
    blur_pixels: float
    contrast: float
    error: float


@dataclass(frozen=True)
class CaptureProfile:
    scope: EngravingScope
    training_region: Region
    spacing: float
    background: float
    models: tuple[CaptureModel, ...]
    line_samples: int
    ink_region: Region | None = None


@dataclass(frozen=True)
class HeadFit:
    family: str
    error: float
    center: tuple[float,float]
    model: CaptureModel


@dataclass(frozen=True)
class HeadMatch:
    status: str
    preferred: str | None
    alternatives: tuple[HeadFit,...]
    region: Region
    # One best family per feasible capture model, even if they disagree.
    model_preferences: tuple[str,...]


def _line_response(offset,width,blur):
    # Integrate the blurred continuous stripe over each square pixel's
    # vertical aperture. A horizontal staff is the local approximation.
    d=np.asarray(offset)[...,None]+(np.arange(12)+.5)/12-.5
    if blur==0:return (abs(d)<=width/2).mean(-1)
    return (ndtr((d+width/2)/blur)-ndtr((d-width/2)/blur)).mean(-1)


def calibrate_capture(image,geometry,*,scope,region,ink_region=None):
    """Fit a bounded bank to raw line profiles; never fit on target glyphs.

    region is a caller-selected calibration rectangle on one staff. The
    fitted combinations are provisional, not recovered optical specifications.
    """
    a=np.asarray(image.convert("L"),dtype=float)
    x0,y0,x1,y1=region.box
    if x0<geometry.left or x1-1>geometry.right or x1>a.shape[1] or y1>a.shape[0]:
        raise ValueError("calibration region outside observed staff")
    roi=a[y0:y1,x0:x1];bg=float(np.percentile(roi,90))
    lower=max(1.,bg-float(np.percentile(roi,2)))
    if lower<14:return None
    dark_anchor=None
    if ink_region is not None:
        if (ink_region.page,ink_region.staff)!=(region.page,region.staff):
            raise ValueError("ink anchor must share calibration scope")
        u,v,w,z=ink_region.box
        if w>a.shape[1] or z>a.shape[0] or w-u<3 or z-v<3:
            raise ValueError("invalid ink anchor")
        q=a[v:z,u:w]
        # An independently selected broad ink patch must contain a small
        # dark plateau. A single extreme pixel or narrow line is not enough.
        dark=float(np.percentile(q,10))
        if (bg-dark)<30 or not (ndi.uniform_filter((q<=dark+12).astype(float),size=3,mode="constant")>=.99).any():
            return None
        dark_anchor=bg-dark
    samples=[];s=geometry.spacing
    # Spatially separate columns; the whole rectangle is retained as provenance.
    for x in np.linspace(x0,x1-1,min(20,max(3,(x1-x0)//max(2,round(s)))),dtype=int):
        top,ss=geometry.at(int(x))
        for k in range(5):
            cy=top+k*ss
            ys=np.arange(round(cy)-max(1,round(.36*ss)),round(cy)+max(1,round(.36*ss))+1)
            if ys[0]<y0 or ys[-1]>=y1:continue
            v=bg-a[ys,x]
            if v.max()<14 or v.min()>.45*v.max():continue
            samples.append((ys-cy,v,ss))
    if len(samples)<15:return None
    # Different phases compensate for quantization/line-lattice uncertainty.
    # The same optical model is fit across independent columns/lines.
    offsets=np.stack([r[0] for r in samples if len(r[0])==len(samples[0][0])])
    rows=[r for r in samples if len(r[0])==offsets.shape[1]]
    values=np.stack([r[1] for r in rows]);scales=np.array([r[2] for r in rows])
    if len(rows)<15:return None
    phases=np.array([-.65,-.325,0,.325,.65])
    d=offsets[:,None,:]+phases[None,:,None]
    bank=[]
    contrasts=(sorted(set(round(min(bg,dark_anchor*q),2) for q in (.96,1.,1.04)))
               if dark_anchor is not None else
               sorted(set(round(min(bg,max(lower*.90,lower*q)),2) for q in (1.,1.18,1.40,1.75,2.2,bg/lower))))
    for width,blur in product((.07,.10,.14,.18,.23,.28),(0.,.25,.5,.75,1.,1.25)):
        # Vary local staff size across sample columns.
        pred=np.stack([_line_response(di,width*ss,blur) for di,ss in zip(d,scales)])
        for contrast in contrasts:
            e=np.mean(abs(pred*contrast-values[:,None,:]),axis=-1).min(1)
            loss=float(np.median(e)/max(bg,1))
            bank.append(CaptureModel(width,blur,contrast,loss))
    bank.sort(key=lambda m:m.error)
    if not bank or bank[0].error>.14:return None
    # Retain materially distinct near-equivalent blur/width models rather
    # than claim that blur and ink thickness are separately identified.
    keep=[]
    for m in bank:
        if m.error>bank[0].error+.018:break
        if any(m.blur_pixels==q.blur_pixels and abs(m.line_width_spaces-q.line_width_spaces)<.05
               and abs(m.contrast-q.contrast)<.15*bg for q in keep):continue
        keep.append(m)
        if len(keep)==5:break
    return CaptureProfile(scope,region,s,bg,tuple(keep),len(rows),ink_region)


def _default_shapes():
    o=Outer(.69,.43,-.30)
    return (
        Shape(o,0.,0.,0.,"filled"),
        Shape(Outer(.72,.44,-.30),0.,0.,0.,"filled"),
        Shape(o,.45,.20,-.45,"open"),
        Shape(Outer(.72,.44,-.30),.49,.24,-.45,"open"),
    )


def render_head(geometry,box,center,shape,model,*,oversample=8,ideal=False):
    """Return expected fractional darkness at the original pixel centres.

    Staff ink and glyph ink are combined *before* optical blur and sampling.
    The surrounding stem, ledger lines or other marks are not represented.
    """
    x0,y0,x1,y1=box;cx,cy=center
    s=geometry.at(cx)[1]
    q=1 if ideal else oversample
    pad=0 if ideal else max(2,int(np.ceil(3*model.blur_pixels)))
    # Pixel centres correspond to integer source coordinates.
    xs=x0-pad+(np.arange((x1-x0+2*pad)*q)+.5)/q-.5
    ys=y0-pad+(np.arange((y1-y0+2*pad)*q)+.5)/q-.5
    xx,yy=np.meshgrid(xs,ys)
    ink=np.zeros(xx.shape,dtype=bool)
    if shape is not None:
        e=_ellipse((xx-cx)/s,(yy-cy)/s,shape.outer.rx,shape.outer.ry,shape.outer.angle)
        ink=e<=1
        if shape.family!="filled":
            inner=_ellipse((xx-cx)/s,(yy-cy)/s,shape.inner_rx,shape.inner_ry,shape.inner_angle)
            ink &= inner>=1
    # Padding is used only for the local rendering; edge geometry is
    # evaluated at the nearest observed x, not claimed as new evidence.
    xx0=np.clip(xs,geometry.left,geometry.right)
    obs=geometry.observations;knots=np.array([v.x for v in obs])
    tops=np.interp(xx0,knots,[v.top for v in obs])
    spaces=np.interp(xx0,knots,[v.spacing for v in obs])
    tops+=np.minimum(0,xx0-knots[0])*obs[0].slope+np.maximum(0,xx0-knots[-1])*obs[-1].slope
    for k in range(5):
        d=abs(ys[:,None]-(tops+k*spaces)[None,:])
        ink |= d<=model.line_width_spaces*spaces[None,:]/2
    z=ink.astype(float)
    if not ideal and model.blur_pixels>0:z=ndi.gaussian_filter(z,model.blur_pixels*q,mode="nearest")
    z=z.reshape(y1-y0+2*pad,q,x1-x0+2*pad,q).mean((1,3))
    return z[pad:pad+y1-y0,pad:pad+x1-x0]


def match_head(image,geometry,profile,*,scope,region,center,shapes=None,ideal=False):
    """Compare filled/open hypotheses at a supplied center in a held-out box.

    ideal=True is the same shape bank with binary pixel-centre templates and
    thresholded observations. Neither method is a full note detector.
    """
    if scope!=profile.scope or not .8<=geometry.spacing/profile.spacing<=1.2:
        raise ValueError("capture profile scope/scale mismatch")
    for r in (profile.training_region,profile.ink_region):
        if r is not None and (r.page,r.staff)==(region.page,region.staff):
            if max(r.box[0],region.box[0])<min(r.box[2],region.box[2]) and max(r.box[1],region.box[1])<min(r.box[3],region.box[3]):
                raise ValueError("matching region overlaps capture calibration")
    x0,y0,x1,y1=region.box;cx,cy=center
    a=np.asarray(image.convert("L"),float)
    if not (geometry.left<=x0<=cx<x1<=geometry.right+1 and y0<=cy<y1<=a.shape[0] and x1<=a.shape[1]):
        raise ValueError("invalid match region")
    if min(x1-x0,y1-y0)<3:return HeadMatch("insufficient-resolution",None,(),region,())
    shapes=tuple(_default_shapes() if shapes is None else shapes)
    if {s.family for s in shapes}!={"filled","open"}:raise ValueError("both competing head families required")
    target=a[y0:y1,x0:x1]
    fits=[];prefs=[];margins=[];improvements=[]
    for model in profile.models:
        obs=np.clip((profile.background-target)/model.contrast,0.,1.)
        if ideal:obs=(obs>=.5).astype(float)
        best={}
        for shape,dx,dy in product(shapes,(-.35,0.,.35),(-.35,0.,.35)):
            c=(cx+dx,cy+dy)
            if not geometry.left<=c[0]<=geometry.right:continue
            rendered=render_head(geometry,region.box,c,shape,model,ideal=ideal)
            loss=float(np.mean(abs(obs-rendered)))
            fit=HeadFit(shape.family,loss,c,model)
            if shape.family not in best or loss<best[shape.family].error:best[shape.family]=fit
        if len(best)!=2:continue
        ranked=sorted(best.values(),key=lambda f:f.error)
        fits.extend(ranked);prefs.append(ranked[0].family);margins.append(ranked[1].error-ranked[0].error)
        staff_only=render_head(geometry,region.box,center,None,model,ideal=ideal)
        improvements.append(float(np.mean(abs(obs-staff_only)))-ranked[0].error)
    # Agreement across feasible profiles is necessary, not sufficient, for a
    # provisional shape preference. Tiny differences leave both alternatives.
    if (profile.ink_region is None or len(prefs)!=len(profile.models) or not prefs
            or len(set(prefs))!=1 or min(margins)<.012 or min(improvements)<.022
            or max(min(f.error for f in fits if f.model==m) for m in profile.models)>.25):
        return HeadMatch("unresolved",None,tuple(fits),region,tuple(prefs))
    return HeadMatch("candidate",prefs[0],tuple(fits),region,tuple(prefs))
