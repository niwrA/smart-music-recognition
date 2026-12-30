"""Part-aware reference comparison; reference is a comparator, not truth."""
from dataclasses import dataclass
from collections import Counter
from .polyphonic_evaluation import PolyEvent,PolyHead,compare_polyphonic
from .native_score import validate_part_measure

def owned_poly_events(measure):
    """Project quarter-unit owned events to reference eighth-unit events."""
    validate_part_measure(measure)
    return tuple(PolyEvent(e.voice,2*e.onset,2*e.duration,
                 tuple(PolyHead(e.binding.part_staff,p) for p in e.pitches),
                 e.binding.part_staff if not e.pitches else None) for e in measure.events)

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
        return Counter((part if owned else None,e.onset,e.duration,h.pitch)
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
