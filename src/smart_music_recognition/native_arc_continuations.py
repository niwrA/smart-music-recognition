"""Conservative one-sided native arc fragments at consecutive system edges.

A paired fragment is a visual annotation hypothesis only. It is not a
tie, slur, changed accidental, duration or voice assignment.
"""
from dataclasses import dataclass
from math import isfinite
from .native_arcs import ArcRead
from .native_spanning_annotations import AnnotationSpan


@dataclass(frozen=True)
class ArcContinuationFragment:
    span: AnnotationSpan
    staff_index: int   # stable part-local staff lane, not page-local index
    staff: int
    direction: str     # incoming or outgoing
    side: int
    anchor_head: int
    free_height: float # staff-relative spaces from top line


@dataclass(frozen=True)
class ArcContinuationRead:
    pairs: tuple[tuple[ArcContinuationFragment,ArcContinuationFragment],...]
    unresolved: tuple[ArcContinuationFragment,...]


def propose_arc_fragments(arcs,heads,scopes,staves,*,document,page,body_starts):
    """Propose one-ended fragments from actual boundary geometry.

    For incoming fragments the opening fence is independently supplied
    per (system, physical staff). The anchored note must be the first or
    last placed head column in its part-local staff; missing opposite
    endpoint, a fitting arc shape and a near-boundary free tip are all
    required. The result is not yet a visual claim: a unique counterpart
    on a consecutive system is required.
    """
    arcs=tuple(arcs);heads=tuple(heads);scopes=tuple(scopes);staves=tuple(staves)
    if (any(not isinstance(a,ArcRead) or a.ribbon.page!=page for a in arcs)
            or len({a.ribbon.operation_id for a in arcs})!=len(arcs)
            or any(s.page!=page for s in scopes) or len({s.id for s in scopes})!=len(scopes)
            or any(h.match.page!=page or h.match.occurrence.key.document!=document for h in heads)
            or len({h.match.operation_id for h in heads})!=len(heads)
            or any(not isfinite(s.spacing) or s.spacing<=0 for s in staves)
            or any(not isfinite(x) for x in body_starts.values())):
        raise ValueError('distinct same-page boundary and source evidence required')
    owners={}
    for s in scopes:
        for i in s.staffs:
            if not 0<=i<len(staves) or (i,s.measure) in owners:
                raise ValueError('exclusive physical staff ownership required')
            owners[i,s.measure]=s
    by={h.match.operation_id:h for h in heads}
    grouped={}
    for s in scopes:
        grouped.setdefault((s.system,s.part_id),[]).append(s)
    out=[]
    for a in arcs:
        r=a.ribbon
        if a.candidates:continue
        incoming=not a.left_candidates and len(a.right_candidates)==1
        outgoing=not a.right_candidates and len(a.left_candidates)==1
        if not (incoming or outgoing):continue
        head,staff,measure=(a.right_candidates if incoming else a.left_candidates)[0]
        scope=owners.get((staff,measure));h=by.get(head)
        if (scope is None or h is None or h.position is None or h.match.box is None
                or h.match.status!='preferred' or (h.position.staff,h.position.measure)!=(staff,measure)):
            continue
        lane=sorted(grouped[scope.system,scope.part_id],key=lambda s:s.measure)
        if (any(s.staffs!=scope.staffs for s in lane)
                or any(v.measure!=u.measure+1 or abs(u.region[2]-v.region[0])>1e-6 for u,v in zip(lane,lane[1:]))
                or scope!=(lane[0] if incoming else lane[-1])):
            continue
        sf=staves[staff];u=sf.spacing
        if not 1.65*u<=r.right[0]-r.left[0]<=14*u:continue
        if not (scope.region[0]<=r.box[0]<=r.box[2]<=scope.region[2]
                and scope.region[1]<=r.box[1]<=r.box[3]<=scope.region[3]):continue
        cx=(h.match.box[0]+h.match.box[2])/2
        # The anchor must be at the first/last visible column. Retain
        # ambiguous placements as competitors, including same-column ones.
        competitors=False
        for g in heads:
            if g.match.operation_id==head or not g.match.box:continue
            for p in g.positions:
                if p.staff!=staff or p.measure!=measure:continue
                x=(g.match.box[0]+g.match.box[2])/2
                if (incoming and x<cx-.15*u or outgoing and x>cx+.15*u
                        or g.position is None and abs(x-cx)<=.15*u):competitors=True
        if competitors:continue
        free=r.left if incoming else r.right
        if incoming:
            body=body_starts.get((scope.system,staff))
            if body is None or not scope.region[0]<=body<=free[0]<=body+6*u or not .9*u<=cx-free[0]<=8*u:
                continue
        elif not (scope.region[2]-3.2*u<=free[0]<=scope.region[2] and .9*u<=free[0]-cx<=14*u):
            continue
        span=AnnotationSpan(document,page,scope.system,scope.part_id,(scope.id,),
                    'unresolved-arc-continuation',(f'paint:{r.operation_id}',),r.box)
        out.append(ArcContinuationFragment(span,scope.staffs.index(staff),staff,
                   'incoming' if incoming else 'outgoing',r.side,head,(free[1]-sf.top)/u))
    return tuple(out)


