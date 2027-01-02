"""Role-only local paint replays: a diagnostic, not annotation ownership.

A separately calibrated engraved dynamic can explain its own non-rhythmic
paint even when its staff/lane ownership remains unresolved. Never promote
a local mask to measure coverage, a peer clock, or an exportable event.
"""
from dataclasses import dataclass
from math import isfinite

from .glyph_evidence import FrozenGlyphProfile, GlyphMatch
from .native_events import NativeEventRead
from .native_pdf_inventory import RegionReplay, RegionRequest
from .native_rests import NativeRestRead
from .native_tuplets import BracketPlacement
from .symbol_dictionary import DICTIONARY

_DYNAMIC_IDENTITIES = frozenset(
    k for k in DICTIONARY if k.startswith('dynamic.') and k != 'dynamic.text'
)


@dataclass(frozen=True)
class LocalDynamicReview:
    """Only newly explained local operations; no event or coverage objects."""

    status: str
    document: str
    page: int
    region: tuple[float, float, float, float]
    explained_operations: tuple[str, ...]
    remaining_operations: tuple[str, ...]
    clipped_operations: tuple[str, ...]


def _members(read, rests, placements):
    protected = set(read.unresolved_heads + read.unresolved_relations)
    protected.update(p.mark.operation_id for p in rests.placements)
    protected.update(p.numeral for p in placements)
    for e in (*read.events, *rests.events):
        protected.update(e.head_ids + e.rhythm.flag_sources + e.rhythm.dot_sources)
        protected.update(i for h in e.heads for i in h.accidental_sources)
        if e.rest_id is not None:
            protected.add(e.rest_id)
    return {f'glyph:{i}' for i in protected}


def _same_crop(requested, replayed, scale):
    # Batch replay reports the outward pixel-aligned rectangle within the
    # canonical frame. Do not equate arbitrary nearby or smaller crops.
    if (len(requested) != 4 or len(replayed) != 4 or not isfinite(scale) or scale <= 0
            or not all(isfinite(x) for x in (*requested, *replayed))):
        return False
    if not (requested[0] < requested[2] and requested[1] < requested[3]
            and replayed[0] < replayed[2] and replayed[1] < replayed[3]):
        return False
    eps = 1e-6
    return all(-eps <= delta <= 1 / scale + eps for delta in
               (requested[0] - replayed[0], requested[1] - replayed[1],
                replayed[2] - requested[2], replayed[3] - requested[3]))


def _validate(request, result, matches, profile, event_read, rest_read, placements,
              spacing, rule_members):
    if (not isinstance(request, RegionRequest) or not isinstance(result, RegionReplay)
            or not isinstance(profile, FrozenGlyphProfile)
            or not isinstance(event_read, NativeEventRead)
            or not isinstance(rest_read, NativeRestRead)
            or not request.id or not request.reference.strip()
            or not _same_crop(request.region, result.region, result.scale)
            or profile.document != result.document or profile.training_through >= result.page
            or event_read.page != result.page or rest_read.page != result.page
            or any(e.page != result.page for e in (*event_read.events, *rest_read.events))
            or any(p.mark.page != result.page or p.mark.occurrence.key.document != result.document
                   for p in rest_read.placements)
            or not isfinite(spacing) or spacing <= 0
            or any(not isinstance(p, BracketPlacement) or p.document != result.document
                   for p in placements)
            or any(not isinstance(m, GlyphMatch) or m.page != result.page
                   or m.occurrence.key.document != result.document for m in matches)
            or len({m.operation_id for m in matches}) != len(matches)
            or len(set(request.accepted_members)) != len(request.accepted_members)):
        raise ValueError('exact local replay, earlier reviewed profile and same-page evidence required')
    if any(not isinstance(k, str) or not isinstance(v, str) or not v.startswith('paint:')
           or k.startswith('glyph:') for k, v in rule_members.items()):
        raise ValueError('only structural rule to paint mappings are supported')
    ids = {op.id for op in result.inventory}
    member_list = [m for op in result.inventory for m in op.members]
    if (len(ids) != len(result.inventory) or len(member_list) != len(set(member_list))
            or len(set(result.accounted)) != len(result.accounted)
            or not set(result.accounted) <= ids
            or set(result.audit.unresolved_sources) != ids - set(result.accounted)):
        raise ValueError('distinct atomic replay inventory and consistent accounting required')
    claimed = {rule_members.get(m, m) for m in request.accepted_members}
    expected = {op.id for op in result.inventory if op.members and set(op.members) <= claimed}
    if expected != set(result.accounted):
        raise ValueError('baseline replay must correspond exactly to the original request')
    return {f'glyph:{m.operation_id}': m for m in matches}


