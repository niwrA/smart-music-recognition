"""Conservative pitch-spelling screen for provisional ordinary rhythms.

A successful rhythm screen does not establish a key, accidental ownership,
or pitch. Retain the source-local signature hypothesis and require every
recognized accidental in the audited region to be accounted for as either
an explicit event mark or a first-bar signature member.
"""
from dataclasses import dataclass,replace
from .native_pitch import EffectivePitch,apply_native_accidental_state
from .glyph_relations import ACCIDENTALS
from .pitch_context import ALTER
from .native_measure_scopes import _matching_region
from .native_owned_overlap import foreign_overlap_members

@dataclass(frozen=True)
class PitchScreen:
    status: str
    pitches: tuple[EffectivePitch,...]
    reference: str
    @property
    def unique(self):return self.status in ('unique-pitch-candidate','rest-only')


def _screen_pitch_rows(scope,replay,rows,matches,fences,*,reference,owned_overlaps=None):
    if any(not r.unique or not r.events for _,r in rows):
        return PitchScreen('unresolved-rhythm',(),reference)
    return _screen_pitch_event_rows(scope,replay,tuple((i,r.events) for i,r in rows),
                                    matches,fences,reference=reference,owned_overlaps=owned_overlaps)


def _screen_pitch_event_rows(scope,replay,rows,matches,fences,*,reference,owned_overlaps=None,allow_empty_staff=False):
    """Common source inventory check, with caller-established pitch order."""
    matches=tuple(matches);fences=tuple(fences)
    if (not reference.strip() or not _matching_region(scope,replay)
            or any(m.page!=scope.page or m.occurrence.key.document!=replay.document for m in matches)
            or len({m.operation_id for m in matches})!=len(matches)):
        raise ValueError('same exact source region and distinct matches required')
    def out(status,pitches=()):return PitchScreen(status,tuple(pitches),reference)
    if not replay.audit.eligible or replay.differing_pixels or set(replay.accounted)!={op.id for op in replay.inventory}:
        return out('unresolved-visual')
    if set(i for i,_ in rows)!=set(scope.staffs) or len(rows)!=len(scope.staffs):
        raise ValueError('rhythm belongs to different measure')
    if any((not es and not allow_empty_staff) or any((e.page,e.staff,e.measure)!=(scope.page,i,scope.measure)
              for e in es) for i,es in rows):
        return out('unresolved-rhythm')
    events=tuple(e for _,es in rows for e in es)
    foreign=foreign_overlap_members(scope,replay,owned_overlaps)
    ids={int(m.split(':')[1]) for op in replay.inventory for m in op.members if m.startswith('glyph:') and m not in foreign}
    head_ids=[h.id for e in events for h in e.heads]
    if len(set(head_ids))!=len(head_ids) or not set(head_ids)<=ids:
        return out('unresolved-pitch-source-membership')
    actual={m.operation_id for m in matches if m.status=='preferred' and m.preferred in ACCIDENTALS and m.operation_id in ids}
    if any(m.operation_id in ids and m.status!='preferred' and
           (not m.alternatives or any(a[0] in ACCIDENTALS for a in m.alternatives)) for m in matches):
        return out('unresolved-accidental-identity')
    explicit=[i for e in events for h in e.heads for i in h.accidental_sources]
    by={m.operation_id:m for m in matches}
    if any((h.explicit_accidental is None and h.accidental_sources) or
           (h.explicit_accidental is not None and (h.explicit_accidental not in ALTER or len(h.accidental_sources)!=1
             or any(i not in by or by[i].preferred!='accidental.'+h.explicit_accidental for i in h.accidental_sources)))
           for e in events for h in e.heads):
        return out('unresolved-accidental-identity')
    if any(h.accidental_conflict for e in events for h in e.heads) or len(set(explicit))!=len(explicit):
        return out('unresolved-accidental-ownership')
    keys={};header=[]
    for f in fences:
        if f.page!=scope.page or f.document!=replay.document or f.staff not in scope.staffs or f.staff in keys:
            raise ValueError('distinct signature fences belonging to the source required')
        keys[f.staff]=f.signature.key
        if scope.measure==0:header.extend(f.signature.glyph_ids)
    if len(set(header))!=len(header) or set(explicit)&set(header) or set(explicit)|set(header)!=actual:
        return out('unresolved-accidental-membership')
    if not any(e.heads for e in events):return out('rest-only')
    result=[]
    for i,es in rows:
        if not any(e.heads for e in es):continue
        if keys.get(i) is None:return out('unresolved-key')
        p=apply_native_accidental_state(es,keys[i],scope_reference=reference+' / conditional header and exact region')
        result.extend(p.pitches)
    if any(h.pitch is None or h.pitch.alter is None for h in result):return out('unresolved-pitch',result)
    return out('unique-pitch-candidate',result)


def screen_native_pitch(scope,replay,rhythm,matches,fence,*,reference,owned_overlaps=None):
    """Test conventional pitch spelling conditional on a positive key fence.

    No key inheritance across pages, implicit zero key, chromatic
    normalization, tie carry, or simultaneous voice inference.
    """
    if not rhythm.unique or len(scope.staffs)!=1:return PitchScreen('unresolved-rhythm',(),reference)
    return _screen_pitch_rows(scope,replay,((scope.staffs[0],rhythm),),matches,
                              () if fence is None else (fence,),reference=reference,owned_overlaps=owned_overlaps)


