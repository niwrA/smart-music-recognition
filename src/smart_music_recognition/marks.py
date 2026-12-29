"""Small conventional marks predicted relative to an observed notehead.

Only original geometric models. Articulation ink must be separate from the
head/stem envelope; accidental matches explicitly ignore staff-line rows.
"""
from dataclasses import dataclass
from itertools import product
import numpy as np
from scipy import ndimage as ndi
from PIL import Image,ImageDraw


@dataclass(frozen=True)
class Mark:
    symbol: str
    box: tuple[int,int,int,int]
    score: float
    anchor_x: int
    # Model parameters describe a fit, not measured source dimensions.
    model: str | None = None
    fit: tuple[float,float,float] | None = None
    channel: str = "generic"


def _accidental_model(s, kind, sx, sy, weight, style="compact"):
    hx,hy=round(.95*s),round(1.95*s)
    im=Image.new("L",(2*hx+1,2*hy+1))
    d=ImageDraw.Draw(im)
    def line(pts,w):
        d.line([(round(hx+x*s*sx),round(hy+y*s*sy)) for x,y in pts],
               fill=1,width=max(1,round(w*s*weight)),joint="curve")
    if kind=="sharp":
        # Crossbars have their own spacing, slope and thickness. Longer
        # verticals and heavier oblique bars are common engraving variants;
        # scaling the compact model alone does not reproduce this topology.
        if style=="compact":
            half=.22;vertical=1.02;stagger=0.;separation=.34;slope=.13;bar=.20
        elif style=="engraved":
            half=.23;vertical=1.25;stagger=.08;separation=.49;slope=.17;bar=.34
        elif style=="engraved-light":
            half=.23;vertical=1.25;stagger=.08;separation=.47;slope=.17;bar=.25
        else:raise ValueError("unknown sharp model")
        for side in (-1,1):
            x=side*half;y=-side*stagger
            line([(x,y-vertical),(x,y+vertical)],.105)
        for y in (-separation,separation):
            line([(-.49,y+slope),(.49,y-slope)],bar)
    elif kind=="natural":
        line([(-.24,-1.17),(-.24,.57)],.12)
        line([(.24,-.58),(.24,1.17)],.12)
        for y in (-.43,.34):line([(-.24,y+.13),(.24,y-.13)],.18)
    else:
        line([(-.27,-1.43),(-.27,.63)],.105)
        line([(-.27,.12),(-.04,-.20),(.24,-.24),(.40,-.03),
              (.32,.24),(.07,.47),(-.27,.69)],.15)
    return np.asarray(im)>0


def _accidentals(residual,valid,x0,y0,head_x,head_y,s,*,centers_x=None,centers_y=None,sharp_variants=()):
    """Compare bounded left-of-head shapes against both ink and empty space."""
    hx,hy=round(.95*s),round(1.95*s)
    tolerance=max(1,round(.065*s))
    near=ndi.binary_dilation(residual,iterations=tolerance)&valid
    choices={}
    xs=tuple(centers_x) if centers_x is not None else range(round(head_x-2.25*s),round(head_x-1.0*s)+1,max(1,round(.08*s)))
    ys=tuple(centers_y) if centers_y is not None else range(round(head_y-.17*s),round(head_y+.17*s)+1,max(1,round(.08*s)))
    def search(kind,variants,channel):
        for style,sx,sy,weight in variants:
            p=_accidental_model(s,kind,sx,sy,weight,style)
            py,px=np.where(p);a,b=px.min(),px.max()+1;c,d=py.min(),py.max()+1
            widened=ndi.binary_dilation(p,iterations=tolerance)
            margin=max(1,round(.12*s))
            around=np.zeros_like(p)
            around[max(0,c-margin):d+margin,max(0,a-margin):b+margin]=True
            for x in xs:
                for y in ys:
                    l=x-x0-hx;t=y-y0-hy;r=l+p.shape[1];bt=t+p.shape[0]
                    if l<0 or t<0 or r>residual.shape[1] or bt>residual.shape[0]:continue
                    v=valid[t:bt,l:r];expected=p&v
                    actual=residual[t:bt,l:r]&around
                    if expected.sum()<.5*p.sum() or not actual.any():continue
                    recall=float((near[t:bt,l:r]&expected).sum()/expected.sum())
                    explained=float((actual&widened).sum()/actual.sum())
                    density=actual.sum()/expected.sum()
                    if recall<.81 or explained<.82 or not .55<=density<=1.65:continue
                    score=(recall+explained)/2
                    box=(x-hx+int(a),y-hy+int(c),x-hx+int(b),y-hy+int(d))
                    m=Mark("accidental."+kind,box,score,head_x,style,(sx,sy,weight),channel)
                    if kind not in choices or m.score>choices[kind].score:choices[kind]=m
    for kind in ("sharp","natural","flat"):
        styles=("compact","engraved","engraved-light") if kind=="sharp" else ("compact",)
        search(kind,product(styles,(.9,1.1),(.9,1.1),(.85,1.15)),"generic")
    ranked=sorted(choices.values(),key=lambda m:-m.score)
    # The profile is a second channel, never a reason to omit competitors.
    # A strong unambiguous generic result does not trigger extra work.
    weak=not ranked or ranked[0].score<.90 or (len(ranked)>1 and ranked[0].score-ranked[1].score<.055)
    if sharp_variants and weak:
        search("sharp",sharp_variants,"profile")
    return sorted(choices.values(),key=lambda m:-m.score)


