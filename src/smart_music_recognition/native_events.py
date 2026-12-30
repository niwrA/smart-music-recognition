"""Fuse positive native glyph and paint evidence into bounded note events.

Physical membership, pitch and written rhythm remain independent. Missing
marks are not negative evidence; all duration alternatives are ordinary,
non-tuplet, single-dot hypotheses, expressed in quarter-note units.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
from math import isfinite
from .glyph_evidence import GlyphMatch
from .glyph_relations import GlyphRelation, FLAGS, ACCIDENTALS, DOT
from .vector_notes import PlacedHead
from .vector_rhythm import BeamLink
from .pitch_context import Pitch, ALTER

FLAG_BASE={"flag.eighth":Fraction(1,2),"flag.sixteenth":Fraction(1,4),
           "flag.thirty_second":Fraction(1,8)}
FILLED_BASES=(Fraction(1),Fraction(1,2),Fraction(1,4),Fraction(1,8))

@dataclass(frozen=True)
class NativeHead:
    id: int
    step: int
    pitch: Pitch|None
    explicit_accidental: str|None
    accidental_sources: tuple[int,...]
    accidental_conflict: bool

@dataclass(frozen=True)
class WrittenRhythm:
    base_options: tuple[Fraction,...]
    dots: tuple[int,...]
    basis: str
    flag_sources: tuple[int,...]
    primary_beams: tuple[int,...]
    secondary_beams: tuple[int,...]
    dot_sources: tuple[int,...]
    conflicts: tuple[str,...]
    primary_members: tuple[tuple[int,tuple[str,...]],...]=()
    coverage_references: tuple[str,...]=()
    # Even a single option is a candidate for written rhythm, not performed
    # time (tuplets/grace/ties may require a separate interpretation).
    @property
    def durations(self):
        if self.conflicts:return ()
        return tuple(sorted({b*Fraction(3,2) if d else b for b in self.base_options for d in self.dots},reverse=True))

@dataclass(frozen=True)
class NativeEvent:
    page: int
    staff: int
    measure: int|None
    x: float
    heads: tuple[NativeHead,...]
    stem: str|None
    direction: str|None
    rhythm: WrittenRhythm
    rest_id: int|None=None
    rest_symbol: str|None=None
    rest_interval_reference: str|None=None
    group_reference: str|None=None
    @property
    def kind(self):return "rest" if self.rest_id is not None else "chord" if len(self.heads)>1 else "note"
    @property
    def head_ids(self):return tuple(h.id for h in self.heads)

@dataclass(frozen=True)
class NativeEventRead:
    page: int
    events: tuple[NativeEvent,...]
    unresolved_heads: tuple[int,...]
    unresolved_relations: tuple[int,...]
    unresolved_beams: tuple[int,...]


def assemble_native_events(heads, relations=(), beams=(), *, page, whole_groups=()):
    """Keep distinct source namespaces; fuse only validated same-page evidence.

    Each unique same-staff stem group becomes one event (including single
    heads); a distinct whole-head glyph can form an unstemmed event. Other
    unstemmed, ambiguous, or conflicting head assignments remain unresolved.
    No rests, voices, onset grouping or accidental carry are inferred here;
    scoped rest events are supplied by native_rests.
    """
    heads=tuple(heads);relations=tuple(relations);beams=tuple(beams)
    byid={h.match.operation_id:h for h in heads}
    if (page<1 or len(byid)!=len(heads) or any(not isinstance(h.match,GlyphMatch) or h.match.page!=page for h in heads)
            or any(not isinstance(r.mark,GlyphMatch) or r.mark.page!=page for r in relations)
            or len({r.mark.operation_id for r in relations})!=len(relations)
            or any(b.band.path.page!=page for b in beams)):
        raise ValueError("distinct native source glyphs and same-page beams required")
    docs={h.match.occurrence.key.document for h in heads}|{r.mark.occurrence.key.document for r in relations}
    if len(docs)>1 or set(byid)&{r.mark.operation_id for r in relations}:
        raise ValueError("one exact PDF and separate glyph roles required")
    claims={}
    groups=[]
    # Whole-note heads lack stems; a shared horizontal stack is a proposal,
    # not automatic chord membership. Only a source-reviewed group is fused.
    grouped_whole=set();whole_references={}
    for review in whole_groups:
        ids=tuple(review.head_ids)
        if (len(ids)<2 or len(set(ids))!=len(ids) or set(ids)&grouped_whole
                or not set(ids)<=set(byid) or not review.reference.strip()):
            raise ValueError("exclusive reviewed whole group required")
        g=tuple(byid[k] for k in ids)
        if any(h.position is None or h.position.measure is None or h.position.stems
               or h.match.preferred!="notehead.whole" or h.match.status!="preferred" or h.match.box is None for h in g):
            raise ValueError("whole group must contain supported unstemmed heads")
        if len({(h.position.staff,h.position.measure) for h in g})!=1 or len({h.position.step for h in g})!=len(g):
            raise ValueError("whole chord must occupy one physical staff/measure and distinct steps")
        groups.append((tuple(sorted(g,key=lambda h:h.position.step)),None,None))
        grouped_whole.update(ids);whole_references[frozenset(ids)]=review.reference
    for h in heads:
        for p in h.positions:
            for e in p.stems:claims.setdefault(e.rule.source,[]).append((h,p,e))
        if (h.match.operation_id not in grouped_whole and h.position is not None and not h.position.stems and h.match.preferred=="notehead.whole"
                and h.match.status=="preferred" and h.match.box is not None):
            groups.append(((h,),None,None))
    for stem,rows in claims.items():
        if any(h.position is None or len(p.stems)!=1 or h.match.box is None or h.match.status!="preferred"
               or h.match.preferred not in ("notehead.filled","notehead.open") for h,p,e in rows):continue
        if len({(p.staff,p.measure,e.direction,h.match.preferred) for h,p,e in rows})!=1:continue
        if len({p.step for h,p,e in rows})!=len(rows):continue
        groups.append((tuple(sorted((h for h,p,e in rows),key=lambda h:h.position.step)),stem,rows[0][2].direction))
    # A head cannot disappear from the audit just because its event is not supported.
    used_heads={h.match.operation_id for g,_,_ in groups for h in g}
    group_by_stem={stem:(g,d) for g,stem,d in groups if stem is not None}
    # Validate relational provenance against the actual grouped head membership.
    valid_beams=[];invalid_beams=set()
    for b in beams:
        bid=b.band.path.operation_id
        valid=len(b.stems)>=2 and len(set(b.stems))==len(b.stems) and all(s in group_by_stem for s in b.stems)
        if valid:
            gs=[group_by_stem[s] for s in b.stems]
            valid=(all((g[0].position.staff,g[0].position.measure,d)==(b.staff,b.measure,b.direction)
                       and all(h.match.preferred=="notehead.filled" for h in g) for g,d in gs)
                   and set(b.heads)=={h.match.operation_id for g,d in gs for h in g}
                   and all(len(ss)>=2 and len(set(ss))==len(ss) and set(ss)<=set(b.stems) and sid!=bid for sid,ss in b.secondary))
        if valid:valid_beams.append(b)
        else:invalid_beams.add(bid)
    primary_counts={}
    secondary_counts={}
    for b in valid_beams:
        bid=b.band.path.operation_id
        primary_counts[bid]=primary_counts.get(bid,0)+1
        for sid,ss in b.secondary:secondary_counts[sid]=secondary_counts.get(sid,0)+1
    conflicting_beams={bid for bid,n in primary_counts.items() if n>1}
    conflicting_beams|={b.band.path.operation_id for b in valid_beams
                        if any(sid in primary_counts or secondary_counts[sid]>1 for sid,ss in b.secondary)}
    primary_by_stem={}
    for b in valid_beams:
        for stem in b.stems:primary_by_stem.setdefault(stem,[]).append(b.band.path.operation_id)
        for stem in b.stems:
            if sum(stem in ss for sid,ss in b.secondary)>1:
                conflicting_beams.add(b.band.path.operation_id)
    for ids in primary_by_stem.values():
        if len(ids)>1:conflicting_beams.update(ids)
    invalid_beams|=conflicting_beams
    # An untrusted beam touching a known stem is a conflict, not evidence of
    # an unflagged event. Never silently drop a partially incompatible relation.
    used_relations=set()
    events=[]
    for g,stem,direction in groups:
        p=g[0].position;ids={h.match.operation_id for h in g}
        related=[r for r in relations if any(ids.intersection(c.head_ids) or (stem is not None and c.stem==stem) for c in r.candidates)]
        def valid_attachment(r,*,flag=False):
            c=r.preferred
            if c is None or (c.staff,c.measure)!=(p.staff,p.measure):return False
            if flag:return stem is not None and c.stem==stem and set(c.head_ids)==ids
            return c.stem is None and len(c.head_ids)==1 and set(c.head_ids)<=ids
        nheads=[]
        for h in g:
            hid=h.match.operation_id
            marks=[r for r in related if r.mark.preferred in ACCIDENTALS and any(hid in c.head_ids for c in r.candidates)]
            good=[r for r in marks if valid_attachment(r)]
            conflict=bool(marks) and (len(good)!=1 or len(marks)!=1)
            acc=None;pitch=h.position.pitch
            if len(good)==1 and not conflict:
                acc=good[0].mark.preferred.split(".",1)[1]
                used_relations.add(good[0].mark.operation_id)
                if pitch is not None:
                    # Do not overwrite an independently pinned contrary alteration.
                    alter=ALTER[acc]
                    if pitch.alter is not None and pitch.alter!=alter:
                        conflict=True;pitch=replace(pitch,alter=None);acc=None
                        used_relations.discard(good[0].mark.operation_id)
                    else:pitch=replace(pitch,alter=alter)
            elif conflict and pitch is not None:pitch=replace(pitch,alter=None)
            nheads.append(NativeHead(hid,h.position.step,pitch,acc,
                          tuple(sorted(r.mark.operation_id for r in marks)),conflict))
        flags=[r for r in related if r.mark.preferred in FLAGS]
        confirmed_flags=[r for r in flags if valid_attachment(r,flag=True)]
        links=[b for b in valid_beams if stem is not None and stem in b.stems]
        primary=tuple(sorted({b.band.path.operation_id for b in links}))
        secondary=tuple(sorted({sid for b in links for sid,ss in b.secondary if stem in ss}))
        conflicts=[]
        if any(stem is not None and stem in b.stems and b.band.path.operation_id in invalid_beams for b in beams):
            conflicts.append("invalid-beam-membership")
        if len(links)>1 or len(secondary)>1:conflicts.append("competing-beams")
        if flags and (len(flags)!=1 or len(confirmed_flags)!=1):conflicts.append("unresolved-flag")
        if flags and links:conflicts.append("beam-and-flag")
        if g[0].match.preferred=="notehead.whole":base=(Fraction(4),);basis="whole-head"
        elif g[0].match.preferred=="notehead.open":base=(Fraction(2),);basis="stemmed-open-head"
        elif confirmed_flags:
            base=(FLAG_BASE[confirmed_flags[0].mark.preferred],);basis="flag"
        elif links:
            base=FILLED_BASES[2 if secondary else 1:];basis="beam-lower-bound"
        else:base=FILLED_BASES;basis="filled-head-with-stem"
        if g[0].match.preferred!="notehead.filled" and (flags or links):conflicts.append("rhythm-mark-on-hollow-head")
        if basis=="flag" and not conflicts:used_relations.add(confirmed_flags[0].mark.operation_id)
        dots=[r for r in related if r.mark.preferred==DOT]
        good_dots=[r for r in dots if valid_attachment(r)]
        # One positive dot per chord head is sufficient evidence of a single
        # shared dotted duration. Partial chord-dot evidence stays unresolved.
        if not dots:dot_options=(0,1)
        elif len(good_dots)==len(dots)==len(ids) and {r.preferred.head_ids[0] for r in good_dots}==ids:
            dot_options=(1,);used_relations.update(r.mark.operation_id for r in good_dots)
        else:dot_options=();conflicts.append("unresolved-or-partial-dots")
        rhythm=WrittenRhythm(base,dot_options,basis,
                            tuple(sorted(r.mark.operation_id for r in flags)),primary,secondary,
                            tuple(sorted(r.mark.operation_id for r in dots)),tuple(conflicts),
                            tuple((b.band.path.operation_id,b.stems) for b in links))
        events.append(NativeEvent(page,p.staff,p.measure,min(h.match.box[0] for h in g),
                                  tuple(nheads),stem,direction,rhythm,group_reference=whole_references.get(frozenset(ids))))
    return NativeEventRead(page,tuple(sorted(events,key=lambda e:(e.staff,e.x,e.head_ids))),
                           tuple(sorted(set(byid)-used_heads)),
                           tuple(sorted({r.mark.operation_id for r in relations}-used_relations)),
                           tuple(sorted(invalid_beams)))


@dataclass(frozen=True)
class RhythmCoverage:
    """Independent confirmation of local mark coverage, not a duration label.

    The caller must establish that *all* flags/beams/hooks and/or augmentation
    dots for this exact event were observed and accounted for. A profile that
    simply found no mark does not supply such evidence.
    """
    page: int
    staff: int
    measure: int
    head_ids: tuple[int,...]
    rest_id: int|None
    duration_marks_complete: bool
    dots_complete: bool
    reference: str
    def __post_init__(self):
        if (self.page<1 or self.staff<0 or self.measure<0 or not self.reference.strip()
                or (not self.head_ids and self.rest_id is None)
                or (self.head_ids and self.rest_id is not None)
                or len(set(self.head_ids))!=len(self.head_ids)
                or not (self.duration_marks_complete or self.dots_complete)):
            raise ValueError("exact event scope and independent coverage required")


def apply_native_rhythm_coverage(event,coverage):
    """Narrow absence-based alternatives only under explicit coverage."""
    if ((event.page,event.staff,event.measure,event.head_ids,event.rest_id)!=
            (coverage.page,coverage.staff,coverage.measure,coverage.head_ids,coverage.rest_id)):
        raise ValueError("coverage does not refer to this exact event")
    r=event.rhythm
    if r.conflicts:return event
    base=r.base_options;dots=r.dots
    if coverage.duration_marks_complete and r.basis in ("filled-head-with-stem","beam-lower-bound"):
        if not base:raise ValueError("missing positive rhythm basis")
        base=(max(base),)
    if coverage.dots_complete and dots==(0,1):dots=(0,)
    return replace(event,rhythm=replace(r,base_options=base,dots=dots,
                   coverage_references=r.coverage_references+(coverage.reference,)))


@dataclass(frozen=True)
class RhythmPath:
    durations: tuple[Fraction,...]

@dataclass(frozen=True)
class MeasureCandidates:
    status: str
    paths: tuple[RhythmPath,...]
    scope_reference: str
    truncated: bool


def native_monophonic_candidates(events, capacity, *, scope_reference, max_paths=128, max_nodes=100000):
    """Enumerate exact-duration candidates, not a transcription acceptance.

    Caller confirms completeness, same measure, one voice, correct ordering,
    no missing events/rests and ordinary single-dot durations (up to 32nds).
    No x-to-time inference; no padding. Truncation never means uniqueness.
    """
    events=tuple(events);capacity=Fraction(capacity)
    source_ids=[h.id for e in events for h in e.heads]+[e.rest_id for e in events if e.rest_id is not None]
    if (not events or capacity<=0 or not scope_reference.strip() or max_paths<2 or max_nodes<2
            or events[0].measure is None
            or len({(e.page,e.staff,e.measure) for e in events})!=1
            or any(not isfinite(e.x) for e in events)
            or any(b.x<=a.x for a,b in zip(events,events[1:]))
            or len(set(source_ids))!=len(source_ids)
            or any((e.rest_id is None and not e.heads) or (e.rest_id is not None and
                    (e.heads or e.stem is not None or not e.rest_symbol or not e.rest_interval_reference)) for e in events)):
        raise ValueError("explicit complete ordered monophonic scope required")
    if any(e.rhythm.basis=="whole-measure-rest" for e in events) and (
            len(events)!=1 or events[0].rhythm.durations!=(capacity,)):
        return MeasureCandidates("unresolved-whole-rest-scope",(),scope_reference,False)
    # Complete monophonic beams cannot skip intervening events or terminate
    # outside the supplied complete measure. Disallow incomplete beam slices.
    beam_positions={};beam_members={}
    for i,e in enumerate(events):
        members=dict(e.rhythm.primary_members)
        for beam in e.rhythm.primary_beams:
            if beam not in members or (beam in beam_members and beam_members[beam]!=members[beam]):
                return MeasureCandidates("unresolved-beam-scope",(),scope_reference,False)
            beam_members[beam]=members[beam]
            beam_positions.setdefault(beam,[]).append(i)
    for beam,ix in beam_positions.items():
        if (len(ix)<2 or ix!=list(range(ix[0],ix[-1]+1))
                or tuple(events[i].stem for i in ix)!=beam_members[beam]):
            return MeasureCandidates("unresolved-beam-scope",(),scope_reference,False)
    options=[e.rhythm.durations for e in events]
    if any(not q for q in options):return MeasureCandidates("unresolved-evidence",(),scope_reference,False)
    suffix_min=[Fraction(0)]*(len(options)+1);suffix_max=suffix_min.copy()
    for i in range(len(options)-1,-1,-1):
        suffix_min[i]=suffix_min[i+1]+min(options[i]);suffix_max[i]=suffix_max[i+1]+max(options[i])
    paths=[];nodes=0;truncated=False
    stack=[(0,capacity,())]
    while stack:
        i,remaining,path=stack.pop();nodes+=1
        if nodes>max_nodes or len(paths)>=max_paths:truncated=True;break
        if remaining<suffix_min[i] or remaining>suffix_max[i]:continue
        if i==len(options):
            if remaining==0:paths.append(RhythmPath(path))
            continue
        for d in reversed(options[i]):
            if d<=remaining:stack.append((i+1,remaining-d,path+(d,)))
    status="truncated" if truncated else "unique-bounded-candidate" if len(paths)==1 else "ambiguous" if paths else "no-complete-candidate"
    return MeasureCandidates(status,tuple(paths),scope_reference,truncated)
