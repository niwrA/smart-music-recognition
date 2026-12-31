"""Provisional rhythm screen for independently complete single-staff regions.

Exact paint accounting is necessary but not sufficient for musical
correctness. This layer tests a narrow ordinary monophonic hypothesis;
it does not attest meter, voice, or MusicXML completeness.
"""
from dataclasses import dataclass
from fractions import Fraction
from .native_measure_scopes import _matching_region
from .native_pdf_inventory import replay_event_rhythm_coverage
from .native_events import (NativeEvent,apply_native_rhythm_coverage,
                            native_monophonic_candidates)
from .native_rests import RESTS,resolve_whole_measure_rest
from .vector_notes import HEADS
from .glyph_relations import FLAGS,DOT

RHYTHMIC_GLYPHS=HEADS|RESTS|FLAGS|{DOT}

@dataclass(frozen=True)
class RhythmScreen:
    status: str
    events: tuple[NativeEvent,...]
    durations: tuple[Fraction,...]
    reference: str
    @property
    def unique(self):return self.status=='unique-ordinary-candidate'


def screen_native_rhythm(scope,replay,crossings,event_read,rest_read,matches,*,capacity,reference):
    """Try one voice only, using caller-supplied measure capacity.

    Every positively identified rhythmic glyph in independent inventory
    must belong to exactly one event. Crossing or unresolved evidence
    abstains. Negative mark narrowing is provisional even after full
    visual accounting. Whole rests may resolve only as sole events.
    """
    cap=Fraction(capacity);matches=tuple(matches)
    if (cap<=0 or not reference.strip() or not _matching_region(scope,replay)
            or event_read.page!=scope.page or rest_read.page!=scope.page
            or any(m.page!=scope.page or m.occurrence.key.document!=replay.document for m in matches)
            or len({m.operation_id for m in matches})!=len(matches)):
        raise ValueError('exact source region, matches and explicit positive capacity required')
    def out(status,events=(),durations=()):
        return RhythmScreen(status,tuple(events),tuple(durations),reference)
    if len(scope.staffs)!=1:return out('unsupported-multiple-staves')
    if any(scope.id in c.scope_ids for c in crossings):return out('unresolved-crossing')
    if not replay.audit.eligible or replay.differing_pixels or set(replay.accounted)!={op.id for op in replay.inventory}:
        return out('unresolved-visual')
    staff=scope.staffs[0]
    ids={int(m.split(':')[1]) for op in replay.inventory for m in op.members if m.startswith('glyph:')}
    rhythmic={m.operation_id for m in matches if m.status=='preferred' and m.preferred in RHYTHMIC_GLYPHS and m.operation_id in ids}
    uncertain={m.operation_id for m in matches if m.status!='preferred' and m.operation_id in ids
               and (not m.alternatives or any(q[0] in RHYTHMIC_GLYPHS for q in m.alternatives))}
    if uncertain:return out('unresolved-rhythmic-identity')
    if rhythmic & set(event_read.unresolved_heads+event_read.unresolved_relations):
        return out('unresolved-event-membership')
    events=[e for e in (*event_read.events,*rest_read.events) if e.staff==staff and e.measure==scope.measure]
    whole=[p for p in rest_read.placements if p.mark.operation_id in rhythmic and p.event is None]
    if whole:
        if (len(whole)!=1 or events or whole[0].reason!='unresolved-whole-or-multimeasure-rest'
                or whole[0].mark.preferred!='rest.whole' or len(whole[0].candidates)!=1
                or whole[0].candidates[0][:2]!=(staff,scope.measure)):
            return out('unresolved-rest-membership')
        events=[resolve_whole_measure_rest(whole[0],cap,scope_reference=reference)]
    if not events:return out('unresolved-no-events')
    consumed=[i for e in events for i in (*e.head_ids,*e.rhythm.flag_sources,*e.rhythm.dot_sources,
                    *((e.rest_id,) if e.rest_id is not None else ()))]
    if len(set(consumed))!=len(consumed) or set(consumed)!=rhythmic:
        return out('unresolved-event-membership')
    paints={int(m.split(':')[1]) for op in replay.inventory for m in op.members if m.startswith('paint:')}
    if paints & set(event_read.unresolved_beams):return out('unresolved-beams')
    if any(not set(e.rhythm.primary_beams+e.rhythm.secondary_beams)<=paints for e in events):
        return out('unresolved-beam-membership')
    events.sort(key=lambda e:e.x)
    if any(b.x<=a.x for a,b in zip(events,events[1:])):return out('unresolved-order')
    try:
        narrowed=[apply_native_rhythm_coverage(e,replay_event_rhythm_coverage(e,replay,document=replay.document,
                  scope_reference=reference+' / provisional full regional accounting')) for e in events]
    except ValueError:
        return out('unresolved-positive-source-membership')
    r=native_monophonic_candidates(narrowed,cap,scope_reference=reference)
    if r.status=='unique-bounded-candidate':return out('unique-ordinary-candidate',narrowed,r.paths[0].durations)
    return out(r.status,narrowed)
