"""Provisional cross-part timing evidence before pitch decoding or export.

Compare complete bounded single-staff timing hypotheses with independently
reviewed peer clocks. No rests, voices, pitches or source coverage are invented.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite
from .glyph_evidence import GlyphMatch
from .native_measure_scopes import MeasureScope
from .native_tuplet_screen import TupletStaffScreen
from .native_export import TYPES
from .native_slash_rhythm import SlashRhythmScreen


@dataclass(frozen=True)
class ScopedTiming:
    scope: MeasureScope
    document: str
    screen: TupletStaffScreen
    basis: str


@dataclass(frozen=True)
class ScopedPartTiming:
    """One independent part clock with one fully resolved cursor per staff.

    Multiple staves contribute corroboration within one part, never multiple
    independent votes. Cross-staff/shared-source voices are not supported.
    """
    scope: MeasureScope
    document: str
    screens: tuple[TupletStaffScreen, ...]
    basis: str


@dataclass(frozen=True)
class ScopedSlashTiming:
    """Independent written slash or mixed cursor; never invent pitch for a slash."""
    scope: MeasureScope
    document: str
    screen: SlashRhythmScreen
    basis: str
    stem_members: tuple[tuple[str,str], ...]


def _slash_clocks(row,matches,capacity,spacing):
    from .glyph_relations import ACCIDENTALS
    from .native_events import NativeEvent
    from .native_slash_rhythm import SLASH,OPEN_SLASH,FLAGS,RESTS,DOT
    s=row.scope; screen=row.screen
    if (not isinstance(s,MeasureScope) or not isinstance(screen,SlashRhythmScreen)
            or screen.status not in ('unique-ordinary-slash-candidate','unique-mixed-slash-candidate')
            or not row.basis.strip() or not row.document
            or not screen.events or not s.staffs or len(set(s.staffs))!=len(s.staffs)
            or (screen.status=='unique-mixed-slash-candidate')!=any(e.native is not None for e in screen.events)
            or not any(e.head is not None for e in screen.events)):
        raise ValueError('independently complete slash cursor required')
    stems=dict(row.stem_members)
    if len(stems)!=len(row.stem_members):raise ValueError('duplicate slash stem identity')
    glyphs=set();paints=set();beams=set();used_stems=set();attacks={};points=[]
    def stem(source):
        atom=stems.get(source)
        if (not isinstance(atom,str) or not atom.startswith('paint:') or not atom[6:].isdigit()
                or int(atom[6:])<=0 or int(atom[6:]) in paints or source in used_stems):
            raise ValueError('exclusive stem paint required')
        paints.add(int(atom[6:]));used_stems.add(source)
    def mark(i,labels):
        m=matches.get(i)
        if (type(i) is not int or i in glyphs or m is None or m.status!='preferred'
                or m.preferred not in labels or any(a[0]!=m.preferred for a in m.alternatives)
                or m.page!=s.page or m.occurrence.key.document!=row.document or m.box is None
                or not (s.region[0]<=m.box[0]<m.box[2]<=s.region[2]
                        and s.region[1]<=m.box[1]<m.box[3]<=s.region[3])):
            raise ValueError('exact exclusive rhythmic source required')
        glyphs.add(i);return m
    for staff in s.staffs:
        cursor=F(0);prev=None;events=[e for e in screen.events if e.staff==staff]
        if not events:raise ValueError('complete physical slash staff required')
        for e in events:
            if ((e.document,e.page,e.scope_id)!=(row.document,s.page,s.id)
                    or e.onset!=cursor or e.duration<=0
                    or sum(q is not None for q in (e.head,e.rest,e.native))!=1):
                raise ValueError('invalid slash/rest/mixed cursor')
            if e.native is not None:
                n=e.native
                if (not isinstance(n,NativeEvent) or (n.page,n.staff,n.measure)!=(s.page,staff,s.measure)
                        or n.rest_id is not None or not n.heads or n.rhythm.conflicts
                        or n.rhythm.durations!=(e.duration,) or not n.rhythm.coverage_references
                        or any(h.accidental_conflict for h in n.heads)
                        or e.stem is not None or e.flag is not None or e.direction is not None
                        or e.whole_measure_rest or e.slash_open):
                    raise ValueError('invalid independent pitched event in mixed clock')
                heads=[mark(i,('notehead.filled','notehead.open','notehead.whole')) for i in n.head_ids]
                flags=[mark(i,FLAGS) for i in n.rhythm.flag_sources]
                for i in n.rhythm.dot_sources:mark(i,(DOT,))
                for h in n.heads:
                    for i in h.accidental_sources:mark(i,ACCIDENTALS)
                if n.stem is not None:
                    if n.direction not in ('up','down') or any(h.preferred=='notehead.whole' for h in heads):
                        raise ValueError('invalid independent pitched stem')
                    stem(n.stem)
                elif n.direction is not None or any(h.preferred!='notehead.whole' for h in heads):
                    raise ValueError('missing independent pitched stem')
                paths=n.rhythm.primary_beams+n.rhythm.secondary_beams
                if any(type(i) is not int or i<1 for i in paths):raise ValueError('invalid beam paint')
                beams.update(paths)
                families={h.preferred for h in heads}
                if (len(families)!=1 or len(flags)>1 or flags and paths
                        or len(n.rhythm.primary_beams)>1 or len(n.rhythm.secondary_beams)>1
                        or n.rhythm.secondary_beams and not n.rhythm.primary_beams
                        or paths and families!={'notehead.filled'}
                        or flags and families!={'notehead.filled'}
                        or len(n.rhythm.dot_sources) not in (0,len(heads))):
                    raise ValueError('conflicting pitched written roles')
                # Independently re-derive the exact ordinary value from the
                # accepted head family and positive flag/beam/dot inventory.
                # Meter capacity alone must not validate invented durations.
                family=next(iter(families))
                base=(F(4) if family=='notehead.whole' else F(2) if family=='notehead.open'
                    else FLAGS[flags[0].preferred] if flags else F(1,4) if n.rhythm.secondary_beams
                    else F(1,2) if paths else F(1))
                dotted=bool(n.rhythm.dot_sources)
                if n.rhythm.base_options!=(base,) or n.rhythm.dots!=(int(dotted),):
                    raise ValueError('pitched written duration differs from owned marks')
                x=min(h.box[0] for h in heads)
                if not isfinite(n.x) or abs(n.x-x)>1e-6:raise ValueError('pitched x differs from glyphs')
                duration=n.rhythm.durations[0]
                attacks[n.head_ids[0]]=(x,cursor);points.append((staff,x,cursor))
            elif e.head is not None:
                m=mark(e.head,(OPEN_SLASH if e.slash_open else SLASH,))
                stem(e.stem)
                if (e.direction not in ('up','down') or e.whole_measure_rest
                        or e.slash_open and e.flag is not None):
                    raise ValueError('exclusive slash stem required')
                duration=F(2) if e.slash_open else FLAGS[mark(e.flag,FLAGS).preferred] if e.flag is not None else F(1)
                # Compare the same physical left edge as ordinary head clocks.
                x=m.box[0];attacks[e.head]=(x,cursor);points.append((staff,x,cursor))
            else:
                m=mark(e.rest,RESTS.keys()|{'rest.whole'})
                if e.stem is not None or e.flag is not None or e.direction is not None or e.slash_open:
                    raise ValueError('rest cannot own slash stems')
                if m.preferred=='rest.whole':
                    if not e.whole_measure_rest or len(events)!=1:raise ValueError('sole whole measure rest required')
                    duration=capacity
                else:
                    if e.whole_measure_rest:raise ValueError('unexpected full measure rest')
                    duration=RESTS[m.preferred]
                x=m.box[0]
            if e.duration!=duration or prev is not None and x<=prev:
                raise ValueError('slash timing contradicts written evidence or order')
            cursor+=e.duration;prev=x
        if cursor!=capacity:raise ValueError('incomplete independent slash measure')
    if (set(stems)!=used_stems or not attacks or any(e.staff not in s.staffs for e in screen.events)
            or paints&beams):
        raise ValueError('missing, foreign or competing slash ownership')
    for j,(a,x,t) in enumerate(points):
        for b,y,u in points[j+1:]:
            if a!=b and ((t==u and abs(x-y)>1.2*spacing) or (t!=u and abs(x-y)<=.35*spacing)
                         or (t<u and x-y>.35*spacing) or (t>u and y-x>.35*spacing)):
                raise ValueError('incompatible independent slash staff geometry')
    return (attacks,),glyphs,paints|beams,used_stems


@dataclass(frozen=True)
class TimingEvidence:
    glyph: int
    onset: F
    peer_onset: F
    peers: tuple[tuple[str,int],...]


@dataclass(frozen=True)
class TimingEquivalence:
    """Partition surviving *indices*, not a replacement or selected score.

    Equal elapsed values do not imply equal written values or equal tuplet
    ratio/subdivision notation. Counts include only hypotheses not positively
    contradicted by aligned independent peer attacks. With insufficient
    attacks the partitions are descriptive, not peer-supported conclusions.
    """
    viable_indices: tuple[int,...]
    elapsed_classes: tuple[tuple[int,...],...]
    written_value_classes: tuple[tuple[int,...],...]
    written_notation_classes: tuple[tuple[int,...],...]
    corroborated_attacks: int
    minimum_agreements: int

    @property
    def elapsed_unique(self):return len(self.elapsed_classes)==1

    @property
    def written_values_unique(self):return len(self.written_value_classes)==1

    @property
    def written_notation_unique(self):return len(self.written_notation_classes)==1

    @property
    def peer_supported_elapsed_unique(self):
        return self.elapsed_unique and self.corroborated_attacks>=self.minimum_agreements


@dataclass(frozen=True)
class TimingReview:
    status: str
    preferred_index: int | None
    audits: tuple[tuple[TimingEvidence,...],...]
    uncorroborated: tuple[int,...]
    equivalence: TimingEquivalence | None = None


def _clocks(row, matches, capacity, *, peer):
    s,r=row.scope,row.screen
    if (not isinstance(s,MeasureScope) or not isinstance(r,TupletStaffScreen)
            or not row.basis.strip() or not row.document or r.staff not in s.staffs
            or len(set(s.staffs))!=len(s.staffs) or not all(isfinite(q) for q in s.region)
            or not(s.region[0]<s.region[2] and s.region[1]<s.region[3])
            or not r.events or r.status not in ('unique','ambiguous')
            or (r.status=='unique')!=(len(r.paths)==1)
            or len(r.paths)<1 or (peer and r.status!='unique')):
        raise ValueError('complete bounded staff candidates and independent peer basis required')
    keys=[];glyphs=set();paints=set();stems=set();attacks={}
    for e in r.events:
        ids=e.head_ids if e.heads else (e.rest_id,)
        roles=(*ids,*e.rhythm.flag_sources,*e.rhythm.dot_sources,
               *(i for h in e.heads for i in h.accidental_sources))
        if ((e.page,e.staff,e.measure)!=(s.page,r.staff,s.measure)
                or bool(e.heads)==(e.rest_id is not None) or e.rhythm.conflicts
                or any(type(i) is not int or i<1 for i in roles)
                or len(set(roles))!=len(roles) or glyphs.intersection(roles)):
            raise ValueError('exclusive scoped event source required')
        glyphs.update(roles);keys.append(ids[0]);paints.update(e.rhythm.primary_beams+e.rhythm.secondary_beams)
        if e.stem:
            if e.stem in stems:raise ValueError('reused event stem')
            stems.add(e.stem)
        boxes=[]
        for i in ids:
            g=matches.get(i)
            if (g is None or g.status!='preferred' or g.page!=s.page or g.occurrence.key.document!=row.document
                    or g.box is None or not all(isfinite(q) for q in g.box)
                    or not(s.region[0]<=g.box[0]<g.box[2]<=s.region[2] and s.region[1]<=g.box[1]<g.box[3]<=s.region[3])
                    or (e.heads and g.preferred not in ('notehead.filled','notehead.open','notehead.whole'))
                    or (not e.heads and g.preferred!=e.rest_symbol)):
                raise ValueError('exact event glyph geometry required')
            boxes.append(g.box)
        if abs(e.x-min(b[0] for b in boxes))>1e-6:
            raise ValueError('event position differs from physical glyphs')
        if e.heads:attacks[ids[0]]=e.x
    if any(a.x>=b.x for a,b in zip(r.events,r.events[1:])):
        raise ValueError('strict single-staff event order required')
    clocks=[];membership=None
    for p in r.paths:
        if len(p.written)!=len(keys) or len(p.elapsed)!=len(keys):raise ValueError('incomplete timing path')
        signature=tuple((g.numeral,g.glyphs,g.actual,g.bracket) for g in p.groups)
        if membership is None:membership=signature
        elif membership!=signature:raise ValueError('timing alternatives change physical group membership')
        ratios={};numerals=set()
        for g in p.groups:
            if (g.staff!=r.staff or not g.reference.strip() or g.numeral in glyphs|numerals
                    or type(g.actual) is not int or type(g.normal) is not int
                    or not 2<=g.actual<=9 or not 1<=g.normal<=8 or g.normal==g.actual
                    or not g.glyphs or g.glyphs[0] not in keys or g.unit not in TYPES):
                raise ValueError('invalid scoped tuplet group')
            n=matches.get(g.numeral)
            if (n is None or n.status!='preferred' or n.preferred!='tuplet.number'
                    or n.page!=s.page or n.occurrence.key.document!=row.document or n.box is None
                    or not(s.region[0]<=n.box[0]<n.box[2]<=s.region[2] and s.region[1]<=n.box[1]<n.box[3]<=s.region[3])):
                raise ValueError('independent numeral evidence required')
            start=keys.index(g.glyphs[0]);end=start+len(g.glyphs)
            if (not 2<=len(g.glyphs)<=2*g.actual or tuple(keys[start:end])!=g.glyphs or set(g.glyphs)&ratios.keys()
                    or any(e.rhythm.basis=='whole-measure-rest' for e in r.events[start:end])
                    or sum(p.written[start:end],F(0))!=g.actual*g.unit):raise ValueError('invalid group subdivision')
            numerals.add(g.numeral);ratios.update((i,F(g.normal,g.actual)) for i in g.glyphs)
        cursor=F(0);clock={}
        for e,k,w,d in zip(r.events,keys,p.written,p.elapsed):
            if w not in e.rhythm.durations or d<=0 or d!=w*ratios.get(k,F(1)):
                raise ValueError('timing contradicts positive written evidence')
            if k in attacks:clock[k]=(attacks[k],cursor)
            cursor+=d
        if cursor!=capacity:raise ValueError('incomplete measure clock')
        clocks.append(clock)
    glyphs.update(g.numeral for g in r.paths[0].groups)
    return tuple(clocks),glyphs,paints,stems


def _part_clocks(row, matches, capacity, spacing):
    if (not isinstance(row, ScopedPartTiming) or len(row.scope.staffs) < 2
            or tuple(s.staff for s in row.screens) != row.scope.staffs):
        raise ValueError('complete ordered independent part staff clocks required')
    clock={}; glyphs=set(); paints=set(); stems=set(); points=[]
    for screen in row.screens:
        one=ScopedTiming(row.scope,row.document,screen,row.basis)
        cs,gs,ps,ss=_clocks(one,matches,capacity,peer=True)
        if glyphs&gs or paints&ps or stems&ss:
            raise ValueError('independent source ownership across peer staffs required')
        glyphs.update(gs); paints.update(ps); stems.update(ss)
        for k,(x,t) in cs[0].items():
            points.append((screen.staff,x,t));clock[k]=(x,t)
    # Independently complete staff cursors must also have compatible positive
    # onset geometry; a staff in a multi-staff part cannot outvote another.
    for j,(a,x,t) in enumerate(points):
        for b,y,u in points[j+1:]:
            if a!=b and ((t==u and abs(x-y)>1.2*spacing)
                    or (t!=u and abs(x-y)<=.35*spacing)
                    or (t<u and x-y>.35*spacing) or (t>u and y-x>.35*spacing)):
                raise ValueError('incompatible independent peer staff onset geometry')
    return (clock,),glyphs,paints,stems


def _review_staff_timing(target,peers,matches,*,capacity,spacing,tolerance_spaces=.35,min_parts=2,min_agreements=2,max_candidates=512):
    """Propose one timing only if every rival has positive peer contradictions.

    Peer clocks must be independently reviewed (caller-owned basis). No pitch
    labels or complete paint replay are needed at this diagnostic stage. The
    returned index is NOT a complete-region screen or export authorization.
    Missing attacks, disagreements between peers and truncated searches never
    decide a candidate. All candidate audits remain available to the caller.
    """
    peers=tuple(peers);matches=tuple(matches);cap=F(capacity)
    if (not isinstance(target,ScopedTiming) or any(not isinstance(p,(ScopedTiming,ScopedPartTiming,ScopedSlashTiming)) for p in peers)
            or any(not isinstance(g,GlyphMatch) for g in matches) or len({g.operation_id for g in matches})!=len(matches)
            or cap<=0 or not isfinite(spacing) or spacing<=0 or not 0<tolerance_spaces<=.5
            or type(min_parts) is not int or min_parts<2 or type(min_agreements) is not int or min_agreements<2
            or type(max_candidates) is not int or not 2<=max_candidates<=2048
            or not 2<=len(target.screen.paths)<=max_candidates):
        raise ValueError('bounded multi-candidate source review required')
    rows=(target,*peers);by={g.operation_id:g for g in matches}
    def column(r):return (r.document,r.scope.page,r.scope.system,r.scope.measure,r.scope.region[0],r.scope.region[2])
    if (any(column(r)!=column(target) for r in rows) or len({r.scope.part_id for r in rows})!=len(rows)
            or any(a.scope.region[1]<b.scope.region[3] and b.scope.region[1]<a.scope.region[3]
                   for i,a in enumerate(rows) for b in rows[i+1:])):
        raise ValueError('distinct parts in one physical bar required')
    staves=set();glyphs=set();paints=set();stems=set();clocks=[]
    for i,r in enumerate(rows):
        if isinstance(r,ScopedSlashTiming):
            cs,gs,ps,ss=_slash_clocks(r,by,cap,spacing)
        elif isinstance(r,ScopedPartTiming):
            cs,gs,ps,ss=_part_clocks(r,by,cap,spacing)
        else:
            if i and len(r.scope.staffs)!=1:
                raise ValueError('partial multi-staff peer clock')
            cs,gs,ps,ss=_clocks(r,by,cap,peer=i!=0)
        if staves.intersection(r.scope.staffs) or glyphs&gs or paints&ps or stems&ss:
            raise ValueError('independent physical ownership required')
        staves.update(r.scope.staffs);glyphs.update(gs);paints.update(ps);stems.update(ss);clocks.append(cs)
    tol=spacing*tolerance_spaces;anchors=clocks[0][0];evidence={};unknown=[]
    others=[(r.scope.part_id,k,x,t) for r,cs in zip(peers,clocks[1:]) for k,(x,t) in cs[0].items()]
    for k,(x,_) in anchors.items():
        near=[]; competing=False
        for p,i,px,t in others:
            if abs(px-x)>tol:continue
            # A peer attack inside the tolerance of two target events is
            # not a positive correspondence to either. Preserve abstention
            # rather than disqualifying a path on ambiguous alignment.
            if sum(abs(px-ax)<=tol for ax,_ in anchors.values()) != 1:
                competing=True;continue
            near.append((p,i,t))
        times={t for _,_,t in near}
        if competing or len({p for p,_,_ in near})<min_parts or len(times)!=1:unknown.append(k);continue
        evidence[k]=(next(iter(times)),tuple(sorted((p,i) for p,i,_ in near)))
    audits=tuple(tuple(TimingEvidence(k,clock[k][1],t,ps) for k,(t,ps) in evidence.items()) for clock in clocks[0])
    viable=[i for i,a in enumerate(audits) if all(e.onset==e.peer_onset for e in a)]
    preferred=viable[0] if len(viable)==1 and len(evidence)>=min_agreements else None
    status='conditional-peer-preference' if preferred is not None else 'all-contradicted' if not viable else 'unresolved'
    def classes(key):
        groups={}
        for i in viable:groups.setdefault(key(target.screen.paths[i]),[]).append(i)
        return tuple(tuple(indices) for indices in groups.values())
    # The validated physical membership is already invariant across paths;
    # retain written ratio/unit/bracket and event membership in the distinct
    # notation key nevertheless. Provenance labels are not notation values.
    eq=TimingEquivalence(tuple(viable),classes(lambda p:p.elapsed),classes(lambda p:p.written),
        classes(lambda p:(p.written,tuple((g.staff,g.glyphs,g.numeral,g.actual,g.normal,g.unit,g.bracket)
                                        for g in p.groups))),len(evidence),min_agreements)
    return TimingReview(status,preferred,audits,tuple(unknown),eq)


def review_staff_timing(target,peers,matches,*,capacity,spacing,tolerance_spaces=.35,min_parts=2,min_agreements=2,max_candidates=512):
    """Public reviewed pitched-clock diagnostic; slash clocks require page replay."""
    peers=tuple(peers)
    if any(not isinstance(p,(ScopedTiming,ScopedPartTiming)) for p in peers):
        raise ValueError('slash clocks must be re-derived from the independent page')
    return _review_staff_timing(target,peers,matches,capacity=capacity,spacing=spacing,
        tolerance_spaces=tolerance_spaces,min_parts=min_parts,min_agreements=min_agreements,max_candidates=max_candidates)
