"""Bounded, source-owned monophonic rhythmic slash candidates, never pitches."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

FLAGS = {'flag.eighth': Fraction(1, 2), 'flag.sixteenth': Fraction(1, 4),
         'flag.thirty_second': Fraction(1, 8)}
RESTS = {'rest.half': Fraction(2), 'rest.quarter': Fraction(1),
         'rest.eighth': Fraction(1, 2), 'rest.sixteenth': Fraction(1, 4),
         'rest.thirty_second': Fraction(1, 8)}
DOT = 'dot.augmentation'
SLASH = 'notehead.slash'


@dataclass(frozen=True)
class SlashDuration:
    head: int | None
    stem: str | None
    onset: Fraction
    duration: Fraction
    flag: int | None
    document: str
    page: int
    scope_id: str
    rest: int | None = None
    staff: int | None = None
    whole_measure_rest: bool = False
    direction: str | None = None


@dataclass(frozen=True)
class SlashRhythmScreen:
    status: str
    events: tuple[SlashDuration, ...]
    reference: str


def screen_slash_rhythm(scope, replay, crossings, reads, matches, rules, *,
                        spacing, capacity, rule_members, filled_slash_ids,
                        nonrhythmic_members=(), annotation_labels=(), rest_read=None, reference):
    """Test an ordinary, undotted slash/rest measure, one voice per staff.

    ``reads`` are native rhythmic slash placements. ``rule_members`` are
    independently aligned rule-to-paint aliases from the replay reader.
    Filled slash IDs must be separately reviewed as the filled written family.
    Other glyph members must have an independently reviewed nonrhythmic role;
    unknown glyph identities and all rhythmic alternatives block that role.
    The entire region must be replayed, not only the slash head boxes.
    Ordinary positively placed rests are allowed. No beams, dots, tuplets,
    mixed pitched notation or playback.
    """
    cap = Fraction(capacity)
    if (cap <= 0 or not isfinite(spacing) or spacing <= 0 or not reference.strip()
            or len(scope.region) != 4 or len(replay.region) != 4
            or not isfinite(replay.scale) or replay.scale <= 0 or replay.page != scope.page
            or any(not isfinite(v) for v in (*scope.region, *replay.region))
            or any(abs(a-b) > 1/replay.scale+1e-6 for a,b in zip(scope.region,replay.region))):
        raise ValueError('exact physical region and positive rhythm scope required')
    def no(reason):
        return SlashRhythmScreen(reason, (), reference)
    if not scope.staffs or len(set(scope.staffs))!=len(scope.staffs):
        raise ValueError('distinct physical staves required')
    if any(scope.id in c.scope_ids for c in crossings):
        return no('unresolved-crossing')
    ops = {o.id:o for o in replay.inventory}
    if (len(ops) != len(replay.inventory) or not replay.audit.eligible or replay.differing_pixels
            or set(replay.accounted) != set(ops) or any(not o.members for o in ops.values())):
        return no('incomplete-replay')
    members = {m for o in ops.values() for m in o.members}
    if len(members) != sum(len(o.members) for o in ops.values()):
        return no('repeated-source-member')
    matches = tuple(matches); reads = tuple(reads); rules = tuple(rules)
    glyphs = {f'glyph:{m.operation_id}':m for m in matches}
    by_rule = {r.source:r for r in rules}
    if (len(glyphs) != len(matches) or len(by_rule) != len(rules)
            or any(m.page != scope.page or m.occurrence.key.document != replay.document for m in matches)):
        raise ValueError('distinct same-document source evidence required')
    excluded = set(nonrhythmic_members)
    # Ordinary text annotations are independently recognized by the
    # fenced text parser, not by the musical glyph profile. Keep the
    # original typed evidence instead of fabricating a GlyphMatch.
    from .native_annotations import ChordLabelCandidate, DynamicLabelCandidate, _CHORD, _DYNAMIC, _inside
    annotations=set()
    for c in annotation_labels:
        if (not isinstance(c,(ChordLabelCandidate,DynamicLabelCandidate))
                or c.document!=replay.document or c.page!=scope.page
                or not c.glyph_ids or len(set(c.glyph_ids))!=len(c.glyph_ids)
                or not any(_inside(c.box,lane) for lane in scope.annotation_lanes)
                or not (_CHORD if isinstance(c,ChordLabelCandidate) else _DYNAMIC).fullmatch(c.label)
                or (isinstance(c,ChordLabelCandidate) and len(c.label)<2)):
            raise ValueError('exact local positive text annotation required')
        keys={f'glyph:{i}' for i in c.glyph_ids}
        if annotations&keys or not keys<=members:
            raise ValueError('exclusive observed annotation membership required')
        annotations.update(keys)
    excluded.update(annotations)
    if not excluded <= members or any(not k.startswith('glyph:') for k in excluded):
        raise ValueError('only present reviewed nonrhythmic glyph exclusions allowed')
    def rhythmic(label):
        return bool(label and (label.startswith(('notehead.', 'rest.', 'flag.', 'tuplet.')) or label == DOT))
    for key in members:
        if key.startswith('glyph:'):
            m = glyphs.get(key)
            if m is None and key in annotations:continue
            if m is None or m.status != 'preferred' or not m.preferred:
                return no('unknown-glyph')
            if any(rhythmic(a[0]) for a in m.alternatives if a[0] != m.preferred):
                return no('competing-rhythmic-identity')
            if rhythmic(m.preferred) and key in excluded:
                return no('rhythmic-source-excluded')
    local = [r for r in reads if f'glyph:{r.mark.operation_id}' in members]
    heads = {k for k,m in glyphs.items() if k in members and m.preferred == SLASH}
    if not local or len(local) != len(heads) or {f'glyph:{r.mark.operation_id}' for r in local} != heads:
        return no('unresolved-slash-membership')
    if {int(k.split(':')[1]) for k in heads} != set(filled_slash_ids):
        return no('unresolved-written-slash-family')
    claims = set(heads); placed = []
    for r in local:
        m = r.mark; p = r.preferred
        if (p is None or m != glyphs[f'glyph:{m.operation_id}'] or m.box is None
                or (p.scope_id,p.measure) != (scope.id,scope.measure) or p.staff not in scope.staffs
                or p.direction not in ('up','down') or not isfinite(p.x)
                or not scope.region[0] < p.x < scope.region[2]):
            return no('unresolved-slash-ownership')
        stem = by_rule.get(p.stem); atom = rule_members.get(p.stem)
        if (stem is None or atom not in members or not atom.startswith('paint:')
                or atom in claims or atom in excluded or p.stem not in replay.accounted_rules
                or p.stem in scope.structural_rules):
            return no('unresolved-stem-membership')
        claims.add(atom); placed.append((p,m,stem))
    flags = {k:m for k,m in glyphs.items() if k in members and m.preferred in FLAGS}
    assigned = {}
    for key,m in flags.items():
        if m.box is None:
            return no('unresolved-flag')
        l,t,r,b = m.box; ox,oy = m.occurrence.origin
        eligible = []
        for p,head,stem in placed:
            x=(stem.x0+stem.x1)/2; y=stem.y0 if p.direction=='up' else stem.y1
            inward=b-y if p.direction=='up' else y-t
            if (l-.25*spacing <= x <= r+.25*spacing and t-.25*spacing <= y <= b+.25*spacing
                    and abs(ox-x)<=.22*spacing and abs(oy-y)<=.30*spacing and inward>=.6*spacing):
                eligible.append(head.operation_id)
        if len(eligible)!=1 or eligible[0] in assigned:
            return no('unresolved-flag')
        assigned[eligible[0]]=m; claims.add(key)
    rest_marks = {k:m for k,m in glyphs.items() if k in members and m.preferred in RESTS.keys()|{'rest.whole'}}
    rests = []
    if rest_marks:
        if rest_read is None or rest_read.page != scope.page:
            return no('unresolved-rest-membership')
        placements = [p for p in rest_read.placements if f'glyph:{p.mark.operation_id}' in rest_marks]
        if (len(placements) != len(rest_marks) or
                {f'glyph:{p.mark.operation_id}' for p in placements} != set(rest_marks)):
            return no('unresolved-rest-membership')
        for p in placements:
            key=f'glyph:{p.mark.operation_id}'; e=p.event
            if (p.mark != rest_marks[key] or len(p.candidates)!=1
                    or p.candidates[0][0] not in scope.staffs or p.candidates[0][1]!=scope.measure):
                return no('unresolved-rest-membership')
            staff=p.candidates[0][0]
            if p.mark.preferred=='rest.whole':
                # A whole-rest glyph can also represent a full measure.
                # Only a sole staff event may use this interpretation.
                if (e is not None or p.reason!='unresolved-whole-or-multimeasure-rest'
                        or p.mark.box is None
                        or any(q.staff==staff for q,_,_ in placed)
                        or sum(q.candidates[0][0]==staff for q in placements if len(q.candidates)==1)!=1):
                    return no('unresolved-rest-membership')
                x=p.mark.box[0]
                if not isfinite(x) or not scope.region[0]<x<scope.region[2]:
                    return no('unresolved-rest-membership')
                rests.append((staff,x,p.mark.operation_id,cap,True))
            else:
                if (e is None or (e.page,e.staff,e.measure) != (scope.page,staff,scope.measure)
                        or e.rest_id != p.mark.operation_id or e.rest_symbol != p.mark.preferred
                        or e.heads or e.stem is not None or not isfinite(e.x)
                        or not scope.region[0] < e.x < scope.region[2]
                        or e.rhythm.conflicts or e.rhythm.dot_sources or e.rhythm.flag_sources
                        or e.rhythm.primary_beams or e.rhythm.secondary_beams
                        or RESTS[p.mark.preferred] not in e.rhythm.durations):
                    return no('unresolved-rest-membership')
                rests.append((staff,e.x,e.rest_id,RESTS[e.rest_symbol],False))
            claims.add(key)
    for rule in scope.structural_rules:
        atom=rule_members.get(rule)
        if atom in members and rule in replay.accounted_rules:
            if atom in claims:
                return no('competing-structural-role')
            excluded.add(atom)
    if claims & excluded or claims | excluded != members:
        return no('unexplained-source-member')
    events=[]; points=[]
    for staff in scope.staffs:
        rows=[(p.x,p,m) for p,m,_ in placed if p.staff==staff]
        rows.extend((x,(rid,d,whole),None) for i,x,rid,d,whole in rests if i==staff)
        rows.sort(key=lambda q:q[0])
        if not rows:return no('unresolved-staff-membership')
        if any(b[0]<=a[0] for a,b in zip(rows,rows[1:])):
            return no('ambiguous-order')
        cursor=Fraction(0)
        for x,p,m in rows:
            if m is None:
                rid,d,whole=p
                events.append(SlashDuration(None,None,cursor,d,None,replay.document,scope.page,scope.id,rid,staff,whole))
            else:
                flag=assigned.get(m.operation_id)
                d=FLAGS[flag.preferred] if flag else Fraction(1)
                events.append(SlashDuration(m.operation_id,p.stem,cursor,d,flag.operation_id if flag else None,
                                            replay.document,scope.page,scope.id,staff=staff,direction=p.direction))
                points.append((staff,cursor,x))
            cursor+=d
        if cursor!=cap:return no('meter-mismatch')
    # Compare slash onsets only; centered full-measure rests need not align.
    for j,(i,t,x) in enumerate(points):
        for k,u,y in points[j+1:]:
            if i==k:continue
            if (t==u and abs(x-y)>1.2*spacing) or (t<u and x-y>.35*spacing) or (t>u and y-x>.35*spacing):
                return no('unresolved-parallel-onset-geometry')
    return SlashRhythmScreen('unique-ordinary-slash-candidate',tuple(events),reference)
