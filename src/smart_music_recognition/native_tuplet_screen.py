"""Exact bounded tuplet rhythm candidates from separate positive geometry.

No missing beat creates a tuplet. Ratio options are supplied independently
from placement; exact capacity may eliminate options but never adds one.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite
from .native_tuplets import BracketPlacement
from .native_hybrid import TupletGroup
from .native_export import TYPES
from .native_rhythm_screen import _prepare_scope
from .native_owned_overlap import foreign_overlap_members


@dataclass(frozen=True)
class TupletTiming:
    written: tuple[F,...]
    elapsed: tuple[F,...]
    groups: tuple[TupletGroup,...]


@dataclass(frozen=True)
class TupletStaffScreen:
    staff: int
    events: tuple
    paths: tuple[TupletTiming,...]
    status: str


@dataclass(frozen=True)
class TupletMeasureScreen:
    status: str
    staffs: tuple[TupletStaffScreen,...]
    reference: str
    scope_id: str
    document: str
    @property
    def unique(self):
        return self.status=='unique-tuplet-candidate'


def _event_id(e):
    return e.head_ids[0] if e.heads else e.rest_id


def _decode(staff,events,placements,cap,reference,max_nodes,max_paths):
    """Bounded depth-first search; budget includes unsuccessful group trials."""
    events=tuple(sorted(events,key=lambda e:e.x)); ids=tuple(map(_event_id,events))
    def result(status,paths=()):
        return TupletStaffScreen(staff,events,tuple(paths),status)
    if not events or any(a.x>=b.x for a,b in zip(events,events[1:])) or len(set(ids))!=len(ids):
        return result('unresolved-order')
    # Beam membership cannot be truncated or skipped across a competing event.
    beams={}
    for i,e in enumerate(events):
        members=dict(e.rhythm.primary_members)
        for b in e.rhythm.primary_beams:
            if b not in members or (b in beams and beams[b][0]!=members[b]):
                return result('unresolved-beam-scope')
            beams.setdefault(b,(members[b],[]))[1].append(i)
    for members,ix in beams.values():
        if len(ix)<2 or ix!=list(range(ix[0],ix[-1]+1)) or tuple(events[i].stem for i in ix)!=members:
            return result('unresolved-beam-scope')
    starts={};used=set()
    for p in placements:
        if not p.event_glyphs or p.event_glyphs[0] not in ids:
            return result('unresolved-tuplet-membership')
        i=ids.index(p.event_glyphs[0]); end=i+len(p.event_glyphs)
        if (ids[i:end]!=p.event_glyphs or used.intersection(p.event_glyphs)
                or len(p.written_options)!=end-i or not 2<=end-i<=2*p.actual
                or any(e.rhythm.basis=='whole-measure-rest' for e in events[i:end])):
            return result('unresolved-tuplet-membership')
        starts[i]=p;used.update(p.event_glyphs)
    if any(e.rhythm.basis=='whole-measure-rest' for e in events) and (
            len(events)!=1 or events[0].rhythm.durations!=(cap,)):
        return result('unresolved-whole-rest-scope')
    nodes=0; found=[]
    class Budget(Exception):pass
    def tick():
        nonlocal nodes
        nodes+=1
        if nodes>max_nodes:raise Budget
    # Enumerate local written values using iterative stacks; no recursion depth
    # tied to input size. Preserve written and elapsed values independently.
    def variants(options):
        stack=[(0,())]
        while stack:
            tick();i,ds=stack.pop()
            if i==len(options):yield ds;continue
            for d in options[i]:stack.append((i+1,ds+(d,)))
    stack=[(0,cap,(),(),())]
    try:
        while stack:
            tick();i,remaining,ws,es,gs=stack.pop()
            if i==len(events):
                if remaining==0:
                    found.append(TupletTiming(ws,es,gs))
                    if len(found)>=max_paths:raise Budget
                continue
            p=starts.get(i)
            if p is None:
                for d in events[i].rhythm.durations:
                    if 0<d<=remaining:stack.append((i+1,remaining-d,ws+(d,),es+(d,),gs))
                continue
            count=len(p.event_glyphs)
            opts=[tuple(d for d in e.rhythm.durations if d in original)
                  for e,original in zip(events[i:i+count],p.written_options)]
            for ds in variants(opts):
                unit=sum(ds,F(0))/p.actual
                if unit not in TYPES:continue
                for normal in p.normal_options:
                    tick();elapsed=tuple(d*F(normal,p.actual) for d in ds);total=sum(elapsed,F(0))
                    if total<=remaining:
                        g=p.reviewed_group(normal,unit,ds,reference=reference+' / bounded timing hypothesis')
                        stack.append((i+count,remaining-total,ws+ds,es+elapsed,gs+(g,)))
    except Budget:return result('truncated',found)
    return result('unique' if len(found)==1 else 'ambiguous' if found else 'no-complete-candidate',found)


def _prepare_tuplet_scope(scope,replay,crossings,event_read,rest_read,matches,placements,*,capacity,reference,owned_overlaps,_confirmed_text=()):
    """Independent source/paint accounting shared by bounded tuplet searches."""
    if any(not isinstance(p,BracketPlacement) for p in placements):return 'unresolved-tuplet-placement',()
    glyphs=[p.numeral for p in placements];paints=[i for p in placements for i in p.halves]
    if (len(set(glyphs))!=len(glyphs) or len(set(paints))!=len(paints)
            or any(not isinstance(p,BracketPlacement) or (p.scope_id,p.measure)!=(scope.id,scope.measure)
                   or p.document!=replay.document or p.staff not in scope.staffs or len(p.halves)!=2 or type(p.actual) is not int
                   or not 2<=p.actual<=9 or not p.normal_options or len(set(p.normal_options))!=len(p.normal_options)
                   or any(type(n) is not int or not 1<=n<=8 or n==p.actual for n in p.normal_options)
                   for p in placements)):
        return 'unresolved-tuplet-placement',()
    status,events=_prepare_scope(scope,replay,crossings,event_read,rest_read,matches,capacity=capacity,
                           reference=reference,owned_overlaps=owned_overlaps,tuplet_numerals=glyphs,_confirmed_text=_confirmed_text)
    if status!='prepared':return status,()
    foreign=foreign_overlap_members(scope,replay,owned_overlaps)
    members={m for op in replay.inventory for m in op.members if m not in foreign}
    if not {f'paint:{i}' for i in paints}<=members or set(paints)&{
            b for e in events for b in e.rhythm.primary_beams+e.rhythm.secondary_beams}:
        return 'unresolved-bracket-source-membership',()
    return 'prepared',events


def _screen_native_tuplet_measure(scope,replay,crossings,event_read,rest_read,matches,placements,*,
                                  capacity,spacing,reference,owned_overlaps=None,max_nodes=100000,max_paths=128,_confirmed_text=()):
    """Provisional one-voice-per-staff screen with paired-bracket placements.

    Caller supplies exclusive, source-derived placements, not reference notes.
    All tuplet glyphs and bracket paints must occur in the same complete replay.
    Additional/nested/competing brackets or unrecognized rhythms must abstain.
    A unique result is still conditional on the supplied geometric placements,
    meter, and ratio alternatives, and is not an approved transcription.
    """
    cap=F(capacity); placements=tuple(placements);matches=tuple(matches)
    if (not reference.strip() or cap<=0 or not isfinite(spacing) or spacing<=0
            or max_nodes<2 or max_paths<2 or not placements):
        raise ValueError('positive scope, bounded search and bracket evidence required')
    def unresolved(status,rows=()):return TupletMeasureScreen(status,tuple(rows),reference,scope.id,replay.document)
    status,events=_prepare_tuplet_scope(scope,replay,crossings,event_read,rest_read,matches,placements,
                                         capacity=cap,reference=reference,owned_overlaps=owned_overlaps,_confirmed_text=_confirmed_text)
    if status!='prepared':return unresolved(status)
    rows=tuple(_decode(i,[e for e in events if e.staff==i],[p for p in placements if p.staff==i],
                       cap,reference,max_nodes,max_paths) for i in scope.staffs)
    if any(r.status!='unique' for r in rows):return unresolved('unresolved-staff-tuplet-rhythm',rows)
    points=[]
    for r in rows:
        onset=F(0)
        for e,d in zip(r.events,r.paths[0].elapsed):
            if e.heads:points.append((r.staff,onset,e.x))
            onset+=d
    for j,(a,t,x) in enumerate(points):
        for b,u,y in points[j+1:]:
            if a!=b and ((t==u and abs(x-y)>1.2*spacing) or (t<u and x-y>.35*spacing) or (t>u and y-x>.35*spacing)):
                return unresolved('unresolved-parallel-onset-geometry',rows)
    return TupletMeasureScreen('unique-tuplet-candidate',rows,reference,scope.id,replay.document)


def screen_native_tuplet_measure(scope,replay,crossings,event_read,rest_read,matches,placements,*,
                                  capacity,spacing,reference,owned_overlaps=None,max_nodes=100000,max_paths=128):
    """Public bracket screen: no caller-supplied unknown-text exclusions."""
    return _screen_native_tuplet_measure(scope,replay,crossings,event_read,rest_read,matches,placements,
                              capacity=capacity,spacing=spacing,reference=reference,owned_overlaps=owned_overlaps,
                              max_nodes=max_nodes,max_paths=max_paths)
