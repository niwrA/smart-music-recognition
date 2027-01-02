"""Derive provisional peer-part clocks from independently replayed notation.

No peer is fitted to the target or admitted on reference agreement. A peer
must independently satisfy the existing ordinary/bracket rhythm screen and
account for every atomic source member in its fence with an explicit role.
The target may be incomplete: the result is diagnostic, never export approval.
"""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from math import isfinite
from .glyph_relations import FLAGS, ACCIDENTALS, DOT
from .native_measure_scopes import MeasureScope, audit_source_crossings, _scope_replays
from .native_pdf_inventory import RegionReplay
from .native_owned_overlap import (OwnedOverlapRead, propose_owned_overlaps,
                                   confirm_owned_overlaps, foreign_overlap_members)
from .native_rhythm_screen import (RHYTHMIC_GLYPHS, _prepare_scope, _screen_native_rhythm,
                                   _screen_native_parallel_staffs)
from .native_score import StaffOwnership
from .native_timing_consensus import (ScopedTiming, ScopedPartTiming, ScopedSlashTiming, TimingReview,
                                      _clocks, _part_clocks, _slash_clocks, _review_staff_timing)
from .native_tuplet_screen import (TupletStaffScreen, TupletTiming, _decode,
                                  _prepare_tuplet_scope, _screen_native_tuplet_measure)
from .native_tuplets import BracketPlacement
from .native_arcs import read_native_arcs
from .native_linear_connections import read_linear_connections
from .native_strokes import StraightStroke
from .native_peer_auxiliary import (derive_peer_auxiliary_roles, auxiliary_scope_claims, derive_peer_slash_reads,
    _source_context, _validated_event_heads)
from .native_slash_rhythm import _screen_slash_rhythm, slash_flag_geometry
from .native_rhythmic_slashes import SLASH_HEADS
from .native_peer_text import propose_peer_text_spans, confirmed_text_members
from .native_peer_headers import propose_peer_header_roles, confirmed_header_members
from .native_spanning_annotations import (classify_annotation_crossings, spanning_scope_claims,
    propose_annotation_spans, exclusive_annotation_spans)
from .vector_shapes import PaintedPath
from .vector_notes import PlacedHead, HEADS
from .vector_evidence import VectorStaff


@dataclass(frozen=True)
class PeerAttempt:
    scope_id: str
    status: str
    clock: ScopedTiming | ScopedPartTiming | ScopedSlashTiming | None = None
    unexplained_operations: tuple[str, ...] = ()
    source_operations: tuple[str, ...] = ()


@dataclass(frozen=True)
class PageTimingReview:
    status: str
    review: TimingReview | None
    peers: tuple[PeerAttempt, ...]
    target: ScopedTiming | None = None
    target_unexplained_operations: tuple[str, ...] = ()


@dataclass(frozen=True)
class PeerArcSources:
    """Independent native arc/hairpin/stroke geometry, never transcribed timing."""
    paths: tuple[PaintedPath, ...]
    heads: tuple[PlacedHead, ...]
    staves: tuple[VectorStaff, ...]
    strokes: tuple[StraightStroke, ...] = ()


