"""Conservative source-level whole-head stacks and small slashed grace groups.

No size-based timing inference: small notes may be cue notes, and two
adjacent whole-head stacks can be separate voices or a displaced chord.
A later reviewed interpretation can admit a zero-time grace event.
"""
from dataclasses import dataclass
from fractions import Fraction
from statistics import median
from math import isfinite
from .native_events import NativeEvent
from .native_score import source_id

@dataclass(frozen=True)
class WholeStack:
    page: int
    staff: int
    measure: int
    head_ids: tuple[int,...]
    x: float
    box: tuple[float,float,float,float]
    steps: tuple[int,...]

@dataclass(frozen=True)
class WideLedgerStackLink:
    left: tuple[int,...]
    right: tuple[int,...]
    anchor_heads: tuple[int,int]
    ledger_sources: tuple[str,...]

@dataclass(frozen=True)
class WholeStackRead:
    stacks: tuple[WholeStack,...]
    adjacent_stacks: tuple[tuple[tuple[int,...],tuple[int,...]],...]
    unresolved_heads: tuple[int,...]
    wide_ledger_links: tuple[WideLedgerStackLink,...] = ()

def propose_whole_stacks(heads,staves,*,page):
    """Propose same-column unstemmed whole-head membership, not voice/time.

    A displaced second can cause adjacent horizontal stacks; retain a
    separate relation for review rather than silently merging or splitting.
    """
    es=tuple(heads)
    if any(h.match.page!=page for h in es) or len({h.match.operation_id for h in es})!=len(es):
        raise ValueError("distinct same-page heads required")
    grouped={};unresolved=[]
    for h in es:
        if h.match.preferred!="notehead.whole":continue
        p=h.position
        if p is None or p.measure is None or p.stems or h.match.box is None or h.match.status!="preferred":
            unresolved.append(h.match.operation_id);continue
        grouped.setdefault((p.staff,p.measure),[]).append(h)
    stacks=[];relations=[];wide=[]
    by={h.match.operation_id:h for h in es}
    for (i,m),hs in sorted(grouped.items()):
        s=staves[i].spacing
        rows=[]
        for h in sorted(hs,key=lambda h:(h.match.box[0],h.position.step)):
            if rows and h.match.box[0]-rows[-1][0].match.box[0]<=.18*s:rows[-1].append(h)
            else:rows.append([h])
        local=[]
        for row in rows:
            steps=tuple(sorted(h.position.step for h in row))
            if len(set(steps))!=len(steps):
                unresolved.extend(h.match.operation_id for h in row);continue
            boxes=[h.match.box for h in row]
            box=(min(x[0] for x in boxes),min(x[1] for x in boxes),max(x[2] for x in boxes),max(x[3] for x in boxes))
            ids=tuple(h.match.operation_id for h in sorted(row,key=lambda h:h.position.step))
            local.append(WholeStack(page,i,m,ids,median(b[0] for b in boxes),box,steps))
        # Near-touching stacks with a diatonic second at the boundary can be
        # displaced chord members OR independent simultaneous whole voices.
        for a,b in zip(local,local[1:]):
            if -.2*s<=b.box[0]-a.box[2]<=.55*s and min(abs(x-y) for x in a.steps for y in b.steps)==1:
                relations.append((a.head_ids,b.head_ids))
                # Stronger evidence: a positively placed, extended ledger
                # is shared by adjacent heads in the two displaced columns.
                # Preserve the physical pair and exact stroke identities.
                links=[]
                for x in a.head_ids:
                    for y in b.head_ids:
                        h,j=by[x],by[y]
                        if abs(h.position.step-j.position.step)!=1:continue
                        l={r.source:r for r in h.position.ledgers if r.x1-r.x0>3.4*s}
                        r={r.source:r for r in j.position.ledgers if r.x1-r.x0>3.4*s}
                        shared=tuple(sorted(k for k in l.keys()&r.keys() if l[k]==r[k]
                             and l[k].x0<=min(h.match.box[0],j.match.box[0])
                             and l[k].x1>=max(h.match.box[2],j.match.box[2])))
                        if shared:links.append((x,y,shared))
                if len(links)==1:
                    x,y,src=links[0];wide.append(WideLedgerStackLink(a.head_ids,b.head_ids,(x,y),src))
        stacks.extend(local)
    return WholeStackRead(tuple(stacks),tuple(relations),tuple(sorted(unresolved)),tuple(wide))

