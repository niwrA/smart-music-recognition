"""Experimental score-local seed consensus from an observed staff opening.

All detections are hypotheses. Automatic seeds are not manually trusted
observations, and a profile is neither symbolic recognition nor a font model.
Only the prefix supplies training data; subsequent pixels cannot update it.
"""
from dataclasses import dataclass
from itertools import combinations
from typing import Optional
import numpy as np
from scipy import ndimage as ndi

from .vision import Candidate, _ink
from .opening import Opening, locate_opening, _stem_support
from .adaptive import HeadProfile, _soft_ink, _profile_from_pixels, adaptive_head_candidates


# Original geometric proposals, not learned from any published score.
SHAPES=((.42,.34),(.52,.39),(.6875,.444),(.78,.46))


@dataclass(frozen=True)
class SeedResult:
    status: str
    opening: Opening
    start_x: Optional[int]
    end_x: Optional[int]
    proposed: tuple[Candidate,...]
    eligible: tuple[Candidate,...]
    seeds: tuple[Candidate,...]
    profile: Optional[HeadProfile]
    reason: str


def bank_candidates(image,staff,start_x,end_x,*,min_match=.78,soft=None,ink=None):
    """Fixed multiscale comparator and seed proposer; no score-derived shape.

    Use the same search range, stem gate and suppression for every geometry.
    Match utilities across kernels are heuristic, not relative probabilities.
    """
    s=staff.spacing
    if not staff.left<=start_x<end_x<=staff.right+1:raise ValueError("invalid interval")
    if soft is None:soft=_soft_ink(image,staff)
    if ink is None:ink=_ink(image)
    y0=staff.lines_y[0]
    ymin=max(staff.crop[1],round(y0-2.85*s))
    ymax=min(staff.crop[3],round(staff.lines_y[-1]+3.1*s))
    pad=round(1.3*s)
    lo=max(0,start_x-pad);hi=min(soft.shape[1],end_x+pad)
    yl=max(0,ymin-pad);yh=min(soft.shape[0],ymax+pad)
    Y,X=np.mgrid[-round(.9*s):round(.9*s)+1,-round(1.2*s):round(1.2*s)+1]
    theta=-.30
    xx=X*np.cos(theta)+Y*np.sin(theta)
    yy=-X*np.sin(theta)+Y*np.cos(theta)
    mask=np.zeros((ymax-ymin,end_x-start_x),dtype=bool)
    tol=max(1,round(s/8))
    for k in range(-5,15):
        y=round(y0+k*s/2-ymin)
        if 0<=y<len(mask):mask[max(0,y-tol):y+tol+1,:]=True
    proposals=[]
    for rx,ry in SHAPES:
        d=(xx/(rx*s))**2+(yy/(ry*s))**2
        pos=d<=1;neg=(d>1.3)&(d<=2.1)
        if not pos.any() or not neg.any():continue
        kernel=pos/pos.sum()-.45*neg/neg.sum()
        score=ndi.correlate(soft[yl:yh,lo:hi],kernel,mode="constant")[ymin-yl:ymax-yl,start_x-lo:end_x-lo]
        score=np.where(mask,score,0.)
        peaks=(score==ndi.maximum_filter(score,size=(max(1,round(.75*s)),max(1,round(.94*s)))))&(score>=min_match)
        for y,x in zip(*np.where(peaks)):
            h=Candidate(int(x+start_x),int(y+ymin),round((y+ymin-y0)/(s/2)),round(float(score[y,x]),3))
            if _stem_support(ink,staff,h):proposals.append(h)
    kept=[]
    for h in sorted(proposals,key=lambda h:(-h.match_score,h.x,h.y)):
        if not any(abs(h.x-k.x)<.65*s and abs(h.y-k.y)<.40*s for k in kept):kept.append(h)
    return sorted(kept,key=lambda h:(h.x,h.y))


def _similar(a,b):
    # Small centre quantisation errors and staff-line erasure are expected:
    # allow one pixel of morphological tolerance, not wholesale deformation.
    if abs(a.width_spaces-b.width_spaces)>.34 or abs(a.height_spaces-b.height_spaces)>.26:return False
    pa,pb=a.positive,b.positive
    if pa.shape!=pb.shape:return False
    r=max(1,round(.075*a.spacing))
    da=ndi.binary_dilation(pa,iterations=r);db=ndi.binary_dilation(pb,iterations=r)
    overlap=(np.count_nonzero(pa&db)+np.count_nonzero(pb&da))/(pa.sum()+pb.sum())
    return overlap>=.88


