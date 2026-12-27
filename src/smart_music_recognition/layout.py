"""Conservative page/system grouping using explicit visual connector evidence.

This layer proposes document sections, never identifies instruments or assumes
that a contiguous run of pages is necessarily one complete score.
"""
from dataclasses import dataclass, asdict
from typing import Optional, Sequence
import numpy as np
from PIL import Image
from .vision import Staff, detect_staffs


@dataclass(frozen=True)
class StaffSpan:
    left: int
    right: int


@dataclass(frozen=True)
class BoundaryEvidence:
    upper_staff: int
    lower_staff: int
    best_x: Optional[int]
    connector_coverage: Optional[float]
    decision: str  # connected, separated, uncertain


@dataclass(frozen=True)
class PageLayout:
    page: int
    staff_spans: tuple[StaffSpan, ...]
    boundaries: tuple[BoundaryEvidence, ...]
    systems: tuple[tuple[int, ...], ...]
    signature: Optional[int]
    role: str  # single-staff, two-staff, multi-staff, ambiguous, empty


def staff_line_span(image: Image.Image, staff: Staff) -> StaffSpan:
    """Longest near-contiguous span shared by >=4 staff lines.

    Excludes disconnected glyphs/braces/labels from the start-coordinate
    estimate; small gaps are tolerated at a scale relative to staff spacing.
    """
    ink = np.asarray(image.convert("L")) < 170
    return _span(ink, staff)


def _span(ink, staff):
    lines = [round(y) for y in staff.lines_y]
    coverage = np.stack([ink[max(0,y-1):min(ink.shape[0],y+2)].any(0)
                         for y in lines]).sum(0)
    xs = np.flatnonzero(coverage >= 4)
    if not len(xs):
        return StaffSpan(staff.left, staff.right)
    gap = max(1, round(.35*staff.spacing))
    runs = [r for r in np.split(xs,np.flatnonzero(np.diff(xs)>gap+1)+1) if len(r)]
    main = max(runs,key=lambda r: (len(r),r[-1]-r[0]))
    return StaffSpan(int(main[0]),int(main[-1]))


def _boundary(ink, a, b, sa, sb, i):
    s = (a.spacing+b.spacing)/2
    y0 = round(a.lines_y[-1])
    y1 = round(b.lines_y[0])+1
    # Compare only the region in which both connected staff starts could lie.
    radius = max(2, round(.6*s))
    lo = max(0,max(sa.left,sb.left)-radius)
    hi = min(ink.shape[1],min(sa.left,sb.left)+radius+1)
    if hi <= lo or y1-y0 < max(3,round(.5*s)):
        return BoundaryEvidence(i,i+1,None,None,"uncertain")
    sample = ink[y0:y1,lo:hi]
    density = sample.mean(0)
    best = int(density.argmax())
    value = float(density[best])
    # Deliberately leave a broad uncertainty interval. These are geometric
    # thresholds, not calibrated posterior probabilities.
    decision = "connected" if value >= .84 else "separated" if value <= .25 else "uncertain"
    return BoundaryEvidence(i,i+1,lo+best,round(value,4),decision)


def analyze_page(image: Image.Image, page: int=1,
                 staffs: Optional[Sequence[Staff]]=None) -> PageLayout:
    """Group top-to-bottom staves at common left vertical connectors.

    Staff and system indices are 1-based within page. Uncertain boundaries
    are retained rather than silently promoted into an ensemble grouping.
    """
    staffs = list(detect_staffs(image) if staffs is None else staffs)
    ink = np.asarray(image.convert("L")) < 170
    if not staffs:
        return PageLayout(page,(),(),(),None,"empty")
    spans=tuple(_span(ink,staff) for staff in staffs)
    edges=tuple(_boundary(ink,a,b,spans[i-1],spans[i],i)
                for i,(a,b) in enumerate(zip(staffs,staffs[1:]),1))
    groups=[[1]]
    for edge in edges:
        if edge.decision=="connected":
            groups[-1].append(edge.lower_staff)
        else:
            groups.append([edge.lower_staff])
    systems=tuple(tuple(group) for group in groups)
    counts={len(group) for group in systems}
    if any(edge.decision=="uncertain" for edge in edges) or len(counts)!=1:
        return PageLayout(page,spans,edges,systems,None,"ambiguous")
    signature=counts.pop()
    role={1:"single-staff",2:"two-staff"}.get(signature,"multi-staff")
    return PageLayout(page,spans,edges,systems,signature,role)


def section_candidates(pages: Sequence[PageLayout]) -> list[dict]:
    """Group adjacent pages with matching observed system cardinality.

    Different instruments can share a signature; boundaries and labels are
    unknown without additional textual or score-identity evidence.
    An ambiguous/empty page always interrupts a candidate.
    """
    sections=[]
    previous=None
    for p in pages:
        if (previous is not None and p.signature is not None and
            previous["signature"]==p.signature and
            previous["last_page"]+1==p.page):
            previous["last_page"]=p.page
            previous["system_count"]+=len(p.systems)
        else:
            previous={"first_page":p.page,"last_page":p.page,
                      "signature":p.signature,"role":p.role,
                      "system_count":len(p.systems),
                      "status":"layout-candidate" if p.signature is not None else "unresolved"}
            sections.append(previous)
    return sections


def page_layout_record(layout: PageLayout) -> dict:
    """JSON-serializable evidence and proposals, not verified logical groups."""
    return asdict(layout)
