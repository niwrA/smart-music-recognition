"""Exact replay of positive octave-line annotation operations in visible scopes.

Conditional written-notation screening only. A complete line chain is
required before a mark can be proposed as nonrhythmic; the line may
visibly cross the adjacent part's physical fence. Source staff and
observed paint regions remain separate.
"""
from dataclasses import dataclass,replace
from .native_octave_shifts import OctaveSegment,resolve_octave_chains
from .native_owned_overlap import _page
from .native_pdf_inventory import PaintOperation


@dataclass(frozen=True)
class OctaveInkOperation:
    segment: OctaveSegment
    operation: PaintOperation
    regions: tuple[tuple[str,tuple[float,...],float],...]
    aliases: tuple[str,...]


def propose_octave_ink(scopes,results,chain_read,*,rule_members,claims,staves):
    """Propose exact atomic line/label operations from resolved source chains.

    Every member of every operation must belong to this particular segment.
    Each visible region must be the owned staff's part or the immediately
    neighboring part in the marked direction. A competing local musical
    or structural claim blocks the complete segment.
    """
    by,rs=_page(scopes,results);doc=next(iter(rs.values())).document
    page=next(iter(by.values())).page
    if set(claims)!=set(by):raise ValueError('distinct independent claim sets required')
    canonical=lambda m:rule_members.get(m,m)
    occupied={canonical(m) for s in by.values() for m in s.structural_rules}
    occupied.update(canonical(m) for ms in claims.values() for m in ms)
    observed={}
    for i,r in rs.items():
        for op in r.inventory:
            observed.setdefault(op.id,[]).append((i,op))
    candidates=[]
    for chain in chain_read.resolved:
        if not chain:continue
        check=resolve_octave_chains(chain,systems=tuple((s.page,s.system) for s in chain))
        if check.resolved!=(chain,) or check.unresolved:raise ValueError('complete octave start-to-hook chain required')
        for seg in chain:
            if seg.page!=page:continue
            if seg.document!=doc or not 0<=seg.staff<len(staves):raise ValueError('foreign octave source')
            line=rule_members.get(seg.line_source)
            hook=rule_members.get(seg.hook_source) if seg.hook_source else None
            if (not line or seg.hook_source and not hook or line==hook
                    or any(not x.startswith('paint:') for x in (line,hook) if x)):continue
            members={f'glyph:{i}' for i in seg.label_ids}|{line}|({hook} if hook else set())
            if members&occupied:continue
            owner=[s for s in by.values() if s.system==seg.system and s.part_id==seg.part_id
                   and len(s.staffs)>seg.staff_index and s.staffs[seg.staff_index]==seg.staff
                   and s.region[0]<=seg.x_start<=s.region[2]]
            if len(owner)!=1:continue
            expected_heads={f'glyph:{i}' for i in seg.head_ids}
            anchor_replay=rs[owner[0].id]
            anchor_members={m for op in anchor_replay.inventory if op.id in anchor_replay.accounted for m in op.members}
            if not expected_heads or not expected_heads<=anchor_members:continue
            u=staves[seg.staff].spacing
            neighbor=(max(owner[0].staffs)+1 if seg.octaves<0 else min(owner[0].staffs)-1)
            local=[];seen=set();bad=False
            for opid,items in observed.items():
                atom=items[0][1]
                if not set(atom.members)&members:continue
                if (not atom.members or any(q!=atom for _,q in items)
                        or not set(atom.members)<=members or atom.kind not in ('text','path')
                        or len(set(atom.members))!=len(atom.members) or seen.intersection(atom.members)):
                    bad=True;break
                ids=tuple(sorted(i for i,_ in items))
                if any(by[i].system!=seg.system or (by[i].part_id!=seg.part_id and neighbor not in by[i].staffs)
                       or by[i].region[2]<seg.x_start-3*u or by[i].region[0]>seg.x_end+u for i in ids):
                    bad=True;break
                seen.update(atom.members)
                regions=tuple((i,rs[i].region,rs[i].scale) for i in ids)
                aliases=tuple(sorted(k for k,v in rule_members.items() if v in atom.members))
                local.append(OctaveInkOperation(seg,atom,regions,aliases))
            if not bad and seen==members:
                candidates.extend(local)
    # No operation can be relabeled by two separate chains.
    from collections import Counter
    counts=Counter(p.operation.id for p in candidates)
    bad_segs={p.segment for p in candidates if counts[p.operation.id]!=1}
    return tuple(p for p in candidates if p.segment not in bad_segs)


def extend_octave_requests(requests,proposals):
    additions={}
    for p in proposals:
        for i,_,_ in p.regions:additions.setdefault(i,set()).update(p.operation.members)
    if not additions.keys()<={r.id for r in requests}:raise ValueError('missing regional request')
    return tuple(replace(r,accepted_members=tuple(sorted(set(r.accepted_members)|additions.get(r.id,set())))) for r in requests)


def confirm_octave_ink(scopes,results,proposals):
    """Confirm complete segment operations after a second exact replay."""
    by,rs=_page(scopes,results);groups={}
    for p in proposals:groups.setdefault(p.segment,[]).append(p)
    out=[]
    for seg,ps in groups.items():
        aliases={k for p in ps for k in p.aliases};members={m for p in ps for m in p.operation.members}
        expected_glyphs={f'glyph:{i}' for i in seg.label_ids}
        expected_aliases={seg.line_source}|({seg.hook_source} if seg.hook_source else set())
        if ({m for m in members if m.startswith('glyph:')}!=expected_glyphs
                or not expected_aliases<=aliases or len({p.operation.id for p in ps})!=len(ps)):
            continue
        ok=True
        for p in ps:
            observed=tuple(sorted(i for i,r in rs.items() if p.operation.id in {q.id for q in r.inventory}))
            if observed!=tuple(sorted(i for i,_,_ in p.regions)):ok=False;break
            if any(rs[i].document!=seg.document or rs[i].page!=seg.page
                   or rs[i].region!=region or rs[i].scale!=scale
                   or p.operation not in rs[i].inventory or p.operation.id not in rs[i].accounted
                   for i,region,scale in p.regions):
                ok=False;break
        if ok:out.extend(ps)
    return tuple(out)


def octave_explained_crossings(crossings,proofs):
    """Keep actual crossings visible in diagnostics, return only unresolved."""
    return tuple(c for c in crossings if not any(p.operation.id==c.operation_id
                 and tuple(sorted(i for i,_,_ in p.regions))==tuple(sorted(c.scope_ids))
                 for p in proofs))