def screen_native_parallel_pitch(scope,replay,parallel,matches,fences,*,reference,owned_overlaps=None):
    """Test a joint accidental inventory, then independent staff state."""
    if not parallel.unique:return PitchScreen('unresolved-rhythm',(),reference)
    return _screen_pitch_rows(scope,replay,parallel.staffs,matches,fences,reference=reference,owned_overlaps=owned_overlaps)

def screen_native_polyphonic_pitch(scope,replay,polyphony,matches,fences,*,reference,owned_overlaps=None):
    """Interpret staff-local accidental state by exact reconstructed onset.

    Simultaneous events contribute their heads to a pitch-context group,
    not a merged musical chord. Repeated spelled pitch slots in different
    voices conservatively abstain rather than choosing an order for
    simultaneous accidentals. Written source events remain unchanged.
    """
    from .native_polyphonic_screen import PolyphonicScreen
    if (not isinstance(polyphony,PolyphonicScreen) or not polyphony.unique
            or (polyphony.scope_id and polyphony.scope_id!=scope.id)
            or (polyphony.document and polyphony.document!=replay.document)):
        return PitchScreen('unresolved-rhythm',(),reference)
    return _screen_voice_pitch(scope,replay,polyphony.staffs,matches,fences,
                               reference=reference,owned_overlaps=owned_overlaps)


def _screen_voice_pitch(scope,replay,staffs,matches,fences,*,reference,owned_overlaps=None):
    rows=[]
    for staff in staffs:
        by={}
        for r in staff.events:
            by.setdefault(r.onset,[]).append(r.event)
        contexts=[]
        for t,events in sorted(by.items()):
            pitched=[e for e in events if e.heads]
            if not pitched:continue
            heads=tuple(h for e in pitched for h in e.heads)
            slots=[(h.pitch.letter,h.pitch.octave) for h in heads if h.pitch is not None]
            if len(slots)!=len(heads) or len(set(slots))!=len(slots):
                return PitchScreen('unresolved-simultaneous-pitch-slots',(),reference)
            contexts.append(replace(pitched[0],x=min(e.x for e in pitched),heads=heads))
        if not contexts:contexts=[r.event for r in staff.events]
        if any(b.x<=a.x for a,b in zip(contexts,contexts[1:])) and any(e.heads for e in contexts):
            return PitchScreen('unresolved-pitch-order',(),reference)
        rows.append((staff.staff,tuple(contexts)))
    return _screen_pitch_event_rows(scope,replay,tuple(rows),matches,fences,reference=reference,owned_overlaps=owned_overlaps)


def screen_native_mixed_pitch(scope,replay,rhythm,matches,fences,*,reference,owned_overlaps=None):
    """Use only positive pitched sources; slashes cannot alter accidental state."""
    from .native_slash_rhythm import SlashRhythmScreen
    if (not isinstance(rhythm,SlashRhythmScreen) or rhythm.status!='unique-mixed-slash-candidate'
            or not rhythm.events or {e.staff for e in rhythm.events}!=set(scope.staffs)
            or any((e.page,e.scope_id,e.document)!=(scope.page,scope.id,replay.document) for e in rhythm.events)):
        return PitchScreen('unresolved-rhythm',(),reference)
    rows=tuple((staff,tuple(e.native for e in sorted(rhythm.events,key=lambda e:e.onset)
                            if e.staff==staff and e.native is not None)) for staff in scope.staffs)
    if not any(es for _,es in rows) or any(any(a.x>=b.x for a,b in zip(es,es[1:])) for _,es in rows):
        return PitchScreen('unresolved-pitch-order',(),reference)
    return _screen_pitch_event_rows(scope,replay,rows,matches,fences,reference=reference,
                                    owned_overlaps=owned_overlaps,allow_empty_staff=True)


def screen_native_tuplet_pitch(scope,replay,rhythm,matches,fences,*,reference,owned_overlaps=None):
    """Separate spelling check on a unique conditional tuplet staff timeline."""
    from .native_tuplet_screen import TupletMeasureScreen
    if (not isinstance(rhythm,TupletMeasureScreen) or not rhythm.unique
            or (rhythm.scope_id,rhythm.document)!=(scope.id,replay.document)):
        return PitchScreen('unresolved-rhythm',(),reference)
    return _screen_pitch_event_rows(scope,replay,tuple((r.staff,r.events) for r in rhythm.staffs),
                                   matches,fences,reference=reference,owned_overlaps=owned_overlaps)

def screen_native_polyphonic_tuplet_pitch(scope,replay,rhythm,matches,fences,*,reference,owned_overlaps=None):
    """Independent accidental inventory and onset-ordered pitch for tuplets."""
    from .native_tuplet_voices import TupletPolyphonicScreen
    if (not isinstance(rhythm,TupletPolyphonicScreen) or not rhythm.unique or len(rhythm.candidates)!=1
            or (rhythm.scope_id,rhythm.document)!=(scope.id,replay.document)):
        return PitchScreen('unresolved-rhythm',(),reference)
    return _screen_voice_pitch(scope,replay,tuple(r.timeline for r in rhythm.candidates[0]),matches,fences,
                               reference=reference,owned_overlaps=owned_overlaps)