def resolve_arc_continuations(fragments,*,systems):
    """Pair only unique outgoing/incoming candidates on adjacent systems.

    Same document, part, lane and ribbon side are required. No pairing by
    mere nearest neighbor: multiple same-lane possibilities abstain even
    when one is geometrically closer. Independent regional paint replay
    still validates each atomic fragment before any cell is admitted.
    """
    fs=tuple(fragments);systems=tuple(systems)
    if (len(set(systems))!=len(systems) or any(b<=a for a,b in zip(systems,systems[1:]))
            or any(not isinstance(f,ArcContinuationFragment) or f.direction not in ('incoming','outgoing')
                   or f.side not in (-1,1) or not isfinite(f.free_height)
                   or (f.span.page,f.span.system) not in systems for f in fs)
            or len({(f.span.document,f.span.page,f.span.members) for f in fs})!=len(fs)):
        raise ValueError('distinct ordered physical systems and atomic fragments required')
    by={}
    for f in fs:
        key=(f.span.document,f.span.page,f.span.system,f.span.part_id,f.staff_index,f.direction)
        by.setdefault(key,[]).append(f)
    pairs=[];used=set()
    for (p,s),(q,t) in zip(systems,systems[1:]):
        if not (q==p and t==s+1 or q==p+1 and t==0):continue
        for (doc,page,system,part,lane,direction),a in by.items():
            if (page,system,direction)!=(p,s,'outgoing'):continue
            b=by.get((doc,q,t,part,lane,'incoming'),())
            if len(a)==len(b)==1 and a[0].side==b[0].side and abs(a[0].free_height-b[0].free_height)<=.6:
                pairs.append((a[0],b[0]));used.update((a[0],b[0]))
    return ArcContinuationRead(tuple(pairs),tuple(f for f in fs if f not in used))


def confirm_arc_continuations(read,scopes,results):
    """Retain a geometric pair only when both atomic paints are replayed.

    Results may contain residual unrelated ink; this confirms only the
    exact two operations, never complete musical content or tie semantics.
    """
    from .native_measure_scopes import _matching_region
    scopes=tuple(scopes);results=tuple(results)
    by={s.id:s for s in scopes};rr=dict(results)
    if (len(by)!=len(scopes) or len(rr)!=len(results)
            or any(sid not in by or not _matching_region(by[sid],r) for sid,r in results)):
        raise ValueError('distinct matching physical replay regions required')
    def accounted(f):
        span=f.span
        if len(span.scope_ids)!=1:return False
        sid=span.scope_ids[0];s=by.get(sid);r=rr.get(sid)
        if (s is None or r is None or r.document!=span.document
                or (s.page,s.system,s.part_id)!=(span.page,span.system,span.part_id)
                or not 0<=f.staff_index<len(s.staffs) or s.staffs[f.staff_index]!=f.staff):
            return False
        hits=[p for p in r.inventory if p.members==span.members]
        return len(hits)==1 and hits[0].id in r.accounted
    pairs=[];unresolved=list(read.unresolved)
    for a,b in read.pairs:
        if accounted(a) and accounted(b):pairs.append((a,b))
        else:unresolved.extend((a,b))
    return ArcContinuationRead(tuple(pairs),tuple(unresolved))
