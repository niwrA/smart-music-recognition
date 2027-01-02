"""Bounded cross-staff full-beam evidence and independent accompaniment.

A staff is a pitch coordinate system, not a voice identity. Only
independently detected filled heads and continuous stems ending in the
inter-staff gap can participate. An observed beam validates membership;
measure capacity does not invent a link or a rest.
"""
from dataclasses import dataclass,replace
from fractions import Fraction
import numpy as np
from .vision import _ink,_runs,filled_head_candidates,Candidate
from .measure_evidence import stem_evidence,FlagEvidence
from .hollow_heads import hollow_head_candidates,HollowHead
from .voice_assignment import VisualEvent,onset_layouts
from .measure_reader import _ink_windows,_residual,Evidence
from .voice_model import Head,EventHypothesis,EventObservation,OnsetColumn,VoiceResult,decode_voices

@dataclass(frozen=True)
class InwardStem:
    x: int
    y: int
    stem_x: int
    stem_tip: int
    direction: int

    @property
    def stem_span(self):return min(self.y,self.stem_tip),max(self.y,self.stem_tip)+1

@dataclass(frozen=True)
class CrossStaffStem:
    staff: int
    head: Candidate
    stem: InwardStem

@dataclass(frozen=True)
class CrossStaffBeam:
    members: tuple[CrossStaffStem,...]
    coverage: tuple[float,...]
    support_boxes: tuple[tuple[int,int,int,int],...]
    stem_counts: tuple[int,...] = ()
    secondary_edges: tuple[str,...] = ()

@dataclass(frozen=True)
class AccompanimentNote:
    staff: int
    head: Candidate
    stem: FlagEvidence
    ring: HollowHead | None
    observation: EventObservation
    support_boxes: tuple[tuple[int,int,int,int],...]

@dataclass(frozen=True)
class CrossStaffRead:
    status: str
    groups: tuple[CrossStaffBeam,...]
    columns: tuple[OnsetColumn,...]
    decoding: VoiceResult | None
    image_issues: tuple[tuple[int,int,str],...]
    accompaniment: tuple[AccompanimentNote,...] = ()
    alternate_decodings: tuple[VoiceResult,...] = ()

def _inward_stem(ink,h,direction,s,top,bottom,start,end):
    # The inter-staff space supplies an expected endpoint region. Measure
    # contiguous strokes from the conventional attachment side, without a
    # global minimum density over an assumed 3.85-space stem length.
    cx=h.x-direction*.52*s
    xs=range(max(start,round(cx-.24*s)),min(end,round(cx+.24*s)+1))
    candidates={}
    limit=round(bottom-.2*s) if direction>0 else round(top+.2*s)
    ys=np.arange(h.y,limit+direction,direction)
    for x in xs:
        patch=ink[ys,x];runs=_runs(np.flatnonzero(patch))
        if not runs or runs[0][0]>max(1,round(.08*s)):continue
        run=runs[0];tip=int(ys[run[-1]])
        if not 1.8*s<=abs(tip-h.y)<=5.5*s or not top+.2*s<tip<bottom-.2*s:continue
        candidates[x]=tip
    strokes=_runs(np.array(sorted(candidates),dtype=int))
    if len(strokes)!=1 or len(strokes[0])>.30*s+1:return None
    x=int(min(strokes[0],key=lambda x:(-abs(candidates[x]-h.y),abs(x-cx))))
    return InwardStem(h.x,h.y,x,candidates[x],direction)


@dataclass(frozen=True)
class BeamLink:
    centres: tuple[float,float]
    coverage: float
    secondary: tuple[int,...]  # endpoints supported by a second stripe
    boxes: tuple[tuple[int,int,int,int],...]
    secondary_edge: str
    tip_supported: tuple[bool,bool]