def _peer_curve_context(scopes,event_read,matches,sources,rule_members,placements):
    """Validate shared native source evidence before either shape reader."""
    scopes, matches = tuple(scopes), tuple(matches)
    if (not scopes or not isinstance(sources, PeerArcSources)
            or len({m.operation_id for m in matches}) != len(matches)
            or not matches or any(m.page != scopes[0].page for m in matches)
            or len({m.occurrence.key.document for m in matches}) != 1
            or event_read.page != scopes[0].page):
        raise ValueError('same-page independent arc inputs required')
    match_by = {m.operation_id:m for m in matches}
    if ({h.match.operation_id for h in sources.heads} != {m.operation_id for m in matches
                if m.status=='preferred' and m.preferred in HEADS and m.box is not None}
            or any(match_by.get(h.match.operation_id) != h.match for h in sources.heads)):
        raise ValueError('complete arc head placement matrix must match current source')
    doc = matches[0].occurrence.key.document
    reserved = {rule_members.get(m,m) for s in scopes for m in s.structural_rules}
    reserved.update(f'paint:{i}' for i in event_read.unresolved_beams)
    for p in placements:
        if not isinstance(p,BracketPlacement) or p.document!=doc or p.scope_id not in {s.id for s in scopes}:
            raise ValueError('exact same-page bracket sources required')
        reserved.update(f'paint:{i}' for i in p.halves)
    # Even competing staff placements may identify a source as a stem or
    # ledger. Do not waive that paint through a nonrhythmic arc hypothesis.
    reserved.update(rule_members.get(stem.rule.source,stem.rule.source)
                    for h in sources.heads for pos in h.positions for stem in pos.stems)
    reserved.update(rule_members.get(ledger.source,ledger.source)
                    for h in sources.heads for pos in h.positions for ledger in pos.ledgers)
    for e in event_read.events:
        if e.stem: reserved.add(rule_members.get(e.stem,e.stem))
        reserved.update(f'paint:{i}' for i in e.rhythm.primary_beams + e.rhythm.secondary_beams)
    if (any(not isinstance(p,PaintedPath) or p.page!=scopes[0].page for p in sources.paths)
            or len({p.operation_id for p in sources.paths})!=len(sources.paths)):
        raise ValueError('distinct native page paint paths required')
    if (any(not isinstance(p,StraightStroke) or (p.document,p.page)!=(doc,scopes[0].page)
            for p in sources.strokes) or len({p.operation_id for p in sources.strokes})!=len(sources.strokes)
            or {p.operation_id for p in sources.paths}&{p.operation_id for p in sources.strokes}):
        raise ValueError('distinct source-bound stroke-only paint required')
    return scopes,matches,doc,reserved


def propose_peer_arc_spans(scopes, event_read, matches, sources, *, rule_members, placements=()):
    """Recognize positive same-staff arcs for written-clock paint accounting.

    Both endpoints must belong to uniquely placed native head events. A curve
    can be an unresolved tie/slur without changing written onset or duration;
    neither interpretation is asserted. Unassigned/competing paint remains
    unresolved, even if it is visually curve-shaped.
    """
    scopes,matches,doc,reserved = _peer_curve_context(scopes,event_read,matches,sources,rule_members,placements)
    events = {}
    for e in event_read.events:
        for h in e.heads:
            events.setdefault(h.id, []).append((e.staff,e.measure,h.step))
    heads = {h.match.operation_id:h.position for h in sources.heads}
    unresolved = set(event_read.unresolved_heads)
    def endpoint(i):
        p = heads.get(i)
        return p is not None and i not in unresolved and events.get(i) == [(p.staff,p.measure,p.step)]
    reads = read_native_arcs(sources.paths,sources.heads,scopes,sources.staves,
                            document=doc,page=scopes[0].page)
    return tuple(link.span for r in reads if (link:=r.preferred) is not None
                 and not reserved.intersection(link.span.members)
                 and endpoint(link.left_head) and endpoint(link.right_head))



