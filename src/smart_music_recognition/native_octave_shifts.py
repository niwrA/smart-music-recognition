"""Reviewed native octave-line evidence and continuous system state.

A label and an actual thin dashed line (or short edge/hook line)
must both be present. Continuation markers never initiate a transposition.
Do not use these candidates to clear visual residuals until their sounding
pitch interpretation and source ownership are independently verified.
"""
from dataclasses import dataclass
from math import isfinite
from .glyph_evidence import GlyphKey


@dataclass(frozen=True)
class OctaveLaneProfile:
    part_id: str
    staff_index: int
    start_key: GlyphKey
    continuation_keys: tuple[GlyphKey,...]
    octaves: int
    reviewed_through: int
    reference: str

    def __post_init__(self):
        if (not self.part_id or type(self.staff_index) is not int or self.staff_index<0
                or self.octaves not in (-2,-1,1,2) or not self.reference.strip()
                or self.reviewed_through<1 or not self.continuation_keys
                or any(k.document!=self.start_key.document for k in self.continuation_keys)):
            raise ValueError('reviewed document-local octave identities and staff lane required')


@dataclass(frozen=True)
class OctaveStroke:
    source: str
    points: tuple[tuple[float,float],tuple[float,float]]
    width: float
    dash: tuple[float,...] = ()

    def __post_init__(self):
        if (not self.source or len(self.points)!=2 or any(len(p)!=2 for p in self.points)
                or not all(isfinite(x) for p in self.points for x in p)
                or not isfinite(self.width) or self.width<=0
                or any(not isfinite(x) or x<=0 for x in self.dash)):
            raise ValueError('finite source stroke required')


@dataclass(frozen=True)
class OctaveSegment:
    document: str
    page: int
    system: int
    part_id: str
    staff_index: int
    staff: int
    label_ids: tuple[int,...]
    line_source: str
    hook_source: str | None
    continuation: bool
    octaves: int
    x_start: float
    x_end: float
    head_ids: tuple[int,...]
    closed: bool


def read_native_octave_segments(profile,glyphs,strokes,scopes,staves,anchors,*,page,document):
    """Recognize positive per-system fragments from a reviewed earlier lane.

    The caller supplies real dashed stroke metadata, not inferred dash
    patterns from a bounding box. A note group must independently anchor
    the label, and either a unique end hook or the right staff edge must
    account for the line ending. No source glyph becomes a pitch by itself.
    """
    gs,strokes,scopes,anchors=map(tuple,(glyphs,strokes,scopes,anchors))
    if (document!=profile.start_key.document or page<=profile.reviewed_through
            or any(g.page!=page or g.key.document!=document for g in gs)
            or len({g.operation_id for g in gs})!=len(gs)
            or len({s.source for s in strokes})!=len(strokes)
            or any(s.page!=page for s in scopes) or any(a.page!=page for a in anchors)):
        raise ValueError('same document and independently held-out page required')
    source_keys={profile.start_key,*profile.continuation_keys}
    candidates=[]
    for system in sorted({s.system for s in scopes}):
        rows=[s for s in scopes if s.system==system and s.part_id==profile.part_id]
        if not rows or len({s.staffs for s in rows})!=1 or len(rows[0].staffs)<=profile.staff_index:
            continue
        i=rows[0].staffs[profile.staff_index];staff=staves[i];u=staff.spacing
        if not isfinite(u) or u<=0:raise ValueError('positive spacing required')
        def lane(g):
            if g.key not in source_keys or not g.outline_box:return False
            l,t,r,b=g.outline_box
            gap=(b-staff.bottom) if profile.octaves<0 else (staff.top-t)
            return staff.left<=l<r<=staff.right and .1*u<=gap<=9*u and .8*u<=b-t<=3*u
        local=sorted((g for g in gs if lane(g)),key=lambda g:g.origin[0])
        groups=[]
        for j,g in enumerate(local):
            if g.key==profile.start_key:groups.append(((g,),False))
            run=tuple(local[j:j+len(profile.continuation_keys)])
            if tuple(q.key for q in run)==profile.continuation_keys:
                if all(-.4*u<=b.outline_box[0]-a.outline_box[2]<=.35*u
                       and abs(b.outline_box[3]-a.outline_box[3])<=.25*u for a,b in zip(run,run[1:])):
                    groups.append((run,True))
        for group,continuation in groups:
            l=min(g.outline_box[0] for g in group);r=max(g.outline_box[2] for g in group)
            t=min(g.outline_box[1] for g in group);b=max(g.outline_box[3] for g in group)
            # The horizontal segment aligns with the outside edge of text.
            y=b if profile.octaves<0 else t
            starts=[a for a in anchors if a.staff==i and a.kind=='ordinary'
                    and l-.5*u<=a.centre_x<=r+(2*u if continuation else .5*u)]
            if len(starts)!=1:continue
            a=starts[0]
            if continuation and (a.measure!=min(s.measure for s in rows)
                    or any(v.staff==i and v.centre_x<a.centre_x for v in anchors)):
                continue
            lines=[]
            for st in strokes:
                (x,v),(z,w)=sorted(st.points)
                if (abs(v-w)>.05*u or abs(v-y)>.3*u or not -.1*u<=x-r<=.5*u
                        or not .7*u<=z-x or z>staff.right+.3*u
                        or not .025*u<=st.width<=.18*u):continue
                dashed=(len(st.dash)==2 and all(.25*u<=d<=1.5*u for d in st.dash)
                        and max(st.dash)/min(st.dash)<=1.4)
                short=not st.dash and z-x<=2.5*u
                if not dashed and not short:continue
                hooks=[]
                for h in strokes:
                    if h.source==st.source or h.dash or abs(h.width-st.width)>.05*u:continue
                    (hx,hy),(qx,qy)=h.points
                    if abs(hx-qx)>.05*u or abs(hx-z)>.2*u:continue
                    near,far=sorted((hy,qy),key=lambda p:abs(p-v))
                    towards=(v-far) if profile.octaves<0 else (far-v)
                    if abs(near-v)<=.2*u and .5*u<=towards<=1.6*u:hooks.append(h)
                if len(hooks)>1:continue
                if not hooks and abs(z-staff.right)>1.2*u:continue
                if z<a.centre_x:continue
                lines.append((st,hooks[0] if hooks else None,z))
            if len(lines)!=1:continue
            st,hook,z=lines[0]
            candidates.append(OctaveSegment(document,page,system,profile.part_id,profile.staff_index,i,
                tuple(g.operation_id for g in group),st.source,hook.source if hook else None,
                continuation,profile.octaves,a.centre_x,z,a.head_ids,hook is not None))
    # A painted source can support only one segment.
    from collections import Counter
    counts=Counter(x for c in candidates for x in [*(f'glyph:{i}' for i in c.label_ids),c.line_source]+([c.hook_source] if c.hook_source else []))
    return tuple(c for c in candidates
                 if all(counts[x]==1 for x in [*(f'glyph:{i}' for i in c.label_ids),c.line_source]+([c.hook_source] if c.hook_source else [])))


