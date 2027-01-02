"""Independent, region-scoped PDF paint replay; not a symbol classifier.

Use a separate PDF parser and renderer from the native recognition readers.
A paint operation is indivisible: every member must be explained. Unknown
forms/images/shades are not admitted as semantic evidence.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
from io import BytesIO
from math import isfinite
import numpy as np
from .native_coverage import CoverageAudit, audit_ink_coverage

_TEXT = {b'Tj', b'TJ', b"'", b'"'}
_PATH = {b'S', b's', b'f', b'F', b'f*', b'B', b'B*', b'b', b'b*'}
_OPAQUE = {b'Do': 'xobject', b'sh': 'shade', b'INLINE IMAGE': 'inline-image'}
_STATE = set(b'q Q cm w J j M d ri i gs CS cs SC SCN sc scn G g RG rg K k m l c v y h re W W* n BT ET Tc Tw Tz TL Tf Tr Ts Td TD Tm T*'.split())


class UnsupportedReplay(ValueError):
    """The source cannot be independently inventoried within this contract."""


@dataclass(frozen=True)
class PaintOperation:
    id: str
    operator: str
    kind: str
    members: tuple[str, ...]


@dataclass(frozen=True)
class RegionReplay:
    document: str
    page: int
    region: tuple[float, float, float, float]
    scale: float
    inventory: tuple[PaintOperation, ...]
    accounted: tuple[str, ...]
    audit: CoverageAudit
    differing_pixels: int
    render_count: int
    accounted_rules: tuple[str, ...] = ()


@dataclass(frozen=True)
class RegionRequest:
    id: str
    region: tuple[float,float,float,float]
    accepted_members: tuple[str,...]
    reference: str

@dataclass(frozen=True)
class UnscopedReplay:
    """Independently replayed paint outside the union of the regional fences.

    This is relative to the canonical shared frame, not necessarily the page.
    Membership is visual provenance, not a semantic or ownership claim.
    """
    document: str
    page: int
    frame: tuple[float,float,float,float]
    scale: float
    fences: tuple[tuple[str,tuple[float,float,float,float]],...]
    inventory: tuple[PaintOperation,...]
    shared_operation_ids: tuple[str,...]
    paint_pixels: int
    ink_pixels: int


@dataclass(frozen=True)
class BatchReplay:
    regions: tuple[tuple[str,RegionReplay],...]
    shared_groups: int
    fallback_regions: tuple[str,...]
    render_count: int
    unscoped_paint_pixels: int = 0
    unscoped_ink_pixels: int = 0
    unscoped_operation_candidates: tuple[str,...] = ()
    unscoped_replay: UnscopedReplay | None = None

def _union_boxes(boxes):
    if not boxes:return None
    return (min(b[0] for b in boxes),min(b[1] for b in boxes),
            max(b[2] for b in boxes),max(b[3] for b in boxes))

def _overlap(a,b):
    return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]


def _trace(data, number):
    """Match PDFMiner glyph/paint ordinals, including skipped and nested items."""
    from pdfminer.pdfdevice import PDFTextDevice
    from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter
    from pdfminer.pdfpage import PDFPage
    from pdfminer.utils import apply_matrix_pt, apply_matrix_rect

    class Device(PDFTextDevice):
        depth = 0

        def begin_page(self, page, ctm):
            _, y, _, b = apply_matrix_rect(ctm, page.mediabox)
            self.height = abs(b-y)
            self.glyph = self.paint = 0
            self.events = []
            self.lines = {}
            self.hints = []
            self.text_boxes = []

        def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate):
            self.glyph += 1
            advance=font.char_width(cid)*fontsize*scaling
            # Deliberately only a scheduling hint (not an ink bound). The
            # independently rendered complement validates every exclusion.
            if not self.depth:
                x,y=apply_matrix_pt(matrix,(0,rise))
                em=max(abs(matrix[0]*fontsize*scaling),abs(matrix[3]*fontsize),1)
                width=max(abs(matrix[0]*advance),.6*em)
                self.text_boxes.append((x-.3*em,self.height-y-1.05*em,
                                        x+width+.3*em,self.height-y+.4*em))
            return advance

        def render_string(self, *args):
            start = self.glyph
            self.text_boxes=[]
            super().render_string(*args)
            if not self.depth:
                self.events.append(('text', tuple(f'glyph:{i}' for i in range(start+1, self.glyph+1))))
                self.hints.append(_union_boxes(self.text_boxes))

        def paint_path(self, gs, stroke, fill, evenodd, raw):
            self.paint += 1
            member = f'paint:{self.paint}'
            if not self.depth:
                self.events.append(('path', (member,)))
                pts=[apply_matrix_pt(self.ctm,(x,y)) for seg in raw
                     for x,y in zip(seg[1::2],seg[2::2])]
                # Pad for stroke/antialiasing; complement catches exceptions.
                pad=max(1.,abs(gs.linewidth or 0)*max(abs(v) for v in self.ctm[:4])*2)
                self.hints.append((min(x for x,y in pts)-pad,self.height-max(y for x,y in pts)-pad,
                                   max(x for x,y in pts)+pad,self.height-min(y for x,y in pts)+pad) if pts else None)
                if stroke and not fill and len(raw)==2 and raw[0][0]=='m' and raw[1][0]=='l':
                    p1,p2=(apply_matrix_pt(self.ctm,tuple(seg[1:])) for seg in raw)
                    x0,x1=sorted((p1[0],p2[0])); y0,y1=sorted((self.height-p1[1],self.height-p2[1]))
                    self.lines[member]=(x0,y0,x1,y1)

        def render_image(self, name, stream):
            if not self.depth:
                self.events.append(('inline-image', ()))
                self.hints.append(None)

    class Interpreter(PDFPageInterpreter):
        def do_Do(self, name):
            if not self.device.depth:
                self.device.events.append(('xobject', ()))
                self.device.hints.append(None)
            self.device.depth += 1
            try:
                super().do_Do(name)
            finally:
                self.device.depth -= 1

        def do_sh(self, name):
            if not self.device.depth:
                self.device.events.append(('shade', ()))
                self.device.hints.append(None)

    manager=PDFResourceManager(); device=Device(manager)
    for i,page in enumerate(PDFPage.get_pages(BytesIO(data)),1):
        if i==number:
            Interpreter(manager,device).process_page(page)
            return device.events, device.lines, device.hints
    raise ValueError('page out of range')


def _check_graphics_state(resources, name):
    """Only normal, unmasked composition; reject unknown extension state."""
    table=resources.get('/ExtGState', {})
    table=table.get_object() if hasattr(table,'get_object') else table
    state=table.get(name)
    if state is None:
        raise UnsupportedReplay('missing graphics state')
    state=state.get_object()
    # Other entries may implement transfer functions, overprint, etc.
    allowed={'/Type','/CA','/ca','/BM','/SMask','/AIS','/TK','/LW','/LC','/LJ','/ML','/D','/RI','/FL','/SA','/SM'}
    if (set(state)-allowed or state.get('/BM','/Normal') not in ('/Normal','/Compatible')
            or state.get('/SMask','/None')!='/None' or state.get('/AIS',False)!=False
            or float(state.get('/CA',1))!=1 or float(state.get('/ca',1))!=1):
        raise UnsupportedReplay('unsupported compositing graphics state')


class PdfPaintReplay:
    """Replay exact direct-page operations in one fixed crop.

    Coordinates are unrotated top-left PDF points (media/crop boxes must
    agree). A source/scale/crop-bound inventory is generated by alpha replay,
    not by candidate positions or the recognition output. A full stream
    round-trip and fully suppressed stream must pass before any certificate.
    Use as a context manager. No source file is modified.
    """
    def __init__(self,path,*,page,region,scale=3,max_renders=2048):
        import fitz
        from pypdf import PdfReader
        from pypdf.generic import ContentStream
        if (not isinstance(page,int) or page<1 or len(region)!=4
                or not all(isfinite(x) for x in (*region,scale)) or not 1<=scale<=12
                or not isinstance(max_renders,int) or max_renders<3):
            raise ValueError('invalid replay scope or budget')
        with open(path,'rb') as f: data=f.read()
        self.document=sha256(data).hexdigest(); self.page=page; self.region=tuple(region)
        self.scale=scale; self.max_renders=max_renders; self.render_count=0
        reader=PdfReader(BytesIO(data)); p=reader.pages[page-1]
        if (p.rotation or p.mediabox!=p.cropbox or tuple(map(float,p.mediabox.lower_left))!=(0.,0.)
                or float(p.get('/UserUnit',1))!=1 or p.get('/Group') is not None
                or reader.trailer['/Root'].get('/OCProperties') is not None):
            raise UnsupportedReplay('unsupported page coordinate or compositing context')
        x,y,r,b=region
        if not (0<=x<r<=float(p.mediabox.width) and 0<=y<b<=float(p.mediabox.height)
                and (r-x)*(b-y)*scale**2<=8_000_000):
            raise ValueError('region must be nonempty, inside page and within pixel budget')
        stream=p.get_contents()
        if stream is None: raise UnsupportedReplay('no content stream')
        trace,lines,self._hints=_trace(data,page)
        self._segments=[]; operations=[]; pending=[]; modes=[]; mode=0
        for index,(operands,operator) in enumerate(stream.operations):
            part=ContentStream(None,reader); part.operations=[(operands,operator)]
            chunk=part.get_data()
            if operator in _TEXT or operator in _PATH or operator in _OPAQUE:
                kind='text' if operator in _TEXT else 'path' if operator in _PATH else _OPAQUE[operator]
                pos=len(operations)
                if pos>=len(trace) or trace[pos][0]!=kind:
                    raise UnsupportedReplay('independent source ordinal alignment failed')
                members=trace[pos][1]
                operations.append(PaintOperation(f'op:{index}',operator.decode('ascii'),kind,members))
                suppressed=(b'3 Tr\n'+chunk+str(mode).encode()+b' Tr\n' if kind=='text'
                            else (b'h\nn\n' if operator in {b's',b'b',b'b*'} else b'n\n')
                            if kind=='path' else b'')
                self._segments.append((b''.join(pending),chunk,suppressed));pending=[]
            elif operator in _STATE:
                if operator==b'q': modes.append(mode)
                elif operator==b'Q':
                    if not modes: raise UnsupportedReplay('unbalanced graphics state')
                    mode=modes.pop()
                elif operator==b'Tr':
                    mode=int(operands[0])
                    if mode not in (0,1,2,3):raise UnsupportedReplay('text clipping not supported')
                elif operator==b'gs':_check_graphics_state(p['/Resources'],operands[0])
                pending.append(chunk)
            else:raise UnsupportedReplay(f'unsupported content operator: {operator!r}')
        if modes or len(trace)!=len(operations):
            raise UnsupportedReplay('unbalanced or unmatched content operations')
        self._tail=b''.join(pending);self.operations=tuple(operations)
        self._all=frozenset(range(len(operations)))
        # A rule is a safe alias only if both geometry matches are unique.
        # This deliberately leaves compound, rectangle and duplicate paths unresolved.
        self.rule_members={}
        import pdfplumber
        from .vector_evidence import page_rules
        with pdfplumber.open(BytesIO(data)) as pdf:
            candidates={}
            for rule in page_rules(pdf.pages[page-1]):
                if not rule.source.startswith('line:'):continue
                box=(rule.x0,rule.y0,rule.x1,rule.y1)
                matches=[member for member,coords in lines.items() if max(abs(a-b) for a,b in zip(box,coords))<1e-5]
                if len(matches)==1:candidates[rule.source]=matches[0]
            for rule,member in candidates.items():
                if list(candidates.values()).count(member)==1:self.rule_members[rule]=member
        self._known_members={m for op in self.operations for m in op.members}
        self._doc=fitz.open(stream=data,filetype='pdf')
        self._clip=fitz.Rect(region);self._matrix=fitz.Matrix(scale,scale)
        try:
            self._original=self._image()
            self._xref=self._doc.get_new_xref()
            self._doc.update_object(self._xref,'<<>>')
            self._doc.update_stream(self._xref,b'')
            self._doc[page-1].set_contents(self._xref)
            full=self._render(self._all)
            if not np.array_equal(full,self._original):
                raise UnsupportedReplay('serialized full replay differs from original')
            if self._render(frozenset())[:,:,1].any():
                raise UnsupportedReplay('suppressed stream still paints')
        except Exception:
            self.close()
            raise

    def close(self):
        if not self._doc.is_closed:self._doc.close()

    def __enter__(self):return self
    def __exit__(self,*args):self.close()

    def _image(self):
        import fitz
        if self.render_count>=self.max_renders:raise UnsupportedReplay('regional replay budget exceeded')
        self.render_count+=1
        pix=self._doc[self.page-1].get_pixmap(matrix=self._matrix,clip=self._clip,
                         colorspace=fitz.csGRAY,alpha=True,annots=False)
        return np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,2)

    def _render(self,active):
        payload=b''.join(pre+(normal if i in active else suppressed)
                         for i,(pre,normal,suppressed) in enumerate(self._segments))+self._tail
        self._doc.update_stream(self._xref,payload)
        return self._image()

    def inventory(self):
        """Independent alpha isolation. Includes white/overpainted marks."""
        if hasattr(self,'_inventory'):return self._inventory
        relevant=[]
        def visit(lo,hi):
            if lo==hi:return
            if not self._render(frozenset(range(lo,hi)))[:,:,1].any():return
            if hi-lo==1:relevant.append(lo);return
            mid=(lo+hi)//2
            visit(lo,mid);visit(mid,hi)
        visit(0,len(self.operations))
        self._inventory=tuple(relevant)
        # A regional replay from independently discovered operations must
        # reconstruct every original pixel, not only the thresholded mask.
        if not np.array_equal(self._render(frozenset(relevant)),self._original):
            del self._inventory
            raise UnsupportedReplay('regional inventory does not reproduce original')
        return self._inventory

    def _audit_inventory(self,active,original,replay,accepted_members,reference,region):
        supplied=tuple(accepted_members)
        if len(set(supplied))!=len(supplied):raise ValueError('duplicate semantic claim')
        accepted={self.rule_members.get(m,m) for m in supplied}
        if not accepted<=self._known_members:raise ValueError('unknown source member')
        covered=tuple(i for i in active if self.operations[i].members
                      and set(self.operations[i].members)<=accepted)
        # Premultiplied grayscale on transparent canvas -> white background.
        def ink(a):return a[:,:,1]>a[:,:,0]
        inventory=tuple(self.operations[i] for i in active)
        ids=tuple(self.operations[i].id for i in covered)
        audit=audit_ink_coverage(ink(original),ink(replay),
            source_inventory=tuple(op.id for op in inventory),accounted_sources=ids,
            exact_masks=True,reference=reference,tolerance_pixels=0)
        diff=int(np.count_nonzero(np.any(original!=replay,axis=2)))
        if diff and audit.eligible:audit=replace(audit,status='unresolved')
        covered_members={m for i in covered for m in self.operations[i].members}
        rules=tuple(sorted(rule for rule,member in self.rule_members.items() if member in covered_members))
        return RegionReplay(self.document,self.page,region,self.scale,inventory,ids,audit,diff,self.render_count,rules)

    def audit(self,accepted_members,*,reference):
        """Caller supplies semantic claims, never invents source inventory.

        Claims use glyph:N / paint:N or uniquely matched line:N aliases.
        The source digest and scope are included in the returned evidence.
        Opaque operations and incompletely claimed text shows stay unresolved.
        """
        supplied=tuple(accepted_members)
        accepted={self.rule_members.get(m,m) for m in supplied}
        active=self.inventory()
        covered=tuple(i for i in active if self.operations[i].members
                      and set(self.operations[i].members)<=accepted)
        replay=self._render(frozenset(covered))
        return self._audit_inventory(active,self._original,replay,supplied,reference,self.region)

    def refine_glyph_hints(self,glyphs):
        """Use source outline geometry only to improve scheduling.

        No recognition classifications participate; the complement still
        verifies all exclusions. Partial text operations retain old hints.
        """
        glyphs=tuple(glyphs)
        if any(g.page!=self.page or g.key.document!=self.document for g in glyphs):
            raise ValueError('exact PDF/page glyph hints required')
        boxes={f'glyph:{g.operation_id}':g.outline_box for g in glyphs if g.outline_box is not None}
        for i,op in enumerate(self.operations):
            if op.kind=='text' and op.members and all(m in boxes for m in op.members):
                x,y,r,b=_union_boxes([boxes[m] for m in op.members])
                self._hints[i]=(x-1,y-1,r+1,b+1)

    def audit_regions(self, requests, *, identify_unscoped=False):
        """Share page-level group replay across independently fenced regions.

        Every region's predicted complement is rendered independently first.
        If it paints, fallback to exact local bisection. Only after a zero
        complement may shared group alpha identify a unique source in a
        region. Final regional replay must equal original exactly.

        Opt in to independently isolate every operation painting outside the
        union of the regional fences. This includes operations also observed
        inside a region, even if they were fully accounted there. The exact
        masked replay consumes the same bounded rendering budget. Without it,
        unscoped_operation_candidates is only a list of unused stream IDs.
        """
        import fitz
        requests=tuple(requests)
        if (type(identify_unscoped) is not bool or not requests
                or len({r.id for r in requests})!=len(requests)):
            raise ValueError('nonempty unique regional requests required')
        for req in requests:
            a=tuple(req.accepted_members)
            if (not req.id or not req.reference.strip() or len(set(a))!=len(a)
                    or not {self.rule_members.get(m,m) for m in a}<=self._known_members):
                raise ValueError('invalid regional source claims')
        frame=self._clip
        frame_px=(frame*self._matrix).irect
        original=self._original
        slices=[]; clips=[]
        for req in requests:
            rect=fitz.Rect(req.region)
            if rect.is_empty or not frame.contains(rect):raise ValueError('region outside shared frame')
            px=(rect*self._matrix).irect
            # Pixel-aligned subregion of the already verified shared frame.
            x0,y0,x1,y1=px.x0-frame_px.x0,px.y0-frame_px.y0,px.x1-frame_px.x0,px.y1-frame_px.y0
            if not (0<=x0<x1<=original.shape[1] and 0<=y0<y1<=original.shape[0]):
                raise ValueError('regional pixel extent outside shared frame')
            slices.append((slice(y0,y1),slice(x0,x1)))
            clips.append(fitz.Rect(px.x0/self.scale,px.y0/self.scale,px.x1/self.scale,px.y1/self.scale)&frame)
        predicted=[set() for _ in requests]
        for op,box in enumerate(self._hints):
            for j,clip in enumerate(clips):
                if box is None or _overlap(box,tuple(clip)):predicted[j].add(op)
        def local(active,j):
            # All shared tests, including exclusions and verification, use
            # one canonical frame. Renderer results for a direct clipping
            # rectangle can differ even with a guard band (long strokes).
            # Slicing the canonical frame removes that ambiguity entirely.
            return self._render(frozenset(active))[slices[j]]
        # Independently validate exclusions before interpreting shared tests.
        fallback=set()
        for j,candidates in enumerate(predicted):
            if local(self._all-candidates,j)[:,:,1].any():fallback.add(j)
        # Greedy coloring of source operations by region incidence. A group
        # has at most one predicted source in every validated region.
        groups=[]; incidences={}
        for j,ops in enumerate(predicted):
            if j in fallback:continue
            for op in ops:incidences.setdefault(op,set()).add(j)
        for op,regions in sorted(incidences.items(),key=lambda v:(-len(v[1]),v[0])):
            for active,used in groups:
                if not (used&regions):
                    active.append(op);used.update(regions);break
            else:groups.append(([op],set(regions)))
        inventories=[[] for _ in requests]
        for active,used in groups:
            img=self._render(frozenset(active))
            for op in active:
                for j in incidences[op]:
                    if img[slices[j]][:,:,1].any():inventories[j].append(op)
        # A failed hint is not evidence of absence; recover using exact
        # local bisection across the full independent source inventory.
        for j in fallback:
            def visit(lo,hi):
                if lo==hi:return
                if not local(range(lo,hi),j)[:,:,1].any():return
                if hi-lo==1:inventories[j].append(lo);return
                mid=(lo+hi)//2;visit(lo,mid);visit(mid,hi)
            visit(0,len(self.operations))
        results=[]
        for j,req in enumerate(requests):
            active=tuple(sorted(inventories[j]));observed=original[slices[j]]
            if not np.array_equal(local(active,j),observed):
                raise UnsupportedReplay('shared regional inventory does not reproduce canonical frame')
            claimed={self.rule_members.get(m,m) for m in req.accepted_members}
            covered=tuple(i for i in active if self.operations[i].members
                          and set(self.operations[i].members)<=claimed)
            # If every source is covered, the independently checked full
            # regional replay is already the accepted replay.
            if covered==active:rendered=observed
            else:rendered=local(covered,j)
            results.append((req.id,self._audit_inventory(active,observed,rendered,
                req.accepted_members,req.reference,tuple(clips[j]))))
        occupied=np.zeros(original.shape[:2],dtype=bool)
        for sl in slices:occupied[sl]=True
        outside=~occupied
        used_ops={i for ops in inventories for i in ops}
        unscoped=tuple(op.id for i,op in enumerate(self.operations) if i not in used_ops)
        paint_pixels=int(np.count_nonzero(outside&(original[:,:,1]>0)))
        ink_pixels=int(np.count_nonzero(outside&(original[:,:,1]>original[:,:,0])))
        outside_replay=None
        if identify_unscoped:
            # Search the entire stream, not just operations absent inside the
            # fences. Alpha (rather than dark ink) retains white occluders.
            active=[]
            def visit_outside(lo,hi):
                if lo==hi:return
                if not np.any(outside & (self._render(frozenset(range(lo,hi)))[:,:,1]>0)):return
                if hi-lo==1:active.append(lo);return
                mid=(lo+hi)//2
                visit_outside(lo,mid);visit_outside(mid,hi)
            if outside.any():
                visit_outside(0,len(self.operations))
                if not np.array_equal(self._render(frozenset(active))[outside],original[outside]):
                    raise UnsupportedReplay('unscoped inventory does not reproduce canonical frame')
            outside_replay=UnscopedReplay(self.document,self.page,self.region,self.scale,
                tuple((sid,r.region) for sid,r in results),tuple(self.operations[i] for i in active),
                tuple(self.operations[i].id for i in active if i in used_ops),paint_pixels,ink_pixels)
        return BatchReplay(tuple(results),len(groups),tuple(requests[j].id for j in sorted(fallback)),self.render_count,
            paint_pixels,ink_pixels,unscoped,outside_replay)



def replay_event_rhythm_coverage(event,result,*,document,scope_reference):
    """Bridge a complete native replay to the existing negative-mark contract.

    A caller still establishes that the crop encloses the *entire* event mark
    neighborhood, including possible beam/flag/dot attachments, and that
    competing roles are resolved. Merely containing the event x is not enough.
    Unlike naked raster masks, the source digest, page, and positive event
    member inventory are checked here.
    """
    from .native_coverage import event_rhythm_coverage
    if (not scope_reference.strip() or result.document!=document or result.page!=event.page or not result.audit.eligible
            or result.differing_pixels or not result.region[0]<=event.x<=result.region[2]):
        raise ValueError('exact matching complete source replay required')
    members={m for op in result.inventory if op.id in result.accounted for m in op.members}
    ids=set(event.head_ids)
    if event.rest_id is not None:ids.add(event.rest_id)
    ids.update(event.rhythm.flag_sources);ids.update(event.rhythm.dot_sources)
    ids.update(i for h in event.heads for i in h.accidental_sources)
    paths=set(event.rhythm.primary_beams)|set(event.rhythm.secondary_beams)
    if (not {f'glyph:{i}' for i in ids}<=members
            or not {f'paint:{i}' for i in paths}<=members
            or (event.stem is not None and event.stem not in result.accounted_rules)):
        raise ValueError('event positive evidence is absent from the replay')
    provenance=(f'{scope_reference}; PDF {document} page {result.page} '
                f'region {result.region} scale {result.scale}')
    return event_rhythm_coverage(event,result.audit,scope_reference=provenance)