def marks_for_head(local, valid, x0, y0, staff, head_x, head_y, support_boxes, *, sharp_variants=()):
    """Return unique mark candidates and a separate competing accidental set.

    local and valid are non-staff ink and its availability, in source coords.
    Templates never fill occluded staff-line ink. Absence is not a mark.
    """
    s=staff.spacing
    residual=local.copy()
    # Mask actual predicted note support, not a broad enclosing rectangle.
    margin=max(1,round(.10*s))
    for a,c,b,d in support_boxes:
        a,b=max(0,a-x0-margin),min(local.shape[1],b-x0+margin)
        c,d=max(0,c-y0-margin),min(local.shape[0],d-y0+margin)
        if a<b and c<d:residual[c:d,a:b]=False
    marks=[]
    labelled,n=ndi.label(residual,structure=np.ones((3,3)))
    for i,sl in enumerate(ndi.find_objects(labelled),1):
        if sl is None:continue
        yy,xx=sl;w=xx.stop-xx.start;h=yy.stop-yy.start
        piece=labelled[sl]==i
        fill=piece.mean()
        cx=x0+(xx.start+xx.stop-1)/2;cy=y0+(yy.start+yy.stop-1)/2
        dx=(cx-head_x)/s;dy=(cy-head_y)/s
        box=(x0+xx.start,y0+yy.start,x0+xx.stop,y0+yy.stop)
        symbol=None;score=0.
        dot=.12<=w/s<=.47 and .12<=h/s<=.47 and .6<=w/h<=1.65 and fill>=.56
        step=round((head_y-staff.lines_y[0])/(s/2))
        expected_dot_y=head_y-.5*s if step%2==0 else head_y
        if dot and .82<=dx<=1.9 and abs(cy-expected_dot_y)<=.27*s:
            symbol="dot.augmentation";score=float(.75+.2*fill)
        elif abs(dx)<=.47 and .78<=abs(dy)<=3.4:
            # Do not relabel an expected ledger line as articulation.
            outside=cy<staff.lines_y[0] or cy>staff.lines_y[-1]
            staff_edge=staff.lines_y[0] if cy<staff.lines_y[0] else staff.lines_y[-1]
            ledger=outside and min(staff_edge,head_y)<=cy<=max(staff_edge,head_y) and abs((cy-staff_edge)/s-round((cy-staff_edge)/s))<.17
            if dot:
                symbol="articulation.staccato";score=float(.75+.2*fill)
            elif not ledger and .50<=w/s<=1.65 and .07<=h/s<=.26 and fill>=.80:
                symbol="articulation.tenuto";score=float(.75+.2*fill)
            elif .65<=w/s<=1.75 and .25<=h/s<=.85 and .18<=fill<=.68 and w>=5:
                # The two arms converge towards the right; left has a gap.
                widths=[]
                for col in range(w):
                    rows=np.flatnonzero(piece[:,col]);widths.append(rows[-1]-rows[0]+1 if len(rows) else 0)
                left=np.mean(widths[:max(1,w//3)]);right=np.mean(widths[-max(1,w//3):])
                if left>=.50*h and right<=.65*left and piece[:,0:max(1,w//3)].sum()>=3:
                    symbol="articulation.accent";score=.81
        if symbol:
            marks.append(Mark(symbol,box,score,head_x))
    # Avoid the heavier template bank if no left-side unexplained ink exists.
    left=max(0,round(head_x-2.9*s)-x0);right=min(local.shape[1],round(head_x-.85*s)-x0)
    top=max(0,round(head_y-1.65*s)-y0);bottom=min(local.shape[0],round(head_y+1.3*s)-y0)
    competing=()
    if left<right and top<bottom and residual[top:bottom,left:right].sum()>=max(4,round(.12*s*s)):
        # Pad to let the template inspect white margins even at window edges.
        # Padded pixels are not observable and may not establish shape evidence.
        pad=round(2*s)
        r=np.pad(residual,pad);v=np.pad(valid,pad,constant_values=False)
        found=_accidentals(r,v,x0-pad,y0-pad,head_x,head_y,s,sharp_variants=sharp_variants)
        if found:
            if len(found)>1 and found[0].score-found[1].score<.055:
                competing=tuple(found)
            else:marks.append(found[0])
    # Multiple augmentation dots or conflicting accidental candidates are not
    # reduced to a single duration/alteration. Caller marks the region unresolved.
    return tuple(marks),competing