def propose_peer_hairpin_spans(scopes,event_read,matches,sources,*,rule_members,placements=()):
    """Positive closed hairpin shapes in independent nonstaff lanes.

    Local or contiguous same-part spans are admitted only when no
    structural, stem, ledger, beam or bracket role competes. A lane is
    rechecked against all physical staves and the scope fence, not trusted
    just because it has an annotation label. No dynamics or timing values
    are inferred. Exact atomic replay is required by the clock reader.
    """
    scopes,matches,doc,reserved = _peer_curve_context(scopes,event_read,matches,sources,rule_members,placements)
    if not any(s.annotation_lanes for s in scopes):return ()
    if (any(not isinstance(st,VectorStaff) or len(st.lines)!=5 or
            not isfinite(st.spacing) or st.spacing<=0 or
            any(abs((r.y0+r.y1)/2-(st.top+i*st.spacing))>.15*st.spacing
                for i,r in enumerate(st.lines)) for st in sources.staves)
            or any(not s.staffs or any(not 0<=i<len(sources.staves) for i in s.staffs) for s in scopes)):
        raise ValueError('independent five-line staff geometry required for hairpins')
    fenced=[]
    for s in scopes:
        if any(not s.region[1]<sources.staves[i].top<sources.staves[i].bottom<s.region[3]
               for i in s.staffs):
            raise ValueError('staff geometry differs from physical owner fence')
        lanes=[]
        spacing=min(sources.staves[i].spacing for i in s.staffs)
        for lane in s.annotation_lanes:
            if (len(lane)!=4 or not all(isfinite(q) for q in lane)
                    or not (s.region[0]<=lane[0]<lane[2]<=s.region[2]
                            and s.region[1]<=lane[1]<lane[3]<=s.region[3])):
                continue
            # The joined reader assumes the standard per-bar inset. A
            # narrower caller-supplied lane cannot authorize a larger box.
            if abs(lane[0]-s.region[0]-.15*spacing)>1e-6 or abs(lane[2]-s.region[2]+.15*spacing)>1e-6:
                continue
            if any(lane[1]<st.bottom+.45*st.spacing and lane[3]>st.top-.45*st.spacing
                   for st in sources.staves):
                continue
            if s.annotation_lanes.count(lane)==1:lanes.append(lane)
        fenced.append(replace(s,annotation_lanes=tuple(lanes)))
    # Keep competing roles visible even when the shape is a strong match.
    spans=propose_annotation_spans(fenced,sources.staves,(),sources.paths,
                                    document=doc,page=scopes[0].page)
    return tuple(c for c in spans if not reserved.intersection(c.members))


def propose_peer_linear_spans(scopes,event_read,matches,sources,*,rule_members,placements=()):
    """Positive same-staff straight connectors with independently placed endpoints.

    This is only an unresolved graphical relation: neither a glissando nor
    its playback, duration, or pitch alteration is inferred. Require an
    actual direct source stroke rather than a directionless rule box.
    """
    scopes,matches,doc,reserved = _peer_curve_context(scopes,event_read,matches,sources,rule_members,placements)
    if not sources.strokes:return ()
    if (any(not isinstance(st,VectorStaff) or len(st.lines)!=5 or
            not isfinite(st.spacing) or st.spacing<=0 or
            any(abs((r.y0+r.y1)/2-(st.top+i*st.spacing))>.15*st.spacing
                for i,r in enumerate(st.lines)) for st in sources.staves)
            or any(not s.staffs or any(not 0<=i<len(sources.staves) for i in s.staffs) for s in scopes)):
        raise ValueError('independent five-line staff geometry required for connectors')
    owners={(staff,s.measure):s for s in scopes for staff in s.staffs}
    events={}
    for e in event_read.events:
        for h in e.heads:events.setdefault(h.id,[]).append((e,h))
    heads={h.match.operation_id:h for h in sources.heads}
    unresolved=set(event_read.unresolved_heads)
    def endpoint(i):
        h=heads.get(i);p=h.position if h is not None else None;links=events.get(i,())
        if p is None or i in unresolved or len(links)!=1:return False
        e,n=links[0];scope=owners.get((p.staff,p.measure))
        if (scope is None or (p.staff,p.measure,p.step)!=(e.staff,e.measure,n.step)
                or e.rhythm.conflicts or n.accidental_conflict):return False
        sf=sources.staves[p.staff];l,t,r,b=h.match.box;cx,cy=(l+r)/2,(t+b)/2
        residual=abs((cy-sf.top)/sf.spacing-p.step/2)
        return (scope.region[0]<=l<r<=scope.region[2] and scope.region[1]<=t<b<=scope.region[3]
                and scope.region[1]<sf.top<sf.bottom<scope.region[3] and sf.left<=cx<=sf.right
                and isfinite(p.residual) and residual<=.15 and abs(p.residual-residual)<=1e-6)
    # The source ordinal is already canonical. A contradictory alias cannot
    # turn a different actual painted atom into this stroke.
    strokes=tuple((p.member,p.points,p.width) for p in sources.strokes
                  if p.member not in reserved and rule_members.get(p.member,p.member)==p.member)
    reads=read_linear_connections(strokes,sources.heads,scopes,sources.staves,
                                  document=doc,page=scopes[0].page)
    def no_unknown_head_between(link):
        # A possible but unplaced head/slash in this physical lane must not
        # disappear merely because it was not in the positive anchor list.
        left,right=(heads[i].match.box for i in (link.left_head,link.right_head))
        x0,x1=(left[0]+left[2])/2,(right[0]+right[2])/2
        scope=owners[link.staff,link.measures[0]]
        for m in matches:
            if m.operation_id in (link.left_head,link.right_head) or m.box is None:continue
            if not (m.preferred in HEADS|SLASH_HEADS or any(a[0] in HEADS|SLASH_HEADS for a in m.alternatives)):continue
            l,t,r,b=m.box
            if not (x0<(l+r)/2<x1 and scope.region[1]<b and t<scope.region[3]):continue
            h=heads.get(m.operation_id)
            if h is None or h.position is None or h.position.staff==link.staff:return False
        return True
    return tuple(link.span for link in reads if endpoint(link.left_head) and endpoint(link.right_head)
                 and no_unknown_head_between(link))


