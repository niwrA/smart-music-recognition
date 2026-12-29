"""Dictionary-driven generic head-region search, with evidence inventory.

Filled and hollow searches are invoked only for compatible requested classes.
This is a candidate search, not an event decoder. A stemless hollow candidate
can retain both whole and open-head alternatives.
"""
from dataclasses import dataclass, replace
from .vision import Candidate, filled_head_candidates, _ink
from .opening import _stem_support
from .hollow_heads import HollowHead, hollow_head_candidates
from .recognition_profile import Region,SymbolObservation,RecognitionProfile,EngravingScope
from .profile_reader import _record_head

HEAD_TYPES=("notehead.filled","notehead.open","notehead.whole")


@dataclass(frozen=True)
class HeadSearch:
    expected_symbols: tuple[str,...]
    start_x: int
    end_x: int
    filled: tuple[Candidate,...]
    hollow: tuple[HollowHead,...]


def scan_head_region(image,staff,profile: RecognitionProfile,*,scope: EngravingScope,
                     page:int,staff_index:int,start_x:int,end_x:int,
                     expected_symbols=HEAD_TYPES):
    """Observe candidates only within requested local region.

    Even when only one hollow type was requested, keep other supported
    identities rather than force the expected type. No measured head geometry
    is stored from an approximate template box.
    """
    if scope!=profile.scope:raise ValueError("use a separate engraving profile")
    if page<1 or staff_index<1 or not staff.left<=start_x<end_x<=staff.right+1:
        raise ValueError("invalid source region")
    expected=tuple(dict.fromkeys(expected_symbols))
    if not expected or any(s not in HEAD_TYPES for s in expected):
        raise ValueError("supported head requests only")
    filled=()
    if "notehead.filled" in expected:
        local=replace(staff,left=start_x,right=end_x-1)
        filled=tuple(filled_head_candidates(image,local))
        ink=_ink(image)
        for h in filled:_record_head(profile,image,staff,page,staff_index,h,"generic-filled",_stem_support(ink,staff,h))
    hollow=()
    if any(s in expected for s in ("notehead.open","notehead.whole")):
        hollow=tuple(hollow_head_candidates(image,staff,start_x,end_x))
        for h in hollow:
            c=h.candidate;support=("ring-arcs",)+ (("enclosed-hole",) if h.enclosed_hole_area else ("unresolved-contour",))+ (("independent-stem",) if h.stem_supported else ())
            for sid in h.alternatives:
                profile.record(SymbolObservation(sid,Region(page,staff_index,h.box),
                    "generic-hollow",c.match_score,support))
    return HeadSearch(expected,start_x,end_x,filled,hollow)


def family_context(scope: EngravingScope):
    """Stable context key for the experimental geometric family."""
    import json
    return json.dumps((scope.document,scope.context,scope.size_class),ensure_ascii=False,separators=(",",":"))


def scan_transferred_heads(image,staff,profile: RecognitionProfile,family,*,scope: EngravingScope,
                           page:int,staff_index:int,start_x:int,end_x:int,calibration=None):
    """Record family-transfer or reviewed-exemplar candidates, not verified
    events. The profile's explicit document scope must match the family."""
    from .head_family import search_family,search_calibrated
    if scope!=profile.scope:raise ValueError("use a separate engraving profile")
    if min(page,staff_index)<1:raise ValueError("positive source indices required")
    context=family_context(scope)
    if calibration is None:
        matches=search_family(image,staff,family,context=context,start_x=start_x,end_x=end_x)
        detector="filled-shape-transfer"
    else:
        matches=search_calibrated(image,staff,family,calibration,context=context,start_x=start_x,end_x=end_x)
        detector="calibrated-hollow-shape"
    s=staff.spacing
    for m in matches:
        c=m.candidate;o=m.shape.outer
        # The model's predicted extent is a source region, not a measured
        # geometry observation. Competing identities remain explicit.
        import math
        rx=s*math.hypot(o.rx*math.cos(o.angle),o.ry*math.sin(o.angle))
        ry=s*math.hypot(o.rx*math.sin(o.angle),o.ry*math.cos(o.angle))
        box=(max(0,round(c.x-rx)),max(0,round(c.y-ry)),
             min(image.width,round(c.x+rx)+1),min(image.height,round(c.y+ry)+1))
        support=("outer-shape-transfer","interior-white","masked-ring")
        support+=(("independent-stem",) if m.stem else ("stem-not-supported",))
        if calibration is not None:support+=("reviewed-exemplar-model",)
        alternatives=("notehead.open",) if m.stem else ("notehead.open","notehead.whole")
        for sid in alternatives:
            profile.record(SymbolObservation(sid,Region(page,staff_index,box),detector,
                              min(1.,max(0.,c.match_score)),support))
    return tuple(matches)