@dataclass(frozen=True)
class ReviewedWholeGroup:
    head_ids: tuple[int,...]
    reference: str
    def __post_init__(self):
        if len(self.head_ids)<2 or len(set(self.head_ids))!=len(self.head_ids) or not self.reference.strip():
            raise ValueError("reviewed exclusive whole-head chord group required")

@dataclass(frozen=True)
class GraceProposal:
    source: str
    head_ids: tuple[int,...]
    staff: int
    measure: int
    scale_ratio: float
    slash_sources: tuple[str,...]
    flag_sources: tuple[int,...]
    anchors: tuple[str,...]
    written_options: tuple[Fraction,...]
    status: str
    scale_reference: str

def propose_grace_groups(events,heads,rules,staves,*,normal_em_height,scale_reference):
    """Detect small filled stem groups, slash and prospective same-staff anchor.

    normal_em_height is an independently calibrated normal head size per
    staff, not the current group's size. A slash is supported by a diagonal
    rule crossing the stem near its flag-side endpoint. Bbox geometry alone
    cannot establish slash direction, slash absence, performed duration, or
    whether the nearby regular event is the intended attachment.
    """
    es=tuple(events);heads=tuple(heads);rules=tuple(rules)
    if not scale_reference.strip() or any(not isfinite(s) or s<=0 for s in normal_em_height.values()):
        raise ValueError("independent normal scale required")
    by={(h.match.page,h.match.operation_id):h for h in heads}
    if len(by)!=len(heads) or len({source_id(e) for e in es})!=len(es) or len({r.source for r in rules})!=len(rules):
        raise ValueError("distinct source inventory required")
    small={};ratios={}
    for e in es:
        if not e.heads or e.measure is None or e.staff not in normal_em_height:continue
        hs=[by.get((e.page,k)) for k in e.head_ids]
        if any(h is None for h in hs):continue
        rs=[h.match.occurrence.em_height/normal_em_height[e.staff] for h in hs]
        if min(rs)<.8:
            small[source_id(e)]=(e,hs);ratios[source_id(e)]=median(rs)
    out=[]
    for key,(e,hs) in small.items():
        s=staves[e.staff].spacing;ratio=ratios[key]
        ss=[h.match.occurrence.em_height/normal_em_height[e.staff] for h in hs]
        stem=next((r for r in rules if r.source==e.stem),None)
        slash=[]
        if stem and e.direction in ("up","down"):
            x=(stem.x0+stem.x1)/2;y=stem.y0 if e.direction=="up" else stem.y1
            for r in rules:
                w=r.x1-r.x0;h=r.y1-r.y0
                if (.3*s<=w<=1.5*s and .3*s<=h<=1.5*s and .35<=h/w<=2.8
                    and r.thickness<=.2*s and r.x0+.05*s<x<r.x1-.05*s
                    and r.y0-.2*s<=y<=r.y1+.2*s):
                    slash.append(r.source)
        regular=sorted((a for a in es if a.page==e.page and a.staff==e.staff and a.measure==e.measure
                    and a.heads and source_id(a) not in small and e.x<a.x<=e.x+4*s),key=lambda a:a.x)
        anchors=tuple(source_id(a) for a in regular if a.x<=regular[0].x+.25*s) if regular else ()
        # Small + shared stem + positive flag + slash + following regular
        # event; no duration closure is used to establish grace evidence.
        positive=(all(.40<=x<=.78 for x in ss) and max(ss)-min(ss)<=.04
                  and stem is not None and all(h.match.preferred=="notehead.filled" and h.match.status=="preferred"
                      and h.position is not None and (h.position.staff,h.position.measure)==(e.staff,e.measure)
                      and len(h.position.stems)==1 and h.position.stems[0].rule.source==e.stem
                      and h.position.stems[0].direction==e.direction for h in hs)
                  and e.rhythm.basis=="flag" and len(e.rhythm.flag_sources)==1 and len(slash)==1
                  and bool(anchors) and not e.rhythm.conflicts)
        out.append(GraceProposal(key,e.head_ids,e.staff,e.measure,ratio,tuple(slash),
                        e.rhythm.flag_sources,anchors,e.rhythm.durations,
                        "slashed-grace-candidate" if positive else "unresolved-small-note",scale_reference))
    return tuple(out)

