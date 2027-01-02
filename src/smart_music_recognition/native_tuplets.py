"""Bounded native numeral-to-beam association, independent of meter fitting."""
from dataclasses import dataclass
from math import isfinite
from fractions import Fraction
from .native_hybrid import TupletGroup


@dataclass(frozen=True)
class TupletPlacement:
    scope_id: str
    staff: int
    measure: int
    beam: int
    heads: tuple[int,...]  # primary glyph of each distinct native event
    actual: int
    normal_options: tuple[int,...]
    written_options: tuple[Fraction,...]
    center_residual: float
    gap_spaces: float


@dataclass(frozen=True)
class TupletRead:
    mark: object
    candidates: tuple[TupletPlacement,...]
    status: str

    @property
    def preferred(self):
        return self.candidates[0] if self.status=='unique-placement' else None

    def reviewed_group(self,normal,*,reference):
        """Ratio is separately reviewed, never chosen by a missing beat."""
        p=self.preferred
        if p is None or normal not in p.normal_options or not reference.strip():
            raise ValueError('unique positive placement and reviewed ratio required')
        return TupletGroup(p.staff,p.heads,self.mark.operation_id,p.actual,normal,reference,False)


def read_native_beam_tuplets(marks,beams,event_read,scopes,staves,*,document,page,reviewed_digits,normal_options):
    """Associate frozen, reviewed numeral identities with complete primary beams.

    ``reviewed_digits`` maps (training page, glyph ordinal) to digit values,
    *not* target glyph IDs or Unicode hints. The caller supplies ratio options
    independently of duration fitting. A numeral can be shared by multiple
    geometric hypotheses; only exclusive positive matches become preferred.
    Bracketed groups without a full primary beam and nested groups abstain.
    The result proposes group geometry and written value alternatives, not
    complete measure duration, source replay acceptance or sounding pitches.
    """
    marks=tuple(marks);beams=tuple(beams);scopes=tuple(scopes)
    if (event_read.page!=page or len({m.operation_id for m in marks})!=len(marks)
            or any(m.page!=page or m.occurrence.key.document!=document for m in marks)
            or any(b.band.path.page!=page for b in beams) or len({b.band.path.operation_id for b in beams})!=len(beams)
            or any(s.page!=page for s in scopes) or len({s.id for s in scopes})!=len(scopes)
            or any(type(v) is not int or not 2<=v<=9 or len(k)!=2 or k[0]>=page for k,v in reviewed_digits.items())
            or any(type(k) is not int or not 2<=k<=9 or not v or len(set(v))!=len(v)
                   or any(type(n) is not int or not 1<=n<=8 or n==k for n in v) for k,v in normal_options.items())):
        raise ValueError('same-page evidence and independently reviewed training/ratio options required')
    result=[]
    for mark in marks:
        if mark.preferred!='tuplet.number' and not any(a[0]=='tuplet.number' for a in mark.alternatives):continue
        options={reviewed_digits.get((a[2],a[3])) for a in mark.alternatives if a[0]=='tuplet.number'}
        if (mark.status!='preferred' or mark.preferred!='tuplet.number' or mark.box is None or len(options)!=1
                or None in options or any(a[0]!='tuplet.number' for a in mark.alternatives)):
            result.append(TupletRead(mark,(),'unresolved-digit'));continue
        actual=next(iter(options));x0,y0,x1,y1=mark.box
        if not all(isfinite(q) for q in mark.box) or not x0<x1 or not y0<y1:
            result.append(TupletRead(mark,(),'unresolved-digit'));continue
        x=(x0+x1)/2;choices=[]
        for b in beams:
            if (b.measure is None or not 0<=b.staff<len(staves) or b.direction not in ('up','down')
                    or len(b.stems)!=actual or len(set(b.stems))!=actual or b.band.path.operation_id in event_read.unresolved_beams):continue
            spacing=staves[b.staff].spacing;band=b.band
            if not (isfinite(spacing) and spacing>0 and band.left<band.right):continue
            scope=[s for s in scopes if b.staff in s.staffs and s.measure==b.measure and
                   s.region[0]<=min(x0,band.left) and max(x1,band.right)<=s.region[2] and s.region[1]<=y0<y1<=s.region[3]]
            if len(scope)!=1:continue
            center=abs(x-(band.left+band.right)/2)/spacing
            if center>.75 or not band.left<=x<=band.right or not .25<=(y1-y0)/spacing<=2:continue
            gap=(band.top_at(x)-y1 if b.direction=='up' else y0-band.top_at(x)-band.thickness)/spacing
            if not -.05<=gap<=1.5:continue
            local=[e for e in event_read.events if (e.page,e.staff,e.measure)==(page,b.staff,b.measure)]
            members=[e for e in local if e.stem in b.stems]
            members.sort(key=lambda e:e.x)
            if (tuple(e.stem for e in members)!=b.stems or any(not isfinite(e.x) for e in members)
                    or any(a.x>=z.x for a,z in zip(members,members[1:]))
                    or any(not e.heads or e.rhythm.conflicts or e.rhythm.primary_beams!=(band.path.operation_id,)
                           or dict(e.rhythm.primary_members).get(band.path.operation_id)!=b.stems for e in members)
                    or set(h for e in members for h in e.head_ids)!=set(b.heads)
                    or any(members[0].x<e.x<members[-1].x and e not in members for e in local)
                    or any(h in event_read.unresolved_heads for e in members for h in e.head_ids)):continue
            written=set.intersection(*(set(e.rhythm.durations) for e in members))
            if not written:continue
            choices.append(TupletPlacement(scope[0].id,b.staff,b.measure,band.path.operation_id,
                            tuple(e.head_ids[0] for e in members),actual,tuple(normal_options.get(actual,())),
                            tuple(sorted(written,reverse=True)),center,gap))
        result.append(TupletRead(mark,tuple(choices),'unique-placement' if len(choices)==1 else 'ambiguous-placement' if choices else 'unresolved-placement'))
    # Any competing candidate can block the exclusive use of a beam/head.
    from dataclasses import replace
    for i,r in enumerate(result):
        if r.preferred and any(set(r.preferred.heads)&set(p.heads) or r.preferred.beam==p.beam
                              for j,q in enumerate(result) if i!=j for p in q.candidates):
            result[i]=replace(r,status='competing-numerals')
    return tuple(result)