def _links(ink,a,b,s,top,bottom):
    """Independent primary/secondary band hypotheses between two stems.

    A stem can terminate at the primary stripe or at a secondary stripe
    farther from its head. Test both geometries, rather than assuming
    opposite-direction tips all lie on the same side of one beam.
    """
    a,b=a.stem,b.stem
    if not 1.15*s<=b.x-a.x<=7*s or not 1.05*s<=b.stem_x-a.stem_x<=8*s:return ()
    ya=a.stem_tip-a.direction*.16*s;yb=b.stem_tip-b.direction*.16*s
    xs=np.arange(a.stem_x,b.stem_x+1)
    interior=(xs>a.stem_x+.25*s)&(xs<b.stem_x-.25*s)
    if not interior.any():return ()
    out=[]
    def attaches(d,y):
        return d.stem_span[0]-.20*s<=y<=d.stem_span[1]+.20*s
    for ca in (ya,ya-a.direction*.65*s):
        for cb in (yb,yb-b.direction*.65*s):
            if abs(cb-ca)>.30*(b.stem_x-a.stem_x):continue
            ys=np.linspace(ca,cb,len(xs))
            if min(ys)<top+.3*s or max(ys)>bottom-.3*s:continue
            def hits(offset,wide=.17):
                bits=[]
                for x,y in zip(xs,ys+offset*s):
                    lo=max(0,round(y-wide*s));hi=min(len(ink),round(y+wide*s)+1)
                    bits.append(int(ink[lo:hi,x].sum())>=max(2,round(.16*s)))
                return np.array(bits,bool)
            def band(offset):return float(hits(offset)[interior].mean())
            score,offset=max(((band(o),o) for o in (-.08,0,.08)),key=lambda t:(t[0],-abs(t[1])))
            if score<.86 or not attaches(a,ca+offset*s) or not attaches(b,cb+offset*s):continue
            def gap(o):
                bits=[]
                for x,y in zip(xs,ys+(offset+o)*s):
                    lo=max(0,round(y-.08*s));hi=min(len(ink),round(y+.08*s)+1)
                    bits.append(bool(ink[lo:hi,x].any()))
                return np.array(bits,bool)
            second=[]
            for side in (-1,1):
                quality,off=max(((band(offset+side*v),side*v) for v in (.58,.65,.73,.80)),key=lambda t:t[0])
                if quality>=.86 and gap(off/2)[interior].mean()<=.35:
                    if not attaches(a,ca+(offset+off)*s) or not attaches(b,cb+(offset+off)*s):break
                    second.append((quality,off))
                elif quality>.25:break
            else:
                if len(second)>1:continue
                if max(band(offset+v) for v in (-1.35,-1.20,1.20,1.35))>.25:continue
                # Record tip support on this link; a neighbouring link may
                # support the other stripe at a mixed-duration boundary.
                offsets=[offset]+[offset+q[1] for q in second]
                tip_supported=tuple(min(abs(d.stem_tip-d.direction*.16*s-(c+o*s)) for o in offsets)<=.26*s
                                    for d,c in ((a,ca),(b,cb)))
                boxes=tuple((int(x),round(y-.28*s),int(x)+1,round(y+.28*s)+1)
                            for o in offsets for x,y in zip(xs,ys+o*s))
                out.append(BeamLink((ca+offset*s,cb+offset*s),min([score]+[q[0] for q in second]),
                                    (0,1) if second else (),boxes,"link" if second else "none",tip_supported))
    return tuple(out)


def _resolve_links(edges,s):
    # Keep a geometrically consistent primary stripe through the chain.
    # Alternative stripe labels are harmless only when they entail the
    # same durations. Meter never chooses between conflicting durations.
    paths=[()]
    for alternatives in edges:
        paths=[p+(a,) for p in paths for a in alternatives
               if not p or abs(p[-1].centres[1]-a.centres[0])<=.24*s]
        if not paths or len(paths)>128:return None
    paths=[p for p in paths if p[0].tip_supported[0] and p[-1].tip_supported[1]
           and all(a.tip_supported[1] or b.tip_supported[0] for a,b in zip(p,p[1:]))]
    if not paths:return None
    def counts(p):
        cs=[1]*(len(p)+1)
        for i,a in enumerate(p):
            for j in a.secondary:cs[i+j]=2
        return tuple(cs)
    if len({counts(p) for p in paths})!=1:return None
    best=max(paths,key=lambda p:min(a.coverage for a in p))
    return best,counts(best)


