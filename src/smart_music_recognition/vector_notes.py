"""Experimental native-vector head placement and stem relations.

The caller supplies independently established staff geometry and page-scoped
shape matches. Staff steps are not pitches until a clef is established.
No accidental, duration, beam or voice interpretation is performed.
"""
from dataclasses import dataclass, replace
from math import isfinite
from typing import Mapping, Sequence
from .pitch_context import Pitch, staff_pitch
from .vector_evidence import Rule, VectorStaff, BarBoundary
from .vector_shapes import VectorShapeMatch
from .glyph_evidence import GlyphMatch

HEADS = frozenset(("notehead.filled", "notehead.open", "notehead.whole"))


@dataclass(frozen=True)
class StemEvidence:
    direction: str
    rule: Rule
    anchor_heads: tuple[int, ...] = ()  # empty for direct side evidence


@dataclass(frozen=True)
class PositionEvidence:
    staff: int  # zero-based index into supplied staves
    step: int   # half staff spaces down from top line
    residual: float  # in staff spaces
    ledgers: tuple[Rule, ...]
    pitch: Pitch | None  # optional, alteration still unknown
    measure: int | None  # zero-based interval of explicitly supplied boundaries
    stems: tuple[StemEvidence, ...]


@dataclass(frozen=True)
class PlacedHead:
    match: VectorShapeMatch | GlyphMatch
    positions: tuple[PositionEvidence, ...]

    @property
    def position(self):
        return self.positions[0] if len(self.positions) == 1 else None


@dataclass(frozen=True)
class SharedStem:
    staff: int
    stem: StemEvidence
    heads: tuple[int, ...]  # native paint operation IDs


def _ledger_evidence(rules, staff, x, step, wide_sources=()):
    s = staff.spacing
    required = (range(-2, step-1, -2) if step < -1 else
                range(10, step+1, 2) if step > 9 else ())
    evidence = []
    for k in required:
        y = staff.top+k*s/2
        eligible = [r for r in rules if
                    .6*s <= r.x1-r.x0 and (r.x1-r.x0 <= 3.4*s or r.source in wide_sources)
                    and r.y1-r.y0 <= .3*s and r.thickness <= .3*s
                    and abs((r.y0+r.y1)/2-y) <= .13*s
                    and r.x0-.08*s <= x <= r.x1+.08*s]
        # Coincident alternatives are retained, but genuinely distinct
        # horizontal strokes cannot be silently selected.
        if not eligible:
            return None
        evidence.extend(eligible)
    return tuple(evidence)


def _wide_whole_ledger_support(matches,rules,staves,boundaries,*,max_ledger_steps,max_residual):
    """Support extended ledger strokes only by adjacent displaced whole heads.

    Both head envelopes and their full staff-lattice relationships must
    explain the wide stroke; neither a random horizontal line nor a single
    head can authorize an enlarged ledger tolerance. This supplies ledger
    evidence, not chord grouping, voice assignment or accidental semantics.
    """
    whole=[m for m in matches if m.status=="preferred" and m.preferred=="notehead.whole" and m.box]
    out={}
    for i,sf in enumerate(staves):
        u=sf.spacing
        # The physical first/last measure fence must be independently known.
        bounds=boundaries.get(i)
        if bounds is None:continue
        heads=[]
        for m in whole:
            l,t,r,b=m.box;x=(l+r)/2;y=(t+b)/2
            q=2*(y-sf.top)/u;k=round(q)
            if (not sf.left<=x<=sf.right or not -max_ledger_steps<=k<=8+max_ledger_steps
                    or abs(q-k)/2>max_residual or not 1.2*u<=r-l<=2.4*u
                    or not .65*u<=b-t<=1.5*u):continue
            required=tuple(range(-2,k-1,-2) if k<-1 else range(10,k+1,2) if k>9 else ())
            measure=_measure_index(m.box,bounds,u)
            if required and measure is not None:heads.append((m,k,required,measure))
        for rule in rules:
            if not (3.4*u<rule.x1-rule.x0<=5.2*u and rule.y1-rule.y0<=.3*u
                    and rule.thickness<=.3*u):continue
            y=(rule.y0+rule.y1)/2;q=2*(y-sf.top)/u;k=round(q)
            if abs(q-k)/2>.13:continue
            local=[h for h in heads if k in h[2] and
                   rule.x0-.08*u<=(h[0].box[0]+h[0].box[2])/2<=rule.x1+.08*u]
            # Require exactly two physical wide-head candidates, adjacent
            # diatonic positions and near-touching displaced envelopes.
            if len(local)!=2:continue
            a,b=sorted(local,key=lambda h:h[0].box[0])
            A,B=a[0].box,b[0].box
            if (a[3]!=b[3] or abs(a[1]-b[1])!=1 or
                    not -.25*u<=B[0]-A[2]<=.3*u or
                    not .8*u<=((B[0]+B[2])-(A[0]+A[2]))/2<=2.2*u or
                    not .1*u<=A[0]-rule.x0<=.7*u or
                    not .1*u<=rule.x1-B[2]<=.7*u):continue
            for h in (a,b):out.setdefault((i,h[0].operation_id),set()).add(rule.source)
    return out


