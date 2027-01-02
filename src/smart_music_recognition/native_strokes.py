"""Direct native PDF single-stroke evidence, with original endpoints.

A rule bounding box loses diagonal direction. Keep exact page-coordinate
endpoints, width and paint ordinal instead. This is a source candidate,
not confirmation of visible ink or a musical role.
"""
from dataclasses import dataclass
from hashlib import sha256
from math import hypot, isfinite, sqrt
from typing import Iterable


@dataclass(frozen=True)
class StraightStroke:
    document: str
    page: int
    operation_id: int
    points: tuple[tuple[float,float],tuple[float,float]]
    width: float
    cap: int = 0

    def __post_init__(self):
        if (len(self.document)!=64 or any(c not in '0123456789abcdef' for c in self.document)
                or type(self.page) is not int or self.page<1
                or type(self.operation_id) is not int or self.operation_id<1
                or len(self.points)!=2 or any(len(p)!=2 for p in self.points)
                or not all(isfinite(x) for p in self.points for x in p)
                or self.points[0]==self.points[1]
                or not isfinite(self.width) or self.width<=0 or type(self.cap) is not int or self.cap not in (0,1,2)):
            raise ValueError('exact source and nondegenerate stroke required')

    @property
    def member(self):
        return f'paint:{self.operation_id}'


