"""Frozen, reviewed attachment anchors, distinct from symbol identity.

Offsets are in glyph em units, so a change of engraving scale does not
implicitly become a change of meaning. Staff-space scale gates prevent
unreviewed size regimes from inheriting calibration.
"""
from dataclasses import dataclass
from math import isfinite
from statistics import median
from .glyph_evidence import ReviewedGlyph, GlyphMatch
from .recognition_profile import EngravingScope
from .vector_notes import PlacedHead
from .vector_evidence import VectorStaff

FLAGS=frozenset(("flag.eighth","flag.sixteenth","flag.thirty_second"))
ACCIDENTALS=frozenset(("accidental.sharp","accidental.flat","accidental.natural",
                       "accidental.double_sharp","accidental.double_flat"))
DOT="dot.augmentation"


@dataclass(frozen=True)
class ReviewedAttachment:
    """Explicit visual review of a physical anchor, not a predicted match.

    For a flag, target is the stem tip; for accidentals, only the pitch
    ordinate is calibrated (horizontal spacing depends on surrounding ink).
    """
    glyph: ReviewedGlyph
    direction: str|None
    target: tuple[float,float]
    head_id: int
    stem_source: str|None
    reference: str

    def __post_init__(self):
        g=self.glyph
        if not self.reference.strip() or self.head_id<1 or self.head_id==g.occurrence.operation_id:
            raise ValueError("distinct reviewed head and review reference required")
        if not all(isfinite(x) for x in self.target):
            raise ValueError("finite reviewed target required")
        box=g.ink_box or g.occurrence.outline_box
        if box is None:raise ValueError("reviewed mark ink required")
        l,t,r,b=box;x,y=self.target;s=g.spacing
        if g.symbol in FLAGS:
            if self.direction not in ("up","down") or not self.stem_source:
                raise ValueError("reviewed flag stem and direction required")
            if not (l-.25*s<=x<=r+.25*s and t-.25*s<=y<=b+.25*s):
                raise ValueError("stem tip must touch the flag envelope")
            if (b-y if self.direction=="up" else y-t)<.6*s:
                raise ValueError("flag must extend toward the head")
        elif g.symbol in ACCIDENTALS:
            if self.direction is not None or self.stem_source is not None:
                raise ValueError("accidental anchor is a head pitch, not a stem")
            if not (r-.18*s<=x<=r+2.5*s and t-.15*s<=y<=b+.15*s):
                raise ValueError("accidental must be adjacent to reviewed head pitch")
        else:raise ValueError("unsupported attachment calibration family")

    @classmethod
    def from_head(cls,glyph: ReviewedGlyph,head: PlacedHead,staff: VectorStaff,*,reference: str):
        """Use an independently placed, explicitly reviewed head and stem."""
        g=glyph.occurrence;h=head.match;p=head.position
        if (not isinstance(h,GlyphMatch) or h.page!=g.page or h.occurrence.key.document!=g.key.document
                or h.status!="preferred" or h.preferred not in ("notehead.filled","notehead.open","notehead.whole")
                or p is None or h.box is None or abs(staff.spacing-glyph.spacing)>.05*staff.spacing):
            raise ValueError("reviewed head, staff and glyph must agree in document and scale")
        # Require the supplied staff to agree with the independently placed head.
        cy=staff.top+p.step*staff.spacing/2
        if abs((h.box[1]+h.box[3])/2-cy)>.25*staff.spacing:
            raise ValueError("head pitch inconsistent with supplied staff")
        if glyph.symbol in FLAGS:
            if h.preferred!="notehead.filled" or len(p.stems)!=1:
                raise ValueError("reviewed flag requires unique filled-head stem")
            e=p.stems[0];r=e.rule
            target=((r.x0+r.x1)/2,r.y0 if e.direction=="up" else r.y1)
            return cls(glyph,e.direction,target,h.operation_id,r.source,reference)
        return cls(glyph,None,(h.box[0],cy),h.operation_id,None,reference)

    @property
    def offset(self):
        g=self.glyph.occurrence;x,y=g.origin
        return ((self.target[0]-x)/g.em_width,(self.target[1]-y)/g.em_height)


@dataclass(frozen=True)
class AnchorFit:
    status: str
    x: float|None=None
    y: float|None=None
    references: tuple[tuple[int,int,int,str],...]=()


@dataclass(frozen=True,init=False)
class FrozenAttachmentProfile:
    """Immutable document-local reviewed anchors; no self-training.

    Two agreeing source occurrences are required in each scale and direction.
    Inconsistent observations abstain; untrained regimes retain generic rules.
    """
    examples: tuple[ReviewedAttachment,...]
    scope: EngravingScope
    document: str
    training_through: int
    scale_tolerance: float
    consensus_tolerance: float

    def __init__(self,scope,examples,*,scale_tolerance=.08,consensus_tolerance=.12):
        es=tuple(examples)
        docs={e.glyph.occurrence.key.document for e in es}
        ids={(e.glyph.occurrence.page,e.glyph.occurrence.operation_id) for e in es}
        targets={(e.glyph.occurrence.page, "stem" if e.stem_source else "head",
                  e.stem_source if e.stem_source else e.head_id) for e in es}
        if (not es or len(docs)!=1 or len(ids)!=len(es) or len(targets)!=len(es)
                or not 0<scale_tolerance<=.15 or not 0<consensus_tolerance<=.20):
            raise ValueError("distinct reviews in one scope and bounded tolerances required")
        object.__setattr__(self,"examples",es)
        object.__setattr__(self,"scope",scope)
        object.__setattr__(self,"document",docs.pop())
        object.__setattr__(self,"training_through",max(e.glyph.occurrence.page for e in es))
        object.__setattr__(self,"scale_tolerance",scale_tolerance)
        object.__setattr__(self,"consensus_tolerance",consensus_tolerance)

    def validate(self,document,page,scope):
        if document!=self.document or page<=self.training_through or scope!=self.scope:
            raise ValueError("attachment target must follow training in same scope and PDF")

    def fit(self,match: GlyphMatch,spacing: float,direction: str|None,*,scope):
        g=match.occurrence;self.validate(g.key.document,g.page,scope)
        if not isfinite(spacing) or spacing<=0:raise ValueError("positive staff spacing required")
        es=[]
        for e in self.examples:
            a=e.glyph.occurrence;s=e.glyph.spacing
            if (a.key!=g.key or e.glyph.symbol!=match.preferred or e.direction!=direction):continue
            if max(abs(g.em_width/spacing/(a.em_width/s)-1),
                   abs(g.em_height/spacing/(a.em_height/s)-1))<=self.scale_tolerance:
                es.append(e)
        if len(es)<2:return AnchorFit("untrained")
        refs=tuple(sorted((e.glyph.occurrence.page,e.glyph.occurrence.operation_id,e.head_id,e.reference) for e in es))
        xs=[e.offset[0]*g.em_width/spacing for e in es]
        ys=[e.offset[1]*g.em_height/spacing for e in es]
        if ((direction is not None and max(xs)-min(xs)>self.consensus_tolerance)
                or max(ys)-min(ys)>self.consensus_tolerance):
            return AnchorFit("conflicting",references=refs)
        return AnchorFit("calibrated",
                         g.origin[0]+median(xs)*spacing if direction is not None else None,
                         g.origin[1]+median(ys)*spacing,refs)
