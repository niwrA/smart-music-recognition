"""Embedded PDF glyph identity evidence, scoped to a single PDF byte stream.

An encoded character/CID is not inherently a musical symbol. Font object,
exact document identity, CID, position and display scale remain distinct from
Unicode hints and reviewed semantic labels. No external fonts are fetched.
"""
from dataclasses import dataclass, field
from hashlib import sha256
from math import isfinite
from typing import Iterable
from .recognition_profile import EngravingScope
from .symbol_dictionary import definition

@dataclass(frozen=True)
class GlyphKey:
    document: str  # SHA-256 of exact local PDF
    font_object: int  # indirect font resource, not its display name
    cid: int

    def __post_init__(self):
        if len(self.document)!=64 or any(c not in "0123456789abcdef" for c in self.document):
            raise ValueError("exact PDF digest required")
        if self.font_object<1 or self.cid<0:raise ValueError("invalid font resource or character")

@dataclass(frozen=True)
class GlyphOutline:
    program_digest: str
    glyph_index: int
    em_box: tuple[float,float,float,float]  # y down relative to baseline

    def __post_init__(self):
        if len(self.program_digest)!=64 or self.glyph_index<=0:
            raise ValueError("valid program provenance and nonzero glyph index required")
        x,y,a,b=self.em_box
        if not all(isfinite(q) for q in self.em_box) or x>=a or y>=b:
            raise ValueError("nonempty outline bounds required")


@dataclass(frozen=True)
class GlyphOccurrence:
    page: int
    operation_id: int  # glyph ordinal, separate namespace from paint paths
    key: GlyphKey
    font_name: str
    unicode_hint: str|None
    origin: tuple[float,float]  # baseline in top-left PDF media-box coordinates
    em_width: float
    em_height: float
    outline: GlyphOutline|None=None

    def __post_init__(self):
        if self.page<1 or self.operation_id<1:raise ValueError("invalid occurrence")
        if not all(isfinite(x) for x in (*self.origin,self.em_width,self.em_height)) or min(self.em_width,self.em_height)<=0:
            raise ValueError("positive upright glyph transform required")


    @property
    def outline_box(self):
        if self.outline is None:return None
        l,t,r,b=self.outline.em_box;x,y=self.origin
        return (x+l*self.em_width,y+t*self.em_height,
                x+r*self.em_width,y+b*self.em_height)


