"""Conventional full beam groups, validated between independently found stems.

Support a continuous primary and secondary full links or short anchored hooks.
Cross-staff, grace, three-beam and overlapping voice groups remain unresolved.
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
    stem_counts: tuple[int,...] = ()
    # Each edge records secondary link, left/right hook, or none.
    secondary_edges: tuple[str,...] = ()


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
    return beam_group_from_stems(image,staff,tuple(z[0] for z in stem_sets))


def beam_group_from_stems(image,staff,stems):
    """Validate a proposed chain of specific independently found stems.

    Other heads in the same x-range do not belong to this chain simply
    because they are nearby. All beam bands still require original ink.
    """
    s=staff.spacing;ink=_ink(image);stems=tuple(stems)
    if not 2<=len(stems)<=12:return None
    if any(not 1.15*s<=b.x-a.x<=7*s for a,b in zip(stems,stems[1:])):return None
    direction=stems[0].direction
    if any(z.direction!=direction for z in stems):return None
    valid=np.ones(ink.shape[0],bool)
    for line in staff.lines_y:
        for y in range(max(0,round(line-.13*s)),min(len(valid),round(line+.13*s)+1)):
            if ink[y,staff.left:staff.right+1].mean()>=.65:valid[y]=False
    counts=[1]*len(stems);qualities=[];boxes=[];edges=[]
    for i,(a,b) in enumerate(zip(stems,stems[1:])):
        if abs(b.stem_tip-a.stem_tip)>.45*(b.stem_x-a.stem_x):return None
        xs=np.arange(a.stem_x,b.stem_x+1)
        if len(xs)<s:return None
        ys=np.linspace(a.stem_tip,b.stem_tip,len(xs))
        interior=(xs>a.stem_x+.25*s)&(xs<b.stem_x-.25*s)
        def hits(offset):
            centres=ys-direction*offset*s
            # A beam must have continuous, thick nonstaff ink, not a hairline.
            out=[]
            for x,y in zip(xs,centres):
                lo=max(0,round(y-.17*s));hi=min(len(valid),round(y+.17*s)+1)
                out.append(int((ink[lo:hi,x]&valid[lo:hi]).sum())>=max(2,round(.16*s)))
            return np.array(out,bool)
        def band(offset):
            h=hits(offset)[interior]
            return float(h.mean()) if len(h) else 0.
        def gap_hits(offset):
            # Test the actual central white stripe, not another broad
            # beam-sized sampling window. At low resolution a broad gap
            # probe can count one edge pixel from each distinct beam.
            out=[]
            for x,y in zip(xs,ys-direction*offset*s):
                lo=max(0,round(y-.08*s));hi=min(len(valid),round(y+.08*s)+1)
                out.append(bool((ink[lo:hi,x]&valid[lo:hi]).any()))
            return np.array(out,bool)
        primary=max(((band(o),o) for o in (.08,.16,.24)),key=lambda v:(v[0],-abs(v[1]-.16)))
        if primary[0]<.86:return None
        secondary=max(((band(o),o) for o in (.52,.64,.76,.88)),key=lambda v:(v[0],-abs(v[1]-.76)))
        third=max(band(o) for o in (1.05,1.20,1.35))
        if third>.35:return None
        segments=[(primary[1],0,len(xs))]
        quality=primary[0]
        if secondary[0]>=.86:
            gap=float(gap_hits((primary[1]+secondary[1])/2)[interior].mean())
            if gap>.35:return None
            counts[i]=counts[i+1]=2
            segments.append((secondary[1],0,len(xs)))
            quality=min(quality,secondary[0]);edges.append("link")
        else:
            # Partial second beam must extend from a stem. Ignore the thin
            # stem itself; require a contiguous thick stripe into the gap.
            candidates=[]
            for off in (.52,.64,.76,.88):
                h=hits(off)&interior
                pos=np.flatnonzero(h)
                if not len(pos):continue
                runs=np.split(pos,np.flatnonzero(np.diff(pos)>1)+1)
                selected=[];bad=False
                for run in runs:
                    if len(run)<max(2,round(.12*s)):continue
                    l=int(run[0]);r=int(run[-1])+1
                    left=l<=.45*s;right=len(xs)-r<=.45*s
                    if left==right or not .42*s<=len(run)<=1.65*s:
                        bad=True;break
                    g=gap_hits((primary[1]+off)/2)[l:r]
                    if g.mean()>.35:bad=True;break
                    selected.append(("left" if left else "right",0 if left else l,r if left else len(xs)))
                if not bad and selected and len({v[0] for v in selected})==len(selected):
                    explained=sum(r-l for _,l,r in selected)
                    candidates.append((explained,off,selected))
            if candidates:
                _,off,hooks=max(candidates,key=lambda v:v[0])
                for side,l,r in hooks:
                    counts[i if side=="left" else i+1]=2
                    segments.append((off,l,r))
                edges.append("+".join(v[0] for v in hooks))
            elif secondary[0]>.25:return None
            else:edges.append("none")
        qualities.append(quality)
        for offset,l,r in segments:
            for x,y in zip(xs[l:r],(ys-direction*offset*s)[l:r]):
                boxes.append((int(x),round(y-.25*s),int(x)+1,round(y+.25*s)+1))
    count=max(counts)
    score=min(qualities)
    obs=tuple(Observation(f"beam-head-{d.x}-{d.y}",d.x,
        (Hypothesis("note",Fraction(1,2**(n-1)),min(score,d.head_score),d.step),)) for d,n in zip(stems,counts))
    for d in stems:
        boxes.extend(((round(d.x-.8*s),round(d.y-.6*s),round(d.x+.8*s)+1,round(d.y+.6*s)+1),
                      (round(d.stem_x-.18*s),d.stem_span[0],round(d.stem_x+.18*s)+1,d.stem_span[1])))
    return BeamGroup(stems,count,tuple(qualities),obs,tuple(boxes),tuple(counts),tuple(edges))


def directed_beam_groups(image,staff,stems):
    """Search adjacent independently supported stems in each direction.

    A gap without beam evidence breaks the chain. Retain a chain only if
    its complete geometry can be validated; never jump across another
    candidate stem in the same direction. Returns groups and unresolved
    chains, in source coordinates.
    """
    groups=[];unresolved=[]
    for direction in (-1,1):
        ordered=sorted((d for d in stems if d.direction==direction),key=lambda d:(d.x,d.y))
        chain=[]
        def finish():
            if len(chain)<2:return
            g=beam_group_from_stems(image,staff,chain)
            if g is None:unresolved.append(tuple(chain))
            else:groups.append(g)
        for a,b in zip(ordered,ordered[1:]):
            if beam_group_from_stems(image,staff,(a,b)) is not None:
                if not chain:chain.append(a)
                chain.append(b)
            else:
                finish();chain=[]
        finish()
    return tuple(groups),tuple(unresolved)
