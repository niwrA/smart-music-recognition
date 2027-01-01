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
class OnsetAudit:
    evidence: tuple[OnsetEvidence,...]
    uncorroborated: tuple[int,...]

    @property
    def contradictions(self):
        return tuple(e for e in self.evidence if not e.agrees)

    @property
    def agreements(self):
        return tuple(e for e in self.evidence if e.agrees)


def _attacks(measure, capacity, matches):
    rows,_=timing_rows(measure,capacity)
    attacks=[]
    for _,t,_,e,_ in rows:
        k=e.glyphs[0]
        if not (e.pitches or e.slash):continue
        g=matches.get(k)
        if (g is None or g.status!='preferred' or g.preferred not in
                ('notehead.filled','notehead.open','notehead.whole','notehead.slash','notehead.slash.open')
                or g.occurrence.key.document!=measure.document or g.page!=measure.scope.page
                or g.box is None or not measure.scope.region[0]<=g.box[0]<=measure.scope.region[2]):
            raise ValueError('exact source-owned attack geometry required')
        # Left ink edge, not chord centroid; shifted chord/unison positions
        # can remain uncorroborated. Do not extrapolate between columns.
        attacks.append(Attack(k,g.box[0],t))
    return tuple(attacks)


def audit_parallel_onsets(target,peers,matches,*,capacity,spacing,tolerance_spaces=.35,min_parts=2):
    """Check a candidate against independently decoded peers in the same bar.

    A near neighbor is evidence only if every nearby peer attack agrees on
    one exact onset and at least min_parts distinct other parts corroborate.
    Adjacent columns, a sole part, rests or missing evidence never vote.
    Returned contradictions are geometric diagnostics, not automatic repairs.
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
                         m.scope.region[0],m.scope.region[2])
    if (any(column(p)!=column(target) for p in peers)
            or len({p.scope.part_id for p in (target,*peers)})!=len(peers)+1):
        raise ValueError('independent parts in one physical measure required')
    # No staff or glyph may be shared between owners.
    staves=set();sources=set()
    for m in (target,*peers):
        _,ids=timing_rows(m,capacity)
        if staves.intersection(m.scope.staffs) or sources.intersection(ids):
            raise ValueError('independent physical ownership required')
        staves.update(m.scope.staffs);sources.update(ids)
    by={g.operation_id:g for g in matches};tol=spacing*tolerance_spaces
    others=[(p.scope.part_id,a) for p in peers for a in _attacks(p,capacity,by)]
    evidence=[];unknown=[]
    for a in _attacks(target,capacity,by):
        near=[(p,b) for p,b in others if abs(b.x-a.x)<=tol]
        times={b.onset for _,b in near}
        if len({p for p,_ in near})<min_parts or len(times)!=1:
            unknown.append(a.glyph);continue
        evidence.append(OnsetEvidence(a.glyph,a.onset,next(iter(times)),
                         tuple(sorted((p,b.glyph) for p,b in near))))
    return OnsetAudit(tuple(evidence),tuple(unknown))


@dataclass(frozen=True)
class ParallelCandidateReview:
    status: str
    audits: tuple[OnsetAudit,...]
    preferred_index: int | None = None


def review_parallel_candidates(candidates,peers,matches,*,capacity,spacing,
                               tolerance_spaces=.35,min_parts=2,min_agreements=2,
                               max_candidates=128):
    """Retain every hypothesis; propose one only on positive discriminating evidence.

    Each candidate must explain exactly the same physical cell and glyphs.
    A candidate must have at least min_agreements distinct supported attacks,
    no contradicted attacks, and every rival must have positive conflicting
    peer evidence. Missing peer attacks do not eliminate a rival. The
    proposal is conditional, not a source acceptance or calibrated score.
    """
    cs=tuple(candidates);peers=tuple(peers);matches=tuple(matches)
    if (type(max_candidates) is not int or not 2<=max_candidates<=512
            or not 2<=len(cs)<=max_candidates
            or type(min_agreements) is not int or min_agreements<2
            or any(not isinstance(m,HybridMeasure) for m in cs)):
        raise ValueError('bounded distinct source hypotheses required')
    source=timing_rows(cs[0],capacity)[1]
    if any((m.document,m.number,m.scope)!=(cs[0].document,cs[0].number,cs[0].scope)
           or timing_rows(m,capacity)[1]!=source for m in cs):
        raise ValueError('hypotheses must cover identical source cell and glyphs')
    audits=tuple(audit_parallel_onsets(m,peers,matches,capacity=capacity,spacing=spacing,
                            tolerance_spaces=tolerance_spaces,min_parts=min_parts) for m in cs)
    viable=[i for i,a in enumerate(audits) if not a.contradictions]
    if not viable:return ParallelCandidateReview('all-contradicted',audits)
    if len(viable)==1 and len(audits[viable[0]].agreements)>=min_agreements:
        return ParallelCandidateReview('conditional-peer-preference',audits,viable[0])
    return ParallelCandidateReview('unresolved',audits)
