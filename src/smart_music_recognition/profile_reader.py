"""Initial dictionary/profile adapter for supported staff-opening evidence.

The library does not infer a key, meter, note duration or software brand.
The generic opening remains available even when extra search is unnecessary.
"""
from dataclasses import dataclass
from typing import Optional
from .opening import Opening, locate_opening
from .vision import Candidate
from .auto_seed import ProgressiveSeed, progressive_seed, scan_after_seed
from .adaptive import adaptive_head_candidates
from .recognition_profile import (RecognitionProfile, EngravingScope, Region,
    SymbolObservation, FrozenTemplate, RecognitionNeed, Strategy)

HEAD="notehead.filled"


@dataclass(frozen=True)
class ProfileRead:
    opening: Opening
    strategy: Strategy
    training: Optional[ProgressiveSeed] = None
    generic: tuple[Candidate,...] = ()
    adaptive: tuple[Candidate,...] = ()
    searched_from_x: Optional[int] = None
    searched_to_x: Optional[int] = None
    unresolved: Optional[str] = None


def _head_region(image,staff,page,index,h):
    s=staff.spacing
    return Region(page,index,(max(0,round(h.x-.8*s)),max(0,round(h.y-.57*s)),
        min(image.width,round(h.x+.8*s)+1),min(image.height,round(h.y+.57*s)+1)))


def _record_head(profile,image,staff,page,index,h,detector,supported):
    region=_head_region(image,staff,page,index,h)
    profile.record(SymbolObservation(HEAD,region,detector,h.match_score,
        ("independent-stem",) if supported else ()))
    return region


def _observed_box_geometry(box,spacing):
    # For clefs/meter this is the observed symbol bounding box. Head search
    # windows are not measured glyph footprints and are not recorded as such.
    x0,y0,x1,y1=box
    return (("width_staff_spaces",(x1-x0)/spacing),("height_staff_spaces",(y1-y0)/spacing))


def read_opening_profile(image,staff,profile: RecognitionProfile,*,scope: EngravingScope,
                         page: int,staff_index: int,need: Optional[RecognitionNeed]=None):
    """Observe supported symbols, optionally adapt when the next search needs it.

    Without a caller expectation, a missing head does not establish that a head
    ought to exist. A rest or symbol we do not support could be the first event.
    On a strong observed head the default avoids all adaptive computation.
    """
    if scope!=profile.scope:raise ValueError("use a separate profile for another engraving context")
    if page<1 or staff_index<1:raise ValueError("positive page and staff index required")
    o=locate_opening(image,staff)
    for symbol in o.clef_alternatives:
        sid={"treble-clef":"clef.g","bass-clef":"clef.f"}.get(symbol.kind)
        if sid:profile.record(SymbolObservation(sid,Region(page,staff_index,symbol.box),
                                              "opening-geometry",None,("expected-position",),
                                              geometry=_observed_box_geometry(symbol.box,staff.spacing)))
    if o.meter:
        profile.record(SymbolObservation("meter.4_4",Region(page,staff_index,o.meter.box),
                                         "opening-geometry",None,("paired-four-topology",),
                                         geometry=_observed_box_geometry(o.meter.box,staff.spacing)))
    for h in o.head_hypotheses:
        _record_head(profile,image,staff,page,staff_index,h.candidate,"generic-opening",h.stem_supported)
    if o.clef is None or o.event_search_from_x is None or o.event_search_to_x is None:
        return ProfileRead(o,Strategy("unresolved","no unique supported opening"),unresolved="opening")
    start,end=o.event_search_from_x,o.event_search_to_x
    if need is None:
        supported=tuple(h.candidate for h in o.head_hypotheses if h.stem_supported)
        # A weak geometric score only triggers extra work on an actually
        # observed supported candidate, not on all not-encountered symbols.
        need=RecognitionNeed(bool(supported),"strong" if any(h.match_score>=.85 for h in supported)
                             else "weak" if supported else "missing",
                             reason="opening evidence; unknown symbols remain unresolved")
    strategy=profile.choose(HEAD,need,scope=scope,spacing=staff.spacing,page=page,
                            staff=staff_index,start_x=start)
    if strategy.kind=="reuse-profile":
        t=profile.template_for(HEAD,scope=scope,spacing=staff.spacing,page=page,
                              staff=staff_index,start_x=start)
        found=tuple(adaptive_head_candidates(image,staff,t.payload,start_x=start,end_x=end))
        for h in found:_record_head(profile,image,staff,page,staff_index,h,"adapted-prior-profile",True)
        return ProfileRead(o,strategy,adaptive=found,searched_from_x=start,searched_to_x=end)
    if strategy.kind!="learn-if-supported":
        return ProfileRead(o,strategy)
    progress=progressive_seed(image,staff,opening=o)
    r=progress.final
    for attempt in progress.attempts:
        for h in attempt.proposed:
            _record_head(profile,image,staff,page,staff_index,h,"generic-shape-bank",True)
    if r.profile is None:
        return ProfileRead(o,strategy,training=progress,generic=r.proposed,
                           searched_from_x=r.start_x,searched_to_x=r.end_x,
                           unresolved=r.status)
    regions=tuple(_head_region(image,staff,page,staff_index,h) for h in r.seeds)
    template=FrozenTemplate(HEAD,scope,"head-consensus-v1",staff.spacing,
        regions,(page,staff_index,r.end_x),
        (("width_staff_spaces",r.profile.width_spaces),("height_staff_spaces",r.profile.height_spaces)),r.profile)
    try:
        profile.install(template)
    except ValueError as exc:
        return ProfileRead(o,strategy,training=progress,generic=r.proposed,
                           searched_from_x=r.start_x,searched_to_x=r.end_x,
                           unresolved=f"profile-refused: {exc}")
    # Additional search is justified now by the explicit need; retain both
    # channels. These post-training detections can never alter this template.
    later=scan_after_seed(image,staff,r)
    for h in later.generic:_record_head(profile,image,staff,page,staff_index,h,"generic-shape-bank",True)
    for h in later.adaptive:_record_head(profile,image,staff,page,staff_index,h,"adapted-consensus",True)
    return ProfileRead(o,strategy,progress,later.generic,later.adaptive,
                       searched_from_x=r.end_x,searched_to_x=staff.right+1)
