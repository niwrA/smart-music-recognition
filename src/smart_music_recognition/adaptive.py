"""Score-conditioned local notehead evidence (experimental).

A trusted seed's morphology is reusable within the same printing context, not
its musical pitch or duration. No score-derived templates are persisted.
"""
from dataclasses import dataclass
import numpy as np
from scipy import ndimage as ndi
from .vision import Candidate, _ink
from .opening import _stem_support


@dataclass(frozen=True)
class HeadProfile:
    spacing: float
    seed: Candidate
    width_spaces: float
    height_spaces: float
    positive: np.ndarray
    negative: np.ndarray


def _soft_ink(image,staff):
    a=_ink(image).astype(float)
    for y in staff.lines_y:
        q=int(np.floor(y))
        if q>=1 and q+2<a.shape[0]:
            a[q:q+2,:]=(a[q-1,:]+a[q+2,:])/2
    return a


def learn_head_profile(image,staff,seed,*,trusted=False):
    """Only a separately reviewed seed may prime the score-specific search.

    Cut an ink patch in staff-space units. Exclude extreme stem regions;
    collect observed width/height and foreground/near-background morphology.
    Returning None is an explicit refusal to learn from insufficient evidence.
    """
    if not trusted or not _stem_support(_ink(image),staff,seed):
        return None
    return _profile_from_pixels(_soft_ink(image,staff),staff,seed)


def _profile_from_pixels(a,staff,seed):
    """Extract morphology only; caller decides eligibility, not verification."""
    s=staff.spacing
    rx=round(1.05*s);ry=round(.9*s);x,y=seed.x,seed.y
    if x-rx<staff.left or x+rx>staff.right or y-ry<staff.crop[1] or y+ry>=staff.crop[3]:
        return None
    patch=a[y-ry:y+ry+1,x-rx:x+rx+1]; Y,X=np.mgrid[-ry:ry+1,-rx:rx+1]
    # Stem contamination is expected near left/right vertical tangents; let
    # the central head pixels, not distant stems or flags, define its shape.
    allowed=(abs(Y)<=.56*s)&(abs(X)<=.91*s)&((X/(1.0*s))**2+(Y/(.67*s))**2<=1.)
    pos=(patch>=.70)&allowed
    yy,xx=np.where(pos)
    if not len(xx):return None
    width=(xx.max()-xx.min()+1)/s;height=(yy.max()-yy.min()+1)/s
    if not .65<=width<=1.85 or not .42<=height<=1.2 or pos.sum()<.24*s*s:
        return None
    negative=ndi.binary_dilation(pos,iterations=max(1,round(.23*s)))&~pos&allowed&(patch<.2)
    if not negative.any():return None
    pos.setflags(write=False);negative.setflags(write=False)
    return HeadProfile(s,seed,float(width),float(height),pos,negative)


def adaptive_head_candidates(image,staff,profile,*,start_x,end_x=None,min_match=.76):
    """Run the learned head morphology as an independent local visual search.

    Every hypothesis has new pixel evidence and independent stem support.
    No prediction of pitch, duration, or x-coordinate from a previous note.
    Restrict to the source staff and similar scale; foreign fonts/heads need
    fresh evidence. Keep the generic detector in parallel rather than replace it.
    """
    if not .9<=staff.spacing/profile.spacing<=1.1:
        raise ValueError('relearn profile for a different staff scale')
    if not staff.left<=start_x<=staff.right:raise ValueError('invalid start')
    end_x=staff.right+1 if end_x is None else end_x
    if not start_x<end_x<=staff.right+1:raise ValueError('invalid end')
    if not 0<min_match<=1:raise ValueError('invalid threshold')
    a=_soft_ink(image,staff); ink=_ink(image);s=staff.spacing;y0=staff.lines_y[0]
    pos=profile.positive;neg=profile.negative
    ratio=s/profile.spacing
    if abs(ratio-1)>.001:
        pos=ndi.zoom(pos.astype(float),ratio,order=0)>0;neg=ndi.zoom(neg.astype(float),ratio,order=0)>0
    if not pos.any() or not neg.any():return []
    kernel=pos/pos.sum()-.35*neg/neg.sum()
    ymin=max(staff.crop[1],round(y0-2.85*s));ymax=min(staff.crop[3],round(staff.lines_y[-1]+3.1*s))
    # Pad the requested interval so correlation never fabricates blank context.
    margin=max(pos.shape);lo=max(0,start_x-margin);hi=min(a.shape[1],end_x+margin)
    yl=max(0,ymin-margin);yh=min(a.shape[0],ymax+margin)
    score=ndi.correlate(a[yl:yh,lo:hi],kernel,mode='constant')[ymin-yl:ymax-yl,start_x-lo:end_x-lo]
    mask=np.zeros_like(score,dtype=bool);tol=max(1,round(s/8))
    for step in range(-5,15):
        y=round(y0+step*s/2-ymin)
        if 0<=y<len(mask):mask[max(0,y-tol):y+tol+1,:]=True
    score=np.where(mask,score,0.)
    peaks=(score==ndi.maximum_filter(score,size=(max(1,round(.75*s)),max(1,round(.94*s)))))&(score>=min_match)
    accepted=[]
    for y,x in zip(*np.where(peaks)):
        c=Candidate(int(x+start_x),int(y+ymin),round((y+ymin-y0)/(s/2)),round(float(score[y,x]),3))
        if _stem_support(ink,staff,c):accepted.append(c)
    kept=[]
    for c in sorted(accepted,key=lambda v:v.match_score,reverse=True):
        if not any(abs(c.x-k.x)<.65*s and abs(c.y-k.y)<.35*s for k in kept):kept.append(c)
    return sorted(kept,key=lambda c:(c.x,c.y))
