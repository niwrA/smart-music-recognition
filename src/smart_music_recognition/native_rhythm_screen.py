"""Provisional rhythm screens for independently complete part-measure regions.

Exact paint accounting is necessary but not sufficient for musical
correctness. This layer tests narrow ordinary single-voice-per-staff hypotheses;
it does not attest meter, voice, or MusicXML completeness.
"""
from dataclasses import dataclass
from fractions import Fraction
from .native_measure_scopes import _matching_region
from .native_owned_overlap import foreign_overlap_members
from .native_pdf_inventory import replay_event_rhythm_coverage
from .native_events import (NativeEvent,apply_native_rhythm_coverage,
                            native_monophonic_candidates)
from .native_rests import RESTS,resolve_whole_measure_rest
from .vector_notes import HEADS
from .glyph_relations import FLAGS,DOT
from .native_rhythmic_slashes import SLASH_HEADS

RHYTHMIC_GLYPHS=HEADS|RESTS|FLAGS|{DOT}

@dataclass(frozen=True)
class RhythmScreen:
    status: str
    events: tuple[NativeEvent,...]
    durations: tuple[Fraction,...]
    reference: str
    @property
    def unique(self):return self.status=='unique-ordinary-candidate'


def _prepare_scope(scope,replay,crossings,event_read,rest_read,matches,*,capacity,reference,owned_overlaps=None,tuplet_numerals=(),_confirmed_text=()):
    """Check all independent source memberships before per-staff decoding."""
    cap=Fraction(capacity);matches=tuple(matches)
    if (cap<=0 or not reference.strip() or not _matching_region(scope,replay)
            or event_read.page!=scope.page or rest_read.page!=scope.page
            or not scope.staffs or len(set(scope.staffs))!=len(scope.staffs)
            or any(m.page!=scope.page or m.occurrence.key.document!=replay.document for m in matches)
            or len({m.operation_id for m in matches})!=len(matches)):
        raise ValueError('exact source region, matches and explicit positive capacity required')
    if any(scope.id in c.scope_ids for c in (*crossings, *(owned_overlaps.unresolved if owned_overlaps is not None else ()))):
        return 'unresolved-crossing',()
    if not replay.audit.eligible or replay.differing_pixels or set(replay.accounted)!={op.id for op in replay.inventory}:
        return 'unresolved-visual',()
    foreign=foreign_overlap_members(scope,replay,owned_overlaps)
    ids={int(m.split(':')[1]) for op in replay.inventory for m in op.members if m.startswith('glyph:') and m not in foreign}
    # The page-level reader supplies only independently re-derived and
    # atomically replayed ordinary-text roles. Even a supplied exclusion
    # cannot suppress a preferred or competing semantic glyph identity.
    text=set(_confirmed_text)
    by={m.operation_id:m for m in matches}
    if (any(not isinstance(i,str) or not i.startswith('glyph:') or not i[6:].isdigit()
            for i in text)
            or any(int(i[6:]) not in ids or int(i[6:]) not in by
                   or by[int(i[6:])].status!='unresolved' or by[int(i[6:])].preferred is not None
                   or by[int(i[6:])].alternatives for i in text)):
        return 'unresolved-text-source-role',()
    ids-= {int(i[6:]) for i in text}
    if any(m.operation_id in ids and (m.preferred in SLASH_HEADS or
           any(a[0] in SLASH_HEADS for a in m.alternatives)) for m in matches):
        return 'unsupported-rhythmic-slash',()
    tuplets={m.operation_id for m in matches if m.operation_id in ids and
             ((m.preferred or '').startswith('tuplet.') or any(a[0].startswith('tuplet.') for a in m.alternatives))}
    if tuplets!=set(tuplet_numerals):
        return 'unsupported-tuplet',()
    if any(m.operation_id in tuplets and (m.status!='preferred' or m.preferred!='tuplet.number'
           or any(a[0]!='tuplet.number' for a in m.alternatives)) for m in matches):
        return 'unresolved-tuplet-identity',()
    rhythmic={m.operation_id for m in matches if m.status=='preferred' and m.preferred in RHYTHMIC_GLYPHS and m.operation_id in ids}
    uncertain={m.operation_id for m in matches if m.status!='preferred' and m.operation_id in ids
               and (not m.alternatives or any(q[0] in RHYTHMIC_GLYPHS for q in m.alternatives))}
    if uncertain:return 'unresolved-rhythmic-identity',()
    if rhythmic & set(event_read.unresolved_heads+event_read.unresolved_relations):
        return 'unresolved-event-membership',()
    events=[e for e in (*event_read.events,*rest_read.events) if e.staff in scope.staffs and e.measure==scope.measure]
    whole=[p for p in rest_read.placements if p.mark.operation_id in rhythmic and p.event is None]
    for p in whole:
        if (p.reason!='unresolved-whole-or-multimeasure-rest'
                or p.mark.preferred!='rest.whole' or len(p.candidates)!=1
                or p.candidates[0][0] not in scope.staffs or p.candidates[0][1]!=scope.measure
                or any(e.staff==p.candidates[0][0] for e in events)):
            return 'unresolved-rest-membership',()
        events.append(resolve_whole_measure_rest(p,cap,scope_reference=reference))
    if not events or set(e.staff for e in events)!=set(scope.staffs):return 'unresolved-no-events',()
    consumed=[i for e in events for i in (*e.head_ids,*e.rhythm.flag_sources,*e.rhythm.dot_sources,
                    *((e.rest_id,) if e.rest_id is not None else ()))]
    if len(set(consumed))!=len(consumed) or set(consumed)!=rhythmic:
        return 'unresolved-event-membership',()
    paints={int(m.split(':')[1]) for op in replay.inventory for m in op.members if m.startswith('paint:') and m not in foreign}
    if paints & set(event_read.unresolved_beams):return 'unresolved-beams',()
    if any(not set(e.rhythm.primary_beams+e.rhythm.secondary_beams)<=paints for e in events):
        return 'unresolved-beam-membership',()
    if any(e.stem in foreign or any(f'glyph:{i}' in foreign for h in e.heads for i in h.accidental_sources) for e in events):
        return 'unresolved-foreign-event-membership',()
    try:
        narrowed=[apply_native_rhythm_coverage(e,replay_event_rhythm_coverage(e,replay,document=replay.document,
                  scope_reference=reference+' / provisional full regional accounting')) for e in events]
    except ValueError:
        return 'unresolved-positive-source-membership',()
    return 'prepared',tuple(narrowed)


