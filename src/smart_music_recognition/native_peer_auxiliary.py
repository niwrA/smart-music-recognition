"""Positive auxiliary ink roles for independent native written clocks.

The source of a role is a uniquely placed event or a positively fenced
annotation lane, not the mere inclusion of paint in a regional replay. This
layer does not assign duration, pitch, voice, velocity or playback effects.
"""
from collections import defaultdict
from dataclasses import dataclass
from math import isfinite

from .glyph_evidence import GlyphMatch
from .native_annotations import embedded_dynamic_candidates
from .native_articulations import articulation_anchors, associate_articulations
from .native_measure_scopes import MeasureScope
from .native_tuplets import BracketPlacement
from .native_rhythmic_slashes import SLASH_HEADS, read_native_slashes, slash_articulation_anchors
from .vector_evidence import Rule, VectorStaff
from .vector_notes import HEADS, PlacedHead, _ledger_evidence


@dataclass(frozen=True)
class PeerAttachmentSources:
    """Complete independent glyph placement, staff and rule evidence."""
    heads: tuple[PlacedHead, ...]
    staves: tuple[VectorStaff, ...]
    rules: tuple[Rule, ...]


@dataclass(frozen=True)
class AuxiliaryRole:
    document: str
    page: int
    scope_id: str
    member: str
    role: str
    head_ids: tuple[int, ...]
    box: tuple[float, float, float, float]


def _inside(box, region):
    return (len(box)==4 and all(isfinite(x) for x in box)
            and region[0]<=box[0]<box[2]<=region[2]
            and region[1]<=box[1]<box[3]<=region[3])


def _exact_glyph(g):
    return (g.status=='preferred' and g.preferred and g.box is not None
            and all(a[0]==g.preferred for a in g.alternatives))


def _required_steps(step):
    return tuple(range(-2,step-1,-2) if step<-1 else range(10,step+1,2) if step>9 else ())


def _source_context(scopes, matches, sources):
    if (not scopes or not isinstance(sources,PeerAttachmentSources)
            or any(not isinstance(s,MeasureScope) for s in scopes)
            or len({s.id for s in scopes})!=len(scopes) or len({s.page for s in scopes})!=1
            or not matches or any(not isinstance(m,GlyphMatch) or m.page!=scopes[0].page for m in matches)
            or len({m.operation_id for m in matches})!=len(matches)
            or len({m.occurrence.key.document for m in matches})!=1
            or any(not isinstance(h,PlacedHead) for h in sources.heads)
            or len({h.match.operation_id for h in sources.heads})!=len(sources.heads)):
        raise ValueError('distinct complete same-page auxiliary source matrix required')
    match_by={m.operation_id:m for m in matches}
    head_by={h.match.operation_id:h for h in sources.heads}
    if (set(head_by)!={m.operation_id for m in matches
                       if m.status=='preferred' and m.preferred in HEADS and m.box is not None}
            or any(match_by[i]!=h.match for i,h in head_by.items())):
        raise ValueError('complete current head placement matrix required')
    if (any(not isinstance(r,Rule) for r in sources.rules)
            or len({r.source for r in sources.rules})!=len(sources.rules)):
        raise ValueError('distinct independent page rules required')
    rule_by={r.source:r for r in sources.rules}
    for st in sources.staves:
        if (not isinstance(st,VectorStaff) or len(st.lines)!=5 or not isfinite(st.spacing)
                or st.spacing<=0 or not isfinite(st.left) or not isfinite(st.right)
                or st.left>=st.right or any(rule_by.get(r.source)!=r for r in st.lines)
                or len({r.source for r in st.lines})!=5
                or any(abs((r.y0+r.y1)/2-(st.top+i*st.spacing))>.15*st.spacing
                       for i,r in enumerate(st.lines))):
            raise ValueError('exact independent five-line staff lattice required')
    owners={}
    for s in scopes:
        if (not _inside(s.region,s.region) or not s.staffs
                or any(not 0<=i<len(sources.staves) for i in s.staffs)):
            raise ValueError('valid physical measure fence and staff required')
        for i in s.staffs:
            if (i,s.measure) in owners:raise ValueError('exclusive physical staff measure required')
            st=sources.staves[i]
            if not s.region[1]<st.top<st.bottom<s.region[3]:
                raise ValueError('staff lattice differs from physical owner fence')
            owners[i,s.measure]=s
    if {i for i,_ in owners}!=set(range(len(sources.staves))):
        raise ValueError('all independent physical staves must be represented')
    if any(not 0<=p.staff<len(sources.staves) for h in sources.heads for p in h.positions):
        raise ValueError('head position refers to an absent staff')
    return head_by,rule_by,owners


