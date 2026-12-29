"""Experimental vector staff and barline evidence; no musical interpretation.

Coordinates are PDF points in a top-left origin. Thin filled rectangles and
axis-aligned stroked lines are kept as source-indexed rules, not raster pixels.
The caller identifies a grand-staff pair; a vertical rule proves geometry,
not instrument identity, repeat semantics, or a measure's musical contents.
"""
from dataclasses import dataclass
from math import isfinite
from statistics import median


@dataclass(frozen=True)
class Rule:
    x0: float
    y0: float
    x1: float
    y1: float
    source: str
    thickness: float

    def __post_init__(self):
        if not all(isfinite(x) for x in (self.x0,self.y0,self.x1,self.y1,self.thickness)):
            raise ValueError("nonfinite rule")
        if self.x1 < self.x0 or self.y1 < self.y0 or self.thickness < 0:
            raise ValueError("invalid rule bounds")


@dataclass(frozen=True)
class VectorStaff:
    left: float
    right: float
    lines: tuple[Rule, ...]
    spacing: float

    @property
    def top(self):
        return (self.lines[0].y0+self.lines[0].y1)/2

    @property
    def bottom(self):
        return (self.lines[-1].y0+self.lines[-1].y1)/2


@dataclass(frozen=True)
class BarBoundary:
    x: float
    rules: tuple[Rule, ...]
    role: str  # left-edge, right-edge, internal


def page_rules(page):
    """Adapt an authorized pdfplumber Page. Keep dark filled rects and lines.

    This is deliberately not a PDF parser or a general path decomposition.
    No font/glyph classification, raster extraction or source fetch.
    """
    rules=[]
    for kind,objects in (("rect",page.rects),("line",page.lines)):
        for i,obj in enumerate(objects):
            fill=kind=="rect"
            if fill and not obj.get("fill"):continue
            if not fill and not obj.get("stroke"):continue
            c=obj.get("non_stroking_color" if fill else "stroking_color")
            if isinstance(c,(int,float)):dark=c<.5
            elif isinstance(c,(tuple,list)) and len(c) in (1,3):dark=max(c)<.5
            else:dark=False  # unsupported color spaces: no guessing
            if not dark:continue
            x0,x1=sorted((float(obj["x0"]),float(obj["x1"])))
            y0,y1=sorted((float(obj["top"]),float(obj["bottom"])))
            thickness=min(x1-x0,y1-y0) if fill else float(obj.get("linewidth") or 0)
            rules.append(Rule(x0,y0,x1,y1,f"{kind}:{i}",thickness))
    return tuple(rules)


def detect_vector_staffs(rules, page_width, *, min_span_fraction=.25):
    """Find unambiguous five-line lattices with matching horizontal extents.

    Fragmented, skewed and differently styled staves can remain unresolved.
    Overlapping distinct lattices are not silently arbitrated.
    """
    if page_width<=0 or not 0<min_span_fraction<=1:raise ValueError("invalid page width/span")
    horizontal=[r for r in rules if r.x1-r.x0>=page_width*min_span_fraction
                and r.y1-r.y0<=.75 and r.thickness<=.75]
    horizontal.sort(key=lambda r:((r.y0+r.y1)/2,r.x0,r.x1,r.source))
    def y(r):return (r.y0+r.y1)/2
    candidates=[]
    for a in horizontal:
        # Match endpoints; suppress coincident duplicate paths without
        # treating them as additional staff lines.
        rows=[]
        for r in horizontal:
            if abs(r.x0-a.x0)>.5 or abs(r.x1-a.x1)>.5 or y(r)<y(a)-.05:continue
            if not rows or y(r)-y(rows[-1])>.10:rows.append(r)
        if len(rows)<5:continue
        group=tuple(rows[:5]); gaps=[y(q)-y(p) for p,q in zip(group,group[1:])]
        spacing=median(gaps)
        if spacing<1 or spacing>24 or max(abs(g-spacing) for g in gaps)>max(.08,.035*spacing):continue
        if max(r.thickness for r in group)>.32*spacing:continue
        if not any(all(abs(y(v)-y(w))<.10 and abs(v.x0-w.x0)<.5 and abs(v.x1-w.x1)<.5 for v,w in zip(group,c.lines)) for c in candidates):
            candidates.append(VectorStaff(median(r.x0 for r in group),median(r.x1 for r in group),group,spacing))
    def overlaps(a,b):
        return (min(a.right,b.right)-max(a.left,b.left)>.8*min(a.right-a.left,b.right-b.left)
                and max(a.top,b.top)<=min(a.bottom,b.bottom)+.1)
    return tuple(sorted((a for a in candidates if not any(overlaps(a,b) for b in candidates if a is not b)),key=lambda a:(a.top,a.left)))


def paired_bar_boundaries(rules, upper, lower):
    """Whole-pair vertical rules, grouped for close double/thick bar strokes.

    A pair selected using independent layout evidence is mandatory. A lone
    stem or a one-staff rule is not accepted. No repeat interpretation.
    """
    s=(upper.spacing+lower.spacing)/2
    if upper.bottom>=lower.top or abs(upper.left-lower.left)>.5 or abs(upper.right-lower.right)>.5 or abs(upper.spacing-lower.spacing)>.1*s:
        raise ValueError("incompatible staff pair")
    found=[]
    for r in rules:
        x=(r.x0+r.x1)/2
        if (r.x1-r.x0<=.75*s and r.thickness<=.75*s
                and r.y0<=upper.top+.25*s and r.y1>=lower.bottom-.25*s
                and upper.left-.5*s<=x<=upper.right+.5*s):
            found.append((x,r))
    groups=[]
    for x,r in sorted(found,key=lambda v:v[0]):
        if groups and x-groups[-1][-1][0]<=1.1*s:groups[-1].append((x,r))
        else:groups.append([(x,r)])
    result=[]
    for g in groups:
        x=median(v[0] for v in g)
        role="left-edge" if any(abs(v[0]-upper.left)<=.5*s for v in g) else "right-edge" if any(abs(v[0]-upper.right)<=.5*s for v in g) else "internal"
        result.append(BarBoundary(x,tuple(v[1] for v in g),role))
    return tuple(result)