def _screen_staff(events,capacity,reference):
    events=tuple(sorted(events,key=lambda e:e.x))
    if any(b.x<=a.x for a,b in zip(events,events[1:])):
        return RhythmScreen('unresolved-order',(),(),reference)
    r=native_monophonic_candidates(events,capacity,scope_reference=reference)
    if r.status=='unique-bounded-candidate':
        return RhythmScreen('unique-ordinary-candidate',events,r.paths[0].durations,reference)
    return RhythmScreen(r.status,events,(),reference)


def _screen_native_rhythm(scope,replay,crossings,event_read,rest_read,matches,*,capacity,reference,owned_overlaps=None,_confirmed_text=()):
    """Try one voice only, with explicit capacity and exact source membership."""
    if len(scope.staffs)!=1:return RhythmScreen('unsupported-multiple-staves',(),(),reference)
    status,events=_prepare_scope(scope,replay,crossings,event_read,rest_read,matches,
                                 capacity=capacity,reference=reference,owned_overlaps=owned_overlaps,_confirmed_text=_confirmed_text)
    if status!='prepared':return RhythmScreen(status,(),(),reference)
    return _screen_staff(events,capacity,reference)


@dataclass(frozen=True)
class ParallelStaffScreen:
    status: str
    staffs: tuple[tuple[int,RhythmScreen],...]
    reference: str
    @property
    def unique(self):return self.status=='unique-parallel-staff-candidate'


def _screen_native_parallel_staffs(scope,replay,crossings,event_read,rest_read,matches,*,capacity,spacing,reference,owned_overlaps=None,_confirmed_text=()):
    """Test one independent ordinary voice per staff in a multi-staff part.

    The exact replay is checked jointly. No synthetic sub-replay, source
    duplication, implicit voice padding or cross-staff event reassignment.
    Each staff must consume the entire capacity. A horizontal order or
    simultaneous pitched-onset geometry contradiction abstains.
    """
    from math import isfinite
    if not isfinite(spacing) or spacing<=0:raise ValueError('positive staff spacing required')
    if len(scope.staffs)<2:return ParallelStaffScreen('unsupported-single-staff',(),reference)
    status,events=_prepare_scope(scope,replay,crossings,event_read,rest_read,matches,
                                 capacity=capacity,reference=reference,owned_overlaps=owned_overlaps,_confirmed_text=_confirmed_text)
    if status!='prepared':return ParallelStaffScreen(status,(),reference)
    rows=tuple((i,_screen_staff((e for e in events if e.staff==i),capacity,reference)) for i in scope.staffs)
    if any(not r.unique for _,r in rows):return ParallelStaffScreen('unresolved-staff-rhythm',rows,reference)
    points=[]
    for i,r in rows:
        onset=Fraction(0)
        for e,d in zip(r.events,r.durations):
            if e.heads:points.append((i,onset,e.x))
            onset+=d
    for j,(a,t,x) in enumerate(points):
        for b,u,y in points[j+1:]:
            if a==b:continue
            if (t==u and abs(x-y)>1.2*spacing) or (t<u and x-y>.35*spacing) or (t>u and y-x>.35*spacing):
                return ParallelStaffScreen('unresolved-parallel-onset-geometry',rows,reference)
    return ParallelStaffScreen('unique-parallel-staff-candidate',rows,reference)


def screen_native_rhythm(scope,replay,crossings,event_read,rest_read,matches,*,capacity,reference,owned_overlaps=None):
    """Public ordinary screen: no caller-supplied unknown-text exclusions."""
    return _screen_native_rhythm(scope,replay,crossings,event_read,rest_read,matches,
                       capacity=capacity,reference=reference,owned_overlaps=owned_overlaps)


def screen_native_parallel_staffs(scope,replay,crossings,event_read,rest_read,matches,*,capacity,spacing,reference,owned_overlaps=None):
    """Public parallel screen: no caller-supplied unknown-text exclusions."""
    return _screen_native_parallel_staffs(scope,replay,crossings,event_read,rest_read,matches,
                       capacity=capacity,spacing=spacing,reference=reference,owned_overlaps=owned_overlaps)