def _confirmed_linear_spans(spans,results):
    """Require every predicted region to contain the exact same replayed S atom.

    Other span families retain their existing confirmation contracts. A
    geometric cross-bar stroke cannot count in only one crop, nor justify a
    foreign, compound or unaccounted paint operation.
    """
    results=tuple(results)
    out=[]
    for c in spans:
        if c.role!='unresolved-linear-connection':out.append(c);continue
        observed=[(sid,op,op.id in r.accounted) for sid,r in results
                  for op in r.inventory if set(op.members).intersection(c.members)]
        if (len(c.members)==1 and observed and len(observed)==len(c.scope_ids)
                and {sid for sid,_,_ in observed}==set(c.scope_ids)
                and all(ok and op.kind=='path' and op.operator=='S' and op.members==c.members
                        and op==observed[0][1] for _,op,ok in observed)):
            out.append(c)
    return tuple(out)


def propose_peer_notation_spans(scopes,event_read,matches,sources,*,rule_members,placements=()):
    """Re-derive exclusive arc, hairpin and connector roles from the exact native page."""
    scopes,matches,placements=map(tuple,(scopes,matches,placements))
    kw=dict(rule_members=rule_members,placements=placements)
    return exclusive_annotation_spans((
        *propose_peer_arc_spans(scopes,event_read,matches,sources,**kw),
        *propose_peer_hairpin_spans(scopes,event_read,matches,sources,**kw),
        *propose_peer_linear_spans(scopes,event_read,matches,sources,**kw)))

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


def _atomic_crossings(scopes, results, aliases):
    """Audit the complete physical page; only shared structural paths are exempt."""
    # Derive structural exceptions only from actual path membership in every
    # fence where the same operation occurs. An unexplained glyph never becomes
    # a shared structural operation just because a caller listed its ID.
    canonical = lambda m: aliases.get(m, m)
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
    return crossings, structural


def _overlap_proposals(scopes, results, crossings, structural, event_read, rest_read,
                       match_by, placed, aliases, auxiliary=None):
    """Independent positive event sources; never use paint-region inclusion as ownership.

    If a local role inventory is inconsistent, no operation crossing that
    scope is eligible. Keep known unresolved event members out of proposals.
    An exact re-render remains necessary before a proposal is usable.
    """
    canonical = lambda m: aliases.get(m, m)
    claims = {}
    auxiliary = auxiliary or {}
    invalid = set()
    for s in scopes:
        events = tuple(e for e in (*event_read.events, *rest_read.events)
                       if (e.page, e.measure) == (s.page, s.measure) and e.staff in s.staffs)
        try:
            roles = _roles(s, events, placed[s.id], match_by, canonical)
            aux = auxiliary.get(s.id,set())
            if roles & (structural[s.id] | aux) or aux & structural[s.id]:
                raise ValueError('event or auxiliary aliases another role')
            roles.update(aux)
        except ValueError:
            invalid.add(s.id)
            roles = set()
        claims[s.id] = roles
    unresolved = ({f'glyph:{i}' for i in event_read.unresolved_heads + event_read.unresolved_relations}
                  | {f'paint:{i}' for i in event_read.unresolved_beams})
    proposals = propose_owned_overlaps(scopes, results, crossings, claims,
                                      rule_members=aliases, allow_adjacent_measure=True)
    return tuple(p for p in proposals if not (set(p.crossing.scope_ids) & invalid
                                             or set(p.operation.members) & unresolved))


