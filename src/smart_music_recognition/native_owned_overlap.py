"""Separate exact regional paint accounting from exclusive musical ownership."""
from dataclasses import dataclass, replace
from .native_measure_scopes import _matching_region, SourceCrossing
from .native_pdf_inventory import PaintOperation


@dataclass(frozen=True)
class OwnedOverlap:
    document: str
    page: int
    operation: PaintOperation
    crossing: SourceCrossing
    owner: str
    regions: tuple[tuple[str, tuple[float, ...], float], ...]
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class OwnedOverlapRead:
    explained: tuple[OwnedOverlap, ...]
    unresolved: tuple[SourceCrossing, ...]
    annotations: tuple = ()  # separately confirmed complete nonrhythmic source spans


def _page(scopes, results):
    scopes=tuple(scopes); results=tuple(results)
    by={s.id:s for s in scopes}; rs=dict(results)
    if (len(by)!=len(scopes) or len(rs)!=len(results) or set(by)!=set(rs)
            or len({s.page for s in scopes})!=1 or len({r.document for r in rs.values()})!=1
            or any(not _matching_region(by[i],r) or len({o.id for o in r.inventory})!=len(r.inventory)
                   for i,r in rs.items())):
        raise ValueError('distinct complete matching page regions required')
    return by,rs


def _observed(c, by, rs):
    found=[(i,o) for i,r in rs.items() for o in r.inventory if o.id==c.operation_id]
    ids=tuple(sorted(i for i,_ in found))
    if (ids!=tuple(sorted(c.scope_ids)) or len(ids)<2
            or len({o for _,o in found})!=1
            or tuple(sorted({by[i].part_id for i in ids}))!=c.part_ids):
        return None
    if c.kind=='cross-part':
        if len(c.part_ids)<2:return None
    elif c.kind=='cross-measure':
        # Only immediate neighboring bars of the same physical staff
        # group. Shared spanning marks still need a separate span proof.
        if len(ids)!=2 or len(c.part_ids)!=1 or found[0][1].kind!='text':return None
        a,b=sorted((by[i] for i in ids),key=lambda s:s.measure)
        if (a.system!=b.system or a.staffs!=b.staffs or b.measure!=a.measure+1
                or a.region[1]!=b.region[1] or a.region[3]!=b.region[3]
                or abs(a.region[2]-b.region[0])>1e-6):return None
    else:return None
    return found[0][1]


def propose_owned_overlaps(scopes, results, crossings, claims, *, rule_members, allow_adjacent_measure=False):
    """Propose only complete atomic operations with one positive independent owner.

    Claims must come from local event/symbol evidence, not regional inclusion,
    spanning annotations, or the reference transcription. Optional adjacent-bar
    handling is limited to text/glyph paint with an exclusive local owner;
    cross-bar paths still need separate spanning evidence. No new visual
    evidence is inferred until a second exact replay confirms the proposal.
    """
    by,rs=_page(scopes,results)
    if set(claims)!=set(by):raise ValueError('one independent claim set per scope required')
    canonical=lambda m:rule_members.get(m,m)
    structural={canonical(m) for s in by.values() for m in s.structural_rules}
    owners={}
    for i,ms in claims.items():
        for m in ms:owners.setdefault(canonical(m),set()).add(i)
    out=[]
    for c in crossings:
        if c.kind=='cross-measure' and not allow_adjacent_measure:continue
        atom=_observed(c,by,rs)
        if (atom is None or atom.kind not in ('text','path') or not atom.members
                or (c.kind=='cross-measure' and atom.kind!='text')
                or len(set(atom.members))!=len(atom.members) or set(atom.members)&structural):continue
        if any(not m.startswith(('glyph:','paint:')) for m in atom.members):continue
        os={frozenset(owners.get(m,())) for m in atom.members}
        if len(os)!=1 or len(next(iter(os)))!=1:continue
        owner=next(iter(next(iter(os))))
        if owner not in c.scope_ids or atom.id not in rs[owner].accounted:continue
        regions=tuple((i,rs[i].region,rs[i].scale) for i in sorted(c.scope_ids))
        aliases=tuple(sorted(k for k,v in rule_members.items() if v in atom.members))
        out.append(OwnedOverlap(rs[owner].document,by[owner].page,atom,c,owner,regions,aliases))
    return tuple(out)


def extend_overlap_requests(requests, proposals):
    """Add foreign paint to replay hypotheses, never to musical event claims."""
    requests=tuple(requests); additions={}
    for p in proposals:
        for i in p.crossing.scope_ids:
            if i!=p.owner:additions.setdefault(i,set()).update(p.operation.members)
    if not additions.keys()<={r.id for r in requests}:raise ValueError('missing overlap replay request')
    return tuple(replace(r,accepted_members=tuple(sorted(set(r.accepted_members)|additions[r.id])))
                 if r.id in additions else r for r in requests)


def confirm_owned_overlaps(scopes, results, crossings, proposals):
    """Only explain a crossing when every region independently accounts for it."""
    by,rs=_page(scopes,results); crossings=tuple(crossings); proposals=tuple(proposals)
    explained=[]
    for p in proposals:
        if (p.crossing not in crossings or p.owner not in p.crossing.scope_ids
                or tuple(sorted(i for i,_,_ in p.regions))!=tuple(sorted(p.crossing.scope_ids))):continue
        atom=_observed(p.crossing,by,rs)
        if atom!=p.operation or any(q.crossing==p.crossing and q!=p for q in proposals):continue
        if any(rs[i].document!=p.document or rs[i].page!=p.page or rs[i].region!=region
                or rs[i].scale!=scale or atom.id not in rs[i].accounted
                for i,region,scale in p.regions):continue
        explained.append(p)
    return OwnedOverlapRead(tuple(explained),tuple(c for c in crossings
                            if not any(p.crossing==c for p in explained)))


def foreign_overlap_members(scope, replay, read):
    """Return canonical and rule-alias exclusions for the receiving scope only.

    The original replay/inventory is never filtered or rewritten. A stale
    proof cannot silently authorize a musical exclusion.
    """
    if read is None:return frozenset()
    members=set()
    for p in read.explained:
        if scope.id not in p.crossing.scope_ids:continue
        if (p.document!=replay.document or p.page!=replay.page
                or (scope.id,replay.region,replay.scale) not in p.regions
                or p.operation not in replay.inventory or p.operation.id not in replay.accounted
                or any(o.id!=p.operation.id and set(o.members)&set(p.operation.members) for o in replay.inventory)):
            raise ValueError('overlap proof does not match exact regional replay')
        if scope.id!=p.owner:members.update((*p.operation.members,*p.aliases))
    for p in read.annotations:
        if scope.id not in {i for i,_,_ in p.regions}:continue
        if (p.segment.document!=replay.document or p.segment.page!=replay.page
                or (scope.id,replay.region,replay.scale) not in p.regions
                or p.operation not in replay.inventory or p.operation.id not in replay.accounted
                or any(o.id!=p.operation.id and set(o.members)&set(p.operation.members) for o in replay.inventory)):
            raise ValueError('annotation proof does not match exact regional replay')
        members.update((*p.operation.members,*p.aliases))
    return frozenset(members)
