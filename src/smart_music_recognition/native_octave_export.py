"""Reviewed native octave-line MusicXML planning, separate from recognition.

A complete, independently reviewed source chain and exact affected note-head
inventory are mandatory. The bounded bridge refuses gaps, partial spans,
multi-voice shifted staffs and incompatible written pitch evidence.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from .native_octave_shifts import OctaveSegment,OctavePitchCandidate,resolve_octave_chains
from .pitch_context import Pitch


@dataclass(frozen=True)
class HybridOctaveSpan:
    segments: tuple[OctaveSegment,...]
    pitches: tuple[OctavePitchCandidate,...]
    reference: str


@dataclass(frozen=True)
class OctaveDirection:
    staff: int  # part-local 1-based MusicXML staff
    shift_type: str
    size: int
    placement: str


@dataclass(frozen=True)
class OctaveExportPlan:
    shifts: dict
    before: dict
    after: dict
    glyph_sources: frozenset
    stroke_sources: frozenset


def plan_octave_export(part):
    """Build exact event-key plan; never alter written HybridEvent pitches.

    The reviewed reference attests complete line coverage, including the
    final affected note group. Both ends of every line must be in the
    exported run. No notes are shifted outside the explicit inventory.
    """
    from .native_hybrid import timing_rows
    shifts={};before={};after={};glyphs=set();strokes=set()
    spans=tuple(part.octave_spans)
    if not spans:return OctaveExportPlan(shifts,before,after,frozenset(),frozenset())
    ms=tuple(part.measures)
    if not ms or any(len(m.scope.staffs)!=len(part.clefs) for m in ms):raise ValueError('octave spans require a complete reviewed measure run')
    try:nums=[int(m.number) for m in ms]
    except (ValueError,TypeError):raise ValueError('octave spans require consecutive numeric measure identities')
    if any(b!=a+1 for a,b in zip(nums,nums[1:])):
        raise ValueError('octave export cannot cross a missing measure')
    cap=F(4*part.meter[0],part.meter[1])
    rows=[timing_rows(m,cap)[0] for m in ms]
    occupied={};head_sources=set()
    for m in ms:
        _,ids=timing_rows(m,cap)
        head_sources.update((m.document,m.scope.page,i) for i in ids)
    for span in spans:
        if (not isinstance(span,HybridOctaveSpan) or not span.reference.strip()
                or not span.segments or not span.pitches):
            raise ValueError('reviewed complete octave chain and head inventory required')
        segs=span.segments
        if any(not isinstance(s,OctaveSegment) for s in segs):raise ValueError('physical octave segments required')
        first=segs[0]
        system_keys=tuple((s.page,s.system) for s in segs)
        read=resolve_octave_chains(segs,systems=system_keys)
        if read.resolved!=(segs,) or read.unresolved:
            raise ValueError('octave chain has incomplete or conflicting boundaries')
        if (first.part_id!=part.id or not 0<=first.staff_index<len(part.clefs)
                or first.octaves not in (-2,-1,1,2)
                or any(s.document!=first.document or s.part_id!=part.id or
                       s.staff_index!=first.staff_index or s.octaves!=first.octaves for s in segs)
                or any(m.document!=first.document for m in ms)):
            raise ValueError('octave chain belongs to a different source staff or document')
        bysystem=dict(zip(system_keys,segs))
        pp={}
        for c in span.pitches:
            if (not isinstance(c,OctavePitchCandidate) or not isinstance(c.written,Pitch)
                    or not isinstance(c.sounding,Pitch)):raise ValueError('spelled octave pitch evidence required')
            key=(c.page,c.head_id)
            if (c.document!=first.document
                    or c.segment not in segs or c.page!=c.segment.page or c.staff!=c.segment.staff
                    or c.octaves!=first.octaves or key in pp
                    or (c.sounding.letter,c.sounding.octave,c.sounding.alter)
                    !=(c.written.letter,c.written.octave+c.octaves,c.written.alter)):
                raise ValueError('incompatible or duplicate octave head evidence')
            pp[key]=c
        # Flatten the targeted staff only; primary voice must independently
        # cover the entire staff timeline. Other staffs/voices are untouched.
        lane=[]
        for j,(m,rs) in enumerate(zip(ms,rows)):
            staff=m.scope.staffs[first.staff_index]
            loc=(m.scope.page,m.scope.system)
            seg=bysystem.get(loc)
            if not seg:continue
            if (seg.staff!=staff or m.scope.part_id!=part.id
                    or any(e.voice!=1 for e in m.events if e.staff==staff)):
                raise ValueError('shifted staff is not a single exclusive physical voice')
            for i,t,d,e,_ in rs:
                if i==staff:lane.append((j,m,t,d,e,seg))
        selected=[k for k,(_,m,_,_,e,_) in enumerate(lane)
                  if any((m.scope.page,i) in pp for i in e.glyphs[:len(e.pitches)])]
        if not selected:raise ValueError('no octave heads in selected measure run')
        a,b=selected[0],selected[-1]
        used=set();per_segment={};keys=[]
        for j,m,t,d,e,seg in lane[a:b+1]:
            key=(m.number,e.glyphs[0]);keys.append(key)
            if key in occupied:raise ValueError('overlapping octave-shift intervals')
            if e.slash:raise ValueError('unsupported rhythmic slash inside octave line')
            if not e.pitches:continue
            ids=e.glyphs[:len(e.pitches)];refs={(m.scope.page,i) for i in ids}
            if not refs<=set(pp):raise ValueError('unreviewed or partial pitched event within octave span')
            for i,p in zip(ids,e.pitches):
                c=pp[m.scope.page,i]
                if (c.segment!=seg or (p.letter,p.octave)!=(c.written.letter,c.written.octave)
                        or c.written.alter is not None and p.alter!=c.written.alter
                        or not 0<=p.octave+first.octaves<=9):
                    raise ValueError('written pitch contradicts octave source evidence')
            used.update(refs)
            per_segment.setdefault(seg,tuple(ids))
            shifts[key]=first.octaves
        if used!=set(pp) or set(per_segment)!=set(segs):
            raise ValueError('partial octave chain or missing physical head evidence')
        if any(set(per_segment[s])!=set(s.head_ids) for s in segs):
            raise ValueError('first shifted event does not match the reviewed segment anchor')
        for k in keys:occupied[k]=span
        start,stop=keys[0],keys[-1]
        if start in before or stop in after:raise ValueError('competing octave direction anchor')
        size=8 if abs(first.octaves)==1 else 15
        placement='below' if first.octaves<0 else 'above'
        # MusicXML direction is the printed shift from performed pitch.
        before[start]=OctaveDirection(first.staff_index+1,'up' if first.octaves<0 else 'down',size,placement)
        after[stop]=OctaveDirection(first.staff_index+1,'stop',size,placement)
        for seg in segs:
            if not seg.label_ids or len(set(seg.label_ids))!=len(seg.label_ids) or any(type(i) is not int or i<1 for i in seg.label_ids):
                raise ValueError('distinct octave label glyph evidence required')
            gs={(seg.document,seg.page,i) for i in seg.label_ids}
            ss={(seg.document,seg.page,seg.line_source)}
            if seg.hook_source:ss.add((seg.document,seg.page,seg.hook_source))
            if glyphs&gs or head_sources&gs or strokes&ss:
                raise ValueError('reused octave annotation source')
            glyphs.update(gs);strokes.update(ss)
    return OctaveExportPlan(shifts,before,after,frozenset(glyphs),frozenset(strokes))
