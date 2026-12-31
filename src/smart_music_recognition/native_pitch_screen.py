"""Conservative pitch-spelling screen for provisional ordinary rhythms.

A successful rhythm screen does not establish a key, accidental ownership,
or pitch. Retain the source-local signature hypothesis and require every
recognized accidental in the audited region to be accounted for as either
an explicit event mark or a first-bar signature member.
"""
from dataclasses import dataclass
from .native_pitch import EffectivePitch,apply_native_accidental_state
from .glyph_relations import ACCIDENTALS
from .pitch_context import ALTER
from .native_measure_scopes import _matching_region

@dataclass(frozen=True)
class PitchScreen:
    status: str
    pitches: tuple[EffectivePitch,...]
    reference: str
    @property
    def unique(self):return self.status in ('unique-pitch-candidate','rest-only')


def _screen_pitch_rows(scope,replay,rows,matches,fences,*,reference):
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
    if any(not r.unique or not r.events or any((e.page,e.staff,e.measure)!=(scope.page,i,scope.measure)
              for e in r.events) for i,r in rows):
        return out('unresolved-rhythm')
    events=tuple(e for _,r in rows for e in r.events)
    ids={int(m.split(':')[1]) for op in replay.inventory for m in op.members if m.startswith('glyph:')}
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
    for i,r in rows:
        if not any(e.heads for e in r.events):continue
        if keys.get(i) is None:return out('unresolved-key')
        p=apply_native_accidental_state(r.events,keys[i],scope_reference=reference+' / conditional header and exact region')
        result.extend(p.pitches)
    if any(h.pitch is None or h.pitch.alter is None for h in result):return out('unresolved-pitch',result)
    return out('unique-pitch-candidate',result)


def screen_native_pitch(scope,replay,rhythm,matches,fence,*,reference):
    """Test conventional pitch spelling conditional on a positive key fence.

    No key inheritance across pages, implicit zero key, chromatic
    normalization, tie carry, or simultaneous voice inference.
    """
    if not rhythm.unique or len(scope.staffs)!=1:return PitchScreen('unresolved-rhythm',(),reference)
    return _screen_pitch_rows(scope,replay,((scope.staffs[0],rhythm),),matches,
                              () if fence is None else (fence,),reference=reference)


def screen_native_parallel_pitch(scope,replay,parallel,matches,fences,*,reference):
    """Test a joint accidental inventory, then independent staff state."""
    if not parallel.unique:return PitchScreen('unresolved-rhythm',(),reference)
    return _screen_pitch_rows(scope,replay,parallel.staffs,matches,fences,reference=reference)
