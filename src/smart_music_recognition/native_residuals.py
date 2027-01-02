"""Source-level recognition backlog, derived from independent paint inventory.

Groups are scheduling evidence, never automatic semantic claims. An operation
seen in multiple regions is counted once as a source and separately by its
unresolved region incidences. Glyph identities never cross document/font
resources; path topology buckets are deliberately coarse.
"""
from dataclasses import dataclass
from collections import defaultdict
from math import isfinite
from .glyph_evidence import GlyphKey
from .native_pdf_inventory import UnscopedReplay

UNSCOPED_REGION = "@unscoped-frame"


@dataclass(frozen=True)
class ResidualOperation:
    document: str
    page: int
    operation_id: str
    operator: str
    members: tuple[str,...]
    family: str
    signature: tuple
    known_symbols: tuple[str,...]
    unresolved_regions: tuple[str,...]
    accounted_regions: tuple[str,...]

    @property
    def partially_accounted(self):return bool(self.accounted_regions)


@dataclass(frozen=True)
class ResidualGroup:
    family: str
    signature: tuple
    known_symbols: tuple[str,...]
    distinct_sources: int
    unresolved_incidences: int
    partially_accounted_sources: int
    pages: tuple[int,...]
    sources: tuple[ResidualOperation,...]

    @property
    def wholly_unexplained_sources(self):
        return self.distinct_sources - self.partially_accounted_sources


def collect_page_residuals(results,*,glyphs=(),paths=(),known_symbols=None,rule_members=None,unscoped=None):
    """Build a page-specific inventory of unexplained operations.

    Inputs include all independently observed region operations, including
    already-accounted ones. Unknown member IDs stay opaque. Text-showing
    operations with several glyphs retain the entire ordered identity tuple.
    No source is made known just because its pixels overlap another source.

    An optional independently replayed frame complement adds one unresolved
    incidence per outside operation, including shared boundary operations.
    It must be bound to the exact same regional fences, document and scale.
    This scheduling incidence is not a physical measure or musical owner.
    """
    results=tuple(results);glyphs=tuple(glyphs);paths=tuple(paths)
    if not results:
        if unscoped is not None:raise ValueError('unscoped replay requires its regional fences')
        return ()
    docs={r.document for _,r in results};pages={r.page for _,r in results}
    if len(docs)!=1 or len(pages)!=1 or len({i for i,_ in results})!=len(results):
        raise ValueError('unique regions from one exact PDF page required')
    doc=next(iter(docs));page=next(iter(pages))
    if (any(g.page!=page or g.key.document!=doc for g in glyphs) or
        any(p.page!=page for p in paths) or
        len({g.operation_id for g in glyphs})!=len(glyphs) or
        len({p.operation_id for p in paths})!=len(paths)):
        raise ValueError('distinct evidence from same page required')
    gby={f'glyph:{g.operation_id}':g for g in glyphs}
    pby={f'paint:{p.operation_id}':p for p in paths}
    known={} if known_symbols is None else dict(known_symbols)
    if any(not isinstance(k,GlyphKey) or k.document!=doc or not isinstance(v,str) or not v.strip() for k,v in known.items()):
        raise ValueError('document-local symbol hypotheses required')
    rule_by={member for member in (rule_members or {}).values()}
    inventories=[(sid,result.inventory,result.accounted) for sid,result in results]
    if unscoped is not None:
        if (not isinstance(unscoped,UnscopedReplay) or unscoped.document!=doc or unscoped.page!=page
                or any(sid==UNSCOPED_REGION or r.scale!=unscoped.scale for sid,r in results)
                or dict(unscoped.fences)!={sid:r.region for sid,r in results}
                or len(unscoped.fences)!=len(results)):
            raise ValueError('unscoped replay must match exact regional fences')
        frame=unscoped.frame
        if (len(frame)!=4 or not all(isfinite(q) for q in (*frame,unscoped.scale))
                or not frame[0]<frame[2] or not frame[1]<frame[3] or unscoped.scale<=0
                or any(not (frame[0]<=r.region[0]<r.region[2]<=frame[2]
                            and frame[1]<=r.region[1]<r.region[3]<=frame[3]) for _,r in results)
                or type(unscoped.paint_pixels) is not int or type(unscoped.ink_pixels) is not int
                or not 0<=unscoped.ink_pixels<=unscoped.paint_pixels
                or bool(unscoped.paint_pixels)!=bool(unscoped.inventory)):
            raise ValueError('inconsistent unscoped frame or paint inventory')
        inside={op.id for _,ops,_ in inventories for op in ops}
        shared=tuple(op.id for op in unscoped.inventory if op.id in inside)
        if shared!=unscoped.shared_operation_ids:
            raise ValueError('unscoped shared operation membership differs')
        inventories.append((UNSCOPED_REGION,unscoped.inventory,()))
    grouped={}; member_owner={}
    for sid,inventory,accounted in inventories:
        ids=[op.id for op in inventory]
        if (len(set(ids))!=len(ids) or len(set(accounted))!=len(accounted)
                or not set(accounted)<=set(ids)):
            raise ValueError('invalid independent inventory or claims')
        for op in inventory:
            # Direct source ordinals are exclusive even across disjoint
            # regional inventories. Opaque operations may have no members.
            if len(set(op.members))!=len(op.members):
                raise ValueError('duplicate atomic source member')
            for member in op.members:
                if member_owner.setdefault(member,op.id)!=op.id:
                    raise ValueError('source member aliases distinct paint operations')
            if op.id not in grouped:grouped[op.id]=[op,[],[]]
            acc=grouped[op.id]
            if acc[0]!=op:raise ValueError('source operation changed across scopes')
            acc[1 if op.id not in accounted else 2].append(sid)
    out=[]
    for op,missing,claimed in grouped.values():
        if not missing:continue
        labels=tuple(sorted({known[gby[m].key] for m in op.members if m in gby and gby[m].key in known}))
        if op.kind=='text':
            keys=tuple(('glyph',gby[m].key.font_object,gby[m].key.cid) if m in gby else ('opaque',) for m in op.members)
            family=('opaque-text' if not keys or any(k[0]=='opaque' for k in keys) else
                    'known-glyph' if all(gby[m].key in known for m in op.members) else 'unmapped-glyph')
            signature=(doc,op.operator,keys)
        elif op.kind=='path' and len(op.members)==1 and op.members[0] in pby:
            p=pby[op.members[0]]
            topology=tuple(k for k,_ in p.commands)
            family='filled-curve' if 'c' in topology else 'filled-polygon'
            signature=(doc,op.operator,p.fill_rule,topology)
        elif op.kind=='path' and len(op.members)==1 and op.members[0] in rule_by:
            family='straight-rule';signature=(doc,op.operator)
        else:
            family='opaque-painter';signature=(doc,op.kind,op.operator)
        out.append(ResidualOperation(doc,page,op.id,op.operator,op.members,family,signature,labels,
                                     tuple(sorted(missing)),tuple(sorted(claimed))))
    return tuple(sorted(out,key=lambda o:o.operation_id))


