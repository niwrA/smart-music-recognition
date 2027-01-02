"""Bounded tuplet-aware polyphonic rhythm search, without pitch/export claims."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from .native_tuplets import BracketPlacement
from .native_export import TYPES
from .native_score import source_id
from .native_polyphonic_screen import _search_native_staff_voices, StaffVoicePath
from .native_hybrid import TupletGroup


@dataclass(frozen=True)
class TupletVoicePath:
    timeline: StaffVoicePath
    written: tuple[F,...]  # aligned to timeline.events; physical source unchanged
    groups: tuple[TupletGroup,...]


@dataclass(frozen=True)
class TupletVoiceSearch:
    status: str
    paths: tuple[TupletVoicePath,...]
    nodes: int


def search_native_tuplet_voices(events,placements,capacity,*,spacing,reference,max_nodes=50000,max_paths=128):
    """Enumerate one/two full voices from prepared source events and brackets.

    Group membership is a positive source hypothesis, never inferred from
    the target meter. Other voices may interleave in x but cannot interrupt
    a group's exact voice cursor. No hidden rests or nested groups.
    This is staff-local; the caller must independently verify region coverage,
    glyph roles, document identity and cross-staff onset geometry.
    """
    es=tuple(sorted(events,key=lambda e:(e.x,source_id(e))));placements=tuple(placements)
    if not es or not reference.strip() or max_nodes<2 or max_paths<2 or not placements:
        raise ValueError('prepared staff, positive group hypotheses and budget required')
    def key(e):return e.head_ids[0] if e.heads else e.rest_id
    by={key(e):e for e in es}
    if len(by)!=len(es) or None in by:raise ValueError('distinct source events required')
    staff=es[0].staff;measure=es[0].measure
    groups=set();numerals=set();paints=set();members=[]
    for p in placements:
        if (not isinstance(p,BracketPlacement) or p.staff!=staff or p.measure!=measure
                or p.numeral in numerals or set(p.halves)&paints or len(set(p.halves))!=2
                or set(p.event_glyphs)&groups or not set(p.event_glyphs)<=set(by)
                or len(p.event_glyphs)!=len(set(p.event_glyphs)) or not 2<=len(p.event_glyphs)<=2*p.actual
                or len(p.event_glyphs)!=len(p.written_options) or type(p.actual) is not int or not 2<=p.actual<=9
                or not p.normal_options or len(p.normal_options)!=len(set(p.normal_options))
                or any(type(n) is not int or not 1<=n<=8 or n==p.actual for n in p.normal_options)):
            return TupletVoiceSearch('unresolved-group-membership',(),0)
        rows=tuple(by[k] for k in p.event_glyphs)
        if any(a.x>=b.x for a,b in zip(rows,rows[1:])) or any(e.rhythm.basis=='whole-measure-rest' for e in rows):
            return TupletVoiceSearch('unresolved-group-membership',(),0)
        groups.update(p.event_glyphs);numerals.add(p.numeral);paints.update(p.halves);members.append(rows)
    # The first head is an event lookup key, not its complete physical ink.
    # Numerals and bracket paint must have an independent notation role.
    event_glyphs={h.id for e in es for h in e.heads}|{e.rest_id for e in es if e.rest_id is not None}
    event_glyphs.update(i for e in es for i in e.rhythm.flag_sources+e.rhythm.dot_sources)
    event_glyphs.update(i for e in es for h in e.heads for i in h.accidental_sources)
    event_paints={i for e in es for i in e.rhythm.primary_beams+e.rhythm.secondary_beams}
    if numerals&event_glyphs or paints&event_paints:
        return TupletVoiceSearch('unresolved-group-membership',(),0)
    nodes=0;found=[];choices=[]
    class Budget(Exception):pass
    def tick(n=1):
        nonlocal nodes
        nodes+=n
        if nodes>=max_nodes:raise Budget
    try:
        # Count all trials, including alternatives rejected by subdivision arithmetic.
        for p,rows in zip(placements,members):
            options=tuple(tuple(d for d in e.rhythm.durations if d in a)
                          for e,a in zip(rows,p.written_options))
            variants=[]
            for ds in product(*options):
                tick();unit=sum(ds,F(0))/p.actual
                if unit not in TYPES:continue
                for normal in p.normal_options:
                    tick()
                    g=p.reviewed_group(normal,unit,ds,reference=reference+' / bounded voice hypothesis')
                    variants.append((ds,g))
            if not variants:return TupletVoiceSearch('no-complete-candidate',(),nodes)
            choices.append(variants)
        for combination in product(*choices):
            tick();overrides={};written={};chains=[];ts=[]
            for rows,(ds,g) in zip(members,combination):
                chain=tuple(map(source_id,rows));chains.append(chain);ts.append(g)
                for k,d in zip(chain,ds):
                    written[k]=d;overrides[k]=(d*F(g.normal,g.actual),)
            remaining=max_nodes-nodes
            if remaining<2:raise Budget
            result=_search_native_staff_voices(es,capacity,spacing=spacing,max_nodes=remaining,
                    max_paths=max_paths,elapsed_options=overrides,source_chains=chains)
            tick(result.nodes)
            for path in result.paths:
                ws=tuple(written.get(source_id(t.event),t.duration) for t in path.events)
                found.append(TupletVoicePath(path,ws,tuple(ts)))
                if len(found)>=max_paths:raise Budget
            if result.status=='truncated':raise Budget
    except Budget:return TupletVoiceSearch('truncated',tuple(found),nodes)
    return TupletVoiceSearch('unique' if len(found)==1 else 'ambiguous' if found else 'no-complete-candidate',
                             tuple(found),nodes)


@dataclass(frozen=True)
class TupletPolyphonicScreen:
    status: str
    candidates: tuple[tuple[TupletVoicePath,...],...]
    scope_id: str
    document: str
    reference: str
    @property
    def unique(self):return self.status=='unique-polyphonic-tuplet-candidate'


def screen_native_polyphonic_tuplets(scope,replay,crossings,event_read,rest_read,matches,placements,*,
                                      capacity,spacing,reference,owned_overlaps=None,max_nodes=50000,
                                      max_paths=128,max_combinations=512):
    """Exact regional membership first; then one/two independent voices per staff.

    Bracket candidates must already identify the exclusive member subsets; no
    automatic same-column competing voice association is implied.
    """
    from math import isfinite
    from .native_tuplet_screen import _prepare_tuplet_scope
    from .native_polyphonic_screen import search_native_staff_voices
    cap=F(capacity);placements=tuple(placements)
    if not placements or cap<=0 or not reference.strip() or not isfinite(spacing) or spacing<=0 or max_combinations<2:
        raise ValueError('positive scoped candidate search required')
    def out(status,rows=()):return TupletPolyphonicScreen(status,tuple(rows),scope.id,replay.document,reference)
    status,events=_prepare_tuplet_scope(scope,replay,crossings,event_read,rest_read,tuple(matches),placements,
                                     capacity=cap,reference=reference,owned_overlaps=owned_overlaps)
    if status!='prepared':return out(status)
    choices=[]
    for staff in scope.staffs:
        es=tuple(e for e in events if e.staff==staff);ps=tuple(p for p in placements if p.staff==staff)
        if ps:
            r=search_native_tuplet_voices(es,ps,cap,spacing=spacing,reference=reference,max_nodes=max_nodes,max_paths=max_paths)
            paths=r.paths
        else:
            r=search_native_staff_voices(es,cap,spacing=spacing,max_nodes=max_nodes,max_paths=max_paths)
            paths=tuple(TupletVoicePath(p,tuple(e.duration for e in p.events),()) for p in r.paths)
        if r.status=='truncated':return out('candidate-search-truncated')
        if not paths:return out('unresolved-staff-voices')
        choices.append(paths)
    found=[]
    for n,rows in enumerate(product(*choices),1):
        if n>max_combinations:return out('candidate-search-truncated',found)
        points=[(r.timeline.staff,t.onset,t.event.x) for r in rows for t in r.timeline.events if t.event.heads]
        if any(a!=b and ((t==u and abs(x-y)>1.2*spacing) or (t<u and x-y>.35*spacing) or (t>u and y-x>.35*spacing))
               for j,(a,t,x) in enumerate(points) for b,u,y in points[j+1:]):continue
        found.append(rows)
    return out('unique-polyphonic-tuplet-candidate' if len(found)==1 else 'ambiguous' if found else 'unresolved-parallel-onset-geometry',found)
