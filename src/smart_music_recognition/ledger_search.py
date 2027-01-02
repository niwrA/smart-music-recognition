"""Bounded recovery of noteheads outside a staff's ordinary crop.

Search an expanded staff-specific lattice only over a requested region.
Required ledger-line sequences provide independent geometric ownership
evidence. Overlapping staff interpretations remain alternatives.
"""
from dataclasses import dataclass,replace
import numpy as np
from .head_family import FamilyMatch,search_family
from .vision import _ink, Staff

@dataclass(frozen=True)
class LedgerLine:
    step: int
    y: int
    coverage: float
    left_extension: float
    right_extension: float

@dataclass(frozen=True)
class LedgerMatch:
    staff_index: int
    match: FamilyMatch
    lines: tuple[LedgerLine,...]

@dataclass(frozen=True)
class LedgerOwnership:
    alternatives: tuple[LedgerMatch,...]
    status: str

def expected_ledger_steps(step):
    if step<=-2:return tuple(range(-2,step-1,-2))
    if step>=10:return tuple(range(10,step+1,2))
    return ()

def ledger_line_evidence(ink,staff,match):
    """Require a compact horizontal line at each intervening ledger level.
    For the notehead level, require lateral extension beyond the center.
    A stem or a solid blob alone is not ledger-line evidence.
    """
    s=staff.spacing;c=match.candidate
    levels=expected_ledger_steps(c.staff_step_from_top)
    result=[]
    for step in levels:
        y=round(staff.lines_y[0]+step*s/2)
        r=max(1,round(.09*s))
        half=max(2,round(1.05*s))
        lo=max(0,c.x-half);hi=min(ink.shape[1],c.x+half+1)
        if y-r<0 or y+r>=ink.shape[0] or hi-lo<1.6*s:return ()
        patch=ink[y-r:y+r+1,lo:hi]
        # Select a single near-horizontal row to avoid counting slanted ink.
        row=patch[np.argmax(patch.sum(1))]
        idx=np.flatnonzero(row)
        if not len(idx):return ()
        # Both left and right regions support the ledger, not just a stem.
        wing=max(1,round(.70*s))
        central=max(1,round(.38*s))
        a=row[max(0,c.x-wing-lo):max(0,c.x-central-lo)]
        b=row[min(len(row),c.x+central-lo):min(len(row),c.x+wing-lo+1)]
        mid=row[max(0,c.x-wing-lo):min(len(row),c.x+wing-lo+1)]
        left=float(a.mean()) if len(a) else 0.;right=float(b.mean()) if len(b) else 0.
        cover=float(mid.mean()) if len(mid) else 0.
        # Ledger spans sometimes have a white hollow center; wings can
        # independently establish the line on both sides.
        if left<.60 or right<.60 or (step!=c.staff_step_from_top and cover<.75):return ()
        result.append(LedgerLine(step,y,round(cover,3),round(left,3),round(right,3)))
    return tuple(result)

def expanded_staff(image,staff,above=None,below=None):
    """The gap can be shared by two competing staff hypotheses; never enter
    the neighboring staff's actual five-line body."""
    s=staff.spacing
    top=round(staff.lines_y[0]-8*s)
    bottom=round(staff.lines_y[-1]+8*s)+1
    if above is not None:top=max(top,round(above.lines_y[-1]+.55*min(s,above.spacing)))
    if below is not None:bottom=min(bottom,round(below.lines_y[0]-.55*min(s,below.spacing)))
    return replace(staff,crop=(staff.crop[0],max(0,top),staff.crop[2],min(image.height,bottom)))

def search_ledger_extension(image,staff,profile,*,context,staff_index,start_x,end_x,
                            above=None,below=None,max_steps=12):
    """Recovery candidates for exterior ledger positions, not all noteheads.
    Only requested x interval, explicit nearby staff geometry, bounded range.
    """
    if not 6<=max_steps<=14 or staff_index<1:raise ValueError("invalid bounded ledger search")
    ext=expanded_staff(image,staff,above,below)
    steps=tuple(range(-max_steps,-1))+tuple(range(10,9+max_steps))
    found=search_family(image,ext,profile,context=context,start_x=start_x,end_x=end_x,staff_steps=steps)
    ink=_ink(image)
    result=[]
    for q in found:
        c=q.candidate
        # An exterior note in the original pitch lattice and crop is not
        # necessarily an extension, but can participate in ownership review.
        lines=ledger_line_evidence(ink,staff,q)
        if lines:result.append(LedgerMatch(staff_index,q,lines))
    return tuple(result)

def resolve_ledger_ownership(matches,staffs):
    """Group overlapping physical matches; preserve competing assignments.
    Does not treat absence of a competing search as confirmation."""
    groups=[]
    for q in sorted(matches,key=lambda q:(q.match.candidate.x,q.match.candidate.y,q.staff_index)):
        c=q.match.candidate;s=staffs[q.staff_index-1].spacing
        fitting=[]
        for i,g in enumerate(groups):
            if all(abs(c.x-r.match.candidate.x)<.55*min(s,staffs[r.staff_index-1].spacing)
                   and abs(c.y-r.match.candidate.y)<.35*min(s,staffs[r.staff_index-1].spacing) for r in g):fitting.append(i)
        if len(fitting)==1:groups[fitting[0]].append(q)
        else:groups.append([q])
    out=[]
    for g in groups:
        unique={}
        for q in g:
            key=(q.staff_index,q.match.candidate.staff_step_from_top)
            if key not in unique or q.match.candidate.match_score>unique[key].match.candidate.match_score:unique[key]=q
        alts=tuple(unique.values())
        out.append(LedgerOwnership(alts,"competing-staves" if len({q.staff_index for q in alts})>1 else
                                  "competing-steps" if len(alts)>1 else "single-supported-hypothesis"))
    return tuple(out)
