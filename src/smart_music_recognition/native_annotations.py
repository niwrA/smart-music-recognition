"""Conservative source-level annotation candidates.

These rules identify evidence that should not be mistaken for note ink.
Text font roles, private-use slash keys and annotation lanes are supplied
independently; a syntactically valid label does not prove harmonic function.
"""
from dataclasses import dataclass
from math import isfinite
import re
from .glyph_evidence import GlyphKey
from .vector_shapes import PaintedPath

@dataclass(frozen=True)
class HairpinCandidate:
    page: int
    operation_id: int
    direction: str
    box: tuple[float,float,float,float]


def _inside(box,region):
    return region[0]<=box[0]<=box[2]<=region[2] and region[1]<=box[1]<=box[3]<=region[3]


def filled_hairpin(path:PaintedPath,*,spacing,region):
    """Recognize a narrow, symmetric, single filled chevron.

    Reject small accents, thick wedges, curved paths, compound contours and
    open-ended strokes. Direction follows the physical open end.
    """
    if not isfinite(spacing) or spacing<=0:raise ValueError('positive spacing required')
    if not _inside(path.box,region):return None
    commands=list(path.commands)
    if commands[-1][0]=='h':commands.pop()
    if len(commands)>1 and commands[-1][1]==commands[0][1]:commands.pop()
    if len(commands)!=7 or [op for op,_ in commands]!=['m']+['l']*6:return None
    points=[p[0] for _,p in commands]
    l,t,r,b=path.box;w=r-l;h=b-t
    if not (3*spacing<=w<=30*spacing and .5*spacing<=h<=3*spacing and w>=3.5*h):return None
    tol=.06*spacing
    for side in (-1,1):
        ps=[(side*x,y) for x,y in points]
        # Normalize to open end at the left, apex at the right. Try all
        # cyclic start positions and traversal directions.
        for ring in (ps,list(reversed(ps))):
            for i in range(7):
                tip,ot,it,inner,ib,ob,tip2=ring[i:]+ring[:i]
                a,top=ot; z,bottom=ob
                if (abs(a-z)>tol or abs(a-it[0])>tol or abs(z-ib[0])>tol or
                        abs(tip[0]-tip2[0])>tol or not top<it[1]<inner[1]<ib[1]<bottom):
                    continue
                th=(it[1]-top, bottom-ib[1], tip2[1]-tip[1])
                if not all(.06*spacing<=v<=.35*spacing for v in th):continue
                if max(th)-min(th)>.10*spacing:continue
                mid=(top+bottom)/2
                if max(abs(inner[1]-mid),abs((tip[1]+tip2[1])/2-mid))>tol:continue
                if not a+.7*w<=inner[0]<tip[0] or tip[0]-inner[0]>.25*w:continue
                return HairpinCandidate(path.page,path.operation_id,
                          'diminuendo' if side==1 else 'crescendo',path.box)
    return None

@dataclass(frozen=True)
class ChordLabelCandidate:
    page: int
    document: str
    glyph_ids: tuple[int,...]
    label: str
    box: tuple[float,float,float,float]

# Deliberately bounded: ordinary letter roots, accidental, a common quality,
# optional extension and slash bass. No inference of chord function or pitch.
_CHORD=re.compile(r'[A-G][#♯b♭]?(?:(?:maj|min|dim|aug|sus[24]?|m|M|ø|°|\+|-))?(?:6|7|9|11|13)?(?:/[A-G][#♯b♭]?)?\Z')


def chord_label_candidates(glyphs,*,document,page,region,text_font_objects,slash_keys=()):
    """Read contiguous text in an explicitly fenced annotation lane.

    Only document-local text font objects and independently identified
    slash glyph keys are admitted. An unrecognized intervening glyph blocks
    the label, rather than disappearing from the string.
    """
    glyphs=tuple(glyphs);font_ids=set(text_font_objects);slashes=set(slash_keys)
    if any(g.key.document!=document or g.page!=page for g in glyphs):
        raise ValueError('one exact source document and page required')
    if any(not isinstance(k,GlyphKey) or k.document!=document for k in slashes):
        raise ValueError('slash identity must belong to this document')
    def touches(g):
        b=g.outline_box
        if b is None:return region[0]<=g.origin[0]<=region[2] and region[1]<=g.origin[1]<=region[3]
        return b[0]<region[2] and b[2]>region[0] and b[1]<region[3] and b[3]>region[1]
    scoped=[g for g in glyphs if touches(g)]
    scoped.sort(key=lambda g:(g.origin[1],g.origin[0]))
    rows=[]
    for g in scoped:
        potential=[row for row in rows if abs(g.origin[1]-row[0].origin[1])<=.08*min(g.em_height,row[0].em_height)]
        if len(potential)==1:potential[0].append(g)
        elif not potential:rows.append([g])
        else:return ()  # ambiguous baselines
    out=[]
    for row in rows:
        if any(g.outline_box is None or not _inside(g.outline_box,region) for g in row):continue
        row.sort(key=lambda g:g.origin[0]);groups=[]
        for g in row:
            if not groups or g.outline_box[0]-groups[-1][-1].outline_box[2]>.40*min(g.em_height,groups[-1][-1].em_height):
                groups.append([g])
            else:groups[-1].append(g)
        for group in groups:
            chars=[]
            for g in group:
                if g.key in slashes:chars.append('/')
                elif g.key.font_object in font_ids and g.unicode_hint is not None and len(g.unicode_hint)==1:chars.append(g.unicode_hint)
                else:break
            else:
                label=''.join(chars)
                # Isolated root letters are indistinguishable from rehearsal
                # labels here; require more explicit chord syntax.
                if len(label)>1 and _CHORD.fullmatch(label):
                    boxes=[g.outline_box for g in group]
                    out.append(ChordLabelCandidate(page,document,tuple(g.operation_id for g in group),label,
                        (min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))))
    return tuple(out)