def propose_local_dynamic_replay(request, baseline, matches, profile, event_read,
                                 rest_read, placements=(), *, spacing, rule_members=None):
    """Extend only the exact unexplained, wholly dynamic text atoms in a crop.

    The crop and initial source claims come from independent local geometry.
    We rederive each identity from an earlier-page frozen profile, excluding
    all event/rest/tuplet and unresolved rhythmic evidence. A compound atom
    containing an unclassified or competing glyph is never partially claimed.
    Return None when no additional role can be supported.
    """
    matches, placements = tuple(matches), tuple(placements)
    rules = {} if rule_members is None else dict(rule_members)
    by = _validate(request, baseline, matches, profile, event_read, rest_read,
                   placements, spacing, rules)
    protected = _members(event_read, rest_read, placements)
    added = set()
    l, t, r, b = baseline.region
    for op in baseline.inventory:
        if (op.id in baseline.accounted or op.kind != 'text' or not op.members
                or protected.intersection(op.members)):
            continue
        row = tuple(by.get(m) for m in op.members)
        if any(m is None for m in row):
            continue
        confirmed = []
        for m in row:
            fresh = profile.match(m.occurrence, spacing, scope=profile.scope)
            if (m != fresh or fresh.status != 'preferred' or fresh.preferred not in _DYNAMIC_IDENTITIES
                    or not fresh.alternatives or any(a[0] != fresh.preferred for a in fresh.alternatives)
                    or fresh.box is None):
                break
            x, y, a, z = fresh.box
            # A clipped atom is still an entirely identified source
            # operation. Only its locally observed paint is explained;
            # its ownership and full geometric extent remain unresolved.
            if not (x < a and y < z and x < r and a > l and y < b and z > t):
                break
            confirmed.append(fresh.preferred)
        if len(confirmed) == len(row) and len(set(confirmed)) == 1:
            added.update(op.members)
    if not added:
        return None
    return RegionRequest(request.id + '-local-dynamic-role-only', request.region,
                         tuple(sorted(set(request.accepted_members) | added)),
                         request.reference + ' / exact local dynamic identity only; ownership unresolved')


def confirm_local_dynamic_replay(request, baseline, rechecked, matches, profile, event_read,
                                 rest_read, placements=(), *, spacing, rule_members=None):
    """Confirm a second independent replay of exactly the same local inventory.

    Partial progress is reportable but only full exact paint accounting returns
    a complete *local diagnostic*. Even that result must not close a measure,
    resolve ownership, admit a peer clock or issue RhythmCoverage.
    """
    matches, placements = tuple(matches), tuple(placements)
    rules = {} if rule_members is None else dict(rule_members)
    extended = propose_local_dynamic_replay(request, baseline, matches, profile, event_read,
                                            rest_read, placements, spacing=spacing, rule_members=rules)
    if extended is None:
        raise ValueError('no positively derived dynamic role extension')
    _validate(extended, rechecked, matches, profile, event_read, rest_read,
              placements, spacing, rules)
    if (baseline.document != rechecked.document or baseline.page != rechecked.page
            or baseline.region != rechecked.region or baseline.scale != rechecked.scale
            or baseline.inventory != rechecked.inventory
            or baseline.accounted_rules != rechecked.accounted_rules
            or not set(baseline.accounted) <= set(rechecked.accounted)):
        raise ValueError('same independent local source inventory and structural rules required')
    added = set(rechecked.accounted) - set(baseline.accounted)
    remaining = tuple(sorted({op.id for op in rechecked.inventory} - set(rechecked.accounted)))
    if not added:
        raise ValueError('dynamic extension did not explain any atomic operation')
    complete = (not remaining and rechecked.audit.eligible and not rechecked.differing_pixels
                and not rechecked.audit.unexplained_pixels and not rechecked.audit.unsupported_pixels
                and not rechecked.audit.residual_boxes)
    by = {f'glyph:{m.operation_id}': m for m in matches}
    l, t, r, b = rechecked.region
    clipped = []
    for op in rechecked.inventory:
        if op.id not in added:
            continue
        if any(not (l <= by[m].box[0] < by[m].box[2] <= r
                    and t <= by[m].box[1] < by[m].box[3] <= b) for m in op.members):
            clipped.append(op.id)
    return LocalDynamicReview('complete-local-role-diagnostic' if complete else 'unresolved-local-role-diagnostic',
                              rechecked.document, rechecked.page, rechecked.region, tuple(sorted(added)),
                              remaining, tuple(sorted(clipped)))
