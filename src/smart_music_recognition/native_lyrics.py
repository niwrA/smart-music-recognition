"""Source-backed lyric lane and note-attachment candidates for native PDFs.

A reviewed lane trains on an earlier page of the exact document. A token
never supplies a missing note, character, syllable or rhythmic duration.
"""
from dataclasses import dataclass, replace
from statistics import median


@dataclass(frozen=True)
class LyricLaneProfile:
    document: str
    page: int
    part_id: str
    staff_index: int
    font_object: int
    baseline_spaces: float
    em_spaces: float
    examples: tuple[int, ...]


@dataclass(frozen=True)
class LyricToken:
    page: int
    document: str
    scope_id: str
    head_ids: tuple[int, ...]
    glyph_ids: tuple[int, ...]
    text: str
    box: tuple[float, float, float, float]
    syllabic: str | None = None


@dataclass(frozen=True)
class LyricSeparator:
    page: int
    document: str
    scope_id: str
    glyph_id: int
    left_heads: tuple[int, ...]
    right_heads: tuple[int, ...]


def calibrate_lyric_lane(glyphs, staff, scope, *, staff_index=0):
    """Use explicitly reviewed lyric letters, never the reference transcription."""
    gs = tuple(glyphs)
    if (len(gs) < 3 or len({g.operation_id for g in gs}) != len(gs)
            or len({(g.key.document, g.key.font_object, g.page) for g in gs}) != 1
            or not 0 <= staff_index < len(scope.staffs)
            or any(g.page != scope.page or not g.outline_box
                   or not (g.unicode_hint or '').isalpha() for g in gs)):
        raise ValueError('reviewed distinct lyric letters from one source lane required')
    offsets = [(g.origin[1]-staff.bottom)/staff.spacing for g in gs]
    sizes = [g.em_height/staff.spacing for g in gs]
    if min(offsets) <= 0 or max(offsets)-min(offsets) > .15 or max(sizes)/min(sizes) > 1.08:
        raise ValueError('consistent below-staff baseline and text size required')
    return LyricLaneProfile(gs[0].key.document, scope.page, scope.part_id,
                            staff_index, gs[0].key.font_object,
                            median(offsets), median(sizes),
                            tuple(g.operation_id for g in gs))