def read_straight_strokes(path, *, page_numbers: Iterable[int]|None=None):
    """Yield (page, strokes) using the same ordinal namespace as native replay.

    Admit only direct, dark, solid, positive-width, single m/l stroke-only
    operations with a stable similarity CTM and standard caps. PDFMiner does
    not implement general graphics-state/clipping interpretation; an explicit
    clip or unverified/nonneutral ExtGState disables candidates until restore.
    Count *every* paint operation including nested/unsupported paint, so
    rejecting a candidate cannot renumber later accepted sources. The
    independent regional replay must still prove the actual complete atom.
    """
    from pdfminer.pdfdevice import PDFDevice
    from pdfminer.pdfinterp import PDFResourceManager,PDFPageInterpreter
    from pdfminer.pdfpage import PDFPage
    from pdfminer.utils import apply_matrix_pt
    from pdfminer.pdftypes import resolve1
    from pdfminer.psparser import literal_name

    selected=None if page_numbers is None else set(page_numbers)
    if selected is not None and any(type(i) is not int or i<1 for i in selected):
        raise ValueError('positive page numbers required')

    class Device(PDFDevice):
        def begin_page(self,p,ctm):
            x,y,r,b=p.mediabox
            self.width=r-x;self.height=b-y;self.ordinal=0;self.strokes=[]
            self.depth=0;self.blocked=False;self.stack=[];self.path_changed=False
            self.supported=(not p.rotate and p.mediabox==p.cropbox and (x,y)==(0,0)
                            and p.attrs.get('UserUnit',1)==1 and self.width>0 and self.height>0)

        def paint_path(self,gs,stroke,fill,evenodd,raw):
            self.ordinal+=1
            changed=self.path_changed
            if not self.depth:self.path_changed=False
            if (not self.supported or self.depth or self.blocked or changed or not stroke or fill
                    or self.ctm is None or len(raw)!=2 or tuple(q[0] for q in raw)!=('m','l')
                    or any(len(q)!=3 for q in raw) or gs.linecap not in (None,0,1,2)
                    or (gs.dash is not None and gs.dash[0])):
                return
            color=gs.scolor
            components={'DeviceGray':1,'DeviceRGB':3}.get(getattr(gs.scs,'name',None))
            values=(color,) if isinstance(color,(int,float)) else color
            dark=(components is not None and isinstance(values,(list,tuple)) and len(values)==components
                  and all(isinstance(v,(int,float)) and 0<=v<.5 for v in values))
            if not dark:return
            a,b,c,d,_,_=self.ctm
            sx,sy=hypot(a,b),hypot(c,d)
            if (not all(isfinite(v) for v in self.ctm) or min(sx,sy)<=0
                    or abs(sx-sy)>1e-8*max(sx,sy) or abs(a*c+b*d)>1e-8*sx*sy):return
            width=gs.linewidth*sx
            if not isfinite(width) or width<=0:return
            points=tuple((x,self.height-y) for x,y in
                         (apply_matrix_pt(self.ctm,tuple(q[1:])) for q in raw))
            # The ordinary page edge also clips strokes; reject an endpoint
            # whose full width is outside the independently replayable page.
            cap=0 if gs.linecap is None else gs.linecap
            pad=width/sqrt(2) if cap==2 else width/2
            if any(not (pad<=x<=self.width-pad and pad<=y<=self.height-pad)
                   for x,y in points):return
            try:self.strokes.append(StraightStroke(document,self.number,self.ordinal,points,width,cap))
            except ValueError:return

    class Interpreter(PDFPageInterpreter):
        def do_w(self,linewidth):
            # PDFMiner versions differ on whether they scale linewidth at
            # assignment. Store the PDF user-space operand in this device's
            # otherwise independent graphics state and scale it at paint time.
            self.graphicstate.linewidth=(float(linewidth) if isinstance(linewidth,(int,float))
                                         and isfinite(linewidth) else 0.)
        def do_cm(self,a,b,c,d,e,f):
            if not self.device.depth and self.curpath:self.device.path_changed=True
            super().do_cm(a,b,c,d,e,f)
        def do_n(self):
            if not self.device.depth:self.device.path_changed=False
            super().do_n()
        def do_Do(self,name):
            if not self.device.depth and self.curpath:self.device.path_changed=True
            self.device.depth+=1
            try:super().do_Do(name)
            finally:self.device.depth-=1
        def do_q(self):
            if not self.device.depth:
                if self.curpath:self.device.path_changed=True
                self.device.stack.append(self.device.blocked)
            super().do_q()
        def do_Q(self):
            if not self.device.depth:
                if self.curpath:self.device.path_changed=True
                self.device.blocked=self.device.stack.pop() if self.device.stack else True
            super().do_Q()
        def do_W(self):
            if not self.device.depth:self.device.blocked=True
            super().do_W()
        def do_W_a(self):
            if not self.device.depth:self.device.blocked=True
            super().do_W_a()
        def do_gs(self,name):
            if not self.device.depth:
                # PDFMiner does not apply ExtGState. Only accept explicitly
                # verified state with no width/dash/cap or opacity/mask changes.
                # Stroke adjustment may affect raster pixels, never the PDF
                # centerline; exact independent replay remains mandatory.
                try:
                    table=resolve1(self.resources.get('ExtGState',{}))
                    state=resolve1(table[literal_name(name)])
                    neutral=(not set(state)-{'Type','SA','SM','CA','ca','AIS','SMask','BM'}
                        and ('Type' not in state or literal_name(state['Type'])=='ExtGState')
                        and state.get('CA',1)==1 and state.get('ca',1)==1
                        and state.get('AIS',False)==False
                        and ('SMask' not in state or literal_name(state['SMask'])=='None')
                        and ('BM' not in state or literal_name(state['BM']) in ('Normal','Compatible'))
                        and type(state.get('SA',False)) is bool
                        and isinstance(state.get('SM',0),(int,float)) and 0<=state.get('SM',0)<=1)
                except (TypeError,KeyError,AttributeError,ValueError):neutral=False
                if not neutral:self.device.blocked=True
            super().do_gs(name)

    manager=PDFResourceManager();device=Device(manager);interpreter=Interpreter(manager,device)
    with open(path,'rb') as f:
        h=sha256()
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
        document=h.hexdigest();f.seek(0)
        for i,p in enumerate(PDFPage.get_pages(f),1):
            if selected is not None and i not in selected:continue
            device.number=i;interpreter.process_page(p)
            yield i,tuple(device.strokes)
    device.close()