def read_glyph_pages(path,*,page_numbers:Iterable[int]|None=None,outline_geometry=False):
    """Yield supported dark, upright, fill-only embedded glyph occurrences.

    Uses PDFMiner's text device, including its text positioning/TJ logic,
    with document-local indirect font resource identity. The optional
    vector extra supplies PDFMiner. Text metrics are not ink bounds.
    Clipping, transparency, occlusion, vertical/rotated/sheared glyphs and
    nonembedded, Type3 or direct font resources are not resolved.
    """
    from pdfminer.pdfdevice import PDFTextDevice
    from pdfminer.pdfinterp import PDFResourceManager,PDFPageInterpreter
    from pdfminer.pdfpage import PDFPage
    from pdfminer.pdftypes import resolve1,dict_value,list_value,PDFStream
    from pdfminer.psparser import literal_name
    from pdfminer.pdffont import PDFUnicodeNotDefined
    from pdfminer.utils import apply_matrix_pt,apply_matrix_rect

    if outline_geometry:
        from fontTools.ttLib import TTFont
        from fontTools.pens.boundsPen import BoundsPen
        from io import BytesIO

    selected=None if page_numbers is None else set(page_numbers)
    if selected is not None and any(not isinstance(p,int) or p<1 for p in selected):
        raise ValueError("page numbers are positive integers")
    digest=sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):digest.update(chunk)
        document=digest.hexdigest()
        f.seek(0)
        class Manager(PDFResourceManager):
            def __init__(self):
                super().__init__()
                self.identities={}
                self.programs={}
                self.outlines={}
            def outline(self,objid,cid):
                if not outline_geometry:return None
                key=(objid,cid)
                if key in self.outlines:return self.outlines[key]
                result=None
                data=self.programs.get(objid)
                if data is not None:
                    digest,font,order,glyphset,units=data
                    # Only explicit Identity CIDToGIDMap is admitted.
                    if 0<cid<len(order):
                        try:
                            pen=BoundsPen(glyphset)
                            glyphset[order[cid]].draw(pen)
                            if pen.bounds:
                                x,y,a,b=pen.bounds
                                result=GlyphOutline(digest,cid,(x/units,-b/units,a/units,-y/units))
                        except (ValueError,TypeError,KeyError,IndexError,NotImplementedError):
                            pass
                self.outlines[key]=result
                return result
            def get_font(self,objid,spec):
                font=super().get_font(objid,spec)
                if not isinstance(objid,int) or objid<1:return font
                try:
                    subtype=literal_name(spec.get("Subtype"))
                    if subtype=="Type0":
                        ds=list_value(spec["DescendantFonts"])
                        if len(ds)!=1:return font
                        inner=dict_value(ds[0])
                        if literal_name(inner.get("Subtype")) not in ("CIDFontType0","CIDFontType2"):return font
                    elif subtype in ("Type1","MMType1","TrueType"):inner=spec
                    else:return font
                    descriptor=dict_value(inner.get("FontDescriptor",{}))
                    embedded=any(isinstance(resolve1(descriptor.get(k)),PDFStream) for k in ("FontFile","FontFile2","FontFile3"))
                    if embedded:
                        self.identities[id(font)]=objid
                        if outline_geometry and objid not in self.programs:
                            self.programs[objid]=None
                            if (subtype=="Type0" and literal_name(inner.get("Subtype"))=="CIDFontType2"
                                    and literal_name(resolve1(inner.get("CIDToGIDMap")))=="Identity"):
                                stream=resolve1(descriptor.get("FontFile2"))
                                if isinstance(stream,PDFStream):
                                    try:
                                        raw=stream.get_data();tt=TTFont(BytesIO(raw))
                                        if "glyf" in tt and "head" in tt:
                                            order=tt.getGlyphOrder()
                                            self.programs[objid]=(sha256(raw).hexdigest(),tt,order,tt.getGlyphSet(),tt["head"].unitsPerEm)
                                    except Exception:
                                        # Unsupported/malformed embedded font program:
                                        # keep identity, abstain on outline geometry.
                                        pass
                except (TypeError,ValueError,KeyError):
                    pass
                return font
        class Device(PDFTextDevice):
            def begin_page(self,p,ctm):
                a,b,c,d=apply_matrix_rect(ctm,p.mediabox)
                self.height=abs(d-b);self.ordinal=0;self.glyphs=[]
            def render_string(self,textstate,seq,ncs,graphicstate):
                self.fill_only=textstate.render==0
                super().render_string(textstate,seq,ncs,graphicstate)
            def render_char(self,matrix,font,fontsize,scaling,rise,cid,ncs,graphicstate):
                self.ordinal+=1
                advance=font.char_width(cid)*fontsize*scaling
                objid=manager.identities.get(id(font))
                color=graphicstate.ncolor
                dark=(color<.5 if isinstance(color,(int,float)) else
                      isinstance(color,(tuple,list)) and len(color) in (1,3) and max(color)<.5)
                a,b,c,d,_,_=matrix
                if (objid is None or not self.fill_only or not dark or font.is_vertical()
                        or fontsize<=0 or scaling<=0 or a<=0 or d<=0
                        or abs(b)>1e-5*max(a,d) or abs(c)>1e-5*max(a,d)):
                    return advance
                x,y=apply_matrix_pt(matrix,(0,rise))
                try:hint=font.to_unichr(cid)
                except PDFUnicodeNotDefined:hint=None
                name=str(font.fontname)
                try:self.glyphs.append(GlyphOccurrence(self.number,self.ordinal,
                    GlyphKey(document,objid,cid),name,hint,(x,self.height-y),
                    a*fontsize*scaling,d*fontsize,manager.outline(objid,cid)))
                except ValueError:pass
                return advance
        manager=Manager();device=Device(manager);interpreter=PDFPageInterpreter(manager,device)
        try:
            for i,p in enumerate(PDFPage.get_pages(f),1):
                if selected is not None and i not in selected:continue
                device.number=i;interpreter.process_page(p)
                yield i,tuple(device.glyphs)
        finally:device.close()


@dataclass(frozen=True)
class ReviewedGlyph:
    symbol: str
    occurrence: GlyphOccurrence
    spacing: float
    review_reference: str
    # Explicit reviewed ink envelope in PDF points, not font metric bounds.
    ink_box: tuple[float,float,float,float]|None=None

    def __post_init__(self):
        definition(self.symbol)
        if not isfinite(self.spacing) or self.spacing<=0 or not self.review_reference.strip():
            raise ValueError("reviewed glyph and measured staff spacing required")
        if self.ink_box is not None:
            x,y,a,b=self.ink_box
            if not all(isfinite(v) for v in self.ink_box) or x>=a or y>=b:
                raise ValueError("valid reviewed ink bounds required")

    def normalized_box(self):
        if self.ink_box is None:return None
        g=self.occurrence;x,y=g.origin
        l,t,r,b=self.ink_box
        return ((l-x)/g.em_width,(t-y)/g.em_height,(r-x)/g.em_width,(b-y)/g.em_height)


