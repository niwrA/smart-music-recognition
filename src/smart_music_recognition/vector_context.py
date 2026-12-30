"""Reviewed native clef geometry and scoped diatonic pitch candidates."""
from dataclasses import dataclass, replace
from math import isfinite
from .pitch_context import staff_pitch
from .vector_shapes import ReviewedPath, VectorShapeMatch
from .vector_evidence import VectorStaff

CLEF_SYMBOL={"treble-clef":"clef.g","bass-clef":"clef.f",
             "alto-clef":"clef.c","tenor-clef":"clef.c"}

@dataclass(frozen=True)
class ClefReference:
    reviewed: ReviewedPath
    clef: str
    vertical_offset: float  # centre in staff spaces down from top line

    def __post_init__(self):
        if (CLEF_SYMBOL.get(self.clef)!=self.reviewed.symbol
                or not isfinite(self.vertical_offset)):
            raise ValueError("reviewed clef identity and placement required")

    @classmethod
    def from_staff(cls,reviewed,clef,staff):
        if abs(reviewed.spacing-staff.spacing)>.05*staff.spacing:
            raise ValueError("reviewed spacing must match the staff")
        _,y,_,b=reviewed.path.box
        return cls(reviewed,clef,((y+b)/2-staff.top)/staff.spacing)

@dataclass(frozen=True)
class ClefCandidate:
    staff: int
    clef: str
    match: VectorShapeMatch
    residual: float
    reference_page: int
    reference_operation: int

@dataclass(frozen=True)
class ClefContext:
    staff: int
    opening: tuple[ClefCandidate,...]
    changes: tuple[ClefCandidate,...]
    # Other recognized clef shapes in the staff's vertical band, even
    # if their placement cannot establish a supported clef.
    barriers: tuple[VectorShapeMatch,...]

    @property
    def preferred(self):
        return self.opening[0] if len(self.opening)==1 else None


def locate_vector_clefs(matches,staves,references,*,page):
    """Match reviewed shape preferences with independently reviewed line position.

    Do not infer the meaning of C-clefs from their outline alone. An ambiguous
    opening abstains; later detected clef shapes stop opening-context
    propagation, even if a change cannot be classified. Unsupported/unseen
    clefs remain a limitation, not proof that no change occurs.
    """
    refs=tuple(references)
    if any(r.reviewed.path.page>=page for r in refs):
        raise ValueError("clef references must predate transfer page")
    matches=tuple(matches)
    if any(m.page!=page for m in matches) or len({m.operation_id for m in matches})!=len(matches):
        raise ValueError("distinct matches in one page required")
    result=[]
    clef_symbols=set(CLEF_SYMBOL.values())
    for i,sf in enumerate(staves):
        s=sf.spacing
        if not isfinite(s) or s<=0:raise ValueError("positive staff spacing required")
        opens=[];changes=[];barriers=[]
        for m in matches:
            possible={a[0] for a in m.alternatives}&clef_symbols
            if m.preferred in clef_symbols:possible.add(m.preferred)
            if not possible:continue
            x,y,a,b=m.box;offset=((y+b)/2-sf.top)/s
            if not sf.left-.3*s<=x<sf.right or not -.4<=offset<=4.4:
                continue
            opening=x<=sf.left+3*s
            # A second opening-shaped glyph or unclassified placement
            # is a barrier, not permission to propagate the first.
            if m.status!="preferred":
                barriers.append(m); continue
            candidate_by_clef={}
            for r in refs:
                if r.reviewed.symbol!=m.preferred:continue
                # Require the matching template itself to be among the
                # independently reviewed source candidates.
                if not any((sym,p,k)==(r.reviewed.symbol,r.reviewed.path.page,r.reviewed.path.operation_id)
                           for sym,_,p,k in m.alternatives):continue
                delta=abs(offset-r.vertical_offset)
                if delta>.22:continue
                c=ClefCandidate(i,r.clef,m,delta,r.reviewed.path.page,r.reviewed.path.operation_id)
                if r.clef not in candidate_by_clef or delta<candidate_by_clef[r.clef].residual:
                    candidate_by_clef[r.clef]=c
            cs=list(candidate_by_clef.values())
            if not cs:barriers.append(m)
            elif opening:opens.extend(cs)
            else:changes.extend(cs);barriers.append(m)
        # Any unresolved opening-region clef blocks the opening preference.
        if any(m.box[0]<=sf.left+3*s for m in barriers):opens=[]
        result.append(ClefContext(i,tuple(opens),tuple(changes),tuple(barriers)))
    return tuple(result)


def apply_opening_pitch_context(heads,contexts):
    """Annotate candidate diatonic pitches; alterations are intentionally unknown.

    Do not cross a detected change/barrier. Existing caller-pinned pitch
    evidence is preserved, rather than overwritten by this candidate channel.
    """
    by_staff={c.staff:c for c in contexts}
    def update(h,p):
        c=by_staff.get(p.staff)
        if p.pitch is not None or c is None or c.preferred is None:return p
        x=h.match.box[0]
        if x<=c.preferred.match.box[2]:return p
        if any(b.box[0]<=x for b in c.barriers):return p
        return replace(p,pitch=staff_pitch(c.preferred.clef,p.step))
    return tuple(replace(h,positions=tuple(update(h,p) for p in h.positions)) for h in heads)
