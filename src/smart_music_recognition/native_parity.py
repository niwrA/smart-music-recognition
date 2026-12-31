"""Part-aware reference comparison; reference is a comparator, not truth."""
from dataclasses import dataclass
from collections import Counter
from .polyphonic_evaluation import PolyEvent,PolyHead,compare_polyphonic
from .native_score import validate_part_measure, source_id

def owned_poly_events(measure):
    """Project quarter-unit owned events to reference eighth-unit events."""
    validate_part_measure(measure)
    result=[]
    for e in measure.events:
        gs=sorted((g for g in measure.graces if g.link.anchor==source_id(e.source)),key=lambda g:g.source.x)
        for i,g in enumerate(gs):
            result.append(PolyEvent(g.voice,2*g.onset,0,
                 tuple(PolyHead(g.binding.part_staff,p) for p in g.pitches),None,
                 True,2*g.link.written_duration,g.link.slash,i))
        result.append(PolyEvent(e.voice,2*e.onset,2*e.duration,
                 tuple(PolyHead(e.binding.part_staff,p) for p in e.pitches),
                 e.binding.part_staff if not e.pitches else None))
    return tuple(result)

@dataclass(frozen=True)
class OwnershipComparison:
    reference_heads: int
    prediction_heads: int
    exact_owned_heads: int
    exact_heads_ignoring_part: int
    part_disagreement_candidates: int
    per_part: tuple

def compare_owned_parts(reference,prediction):
    """Compare explicitly aligned part IDs for one measure.

    Ignoring-part matches are a diagnostic, not proof of a moved note:
    coincident identical pitches in multiple instruments may be ambiguous.
    """
    if set(reference)!=set(prediction):raise ValueError("explicit aligned part sets required")
    def members(data,owned):
        return Counter((part if owned else None,e.onset,e.duration,e.grace_order,h.pitch)
                       for part,events in data.items() for e in events for h in e.heads if h.pitch.alter is not None)
    a=members(reference,True);b=members(prediction,True)
    own=sum((a&b).values());free=sum((members(reference,False)&members(prediction,False)).values())
    return OwnershipComparison(sum(len(e.heads) for es in reference.values() for e in es),
        sum(len(e.heads) for es in prediction.values() for e in es),own,free,free-own,
        tuple((p,compare_polyphonic(reference[p],prediction[p])) for p in sorted(reference)))

@dataclass(frozen=True)
class PartAlignment:
    prediction_part: str
    reference_part: str
    voice_map: tuple[tuple[str,str],...] = ()

@dataclass(frozen=True)
class AlignedMeasureComparison:
    prediction_number: str
    reference_number: str
    comparison: OwnershipComparison

def compare_aligned_files(reference_path,prediction_path,*,parts,measure_pairs,alignment_basis):
    """Compare explicit measure pairs and part/voice mapping without optimization.

    Alignment anchors should not also be scored. The caller records their
    independent basis; neither measure offset nor voice permutation is fitted.
    Accepts score-partwise XML or compressed MusicXML.
    """
    import io,zipfile,xml.etree.ElementTree as ET
    from .polyphonic_evaluation import musicxml_poly_measure
    parts=tuple(parts);pairs=tuple(measure_pairs)
    if (not alignment_basis.strip() or not parts or not pairs
        or len({p.prediction_part for p in parts})!=len(parts)
        or len({p.reference_part for p in parts})!=len(parts)
        or len({str(a) for a,b in pairs})!=len(pairs)
        or len({str(b) for a,b in pairs})!=len(pairs)):
        raise ValueError("one-to-one explicit alignment and basis required")
    def data(path):
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                c=ET.fromstring(z.read("META-INF/container.xml"))
                roots=[e.get("full-path") for e in c.iter() if e.tag.rsplit("}",1)[-1]=="rootfile"]
                if len(roots)!=1 or not roots[0]:raise ValueError("unique MXL rootfile required")
                return z.read(roots[0])
        from pathlib import Path
        return Path(path).read_bytes()
    r,p=data(reference_path),data(prediction_path)
    result=[]
    for pn,rn in pairs:
        ref={};pred={}
        for part in parts:
            mapping=dict(part.voice_map)
            if len(mapping)!=len(part.voice_map):raise ValueError("duplicate reference voice")
            ref[part.prediction_part]=musicxml_poly_measure(io.BytesIO(r),part_id=part.reference_part,
                    measure_number=rn,voice_map=mapping or None)
            pred[part.prediction_part]=musicxml_poly_measure(io.BytesIO(p),part_id=part.prediction_part,measure_number=pn)
        result.append(AlignedMeasureComparison(str(pn),str(rn),compare_owned_parts(ref,pred)))
    return tuple(result)

@dataclass(frozen=True)
class HeadCountComparison:
    measure: str
    part_id: str
    observed_candidate_heads: int
    reference_pitched_heads: int
    @property
    def reference_minus_observed(self):
        return self.reference_pitched_heads-self.observed_candidate_heads

@dataclass(frozen=True)
class HeadCountAudit:
    comparisons: tuple[HeadCountComparison,...]
    unresolved_source_heads: int
    possible_cross_part_measures: tuple[str,...]