@dataclass(frozen=True)
class BracketHalf:
    paint: int
    side: str
    outer_x: float
    inner_x: float
    outer_y: float
    inner_y: float
    hook_direction: int
    thickness: float


def bracket_half(path,spacing):
    """One filled six-corner L-shaped half, with a short inward-facing hook."""
    if not isfinite(spacing) or spacing<=0:raise ValueError('positive staff spacing required')
    cmds=path.commands
    if cmds and cmds[-1][0]=='h':cmds=cmds[:-1]
    if not cmds or cmds[0][0]!='m' or any(op!='l' for op,_ in cmds[1:]):return None
    pts=[p[0] for _,p in cmds]
    if len(pts)==7 and pts[0]==pts[-1]:pts.pop()
    if len(pts)!=6 or len(set(pts))!=6 or any(not isfinite(v) for p in pts for v in p):return None
    # Each x column contains two actual vertical polygon corners.
    cols=[]
    for x,y in sorted(pts):
        if not cols or abs(x-cols[-1][0][0])>.035*spacing:cols.append([])
        cols[-1].append((x,y))
    if len(cols)!=3 or any(len(c)!=2 for c in cols):return None
    xs=[sum(p[0] for p in c)/2 for c in cols];ys=[tuple(sorted(p[1] for p in c)) for c in cols]
    heights=[b-a for a,b in ys]
    if .06*spacing<=heights[2]<=.24*spacing and .06*spacing<=xs[1]-xs[0]<=.24*spacing:
        side='left';o,m,i=0,1,2
    elif .06*spacing<=heights[0]<=.24*spacing and .06*spacing<=xs[2]-xs[1]<=.24*spacing:
        side='right';o,m,i=2,1,0
    else:return None
    if not (1.0*spacing<=abs(xs[i]-xs[o])<=20*spacing and .4*spacing<=heights[o]<=1.3*spacing
            and .25*spacing<=heights[m]<=1.2*spacing):return None
    th=heights[i]
    if abs(heights[o]-heights[m]-th)>.12*spacing:return None
    if abs(ys[o][1]-ys[m][1])<=.08*spacing:direction=1;baseline=ys[o][0]+th/2
    elif abs(ys[o][0]-ys[m][0])<=.08*spacing:direction=-1;baseline=ys[o][1]-th/2
    else:return None
    inner=sum(ys[i])/2
    if abs(inner-baseline)>.28*abs(xs[i]-xs[o]):return None
    # Require polygon area compatible with a thin strip and one end hook.
    area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(pts,pts[1:]+pts[:1])))/2
    expected=th*abs(xs[i]-xs[o])+abs(xs[m]-xs[o])*(heights[o]-th)
    if not .75*expected<=area<=1.25*expected:return None
    return BracketHalf(path.operation_id,side,xs[o],xs[i],baseline,inner,direction,th)