@dataclass(frozen=True)
class GlyphMatch:
    occurrence: GlyphOccurrence
    status: str
    preferred: str|None
    # (symbol, dimensionless scale residual, source page, source glyph ordinal)
    alternatives: tuple[tuple[str,float,int,int],...]
    box: tuple[float,float,float,float]|None

    @property
    def page(self):return self.occurrence.page
    @property
    def operation_id(self):return self.occurrence.operation_id


@dataclass(frozen=True,init=False)
class FrozenGlyphProfile:
    scope: EngravingScope
    examples: tuple[ReviewedGlyph,...]
    document: str
    training_through: int
    scale_tolerance: float
    _bank: dict=field(repr=False,compare=False)

    def __init__(self,scope,examples,*,scale_tolerance=.08):
        from types import MappingProxyType
        es=tuple(examples)
        if not es or not isfinite(scale_tolerance) or not 0<scale_tolerance<=.25:
            raise ValueError("reviewed examples and bounded scale tolerance required")
        keys={(e.occurrence.page,e.occurrence.operation_id) for e in es}
        docs={e.occurrence.key.document for e in es}
        if len(keys)!=len(es) or len(docs)!=1:raise ValueError("distinct reviewed occurrences from one PDF required")
        bank={}
        for e in es:bank.setdefault(e.occurrence.key,[]).append(e)
        for k,v in bank.items():bank[k]=tuple(v)
        object.__setattr__(self,"scope",scope);object.__setattr__(self,"examples",es)
        object.__setattr__(self,"document",docs.pop())
        object.__setattr__(self,"training_through",max(e.occurrence.page for e in es))
        object.__setattr__(self,"scale_tolerance",scale_tolerance)
        object.__setattr__(self,"_bank",MappingProxyType(bank))

    def match(self,occurrence,spacing,*,scope):
        if scope!=self.scope or occurrence.key.document!=self.document or occurrence.page<=self.training_through:
            raise ValueError("target must follow training in same scope and exact PDF")
        return self._match_identity(occurrence,spacing)

    def match_partition(self,occurrence,spacing,*,scope,heldout_occurrences):
        """Apply reviewed identities to an explicitly disjoint occurrence partition.

        This permits a same-page application after a human has reviewed a
        symbol that first appears late in a document. It is not a later-page
        holdout, and callers must report the partition separately.
        """
        heldout=tuple(heldout_occurrences)
        training={(e.occurrence.page,e.occurrence.operation_id) for e in self.examples}
        if (scope!=self.scope or occurrence.key.document!=self.document
                or not heldout
                or any(not isinstance(k,tuple) or len(k)!=2 or any(type(i) is not int or i<1 for i in k) for k in heldout)
                or len(set(heldout))!=len(heldout) or training.intersection(heldout)
                or (occurrence.page,occurrence.operation_id) not in heldout):
            raise ValueError("explicit disjoint same-document occurrence partition required")
        return self._match_identity(occurrence,spacing)

    def _match_identity(self,occurrence,spacing):
        if not isfinite(spacing) or spacing<=0:raise ValueError("positive staff spacing required")
        candidates=[]
        for e in self._bank.get(occurrence.key,()):
            a=e.occurrence
            d=max(abs(occurrence.em_width/spacing/(a.em_width/e.spacing)-1),
                  abs(occurrence.em_height/spacing/(a.em_height/e.spacing)-1))
            if d<=self.scale_tolerance:candidates.append((e,d))
        candidates.sort(key=lambda ed:(ed[1],ed[0].symbol,ed[0].occurrence.page,ed[0].occurrence.operation_id))
        alternatives=tuple((e.symbol,d,e.occurrence.page,e.occurrence.operation_id) for e,d in candidates)
        labels={e.symbol for e,d in candidates}
        if len(labels)!=1:
            return GlyphMatch(occurrence,"ambiguous" if labels else "unresolved",None,alternatives,None)
        # Exact identity can support a label even without calibrated ink bounds.
        # Conflicting independently reviewed boxes abstain on position only.
        boxes=[e.normalized_box() for e,d in candidates if e.ink_box is not None]
        box=None
        # A reviewed identity with the exact same embedded outline may
        # supply true Bézier bounds without a manually measured box.
        outline=occurrence.outline
        if outline is not None and any(e.occurrence.outline==outline for e,d in candidates):
            boxes.append(outline.em_box)
        if boxes and all(max(abs(a-b) for a,b in zip(z,boxes[0]))<=.025 for z in boxes):
            l,t,r,b=boxes[0];x,y=occurrence.origin
            box=(x+l*occurrence.em_width,y+t*occurrence.em_height,
                 x+r*occurrence.em_width,y+b*occurrence.em_height)
        return GlyphMatch(occurrence,"preferred",next(iter(labels)),alternatives,box)
