"""Automatic *candidate* staff opening segmentation from native glyph evidence."""
from dataclasses import dataclass
from .glyph_evidence import GlyphMatch
from .native_pitch import SignatureInterval, read_native_signature, NativeSignatureRead
from .vector_context import ClefContext
from .vector_notes import HEADS
from .native_rests import RESTS

METER={"meter.common":(4,4),"meter.cut":(2,2),"meter.4_4":(4,4)}
KEYS={"accidental.sharp","accidental.flat"}

@dataclass(frozen=True)
class OpeningCandidate:
    staff: int
    clef: str
    key: NativeSignatureRead|None
    meter: tuple[int,int]|None
    meter_source: int|None
    body_start: float
    signature_end: float
    unresolved_glyphs: tuple[int,...]
    basis: str

@dataclass(frozen=True)
class NativeOpeningRead:
    status: str
    candidates: tuple[OpeningCandidate,...]


def propose_native_opening(matches,staff,context: ClefContext,*,page):
    """Use a unique clef and earliest independently recognized event glyph.

    Retain plausible splits between ordered signature marks and a body
    accidental. A blank candidate never confirms zero fifths. A missing
    meter does not imply 4/4; inherited meter is a separate context decision.
    """
    matches=tuple(matches)
    if any(not isinstance(m,GlyphMatch) or m.page!=page for m in matches) or len({m.operation_id for m in matches})!=len(matches):
        raise ValueError("distinct same-page glyphs required")
    c=context.preferred
    if c is None or c.match.box is None:
        return NativeOpeningRead("unresolved-clef",())
    s=staff.spacing
    start=c.match.box[2]+.08*s
    local=[]
    for m in matches:
        x,y=m.occurrence.origin
        l,t,r,b=m.box if m.box is not None else (x,y,x,y)
        if m.operation_id==c.match.operation_id:continue
        if start<=l<=staff.right and staff.top-2*s<=y<=staff.bottom+2*s:
            local.append((l,r,m))
    local.sort(key=lambda q:(q[0],q[2].operation_id))
    body=next((q for q in local if q[2].status=="preferred" and q[2].box is not None
               and q[2].preferred in HEADS|RESTS),None)
    if body is None:return NativeOpeningRead("unresolved-body-anchor",())
    x=body[0]
    prefix=[q for q in local if q[0]<x]
    # Do not silently skip an unknown meter digit, other glyph or decoration.
    meters=[q for q in prefix if q[2].preferred in METER and q[2].status=="preferred" and q[2].box]
    if len(meters)>1:return NativeOpeningRead("ambiguous-meter",())
    meter=meters[0] if meters else None
    if meter:
        before=[q for q in prefix if q[0]<meter[0]]
        after=[q for q in prefix if q[0]>=meter[1]]
        endings=[(before,meter[0]-.04*s,after)]
    else:
        # Contiguous prefix must be key marks. At most one nearby
        # accidental can instead belong to the first head. Preserve both.
        endings=[(prefix,x-.04*s,[])]
        if prefix and prefix[-1][2].preferred in KEYS|{"accidental.natural"} and x-prefix[-1][1]<=1.55*s:
            endings.append((prefix[:-1],prefix[-1][0]-.04*s,[prefix[-1]]))
    candidates=[]
    for series,end,after in endings:
        if end<=start:continue
        unknown=[q[2].operation_id for q in series if q[2].status!="preferred" or q[2].preferred not in KEYS]
        unknown.extend(q[2].operation_id for q in after if q[2].preferred not in KEYS|{"accidental.natural"})
        key=None
        if series and not unknown:
            # This is a geometric hypothesis, not a coverage attestation:
            # the result remains provisional even when the sequence fits.
            r=read_native_signature([q[2] for q in series],staff,c.clef,
                  SignatureInterval(start,end,"provisional automatic header segmentation"),page=page)
            if r.key is not None:key=r
            else:unknown.extend(r.unresolved_ids)
        candidates.append(OpeningCandidate(context.staff,c.clef,key,
                         METER[meter[2].preferred] if meter else None,
                         meter[2].operation_id if meter else None,x,end,
                         tuple(sorted(set(unknown))),"geometry-provisional"))
    # Blank signatures are not established by glyph absence, and body
    # starts can be wrong if the first event was itself not recognized.
    return NativeOpeningRead("candidate" if len(candidates)==1 and not candidates[0].unresolved_glyphs else
                             "ambiguous" if len(candidates)>1 else "unresolved",tuple(candidates))
