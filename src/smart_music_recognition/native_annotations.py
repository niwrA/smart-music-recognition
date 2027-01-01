"""Conservative source-level annotation candidates.

These rules identify evidence that should not be mistaken for note ink.
Text font roles, private-use slash keys and annotation lanes are supplied
independently; a syntactically valid label does not prove harmonic function.
"""
from dataclasses import dataclass
from math import isfinite
import re
from .glyph_evidence import GlyphKey, GlyphMatch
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
    open-ended strokes. Long wedges still require the same closed, symmetric
    seven-vertex geometry within one fenced lane. Direction follows the physical open end.
    """
    if not isfinite(spacing) or spacing<=0:raise ValueError('positive spacing required')
    if not _inside(path.box,region):return None
    commands=list(path.commands)
    if commands[-1][0]=='h':commands.pop()
    if len(commands)>1 and commands[-1][1]==commands[0][1]:commands.pop()
    if len(commands)!=7 or [op for op,_ in commands]!=['m']+['l']*6:return None
    points=[p[0] for _,p in commands]
    l,t,r,b=path.box;w=r-l;h=b-t
    if not (3*spacing<=w<=56*spacing and .5*spacing<=h<=3*spacing and w>=3.5*h):return None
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

@dataclass(frozen=True)
class DynamicLabelCandidate:
    page: int
    document: str
    glyph_ids: tuple[int,...]
    label: str
    box: tuple[float,float,float,float]

@dataclass(frozen=True)
class PerformanceLabelCandidate:
    page: int
    document: str
    glyph_ids: tuple[int,...]
    label: str
    box: tuple[float,float,float,float]

# Deliberately bounded: ordinary letter roots, accidental, a common quality,
# optional extension and slash bass. No inference of chord function or pitch.
_MOD=r'(?:[#♯b♭](?:5|9|11|13)|(?:add|omit|no)(?:2|3|4|5|6|7|9|11|13))'
_CHORD=re.compile(r'[A-G][#♯b♭]?(?:maj|min|dim|aug|sus[24]?|m|M|ø|°|\+|-)?(?:6|7|9|11|13)?'
                  +r'(?:'+_MOD+r'|\('+_MOD+r'(?:,'+_MOD+r')*\))*'
                  +r'(?:/[A-G][#♯b♭]?)?\Z')
_DYNAMIC=re.compile(r'(?:p{1,4}|f{1,4}|mp|mf|sf|sfz|sfp|fp|rfz)\Z')


def chord_label_candidates(glyphs,*,document,page,region,text_font_objects,slash_keys=(),accidental_keys=None):
    return _label_candidates(glyphs,document=document,page=page,region=region,
        text_font_objects=text_font_objects,slash_keys=slash_keys,pattern=_CHORD,minimum=2,candidate_type=ChordLabelCandidate,accidental_keys=accidental_keys)


def dynamic_label_candidates(glyphs,*,document,page,region,text_font_objects):
    """Common ordinary-text dynamic indications in a fenced lane."""
    return _label_candidates(glyphs,document=document,page=page,region=region,
        text_font_objects=text_font_objects,slash_keys=(),pattern=_DYNAMIC,minimum=1,candidate_type=DynamicLabelCandidate)


def performance_label_candidates(glyphs,*,document,page,region,text_font_objects):
    """Explicit conventional player indications, not arbitrary prose or lyrics.

    The caller must fence a positively identified annotation lane separately.
    Retain the exact source spelling; no assignment or playback is inferred.
    """
    return _label_candidates(glyphs,document=document,page=page,region=region,
        text_font_objects=text_font_objects,slash_keys=(),pattern=re.compile(r'(?:solo|soli|tutti|unis[.])\Z',re.I),
        minimum=4,candidate_type=PerformanceLabelCandidate)


def embedded_dynamic_candidates(matches,*,document,page,region,spacing):
    """Recognize positively reviewed individual engraved dynamic glyphs.

    A preferred semantic identity and its actual outline are necessary;
    Unicode hints, nearby notes and font names cannot establish a dynamic.
    No onset, staff assignment, velocity, or playback value is inferred.
    """
    matches=tuple(matches)
    if (not isfinite(spacing) or spacing<=0
            or any(not isinstance(m,GlyphMatch) or m.page!=page
                   or m.occurrence.key.document!=document for m in matches)
            or len({m.operation_id for m in matches})!=len(matches)):
        raise ValueError('distinct same-page dynamic matches and positive spacing required')
    out=[]
    for m in matches:
        if m.status!='preferred' or not m.preferred or not m.preferred.startswith('dynamic.'):continue
        label=m.preferred.removeprefix('dynamic.')
        if not _DYNAMIC.fullmatch(label) or m.box is None or not _inside(m.box,region):continue
        l,t,r,b=m.box
        if not (.25*spacing<=r-l<=8*spacing and .4*spacing<=b-t<=4*spacing):continue
        out.append(DynamicLabelCandidate(page,document,(m.operation_id,),label,m.box))
    return tuple(out)


def _label_candidates(glyphs,*,document,page,region,text_font_objects,slash_keys,pattern,minimum,candidate_type,accidental_keys=None):
    """Read contiguous text in an explicitly fenced annotation lane.

    Only document-local text font objects and independently identified
    slash glyph keys are admitted. An unrecognized intervening glyph blocks
    the label, rather than disappearing from the string.
    """
    glyphs=tuple(glyphs);font_ids=set(text_font_objects);slashes=set(slash_keys);accidentals=dict(accidental_keys or {})
    if any(g.key.document!=document or g.page!=page for g in glyphs):
        raise ValueError('one exact source document and page required')
    if any(not isinstance(k,GlyphKey) or k.document!=document for k in slashes):
        raise ValueError('slash identity must belong to this document')
    if (any(not isinstance(k,GlyphKey) or k.document!=document or v not in ('♭','♯')
            for k,v in accidentals.items()) or set(accidentals)&slashes
            or any(k.font_object in font_ids for k in accidentals)):
        raise ValueError('distinct reviewed chord-accidental identities required')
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
                elif g.key in accidentals:chars.append(accidentals[g.key])
                elif g.key.font_object in font_ids and g.unicode_hint is not None and len(g.unicode_hint)==1:chars.append(g.unicode_hint)
                else:break
            else:
                label=''.join(chars)
                # Isolated root letters are indistinguishable from rehearsal
                # labels here; require more explicit chord syntax.
                if len(label)>=minimum and pattern.fullmatch(label):
                    boxes=[g.outline_box for g in group]
                    out.append(candidate_type(page,document,tuple(g.operation_id for g in group),label,
                        (min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))))
    return tuple(out)


def discover_text_font_objects(glyphs,*,document,min_glyphs=12):
    """Candidate ordinary-text font roles from diverse decoded characters.

    This is a document/page-local role proposal, not a Unicode-to-music
    identity conversion. PUA-dominated musical fonts are excluded.
    """
    from collections import defaultdict
    roles=defaultdict(list)
    for g in glyphs:
        if g.key.document!=document:raise ValueError('mixed source documents')
        roles[g.key.font_object].append(g.unicode_hint)
    def common(c):
        return c is not None and len(c)==1 and (c.isascii() and (c.isalnum() or c in ' .,;:/-+()!?') or c in '♯♭°ø')
    return tuple(sorted(f for f,chars in roles.items() if len(chars)>=min_glyphs
        and sum(common(c) for c in chars)>=.9*len(chars)
        and len({c.casefold() for c in chars if common(c) and c.isalpha()})>=4))


def slash_outline(points):
    """One thin ascending parallelogram, in font y-up coordinates."""
    from math import hypot
    ps=tuple(points)
    if len(ps)!=4:return False
    w=max(x for x,y in ps)-min(x for x,y in ps)
    h=max(y for x,y in ps)-min(y for x,y in ps)
    if h<=0 or not .15<=w/h<=.75:return False
    edges=[(ps[(i+1)%4][0]-p[0],ps[(i+1)%4][1]-p[1]) for i,p in enumerate(ps)]
    lens=[hypot(*p) for p in edges]
    i=max(range(4),key=lambda j:lens[j]);j=(i+2)%4
    if not lens[i] or abs(lens[i]-lens[j])>.10*lens[i]:return False
    dx,dy=edges[i]
    if dx*dy<=0 or abs(dy)<1.5*abs(dx):return False
    if max(lens[(i+1)%4],lens[(i+3)%4])>.25*lens[i]:return False
    return all(hypot(edges[k][0]+edges[(k+2)%4][0],edges[k][1]+edges[(k+2)%4][1])<=.08*lens[i] for k in range(2))


def discover_slash_keys(path,glyphs):
    """Check exact embedded TrueType glyph geometry, never infer from PUA.

    A slash-shaped glyph is only a candidate in a valid chord label.
    """
    from pypdf import PdfReader
    from fontTools.ttLib import TTFont
    from fontTools.pens.recordingPen import RecordingPen
    from hashlib import sha256
    from io import BytesIO
    with open(path,'rb') as f:data=f.read()
    doc=sha256(data).hexdigest();r=PdfReader(BytesIO(data))
    fonts={};seen=set();out=[]
    for g in glyphs:
        if g.key.document!=doc:raise ValueError('source digest differs')
        if g.key in seen or g.outline is None:continue
        seen.add(g.key)
        if g.unicode_hint=='/' or (g.unicode_hint and len(g.unicode_hint)==1 and (0xe000<=ord(g.unicode_hint)<=0xf8ff or 0xf0000<=ord(g.unicode_hint)<=0xffffd or 0x100000<=ord(g.unicode_hint)<=0x10fffd)):
            l,t,u,b=g.outline.em_box
            if not .15<=(u-l)/(b-t)<=.75:continue
            k=g.key.font_object
            if k not in fonts:
                try:
                    fo=r.get_object(k);de=fo['/DescendantFonts'][0].get_object()['/FontDescriptor']
                    raw=de['/FontFile2'].get_data();fonts[k]=(sha256(raw).hexdigest(),TTFont(BytesIO(raw)))
                except (KeyError,IndexError,TypeError,ValueError):fonts[k]=None
            entry=fonts[k]
            if entry is None or entry[0]!=g.outline.program_digest:continue
            font=entry[1];pen=RecordingPen()
            try:font.getGlyphSet()[font.getGlyphOrder()[g.outline.glyph_index]].draw(pen)
            except (KeyError,IndexError,TypeError,ValueError):continue
            v=pen.value
            if len(v)==5 and [op for op,_ in v]==['moveTo','lineTo','lineTo','lineTo','closePath'] and slash_outline([p[0] for _,p in v[:4]]):
                out.append(g.key)
    return tuple(out)


@dataclass(frozen=True)
class StrokeHairpinCandidate:
    sources: tuple[str,str]
    direction: str
    box: tuple[float,float,float,float]


def stroked_hairpins(strokes,*,spacing,region):
    """Two thin low-angle strokes with a joint apex and symmetric aperture.

    Only diagonal rules wholly inside a lane participate. A rule with
    competing partners does not produce a preferred candidate.
    """
    s=spacing
    if not isfinite(s) or s<=0:raise ValueError('positive spacing required')
    # Rule bounds omit diagonal orientation. Accept only callers providing
    # actual directed endpoints; use a separate helper below for them.
    pairs=[]
    for source,points,thickness in strokes:
        if len(points)!=2 or not .03*s<=thickness<=.35*s:continue
        a,b=sorted(points)
        box=(a[0],min(a[1],b[1]),b[0],max(a[1],b[1]))
        if not _inside(box,region) or not 3*s<=b[0]-a[0]<=30*s or not .2*s<=abs(b[1]-a[1])<=1.5*s:continue
        pairs.append((source,a,b,thickness))
    out=[]
    for i,(src,a,b,t) in enumerate(pairs):
        for other,c,d,u in pairs[i+1:]:
            if src==other or max(abs(a[0]-c[0]),abs(b[0]-d[0]),abs(t-u))>.20*s:continue
            for side,(tip1,tip2,open1,open2) in enumerate(((a,c,b,d),(b,d,a,c))):
                aperture=abs(open1[1]-open2[1]);axis=(open1[1]+open2[1])/2
                if (abs(tip1[1]-tip2[1])>.20*s or not .5*s<=aperture<=3*s
                        or abs((tip1[1]+tip2[1])/2-axis)>.16*s
                        or (b[0]-a[0])<3.5*aperture):continue
                ps=(a,b,c,d)
                out.append(StrokeHairpinCandidate(tuple(sorted((src,other))),'crescendo' if side==0 else 'diminuendo',
                              (min(x for x,y in ps),min(y for x,y in ps),max(x for x,y in ps),max(y for x,y in ps))))
    return tuple(c for c in out if all(sum(k in d.sources for d in out)==1 for k in c.sources))
