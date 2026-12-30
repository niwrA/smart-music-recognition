"""Native straight beam geometry with independent stem-end support.

Positive beam evidence only: absence is not a quarter-note assertion.
No flags, hooks, tuplets, voice assignment, or duration completion.
"""
from dataclasses import dataclass
from .vector_notes import PlacedHead
from .vector_shapes import PaintedPath

@dataclass(frozen=True)
class BeamBand:
    path: PaintedPath
    left: float
    right: float
    top_left: float
    top_right: float
    thickness: float

    def top_at(self,x):
        return self.top_left+(x-self.left)*(self.top_right-self.top_left)/(self.right-self.left)

@dataclass(frozen=True)
class BeamLink:
    staff: int
    direction: str
    measure: int|None
    band: BeamBand
    stems: tuple[str,...]
    # Head IDs are all known heads of the involved stems, not new events.
    heads: tuple[int,...]
    secondary: tuple[tuple[int,tuple[str,...]],...]=()  # native paint ID and covered stems


def beam_band(path,spacing):
    """One closed four-corner filled band, with parallel sloped edges."""
    if spacing<=0:raise ValueError("positive spacing required")
    # PDF exporters may explicitly repeat the start vertex *and* close
    # the path. Normalize a single straight contour, not compound paths.
    commands=path.commands
    if commands[-1][0]=="h":commands=commands[:-1]
    if tuple(op for op,_ in commands) not in (("m","l","l","l","l"),("m","l","l","l")):
        return None
    pts=[p[0] for op,p in commands if op!="h"]
    if len(pts)==5:
        if pts[-1]!=pts[0]:return None
        pts.pop()
    sorted_pts=sorted(pts)
    left=sorted(sorted_pts[:2],key=lambda p:p[1]);right=sorted(sorted_pts[2:],key=lambda p:p[1])
    lx=sum(p[0] for p in left)/2;rx=sum(p[0] for p in right)/2
    if rx-lx<1.1*spacing:return None
    if any(abs(q[0]-x)>.06*spacing for side,x in ((left,lx),(right,rx)) for q in side):return None
    # Reject bowties or interior diagonals (the polygon must traverse
    # both vertical ends, not just have the same unordered vertices).
    edges=list(zip(pts,pts[1:]+pts[:1]))
    if sum(abs(a[0]-b[0])<=.12*spacing for a,b in edges)!=2:return None
    t0=left[1][1]-left[0][1];t1=right[1][1]-right[0][1]
    if not .27*spacing<=min(t0,t1)<=max(t0,t1)<=.8*spacing or abs(t0-t1)>.09*spacing:
        return None
    area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in edges))/2
    if area<.8*(rx-lx)*(t0+t1)/2:return None
    if abs(right[0][1]-left[0][1])>.55*(rx-lx):return None
    return BeamBand(path,lx,rx,left[0][1],right[0][1],(t0+t1)/2)


def find_vector_beams(paths,heads,staves,*,page):
    """Return full primary links and directly supported parallel secondary bands.

    A beam must touch at least two distinct unique filled-head stems on
    one staff/direction/measure. Its endpoints must agree with the outer
    stems. Conflicting stem scope or overlapping primary interpretations
    are suppressed; no connection through open heads or cross-staff rules.
    """
    paths=tuple(paths);heads=tuple(heads)
    if (any(p.page!=page for p in paths) or any(h.match.page!=page for h in heads)
            or len({p.operation_id for p in paths})!=len(paths)):
        raise ValueError("distinct paths and heads must refer to one page")
    claims={}
    for h in heads:
        for p in h.positions:
            for e in p.stems:claims.setdefault(e.rule.source,[]).append((h,p,e))
    groups={}
    for id,rows in claims.items():
        if any(h.position is None or len(p.stems)!=1 or h.match.preferred!="notehead.filled" for h,p,_ in rows):continue
        keys={(p.staff,p.measure,e.direction) for _,p,e in rows}
        if len(keys)!=1:continue
        key=keys.pop();r=rows[0][2].rule
        groups.setdefault(key,[]).append((id,(r.x0+r.x1)/2,r.y0 if key[2]=="up" else r.y1,
                                         tuple(h.match.operation_id for h,_,_ in rows)))
    primary=[];secondary=[]
    for (staff,measure,direction),stems in groups.items():
        s=staves[staff].spacing
        # Need at least two observed endpoints. Sort once for deterministic link order.
        stems.sort(key=lambda r:r[1])
        if len(stems)<2:continue
        for path in paths:
            band=beam_band(path,s)
            if band is None:continue
            near=[r for r in stems if band.left-.25*s<=r[1]<=band.right+.25*s]
            if len(near)<2 or abs(near[0][1]-band.left)>.25*s or abs(near[-1][1]-band.right)>.25*s:continue
            def offset(r):
                outer=band.top_at(r[1]) if direction=="up" else band.top_at(r[1])+band.thickness
                return (outer-r[2])*(1 if direction=="up" else -1)
            offsets=[offset(r) for r in near]
            # PDF stem endpoints may finish anywhere in the band.
            if all(-.7*s<=d<=.2*s for d in offsets):
                primary.append(BeamLink(staff,direction,measure,band,tuple(r[0] for r in near),
                                        tuple(k for r in near for k in r[3])))
            elif all(.45*s<=d<=1.4*s for d in offsets):
                secondary.append((staff,measure,direction,band,tuple(r[0] for r in near)))
    # An identical paint operation must not establish multiple primary links.
    counts={}
    for p in primary:counts[p.band.path.operation_id]=counts.get(p.band.path.operation_id,0)+1
    primary=[p for p in primary if counts[p.band.path.operation_id]==1]
    result=[]
    for p in primary:
        supported=[]
        for staff,measure,direction,b,ids in secondary:
            if (staff,measure,direction)!=(p.staff,p.measure,p.direction) or not set(ids)<=set(p.stems):continue
            if not p.band.left-staves[staff].spacing*.25<=b.left<b.right<=p.band.right+staves[staff].spacing*.25:continue
            if b.path.operation_id in counts:continue
            slope=(p.band.top_right-p.band.top_left)/(p.band.right-p.band.left)
            other=(b.top_right-b.top_left)/(b.right-b.left)
            if abs(slope-other)>.10:continue
            supported.append((b.path.operation_id,ids))
        result.append(BeamLink(p.staff,p.direction,p.measure,p.band,p.stems,p.heads,tuple(sorted(set(supported)))))
    return tuple(result)
