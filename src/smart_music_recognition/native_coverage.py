"""Independent raster residual + semantic inventory audit for native evidence.

Exact source masks are needed for negative-mark coverage. Bounding boxes
are useful for detecting residual ink but cannot prove complete recognition.
"""
from dataclasses import dataclass
import numpy as np
from scipy.ndimage import binary_dilation, label
from .native_events import RhythmCoverage

@dataclass(frozen=True)
class CoverageAudit:
    status: str
    unexplained_pixels: int
    unsupported_pixels: int
    residual_boxes: tuple[tuple[int,int,int,int],...]
    unresolved_sources: tuple[str,...]
    reference: str
    @property
    def eligible(self):return self.status=="complete-mask-candidate"


def audit_ink_coverage(observed,accounted,*,source_inventory,accounted_sources,
                       exact_masks=False,reference,tolerance_pixels=1):
    """Compare two aligned boolean masks and independent source identities.

    Inventory must contain all relevant source operations, not just matches.
    Accounted mask must be rendered from semantically accepted operations.
    Exact-mask mode is an explicit input contract; boxes cannot certify it.
    No residual is discarded by a minimum-component size threshold.
    """
    a=np.asarray(observed,dtype=bool);b=np.asarray(accounted,dtype=bool)
    inv=tuple(source_inventory);covered=tuple(accounted_sources)
    if (a.ndim!=2 or a.shape!=b.shape or not a.size or not reference.strip()
            or not isinstance(tolerance_pixels,int) or not 0<=tolerance_pixels<=2
            or len(set(inv))!=len(inv) or len(set(covered))!=len(covered)
            or not set(covered)<=set(inv)):
        raise ValueError("aligned masks and complete unique source inventory required")
    dil=lambda x:binary_dilation(x,iterations=tolerance_pixels) if tolerance_pixels else x
    residual=a&~dil(b);unsupported=b&~dil(a)
    labs,n=label(residual)
    boxes=[]
    from scipy.ndimage import find_objects
    for rect in find_objects(labs):
        if rect is not None:boxes.append((rect[1].start,rect[0].start,rect[1].stop,rect[0].stop))
    unknown=tuple(sorted(set(inv)-set(covered)))
    if unknown or residual.any() or unsupported.any():status="unresolved"
    elif exact_masks and bool(a.any()) and inv:status="complete-mask-candidate"
    else:status="coarse-clear-not-coverage"
    return CoverageAudit(status,int(residual.sum()),int(unsupported.sum()),tuple(boxes),unknown,reference)


def event_rhythm_coverage(event,audit,*,scope_reference):
    """Issue a coverage candidate only for independently fenced event scope.

    This does NOT establish scope by itself; the caller must confirm that
    the exact-mask inventory covers all flags/beams/hooks/dots of the event,
    including overlapping/occluded marks. A coarse audit cannot pass.
    """
    if not audit.eligible or not scope_reference.strip() or event.measure is None:
        raise ValueError("complete exact-mask audit and exact event scope required")
    return RhythmCoverage(event.page,event.staff,event.measure,event.head_ids,event.rest_id,
                          True,True,audit.reference+" / "+scope_reference)


def audit_box_coverage(observed,source_boxes,*,accounted_sources,reference,tolerance_pixels=1):
    """First-pass regional coverage audit with pixel-space source boxes.

    Include unknown glyphs and paint operations in source_boxes, even if
    their coordinates are unavailable (None). Boxes only designate where
    accepted ink might be; they never certify semantic completeness.
    """
    a=np.asarray(observed,dtype=bool)
    if a.ndim!=2 or not a.size:raise ValueError("nonempty observed mask required")
    entries=tuple(source_boxes);ids=tuple(k for k,_ in entries)
    if len(set(ids))!=len(ids):raise ValueError("unique source IDs required")
    accepted=tuple(accounted_sources)
    if not set(accepted)<=set(ids):raise ValueError("unknown accepted source")
    b=np.zeros_like(a);located=[]
    for k,box in entries:
        if k not in accepted or box is None:continue
        l,t,r,d=box
        if not all(isinstance(v,int) for v in box) or not (0<=l<r<=a.shape[1] and 0<=t<d<=a.shape[0]):
            raise ValueError("source box must be clipped to observed pixel region")
        b[t:d,l:r]|=a[t:d,l:r];located.append(k)
    return audit_ink_coverage(a,b,source_inventory=ids,accounted_sources=located,
                             reference=reference,tolerance_pixels=tolerance_pixels)
