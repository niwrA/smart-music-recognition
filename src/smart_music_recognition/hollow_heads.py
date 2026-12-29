"""Staff-relative hollow notehead hypotheses from independent ring evidence.

This is not pitch/duration recognition. Each candidate retains competing
symbol identities when a stem or glyph outline cannot distinguish them.
All kernels are constructed ellipses, not copied notation font glyphs.
"""
from dataclasses import dataclass
import numpy as np
from scipy import ndimage as ndi, signal
from .vision import Candidate, _ink
from .opening import _stem_support
from .adaptive import _soft_ink


@dataclass(frozen=True)
class HollowHead:
    candidate: Candidate
    box: tuple[int,int,int,int]
    alternatives: tuple[str,...]
    stem_supported: bool
    ring_coverage: float
    hole_ink: float
    minimum_arc_coverage: float
    outside_ink: float
    template_width_staff_spaces: float
    template_height_staff_spaces: float
    enclosed_hole_area: float

# Width / height half-axes, tilt, inner-to-outer ratios. Distinct broader
# models allow stemless heads but are not evidence of a particular duration.
_SHAPES=(
    (.60,.40,-.30,.54,.56),
    (.69,.44,-.30,.56,.58),
    (.76,.47,-.30,.56,.58),
    (.65,.44,.0,.53,.58),
    (.84,.46,.0,.42,.64),
    (.94,.48,.0,.43,.65),
    (.84,.49,-.25,.51,.58),
)


def _kernel(s,shape):
    rx,ry,angle,ix,iy=shape
    Y,X=np.mgrid[-round(.9*s):round(.9*s)+1,-round(1.35*s):round(1.35*s)+1]
    xx=X*np.cos(angle)+Y*np.sin(angle); yy=-X*np.sin(angle)+Y*np.cos(angle)
    outer=(xx/(rx*s))**2+(yy/(ry*s))**2
    inner=(xx/(ix*rx*s))**2+(yy/(iy*ry*s))**2
    ring=(outer<=1.08)&(inner>=1.0)
    hole=inner<=.74
    exterior=(outer>=1.35)&(outer<=1.9)&(abs(Y)<.6*s)
    # Four angular sectors require ink on opposite sides and top/bottom.
    theta=np.arctan2(yy/(ry*s),xx/(rx*s))
    arcs=tuple(ring&(np.abs(np.angle(np.exp(1j*(theta-a))))<=np.pi/4)
               for a in (0,np.pi/2,np.pi,-np.pi/2))
    if not ring.any() or not hole.any() or not exterior.any() or not all(a.any() for a in arcs):return None
    return ring,hole,exterior,arcs


def _enclosed_hole(local,s):
    """Require a compact background component near the predicted centre.

    A tiny closing heals single-pixel gaps in an antialiased contour; open
    wedges and isolated filled-head edges usually fail the enclosed-hole test.
    """
    binary=local>=.48
    radius=max(1,round(.055*s))
    cy,cx=np.array(local.shape)//2
    yy,xx=np.mgrid[:local.shape[0],:local.shape[1]]
    central=(abs(xx-cx)<=.25*s)&(abs(yy-cy)<=.22*s)
    best=0.
    # Preserve thin diagonal counters before attempting to repair contours.
    for mask in (binary,ndi.binary_closing(binary,iterations=radius)):
        labels,n=ndi.label(~mask)
        for label in np.unique(labels[central]):
            if not label:continue
            region=labels==label
            if region[0,:].any() or region[-1,:].any() or region[:,0].any() or region[:,-1].any():continue
            y,x=np.where(region);area=len(x)/(s*s)
            w=(x.max()-x.min()+1)/s;h=(y.max()-y.min()+1)/s
            if not (.025<=area<=.76 and .12<=w<=1.05 and .10<=h<=.76):continue
            if abs(x.mean()-cx)>.29*s or abs(y.mean()-cy)>.26*s:continue
            best=max(best,area)
    return best


