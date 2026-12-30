"""Ownership-fenced native parallel-voice adapter and resolved score model.

A page staff is not a part identity. Bindings must come from independently
established layout/instrument evidence, never inferred from pitch or timing.
Native time is in quarter units; the existing voice decoder uses eighths.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
from math import isfinite
from .native_events import NativeEvent
from .pitch_context import Pitch
from .voice_model import Head,EventHypothesis,EventObservation,OnsetColumn,decode_voices

@dataclass(frozen=True)
class StaffBinding:
    page: int
    system: int
    staff: int
    part_id: str
    part_staff: int
    reference: str
    def __post_init__(self):
        if self.page<1 or self.system<0 or self.staff<0 or self.part_staff<1 or not self.part_id or not self.reference.strip():
            raise ValueError("explicit instrument/staff binding required")

@dataclass(frozen=True)
class StaffOwnership:
    bindings: tuple[StaffBinding,...]
    def __post_init__(self):
        if (len({(b.page,b.staff) for b in self.bindings})!=len(self.bindings)
                or len({(b.page,b.system,b.part_id,b.part_staff) for b in self.bindings})!=len(self.bindings)):
            raise ValueError("exclusive physical and part staff bindings required")
    def binding(self,event):
        found=[b for b in self.bindings if (b.page,b.staff)==(event.page,event.staff)]
        if len(found)!=1:raise ValueError("unbound source staff")
        return found[0]

@dataclass(frozen=True)
class VoiceSpec:
    id: str
    staff_numbers: tuple[int,...]
    capacity: Fraction
    def __post_init__(self):
        object.__setattr__(self,"capacity",Fraction(self.capacity))
        if not self.id or not self.staff_numbers or len(set(self.staff_numbers))!=len(self.staff_numbers) or min(self.staff_numbers)<1 or self.capacity<=0:
            raise ValueError("explicit voice staff scope and capacity required")

def source_id(event):
    return f"{event.page}:r:{event.rest_id}" if event.rest_id is not None else f"{event.page}:h:"+",".join(map(str,event.head_ids))

@dataclass(frozen=True)
class OwnedEvent:
    source: NativeEvent
    binding: StaffBinding
    voice: str
    onset: Fraction
    duration: Fraction
    pitches: tuple[Pitch|None,...]
    def __post_init__(self):
        object.__setattr__(self,"onset",Fraction(self.onset))
        object.__setattr__(self,"duration",Fraction(self.duration))
        if ((self.source.page,self.source.staff)!=(self.binding.page,self.binding.staff)
                or not self.voice or self.onset<0 or self.duration<=0
                or len(self.pitches)!=len(self.source.heads)
                or (not self.source.heads and self.source.rest_id is None)
                or (self.source.heads and self.source.rest_id is not None)
                or self.duration not in self.source.rhythm.durations):
            raise ValueError("owned event must preserve exact source and supported duration")

@dataclass(frozen=True)
class GraceLink:
    source: str
    anchor: str
    written_duration: Fraction
    slash: bool
    slash_sources: tuple[str,...]
    reference: str
    def __post_init__(self):
        object.__setattr__(self,"written_duration",Fraction(self.written_duration))
        if (not self.source or not self.anchor or self.source==self.anchor or self.written_duration<=0
                or type(self.slash) is not bool or not self.reference.strip()
                or (self.slash != bool(self.slash_sources))
                or len(set(self.slash_sources))!=len(self.slash_sources)):
            raise ValueError("reviewed grace-to-anchor evidence required")

@dataclass(frozen=True)
class OwnedGrace:
    source: NativeEvent
    binding: StaffBinding
    voice: str
    onset: Fraction
    pitches: tuple[Pitch|None,...]
    link: GraceLink
    def __post_init__(self):
        object.__setattr__(self,"onset",Fraction(self.onset))
        if ((self.source.page,self.source.staff)!=(self.binding.page,self.binding.staff)
                or not self.voice or self.onset<0 or not self.source.heads or self.source.rest_id is not None
                or len(self.pitches)!=len(self.source.heads) or self.link.source!=source_id(self.source)
                or self.link.written_duration not in self.source.rhythm.durations
                or self.source.rhythm.primary_beams or self.source.rhythm.secondary_beams):
            raise ValueError("grace must preserve exact pitched source and supported written value")
    @property
    def duration(self):return Fraction(0)

@dataclass(frozen=True)
class ResolvedPartMeasure:
    part_id: str
    number: str
    voices: tuple[VoiceSpec,...]
    events: tuple[OwnedEvent,...]
    reference: str
    onset_basis: str="reviewed-columns"
    graces: tuple[OwnedGrace,...]=()

@dataclass(frozen=True)
class NativeParallelRead:
    status: str
    measure: ResolvedPartMeasure|None
    decoder: object|None
    columns: tuple[tuple[str,...],...]


def propose_onset_columns(events,spacing):
    """Bounded geometric clustering; uncertain near-column gaps abstain."""
    if not isfinite(spacing) or spacing<=0:raise ValueError("positive measured spacing required")
    rows=sorted(events,key=lambda e:(e.x,source_id(e)))
    groups=[]
    for e in rows:
        if not isfinite(e.x):raise ValueError("finite event location required")
        if not groups:groups.append([e]);continue
        d=e.x-groups[-1][0].x
        if d<=.22*spacing:groups[-1].append(e)
        elif d<.55*spacing:return None
        else:groups.append([e])
    return tuple(tuple(source_id(e) for e in g) for g in groups)


def resolve_native_parallel(events,ownership,*,part_id,measure_number,voices,
                            scope_reference,spacing,columns=None,effective_pitches=None,
                            max_states=4096,grace_links=(),voice_constraints=None,voice_reference=None,voice_priors=None,prior_reference=None,provisional=False):
    """Solve exact parallel cursors, without reassigning parts or skipping ink.

    Explicit columns or a provisional near-x grouping are allowed. The
    caller confirms complete event coverage, measure/time, voice capacities
    and ordering scope. Result is provisional when geometric columns are
    used, a provisional caller scope is selected, or voice priors are applied.
    Priors are bounded source/voice utilities, not calibrated probabilities.
    No missing rests, tuplets or partial voice padding.
    """
    es=tuple(events);voices=tuple(voices);pitches={} if effective_pitches is None else effective_pitches
    if not es or not scope_reference.strip() or not part_id or not str(measure_number) or not voices or len({v.id for v in voices})!=len(voices):
        raise ValueError("complete measure and voice scope required")
    bs={source_id(e):ownership.binding(e) for e in es}
    all_ids=[(e.page,h.id) for e in es for h in e.heads]+[(e.page,e.rest_id) for e in es if e.rest_id is not None]
    if (len(bs)!=len(es) or len(set(all_ids))!=len(all_ids) or any(b.part_id!=part_id for b in bs.values())
            or len({(b.page,b.system) for b in bs.values()})!=1
            or es[0].measure is None or len({e.measure for e in es})!=1):
        raise ValueError("one part, system, measure and exclusive source events required")
    all_by={source_id(e):e for e in es}
    links=tuple(grace_links);grace_by={g.source:g for g in links}
    if len(grace_by)!=len(links) or not set(grace_by)<=set(all_by):
        raise ValueError("exclusive reviewed grace sources required")
    for g in links:
        e=all_by[g.source];anchor=all_by.get(g.anchor)
        if (anchor is None or g.anchor in grace_by or not e.heads or not anchor.heads
                or (e.page,e.staff,e.measure)!=(anchor.page,anchor.staff,anchor.measure)
                or e.x>=anchor.x or g.written_duration not in e.rhythm.durations
                or e.rhythm.primary_beams or e.rhythm.secondary_beams):
            raise ValueError("grace must precede a supported same-staff timed anchor")
        if any(a.heads and a.staff==e.staff and e.x<a.x<anchor.x and source_id(a) not in grace_by for a in es):
            raise ValueError("intervening timed head blocks grace attachment")
    es=tuple(e for e in es if source_id(e) not in grace_by)
    if not es:raise ValueError("timed anchor required")
    bs={source_id(e):bs[source_id(e)] for e in es}
    # Grace groups have zero metrical consumption. Their written values
    # are not alternatives supplied to the exact-duration voice solver.
    automatic=columns is None
    cols=propose_onset_columns(es,spacing) if automatic else tuple(tuple(c) for c in columns)
    if cols is None:return NativeParallelRead("ambiguous-onset-geometry",None,None,())
    flat=[k for c in cols for k in c]
    if len(flat)!=len(es) or set(flat)!=set(bs) or any(not c for c in cols):
        raise ValueError("columns must contain every source event once")
    by={source_id(e):e for e in es}
    if any(max(by[k].x for k in a)>min(by[k].x for k in b) for a,b in zip(cols,cols[1:])):
        raise ValueError("column order must agree with source coordinates")
    vc={} if voice_constraints is None else dict(voice_constraints)
    if vc and (not voice_reference or not voice_reference.strip()):raise ValueError("reviewed event voice scope required")
    if not set(vc)<=set(by) or any(not ids or len(set(ids))!=len(ids) or not set(ids)<={v.id for v in voices} for ids in vc.values()):
        raise ValueError("invalid event voice constraint")
    vp={} if voice_priors is None else dict(voice_priors)
    if vp and (not prior_reference or not prior_reference.strip()):raise ValueError("voice prior provenance required")
    if any(not isinstance(k,tuple) or len(k)!=2 or k[0] not in by or k[1] not in {v.id for v in voices}
           or not isfinite(value) or abs(value)>.25 for k,value in vp.items()):
        raise ValueError("bounded source-specific voice prior required")
    # Keep beams in one physical, complete source group.
    beam_events={};beam_expected={}
    for e in es:
        for bid,stems in e.rhythm.primary_members:
            if bid in beam_expected and beam_expected[bid]!=stems:return NativeParallelRead("unresolved-beam-scope",None,None,cols)
            beam_expected[bid]=stems;beam_events.setdefault(bid,set()).add(e.stem)
    if any(beam_events[k]!=set(v) for k,v in beam_expected.items()):
        return NativeParallelRead("unresolved-beam-scope",None,None,cols)
    obs=[]
    for i,c in enumerate(cols):
        members=[]
        for k in c:
            e=by[k];b=bs[k];eligible=tuple(j for j,v in enumerate(voices) if b.part_staff in v.staff_numbers and (k not in vc or v.id in vc[k]))
            if not eligible or not e.rhythm.durations or len(e.rhythm.primary_beams)>1:
                return NativeParallelRead("unresolved-event-evidence",None,None,cols)
            hs=tuple(Head(b.part_staff,h.step,h.explicit_accidental) for h in e.heads)
            # Equal visual evidence utility; optional role priors remain
            # separate and are not calibrated probabilities.
            alternatives=(tuple(EventHypothesis(2*d,hs,1.,(j,),vp.get((k,voices[j].id),0.))
                                for d in e.rhythm.durations for j in eligible) if vp else
                          tuple(EventHypothesis(2*d,hs,1.,eligible) for d in e.rhythm.durations))
            group=str(e.rhythm.primary_beams[0]) if e.rhythm.primary_beams else None
            members.append(EventObservation(k,i,alternatives,group))
        obs.append(OnsetColumn(i,tuple(members)))
    result=decode_voices(obs,[2*v.capacity for v in voices],require_all=True,max_states=max_states)
    if result.status!="complete-candidate" or result.best_complete is None or result.search_truncated:
        return NativeParallelRead(result.status,None,result,cols)
    owned=[]
    for row in result.best_complete.events:
        e=by[row.observation_id];b=bs[row.observation_id]
        ps=tuple(pitches.get(h.id,h.pitch) for h in e.heads)
        owned.append(OwnedEvent(e,b,voices[row.voice].id,row.onset/2,row.hypothesis.duration/2,ps))
    timed={source_id(e.source):e for e in owned}
    graces=[]
    for g in links:
        a=timed[g.anchor];e=all_by[g.source]
        graces.append(OwnedGrace(e,ownership.binding(e),a.voice,a.onset,
                                 tuple(pitches.get(h.id,h.pitch) for h in e.heads),g))
    measure=ResolvedPartMeasure(part_id,str(measure_number),voices,tuple(owned),scope_reference+(" / "+voice_reference if vc else "")+(" / "+prior_reference if vp else ""),
                                "geometry-provisional" if automatic or provisional or vp else "reviewed-columns",
                                tuple(sorted(graces,key=lambda e:(e.onset,e.source.x,source_id(e.source)))))
    return NativeParallelRead("geometry-candidate" if automatic or provisional or vp else "complete-candidate",measure,result,cols)


def validate_part_measure(m):
    if not m.part_id or not m.number or not m.reference.strip() or not m.voices or not m.events or m.onset_basis!="reviewed-columns":
        raise ValueError("resolved measure scope required")
    vs={v.id:v for v in m.voices}
    if len(vs)!=len(m.voices):raise ValueError("duplicate voice")
    if m.events[0].source.measure is None or len({(e.source.page,e.binding.system,e.source.measure) for e in m.events})!=1:
        raise ValueError("measure spans unrelated physical systems or measures")
    all_events=m.events+m.graces
    if len({(e.source.page,e.binding.system,e.source.measure) for e in all_events})!=1:
        raise ValueError("grace outside resolved measure")
    sources=[(e.source.page,h.id) for e in all_events for h in e.source.heads]+[(e.source.page,e.source.rest_id) for e in all_events if e.source.rest_id is not None]
    if len(set(sources))!=len(sources):raise ValueError("duplicate source head/rest")
    for e in all_events:
        if e.binding.part_id!=m.part_id or e.voice not in vs or e.binding.part_staff not in vs[e.voice].staff_numbers:
            raise ValueError("cross-part or cross-voice source assignment")
        if any(p is None or p.alter is None for p in e.pitches):
            raise ValueError("unresolved pitch cannot be exported")
        for h,p in zip(e.source.heads,e.pitches):
            if (h.accidental_conflict or h.pitch is None or (p.letter,p.octave)!=(h.pitch.letter,h.pitch.octave)
                    or (h.explicit_accidental is not None and h.pitch.alter is not None and p.alter!=h.pitch.alter)):
                raise ValueError("pitch projection conflicts with native evidence")
    anchors={source_id(e.source):e for e in m.events}
    slash_ids=[]
    for g in m.graces:
        a=anchors.get(g.link.anchor)
        if (a is None or not a.source.heads or (a.binding,a.voice,a.onset)!=(g.binding,g.voice,g.onset)
                or g.source.x>=a.source.x):
            raise ValueError("invalid grace anchor or voice")
        if any(e.source.heads and e.binding==g.binding and g.source.x<e.source.x<a.source.x for e in m.events):
            raise ValueError("intervening timed head blocks grace attachment")
        slash_ids.extend(g.link.slash_sources)
    if len(set(slash_ids))!=len(slash_ids):raise ValueError("grace slash reused")
    for v in m.voices:
        cursor=Fraction(0)
        for e in sorted((e for e in m.events if e.voice==v.id),key=lambda e:e.onset):
            if e.onset!=cursor:raise ValueError("unresolved voice gap or overlap")
            cursor+=e.duration
        if cursor!=v.capacity:raise ValueError("unresolved voice capacity")