def _validated_event_heads(event_read, sources, head_by, rule_by, owners, head_events=None):
    """Positive event-head membership and independent staff-lattice geometry."""
    if head_events is None:
        head_events=defaultdict(list)
        for e in event_read.events:
            for h in e.heads:head_events[h.id].append((e,h))
    unresolved=set(event_read.unresolved_heads)
    # Event identity alone is not geometric proof. Validate the claimed head
    # position against the independently measured staff lattice.
    valid={}
    for i,h in head_by.items():
        p=h.position; links=head_events.get(i,())
        if p is None or len(links)!=1 or i in unresolved or not _exact_glyph(h.match):continue
        e,nh=links[0]; sf=sources.staves[p.staff]; scope=owners.get((p.staff,p.measure))
        l,t,r,b=h.match.box; x,y=(l+r)/2,(t+b)/2
        if (scope is None or (p.staff,p.measure,p.step)!=(e.staff,e.measure,nh.step)
                or not _inside(h.match.box,scope.region) or not sf.left<=x<=sf.right
                or type(p.step) is not int or not -12<=p.step<=20
                or abs((y-sf.top)/sf.spacing-p.step/2)>.15
                or not isfinite(p.residual) or abs(p.residual-abs((y-sf.top)/sf.spacing-p.step/2))>1e-6
                or any(rule_by.get(stem.rule.source)!=stem.rule for stem in p.stems)
                or (e.stem is not None and (len(p.stems)!=1 or p.stems[0].rule.source!=e.stem
                                            or p.stems[0].direction!=e.direction))
                or (e.stem is None and (p.stems or h.match.preferred!='notehead.whole'))):
            continue
        valid[i]=(h,p,e,scope)
    return valid


def derive_peer_slash_reads(scopes,event_read,matches,placements,sources,*,rule_members):
    """Re-derive slash geometry, withholding all competing ordinary roles."""
    scopes,matches,placements=map(tuple,(scopes,matches,placements))
    _source_context(scopes,matches,sources)
    page=scopes[0].page; doc=matches[0].occurrence.key.document
    if event_read.page!=page or any(p.document!=doc or p.scope_id not in {s.id for s in scopes} for p in placements):
        raise ValueError('same-page event and bracket evidence required')
    canonical=lambda m:rule_members.get(m,m)
    occupied={canonical(r.source) for st in sources.staves for r in st.lines}
    occupied.update(canonical(m) for s in scopes for m in s.structural_rules)
    occupied.update(canonical(r.rule.source) for h in sources.heads for p in h.positions for r in p.stems)
    occupied.update(canonical(r.source) for h in sources.heads for p in h.positions for r in p.ledgers)
    occupied.update(canonical(e.stem) for e in event_read.events if e.stem)
    occupied.update(f'paint:{i}' for e in event_read.events for i in e.rhythm.primary_beams+e.rhythm.secondary_beams)
    occupied.update(f'paint:{i}' for i in event_read.unresolved_beams)
    occupied.update(f'paint:{i}' for p in placements for i in p.halves)
    forbidden=tuple(r.source for r in sources.rules if canonical(r.source) in occupied)
    reads=read_native_slashes(matches,sources.rules,scopes,sources.staves,page=page,document=doc,occupied_stems=forbidden)
    from dataclasses import replace
    by_atom=defaultdict(set)
    for r in reads:
        for p in r.candidates:by_atom[canonical(p.stem)].add(r.mark.operation_id)
    return tuple(replace(r,conflict='competing-source-role') if
                 not _exact_glyph(r.mark) or any(len(by_atom[canonical(p.stem)])>1 or
                     not canonical(p.stem).startswith('paint:') for p in r.candidates)
                 else r for r in reads)