def _measure_index(box, boundaries, spacing):
    if boundaries is None:
        return None
    # Keep boundary-adjacent or spanning shapes unresolved.
    x0, _, x1, _ = box
    choices = [i for i, (a, b) in enumerate(zip(boundaries, boundaries[1:]))
               if a.x+.06*spacing < x0 and x1 < b.x-.06*spacing]
    return choices[0] if len(choices) == 1 else None


def _stems(match, staff, rules, bar_sources):
    if match.preferred == "notehead.whole":
        return ()
    s = staff.spacing
    x0,y0,x1,y1 = match.box
    cy=(y0+y1)/2
    found = []
    for r in rules:
        if r.source in bar_sources:
            continue
        if not (r.x1-r.x0 <= .24*s and r.thickness <= .24*s
                and 1.2*s <= r.y1-r.y0 <= 10*s):
            continue
        # A native stem may terminate slightly above/below the centre
        # of its head, or run through other heads of a chord.
        if not r.y0-.23*s <= cy <= r.y1+.23*s:
            continue
        x=(r.x0+r.x1)/2
        # A full-height rule with staff-aligned endpoints is a potential
        # barline even when no independently established boundaries exist.
        if abs(r.y0-staff.top)<=.12*s and abs(r.y1-staff.bottom)<=.12*s:
            continue
        if abs(x-x1)<=.23*s and cy-r.y0>=1.15*s:
            found.append(StemEvidence("up",r))
        if abs(x-x0)<=.23*s and r.y1-cy>=1.15*s:
            found.append(StemEvidence("down",r))
    return tuple(sorted(found,key=lambda v:(v.direction,v.rule.source)))


