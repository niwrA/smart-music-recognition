"""Cross-part onset evidence; independent rhythmic readings, never note invention.

Use exact source-bound glyph positions in a shared physical bar. Only pitched
or slash attacks are anchors; rests and missing attacks are not counterevidence.
No rhythmic prior or consensus is equivalent to independent source acceptance.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from .native_hybrid import HybridMeasure, timing_rows
from .glyph_evidence import GlyphMatch
from .glyph_attachment_profile import FLAGS, ACCIDENTALS, DOT
from .native_rests import REST_BASE


@dataclass(frozen=True)
class Attack:
    glyph: int
    x: float
    onset: Fraction


@dataclass(frozen=True)
class OnsetEvidence:
    target_glyph: int
    target_onset: Fraction
    peer_onset: Fraction
    peers: tuple[tuple[str,int],...]

    @property
    def agrees(self):
        return self.target_onset == self.peer_onset


@dataclass(frozen=True)
class OnsetAbstention:
    target_glyph: int
    reason: str
    peers: tuple[tuple[str,int],...] = ()


@dataclass(frozen=True)
class OnsetAudit:
    evidence: tuple[OnsetEvidence,...]
    uncorroborated: tuple[int,...]
    abstentions: tuple[OnsetAbstention,...] = ()

    @property
    def contradictions(self):
        return tuple(e for e in self.evidence if not e.agrees)

    @property
    def agreements(self):
        return tuple(e for e in self.evidence if e.agrees)


def _region(measure):
    r=measure.scope.region
    if (len(r)!=4 or not all(isfinite(q) for q in r)
            or not r[0]<r[2] or not r[1]<r[3]):
        raise ValueError('finite nonempty physical scope required')
    return r


def _attacks(measure, capacity, matches, spacing):
    rows,_=timing_rows(measure,capacity)
    region=_region(measure)
    def mark(k,allowed):
        g=matches.get(k)
        if (g is None or g.status!='preferred' or g.preferred not in allowed
                or any(a[0]!=g.preferred for a in g.alternatives)
                or g.occurrence.key.document!=measure.document or g.page!=measure.scope.page
                or g.box is None or len(g.box)!=4 or not all(isfinite(q) for q in g.box)
                or not (region[0]<=g.box[0]<g.box[2]<=region[2]
                        and region[1]<=g.box[1]<g.box[3]<=region[3])):
            raise ValueError('exact source-owned rhythmic glyph required')
        return g
    attacks=[];previous={}
    for staff,t,_,e,_ in rows:
        k=e.glyphs[0]
        if e.pitches:
            ids=e.glyphs[:len(e.pitches)]
            heads=[mark(i,('notehead.filled','notehead.open','notehead.whole')) for i in ids]
            if len({g.preferred for g in heads})!=1:
                raise ValueError('conflicting chord head families')
            extras=[mark(i,FLAGS|ACCIDENTALS|{DOT}) for i in e.glyphs[len(ids):]]
        elif e.slash:
            heads=[mark(k,('notehead.slash.open',) if e.slash_open else ('notehead.slash',))]
            extras=[mark(i,FLAGS) for i in e.glyphs[1:]]
        else:
            rest=mark(k,('rest.whole',) if e.whole_rest else REST_BASE)
            heads=[rest];extras=[mark(i,(DOT,)) for i in e.glyphs[1:]]
            if e.whole_rest and extras:
                raise ValueError('full measure rest cannot own augmentation dots')
            if not e.whole_rest and (len(extras)>1 or e.written!=REST_BASE[rest.preferred]*(Fraction(3,2) if extras else 1)):
                raise ValueError('rest value differs from positive glyph evidence')
        x=min(g.box[0] for g in heads);lane=(staff,e.voice)
        if max(g.box[0] for g in heads)-x>1.5*spacing:
            raise ValueError('chord heads span incompatible attack columns')
        if lane in previous and x<=previous[lane]:
            raise ValueError('physical event order contradicts staff voice')
        previous[lane]=x
        if e.pitches or e.slash:attacks.append(Attack(k,x,t))
    for g in measure.tuplets:mark(g.numeral,('tuplet.number',))
    return tuple(attacks)


def _event_identity(measure):
    # Timing cannot adjudicate pitch, note/rest membership, glyph attachments,
    # or positive written group membership. Voice and elapsed time may vary.
    events={e.glyphs[0]:(e.staff,e.glyphs,e.pitches,e.accidentals,e.slash,
                         e.slash_open,e.stem,e.whole_rest) for e in measure.events}
    groups={g.numeral:(g.staff,g.glyphs,g.actual,g.bracket) for g in measure.tuplets}
    return events,groups,measure.lyrics


def audit_parallel_onsets(target,peers,matches,*,capacity,spacing,tolerance_spaces=.35,min_parts=2):
    """Check a reviewed candidate against independently decoded peers in one bar.

    A peer attack may correspond to only one target attack. Conflicting peers,
    ambiguous columns and insufficient independent parts retain abstentions.
    All rhythmic glyphs must be positively identified inside exclusive part
    fences; rests are checked but never vote. The reviewed hybrid model lacks
    a complete paint ledger, so this is not independent export eligibility.
    Geometry thresholds are explicitly heuristic and in staff-space units.
    """
    peers=tuple(peers);matches=tuple(matches)
    if (not isinstance(target,HybridMeasure) or any(not isinstance(p,HybridMeasure) for p in peers)
            or not isfinite(spacing) or spacing<=0 or not isfinite(tolerance_spaces)
            or not 0<tolerance_spaces<=.5 or type(min_parts) is not int or min_parts<2
            or any(not isinstance(g,GlyphMatch) for g in matches)
            or len({g.operation_id for g in matches})!=len(matches)):
        raise ValueError('bounded same-page source comparison required')
    def column(m):return (m.document,m.scope.page,m.scope.system,m.scope.measure,m.number,
                         _region(m)[0],_region(m)[2])
    if (any(column(p)!=column(target) for p in peers)
            or len({p.scope.part_id for p in (target,*peers)})!=len(peers)+1):
        raise ValueError('independent parts in one physical measure required')
    staves=set();sources=set();regions=[]
    for m in (target,*peers):
        _,ids=timing_rows(m,capacity);region=_region(m)
        if (len(set(m.scope.staffs))!=len(m.scope.staffs)
                or staves.intersection(m.scope.staffs) or sources.intersection(ids)
                or any(region[1]<b[3] and b[1]<region[3] for b in regions)):
            raise ValueError('independent physical ownership required')
        staves.update(m.scope.staffs);sources.update(ids);regions.append(region)
    by={g.operation_id:g for g in matches};tol=spacing*tolerance_spaces
    targets=_attacks(target,capacity,by,spacing)
    others=[(p.scope.part_id,a) for p in peers for a in _attacks(p,capacity,by,spacing)]
    neighbors={a.glyph:[] for a in targets};ambiguous={a.glyph:[] for a in targets}
    for p,b in others:
        near=[a.glyph for a in targets if abs(b.x-a.x)<=tol]
        if len(near)>1:
            for k in near:ambiguous[k].append((p,b))
        elif near:neighbors[near[0]].append((p,b))
    evidence=[];unknown=[];abstentions=[]
    for a in targets:
        near=neighbors[a.glyph];times={b.onset for _,b in near}
        reason=('ambiguous-target-column' if ambiguous[a.glyph]
                else 'conflicting-peer-onsets' if len(times)>1
                else 'insufficient-independent-parts' if len({p for p,_ in near})<min_parts else None)
        if reason:
            unknown.append(a.glyph)
            abstentions.append(OnsetAbstention(a.glyph,reason,
                tuple(sorted((p,b.glyph) for p,b in near+ambiguous[a.glyph]))))
        else:
            evidence.append(OnsetEvidence(a.glyph,a.onset,next(iter(times)),
                             tuple(sorted((p,b.glyph) for p,b in near))))
    return OnsetAudit(tuple(evidence),tuple(unknown),tuple(abstentions))


@dataclass(frozen=True)
class ParallelCandidateReview:
    status: str
    audits: tuple[OnsetAudit,...]
    preferred_index: int | None = None


def review_parallel_candidates(candidates,peers,matches,*,capacity,spacing,
                               tolerance_spaces=.35,min_parts=2,min_agreements=2,
                               max_candidates=128):
    """Keep source interpretation fixed; propose only on discriminating timing.

    At least min_agreements distinct supported onsets, no contradictions,
    and positive conflicting evidence for every rival are necessary. Never
    silently select a different pitch or reassign a rhythmic source glyph.
    """
    cs=tuple(candidates);peers=tuple(peers);matches=tuple(matches)
    if (type(max_candidates) is not int or not 2<=max_candidates<=512
            or not 2<=len(cs)<=max_candidates
            or type(min_agreements) is not int or min_agreements<2
            or any(not isinstance(m,HybridMeasure) for m in cs)):
        raise ValueError('bounded distinct source hypotheses required')
    source=timing_rows(cs[0],capacity)[1];identity=_event_identity(cs[0])
    if any((m.document,m.number,m.scope)!=(cs[0].document,cs[0].number,cs[0].scope)
           or timing_rows(m,capacity)[1]!=source or _event_identity(m)!=identity for m in cs):
        raise ValueError('hypotheses must preserve physical source interpretation')
    audits=tuple(audit_parallel_onsets(m,peers,matches,capacity=capacity,spacing=spacing,
                            tolerance_spaces=tolerance_spaces,min_parts=min_parts) for m in cs)
    viable=[i for i,a in enumerate(audits) if not a.contradictions]
    if not viable:return ParallelCandidateReview('all-contradicted',audits)
    if len(viable)==1 and len({e.target_onset for e in audits[viable[0]].agreements})>=min_agreements:
        return ParallelCandidateReview('conditional-peer-preference',audits,viable[0])
    return ParallelCandidateReview('unresolved',audits)
