"""Automatic physical part/measure coverage candidates, not final ownership."""
from dataclasses import dataclass
from math import isfinite
from .native_pdf_inventory import RegionRequest
from .glyph_evidence import GlyphMatch

@dataclass(frozen=True)
class MeasureScope:
    page: int
    system: int
    part_id: str
    staffs: tuple[int,...]
    measure: int
    region: tuple[float,float,float,float]
    annotation_lanes: tuple[tuple[float,float,float,float],...]
    structural_rules: tuple[str,...]
    @property
    def id(self):return f'{self.page}:{self.system}:{self.part_id}:{self.measure}'

def propose_measure_scopes(layout,staves,rules,ownership,*,page_size,outer_spaces=5):
    """Fence each part using the shared bar grid and inter-part midpoints.

    Adjacent parts have disjoint interiors. The first/last part is bounded
    by a staff-relative outer margin and any adjacent system. Lanes are
    proposals, not evidence that no ledger/voice/annotation crosses a fence.
    Staff lines and corroborated barlines are explicitly shared structure.
    """
    staves=tuple(staves);rules=tuple(rules)
    if (not layout.parts or len(layout.boundaries)<2 or not 1<=outer_spaces<=10
            or len(page_size)!=2 or not all(isfinite(x) and x>0 for x in page_size)
            or any(a>=b for a,b in zip(layout.boundaries,layout.boundaries[1:]))):
        raise ValueError('resolved physical layout and page size required')
    if tuple(i for p in layout.parts for i in p.staffs)!=layout.staffs:raise ValueError('exclusive part tiling required')
    bindings={(b.page,b.system,b.staff):b for b in ownership.bindings}
    result=[]; part_ids=set()
    bar_sources={x for ids in layout.boundary_sources for x in ids}
    for group in layout.parts:
        inds=group.staffs
        bs=[bindings.get((layout.page,layout.index,i)) for i in inds]
        if any(b is None for b in bs) or len({b.part_id for b in bs})!=1:raise ValueError('consistent explicit part identity required')
        part=bs[0].part_id
        if part in part_ids or tuple(b.part_staff for b in bs)!=tuple(range(1,len(bs)+1)):
            raise ValueError('distinct parts and ordered complete part staff bindings required')
        part_ids.add(part)
        a,b=staves[inds[0]],staves[inds[-1]];s=min(staves[i].spacing for i in inds)
        top=(staves[inds[0]-1].bottom+a.top)/2 if inds[0]>0 else a.top-outer_spaces*s
        bot=(b.bottom+staves[inds[-1]+1].top)/2 if inds[-1]+1<len(staves) else b.bottom+outer_spaces*s
        # Inter-system whitespace is bounded; inter-part boundaries share
        # the midpoint even when gaps differ substantially.
        if inds[0]==layout.staffs[0]:top=max(top,a.top-outer_spaces*s)
        if inds[-1]==layout.staffs[-1]:bot=min(bot,b.bottom+outer_spaces*s)
        top=max(0,top);bot=min(page_size[1],bot)
        if not top<a.top<=b.bottom<bot:raise ValueError('invalid vertical fence')
        # Internal gap is safely within the part; outer lanes leave a
        # margin at the shared boundary rather than stealing neighboring ink.
        ys=[(top+.5*s,a.top-.5*s)]
        ys += [(staves[i].bottom+.5*s,staves[j].top-.5*s) for i,j in zip(inds,inds[1:])]
        ys += [(b.bottom+.5*s,bot-.5*s)]
        staff_rules={r.source for i in inds for r in staves[i].lines}
        for m,(x0,x1) in enumerate(zip(layout.boundaries,layout.boundaries[1:])):
            # Keep the actual physical barline center; pixel-aligned replay
            # can share a boundary pixel. Nonstructural sources shared across
            # fences are separately reported by audit_source_crossings.
            region=(max(0,x0),top,min(page_size[0],x1),bot)
            if region[0]>=region[2]:raise ValueError('invalid horizontal fence')
            sr=staff_rules|{r.source for r in rules if r.source in bar_sources
                and r.x0<=x1+.5*s and r.x1>=x0-.5*s and r.y0<=bot and r.y1>=top}
            lanes=tuple((region[0]+.15*s,t,region[2]-.15*s,d) for t,d in ys
                         if d-t>=s and region[2]-region[0]>.3*s)
            result.append(MeasureScope(layout.page,layout.index,part,inds,m,region,lanes,tuple(sorted(sr))))
    return tuple(result)


def head_scope_claims(scope,heads,ownership,*,document):
    """Positive glyph, ledger and stem claims, never reference-guided."""
    claims=set()
    by={(b.page,b.system,b.staff):b for b in ownership.bindings}
    for h in heads:
        if not isinstance(h.match,GlyphMatch) or h.match.status!='preferred' or h.match.page!=scope.page:continue
        if h.match.occurrence.key.document!=document:raise ValueError('head source document differs')
        pos=h.position
        if pos is None or pos.staff not in scope.staffs or pos.measure!=scope.measure:continue
        binding=by.get((scope.page,scope.system,pos.staff))
        if binding is None or binding.part_id!=scope.part_id:continue
        claims.add(f'glyph:{h.match.operation_id}')
        claims.update(r.source for r in pos.ledgers)
        if len(pos.stems)==1:claims.add(pos.stems[0].rule.source)
    return tuple(sorted(claims))


def scope_request(scope,claims,*,reference):
    return RegionRequest(scope.id,scope.region,tuple(sorted(set(scope.structural_rules)|set(claims))),reference)