def place_vector_heads(matches: Sequence[VectorShapeMatch | GlyphMatch], rules: Sequence[Rule],
                       staves: Sequence[VectorStaff], *, page: int,
                       clefs: Mapping[int,str] | None = None,
                       boundaries: Mapping[int,Sequence[BarBoundary]] | None = None,
                       max_ledger_steps: int = 12,
                       max_residual: float = .15):
    """Join matches to independent staff lattices, ledger rules and stems.

    Retain all supported staff assignments, never resolve by nearest staff.
    No unreviewed shapes are promoted into heads. Boundary mapping, if
    provided for a staff, must be independently established; a missing
    measure index is not evidence that the head falls outside the score.
    """
    if page<1 or max_ledger_steps<1 or not 0<max_residual<.25:
        raise ValueError("invalid page or lattice tolerance")
    clefs = {} if clefs is None else clefs
    boundaries = {} if boundaries is None else boundaries
    if any(i<0 or i>=len(staves) for i in (*clefs,*boundaries)):
        raise ValueError("staff index outside supplied geometry")
    if any(not isfinite(s.spacing) or s.spacing<=0 for s in staves):
        raise ValueError("invalid staff spacing")
    for bs in boundaries.values():
        if any(not isfinite(b.x) for b in bs) or any(b.x<=a.x for a,b in zip(bs,bs[1:])):
            raise ValueError("boundaries must be in strictly increasing order")
    # Source ordinals belong to different namespaces. Keep the two
    # channels separate until a physical-symbol fusion layer exists.
    if len({isinstance(m,GlyphMatch) for m in matches})>1:
        raise ValueError("paint and glyph source ordinals cannot be mixed")
    if any(m.page!=page for m in matches) or len({m.operation_id for m in matches})!=len(matches):
        raise ValueError("matches must refer to distinct operations on one page")
    if len({r.source for r in rules})!=len(rules):
        raise ValueError("rules must have unique source IDs")
    # Index the independent horizontal/vertical candidates once. Full-span
    # staff lines are not ledger lines and broad marks are not stems.
    max_spacing=max((s.spacing for s in staves),default=1)
    min_spacing=min((s.spacing for s in staves),default=1)
    horizontal=[r for r in rules if .6*min_spacing<=r.x1-r.x0<=5.2*max_spacing and r.y1-r.y0<=.3*max_spacing]
    vertical=[r for r in rules if r.x1-r.x0<=.24*max_spacing and 1.2*min_spacing<=r.y1-r.y0<=10*max_spacing]
    bar_sources={r.source for bs in boundaries.values() for b in bs for r in b.rules}
    local_vertical=[tuple(r for r in vertical if not any(
        j!=i and other.left<=((r.x0+r.x1)/2)<=other.right
        and r.y0<=other.bottom+.1*other.spacing
        and r.y1>=other.top-.1*other.spacing
        for j,other in enumerate(staves))) for i in range(len(staves))]
    wide=_wide_whole_ledger_support(matches,horizontal,staves,boundaries,
                                    max_ledger_steps=max_ledger_steps,max_residual=max_residual)
    result=[]
    for m in matches:
        if m.status!="preferred" or m.preferred not in HEADS:
            continue
        if m.box is None:
            continue  # glyph identity alone is not geometric placement
        x0,y0,x1,y1=m.box
        if not all(isfinite(q) for q in m.box) or x0>=x1 or y0>=y1:
            raise ValueError("invalid head bounds")
        x,y=(x0+x1)/2,(y0+y1)/2
        positions=[]
        for i,sf in enumerate(staves):
            s=sf.spacing
            if not sf.left<=x<=sf.right:
                continue
            fractional=2*(y-sf.top)/s
            step=round(fractional)
            residual=abs(fractional-step)/2
            if not -max_ledger_steps<=step<=8+max_ledger_steps or residual>max_residual:
                continue
            ledger=_ledger_evidence(horizontal,sf,x,step,wide.get((i,m.operation_id),()))
            if ledger is None:
                continue
            measure=_measure_index(m.box,boundaries.get(i),s)
            # Cross-staff rules are kept out of this same-staff channel.
            stems=_stems(m,sf,local_vertical[i],bar_sources)
            # If boundaries were supplied, a stem at a boundary cannot
            # produce a confirmed geometric attachment for that interval.
            if i in boundaries and measure is None:
                stems=()
            pitch=staff_pitch(clefs[i],step) if i in clefs else None
            positions.append(PositionEvidence(i,step,residual,ledger,pitch,measure,stems))
        result.append(PlacedHead(m,tuple(positions)))
    # Long rules need independent support at their head-side terminal
    # (otherwise a long bar/stroke could merely pass a head). A different
    # chord head may be the terminal anchor. Do not select ambiguous staff
    # assignments, competing stems or cross-measure anchor relationships.
    terminal=set()
    for h in result:
        p=h.position
        if p is None or len(p.stems)!=1:
            continue
        rel=p.stems[0];r=rel.rule;s=staves[p.staff].spacing
        cy=(h.match.box[1]+h.match.box[3])/2
        if abs(cy-(r.y1 if rel.direction=="up" else r.y0))<=.27*s:
            terminal.add((p.staff,p.measure,rel.direction,r.source))
    established=tuple(replace(h,positions=tuple(replace(p,stems=tuple(
        rel for rel in p.stems if rel.rule.y1-rel.rule.y0<=5.5*staves[p.staff].spacing
        or (p.staff,p.measure,rel.direction,rel.rule.source) in terminal
    )) for p in h.positions)) for h in result)
    # A displaced second may be printed on the opposite side of the
    # already independently supported stem. Require a neighboring same-
    # family head at an adjacent step and the actual touching rule.
    anchors=[(h,h.position,h.position.stems[0]) for h in established
             if h.position is not None and len(h.position.stems)==1]
    refined=[]
    for h in established:
        p=h.position
        if p is None or p.stems or h.match.preferred=="notehead.whole":
            refined.append(h);continue
        s=staves[p.staff].spacing
        x0,y0,x1,y1=h.match.box;cy=(y0+y1)/2
        possibilities={}
        for ah,ap,rel in anchors:
            if (ap.staff,ap.measure,ah.match.preferred)!=(p.staff,p.measure,h.match.preferred):
                continue
            if abs(ap.step-p.step)!=1:
                continue
            if p.staff in boundaries and p.measure is None:
                continue
            r=rel.rule;x=(r.x0+r.x1)/2
            # Opposite edge only; no speculative extension of the rule.
            edge=x0 if rel.direction=="up" else x1
            if abs(x-edge)>.23*s or not r.y0-.23*s<=cy<=r.y1+.23*s:
                continue
            if abs((ah.match.box[0]+ah.match.box[2])/2-(x0+x1)/2)<.55*s:
                continue
            key=(rel.direction,r.source)
            if key not in possibilities:possibilities[key]=(r,[])
            possibilities[key][1].append(ah.match.operation_id)
        alternatives=tuple(StemEvidence(direction,r,tuple(sorted(ids)))
            for (direction,_),(r,ids) in sorted(possibilities.items()))
        refined.append(replace(h,positions=(replace(p,stems=alternatives),)))
    return tuple(refined)


def shared_stems(heads: Sequence[PlacedHead]):
    """Group only unique same-staff, same-direction supported stem relations.

    A physical rule claimed across staffs or by ambiguous head placements is
    not promoted into a same-staff chord. Unattached heads remain available.
    """
    possible={}
    for head in heads:
        for pos in head.positions:
            for rel in pos.stems:
                possible.setdefault(rel.rule.source,[]).append((head,pos,rel))
    groups=[]
    for items in possible.values():
        if any(h.position is None or len(p.stems)!=1 for h,p,_ in items):
            continue
        if len({(p.staff,r.direction,p.measure) for _,p,r in items})!=1:
            continue
        if len({p.step for _,p,_ in items})!=len(items):
            continue
        if len(items)<2:
            continue
        _,p,r=min(items,key=lambda q:bool(q[2].anchor_heads))
        groups.append(SharedStem(p.staff,r,tuple(h.match.operation_id for h,_,_ in sorted(items,key=lambda q:q[1].step))))
    return tuple(sorted(groups,key=lambda g:(g.staff,g.stem.rule.source)))