def compare_head_counts(observed,reference,*,aligned_measures,part_ids,unresolved_source_heads):
    """Screen explicitly aligned raw head inventories for count disagreements.

    Inputs are maps keyed by (part ID, physical alignment ID). Values are
    counts, not recognized musical events. Missing keys are errors, never
    assumed zero. Unresolved source heads are always reported separately.
    An opposite-sign difference in different parts is a review candidate,
    not a diagnosis of a migration, musical completeness or parity.
    """
    from itertools import product
    measures=tuple(aligned_measures);parts=tuple(part_ids)
    expected={(p,m) for p,m in product(parts,measures)}
    if (not measures or not parts or len(set(measures))!=len(measures) or len(set(parts))!=len(parts)
        or set(observed)!=expected or set(reference)!=expected
        or type(unresolved_source_heads) is not int or unresolved_source_heads<0
        or any(type(v) is not int or v<0 for v in (*observed.values(),*reference.values()))):
        raise ValueError("complete explicit nonnegative aligned count matrices required")
    comparisons=tuple(HeadCountComparison(str(m),p,observed[p,m],reference[p,m]) for m in measures for p in parts)
    flagged=[]
    for m in measures:
        d=[reference[p,m]-observed[p,m] for p in parts]
        if min(d)<0<max(d):flagged.append(str(m))
    return HeadCountAudit(comparisons,unresolved_source_heads,tuple(flagged))

@dataclass(frozen=True)
class WrittenPitchDisagreement:
    measure: str
    source_part: str
    reference_part: str
    overlap_heads: int

def screen_written_pitch_migrations(observed,reference,*,aligned_measures,part_ids):
    """Review candidates from written-pitch multisets, ignoring alter/time.

    A source-only head membership in one part that appears in the
    reference-only memberships of another is a candidate for visual review.
    Counts can overlap across multiple possible source parts; never add them
    as unique migrations. Missing keys or unsupported pitches are rejected.
    """
    from itertools import product
    measures=tuple(aligned_measures);parts=tuple(part_ids)
    expected={(p,m) for p,m in product(parts,measures)}
    if not expected or len(set(measures))!=len(measures) or len(set(parts))!=len(parts) or set(observed)!=expected or set(reference)!=expected:
        raise ValueError("complete explicit alignment required")
    def check(data):
        result={}
        for k,counts in data.items():
            for pitch,n in counts.items():
                if not isinstance(pitch,tuple) or len(pitch)!=2 or pitch[0] not in tuple("ABCDEFG") or type(pitch[1]) is not int or type(n) is not int or n<0:
                    raise ValueError("written diatonic pitch/count required")
            result[k]=Counter(counts)
        return result
    a,b=check(observed),check(reference)
    result=[]
    for m in measures:
        for src in parts:
            missing=a[src,m]-b[src,m]
            for dst in parts:
                if dst==src:continue
                extra=b[dst,m]-a[dst,m]
                overlap=sum((missing&extra).values())
                if overlap:result.append(WrittenPitchDisagreement(str(m),src,dst,overlap))
    return tuple(result)


@dataclass(frozen=True)
class CoverageParityRow:
    part_id: str
    measure: str
    observed_heads: int
    reference_heads: int
    coverage_status: str
    written_pitch_match: bool|None
    review_reason: str|None

@dataclass(frozen=True)
class CoverageParityAudit:
    comparisons: tuple[CoverageParityRow,...]
    candidate_count_matches: int
    pitch_comparable: int
    pitch_matches: int
    complete_visual_candidates: int
    complete_visual_disagreements: int
    unresolved_source_heads: int


def compare_coverage_parity(observed_counts,reference_counts,observed_pitches,reference_pitches,
                            coverage,*,aligned_measures,part_ids,unresolved_source_heads):
    """Join independently aligned diagnostic counts, pitches and visual audit.

    Missing visual/pitch evidence is explicit, never equivalent to success.
    Partial pitch lists are not scored as complete membership. A visual
    candidate with a reference discrepancy calls for source adjudication;
    neither source interpretation nor reference is automatically corrected.
    """
    aligned_measures=tuple(aligned_measures);part_ids=tuple(part_ids)
    base=compare_head_counts(observed_counts,reference_counts,aligned_measures=aligned_measures,
                             part_ids=part_ids,unresolved_source_heads=unresolved_source_heads)
    scope=set(observed_counts)
    if not set(observed_pitches)<=scope or set(reference_pitches)!=scope or not set(coverage)<=scope:
        raise ValueError('inconsistent aligned coverage/pitch scope')
    rows=[]
    for p in part_ids:
        for m in aligned_measures:
            k=(p,m);o=observed_counts[k];r=reference_counts[k]
            rp=Counter(reference_pitches[k])
            if sum(rp.values())!=r or any(type(v) is not int or v<0 for v in rp.values()):
                raise ValueError('reference pitch membership/count disagreement')
            op=observed_pitches.get(k)
            if op is not None:
                op=Counter(op)
                if any(type(v) is not int or v<0 for v in op.values()) or sum(op.values())>o:
                    raise ValueError('observed pitch membership/count disagreement')
            match=None if op is None or sum(op.values())!=o else op==rp
            status=coverage.get(k,'not-audited')
            if status not in ('complete-mask-candidate','unresolved','not-audited','coarse-clear-not-coverage'):
                raise ValueError('unknown coverage status')
            discrepancy=o!=r or match is False
            reason=('source-review-complete-visual-disagreement' if status=='complete-mask-candidate' and discrepancy
                    else 'unresolved-visual-disagreement' if discrepancy else None)
            rows.append(CoverageParityRow(p,str(m),o,r,status,match,reason))
    return CoverageParityAudit(tuple(rows),sum(x.observed_heads==x.reference_heads for x in rows),
        sum(x.written_pitch_match is not None for x in rows),sum(x.written_pitch_match is True for x in rows),
        sum(x.coverage_status=='complete-mask-candidate' for x in rows),
        sum(x.review_reason=='source-review-complete-visual-disagreement' for x in rows),base.unresolved_source_heads)
