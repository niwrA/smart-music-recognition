"""Conservative source-level attachment of articulations and fermatas.

Identities must be positively supported. Location and scale are separate
evidence. Search all event groups, including neighboring parts; ambiguity
never becomes an accepted mark by nearest-neighbor selection.
"""
from dataclasses import dataclass, replace
from math import isfinite
from statistics import median
from .glyph_evidence import GlyphMatch

ARTICULATIONS=frozenset(('articulation.accent','articulation.staccato','articulation.tenuto','ornament.fermata'))

@dataclass(frozen=True)
class ArticulationAnchor:
    page: int
    staff: int
    measure: int
    head_ids: tuple[int,...]
    box: tuple[float,float,float,float]
    centre_x: float
    stem_tip: tuple[float,float]|None
    direction: str|None
    kind: str = "ordinary"

@dataclass(frozen=True)
class ArticulationAttachment:
    page: int
    operation_id: int
    staff: int
    measure: int
    head_ids: tuple[int,...]
    symbol: str
    side: str
    anchor: str
    dx: float
    gap: float

@dataclass(frozen=True)
class ArticulationRead:
    mark: GlyphMatch
    candidates: tuple[ArticulationAttachment,...]
    conflict: str|None=None
    @property
    def preferred(self):
        return self.candidates[0] if self.mark.status=='preferred' and len(self.candidates)==1 and self.conflict is None else None


def articulation_anchors(events,heads,whole_stacks,*,page):
    """Reuse independently placed stem groups and whole-stack proposals.

    A rhythm conflict does not erase positive geometry, but any incomplete
    group/placement is excluded. No group implies a voice allocation.
    """
    heads=tuple(heads);events=tuple(events);whole_stacks=tuple(whole_stacks)
    if any(h.match.page!=page for h in heads) or len({h.match.operation_id for h in heads})!=len(heads):
        raise ValueError('distinct same-page heads required')
    hby={h.match.operation_id:h for h in heads};out=[];used=set()
    for st in whole_stacks:
        if st.page!=page or not st.head_ids or set(st.head_ids)&used or not set(st.head_ids)<=set(hby):
            raise ValueError('distinct whole-stack source groups required')
        used.update(st.head_ids)
        x,y,a,b=st.box
        out.append(ArticulationAnchor(page,st.staff,st.measure,st.head_ids,st.box,(x+a)/2,None,None))
    for e in events:
        if e.page!=page:raise ValueError('same-page events required')
        ids=e.head_ids
        if not ids or e.measure is None or set(ids)&used:continue
        if not set(ids)<=set(hby):raise ValueError('event head absent from source')
        hs=[hby[i] for i in ids]
        if any(h.position is None or h.match.box is None or h.match.status!='preferred'
               or (h.position.staff,h.position.measure)!=(e.staff,e.measure) for h in hs):continue
        boxes=[h.match.box for h in hs];box=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))
        tip=None;direction=None
        if e.stem:
            stems=[s for h in hs for s in h.position.stems if s.rule.source==e.stem]
            if not stems or any(s.rule!=stems[0].rule or s.direction!=stems[0].direction for s in stems) or e.direction not in ('up','down'):continue
            s=stems[0].rule;direction=e.direction
            tip=((s.x0+s.x1)/2,min(s.y0,s.y1) if direction=='up' else max(s.y0,s.y1))
        used.update(ids)
        out.append(ArticulationAnchor(page,e.staff,e.measure,ids,box,median((b[0]+b[2])/2 for b in boxes),tip,direction))
    return tuple(out)


def associate_articulations(marks,anchors,staves,*,page):
    marks=tuple(marks);anchors=tuple(anchors)
    if (any(not isinstance(m,GlyphMatch) or m.page!=page for m in marks)
            or len({m.operation_id for m in marks})!=len(marks)
            or len({m.occurrence.key.document for m in marks})>1
            or any(a.page!=page or not 0<=a.staff<len(staves) for a in anchors)
            or len({i for a in anchors for i in a.head_ids})!=sum(len(a.head_ids) for a in anchors)):
        raise ValueError('exclusive same-page marks and anchor groups required')
    out=[]
    for m in marks:
        if m.preferred not in ARTICULATIONS:continue
        candidates=[]
        if m.box is not None:
            l,t,r,b=m.box;cx=(l+r)/2
            for a in anchors:
                s=staves[a.staff].spacing
                if not isfinite(s) or s<=0:raise ValueError('positive staff spacing required')
                if m.preferred=='articulation.staccato':
                    if not (.12*s<=r-l<=.65*s and .12*s<=b-t<=.65*s and .7<=(r-l)/(b-t)<=1.4):continue
                elif m.preferred=='ornament.fermata':
                    if not (1.3*s<=r-l<=3.8*s and .4*s<=b-t<=1.8*s):continue
                elif not (.35*s<=r-l<=2*s and .08*s<=b-t<=1.5*s):continue
                x,y,z,d=a.box
                side='above' if b<=y else 'below' if t>=d else None
                if side is None:continue
                stem_side=(side=='above' and a.direction=='up') or (side=='below' and a.direction=='down')
                if stem_side:
                    if a.stem_tip is None:continue
                    ax,ay=a.stem_tip
                    gap=(ay-b)/s if side=='above' else (t-ay)/s
                    dx=min(abs(cx-ax),abs(cx-a.centre_x))/s
                    basis='stem-tip'
                else:
                    gap=(y-b)/s if side=='above' else (t-d)/s
                    dx=abs(cx-a.centre_x)/s;basis='head-envelope'
                # Gap permitted beyond outer staff lines; no broad nearest
                # ranking. A competing event remains unresolved.
                if dx>.48 or not (0 if a.kind=="rhythmic-slash" else .03)<=gap<=2.2:continue
                candidates.append(ArticulationAttachment(page,m.operation_id,a.staff,a.measure,a.head_ids,m.preferred,side,basis,dx,gap))
        out.append(ArticulationRead(m,tuple(candidates)))
    # Duplicate same-symbol attachments on the same side of one group are
    # not independently accepted. Distinct articulations may coexist.
    by={}
    for i,r in enumerate(out):
        if r.preferred:
            p=r.preferred;by.setdefault((p.head_ids,p.symbol,p.side),[]).append(i)
    for ids in by.values():
        if len(ids)>1:
            for i in ids:out[i]=replace(out[i],conflict='duplicate-articulation-role')
    return tuple(out)


def articulation_scope_claims(scope,reads,*,document):
    out=[]
    for r in reads:
        if r.mark.page!=scope.page or r.mark.occurrence.key.document!=document:
            raise ValueError('articulation belongs to another source')
        p=r.preferred
        if p and p.staff in scope.staffs and p.measure==scope.measure:
            out.append(f'glyph:{r.mark.operation_id}')
    return tuple(sorted(set(out)))
