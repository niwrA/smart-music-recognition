"""Conservative continuation headers for a caller-established logical staff.

An inherited meter is a semantic candidate with provenance, never a glyph
at the continuation location. Ambiguous new signatures/marks are not skipped.
"""
from dataclasses import dataclass
from .opening import locate_opening
from .pitch_context import HeaderContext,KeyRead,KeySignature,read_header_context,read_key_signature

@dataclass(frozen=True)
class InheritedMeter:
    kind: str
    source: str

@dataclass(frozen=True)
class ContinuationContext:
    scope: str
    meter: InheritedMeter
    fifths: int

    def __post_init__(self):
        if not self.scope or not self.meter.source or self.meter.kind!="meter-4/4" or not -7<=self.fifths<=7:
            raise ValueError("supported scoped origin required")

def context_from_header(header,*,scope,source):
    """Freeze the last explicit meter source; retain current verified key."""
    if header.status not in ("candidate","continuation-candidate") or header.key is None or len(header.key.candidates)!=1:
        return None
    if header.meter is None or header.meter.kind!="meter-4/4":return None
    meter=header.meter if isinstance(header.meter,InheritedMeter) else InheritedMeter(header.meter.kind,source)
    return ContinuationContext(scope,meter,header.key.candidates[0].fifths)

def read_continuation_header(image,staff,context,*,scope):
    """Use a prior context only for the same caller-established logical staff.

    A new explicit supported header wins. To inherit meter, require a visible
    clef, stem-supported first filled head and a complete repeated signature
    matching the earlier key (or blank/only small non-key fragments for zero fifths).
    A new, ambiguous or unknown prefix abstains.
    """
    o=locate_opening(image,staff)
    explicit=read_header_context(image,staff,o)
    if explicit.status=="candidate":return explicit
    if context is None or context.scope!=scope or o.clef is None or o.meter is not None or o.first_filled_head is None:
        return explicit
    start=o.header_search_from_x;s=staff.spacing
    if start is None:return explicit
    end=round(o.first_filled_head.x-.85*s)
    if not start<end<=staff.right+1:return explicit
    key=read_key_signature(image,staff,start,end,o.clef.kind)
    if (context.fifths==0 and key.status=="unresolved" and key.unexplained_groups and
            all(d-b<=.25*s and a>=o.first_filled_head.x-2*s
                for a,b,c,d in key.unexplained_groups)):
        # Tiny horizontal fragments near the first supported head cannot
        # form a complete key glyph (e.g. ledger or articulation ink).
        # Preserve their boxes and leave ALL pixels in the measure window.
        key=KeyRead("non-key-prefix-candidate",(KeySignature(0),),key.unexplained_groups,key.evidence)
    if len(key.candidates)!=1 or key.status not in ("candidate","blank-region-candidate","non-key-prefix-candidate"):
        return explicit
    k=key.candidates[0]
    if k.fifths!=context.fifths:return explicit
    if k.marks:
        last=max(m.box[2] for m in k.marks)
        # A mark immediately next to the first head may be its accidental,
        # not a repeated signature. Do not silently consume it.
        if o.first_filled_head.x-last<1.6*s:return explicit
        event_start=last
    else:event_start=start
    return HeaderContext("continuation-candidate",o.clef.kind,key,context.meter,event_start)