def resolve_ornamented_parallel(events,ownership,*,proposals,grace_links=(),regular_small_sources=(),review_reference,**kwargs):
    """Fence all observed small-note hypotheses before rhythmic decoding.

    Reviewed cue/regular decisions are explicit. A geometric grace
    candidate is never promoted solely because a measure otherwise fits.
    """
    from .native_score import resolve_native_parallel,NativeParallelRead
    es=tuple(events);proposals=tuple(proposals);links=tuple(grace_links);regular=tuple(regular_small_sources)
    by={p.source:p for p in proposals}
    if (not review_reference.strip() or len(by)!=len(proposals)
        or not set(by)<={source_id(e) for e in es}
        or len(set(regular))!=len(regular) or len({g.source for g in links})!=len(links)
        or set(regular)&{g.source for g in links}
        or not (set(regular)|{g.source for g in links})<=set(by)):
        raise ValueError("explicit small-note review scope required")
    if set(by)!=set(regular)|{g.source for g in links}:
        return NativeParallelRead("unresolved-small-note",None,None,())
    for g in links:
        p=by[g.source]
        if (g.anchor not in p.anchors or g.written_duration not in p.written_options
                or g.slash and (p.status!="slashed-grace-candidate" or tuple(g.slash_sources)!=p.slash_sources)
                or not g.slash and p.slash_sources):
            raise ValueError("grace link conflicts with observed evidence")
    return resolve_native_parallel(es,ownership,grace_links=links,**kwargs)

@dataclass(frozen=True)
class OnsetHypothesis:
    columns: tuple[tuple[str,...],...]
    displaced_pairs: tuple[tuple[str,str],...]

def propose_displaced_onsets(events,stack_read,*,spacing,excluded_graces=(),max_hypotheses=16):
    """Enumerate ordinary near-x columns and nearby displaced-stack merges.

    Input events are already grouped from reviewed stack membership; this
    function does not choose between merging a chord and separate voices.
    Excluded grace identities are an explicit provisional interpretation.
    A merge may not jump over another timed column; no timeline fit is used.
    """
    from .native_score import propose_onset_columns
    es=tuple(events);excluded=set(excluded_graces)
    if max_hypotheses<1 or not excluded<={source_id(e) for e in es}:
        raise ValueError("valid grace exclusion and bounded search required")
    es=tuple(e for e in es if source_id(e) not in excluded)
    by={source_id(e):e for e in es}
    if len(by)!=len(es):raise ValueError("distinct events required")
    cols=propose_onset_columns(es,spacing)
    if cols is None:return ()
    headset={frozenset(e.head_ids):source_id(e) for e in es if e.heads}
    pairs=[]
    for a,b in stack_read.adjacent_stacks:
        x=headset.get(frozenset(a));y=headset.get(frozenset(b))
        if not x or not y:continue
        if (by[x].page,by[x].staff,by[x].measure)!=(by[y].page,by[y].staff,by[y].measure):continue
        pairs.append((x,y))
    paths=[OnsetHypothesis(cols,())]
    for pair in pairs:
        nxt=list(paths)
        for h in paths:
            a=next((i for i,c in enumerate(h.columns) if pair[0] in c),None)
            b=next((i for i,c in enumerate(h.columns) if pair[1] in c),None)
            if a is None or b!=a+1:continue
            merged=h.columns[:a]+(h.columns[a]+h.columns[b],)+h.columns[b+1:]
            cand=OnsetHypothesis(merged,h.displaced_pairs+(pair,))
            if cand not in nxt:nxt.append(cand)
            if len(nxt)>max_hypotheses:return ()  # bounded abstention
        paths=nxt
    return tuple(paths)