@dataclass(frozen=True)
class BracketPlacement:
    scope_id: str
    staff: int
    measure: int
    numeral: int
    halves: tuple[int,int]
    event_glyphs: tuple[int,...]
    actual: int
    normal_options: tuple[int,...]
    # Event count may differ from actual subdivision count.
    written_options: tuple[tuple[Fraction,...],...]
    document: str = ""

    def reviewed_group(self,normal,unit,written,*,reference):
        """Convert only reviewed written values and a reviewed subdivision/ratio."""
        from .native_export import TYPES
        written=tuple(written)
        if (normal not in self.normal_options or unit not in TYPES or not reference.strip()
                or len(written)!=len(self.written_options)
                or any(d not in opts for d,opts in zip(written,self.written_options))
                or sum(written,Fraction(0))!=self.actual*unit):
            raise ValueError('reviewed values must fill the explicit subdivision')
        return TupletGroup(self.staff,self.event_glyphs,self.numeral,self.actual,normal,reference,True,unit)


def propose_native_tuplet_brackets(mark,paths,event_read,scopes,staves,*,actual,normal_options,document,page,rules=(),rest_read=None,member_matches=(),allow_voice_subset=False):
    """Propose exclusive bracket geometry and ordered staff events, not timing.

    Numeral identity must already be reviewed. Bracket halves must be separate
    filled paint operations with matching slopes, hook direction and thickness.
    Mixed written values are retained; they are not fitted to a meter here.
    Optional competing-voice proposals require positive opposing independent
    stems at the same onset column and complete bracket-facing glyph geometry.
    """
    paths=tuple(paths)
    if rest_read is not None and (rest_read.page!=page or any(p.mark.occurrence.key.document!=document for p in rest_read.placements)):
        raise ValueError("same-page rest evidence required")
    rest_events=() if rest_read is None else rest_read.events
    if (mark.page!=page or mark.occurrence.key.document!=document or event_read.page!=page
            or any(p.page!=page for p in paths) or len({p.operation_id for p in paths})!=len(paths)
            or type(actual) is not int or not 2<=actual<=9 or not normal_options
            or any(type(n) is not int or not 1<=n<=8 or n==actual for n in normal_options)):
        raise ValueError('same-page reviewed numeral and ratio options required')
    if mark.status!='preferred' or mark.preferred!='tuplet.number' or mark.box is None:return ()
    x0,y0,x1,y1=mark.box;cx=(x0+x1)/2;cy=(y0+y1)/2;out=[]
    rules=tuple(rules);stem_x={r.source:(r.x0+r.x1)/2 for r in rules}
    if len(stem_x)!=len(rules):raise ValueError('distinct source rule identities required')
    member_matches=tuple(member_matches)
    if (len({m.operation_id for m in member_matches})!=len(member_matches)
            or any(m.page!=page or m.occurrence.key.document!=document for m in member_matches)):
        raise ValueError('distinct same-page member glyphs required')
    member_boxes={m.operation_id:m.box for m in member_matches if m.status=='preferred' and m.box and (m.preferred or "").startswith(("notehead.","rest."))}
    def endpoint(e,x):
        box_edges=[v for i in (*e.head_ids,*((e.rest_id,) if e.rest_id is not None else ()))
                   if i in member_boxes for v in (member_boxes[i][0],member_boxes[i][2])]
        return min(abs(e.x-x),abs(stem_x.get(e.stem,e.x)-x),*(abs(v-x) for v in box_edges))
    def event_id(e):return e.head_ids[0] if e.heads else e.rest_id
    def inward(e,a,slope,sp):
        ids=e.head_ids if e.heads else (e.rest_id,)
        if not ids or any(i not in member_boxes for i in ids):return False
        for i in ids:
            l,t,r,b=member_boxes[i];x=(l+r)/2;y=t if a.hook_direction==1 else b
            line=a.outer_y+slope*(x-a.outer_x)
            if (y-line)*a.hook_direction<.2*sp:return False
        return True
    for s in scopes:
        if s.page!=page or not(s.region[0]<=x0<x1<=s.region[2] and s.region[1]<=y0<y1<=s.region[3]):continue
        for i in s.staffs:
            sp=staves[i].spacing
            halves=[h for p in paths if (h:=bracket_half(p,sp)) is not None and abs(h.inner_y-cy)<=.6*sp
                    and s.region[0]<=h.outer_x<=s.region[2] and (0<=x0-h.inner_x<=1.2*sp if h.side=='left' else 0<=h.inner_x-x1<=1.2*sp)]
            for a in (h for h in halves if h.side=='left'):
                for b in (h for h in halves if h.side=='right' and h.hook_direction==a.hook_direction):
                    if abs(a.thickness-b.thickness)>.06*sp:continue
                    slope=(b.outer_y-a.outer_y)/(b.outer_x-a.outer_x)
                    if (abs(slope)>.28 or abs(a.inner_y-(a.outer_y+slope*(a.inner_x-a.outer_x)))>.16*sp
                            or abs(b.inner_y-(a.outer_y+slope*(b.inner_x-a.outer_x)))>.16*sp):continue
                    # Hook points toward the owning staff, not a neighboring system.
                    edge=staves[i].top if a.hook_direction==1 else staves[i].bottom
                    line=a.outer_y+slope*(cx-a.outer_x)
                    if not -.2*sp<=(edge-line)*a.hook_direction<=7*sp:continue
                    es=sorted((e for e in (*event_read.events,*rest_events) if (e.page,e.staff,e.measure)==(page,i,s.measure)
                               and a.outer_x-.35*sp<=e.x<=b.outer_x+.35*sp),key=lambda e:e.x)
                    possible=[es]
                    facing='up' if a.hook_direction==1 else 'down'
                    if allow_voice_subset:
                        selected=[e for e in es if e.heads and e.direction==facing]
                        excluded=[e for e in es if e not in selected]
                        # Never drop a rest or a solitary opposing note merely
                        # because the group would otherwise fail a rhythm fit.
                        if (selected and excluded and all(e.heads and e.stem and e.direction in ('up','down')
                                and e.direction!=facing and any(q.stem and q.stem!=e.stem
                                    and abs(q.x-e.x)<=.25*sp and not set(q.head_ids)&set(e.head_ids)
                                    for q in selected) for e in excluded)
                                and all(inward(e,a,slope,sp) for e in selected)
                                and endpoint(selected[0],a.outer_x)<=.65*sp
                                and endpoint(selected[-1],b.outer_x)<=.65*sp):
                            possible.append(selected)
                    for es0 in possible:
                        if (len(es0)<2 or len(es0)>2*actual or any(event_id(e) is None or e.rhythm.conflicts or not e.rhythm.durations for e in es0)
                                or any(h in event_read.unresolved_heads for e in es0 for h in e.head_ids)
                                or any(q.x>=r.x for q,r in zip(es0,es0[1:])) or endpoint(es0[0],a.outer_x)>1.2*sp
                                or endpoint(es0[-1],b.outer_x)>1.2*sp):
                            continue
                        opposed=any(e.heads and e.direction!=facing for e in es0)
                        # Stem direction is not itself a voice label.
                        if opposed and (endpoint(es0[0],a.outer_x)>.65*sp
                                        or endpoint(es0[-1],b.outer_x)>.65*sp
                                        or not all(inward(e,a,slope,sp) for e in es0)
                                        or not any(e.heads and e.direction==facing for e in es0)):
                            continue
                        out.append(BracketPlacement(s.id,i,s.measure,mark.operation_id,(a.paint,b.paint),tuple(event_id(e) for e in es0),actual,tuple(normal_options),tuple(e.rhythm.durations for e in es0),document))
    return tuple(out)


def exclusive_bracket_placements(alternatives):
    """Retain only a sole placement with no competing numeral/paint/event claim."""
    rows=tuple(tuple(r) for r in alternatives)
    def overlaps(a,b):
        return (a.numeral==b.numeral or bool(set(a.halves)&set(b.halves))
                or bool(set(a.event_glyphs)&set(b.event_glyphs)))
    return tuple(r[0] for i,r in enumerate(rows) if len(r)==1 and
                 not any(overlaps(r[0],p) for j,q in enumerate(rows) if i!=j for p in q))


def bracket_scope_claims(scope,placements):
    """Source members for replay, conditional on exclusive positive geometry."""
    return tuple(sorted({m for p in placements if p.scope_id==scope.id
                         for m in (f'glyph:{p.numeral}',*(f'paint:{i}' for i in p.halves))}))
