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


@dataclass(frozen=True)
class SlashRhythmScreen:
    status: str
    events: tuple[SlashDuration, ...]
    reference: str


def screen_slash_rhythm(scope, replay, crossings, reads, matches, rules, *,
                        spacing, capacity, rule_members, filled_slash_ids,
                        nonrhythmic_members=(), rest_read=None, reference):
    """Test a pure, ordinary, undotted, single-voice slash measure.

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
    if len(scope.staffs) != 1:
        return no('unsupported-multiple-staves')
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
    if not excluded <= members or any(not k.startswith('glyph:') for k in excluded):
        raise ValueError('only present reviewed nonrhythmic glyph exclusions allowed')
    def rhythmic(label):
        return bool(label and (label.startswith(('notehead.', 'rest.', 'flag.')) or label == DOT))
    for key in members:
        if key.startswith('glyph:'):
            m = glyphs.get(key)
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
                or (p.scope_id,p.staff,p.measure) != (scope.id,scope.staffs[0],scope.measure)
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
    rest_marks = {k:m for k,m in glyphs.items() if k in members and m.preferred in RESTS}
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
            if (p.mark != rest_marks[key] or e is None or len(p.candidates)!=1
                    or p.candidates[0][:2] != (scope.staffs[0],scope.measure)
                    or (e.page,e.staff,e.measure) != (scope.page,scope.staffs[0],scope.measure)
                    or e.rest_id != p.mark.operation_id or e.rest_symbol != p.mark.preferred
                    or e.heads or e.stem is not None or not isfinite(e.x)
                    or not scope.region[0] < e.x < scope.region[2]
                    or e.rhythm.conflicts or e.rhythm.dot_sources or e.rhythm.flag_sources
                    or e.rhythm.primary_beams or e.rhythm.secondary_beams
                    or RESTS[p.mark.preferred] not in e.rhythm.durations):
                return no('unresolved-rest-membership')
            claims.add(key); rests.append(e)
    for rule in scope.structural_rules:
        atom=rule_members.get(rule)
        if atom in members and rule in replay.accounted_rules:
            if atom in claims:
                return no('competing-structural-role')
            excluded.add(atom)
    if claims & excluded or claims | excluded != members:
        return no('unexplained-source-member')
    rows=sorted([(p.x,p,m) for p,m,_ in placed]+[(e.x,e,None) for e in rests],key=lambda q:q[0])
    if any(b[0]<=a[0] for a,b in zip(rows,rows[1:])):
        return no('ambiguous-order')
    cursor=Fraction(0); events=[]
    for _,p,m in rows:
        if m is None:
            d=RESTS[p.rest_symbol]
            events.append(SlashDuration(None,None,cursor,d,None,replay.document,scope.page,scope.id,p.rest_id))
        else:
            flag=assigned.get(m.operation_id)
            d=FLAGS[flag.preferred] if flag else Fraction(1)
            events.append(SlashDuration(m.operation_id,p.stem,cursor,d,flag.operation_id if flag else None,
                                        replay.document,scope.page,scope.id))
        cursor+=d
    if cursor!=cap:
        return no('meter-mismatch')
    return SlashRhythmScreen('unique-ordinary-slash-candidate',tuple(events),reference)