def derive_peer_auxiliary_roles(scopes,event_read,rest_read,matches,placements,sources,*,rule_members):
    """Propose positively identified ledger, articulation and dynamic paint.

    Ledger roles recheck the complete intervening staff-lattice sequence
    against exact independent rules and canonical paint aliases. A ledger
    suggested by a competing/unsupported head or a rhythmic paint role is
    withheld. Articulation roles require an exclusive attached event and no
    nearby unresolved head; dynamic glyphs require one nonstaff lane.
    Returned proposals must still be independently replayed.
    """
    scopes,matches,placements=map(tuple,(scopes,matches,placements))
    head_by,rule_by,owners=_source_context(scopes,matches,sources)
    page=scopes[0].page; doc=matches[0].occurrence.key.document
    scope_ids={s.id for s in scopes}
    if (event_read.page!=page or rest_read.page!=page
            or any(e.page!=page for e in (*event_read.events,*rest_read.events))
            or any(not isinstance(p,BracketPlacement) or p.document!=doc or p.scope_id not in scope_ids for p in placements)
            or any(not isinstance(k,str) or not isinstance(v,str) or not v.startswith('paint:')
                   for k,v in rule_members.items())):
        raise ValueError('exact same-page events, brackets and independent aliases required')
    canonical=lambda m:rule_members.get(m,m)
    def member(r):
        q=canonical(r.source)
        return q if rule_by.get(r.source)==r and q.startswith('paint:') and q[6:].isdigit() and int(q[6:])>0 else None
    blocked_paint={canonical(m) for s in scopes for m in s.structural_rules}
    blocked_paint.update(canonical(r.source) for st in sources.staves for r in st.lines)
    blocked_paint.update(f'paint:{i}' for i in event_read.unresolved_beams)
    blocked_paint.update(f'paint:{i}' for p in placements for i in p.halves)
    blocked_glyph=set(event_read.unresolved_heads+event_read.unresolved_relations)
    blocked_glyph.update(p.numeral for p in placements)
    for h in sources.heads:
        for pos in h.positions:
            blocked_paint.update(canonical(r.rule.source) for r in pos.stems)
    head_events=defaultdict(list)
    for e in (*event_read.events,*rest_read.events):
        if e.stem:blocked_paint.add(canonical(e.stem))
        blocked_paint.update(f'paint:{i}' for i in e.rhythm.primary_beams+e.rhythm.secondary_beams)
        blocked_glyph.update(e.rhythm.flag_sources+e.rhythm.dot_sources)
        if e.rest_id is not None:blocked_glyph.add(e.rest_id)
        for h in e.heads:
            head_events[h.id].append((e,h))
            blocked_glyph.add(h.id);blocked_glyph.update(h.accidental_sources)
    valid=_validated_event_heads(event_read,sources,head_by,rule_by,owners,head_events)
    # Every candidate placement is evidence of a possible competing ledger
    # role, including placements of heads not used by the current events.
    possible=defaultdict(set)
    for i,h in head_by.items():
        for p in h.positions:
            for r in p.ledgers:
                possible[canonical(r.source)].add((i,p.staff,p.measure))
    candidates=defaultdict(list)
    for i,(h,p,e,scope) in valid.items():
        if not p.ledgers or not _required_steps(p.step):continue
        sf=sources.staves[p.staff];l,_,r,_=h.match.box
        # Independently re-run the narrow conventional ledger search.
        # Extended displaced-whole-head ledgers need their separate
        # geometric contract and are deliberately not admitted here.
        verified=_ledger_evidence(sources.rules,sf,(l+r)/2,p.step)
        if verified is None or set(verified)!=set(p.ledgers):continue
        members={member(r) for r in verified}
        if None in members or members & blocked_paint:continue
        # No distinct competing atomic stroke at one required lattice level.
        levels=[{member(r) for r in verified
                 if abs((r.y0+r.y1)/2-(sf.top+k*sf.spacing/2))<=.13*sf.spacing}
                for k in _required_steps(p.step)]
        if any(len(ms)!=1 for ms in levels) or len(set.union(*levels))!=len(levels):continue
        # Do not silently account a ledger wholly outside its owner. A
        # marginal crossing can be proven only by the two-pass replay.
        if any(not (scope.region[0]<=r.x0<r.x1<=scope.region[2]
                   and scope.region[1]<=r.y0<=r.y1<=scope.region[3]) for r in verified):continue
        for r in verified:candidates[member(r)].append((i,p.staff,p.measure,scope,r))
    out=[]
    for m,rows in sorted(candidates.items()):
        if ({(i,staff,measure) for i,staff,measure,_,_ in rows}!=possible[m]
                or len({(staff,measure,s.id) for _,staff,measure,s,_ in rows})!=1
                or len({(r.x0,r.y0,r.x1,r.y1) for *_,r in rows})!=1):continue
        _,_,_,s,r=rows[0]
        out.append(AuxiliaryRole(doc,page,s.id,m,'ledger',tuple(sorted({q[0] for q in rows})),
                                 (r.x0,r.y0,r.x1,r.y1)))

    # Recognize articulations using all native event geometries (including
    # neighboring parts), never merely a nearest event in the current crop.
    slash_reads=derive_peer_slash_reads(scopes,event_read,matches,placements,sources,rule_members=rule_members) if any(m.preferred in SLASH_HEADS for m in matches) else ()
    slash_valid={r.mark.operation_id:r.preferred for r in slash_reads if r.preferred is not None}
    anchors=(*articulation_anchors(event_read.events,sources.heads,(),page=page),
             *slash_articulation_anchors(slash_reads,sources.rules,page=page,document=doc))
    attached_ids={i for a in anchors for i in a.head_ids if i in valid}
    uncertain=[h for h in sources.heads if h.match.operation_id not in attached_ids]
    def nearby_unresolved(g):
        l,t,r,b=g.box;cx=(l+r)/2;cy=(t+b)/2
        max_s=max(st.spacing for st in sources.staves)
        def near(box):
            x0,y0,x1,y1=box
            return x0-.7*max_s<=cx<=x1+.7*max_s and y0-2.5*max_s<=cy<=y1+2.5*max_s
        for h in uncertain:
            if h.match.box and near(h.match.box):return True
            if any(near((st.rule.x0,st.rule.y0,st.rule.x1,st.rule.y1))
                   for p in h.positions for st in p.stems):return True
        return any(m.operation_id not in slash_valid and (m.preferred in SLASH_HEADS or any(a[0] in SLASH_HEADS for a in m.alternatives)
                    or (m.status!='preferred' and any(a[0] in HEADS for a in m.alternatives)))
                   and (m.box or m.occurrence.outline_box) is not None
                   and near(m.box or m.occurrence.outline_box) for m in matches)
    for read in associate_articulations(matches,anchors,sources.staves,page=page):
        a=read.preferred; g=read.mark
        if (a is None or g.operation_id in blocked_glyph or not _exact_glyph(g)
                or not all(i in valid or i in slash_valid for i in a.head_ids) or nearby_unresolved(g)):continue
        s=owners.get((a.staff,a.measure))
        if (s is None or not _inside(g.box,s.region)
                or any((valid[i][3]!=s if i in valid else slash_valid[i].scope_id!=s.id) for i in a.head_ids)):continue
        out.append(AuxiliaryRole(doc,page,s.id,f'glyph:{g.operation_id}',a.symbol,
                                 tuple(sorted(a.head_ids)),g.box))
    # Engraved dynamic symbols have no rhythmic relationship. Require a
    # single positively fenced nonstaff lane, not simply region inclusion.
    dynamics=tuple(m for m in matches if m.preferred and m.preferred.startswith('dynamic.')
                   and _exact_glyph(m) and m.operation_id not in blocked_glyph)
    for s in scopes:
        spacing=min(sources.staves[i].spacing for i in s.staffs)
        for lane in s.annotation_lanes:
            if (not _inside(lane,s.region) or any(
                    lane[1]<sources.staves[i].bottom+.45*spacing
                    and lane[3]>sources.staves[i].top-.45*spacing for i in s.staffs)):continue
            for d in embedded_dynamic_candidates(dynamics,document=doc,page=page,region=lane,spacing=spacing):
                out.append(AuxiliaryRole(doc,page,s.id,f'glyph:{d.glyph_ids[0]}','dynamic:'+d.label,(),d.box))
    # A member proposed by two lanes/events or in two roles is not an
    # independent positive claim. Ledger sharing within one staff/bar was
    # collapsed above and therefore remains a single record.
    by_member=defaultdict(list)
    for a in out:by_member[a.member].append(a)
    return tuple(a for m,rows in sorted(by_member.items()) if len(rows)==1 for a in rows)


def auxiliary_scope_claims(scope,roles,*,document):
    roles=tuple(roles)
    if any(a.document!=document or a.page!=scope.page for a in roles):
        raise ValueError('exact source page required')
    return tuple(sorted(a.member for a in roles if a.scope_id==scope.id))