def rank_residual_groups(operations):
    """Prioritize distinct wholly unexplained operations over regional aliases.

    Partially accounted sources remain review candidates, not proven owners.
    Incidences break ties only; overlapping regions cannot inflate priority
    above a group with more independently unexplained source operations.
    """
    operations=tuple(operations)
    if len({(o.document,o.page,o.operation_id) for o in operations})!=len(operations):
        raise ValueError('duplicate source operation')
    by=defaultdict(list); member_owner={}
    for o in operations:
        missing=set(o.unresolved_regions); claimed=set(o.accounted_regions)
        if (not missing or missing & claimed
                or len(missing)!=len(o.unresolved_regions)
                or len(claimed)!=len(o.accounted_regions)):
            raise ValueError("inconsistent residual region accounting")
        if not o.signature or o.signature[0]!=o.document:
            raise ValueError('residual signature must preserve document provenance')
        if len(set(o.members))!=len(o.members):
            raise ValueError('duplicate atomic source member')
        for member in o.members:
            if member_owner.setdefault((o.document,o.page,member),o.operation_id)!=o.operation_id:
                raise ValueError('source member aliases distinct paint operations')
        by[o.family,o.signature,o.known_symbols].append(o)
    out=[]
    for (family,signature,labels),ops in by.items():
        ops=sorted(ops,key=lambda o:(o.document,o.page,o.operation_id))
        out.append(ResidualGroup(family,signature,labels,len(ops),sum(len(o.unresolved_regions) for o in ops),
                                 sum(o.partially_accounted for o in ops),tuple(sorted({o.page for o in ops})),tuple(ops)))
    return tuple(sorted(out,key=lambda g:(-g.wholly_unexplained_sources,-g.distinct_sources,-g.unresolved_incidences,g.family,repr(g.signature),g.known_symbols)))