def _box(gs):
    boxes = [g.outline_box for g in gs]
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def read_native_lyrics(profile, glyphs, scopes, staves, anchors, *, page, document):
    """Find literal text and unique note-group alignment on held-out pages.

    Context gates attachment; it does not supply letters. Hyphens are kept
    only between consecutive, independently attached groups. A terminal
    hyphen is deliberately unresolved, as is an ambiguous note alignment.
    """
    gs, scopes, anchors = tuple(glyphs), tuple(scopes), tuple(anchors)
    if (document != profile.document or page <= profile.page
            or any(g.key.document != document or g.page != page for g in gs)
            or len({g.operation_id for g in gs}) != len(gs)
            or any(s.page != page for s in scopes) or any(a.page != page for a in anchors)):
        raise ValueError('same document and distinct held-out page required')
    tokens, separators = [], []
    for system in sorted({s.system for s in scopes}):
        ss = [s for s in scopes if s.system == system and s.part_id == profile.part_id
              and len(s.staffs) > profile.staff_index]
        if not ss or len({s.staffs for s in ss}) != 1:
            continue
        i = ss[0].staffs[profile.staff_index]
        staff = staves[i]
        spacing = staff.spacing
        left = min(s.region[0] for s in ss)
        right = max(s.region[2] for s in ss)
        lane = [g for g in gs if
                abs((g.origin[1]-staff.bottom)/spacing-profile.baseline_spaces) <= .85
                and left <= g.origin[0] <= right
                and abs(g.em_height/spacing/profile.em_spaces-1) <= .12
                and not (g.unicode_hint or '').isspace()]
        if not lane:
            continue
        # A second baseline, font role or absent outline within the lane
        # blocks this conservative single-line reader.
        if (max(g.origin[1] for g in lane)-min(g.origin[1] for g in lane) > .25*spacing
                or any(not g.outline_box or g.key.font_object != profile.font_object for g in lane)):
            continue
        lane.sort(key=lambda g: g.origin[0])
        groups = []
        for g in lane:
            previous = groups[-1][-1] if groups else None
            if previous is not None and g.unicode_hint == previous.unicode_hint == '-':
                # Engravers repeat a separator over a long inter-syllable
                # gap. Preserve every physical glyph as a single relation.
                groups[-1].append(g)
            elif (previous is None or g.unicode_hint == '-'
                    or previous.unicode_hint == '-'
                    or g.outline_box[0]-previous.outline_box[2] > .25*g.em_height):
                groups.append([g])
            else:
                groups[-1].append(g)
        found = {}
        for j, group in enumerate(groups):
            chars = [g.unicode_hint or '' for g in group]
            if any(len(c) != 1 or not (c.isalpha() or c in "'’.,!?") for c in chars):
                continue
            if not any(c.isalpha() for c in chars):
                continue
            box = _box(group)
            x = (box[0]+box[2])/2
            choices = [a for a in anchors if a.staff == i and a.kind == 'ordinary'
                       and abs(a.centre_x-x) <= .65*spacing]
            if len(choices) != 1:
                continue
            a = choices[0]
            owners = [s for s in ss if s.measure == a.measure
                      and s.region[0] <= a.centre_x <= s.region[2]
                      and s.region[1] <= box[1] <= box[3] <= s.region[3]
                      and box[0] < s.region[2] and box[2] > s.region[0]]
            if len(owners) == 1:
                found[j] = LyricToken(page, document, owners[0].id, a.head_ids,
                                       tuple(g.operation_id for g in group), ''.join(chars), box)
        # Avoid multiple tokens competing for the same attack.
        found = {j:t for j,t in found.items()
                 if sum(v.head_ids == t.head_ids for v in found.values()) == 1}
        if len(found) < 2:
            continue
        linked = set()
        for j in range(1, len(groups)-1):
            if (any(g.unicode_hint != '-' for g in groups[j])
                    or j-1 not in found or j+1 not in found):
                continue
            a, b = found[j-1], found[j+1]
            proposed = []
            cursor = a.box[2]
            for g in groups[j]:
                box = g.outline_box
                # Each literal hyphen must be distinct, between the
                # adjacent attached text groups, and in an exact scope.
                if not cursor <= box[0] < box[2] <= b.box[0]:
                    break
                owners = [s for s in ss if s.id in (a.scope_id,b.scope_id)
                          and s.region[0] <= box[0] <= box[2] <= s.region[2]
                          and s.region[1] <= box[1] <= box[3] <= s.region[3]]
                if len(owners) != 1:
                    break
                proposed.append(LyricSeparator(page,document,owners[0].id,
                                  g.operation_id,a.head_ids,b.head_ids))
                cursor = box[2]
            if len(proposed) == len(groups[j]):
                separators.extend(proposed)
                linked.add(j)
        # Only classify syllabification when both neighboring group relations
        # are observed. Missing or unresolved text at either end is unknown.
        for j, t in found.items():
            before = 'boundary' if j-1 in found else 'hyphen' if j-1 in linked else None
            after = 'boundary' if j+1 in found else 'hyphen' if j+1 in linked else None
            syllabic = {('boundary','boundary'):'single',
                        ('boundary','hyphen'):'begin',
                        ('hyphen','hyphen'):'middle',
                        ('hyphen','boundary'):'end'}.get((before,after))
            tokens.append(replace(t,syllabic=syllabic))
    # No glyph can belong to separate staff lanes or different tokens.
    from collections import Counter
    counts = Counter(g for t in tokens for g in t.glyph_ids)
    counts.update(s.glyph_id for s in separators)
    return (tuple(t for t in tokens if all(counts[g] == 1 for g in t.glyph_ids)),
            tuple(s for s in separators if counts[s.glyph_id] == 1))


def lyric_scope_claims(scope, read, *, document):
    tokens, separators = read
    return tuple(sorted({f'glyph:{g}' for t in tokens
                         if t.page == scope.page and t.document == document and t.scope_id == scope.id
                         for g in t.glyph_ids}
                        | {f'glyph:{s.glyph_id}' for s in separators if s.page == scope.page
                           and s.document == document and s.scope_id == scope.id}))