def _accompaniment_notes(image,ink,staff,number,start,end,filled):
    """Independent outward, isolated quarter/half note evidence.

    Restrict to the outer half of a staff so inward cross-staff strokes
    are not reinterpreted as accompaniment. No rests, chords or flags.
    """
    s=staff.spacing;direction=-1 if number==1 else 1
    def outer(h):return 0<=h.staff_step_from_top<=3 if number==1 else 5<=h.staff_step_from_top<=8
    strong=[h for h in filled if outer(h)]
    # Only look for rings when there is ink in the outer staff region
    # other than the long staff lines (an empty staff is not a rest).
    a=round(staff.lines_y[0]-.65*s) if number==1 else round(staff.lines_y[0]+2.0*s)
    b=round(staff.lines_y[0]+2*s) if number==1 else round(staff.lines_y[-1]+.65*s)
    a=max(0,a);b=min(len(ink),b)
    patch=ink[a:b,start:end].copy()
    for line in staff.lines_y:
        lo=max(0,round(line-.15*s)-a);hi=min(len(patch),round(line+.15*s)+1-a)
        if lo<hi:patch[lo:hi]=False
    rings=[q for q in hollow_head_candidates(image,staff,start,end)
           if outer(q.candidate) and q.stem_supported] if patch.any() else []
    def same(h,q):return abs(h.x-q.candidate.x)<=.55*s and h.staff_step_from_top==q.candidate.staff_step_from_top
    candidates=[(h,None) for h in strong if not any(same(h,q) for q in rings)]
    candidates.extend((q.candidate,q) for q in rings if not any(same(h,q) for h in strong))
    result=[]
    for h,q in candidates:
        ds=stem_evidence(ink,staff,h,start,end)
        if len(ds)!=1 or ds[0].direction!=direction or ds[0].flag_columns_fraction>.20:continue
        d=ds[0];a,b=d.stem_span
        if a<staff.crop[1] or b>staff.crop[3] or ink[a:b,d.stem_x].mean()<.90:continue
        headbox=q.box if q else (round(h.x-.8*s),round(h.y-.6*s),round(h.x+.8*s)+1,round(h.y+.6*s)+1)
        stembox=(round(d.stem_x-.16*s),a,round(d.stem_x+.16*s)+1,b)
        score=h.match_score if q is None else (q.ring_coverage+q.minimum_arc_coverage)/2
        obs=EventObservation(f"accompaniment-{number}-{h.x}-{h.y}",h.x,(EventHypothesis(
            Fraction(4 if q else 2),(Head(number,h.staff_step_from_top),),score,(1,)),))
        result.append(AccompanimentNote(number,h,d,q,obs,(headbox,stembox)))
    return result


def _decode_accompanied(columns,notes,s,capacity):
    # Role labels are local to this candidate: 0 = cross-staff chain,
    # 1 = separately observed outward accompaniment. Not hand identity.
    cross=[replace(c.observations[0],alternatives=tuple(replace(h,eligible_voices=(0,))
               for h in c.observations[0].alternatives)) for c in columns]
    events=[VisualEvent(o,0,(),None) for o in cross]
    events.extend(VisualEvent(n.observation,n.stem.direction,n.support_boxes,n) for n in notes)
    caps=(capacity,capacity)
    if len(events)>32 or any(sum(f.observation.x==e.observation.x for f in events)>2 for e in events):
        return "unsupported-accompaniment-density",tuple(columns),None,()
    def feasible(cols):
        r=decode_voices(cols,caps,require_all=True)
        return r.search_truncated or not r.strongest.unresolved
    layouts,truncated=onset_layouts(events,s,limit=32,feasible=feasible)
    results=[(cols,decode_voices(cols,caps,require_all=True)) for cols in layouts]
    if not results:return "unresolved-accompaniment-onsets",tuple(columns),None,()
    results.sort(key=lambda t:(t[1].best_complete is None,-t[1].strongest.utility))
    cols,r=results[0];others=tuple(q for _,q in results[1:])
    status=r.status
    if truncated or any(q.search_truncated for _,q in results):status="candidate-search-truncated"
    elif any(q.best_complete is not None and q.strongest.events!=r.strongest.events for q in others):
        status="ambiguous-onset-grouping"
    return status,cols,r,others