def propose_peer_timing_overlaps(scopes, results, event_read, rest_read, matches, placements, *,
                                 rule_members, attachment_sources=None):
    """First-pass, positive event-owned overlaps for a second exact replay.

    Return the original crossing audit and proposed foreign visual claims.
    Use extend_overlap_requests and confirm_owned_overlaps before passing
    the resulting read to review_timing_from_page. No clock is derived here.
    """
    scopes, results, matches, placements = map(tuple, (scopes, results, matches, placements))
    by, rs = _scope_replays(scopes, results)
    aliases = dict(rule_members)
    if (not by or set(by) != set(rs) or any(not isinstance(r, RegionReplay) for r in rs.values())
            or event_read.page != scopes[0].page or rest_read.page != scopes[0].page
            or len({m.operation_id for m in matches}) != len(matches)
            or any(m.page != scopes[0].page or m.occurrence.key.document != results[0][1].document for m in matches)
            or any(not isinstance(p, BracketPlacement) or p.scope_id not in by
                   or p.document != results[0][1].document for p in placements)
            or any(not isinstance(k, str) or not isinstance(v, str) or not v.startswith('paint:')
                   for k,v in aliases.items())):
        raise ValueError('complete independent page evidence required')
    crossings, structural = _atomic_crossings(scopes, results, aliases)
    match_by = {m.operation_id:m for m in matches}
    placed = {s.id:tuple(p for p in placements if p.scope_id == s.id) for s in scopes}
    auxiliary = _attachment_claims(scopes,results[0][1].document,event_read,rest_read,matches,placements,
                                   attachment_sources,aliases)
    return crossings, _overlap_proposals(scopes, results, crossings, structural,
                                        event_read, rest_read, match_by, placed, aliases, auxiliary)


def _attachment_claims(scopes, document, event_read, rest_read, matches, placements,
                       attachment_sources, aliases):
    if attachment_sources is None:return {s.id:set() for s in scopes}
    roles = derive_peer_auxiliary_roles(scopes,event_read,rest_read,matches,placements,attachment_sources,
                                       rule_members=aliases)
    return {s.id:set(auxiliary_scope_claims(s,roles,document=document)) for s in scopes}


