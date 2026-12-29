"""Bounded relational visual hypotheses between independently observed events.

No event is inferred from an arc, numeral or meter. Ties/slurs are candidate
connections and triplets are exact rational transforms only after visual
group evidence. Cross-staff and nested/complex grouping are unsupported.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import product
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as ndi

from .vision import _ink


@dataclass(frozen=True)
class Anchor:
    id: str
    x: int
    y: int
    step: int

    def __post_init__(self):
        if not self.id or min(self.x,self.y)<0:raise ValueError("invalid anchor")


@dataclass(frozen=True)
class ArcEvidence:
    start_id: str
    end_id: str
    alternatives: tuple[str,...]
    side: int
    coverage: float
    explained_ink: float
    path: tuple[tuple[int,int],...]
    support_boxes: tuple[tuple[int,int,int,int],...]


@dataclass(frozen=True)
class TupletEvidence:
    ids: tuple[str,...]
    number: int
    ratio: Fraction
    score: float
    bracket: bool
    box: tuple[int,int,int,int]
    support_boxes: tuple[tuple[int,int,int,int],...]


def _available(image,staff):
    ink=_ink(image);v=np.ones(ink.shape[0],bool);s=staff.spacing
    for line in staff.lines_y:
        for y in range(max(0,round(line-.13*s)),min(len(v),round(line+.13*s)+1)):
            if ink[y,staff.left:staff.right+1].mean()>=.65:v[y]=False
    return ink,v


def arc_candidates(image,staff,anchors):
    """Match bounded thin curvature between adjacent or nearby note anchors.

    Same-step adjacent notes may be tie OR slur; pitch spelling and voice
    context are required to confirm a tie. Unequal steps or skipped endpoints
    supply slur-only hypotheses, not a forced legato interpretation.
    """
    s=staff.spacing;anchors=tuple(anchors)
    if any(b.x<=a.x for a,b in zip(anchors,anchors[1:])):raise ValueError("ordered anchors required")
    if len({a.id for a in anchors})!=len(anchors):raise ValueError("unique anchors required")
    ink,valid=_available(image,staff);found=[]
    for i,a in enumerate(anchors):
        for j in range(i+1,min(len(anchors),i+5)):
            b=anchors[j]
            if not 2.1*s<=b.x-a.x<=18*s:continue
            if abs(a.y-b.y)>4*s:continue
            proposals=[]
            for side,start_offset,end_offset,height in product((-1,1),(.48,.75,1.05),(.48,.75,1.05),(.45,.75,1.05,1.4,1.8)):
                x0=round(a.x+.45*s);x1=round(b.x-.45*s)
                xs=np.arange(x0,x1+1)
                if len(xs)<s or xs[0]<0 or xs[-1]>=ink.shape[1]:continue
                t=np.linspace(0,1,len(xs))
                ys=np.rint((1-t)*(a.y+side*start_offset*s)+t*(b.y+side*end_offset*s)+side*height*s*4*t*(1-t)).astype(int)
                if ys.min()<staff.crop[1] or ys.max()>=staff.crop[3]:continue
                radius=max(1,round(.13*s));outer=max(radius+1,round(.32*s))
                observed=hit=actual=explained=0;good=[]
                for x,y in zip(xs,ys):
                    l=max(0,y-radius);r=min(len(valid),y+radius+1)
                    if not valid[l:r].any():continue
                    observed+=1
                    h=int((ink[l:r,x]&valid[l:r]).sum())
                    # Thick beams, glyph bodies and intersections don't count
                    # as evidence for a thin curved line.
                    supported=0<h<=max(2,round(.22*s))
                    hit+=supported;good.append(supported)
                    l=max(0,y-outer);r=min(len(valid),y+outer+1)
                    actual+=int((ink[l:r,x]&valid[l:r]).sum())
                    explained+=min(h,max(2,round(.22*s)))
                if observed<.60*len(xs) or not actual:continue
                coverage=hit/observed;explanation=explained/actual
                if coverage<.86 or explanation<.79:continue
                if len(good)<5 or np.mean(good[:max(1,len(good)//5)])<.70 or np.mean(good[-max(1,len(good)//5):])<.70:continue
                path=tuple((int(x),int(y)) for x,y in zip(xs,ys))
                boxes=tuple((x,y-radius,x+1,y+radius+1) for x,y in path)
                identities=("tie","slur") if j==i+1 and a.step==b.step else ("slur",)
                proposals.append(ArcEvidence(a.id,b.id,identities,side,coverage,explanation,path,boxes))
            for side in (-1,1):
                q=[p for p in proposals if p.side==side]
                if q:found.append(max(q,key=lambda p:(p.coverage+p.explained_ink)))
    return tuple(found)


def _three(s):
    """Original open digit-three strokes; not a font or extracted exemplar."""
    hx,hy=round(.55*s),round(.85*s)
    im=Image.new("L",(2*hx+1,2*hy+1));d=ImageDraw.Draw(im)
    pts=[(-.34,-.53),(-.10,-.62),(.22,-.55),(.32,-.34),(.24,-.12),(-.03,0),
         (.25,.10),(.36,.34),(.25,.55),(-.05,.64),(-.36,.51)]
    d.line([(round(hx+x*s),round(hy+y*s)) for x,y in pts],fill=1,width=max(1,round(.12*s)),joint="curve")
    return np.asarray(im)>0


def triplet_candidate(image,staff,anchors,*,beam=None):
    """Three distinct anchors plus a numeral and bracket OR known beam.

    Beam association requires the same three heads, not arbitrary nearby ink.
    A bare '3' is insufficient (e.g. fingering). Only conventional triplets.
    """
    a=tuple(anchors);s=staff.spacing
    if len(a)!=3 or len({v.id for v in a})!=3 or not a[0].x<a[1].x<a[2].x:raise ValueError("three ordered anchors required")
    if not 3*s<=a[-1].x-a[0].x<=18*s:return None
    if beam is not None and (len(beam.stems)!=3 or any(abs(u.x-v.x)>.35*s for u,v in zip(a,beam.stems))):raise ValueError("beam does not match anchors")
    ink,valid=_available(image,staff);model=_three(s);hy,hx=np.array(model.shape)//2
    near=ndi.binary_dilation(model,iterations=max(1,round(.09*s)))
    candidates=[]
    midpoint=(a[0].x+a[-1].x)/2
    for side in (-1,1):
        extreme=min(q.y for q in a) if side<0 else max(q.y for q in a)
        if beam is not None:
            if side!=beam.stems[0].direction:continue
            extreme=round(np.mean([d.stem_tip for d in beam.stems]))
        offsets=(.65,1.,1.35,1.7) if beam is not None else (1.3,1.75,2.2,2.65,3.1)
        for offset in offsets:
            for x in range(round(midpoint-.30*s),round(midpoint+.30*s)+1,max(1,round(.10*s))):
                y=round(extreme+side*offset*s);l=x-hx;t=y-hy;r=l+model.shape[1];b=t+model.shape[0]
                if l<0 or r>ink.shape[1] or t<staff.crop[1] or b>staff.crop[3]:continue
                v=valid[t:b,None];expected=model&v;actual=ink[t:b,l:r]&v
                if expected.sum()<.7*model.sum() or not actual.any():continue
                dilated=ndi.binary_dilation(actual,iterations=max(1,round(.09*s)))&v
                recall=(dilated&expected).sum()/expected.sum()
                explained=(actual&near).sum()/actual.sum()
                if recall<.84 or explained<.82 or not .55<=actual.sum()/expected.sum()<=1.65:continue
                # Bracket horizontal pieces must span the predicted group,
                # with a vertical hook at each exterior endpoint.
                boxes=[(l,t,r,b)];bracket=False
                for yy in (y,round(y+.16*s),round(y-.16*s)):
                    radius=max(1,round(.09*s));stop=max(a[0].x+1,l);start=min(a[-1].x,r)
                    if stop-a[0].x<.6*s or a[-1].x-start<.6*s:continue
                    lo=max(0,yy-radius);hi=min(len(valid),yy+radius+1)
                    patch=ink[lo:hi]&valid[lo:hi,None]
                    left=patch[:,a[0].x:stop].any(0);right=patch[:,start:a[-1].x+1].any(0)
                    if not len(left) or not len(right) or min(left.mean(),right.mean())<.85:continue
                    hooks=[]
                    for q in (a[0],a[-1]):
                        y0=max(0,min(yy,round(yy-side*.38*s)));y1=min(len(valid),max(yy,round(yy-side*.38*s))+1)
                        xa=max(0,q.x-radius);xb=min(ink.shape[1],q.x+radius+1)
                        hooks.append((ink[y0:y1,xa:xb].any(1).mean(),(xa,y0,xb,y1)))
                    if min(v[0] for v in hooks)<.8:continue
                    bracket=True;boxes.extend(((a[0].x,lo,stop,hi),(start,lo,a[-1].x+1,hi),*(v[1] for v in hooks)));break
                if not bracket and beam is None:continue
                score=float((recall+explained)/2)
                candidates.append(TupletEvidence(tuple(q.id for q in a),3,Fraction(2,3),score,bracket,(l,t,r,b),tuple(boxes)))
    return max(candidates,key=lambda v:v.score) if candidates else None


def triplet_observations(observations,evidence):
    """Apply a supported candidate to exactly its three observations.

    Caller chooses this alternative; don't silently change unassociated
    durations or use the bar capacity to invent a triplet.
    """
    observations=tuple(observations)
    if tuple(o.id for o in observations)!=evidence.ids or evidence.number!=3 or evidence.ratio!=Fraction(2,3):
        raise ValueError("triplet evidence does not match observations")
    return tuple(replace(o,alternatives=tuple(replace(h,duration=h.duration*evidence.ratio,
        evidence_score=min(h.evidence_score,evidence.score)) for h in o.alternatives)) for o in observations)
