"""Scoped native PDF shape evidence with compound-path fill semantics.

The optional PDFMiner device preserves each *paint operation*, rather than
splitting its subpaths into separate objects. The path is not a glyph ID:
clipping, occlusion, text glyphs, transparency and unsupported drawing
operations are not resolved. Shape preferences are evidence, not notes.
"""
from dataclasses import dataclass, field
from math import hypot, isfinite, inf
from typing import Iterable
import numpy as np
from scipy.optimize import linear_sum_assignment
from .recognition_profile import EngravingScope
from .symbol_dictionary import definition

Point = tuple[float,float]
Segment = tuple[str,tuple[Point,...]]


@dataclass(frozen=True)
class PaintedPath:
    page: int
    operation_id: int
    commands: tuple[Segment,...]
    fill_rule: str  # nonzero or evenodd

    def __post_init__(self):
        if self.page<1 or self.operation_id<1 or self.fill_rule not in ("nonzero","evenodd"):
            raise ValueError("invalid paint provenance")
        if not self.commands or self.commands[0][0]!="m":
            raise ValueError("path must begin with move")
        for op,pts in self.commands:
            if len(pts)!={"m":1,"l":1,"c":3,"h":0}.get(op,-1):
                raise ValueError("unsupported path command")
            if any(not all(isfinite(q) for q in p) for p in pts):
                raise ValueError("nonfinite path coordinate")

    @property
    def box(self):
        # Conservative control-point envelope, not exact visible Bézier bounds.
        # A move-only subpath does not paint any ink.
        ps=[p for i,(op,points) in enumerate(self.commands)
            if op!="m" or (i+1<len(self.commands) and self.commands[i+1][0] in ("l","c"))
            for p in points]
        if not ps:
            ps=[self.commands[0][1][0]]
        return min(p[0] for p in ps),min(p[1] for p in ps),max(p[0] for p in ps),max(p[1] for p in ps)


def read_painted_pages(path, *, page_numbers: Iterable[int]|None=None):
    """Yield (1-based page number, supported dark fill-only paths) from local PDF.

    Uses an optional pdfminer.six device, available in the vector extra.
    Coordinates are top-left media-box points under the PDF page transform.
    No rendering, clipping/compositing interpretation or font extraction.
    """
    from pdfminer.pdfdevice import PDFDevice
    from pdfminer.pdfinterp import PDFResourceManager,PDFPageInterpreter
    from pdfminer.pdfpage import PDFPage
    from pdfminer.utils import apply_matrix_pt,apply_matrix_rect

    selected=None if page_numbers is None else set(page_numbers)
    if selected is not None and any(not isinstance(p,int) or p<1 for p in selected):
        raise ValueError("page numbers are positive integers")
    class Device(PDFDevice):
        def begin_page(self,p,ctm):
            a,b,c,d=apply_matrix_rect(ctm,p.mediabox)
            self.height=abs(d-b); self.paths=[]; self.ordinal=0
        def paint_path(self,gstate,stroke,fill,evenodd,raw):
            self.ordinal+=1
            color=gstate.ncolor
            dark=(color<.5 if isinstance(color,(int,float)) else
                  isinstance(color,(tuple,list)) and len(color) in (1,3) and max(color)<.5)
            if stroke or not fill or not dark or self.ctm is None:return
            commands=[];current=start=None
            for op,*args in raw:
                if op not in ("m","l","c","v","y","h") or len(args)!={"m":2,"l":2,"c":6,"v":4,"y":4,"h":0}[op]:
                    return
                pts=tuple(apply_matrix_pt(self.ctm,(float(x),float(y))) for x,y in zip(args[::2],args[1::2]))
                pts=tuple((x,self.height-y) for x,y in pts)
                if op=="m": start=pts[0]
                elif current is None:return
                if op=="v":op="c";pts=(current,*pts)
                elif op=="y":op="c";pts=(*pts,pts[-1])
                current=start if op=="h" else pts[-1]
                commands.append((op,pts))
            if not commands:return
            try:self.paths.append(PaintedPath(self.number,self.ordinal,tuple(commands),"evenodd" if evenodd else "nonzero"))
            except ValueError:return
    manager=PDFResourceManager(); device=Device(manager); interpreter=PDFPageInterpreter(manager,device)
    with open(path,"rb") as f:
        for i,p in enumerate(PDFPage.get_pages(f),1):
            if selected is not None and i not in selected:continue
            device.number=i;interpreter.process_page(p)
            yield i,tuple(device.paths)
    device.close()


@dataclass(frozen=True)
class Fingerprint:
    fill_rule: str
    contours: tuple[tuple[Segment,...],...]
    width: float
    height: float


def fingerprint(path:PaintedPath,spacing:float):
    """Translate to the envelope centre and divide by supplied staff spacing.

    Retain relative contour positions, shape aspect, absolute staff-relative
    size and directed winding. Normalize explicit/implicit fill closure.
    Segment starting point may vary; no arbitrary rotation/reflection.
    """
    if not isfinite(spacing) or spacing<=0:raise ValueError("positive measured spacing required")
    x0,y0,x1,y1=path.box
    if min(x1-x0,y1-y0)<=0:return None
    cx,cy=(x0+x1)/2,(y0+y1)/2
    def norm(p):return ((p[0]-cx)/spacing,(p[1]-cy)/spacing)
    contours=[]; segments=[];current=start=None
    def finish():
        nonlocal segments
        if not segments:return True  # non-drawing move-only subpath
        if hypot(current[0]-start[0],current[1]-start[1])>1e-8:
            segments.append(("l",(current,start)))
        if len(segments)>128:return False
        contours.append(tuple(segments));segments=[]
        return True
    for op,pts in path.commands:
        pts=tuple(norm(p) for p in pts)
        if op=="m":
            if start is not None and not finish():return None
            start=current=pts[0]
        elif op=="h":
            if start is None or not finish():return None
            current=start=None
        elif current is None:return None
        else:
            segments.append((op,(current,*pts)));current=pts[-1]
    if start is not None and not finish():return None
    if not 1<=len(contours)<=8:return None
    return Fingerprint(path.fill_rule,tuple(contours),(x1-x0)/spacing,(y1-y0)/spacing)