def review_timing_from_page(target_scope, scopes, results, ownership, event_read, rest_read,
                            matches, placements, *, capacity, spacing, rule_members, reference,
                            owned_overlaps=None, arc_sources=None, attachment_sources=None, text_sources=None,
                            clef_references=()):
    """Use a complete requested page scope matrix, not selected peer replays.

    ``scopes`` must be the full independently laid-out page, ``results`` its
    regional paint inventories (which may be incomplete semantically), and
    ``rule_members`` the independent PDF rule-to-paint alias map. Instrument
    ownership and measure capacity must already be established. Single-staff
    or complete parallel-staff peer parts are supported; all staves must
    have independent exact cursors, and count as one part.
    Unknown auxiliary ink, unconfirmed crossing operations and ambiguous clocks abstain.
    A confirmed two-pass event ownership read excludes foreign paint only
    from receiving regions; original independent inventories are retained.
    Optional native arc geometry permits positive same-part arc, hairpin and
    straight-connector accounting without deciding tie/slur/connector semantics
    or played durations. Optional native
    attachment sources positively identify conventional ledger lines,
    attached articulations and engraved dynamics, not playback effects.
    Optional earlier-page reviewed text lanes re-derive literal lyric roles
    from the independent page geometry and exact atomic replay. No result
    of a previous consensus can be supplied as a peer clock. With independent
    attachment sources, complete ordinary or mixed pitched/slash/rest peers may
    vote without assigning a pitch to the slash. Earlier-page clef references
    additionally permit independently replayed positive opening-header roles;
    no meter or empty signature is inferred.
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
    crossings, structural = _atomic_crossings(scopes, results, aliases)
    match_by = {m.operation_id:m for m in matches}
    placed = {s.id:tuple(p for p in placements if p.scope_id == s.id) for s in scopes}
    auxiliary = _attachment_claims(scopes,rs[target_scope.id].document,event_read,rest_read,matches,
                                   placements,attachment_sources,aliases)
    clef_references = tuple(clef_references)
    if clef_references:
        header_roles = propose_peer_header_roles(scopes,event_read,rest_read,matches,placements,
                                                 attachment_sources,clef_references)
        header_claims = confirmed_header_members(header_roles,results)
        for sid in auxiliary:
            if auxiliary[sid] & header_claims[sid]:
                raise ValueError('header aliases another auxiliary role')
            auxiliary[sid].update(header_claims[sid])
    # Re-derive exclusive positive roles from the current page; a supplied
    # confirmation is not permission to hide arbitrary or stale paint.
    if owned_overlaps is not None:
        if not isinstance(owned_overlaps, OwnedOverlapRead) or owned_overlaps.annotations:
            raise ValueError('only independently confirmed event overlaps supported')
        supported = _overlap_proposals(scopes, results, crossings, structural,
                                       event_read, rest_read, match_by, placed, aliases, auxiliary)
        if (len(set(owned_overlaps.explained)) != len(owned_overlaps.explained)
                or any(p not in supported for p in owned_overlaps.explained)):
            raise ValueError('overlap proof lacks an exclusive current event owner')
        confirmed = confirm_owned_overlaps(scopes, results, crossings, owned_overlaps.explained)
        if confirmed != owned_overlaps:
            raise ValueError('overlap proof differs from current complete page replay')
        crossings = confirmed.unresolved
    # Span claims are independently re-derived from native geometry; neither
    # a free-form claim list nor an expression/tie interpretation can waive ink.
    span_roles = {s.id:set() for s in scopes}
    text_roles = {s.id:set() for s in scopes}
    spans = ()
    if arc_sources is not None:
        spans = propose_peer_notation_spans(scopes,event_read,matches,arc_sources,rule_members=aliases,
                                       placements=placements)
    if text_sources is not None:
        text_spans = propose_peer_text_spans(scopes,event_read,rest_read,matches,placements,
                                            attachment_sources,text_sources)
        text_roles = confirmed_text_members(text_spans,results)
        # An unsupported text source may not waive any crossing. Require
        # complete atomic replay of the entire independently derived token.
        text_spans = tuple(c for c in text_spans if set(c.members)<=
                           set().union(*(text_roles[sid] for sid in c.scope_ids)))
        spans = exclusive_annotation_spans((*spans,*text_spans))
    spans = _confirmed_linear_spans(spans,results)
    if spans:
        span_read = classify_annotation_crossings(scopes,results,crossings,spans,rule_members=aliases)
        crossings = span_read.unresolved
        for s in scopes:
            span_roles[s.id] = set(spanning_scope_claims(s,spans,document=rs[s.id].document)) & {
                m for op in rs[s.id].inventory if op.id in rs[s.id].accounted for m in op.members}
            text_roles[s.id] &= span_roles[s.id]
    else:
        text_roles = {s.id:set() for s in scopes}
    # The owned-overlap screen also consults .unresolved: preserve its
    # confirmed event proofs while removing only independently explained spans
    # from that blocker list for this timing review.
    screen_overlaps = (OwnedOverlapRead(owned_overlaps.explained, crossings)
                       if owned_overlaps is not None else None)
    blocked = {sid for c in crossings for sid in c.scope_ids}
    foreign = {s.id:foreign_overlap_members(s, rs[s.id], owned_overlaps) for s in scopes}
    def local_roles(s, events):
        roles = _roles(s, events, placed[s.id], match_by, canonical)
        aux = auxiliary[s.id]
        if (roles & (structural[s.id] | foreign[s.id] | aux | span_roles[s.id])
                or aux & (structural[s.id] | foreign[s.id] | span_roles[s.id])):
            raise ValueError('event or auxiliary aliases another role')
        if not (roles | aux) <= {m for op in rs[s.id].inventory for m in op.members}:
            raise ValueError('positive event or auxiliary source absent from independent inventory')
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
                capacity=cap,reference=basis,owned_overlaps=screen_overlaps,_confirmed_text=text_roles[s.id])
        else:
            status,events = _prepare_scope(s,r,crossings,event_read,rest_read,matches,
                capacity=cap,reference=basis,owned_overlaps=screen_overlaps,_confirmed_text=text_roles[s.id])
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
                    or not set(op.members) <= roles | structural[s.id] | foreign[s.id] | span_roles[s.id] | auxiliary[s.id]))
    members = {m for op in r.inventory for m in op.members} - foreign[s.id]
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
    slash_reads=derive_peer_slash_reads(scopes,event_read,matches,placements,attachment_sources,rule_members=aliases) if (
        attachment_sources is not None and any(m.preferred in SLASH_HEADS for m in matches)) else ()
    native_head_valid=None
    for peer in sorted(columns[_column(s)], key=lambda q:q.part_id):
        if peer.id == s.id: continue
        sid = peer.id; r = rs[sid]
        def abstain(status, unknown=()): attempts.append(PeerAttempt(sid,status,unexplained_operations=tuple(sorted(unknown))))
        if sid in blocked: abstain('unresolved-crossing'); continue
        if not complete(r):
            abstain('unresolved-visual', {op.id for op in r.inventory}-set(r.accounted)); continue
        basis = f'{reference} / independent local replay / {r.document} / {sid} / {r.audit.reference}'
        members={m for op in r.inventory for m in op.members}
        slash_marks=[g for g in matches if f'glyph:{g.operation_id}' in members and
                     (g.preferred in SLASH_HEADS or any(a[0] in SLASH_HEADS for a in g.alternatives))]
        if slash_marks and attachment_sources is not None:
            # Independently complete ordinary or mixed slash parts only.
            # Slash tuplets and foreign overlap still abstain.
            if placed[sid] or foreign[sid] or any(not op.members or op.kind not in ('text','path') for op in r.inventory):
                abstain('unresolved-slash-scope');continue
            confirmed=auxiliary[sid]|span_roles[sid]
            if (auxiliary[sid]&span_roles[sid] or confirmed&structural[sid]
                    or not confirmed<=members or any(set(op.members)&confirmed and not set(op.members)<=confirmed for op in r.inventory)):
                abstain('unresolved-slash-auxiliary');continue
            # Unresolved ordinary glyph/beam roles cannot be waived. Slash
            # flags themselves are resolved afresh by the slash grammar.
            if ({f'paint:{i}' for i in event_read.unresolved_beams}&members
                    or {f'glyph:{i}' for i in event_read.unresolved_heads}&members):
                abstain('unresolved-slash-competing-role');continue
            flag_marks=[g for g in matches if f'glyph:{g.operation_id}' in members and
                        (g.preferred in FLAGS or any(a[0] in FLAGS for a in g.alternatives))]
            # An ordinary flag may participate in a mixed clock only when
            # its positive owner agrees with independent stem geometry and
            # no possible slash stem competes for it. Never reassign it merely
            # to make the measure fit.
            local_pitched=tuple(e for e in event_read.events if
                any(f'glyph:{i}' in members for i in e.head_ids))
            if local_pitched:
                if native_head_valid is None:
                    head_by,rule_by,physical_owners=_source_context(scopes,matches,attachment_sources)
                    native_head_valid=_validated_event_heads(event_read,attachment_sources,head_by,rule_by,physical_owners)
                if any(i not in native_head_valid or native_head_valid[i][2]!=e or native_head_valid[i][3]!=peer
                       for e in local_pitched for i in e.head_ids):
                    abstain('unresolved-mixed-head-ownership');continue
                try:
                    local_roles(peer,local_pitched)
                except ValueError:
                    abstain('unresolved-mixed-source-role');continue
            rule_by={q.source:q for q in attachment_sources.rules}
            flag_conflict=False; slash_flags={}
            for g in flag_marks:
                owners=[e for e in local_pitched if g.operation_id in e.rhythm.flag_sources]
                ordinary={(st.rule.source,st.direction) for h in attachment_sources.heads
                    for p in h.positions for st in p.stems
                    if slash_flag_geometry(g,st.rule,st.direction,attachment_sources.staves[p.staff].spacing)}
                slash={(p.stem,p.direction) for read in slash_reads for p in read.candidates
                    if slash_flag_geometry(g,rule_by[p.stem],p.direction,attachment_sources.staves[p.staff].spacing)}
                if (owners and (len(owners)!=1 or ordinary!={(owners[0].stem,owners[0].direction)} or slash)
                        or not owners and (ordinary or len(slash)!=1)):
                    flag_conflict=True;break
                if not owners:slash_flags[g.operation_id]=next(iter(slash))
            if flag_conflict:
                abstain('unresolved-slash-competing-flag');continue
            try:
                out=_screen_slash_rhythm(peer,r,crossings,slash_reads,matches,attachment_sources.rules,
                    spacing=spacing,capacity=cap,rule_members={q:canonical(q) for q in (
                        *peer.structural_rules,*(r0.source for r0 in attachment_sources.rules))},
                    filled_slash_ids=tuple(g.operation_id for g in slash_marks if g.preferred=='notehead.slash'),
                    open_slash_ids=tuple(g.operation_id for g in slash_marks if g.preferred=='notehead.slash.open'),
                    rest_read=rest_read,pitched_read=event_read if local_pitched else None,
                    reference=basis,_confirmed_auxiliary=confirmed)
                if out.status not in ('unique-ordinary-slash-candidate','unique-mixed-slash-candidate'):
                    abstain(out.status);continue
                if {e.flag:(e.stem,e.direction) for e in out.events if e.flag is not None}!=slash_flags:
                    abstain('unresolved-slash-flag-geometry');continue
                stems=tuple(e.native.stem if e.native is not None else e.stem for e in out.events)
                clock=ScopedSlashTiming(peer,r.document,out,basis,tuple((stem,canonical(stem)) for stem in stems if stem))
                _slash_clocks(clock,match_by,cap,spacing)
            except ValueError:
                abstain('unresolved-slash-clock-source');continue
            attempts.append(PeerAttempt(sid,'independent-clock-candidate',clock,source_operations=tuple(sorted(r.accounted))))
            continue
        kw = dict(capacity=cap, reference=basis, owned_overlaps=screen_overlaps,_confirmed_text=text_roles[sid])
        if placed[sid]:
            out = _screen_native_tuplet_measure(peer,r,crossings,event_read,rest_read,matches,placed[sid],spacing=spacing,**kw)
            if not out.unique: abstain(out.status); continue
            screens = out.staffs
        elif len(peer.staffs)>1:
            out = _screen_native_parallel_staffs(peer,r,crossings,event_read,rest_read,matches,spacing=spacing,**kw)
            if not out.unique: abstain(out.status); continue
            screens = tuple(TupletStaffScreen(i,q.events,(TupletTiming(q.durations,q.durations,()),),'unique')
                            for i,q in out.staffs)
        else:
            out = _screen_native_rhythm(peer,r,crossings,event_read,rest_read,matches,**kw)
            if not out.unique: abstain(out.status); continue
            screens = (TupletStaffScreen(peer.staffs[0],out.events,(TupletTiming(out.durations,out.durations,()),),'unique'),)
        try:
            roles = local_roles(peer,tuple(e for screen in screens for e in screen.events))
            peer_unknown = [op.id for op in r.inventory if not op.members or op.kind not in ('path','text')
                            or not set(op.members) <= roles | structural[sid] | foreign[sid] | span_roles[sid] | auxiliary[sid]]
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
    review = _review_staff_timing(target,clocks,matches,capacity=cap,spacing=spacing)
    return PageTimingReview(review.status,review,tuple(attempts),target,unknown)
