"""Scoped native rest event evidence, separate from notehead placement."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from .glyph_evidence import GlyphMatch
from .native_events import NativeEvent, WrittenRhythm

REST_BASE={"rest.half":Fraction(2),"rest.quarter":Fraction(1),
           "rest.eighth":Fraction(1,2),"rest.sixteenth":Fraction(1,4),
           "rest.thirty_second":Fraction(1,8)}
RESTS=frozenset(REST_BASE)|{"rest.whole","rest.multimeasure"}

@dataclass(frozen=True)
class RestInterval:
    left: float
    right: float
    measure: int
    reference: str
    def __post_init__(self):
        if not (isfinite(self.left) and isfinite(self.right) and self.left<self.right
                and isinstance(self.measure,int) and self.measure>=0 and self.reference.strip()):
            raise ValueError("confirmed event body, measure and reference required")

@dataclass(frozen=True)
class RestPlacement:
    mark: GlyphMatch
    candidates: tuple[tuple[int,int,str],...]  # staff, measure, interval provenance
    event: NativeEvent|None
    reason: str|None

@dataclass(frozen=True)
class NativeRestRead:
    page: int
    placements: tuple[RestPlacement,...]
    @property
    def events(self):return tuple(p.event for p in self.placements if p.event is not None)
    @property
    def unresolved(self):return tuple(p.mark.operation_id for p in self.placements if p.event is None)


def read_native_rests(matches,staves,intervals,*,page):
    """Place independently recognized ordinary rests in confirmed body intervals.

    No rest is invented to fill a gap. Whole and multimeasure rests retain
    unresolved semantics (a whole-rest glyph can denote an entire measure).
    Missing dots retain two possibilities, not a confirmed undotted duration.
    """
    matches=tuple(matches)
    if (page<1 or any(not isinstance(m,GlyphMatch) or m.page!=page for m in matches)
            or len({m.operation_id for m in matches})!=len(matches)
            or len({m.occurrence.key.document for m in matches})>1
            or any(i<0 or i>=len(staves) for i in intervals)):
        raise ValueError("same-page native glyphs and valid staff scope required")
    for i,rs in intervals.items():
        if (len({r.measure for r in rs})!=len(rs)
                or any(b.left<a.right or b.measure<=a.measure for a,b in zip(rs,rs[1:]))
                or any(r.left<staves[i].left or r.right>staves[i].right for r in rs)):
            raise ValueError("ordered, distinct body intervals within staff required")
    result=[]
    for m in matches:
        possible={label for label,*_ in m.alternatives}&RESTS
        if m.preferred in RESTS:possible.add(m.preferred)
        if not possible:continue
        candidates=[]
        if m.box is not None:
            l,t,r,b=m.box;cy=(t+b)/2
            for i,rs in intervals.items():
                sf=staves[i];s=sf.spacing
                if not isfinite(s) or s<=0:raise ValueError("positive staff spacing required")
                # Do not assign by nearest staff; displaced voice rests can
                # lie above or below the staff and may be ambiguous.
                if not sf.top-1.5*s<=cy<=sf.bottom+1.5*s:continue
                for iv in rs:
                    if iv.left<=l<r<=iv.right:candidates.append((i,iv.measure,iv.reference))
        event=None
        if m.status!="preferred" or m.preferred not in RESTS:reason="unresolved-rest-identity"
        elif len(candidates)!=1:reason="unresolved-rest-placement"
        elif m.preferred not in REST_BASE:reason="unresolved-whole-or-multimeasure-rest"
        else:
            i,measure,reference=candidates[0]
            rhythm=WrittenRhythm((REST_BASE[m.preferred],),(0,1),"rest-glyph",(),(),(),(),())
            event=NativeEvent(page,i,measure,m.box[0],(),None,None,rhythm,
                              m.operation_id,m.preferred,reference)
            reason=None
        result.append(RestPlacement(m,tuple(candidates),event,reason))
    return NativeRestRead(page,tuple(result))


def resolve_whole_measure_rest(placement,capacity,*,scope_reference):
    """Interpret one reviewed whole-rest glyph as the sole full-measure event.

    The caller must independently verify complete measure coverage and that
    this is the only rhythmic event. The glyph alone does not establish a
    four-quarter duration, nor a multimeasure count.
    """
    cap=Fraction(capacity);m=placement.mark
    if (cap<=0 or not scope_reference.strip() or m.status!="preferred"
            or m.preferred!="rest.whole" or m.box is None
            or len(placement.candidates)!=1 or placement.event is not None
            or placement.reason!="unresolved-whole-or-multimeasure-rest"):
        raise ValueError("unique placed whole rest and reviewed full-measure scope required")
    i,measure,reference=placement.candidates[0]
    rhythm=WrittenRhythm((cap,),(0,),"whole-measure-rest",(),(),(),(),(),
                         coverage_references=(scope_reference,))
    return NativeEvent(m.page,i,measure,m.box[0],(),None,None,rhythm,
                       m.operation_id,m.preferred,reference)
