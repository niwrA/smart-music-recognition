"""Positive opening-header roles for independent native written clocks.

A clef or a conventional, corroborated key-signature run may explain its own
paint; this establishes neither an empty key nor a meter or inherited pitch.
"""
from collections import defaultdict
from dataclasses import dataclass

from .glyph_evidence import ReviewedGlyph
from .native_header_consensus import propose_continuation_fences
from .native_peer_auxiliary import _source_context, _validated_event_heads, _inside, _exact_glyph
from .vector_context import ClefReference, locate_vector_clefs
from .vector_notes import HEADS
from .native_rests import RESTS
from .native_rhythmic_slashes import SLASH_HEADS


@dataclass(frozen=True)
class HeaderRole:
    document: str
    page: int
    scope_id: str
    staff: int
    members: tuple[str, ...]
    part_id: str
    key_support_staffs: tuple[int, ...] = ()


def propose_peer_header_roles(scopes, event_read, rest_read, matches, placements,
                              attachment_sources, clef_references):
    """Re-derive optional positive header roles from independent page geometry.

    Only opening clefs with an earlier-page reviewed placement and a unique
    later event anchor are admitted. A signature additionally needs aligned
    conventional glyphs in at least three distinct instrument parts of this
    system. Mixed, cancellation, meter and rest-only openings remain outside
    this bounded reader. Do not waive possible event accidentals.
    """
    scopes, matches, placements, refs = map(tuple, (scopes, matches, placements, clef_references))
    head_by, rule_by, owners = _source_context(scopes, matches, attachment_sources)
    page = scopes[0].page
    doc = matches[0].occurrence.key.document
    if (event_read.page != page or rest_read.page != page
            or not refs or any(not isinstance(r, ClefReference)
                or not isinstance(r.reviewed, ReviewedGlyph)
                or r.source.key.document != doc or r.source.page >= page for r in refs)):
        raise ValueError('earlier-page reviewed native clef geometry required')
    staves = attachment_sources.staves
    contexts = locate_vector_clefs(matches, staves, refs, page=page)
    by = {m.operation_id: m for m in matches}
    protected = set(event_read.unresolved_heads + event_read.unresolved_relations)
    protected.update(p.numeral for p in placements)
    for e in (*event_read.events, *rest_read.events):
        protected.update(e.head_ids + e.rhythm.flag_sources + e.rhythm.dot_sources)
        protected.update(i for h in e.heads for i in h.accidental_sources)
        if e.rest_id is not None:
            protected.add(e.rest_id)
    valid = _validated_event_heads(event_read, attachment_sources, head_by, rule_by, owners)
    columns = defaultdict(list)
    for s in scopes:
        if s.measure == 0:
            columns[s.system, s.region[0], s.region[2]].append(s)

    out = []
    for (system, left, right), rows in columns.items():
        local = {i: s for s in rows for i in s.staffs}
        if len(local) != sum(len(s.staffs) for s in rows):
            raise ValueError('exclusive header staff ownership required')
        eligible = {}
        for i, s in local.items():
            sf = staves[i]
            c = contexts[i].preferred
            if c is None:
                continue
            g = c.match
            if (not _exact_glyph(g) or g.operation_id in protected
                    or not _inside(g.box, s.region)):
                continue
            # A clef must precede an independent, uniquely placed pitched
            # event in the same fence. Unresolved event geometry cannot
            # supply the anchor; a possible earlier event vetoes the role.
            anchors = [h.match.box[0] for h, p, e, owner in valid.values()
                       if owner == s and p.staff == i]
            if not anchors:
                continue
            first = min(anchors)
            if g.box[2] + .15 * sf.spacing >= first:
                continue
            prior_body = False
            for m in matches:
                labels = {m.preferred, *(a[0] for a in m.alternatives)}
                if not labels.intersection(HEADS | RESTS | SLASH_HEADS):
                    continue
                x, y = m.occurrence.origin
                box = m.box or m.occurrence.outline_box
                if box is not None:
                    x = box[0]
                    y = (box[1] + box[3]) / 2
                if (left <= x < g.box[2] + .15 * sf.spacing
                        and sf.top - 2 * sf.spacing <= y <= sf.bottom + 2 * sf.spacing):
                    prior_body = True
                    break
            if not prior_body:
                eligible[i] = (g, first)
        # Reuse the earlier conservative continuation grammar rather than
        # reinterpret accidentals from meter or proximity alone.
        fences = propose_continuation_fences(matches,
            tuple(h for h, _, _, _ in valid.values()), staves,
            tuple(contexts[i] for i in eligible), page=page,
            boundaries=(left, right)) if len(eligible) >= 3 else ()
        key_by = {}
        for f in fences:
            s = local[f.staff]
            ids = f.signature.glyph_ids
            # The existing consensus counts staves; require independent
            # physical instrument owners here, and reject competing labels.
            if (len({local[i].part_id for i in f.corroborating_staffs}) < 3
                    or any(i in protected or not _exact_glyph(by[i])
                           or not _inside(by[i].box, s.region) for i in ids)):
                continue
            # Withhold keys near the first head where an onset accidental
            # could compete. Existing event attachments always veto.
            if eligible[f.staff][1] - max(by[i].box[2] for i in ids) <= 1.55 * staves[f.staff].spacing:
                continue
            key_by[f.staff] = (ids, f.corroborating_staffs)
        for i, (g, _) in eligible.items():
            ids, support = key_by.get(i, ((), ()))
            out.append(HeaderRole(doc, page, local[i].id, i,
                       tuple(f'glyph:{j}' for j in (g.operation_id, *ids)),
                       local[i].part_id, support))
    occurrences = defaultdict(int)
    for role in out:
        for member in role.members:
            occurrences[member] += 1
    return tuple(role for role in out if all(occurrences[m] == 1 for m in role.members))


def confirmed_header_members(roles, results):
    """Confirm complete atomic header groups in exactly their own fence.

    Neither a guessed claim nor an exact visual mask alone establishes the
    role. Text-showing operations with unknown or foreign members stay
    unresolved. Do not borrow header paint across an instrument boundary.
    """
    results = tuple(results)
    out = {sid: set() for sid, _ in results}
    if len(out) != len(results):
        raise ValueError('distinct independent regional replays required')
    roles = tuple(roles)
    if len({r.staff for r in roles}) != len(roles):
        raise ValueError('unique physical opening staff required')

    def confirm(role, wanted):
        seen = set()
        ok = bool(wanted)
        for sid, r in results:
            for op in r.inventory:
                if not wanted.intersection(op.members):
                    continue
                if (sid != role.scope_id or r.document != role.document or r.page != role.page
                        or op.kind != 'text' or op.id not in r.accounted or not set(op.members) <= wanted):
                    ok = False
                seen.update(op.members)
        return ok and seen == wanted and role.scope_id in out

    full = {r.staff: r for r in roles if len(set(r.members)) == len(r.members)
            and confirm(r, set(r.members))}
    for role in roles:
        wanted = set(role.members)
        if role.staff in full and (len(role.members) == 1 or len({
                full[i].part_id for i in role.key_support_staffs if i in full
                and len(full[i].members) > 1
                and role.staff in full[i].key_support_staffs}) >= 3):
            out[role.scope_id].update(wanted)
        elif role.members and confirm(role, {role.members[0]}):
            # A clef can be independent of an unresolved key, but not when
            # one atomic text-showing operation draws both.
            out[role.scope_id].add(role.members[0])
    return out
