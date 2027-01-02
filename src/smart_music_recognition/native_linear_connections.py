"""Straight source-local note-to-note connector candidates.

A positive connector explains ink, not confirmed glissando/portamento
semantics. Unlike a beam or ledger rule, the stroke is separated from
the heads and extrapolates toward both independently placed head centers.
"""
from dataclasses import dataclass
from math import isfinite,sqrt
from .native_spanning_annotations import AnnotationSpan
from .glyph_evidence import GlyphMatch


@dataclass(frozen=True)
class LinearConnection:
    source: str
    left_head: int
    right_head: int
    staff: int
    measures: tuple[int,int]
    span: AnnotationSpan


def read_linear_connections(strokes, heads, scopes, staves, *, document, page):
    """Propose uniquely anchored thin diagonal lines; retain no guessed role.

    Strokes must supply actual page-coordinate endpoint pairs (not just
    bounding boxes), source rule IDs and widths. This family deliberately
    excludes horizontal lines, large gaps, beam-like offsets, competing
    staff placements and intervening physical staff heads.
    """
    strokes=tuple(strokes);heads=tuple(heads);scopes=tuple(scopes);staves=tuple(staves)
    if (len({src for src,_,_ in strokes})!=len(strokes)
            or len({h.match.operation_id for h in heads})!=len(heads)
            or any(not isinstance(h.match,GlyphMatch) or h.match.page!=page
                   or h.match.occurrence.key.document!=document for h in heads)
            or any(s.page!=page for s in scopes) or len({s.id for s in scopes})!=len(scopes)
            or any(not isfinite(s.spacing) or s.spacing<=0 for s in staves)):
        raise ValueError('distinct same-page evidence and positive staff spacing required')
    owners={}
    for s in scopes:
        for i in s.staffs:
            if not 0<=i<len(staves) or (i,s.measure) in owners:
                raise ValueError('exclusive physical staff ownership required')
            owners[i,s.measure]=s
    anchors=[]
    for h in heads:
        if h.match.status!='preferred' or h.match.box is None:continue
        l,t,r,b=h.match.box;cx=(l+r)/2;cy=(t+b)/2
        for p in h.positions:
            if (p.staff,p.measure) in owners:anchors.append((h,p,l,r,cx,cy))
    out=[]
    for src,points,width in strokes:
        if not isinstance(src,str) or not src.strip() or len(points)!=2 or not isfinite(width):continue
        (x,y),(z,w)=sorted(points)
        if not all(isfinite(v) for v in (x,y,z,w)) or z<=x:continue
        dx=z-x;dy=w-y;slope=dy/dx;left=[];right=[]
        for h,p,l,r,cx,cy in anchors:
            s=staves[p.staff].spacing
            if not (.025*s<=width<=.22*s and 2*s<=dx<=24*s and .18*s<=abs(dy)<=8*s
                    and abs(slope)<=.85):continue
            if abs(y+slope*(cx-x)-cy)>.40*s:continue
            if .05*s<=x-r<=1.35*s:left.append((h,p,cx,cy))
            if .05*s<=l-z<=1.35*s:right.append((h,p,cx,cy))
        if len(left)!=1 or len(right)!=1:continue
        h,p,cx,cy=left[0];g,q,rx,ry=right[0]
        if (h.position is None or g.position is None or p.staff!=q.staff
                or p.measure>q.measure or not cx<rx or dy*(ry-cy)<=0
                or p.step==q.step):continue
        a,b=owners[p.staff,p.measure],owners[q.staff,q.measure]
        if (a.system,a.part_id)!=(b.system,b.part_id):continue
        if any(v.staff==p.staff and cx<mx<rx for _,v,_,_,mx,_ in anchors):continue
        ss=sorted((s for s in scopes if (s.system,s.part_id)==(a.system,a.part_id)
                   and p.measure<=s.measure<=q.measure),key=lambda s:s.measure)
        # Without a cap argument, conservatively enclose even the corners
        # of square-capped strokes. Exact regional replay remains decisive.
        pad=width/sqrt(2)
        box=(x-pad,min(y,w)-pad,z+pad,max(y,w)+pad)
        if (len(ss)!=q.measure-p.measure+1 or any(p.staff not in s.staffs for s in ss)
                or any(abs(u.region[2]-v.region[0])>1e-6 for u,v in zip(ss,ss[1:]))
                or not ss[0].region[0]<=box[0]<=box[2]<=ss[-1].region[2]
                or any(not s.region[1]<=box[1]<=box[3]<=s.region[3] for s in ss)
                or any(src in s.structural_rules for s in ss)):continue
        span=AnnotationSpan(document,page,a.system,a.part_id,tuple(s.id for s in ss),
                            'unresolved-linear-connection',(src,),box)
        out.append(LinearConnection(src,h.match.operation_id,g.match.operation_id,p.staff,(p.measure,q.measure),span))
    return tuple(out)
