"""Native filled arc ribbons with source-local, part-fenced endpoint evidence.

A ribbon explains a curve operation, not a confirmed tie/slur or playback
connection. Same-step endpoints retain competing musical alternatives.
"""
from dataclasses import dataclass
from math import hypot,isfinite
from .native_spanning_annotations import AnnotationSpan
from .glyph_evidence import GlyphMatch


@dataclass(frozen=True)
class ArcRibbon:
    page: int
    operation_id: int
    left: tuple[float,float]
    right: tuple[float,float]
    side: int  # -1 above baseline, +1 below
    box: tuple[float,float,float,float]
    bend: float


@dataclass(frozen=True)
class ArcLink:
    document: str
    ribbon: ArcRibbon
    staff: int
    left_head: int
    right_head: int
    measures: tuple[int,int]
    alternatives: tuple[str,...]
    span: AnnotationSpan


@dataclass(frozen=True)
class ArcRead:
    ribbon: ArcRibbon
    candidates: tuple[ArcLink,...]
    left_candidates: tuple[tuple[int,int,int],...] = ()  # head, staff, measure
    right_candidates: tuple[tuple[int,int,int],...] = ()
    @property
    def preferred(self):
        return self.candidates[0] if len(self.candidates)==1 else None


def _bezier(points,t):
    weights=((1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3)
    return tuple(sum(w*p[i] for w,p in zip(weights,points)) for i in (0,1))


def filled_arc_ribbon(path,spacing):
    """Recognize two opposed, thin cubic curves with short connected caps.

    This is a bounded shape family, not a Unicode/font-specific assumption.
    A closed loop, beam, hairpin, crossing curves or broad crescent fails.
    """
    s=spacing
    if not isfinite(s) or s<=0:raise ValueError('positive staff spacing required')
    c=path.commands
    if tuple(op for op,_ in c)!=('m','c','l','c','l','h'):return None
    a=c[0][1][0];b=tuple(c[1][1]);q=c[2][1][0];r=tuple(c[3][1]);z=c[4][1][0]
    if hypot(z[0]-a[0],z[1]-a[1])>.015*s:return None
    u=(a,*b);v=tuple(reversed((q,*r)))
    if u[0][0]>u[-1][0]:u=tuple(reversed(u));v=tuple(reversed(v))
    if any(hypot(p[0]-q[0],p[1]-q[1])>.24*s for p,q in ((u[0],v[0]),(u[-1],v[-1]))):return None
    if any(hypot(p[0]-q[0],p[1]-q[1])>.55*s for p,q in zip(u[1:3],v[1:3])):return None
    left=tuple((a+b)/2 for a,b in zip(u[0],v[0]));right=tuple((a+b)/2 for a,b in zip(u[-1],v[-1]))
    width=right[0]-left[0];dy=right[1]-left[1]
    length=hypot(width,dy)
    # Long chords and steep grace-note connections require a baseline-
    # relative shape check, not an absolute horizontal aspect ratio.
    # Preserve the original family for ordinary arcs. The rotated variant
    # requires positive horizontal progression at the endpoints and a
    # bounded physical chord length.
    rotated=abs(dy)>1.45*width or width<1.65*s
    if not .5*s<=width<=64*s or not 1.65*s<=length<=66*s:return None
    ts=tuple(i/20 for i in range(21));aa=[_bezier(u,t) for t in ts];bb=[_bezier(v,t) for t in ts]
    def along(p):
        return (width*(p[0]-left[0])+dy*(p[1]-left[1]))/length if rotated else p[0]
    if any(along(y)<along(x)-.025*s for seq in (aa,bb) for x,y in zip(seq,seq[1:])):return None
    centre=[tuple((a+b)/2 for a,b in zip(p,q)) for p,q in zip(aa,bb)]
    offsets=[(width*(y-left[1])-dy*(x-left[0]))/((length if rotated else width)*s)
             for x,y in centre]
    bend=offsets[10];side=1 if bend>0 else -1
    if not .19<=abs(bend)<=4 or any(side*o<.025 for o in offsets[3:-3]):return None
    # Signed perpendicular distance between corresponding ribbon edges.
    dx,dy=width,right[1]-left[1];norm=hypot(dx,dy)
    thickness=[(dx*(q[1]-p[1])-dy*(q[0]-p[0]))/(norm*s) for p,q in zip(aa,bb)]
    sign=1 if thickness[10]>0 else -1
    if not .035<=abs(thickness[10])<=.45 or any(not .008<=sign*t<=.5 for t in thickness[2:-2]):return None
    allp=aa+bb;box=(min(p[0] for p in allp),min(p[1] for p in allp),max(p[0] for p in allp),max(p[1] for p in allp))
    return ArcRibbon(path.page,path.operation_id,left,right,side,box,abs(bend))


def read_native_arcs(paths,heads,scopes,staves,*,document,page):
    """Link both ribbon ends to independently placed source heads.

    Retain plausible endpoint placements, including competing staff
    ownership. Only a unique same-staff link inside one physical
    part/system is eligible for a visual source claim. Same-step direct
    connections may be ties or slurs; no actual tie is asserted.
    """
    paths=tuple(paths);heads=tuple(heads);scopes=tuple(scopes);staves=tuple(staves)
    if (any(p.page!=page for p in paths) or len({p.operation_id for p in paths})!=len(paths)
            or any(s.page!=page for s in scopes) or len({s.id for s in scopes})!=len(scopes)
            or any(not isinstance(h.match,GlyphMatch) or h.match.page!=page or h.match.occurrence.key.document!=document for h in heads)
            or len({h.match.operation_id for h in heads})!=len(heads)):
        raise ValueError('same-page distinct source evidence required')
    if any(not isfinite(s.spacing) or s.spacing<=0 for s in staves):raise ValueError('positive staff spacing required')
    owners={}
    for s in scopes:
        for i in s.staffs:
            if (i,s.measure) in owners:raise ValueError('exclusive physical staff ownership required')
            owners[i,s.measure]=s
    # Every plausible placement is considered, even an ambiguous head.
    anchors=[]
    for h in heads:
        if h.match.box is None or h.match.status!='preferred':continue
        x,y,a,b=h.match.box;cx=(x+a)/2;cy=(y+b)/2
        for p in h.positions:
            if not 0<=p.staff<len(staves):raise ValueError('valid staff required')
            if p.measure is not None and (p.staff,p.measure) in owners:
                anchors.append((h,p,cx,cy))
    out=[]
    for path in paths:
        # Shape may be calibrated against more than one staff size. Use
        # exact staff-specific scale for endpoint testing below.
        ribbons={s:filled_arc_ribbon(path,s) for s in sorted({sf.spacing for sf in staves})}
        usable=[r for r in ribbons.values() if r is not None]
        if not usable:continue
        ribbon=usable[0]
        def endpoints(pos,side):
            # Conventional anchor first; if absent, admit the specific
            # inward edge placement of an arc (toward the connection).
            # Do not silently resolve competing ordinary placements.
            result=[]
            for h,p,cx,cy in anchors:
                s=staves[p.staff].spacing;r=ribbons[s]
                if r is None:continue
                dx=abs(pos[0]-cx)/s;gap=(pos[1]-cy)*r.side/s
                if dx<=.56 and .43<=gap<=1.85:result.append((h,p,cx))
            if result:return result
            for h,p,cx,cy in anchors:
                s=staves[p.staff].spacing;r=ribbons[s]
                if r is None:continue
                l,t,a,b=h.match.box
                edge=a if side==1 else l
                dx=side*(pos[0]-edge)/s;gap=(pos[1]-cy)*r.side/s
                # A head-edge endpoint is inward-facing and either on
                # the outward side of a stemmed head, or almost level
                # with an unstemmed whole head (side-connected tie/slur).
                if (-.1<=dx<=.58 and ((p.stems and .4<=gap<=1.65)
                        or (h.match.preferred=='notehead.whole' and -.15<=gap<=.55))):
                    result.append((h,p,cx))
            return result
        left=endpoints(ribbon.left,1);right=endpoints(ribbon.right,-1);links=[]
        # Competing staff or ambiguous endpoint placement is not removed
        # by failing to build a same-staff pair.
        if len(left)==1 and len(right)==1:
            h,p,x=left[0];g,q,z=right[0]
            a,b=owners[p.staff,p.measure],owners[q.staff,q.measure]
            def whole_edge(h,p,pos):
                cx=(h.match.box[0]+h.match.box[2])/2
                return h.match.preferred=='notehead.whole' and abs(pos[0]-cx)>.56*staves[p.staff].spacing
            edge_whole=whole_edge(h,p,ribbon.left) or whole_edge(g,q,ribbon.right)
            if (h.position is not None and g.position is not None and p.staff==q.staff and x<z
                    and (not edge_whole or (h.match.preferred==g.match.preferred=='notehead.whole' and p.step==q.step))
                    and (a.system,a.part_id)==(b.system,b.part_id) and p.measure<=q.measure):
                r=ribbons[staves[p.staff].spacing]
                ss=sorted((s for s in scopes if s.system==a.system and s.part_id==a.part_id and p.measure<=s.measure<=q.measure),key=lambda s:s.measure)
                if (len(ss)==q.measure-p.measure+1 and all(p.staff in s.staffs for s in ss)
                        and all(abs(v.region[0]-u.region[2])<=1e-6 for u,v in zip(ss,ss[1:]))
                        and r.box[0]>=ss[0].region[0]-.05*staves[p.staff].spacing
                        and r.box[2]<=ss[-1].region[2]+.05*staves[p.staff].spacing
                        and all(s.region[1]<=r.box[1]<=r.box[3]<=s.region[3] for s in ss)):
                    intervening=any(v.staff==p.staff and x<t<z for _,v,t,_ in anchors)
                    kinds=('tie','slur') if p.step==q.step and not intervening else ('slur',)
                    span=AnnotationSpan(document,page,a.system,a.part_id,tuple(s.id for s in ss),
                            'unresolved-arc',(f'paint:{path.operation_id}',),r.box)
                    links.append(ArcLink(document,r,p.staff,h.match.operation_id,g.match.operation_id,(p.measure,q.measure),kinds,span))
        out.append(ArcRead(ribbon,tuple(links),
            tuple((h.match.operation_id,p.staff,p.measure) for h,p,_ in left),
            tuple((h.match.operation_id,p.staff,p.measure) for h,p,_ in right)))
    return tuple(out)