def automatic_seed(image,staff,*,opening=None,min_seeds=3,training_end_x=None):
    """Select a complete-link consensus from distinct isolated prefix heads.

    Refuse missing clefs, too few independent samples or competing clusters.
    At most eight profiles are considered; a bounded search is explicit.
    A first musical event need not have been recognised. The seed can follow
    unresolved ink, but such ink is never treated as a decoded symbol.
    """
    if not 3<=min_seeds<=8:raise ValueError("min_seeds must be 3..8")
    opening=locate_opening(image,staff) if opening is None else opening
    start,end=opening.event_search_from_x,opening.event_search_to_x
    if training_end_x is not None and end is not None:
        if not end<=training_end_x<=staff.right+1:raise ValueError("invalid expanded prefix")
        end=training_end_x
    if opening.clef is None or start is None or end is None or end<=start:
        return SeedResult("unresolved-opening",opening,start,end,(),(),(),None,"no unique supported opening")
    s=staff.spacing
    ink=_ink(image);soft=_soft_ink(image,staff)
    heads=bank_candidates(image,staff,max(staff.left,start),min(staff.right+1,end),ink=ink,soft=soft)
    # Discard chord-like collisions; different x positions are required to
    # supply independent observations. Avoid edges of header/training window.
    isolated=[h for h in heads if h.x>=start+.9*s and h.x<=end-.9*s and
              not any(q is not h and abs(q.x-h.x)<1.25*s for q in heads)]
    profiles=[]
    for h in isolated:
        p=_profile_from_pixels(soft,staff,h)
        if p is not None:profiles.append(p)
    # Bounded deterministic complete-link grouping prevents a transitive
    # chain from drifting between incompatible glyph sizes.
    capped=len(profiles)>8
    profiles=profiles[:8]
    eligible=tuple(p.seed for p in profiles)
    # Enumerate maximal compatible sets. Larger agreeing clusters win only
    # when no incompatible cluster has comparable independent support.
    clusters=[]
    for size in range(len(profiles),min_seeds-1,-1):
        for ids in combinations(range(len(profiles)),size):
            if all(_similar(profiles[i],profiles[j]) for i,j in combinations(ids,2)) and not any(set(ids)<set(q) for q in clusters):
                clusters.append(ids)
    if not clusters:
        return SeedResult("insufficient-consensus",opening,start,end,tuple(heads),eligible,(),None,"no mutually compatible independent seed set")
    best=clusters[0]
    if capped or any(len(c)>=len(best)-1 and set(c)!=set(best) for c in clusters[1:]):
        return SeedResult("ambiguous-consensus",opening,start,end,tuple(heads),eligible,(),None,"competing compatible sets or bounded seed limit")
    chosen=[profiles[i] for i in best]
    # Choose medoid of observed profiles rather than averaging dissimilar
    # shapes. All supporting examples remain explicit. No synthetic pitch.
    def distance(a,b):
        return np.count_nonzero(a.positive^b.positive)/max(1,np.count_nonzero(a.positive|b.positive))
    medoid=min(chosen,key=lambda p:(sum(distance(p,q) for q in chosen),-p.seed.match_score,p.seed.x))
    return SeedResult("profile-candidate",opening,start,end,tuple(heads),eligible,tuple(p.seed for p in chosen),medoid,"distinct agreeing prefix glyphs; not verified notes")


@dataclass(frozen=True)
class ProgressiveSeed:
    initial: SeedResult
    final: SeedResult
    attempts: tuple[SeedResult,...]


def progressive_seed(image,staff,*,opening=None,max_extra_spaces=24.,step_spaces=12.):
    """Expand only an insufficient prefix, never resolve ambiguity by force.

    The first window remains the primary result when eligible. When extending,
    every new training pixel is excluded from subsequent evaluation. Expansion
    is bounded, and a competing consensus immediately stops further learning.
    """
    if max_extra_spaces<0 or step_spaces<=0:raise ValueError("invalid expansion")
    initial=automatic_seed(image,staff,opening=opening)
    attempts=[initial]
    if initial.end_x is None:return ProgressiveSeed(initial,initial,tuple(attempts))
    original=initial.end_x
    limit=min(staff.right+1,original+round(max_extra_spaces*staff.spacing))
    while attempts[-1].status=="insufficient-consensus" and attempts[-1].end_x<limit:
        nxt=min(limit,attempts[-1].end_x+max(1,round(step_spaces*staff.spacing)))
        attempts.append(automatic_seed(image,staff,opening=initial.opening,training_end_x=nxt))
    return ProgressiveSeed(initial,attempts[-1],tuple(attempts))


def detect_after_seed(image,staff,result,*,end_x=None):
    """Search only beyond the frozen training window, never self-train."""
    if result.profile is None or result.end_x is None:return []
    start=result.end_x
    end=staff.right+1 if end_x is None else end_x
    if start>=end:return []
    return adaptive_head_candidates(image,staff,result.profile,start_x=start,end_x=end)

@dataclass(frozen=True)
class SubsequentEvidence:
    status: str
    generic: tuple[Candidate,...]
    adaptive: tuple[Candidate,...]


def scan_after_seed(image,staff,result,*,end_x=None):
    """Generic search remains available; adaptation provides separate evidence.

    No clef means no justified search window. Otherwise the generic bank runs
    even when no automatic profile survives. Do not equate any single match
    or agreement between the detectors with symbolic confirmation.
    """
    if result.end_x is None:
        return SubsequentEvidence("unresolved-opening",(),())
    end=staff.right+1 if end_x is None else end_x
    if result.end_x>=end:
        return SubsequentEvidence("empty-search",(),())
    generic=tuple(bank_candidates(image,staff,result.end_x,end))
    adaptive=tuple(detect_after_seed(image,staff,result,end_x=end))
    return SubsequentEvidence("parallel-evidence" if result.profile is not None else "generic-only",
                              generic,adaptive)