def read_cross_staff_measure(image,upper,lower,start,end,capacity):
    """Candidate for cross-staff beamed groups with optional independent accompaniment.

    The caller supplies the paired-staff interval and capacity. Full
    coverage of both staff bands and their gap is checked; unrelated
    voices beyond the bounded outward accompaniment, ledger heads, chords, and unsupported marks prevent a clean
    result. No new staff identity is inferred.
    """
    if upper.lines_y[-1]>=lower.lines_y[0] or not max(upper.left,lower.left)<=start<end<=min(upper.right,lower.right)+1:
        raise ValueError("invalid paired staff interval")
    s=(upper.spacing+lower.spacing)/2;ink=_ink(image)
    top,bottom=upper.lines_y[-1],lower.lines_y[0]
    if abs(upper.spacing-lower.spacing)>.12*s or not 2.5*s<=bottom-top<=7.5*s:
        return CrossStaffRead("unsupported-staff-geometry",(),(),None,())
    nodes=[];issues=[];accompaniment=[]
    for number,staff,direction in ((1,upper,1),(2,lower,-1)):
        # Stem evidence can cross the usual mid-gap crop boundary. Head
        # search is still limited to positions within its own staff.
        x0,y0,x1,y1=staff.crop
        expanded=replace(staff,crop=(x0,min(y0,round(top)) if number==2 else y0,
                                     x1,max(y1,round(bottom)+1) if number==1 else y1))
        bounded=replace(staff,left=start,right=end-1)
        heads=[h for h in filled_head_candidates(image,bounded,min_match=.80)
               if 0<=h.staff_step_from_top<=8]
        local_notes=_accompaniment_notes(image,ink,staff,number,start,end,heads)
        accompaniment.extend(local_notes)
        for n in local_notes:
            if _inward_stem(ink,n.head,direction,s,top,bottom,start,end) is not None:
                issues.append((n.head.x,n.head.x+1,"competing-inward-and-outward-stem"))
        for h in heads:
            if any(h==n.head for n in local_notes):continue
            ds=stem_evidence(ink,expanded,h,start,end)
            chosen=_inward_stem(ink,h,direction,s,top,bottom,start,end)
            if chosen is not None and not any(d.direction!=direction for d in ds):
                nodes.append(CrossStaffStem(number,h,chosen))
            else:issues.append((h.x,h.x+1,"unsupported-or-competing-cross-staff-stem"))
    nodes.sort(key=lambda n:(n.head.x,n.head.y))
    groups=[];chain=[];edges=[]
    def finish():
        if len(chain)>=2 and len({n.staff for n in chain})==2 and len(chain)<=12:
            resolved=_resolve_links(edges,s)
            if resolved is None:
                issues.append((chain[0].head.x,chain[-1].head.x+1,"ambiguous-cross-staff-beams"))
                return
            links,counts=resolved
            support=[box for link in links for box in link.boxes]
            for n in chain:
                h=n.head;d=n.stem
                support.extend(((round(h.x-.8*s),round(h.y-.6*s),round(h.x+.8*s)+1,round(h.y+.6*s)+1),
                                (round(d.stem_x-.18*s),d.stem_span[0],round(d.stem_x+.18*s)+1,d.stem_span[1])))
            groups.append(CrossStaffBeam(tuple(chain),tuple(link.coverage for link in links),tuple(support),counts,tuple(link.secondary_edge for link in links)))
        elif chain:
            issues.append((chain[0].head.x,chain[-1].head.x+1,"unresolved-cross-staff-chain"))
    for n in nodes:
        if not chain:chain=[n];continue
        edge=_links(ink,chain[-1],n,s,top,bottom)
        if not edge:
            finish();chain=[n];edges=[]
        else:
            chain.append(n);edges.append(edge)
    finish()
    if not groups:return CrossStaffRead("no-cross-staff-candidate",(),(),None,tuple(issues))
    columns=[];support=[]
    for g in groups:
        gid=f"cross-staff-{g.members[0].head.x}-{g.members[0].head.y}"
        support.extend(g.support_boxes)
        for n,count in zip(g.members,g.stem_counts):
            h=n.head
            o=EventObservation(f"cross-{n.staff}-{h.x}-{h.y}",h.x,(EventHypothesis(
                Fraction(1,2**(count-1)),(Head(n.staff,h.staff_step_from_top),),min(h.match_score,*g.coverage)),),gid)
            columns.append(OnsetColumn(o.x,(o,)))
    for n in accompaniment:support.extend(n.support_boxes)
    if len({n.staff for n in accompaniment})>1:
        issues.append((start,end,"unsupported-multi-staff-accompaniment"))
    # Check the entire pair including the gap. A validated beam cannot
    # hide separate symbols or unsupported residual ink elsewhere.
    y0=max(upper.crop[1],round(upper.lines_y[0]-3.5*s));y1=min(lower.crop[3],round(lower.lines_y[-1]+3.5*s)+1)
    local=ink[y0:y1,start:end].copy()
    for staff in (upper,lower):
        for line in staff.lines_y:
            if ink[round(line),staff.left:staff.right+1].mean()>=.65:
                a=max(0,round(line-.15*s)-y0);b=min(len(local),round(line+.15*s)+1-y0)
                local[a:b,:]=False
    envelope=Evidence("cross-staff",start,(start,y0,end,y1),(),None,tuple(support))
    for a,b in _ink_windows(local,start,s):
        if _residual(local,start,y0,a,b,(envelope,),s)>=max(2,round(.055*s*s)):
            issues.append((a,b,"outside-cross-staff-envelope"))
    columns.sort(key=lambda c:c.x)
    if any(b.x<=a.x for a,b in zip(columns,columns[1:])) or len(columns)>32:
        issues.append((start,end,"unsupported-cross-staff-density"))
        return CrossStaffRead("unresolved-image-evidence",tuple(groups),tuple(columns),None,tuple(issues))
    if accompaniment:
        status,columns,decoding,others=_decode_accompanied(columns,accompaniment,s,capacity)
    else:
        decoding=decode_voices(columns,(capacity,),require_all=True);status=decoding.status;others=()
    return CrossStaffRead("unresolved-image-evidence" if issues else status,
                          tuple(groups),tuple(columns),decoding,tuple(issues),tuple(accompaniment),others)