def hollow_head_candidates(image,staff,start_x,end_x):
    """Return bounded source-coordinate ring candidates with explicit alternatives."""
    if not staff.left<=start_x<end_x<=staff.right+1:raise ValueError("invalid interval")
    s=staff.spacing
    if s<8:return []
    ink=_ink(image);a=_soft_ink(image,staff)
    top=staff.lines_y[0]
    ymin=max(staff.crop[1],round(top-2.85*s));ymax=min(staff.crop[3],round(staff.lines_y[-1]+3.1*s))
    pad=round(1.5*s)
    lo=max(0,start_x-pad);hi=min(a.shape[1],end_x+pad)
    yl=max(0,ymin-pad);yh=min(a.shape[0],ymax+pad)
    sample=a[yl:yh,lo:hi]
    view=(slice(ymin-yl,ymax-yl),slice(start_x-lo,end_x-lo))
    lattice=np.zeros((ymax-ymin,end_x-start_x),dtype=bool)
    tol=max(1,round(s/8))
    for k in range(-5,15):
        y=round(top+k*s/2-ymin)
        if 0<=y<len(lattice):lattice[max(0,y-tol):y+tol+1,:]=True
    proposals=[]
    for shape in _SHAPES:
        masks=_kernel(s,shape)
        if masks is None:continue
        pos,hole,ext,arcs=masks
        kernel=pos/pos.sum()-.60*hole/hole.sum()-.15*ext/ext.sum()
        # FFT correlation for a local search; round to suppress floating ties.
        score=signal.correlate(sample,kernel,mode="same",method="fft")[view]
        score=np.round(np.where(lattice,score,-1.),6)
        maxima=(score==ndi.maximum_filter(score,size=(max(1,round(.7*s)),max(1,round(.9*s)))))&(score>=.42)
        hy,hx=np.array(pos.shape)//2
        for yy,xx in zip(*np.where(maxima)):
            x,y=int(xx+start_x),int(yy+ymin)
            if x-hx<0 or x+hx>=a.shape[1] or y-hy<staff.crop[1] or y+hy>=staff.crop[3]:continue
            local=a[y-hy:y+hy+1,x-hx:x+hx+1]
            ring=float(local[pos].mean());inner=float(local[hole].mean())
            outside=float(local[ext].mean());arc=min(float(local[m].mean()) for m in arcs)
            if ring<.47 or inner>.25 or arc<.26 or outside>.50:continue
            enclosure=max(_enclosed_hole(local,s),_enclosed_hole(ink[y-hy:y+hy+1,x-hx:x+hx+1],s))
            h=Candidate(x,y,round((y-top)/(s/2)),round(float(score[yy,xx]),3))
            stem=_stem_support(ink,staff,h)
            if not enclosure and not (stem and h.match_score>=.58 and arc>=.38):continue
            rx,ry,*_=shape
            # A stem is independent evidence for a stemmed open head; lack
            # of stem support is not sufficient to classify a whole note.
            alternatives=("notehead.open",) if stem else ("notehead.whole","notehead.open")
            box=(max(0,round(x-rx*s)),max(0,round(y-ry*s)),
                 min(image.width,round(x+rx*s)+1),min(image.height,round(y+ry*s)+1))
            proposals.append(HollowHead(h,box,alternatives,stem,round(ring,3),round(inner,3),
                                        round(arc,3),round(outside,3),2*rx,2*ry,round(enclosure,3)))
    kept=[]
    for q in sorted(proposals,key=lambda q:(-q.candidate.match_score,q.candidate.x,q.candidate.y)):
        h=q.candidate
        if not any(abs(h.x-p.candidate.x)<.70*s and abs(h.y-p.candidate.y)<.40*s for p in kept):
            kept.append(q)
    return sorted(kept,key=lambda q:(q.candidate.x,q.candidate.y))