def _contour_distance(a,b):
    if len(a)!=len(b):return inf
    n=len(a)
    ka=tuple(op for op,_ in a)
    pa=np.array([p for _,pts in a for p in pts])
    best=inf
    for j in range(n):
        bb=b[j:]+b[:j]
        if tuple(op for op,_ in bb)!=ka:continue
        pb=np.array([p for _,pts in bb for p in pts])
        best=min(best,float(np.sqrt(((pa-pb)**2).sum(axis=1)).max()))
    return best


def shape_distance(a:Fingerprint,b:Fingerprint):
    """Maximum control-point distance after cyclic contour start alignment.

    Do not merge a compound fill and a solid fill, even with identical outer
    boundaries. Match contour permutations without discarding winding. Different
    vector encodings can abstain even if rendered appearance is identical.
    """
    if a.fill_rule!=b.fill_rule or len(a.contours)!=len(b.contours):return inf
    n=len(a.contours)
    # A translated point match must satisfy this size lower bound.
    lower=max(abs(a.width-b.width),abs(a.height-b.height))/2
    costs=np.array([[_contour_distance(c,d) for d in b.contours] for c in a.contours])
    # Find the minimum bottleneck assignment, not a min-sum assignment:
    # small but critical contours must not be averaged away.
    for limit in sorted(set(costs[np.isfinite(costs)])):
        eligible=costs<=limit
        ii,jj=linear_sum_assignment(~eligible)
        if eligible[ii,jj].all():return max(lower,float(limit))
    return inf


@dataclass(frozen=True)
class ReviewedPath:
    symbol: str
    path: PaintedPath
    spacing: float
    review_reference: str

    def __post_init__(self):
        definition(self.symbol)
        if not self.review_reference.strip() or fingerprint(self.path,self.spacing) is None:
            raise ValueError("reviewed supported source path required")


@dataclass(frozen=True)
class VectorShapeMatch:
    page: int
    operation_id: int
    box: tuple[float,float,float,float]
    status: str
    preferred: str|None
    # (symbol, distance, source page, source paint operation ID)
    alternatives: tuple[tuple[str,float,int,int],...]


@dataclass(frozen=True, init=False)
class FrozenVectorProfile:
    """Reviewed source-specific shape bank, frozen before transfer pages.

    Separate from raster profile persistence. No auto-learning or transfer
    across an explicit engraving scope; no classification of training pages.
    """
    scope: EngravingScope
    examples: tuple[ReviewedPath,...]
    training_through: int
    max_distance: float
    margin: float
    _bank: tuple[tuple[ReviewedPath,Fingerprint],...] = field(repr=False)

    def __init__(self,scope:EngravingScope,examples:Iterable[ReviewedPath],*,max_distance=.035,margin=.012):
        examples=tuple(examples)
        if not examples or not all(isfinite(x) and x>0 for x in (max_distance,margin)):
            raise ValueError("nonempty examples and positive comparison thresholds required")
        keys=[(e.path.page,e.path.operation_id) for e in examples]
        if len(keys)!=len(set(keys)):raise ValueError("one review per physical paint operation")
        object.__setattr__(self,"scope",scope)
        object.__setattr__(self,"examples",examples)
        object.__setattr__(self,"training_through",max(e.path.page for e in examples))
        object.__setattr__(self,"max_distance",max_distance)
        object.__setattr__(self,"margin",margin)
        object.__setattr__(self,"_bank",tuple((e,fingerprint(e.path,e.spacing)) for e in examples))

    def match(self,path:PaintedPath,spacing:float,*,scope:EngravingScope):
        if scope!=self.scope or path.page<=self.training_through:
            raise ValueError("target must follow frozen training pages in same scope")
        f=fingerprint(path,spacing)
        by_symbol={}
        if f is not None:
            for e,g in self._bank:
                if max(abs(f.width-g.width),abs(f.height-g.height))>2*(self.max_distance+self.margin):continue
                d=shape_distance(f,g)
                if isfinite(d) and d<=self.max_distance+self.margin:
                    row=(e.symbol,d,e.path.page,e.path.operation_id)
                    if e.symbol not in by_symbol or d<by_symbol[e.symbol][1]:by_symbol[e.symbol]=row
        alternatives=tuple(sorted(by_symbol.values(),key=lambda x:(x[1],x[0])))
        preferred=None
        if alternatives and alternatives[0][1]<=self.max_distance and (len(alternatives)==1 or alternatives[1][1]-alternatives[0][1]>=self.margin):
            preferred=alternatives[0][0]
        status="preferred" if preferred else "ambiguous" if alternatives else "unresolved"
        return VectorShapeMatch(path.page,path.operation_id,path.box,status,preferred,alternatives)
