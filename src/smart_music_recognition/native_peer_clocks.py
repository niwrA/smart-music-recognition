"""Derive provisional peer-part clocks from independently replayed notation.

No peer is fitted to the target or admitted on reference agreement. A peer
must independently satisfy the existing ordinary/bracket rhythm screen and
account for every atomic source member in its fence with an explicit role.
The target may be incomplete: the result is diagnostic, never export approval.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite
from .glyph_relations import FLAGS, ACCIDENTALS, DOT
from .native_measure_scopes import MeasureScope, audit_source_crossings, _scope_replays
from .native_pdf_inventory import RegionReplay
from .native_rhythm_screen import (RHYTHMIC_GLYPHS, _prepare_scope, screen_native_rhythm,
                                   screen_native_parallel_staffs)
from .native_score import StaffOwnership
from .native_timing_consensus import (ScopedTiming, ScopedPartTiming, TimingReview,
                                      _clocks, _part_clocks, review_staff_timing)
from .native_tuplet_screen import (TupletStaffScreen, TupletTiming, _decode,
                                  _prepare_tuplet_scope, screen_native_tuplet_measure)
from .native_tuplets import BracketPlacement


@dataclass(frozen=True)
class PeerAttempt:
    scope_id: str
    status: str
    clock: ScopedTiming | ScopedPartTiming | None = None
    unexplained_operations: tuple[str, ...] = ()
    source_operations: tuple[str, ...] = ()


@dataclass(frozen=True)
class PageTimingReview:
    status: str
    review: TimingReview | None
    peers: tuple[PeerAttempt, ...]
    target: ScopedTiming | None = None
    target_unexplained_operations: tuple[str, ...] = ()


def _column(s):
    return s.page, s.system, s.measure, s.region[0], s.region[2]


def _roles(scope, events, placements, matches, canonical):
    """Positive identities only; paths may be shared inside one beam group."""
    glyphs = set(); stems = set(); beams = set(); brackets = set()
    def glyph(i, labels):
        g = matches.get(i)
        if (type(i) is not int or i < 1 or i in glyphs or g is None
                or g.status != 'preferred' or g.preferred not in labels or g.box is None
                or not all(isfinite(q) for q in g.box)
                or not (scope.region[0] <= g.box[0] < g.box[2] <= scope.region[2]
                        and scope.region[1] <= g.box[1] < g.box[3] <= scope.region[3])):
            raise ValueError('missing or competing positive glyph role')
        glyphs.add(i)
    for e in events:
        if ((e.page, e.measure) != (scope.page, scope.measure) or e.staff not in scope.staffs
                or bool(e.heads) == (e.rest_id is not None)
                or e.rhythm.conflicts or any(h.accidental_conflict for h in e.heads)):
            raise ValueError('unresolved scoped event role')
        for h in e.heads:
            glyph(h.id, ('notehead.filled', 'notehead.open', 'notehead.whole'))
            for i in h.accidental_sources: glyph(i, ACCIDENTALS)
        if e.rest_id is not None: glyph(e.rest_id, (e.rest_symbol,))
        for i in e.rhythm.flag_sources: glyph(i, FLAGS)
        for i in e.rhythm.dot_sources: glyph(i, (DOT,))
        if e.stem:
            member = canonical(e.stem)
            if member in stems or not member.startswith('paint:'):
                raise ValueError('missing or reused stem paint')
            stems.add(member)
        beams.update(f'paint:{i}' for i in e.rhythm.primary_beams + e.rhythm.secondary_beams)
    for p in placements:
        if ((p.scope_id, p.measure) != (scope.id, scope.measure) or p.staff not in scope.staffs
                or type(p.actual) is not int or not 2 <= p.actual <= 9
                or not p.normal_options or len(set(p.normal_options)) != len(p.normal_options)
                or any(type(n) is not int or not 1 <= n <= 8 or n == p.actual for n in p.normal_options)
                or any(type(i) is not int or i < 1 for i in p.halves)
                or len(p.halves) != 2 or not p.event_glyphs):
            raise ValueError('invalid or foreign bracket')
        glyph(p.numeral, ('tuplet.number',))
        ids = {f'paint:{i}' for i in p.halves}
        if len(ids) != 2 or ids & brackets: raise ValueError('reused bracket paint')
        brackets.update(ids)
    if stems & beams or stems & brackets or beams & brackets:
        raise ValueError('competing paint roles')
    return {f'glyph:{i}' for i in glyphs} | stems | beams | brackets


def review_timing_from_page(target_scope, scopes, results, ownership, event_read, rest_read,
                            matches, placements, *, capacity, spacing, rule_members, reference):
    """Use a complete requested page scope matrix, not selected peer replays.

    ``scopes`` must be the full independently laid-out page, ``results`` its
    regional paint inventories (which may be incomplete semantically), and
    ``rule_members`` the independent PDF rule-to-paint alias map. Instrument
    ownership and measure capacity must already be established. Single-staff or complete parallel-staff peer parts are supported; all
    staves must have independent exact cursors, and count as one part.
    Unknown auxiliary ink, crossing operations and ambiguous clocks abstain.
    No result of a previous consensus can be supplied as a peer clock.
    """
    scopes, results, matches, placements = map(tuple, (scopes, results, matches, placements))
    cap = F(capacity)
    by, rs = _scope_replays(scopes, results)
    if (not isinstance(target_scope, MeasureScope) or not isinstance(ownership, StaffOwnership)
            or not reference.strip() or cap <= 0 or not isfinite(spacing) or spacing <= 0
            or set(by) != set(rs) or any(not isinstance(r, RegionReplay) for r in rs.values())
            or by.get(target_scope.id) != target_scope or len(target_scope.staffs) != 1
            or event_read.page != target_scope.page or rest_read.page != target_scope.page
            or any(r.document != rs[target_scope.id].document for r in rs.values())
            or len({m.operation_id for m in matches}) != len(matches)
            or any(m.page != target_scope.page or m.occurrence.key.document != rs[target_scope.id].document for m in matches)
            or any(not isinstance(p, BracketPlacement) or p.scope_id not in by or p.document != rs[target_scope.id].document for p in placements)):
        raise ValueError('complete exact page inventory and independently bound target required')
    aliases = dict(rule_members)
    if any(not isinstance(k, str) or not isinstance(v, str) or not v.startswith('paint:') for k,v in aliases.items()):
        raise ValueError('independent rule aliases required')
    canonical = lambda m: aliases.get(m, m)
    bound = {}
    for b in ownership.bindings:
        if b.page == target_scope.page:
            bound.setdefault((b.system, b.part_id), []).append(b)
    for s in scopes:
        rows = sorted(bound.get((s.system, s.part_id), ()), key=lambda b:b.part_staff)
        if (len(s.region) != 4 or not all(isfinite(q) for q in s.region)
                or not (s.region[0] < s.region[2] and s.region[1] < s.region[3])
                or tuple(b.staff for b in rows) != s.staffs or not rows
                or tuple(b.part_staff for b in rows) != tuple(range(1, len(rows)+1))):
            raise ValueError('scope differs from independent staff ownership')
    columns = {}
    for s in scopes: columns.setdefault(_column(s), []).append(s)
    for col, ss in columns.items():
        if ({s.part_id for s in ss} != {p for system,p in bound if system == col[1]}
                or len({s.part_id for s in ss}) != len(ss)
                or any(a.region[1] < b.region[3] and b.region[1] < a.region[3]
                       for i,a in enumerate(ss) for b in ss[i+1:])):
            raise ValueError('incomplete or overlapping physical bar column')
    if {s.system for s in scopes} != {system for system,_ in bound}:
        raise ValueError('missing owned page system')
    # Derive structural exceptions only from actual path membership in every
    # fence where the same operation occurs. An unexplained glyph never becomes
    # a shared structural operation just because a caller listed its ID.
    member_owner = {}; occurrences = {}; atoms = {}
    structural = {s.id: {canonical(m) for m in s.structural_rules if canonical(m).startswith('paint:')}
                  for s in scopes}
    for sid, r in results:
        if len(set(r.accounted)) != len(r.accounted) or not set(r.accounted) <= {op.id for op in r.inventory}:
            raise ValueError('invalid independent source accounting')
        for op in r.inventory:
            if (len(set(op.members)) != len(op.members)
                    or (op.kind == 'path' and any(not m.startswith('paint:') for m in op.members))
                    or (op.kind == 'text' and any(not m.startswith('glyph:') for m in op.members))):
                raise ValueError('invalid or duplicate atomic member')
            for m in op.members:
                if member_owner.setdefault(m, op.id) != op.id: raise ValueError('aliased atomic source')
            occurrences.setdefault(op.id, []).append(sid); atoms[op.id] = op
    shared = {i for i, ids in occurrences.items() if atoms[i].kind == 'path' and atoms[i].members
              and all(m.startswith('paint:') for m in atoms[i].members)
              and all(set(atoms[i].members) <= structural[sid] for sid in ids)}
    crossings = audit_source_crossings(scopes, results, structural_operation_ids=shared)
    blocked = {sid for c in crossings for sid in c.scope_ids}
    match_by = {m.operation_id:m for m in matches}
    placed = {s.id:tuple(p for p in placements if p.scope_id == s.id) for s in scopes}
    def local_roles(s, events):
        roles = _roles(s, events, placed[s.id], match_by, canonical)
        if roles & structural[s.id]: raise ValueError('event aliases structural source')
        if not roles <= {m for op in rs[s.id].inventory for m in op.members}:
            raise ValueError('positive event absent from independent inventory')
        return roles
    def complete(r):
        return (r.audit.eligible and not r.audit.unexplained_pixels and not r.audit.unsupported_pixels
                and not r.audit.unresolved_sources and not r.differing_pixels
                and set(r.accounted) == {op.id for op in r.inventory})
    s = target_scope; r = rs[s.id]; ps = placed[s.id]
    if s.id in blocked: return PageTimingReview('unresolved-target-crossing',None,())
    basis = f'{reference} / target source hypotheses / {r.document} / {s.id}'
    if complete(r):
        if ps:
            status,events = _prepare_tuplet_scope(s,r,crossings,event_read,rest_read,matches,ps,
                capacity=cap,reference=basis,owned_overlaps=None)
        else:
            status,events = _prepare_scope(s,r,crossings,event_read,rest_read,matches,
                capacity=cap,reference=basis)
        if status != 'prepared': return PageTimingReview(status,None,())
    else:
        # Do not use missing marks as negative evidence on incomplete targets.
        events = tuple(e for e in (*event_read.events,*rest_read.events)
                       if (e.page,e.staff,e.measure) == (s.page,s.staffs[0],s.measure))
        basis += ' / incomplete replay; positive-event hypotheses only'
    try:
        roles = local_roles(s,events)
        if any(e.rest_id is not None and not e.rest_interval_reference for e in events):
            raise ValueError('missing rest interval')
    except ValueError:
        return PageTimingReview('unresolved-target-source',None,())
    unknown = tuple(sorted(op.id for op in r.inventory if op.id not in r.accounted
                    or not op.members or op.kind not in ('path','text')
                    or not set(op.members) <= roles | structural[s.id]))
    members = {m for op in r.inventory for m in op.members}
    # An already recognized but unassigned rhythmic source is a stronger
    # contradiction than an opaque residual and cannot be ignored.
    rhythmic = RHYTHMIC_GLYPHS | {'tuplet.number', 'notehead.slash', 'notehead.slash.open'}
    if ({f'paint:{i}' for i in event_read.unresolved_beams} & members
            or {f'glyph:{i}' for i in event_read.unresolved_heads + event_read.unresolved_relations} & members
            or any(f'glyph:{g.operation_id}' in members - roles and
           (g.preferred in rhythmic or any(a[0] in rhythmic for a in g.alternatives)) for g in matches)):
        return PageTimingReview('unresolved-target-rhythmic-membership',None,(),target_unexplained_operations=unknown)
    screen = _decode(s.staffs[0],events,ps,cap,basis,100000,512)
    target = ScopedTiming(s,r.document,screen,basis)
    if screen.status in ('unique','ambiguous'):
        try:
            _clocks(target, match_by, cap, peer=False)
        except ValueError:
            return PageTimingReview('unresolved-target-clock',None,(),target,unknown)
    if screen.status != 'ambiguous':
        return PageTimingReview('conditional-target-' + screen.status,None,(),target,unknown)
    attempts = []
    for peer in sorted(columns[_column(s)], key=lambda q:q.part_id):
        if peer.id == s.id: continue
        sid = peer.id; r = rs[sid]
        def abstain(status, unknown=()): attempts.append(PeerAttempt(sid,status,unexplained_operations=tuple(sorted(unknown))))
        if sid in blocked: abstain('unresolved-crossing'); continue
        if not complete(r):
            abstain('unresolved-visual', {op.id for op in r.inventory}-set(r.accounted)); continue
        basis = f'{reference} / independent local replay / {r.document} / {sid} / {r.audit.reference}'
        kw = dict(capacity=cap, reference=basis)
        if placed[sid]:
            out = screen_native_tuplet_measure(peer,r,crossings,event_read,rest_read,matches,placed[sid],spacing=spacing,**kw)
            if not out.unique: abstain(out.status); continue
            screens = out.staffs
        elif len(peer.staffs)>1:
            out = screen_native_parallel_staffs(peer,r,crossings,event_read,rest_read,matches,spacing=spacing,**kw)
            if not out.unique: abstain(out.status); continue
            screens = tuple(TupletStaffScreen(i,q.events,(TupletTiming(q.durations,q.durations,()),),'unique')
                            for i,q in out.staffs)
        else:
            out = screen_native_rhythm(peer,r,crossings,event_read,rest_read,matches,**kw)
            if not out.unique: abstain(out.status); continue
            screens = (TupletStaffScreen(peer.staffs[0],out.events,(TupletTiming(out.durations,out.durations,()),),'unique'),)
        try:
            roles = local_roles(peer,tuple(e for screen in screens for e in screen.events))
            peer_unknown = [op.id for op in r.inventory if not op.members or op.kind not in ('path','text')
                            or not set(op.members) <= roles | structural[sid]]
            if peer_unknown: abstain('unresolved-source-role',peer_unknown); continue
            if len(screens)==1:
                clock = ScopedTiming(peer,r.document,screens[0],basis)
                _clocks(clock,match_by,cap,peer=True)
            else:
                clock = ScopedPartTiming(peer,r.document,screens,basis)
                _part_clocks(clock,match_by,cap,spacing)
        except ValueError:
            abstain('unresolved-clock-source'); continue
        attempts.append(PeerAttempt(sid,'independent-clock-candidate',clock,source_operations=tuple(sorted(r.accounted))))
    clocks = tuple(a.clock for a in attempts if a.clock is not None)
    review = review_staff_timing(target,clocks,matches,capacity=cap,spacing=spacing)
    return PageTimingReview(review.status,review,tuple(attempts),target,unknown)
