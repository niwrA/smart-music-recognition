"""Experimental explicit-header staff reading and grand-staff boundary evidence.

A shared x-coordinate is not an onset or voice assignment. Monophonic
candidates and independent chord/parallel recovery traces remain distinct.
Bounded cross-staff beam candidates are retained separately. Continuation requires an explicitly
established logical-staff scope.
"""
from dataclasses import dataclass
from fractions import Fraction
from .vision import _ink, _runs, barline_candidates, Staff
from .layout import analyze_page
from .pitch_context import HeaderContext, read_header_context
from .measure_reader import MeasureRead, read_measure
from .chords import ChordCandidate, chord_candidates
from .chord_measure import ChordMeasureRead, read_chord_measure
from .voice_assignment import VoiceAssignmentRead, read_parallel_measure
from .cross_staff import CrossStaffRead, read_cross_staff_measure
import numpy as np


@dataclass(frozen=True)
class Boundary:
    x: int
    left: int
    right: int
    status: str


@dataclass(frozen=True)
class StaffMeasure:
    interval: tuple[int,int]
    end_boundary: Boundary
    reading: MeasureRead | None
    chords: tuple[ChordCandidate,...] = ()
    chord_reading: ChordMeasureRead | None = None
    parallel_reading: VoiceAssignmentRead | None = None


@dataclass(frozen=True)
class StaffRead:
    status: str
    header: HeaderContext
    boundaries: tuple[Boundary,...]
    measures: tuple[StaffMeasure,...]
    unresolved_tail: tuple[int,int] | None


@dataclass(frozen=True)
class SharedBoundary:
    upper: int
    lower: int
    connector_coverage: float


@dataclass(frozen=True)
class CrossStaffMeasure:
    interval: tuple[int,int]
    reading: CrossStaffRead

@dataclass(frozen=True)
class GrandStaffRead:
    status: str
    upper: StaffRead
    lower: StaffRead
    shared_boundaries: tuple[SharedBoundary,...]
    unmatched_upper: tuple[int,...]
    unmatched_lower: tuple[int,...]
    cross_staff_readings: tuple[CrossStaffMeasure,...] = ()


def _boundaries(image,staff,start,corroborated=()):
    """Keep ambiguous continuation strokes visible rather than split on them."""
    ink=_ink(image);s=staff.spacing
    top,bottom=map(round,(staff.lines_y[0],staff.lines_y[-1]))
    data=barline_candidates(image,staff)
    groups=[]
    for x in data["raw_x"]:
        if groups and x-groups[-1][-1]<=.65*s:groups[-1].append(x)
        else:groups.append([x])
    out=[]
    for g in groups:
        x=round(sum(g)/len(g))
        if x<=start:continue
        # Expand around the full-height run to include its raster thickness.
        left,right=g[0],g[-1]+1
        while left>staff.left and ink[top:bottom+1,left-1].mean()>=.85:left-=1
        while right<=staff.right and ink[top:bottom+1,right].mean()>=.85:right+=1
        radius=max(1,round(.55*s))
        above=ink[max(staff.crop[1],top-radius):top,left:right]
        below=ink[bottom+1:min(staff.crop[3],bottom+1+radius),left:right]
        extended=any(p.shape[0]>=radius*.75 and p.mean(0).max()>=.8 for p in (above,below))
        status="ambiguous-continuation" if extended and x not in corroborated and x<staff.right-.55*s else "geometry-candidate"
        out.append(Boundary(x,left,right,status))
    return tuple(out)


def read_staff(image,staff:Staff,*,context=None,scope=None)->StaffRead:
    """Read explicit 4/4 or a scoped continuation, then barline intervals."""
    if context is not None:
        from .continuation import read_continuation_header
        header=read_continuation_header(image,staff,context,scope=scope)
    else:header=read_header_context(image,staff)
    return _read_staff(image,staff,header)


def read_staff_sequence(items,*,scope):
    """Read caller-established same logical staff in source order.

    Each item is (source_id, image, staff). A failed header clears the context;
    never transfer a guess through an unresolved system or to another part.
    """
    from .continuation import context_from_header
    if not scope:raise ValueError("explicit logical-staff scope required")
    context=None;out=[];seen=set()
    for source,image,staff in items:
        if not source or source in seen:raise ValueError("unique source identifiers required")
        seen.add(source)
        r=read_staff(image,staff,context=context,scope=scope)
        out.append(r)
        # An unresolved interval might contain an unrecognized context change.
        context=context_from_header(r.header,scope=scope,source=source) if r.status=="complete-staff-candidate" else None
    return tuple(out)