@dataclass(frozen=True)
class SourceCrossing:
    operation_id: str
    scope_ids: tuple[str,...]
    part_ids: tuple[str,...]
    kind: str

def _matching_region(scope,result):
    return (result.page==scope.page and result.scale>0
            and all(abs(x-y)<=1/result.scale+1e-6 for x,y in zip(scope.region,result.region)))


def _scope_replays(scopes,results):
    """Validate the independently observed scope matrix before counting ink."""
    scopes=tuple(scopes);results=tuple(results)
    by={s.id:s for s in scopes};rs=dict(results);atoms={}
    if (len(by)!=len(scopes) or len(rs)!=len(results) or not set(rs)<=set(by)
            or len({s.page for s in scopes})!=1 or len({r.document for r in rs.values()})>1):
        raise ValueError('distinct matching page scopes required')
    for sid,r in rs.items():
        if not _matching_region(by[sid],r) or len({o.id for o in r.inventory})!=len(r.inventory):
            raise ValueError('distinct matching regional inventory required')
        for op in r.inventory:
            if atoms.setdefault(op.id,op)!=op:
                raise ValueError('source operation changed across scopes')
    return by,rs


def audit_source_crossings(scopes,results,*,structural_operation_ids):
    """Report nonstructural ink visible in multiple physical fences.

    A source crossing is not an inferred migration or ownership decision;
    it can be a boundary neighbor, a tie or other legitimate structure.
    Missing scope replays cannot establish absence of a crossing.
    """
    by,rs=_scope_replays(scopes,results);seen={}
    if set(by)!=set(rs):raise ValueError('complete scope replay required for crossing audit')
    structural=set(structural_operation_ids)
    for sid,result in rs.items():
        for op in result.inventory:
            if op.id not in structural:seen.setdefault(op.id,[]).append(sid)
    out=[]
    for op,ids in sorted(seen.items()):
        if len(ids)<2:continue
        parts=tuple(sorted({by[i].part_id for i in ids}))
        out.append(SourceCrossing(op,tuple(sorted(ids)),parts,'cross-part' if len(parts)>1 else 'cross-measure'))
    return tuple(out)


def event_scope_claims(scope,event_read,rest_read,*,glyphs,document):
    """Claim positive, nonconflicting mark sources from owned native events.

    Event membership is a provisional musical interpretation. A flag, dot,
    accidental or beam listed only in a competing relation is not explained.
    This does not claim the event duration, missing marks, or voice.
    """
    glyphs=tuple(glyphs)
    if any(g.page!=scope.page or g.key.document!=document for g in glyphs):
        raise ValueError('exact source page required')
    if event_read.page!=scope.page or rest_read.page!=scope.page:
        raise ValueError('event and rest page differ')
    known={g.operation_id for g in glyphs};claims=set()
    bad_marks=set(event_read.unresolved_relations);bad_paths=set(event_read.unresolved_beams)
    for e in (*event_read.events,*rest_read.events):
        if e.staff not in scope.staffs or e.measure!=scope.measure or not scope.region[0]<=e.x<=scope.region[2]:continue
        if e.rhythm.conflicts:continue
        ids=set(e.head_ids)
        if e.rest_id is not None:ids.add(e.rest_id)
        ids.update(e.rhythm.flag_sources);ids.update(e.rhythm.dot_sources)
        ids.update(i for h in e.heads if not h.accidental_conflict for i in h.accidental_sources)
        if not ids<=known:raise ValueError('unknown source event glyph')
        claims.update(f'glyph:{i}' for i in ids-bad_marks)
        claims.update(f'paint:{i}' for i in (set(e.rhythm.primary_beams)|set(e.rhythm.secondary_beams))-bad_paths)
        if e.stem:claims.add(e.stem)
    return tuple(sorted(claims))


def scope_coverage_status(scopes,results,crossings):
    """Keep local pixel completeness separate from physical scope safety."""
    by,rs=_scope_replays(scopes,results);out={}
    crossing_ids={sid for c in crossings for sid in c.scope_ids}
    if not crossing_ids<=set(rs):raise ValueError('crossing refers to unaudited scope')
    complete=set(by)==set(rs)
    for sid in by:
        result=rs.get(sid)
        out[sid]=('not-audited' if result is None
                  else 'unresolved-crossing' if sid in crossing_ids
                  else 'unresolved-incomplete-page' if not complete
                  else 'complete-local-candidate' if result.audit.eligible
                  else 'unresolved-visual')
    return out


def visual_rest_scope_claims(scope,rest_read,*,document):
    """Claim the unique visual whole-rest source without assigning duration.

    A whole-rest glyph can denote a measure of any meter. This claim never
    introduces a timed event, fills an empty voice or asserts completeness.
    """
    if rest_read.page!=scope.page:
        raise ValueError('rest and scope page differ')
    claims=set()
    for p in rest_read.placements:
        m=p.mark
        if m.page!=scope.page or m.occurrence.key.document!=document:
            raise ValueError('exact source page required')
        if (m.status!='preferred' or m.preferred!='rest.whole' or m.box is None
                or p.event is not None or len(p.candidates)!=1
                or p.reason!='unresolved-whole-or-multimeasure-rest'):
            continue
        i,measure,_=p.candidates[0]
        if i in scope.staffs and measure==scope.measure and scope.region[0]<=m.box[0]<m.box[2]<=scope.region[2]:
            claims.add(f'glyph:{m.operation_id}')
    return tuple(sorted(claims))