@dataclass(frozen=True)
class OctaveChainRead:
    resolved: tuple[tuple[OctaveSegment,...],...]
    unresolved: tuple[OctaveSegment,...]


def resolve_octave_chains(segments,*,systems):
    """Resolve only complete start-to-hook chains over explicit ordered systems.

    A short solid edge fragment is pending until a subsequent continuation
    resolves it. A gap or unexpected start terminates the prior unresolved chain; a
    parenthesized label is never interpreted as an implicit new start.
    """
    segments=tuple(segments);systems=tuple(systems)
    if (len(set(systems))!=len(systems) or any(not (b==(a[0],a[1]+1) or b==(a[0]+1,0)) for a,b in zip(systems,systems[1:]))
            or any((s.page,s.system) not in systems for s in segments)
            or len({(s.document,s.page,s.line_source) for s in segments})!=len(segments)
            or any(s.closed!=(s.hook_source is not None) or s.x_end<s.x_start for s in segments)):
        raise ValueError('explicit unique system sequence and source fragments required')
    conflicting=set()
    for j,a in enumerate(segments):
        for b in segments[j+1:]:
            if ((a.document,a.page,a.system,a.part_id,a.staff_index)==(b.document,b.page,b.system,b.part_id,b.staff_index)
                    and max(a.x_start,b.x_start)<=min(a.x_end,b.x_end)):
                conflicting.update((a,b))
    resolved=[];unresolved=list(conflicting)
    segments=tuple(s for s in segments if s not in conflicting)
    lanes=sorted({(s.document,s.part_id,s.staff_index,s.octaves) for s in segments})
    for lane in lanes:
        pending=[]
        for p,sys in systems:
            ss=sorted((s for s in segments if (s.document,s.part_id,s.staff_index,s.octaves)==lane
                       and (s.page,s.system)==(p,sys)),key=lambda s:s.x_start)
            if any(a.x_end>=b.x_start for a,b in zip(ss,ss[1:])):
                unresolved.extend(pending+ss);pending=[];continue
            if pending and (not ss or not ss[0].continuation):
                unresolved.extend(pending);pending=[]
            for j,s in enumerate(ss):
                if s.continuation:
                    if not pending or j!=0:unresolved.append(s);continue
                elif pending:
                    unresolved.extend(pending);pending=[]
                pending.append(s)
                if s.closed:
                    resolved.append(tuple(pending));pending=[]
        unresolved.extend(pending)
    return OctaveChainRead(tuple(resolved),tuple(unresolved))


@dataclass(frozen=True)
class OctavePitchCandidate:
    document: str
    page: int
    staff: int
    head_id: int
    written: object
    sounding: object
    octaves: int
    segment: OctaveSegment


def octave_pitch_candidates(read,anchors,pitches,*,document):
    """Project sounding pitch separately from written pitch on resolved lines.

    Inputs are independently placed ordinary note-group anchors and spelled
    written pitches keyed by (page, head ID). A partial or conflicting head
    group is not rewritten. This API never asserts that notes outside the
    resolved lines are untransposed, and does not change an export.
    """
    from dataclasses import replace
    from .pitch_context import Pitch
    anchors=tuple(anchors)
    keys=[(a.page,i) for a in anchors for i in a.head_ids]
    if (len(set(keys))!=len(keys) or any(not isinstance(p,Pitch) for p in pitches.values())
            or any(s.document!=document for ch in read.resolved for s in ch)):
        raise ValueError('distinct same-document written head evidence required')
    out=[]
    for chain in read.resolved:
        for seg in chain:
            local=[a for a in anchors if a.page==seg.page and a.staff==seg.staff
                   and a.kind=='ordinary' and seg.x_start<=a.centre_x<=seg.x_end]
            if not any(a.head_ids==seg.head_ids and a.centre_x==seg.x_start for a in local):
                continue
            for a in local:
                if not all((a.page,i) in pitches for i in a.head_ids):continue
                for i in a.head_ids:
                    p=pitches[a.page,i]
                    out.append(OctavePitchCandidate(document,a.page,a.staff,i,p,
                        replace(p,octave=p.octave+seg.octaves),seg.octaves,seg))
    from collections import Counter
    counts=Counter((c.page,c.head_id) for c in out)
    return tuple(c for c in out if counts[c.page,c.head_id]==1)