def _read_staff(image,staff,header,corroborated=()):
    if header.status not in ("candidate","continuation-candidate") or header.meter.kind!="meter-4/4":
        return StaffRead("unresolved-header",header,(),(),None)
    cap=Fraction(8);start=header.event_start
    bounds=_boundaries(image,staff,start,corroborated)
    measures=[];a=start
    barriers=[b for b in bounds if b.status=="geometry-candidate"]
    for b in barriers:
        z=b.left
        # An ambiguous stroke in this interval remains visible and blocks
        # clean staff status even if the monophonic decode happens to fit.
        reading=read_measure(image,staff,a,z,cap) if z-a>=2*staff.spacing else None
        # A failed monophonic interpretation is a useful trigger for
        # shared-stem evidence. Preserve it without pretending its pitches
        # are successive events or claiming a polyphonic decode.
        chords=chord_candidates(image,staff,a,z) if reading is not None and reading.status!="complete-candidate" else ()
        chord_reading=read_chord_measure(image,staff,a,z,cap,reading,chords) if chords else None
        parallel=None
        if reading is not None and reading.status!="complete-candidate" and (chord_reading is None or chord_reading.status!="complete-candidate"):
            parallel=read_parallel_measure(image,staff,a,z,cap)
        measures.append(StaffMeasure((a,z),b,reading,chords,chord_reading,parallel))
        a=b.right
    tail=(a,staff.right+1) if not barriers or staff.right-barriers[-1].x>.55*staff.spacing else None
    status="complete-staff-candidate" if (measures and tail is None and
        all(b.status=="geometry-candidate" for b in bounds) and
        all(m.reading is not None and m.reading.status=="complete-candidate" for m in measures)) else "unresolved-staff"
    return StaffRead(status,header,bounds,tuple(measures),tail)


def read_grand_staff(image,upper:Staff,lower:Staff,*,upper_context=None,lower_context=None,
                     upper_scope=None,lower_scope=None)->GrandStaffRead:
    """Check a connected pair, optionally with separate scoped continuation contexts.

    Context supplied for one staff is never automatically applied to the other.
    The caller must establish each logical staff identity independently.
    """
    if upper.lines_y[-1]>=lower.lines_y[0]:raise ValueError("ordered distinct staves required")
    layout=analyze_page(image,staffs=(upper,lower))
    from .continuation import read_continuation_header
    uh=(read_continuation_header(image,upper,upper_context,scope=upper_scope)
        if upper_context is not None else read_header_context(image,upper))
    lh=(read_continuation_header(image,lower,lower_context,scope=lower_scope)
        if lower_context is not None else read_header_context(image,lower))
    ink=_ink(image);s=(upper.spacing+lower.spacing)/2
    ub=_boundaries(image,upper,uh.event_start) if uh.event_start is not None else ()
    lb=_boundaries(image,lower,lh.event_start) if lh.event_start is not None else ()
    shared=[];used=set();unmatched=[]
    y0=round(upper.lines_y[-1]);y1=round(lower.lines_y[0])+1
    for b in ub:
        matches=[(i,q) for i,q in enumerate(lb) if i not in used and abs(b.x-q.x)<=.55*s]
        if len(matches)!=1:unmatched.append(b.x);continue
        i,q=matches[0]
        lo=max(0,min(b.x,q.x)-max(1,round(.16*s)))
        hi=min(ink.shape[1],max(b.x,q.x)+max(1,round(.16*s))+1)
        coverage=float(ink[y0:y1,lo:hi].mean(0).max())
        shared.append(SharedBoundary(b.x,q.x,round(coverage,4)));used.add(i)
    missing=tuple(b.x for i,b in enumerate(lb) if i not in used)
    connected=layout.systems==((1,2),)
    # A connector extending through the gap supplies independent evidence
    # to distinguish an actual barline from a tall note stem.
    confirmed=[b for b in shared if connected and b.connector_coverage>=.84]
    u=_read_staff(image,upper,uh,tuple(b.upper for b in confirmed))
    l=_read_staff(image,lower,lh,tuple(b.lower for b in confirmed))
    headers_match=(u.header.key is not None and l.header.key is not None and
                   u.header.key.candidates[0].fifths==l.header.key.candidates[0].fifths)
    status=("paired-monophonic-candidate" if connected and headers_match and shared and
            not unmatched and not missing and all(b.connector_coverage>=.84 for b in shared) and
            u.status==l.status=="complete-staff-candidate" else "unresolved-grand-staff")
    cross=[]
    if connected and headers_match and u.header.meter is not None and l.header.meter is not None and u.header.meter.kind==l.header.meter.kind=="meter-4/4":
        for boundary in confirmed:
            us=[m for m in u.measures if m.end_boundary.x==boundary.upper]
            ls=[m for m in l.measures if m.end_boundary.x==boundary.lower]
            if len(us)!=1 or len(ls)!=1:continue
            um,lm=us[0],ls[0]
            if all(m.reading is not None and m.reading.status=="complete-candidate" for m in (um,lm)):continue
            if any(abs(a-b)>.55*s for a,b in zip(um.interval,lm.interval)):continue
            # Include both event starts; do not silently drop ink between
            # slightly displaced headers. Avoid cutting into either bar.
            a=min(um.interval[0],lm.interval[0]);z=min(um.interval[1],lm.interval[1])
            if not max(upper.left,lower.left)<=a<z<=min(upper.right,lower.right)+1:continue
            gap=ink[round(y0+.3*s):round(y1-.3*s),a:z]
            if not any(len(run)>=.8*s for row in gap for run in _runs(np.flatnonzero(row))):continue
            r=read_cross_staff_measure(image,upper,lower,a,z,Fraction(8))
            if r.groups:cross.append(CrossStaffMeasure((a,z),r))
    return GrandStaffRead(status,u,l,tuple(shared),tuple(unmatched),missing,tuple(cross))
