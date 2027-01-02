"""Independent native accent-side, voice-role and measure-continuity evidence.

Rank exact feasible interpretations without treating engraving conventions as
hard musical rules. Source evidence, structural support, weak historical
priors and rhythm feasibility stay separate. No ranked result is export-ready.
"""
from dataclasses import dataclass
from fractions import Fraction
from statistics import median
from math import isfinite
from .native_score import source_id, resolve_native_parallel
from .glyph_evidence import GlyphMatch

@dataclass(frozen=True)
class AccentAttachment:
    page: int
    operation_id: int
    staff: int
    measure: int
    head_ids: tuple[int,...]
    side: str
    dx: float
    gap: float

@dataclass(frozen=True)
class AccentRead:
    mark: GlyphMatch
    candidates: tuple[AccentAttachment,...]
    @property
    def preferred(self):
        return self.candidates[0] if len(self.candidates)==1 and self.mark.status=="preferred" and self.mark.preferred=="articulation.accent" else None

def associate_whole_accents(marks,stacks,staves,*,page):
    """Attach recognized accents to whole stacks by local centred geometry.

    Search all supplied stacks, including neighboring parts; overlapping
    possibilities are retained. Shape recognition is independent of placement.
    No mark disappearance is negative evidence; this is a bounded candidate.
    """
    marks=tuple(marks);stacks=tuple(stacks)
    if (any(not isinstance(m,GlyphMatch) or m.page!=page for m in marks)
        or len({m.operation_id for m in marks})!=len(marks)
        or any(s.page!=page or not 0<=s.staff<len(staves) for s in stacks)
        or len({k for s in stacks for k in s.head_ids})!=sum(len(s.head_ids) for s in stacks)):
        raise ValueError("distinct same-page marks and stacks required")
    out=[]
    for m in marks:
        if m.preferred!="articulation.accent" and not any(a[0]=="articulation.accent" for a in m.alternatives):continue
        found=[]
        if m.box is not None:
            l,t,r,b=m.box;cx=(l+r)/2
            for st in stacks:
                s=staves[st.staff].spacing;x,y,a,z=st.box
                dx=abs(cx-(x+a)/2)/s
                if dx>.36:continue
                if b<=y:side="above";gap=(y-b)/s
                elif t>=z:side="below";gap=(t-z)/s
                else:continue
                if not .08<=gap<=1.9:continue
                found.append(AccentAttachment(page,m.operation_id,st.staff,st.measure,st.head_ids,side,dx,gap))
        out.append(AccentRead(m,tuple(found)))
    return tuple(out)

@dataclass(frozen=True)
class OpposedAccentPair:
    page: int
    staff: int
    measure: int
    upper_heads: tuple[int,...]
    lower_heads: tuple[int,...]
    above_mark: int
    below_mark: int
    basis: str="separate-stack-accents"

def opposed_accent_pairs(stack_read,accents):
    """Positive evidence for two independently accented adjacent components.

    This does NOT establish simultaneous onset or distinct voices: those
    remain hypotheses. One lone accent cannot establish a separation.
    """
    stacks={s.head_ids:s for s in stack_read.stacks}
    by={};uncertain=set()
    for read in accents:
        p=read.preferred
        if p:by.setdefault(p.head_ids,[]).append(p)
        else:uncertain.update(c.head_ids for c in read.candidates)
    result=[]
    for a,b in stack_read.adjacent_stacks:
        x,y=stacks[a],stacks[b]
        if (x.page,x.staff,x.measure)!=(y.page,y.staff,y.measure):continue
        if max(x.steps)<min(y.steps):u,v=x,y
        elif max(y.steps)<min(x.steps):u,v=y,x
        else:continue
        if u.head_ids in uncertain or v.head_ids in uncertain:continue
        above=by.get(u.head_ids,());below=by.get(v.head_ids,())
        if len(above)!=1 or len(below)!=1 or above[0].side!="above" or below[0].side!="below":continue
        if above[0].operation_id==below[0].operation_id:continue
        result.append(OpposedAccentPair(u.page,u.staff,u.measure,u.head_ids,v.head_ids,above[0].operation_id,below[0].operation_id))
    return tuple(result)

@dataclass(frozen=True)
class VoiceRole:
    voice: str
    part_staff: int
    role: str  # upper, lower
    def __post_init__(self):
        if not self.voice or self.part_staff<1 or self.role not in ("upper","lower"):raise ValueError("explicit voice role required")

@dataclass(frozen=True)
class VoiceBoundary:
    part_id: str
    ordinal: int
    context: str
    last_steps: tuple[tuple[str,int,Fraction],...] # voice, part staff, median step
    reference: str
    def __post_init__(self):
        if (not self.part_id or self.ordinal<1 or not self.context.strip() or not self.reference.strip()
            or len({(v,s) for v,s,_ in self.last_steps})!=len(self.last_steps)
            or any(not v or s<1 or not isfinite(float(p)) for v,s,p in self.last_steps)):
            raise ValueError("independently reviewed preceding voice boundary required")

@dataclass(frozen=True)
class PriorContribution:
    source: str
    voice: str
    kind: str
    value: float
    evidence: tuple[str,...]

@dataclass(frozen=True)
class InterpretationPlan:
    id: str
    events: tuple
    voices: tuple
    columns: tuple[tuple[str,...],...]
    roles: tuple[VoiceRole,...]=()
    grace_links: tuple=()

@dataclass(frozen=True)
class RankedInterpretation:
    plan_id: str
    read: object
    structural_support: int
    visual_pairs: tuple[OpposedAccentPair,...]
    prior_contributions: tuple[PriorContribution,...]

@dataclass(frozen=True)
class InterpretationRead:
    status: str
    candidates: tuple[RankedInterpretation,...]
    preferred: RankedInterpretation|None

def _exact_pair_events(plan,pair):
    by={frozenset(e.head_ids):e for e in plan.events if e.heads}
    u=by.get(frozenset(pair.upper_heads));l=by.get(frozenset(pair.lower_heads))
    if not u or not l or (u.page,u.staff,u.measure)!=(pair.page,pair.staff,pair.measure) or (l.page,l.staff,l.measure)!=(pair.page,pair.staff,pair.measure):return None
    cols={k:i for i,c in enumerate(plan.columns) for k in c}
    if source_id(u) not in cols or cols[source_id(u)]!=cols.get(source_id(l)):return None
    return u,l

def _role_priors(plan,ownership,pairs,boundary,part_id,ordinal,context):
    by={source_id(e):e for e in plan.events};roles={(r.part_staff,r.role):r.voice for r in plan.roles}
    voice_ids={v.id:v for v in plan.voices}
    if (len(roles)!=len(plan.roles) or len({r.voice for r in plan.roles})!=len(plan.roles)
        or any(r.voice not in voice_ids or r.part_staff not in voice_ids[r.voice].staff_numbers for r in plan.roles)):
        raise ValueError("unique scoped role per voice and staff required")
    contributions=[];supported=[]
    def prefer(event,side,kind,evidence,value):
        b=ownership.binding(event);target=roles.get((b.part_staff,side))
        other=roles.get((b.part_staff,"lower" if side=="upper" else "upper"))
        if target and other:
            contributions.extend((PriorContribution(source_id(event),target,kind,value,evidence),
                                  PriorContribution(source_id(event),other,kind,-value,evidence)))
    for p in pairs:
        es=_exact_pair_events(plan,p)
        if es is None:continue
        upper,lower=es
        if ownership.binding(upper).part_id!=part_id or ownership.binding(lower).part_id!=part_id:continue
        supported.append(p)
        marks=(f"glyph:{p.above_mark}",f"glyph:{p.below_mark}")
        prefer(upper,"upper","opposed-accents",marks,.16)
        prefer(lower,"lower","opposed-accents",marks,.16)
    # Stem direction is only a convention in a simultaneous same-staff
    # pair, never a hard voice constraint or a monophonic note label.
    for col in plan.columns:
        if any(k not in by for k in col):raise ValueError("unknown source column")
        es=[by[k] for k in col]
        for i,u in enumerate(es):
            for l in es[i+1:]:
                if (u.page,u.staff,u.measure)!=(l.page,l.staff,l.measure) or not u.heads or not l.heads:continue
                if u.direction=="down" and l.direction=="up":u0,l0=l,u
                elif u.direction=="up" and l.direction=="down":u0,l0=u,l
                else:continue
                if not u0.stem or not l0.stem or u0.stem==l0.stem:continue
                ev=(u0.stem,l0.stem)
                prefer(u0,"upper","opposed-stems",ev,.10);prefer(l0,"lower","opposed-stems",ev,.10)
    # Weak continuity only at first column, from separately reviewed
    # immediately preceding measure in exactly the same staff context.
    # Contribution magnitude is deliberately tiny and separately reported.
    if boundary is not None and (boundary.part_id,boundary.ordinal+1,boundary.context)==(part_id,ordinal,context) and plan.columns:
        for k in plan.columns[0]:
            e=by[k];b=ownership.binding(e)
            if not e.heads:continue
            center=median(h.step for h in e.heads)
            targets=sorted((abs(center-float(x)),v) for v,s,x in boundary.last_steps
                           if s==b.part_staff and v in voice_ids and s in voice_ids[v].staff_numbers)
            if len(targets)>=2 and targets[0][0]+2<=targets[1][0]:
                contributions.append(PriorContribution(k,targets[0][1],"preceding-measure",.025,(boundary.reference,)))
    # Bound accumulated utilities per source/voice; never a probability.
    prior={}
    for c in contributions:
        k=c.source,c.voice
        prior[k]=max(-.25,min(.25,prior.get(k,0.)+c.value))
    return tuple(supported),tuple(contributions),prior

def rank_native_plans(plans,ownership,*,part_id,measure_number,spacing,
                      scope_reference,opposed_pairs=(),boundary=None,ordinal=None,context=None,
                      effective_pitches=None,max_states=4096,max_plans=16):
    """Evaluate every bounded source-preserving plan, retain uncertainty.

    The caller provides all feasible geometry alternatives; no plan may
    remove a source head/rest. Visual separation support is counted per
    independent mark pair, not per event (a split chord cannot win by
    contributing more heads). Prior contributions do not select across
    structural alternatives. Search truncation prevents preference.
    """
    plans=tuple(plans);pairs=tuple(opposed_pairs)
    if not plans or max_plans<1 or not scope_reference.strip() or len({p.id for p in plans})!=len(plans):raise ValueError("distinct scoped plans required")
    if len(plans)>max_plans:return InterpretationRead("candidate-search-truncated",(),None)
    def inventory(plan):
        rows=[((e.page,h.id),(e.staff,e.measure,h)) for e in plan.events for h in e.heads]+[((e.page,e.rest_id),(e.staff,e.measure,e.rest_symbol)) for e in plan.events if e.rest_id is not None]
        if len({k for k,_ in rows})!=len(rows):raise ValueError("plan reuses a physical source")
        return dict(rows)
    inv=inventory(plans[0])
    if not inv or any(inventory(p)!=inv for p in plans):raise ValueError("all hypotheses must retain identical source inventory")
    # Prevent duplicated accent pairs or reused mark IDs from inflating support.
    mark_ids=[(p.page,k) for p in pairs for k in (p.above_mark,p.below_mark)]
    if len(set(mark_ids))!=len(mark_ids):raise ValueError("independent accent pairs required")
    result=[]
    for p in plans:
        supported,contrib,priors=_role_priors(p,ownership,pairs,boundary,part_id,ordinal,context)
        read=resolve_native_parallel(p.events,ownership,part_id=part_id,measure_number=measure_number,
               voices=p.voices,scope_reference=scope_reference,spacing=spacing,columns=p.columns,
               grace_links=p.grace_links,effective_pitches=effective_pitches,max_states=max_states,
               voice_priors=priors,prior_reference="native engraving roles / reviewed continuation",provisional=True)
        result.append(RankedInterpretation(p.id,read,len(supported),supported,contrib))
    rows=tuple(sorted(result,key=lambda r:(-r.structural_support,r.plan_id)))
    if any(r.read.decoder is not None and r.read.decoder.search_truncated for r in rows):
        return InterpretationRead("candidate-search-truncated",rows,None)
    if any(r.read.decoder is None for r in rows):
        # A missing evidence stream is not a mathematically infeasible plan.
        return InterpretationRead("unresolved-alternative-evidence",rows,None)
    feasible=[r for r in rows if r.read.decoder is not None and r.read.decoder.best_complete is not None
              and not r.read.decoder.best_complete.unresolved]
    if not feasible:return InterpretationRead("unresolved",rows,None)
    best=feasible[0]
    if best.read.measure is None or any(r.structural_support==best.structural_support for r in feasible[1:]):
        return InterpretationRead("ambiguous",rows,None)
    return InterpretationRead("preferred-evidence-candidate" if len(feasible)>1 else "unique-feasible-candidate",rows,best)

@dataclass(frozen=True)
class PlanProposals:
    status: str
    plans: tuple[InterpretationPlan,...]

def propose_single_displaced_pair_plans(events,stack_read,ownership,*,part_id,capacity,
                                        spacing,grace_links=()):
    """Bounded structural hypotheses for ONE adjacent whole-stack pair.

    Covers an ordinary sequential interpretation, one displaced merged chord,
    and separately voiced stacks with candidate simultaneity. Other events
    remain intact; no voice count is optimized from reference or duration fit.
    More than one adjacent pair or unsupported merging conservatively abstains.
    """
    from dataclasses import replace
    from .native_score import VoiceSpec,propose_onset_columns
    from .native_ornaments import propose_displaced_onsets
    es=tuple(events);links=tuple(grace_links);cap=Fraction(capacity)
    if not es or cap<=0 or len({source_id(e) for e in es})!=len(es):raise ValueError("valid scoped events required")
    if any(ownership.binding(e).part_id!=part_id for e in es):raise ValueError("one part required")
    by={frozenset(e.head_ids):e for e in es if e.heads}
    adjacent=[(by[frozenset(a)],by[frozenset(b)]) for a,b in stack_read.adjacent_stacks
              if frozenset(a) in by and frozenset(b) in by]
    if len(adjacent)!=1:return PlanProposals("unsupported-adjacency-scope",())
    u,v=adjacent[0];ru,rv=u.rhythm,v.rhythm
    if ((u.page,u.staff,u.measure)!=(v.page,v.staff,v.measure) or u.stem or v.stem
        or ru.basis!="whole-head" or rv.basis!="whole-head"
        or ru.conflicts or rv.conflicts or ru.primary_beams or rv.primary_beams or ru.secondary_beams or rv.secondary_beams or ru.flag_sources or rv.flag_sources
        or (ru.base_options,ru.dots)!=(rv.base_options,rv.dots)
        or len(set(h.step for h in u.heads+v.heads))!=len(u.heads+v.heads)):
        return PlanProposals("unsupported-whole-merge",())
    ids={source_id(u),source_id(v)};grace_ids={g.source for g in links}
    if ids&grace_ids:return PlanProposals("unsupported-grace-stack",())
    scope=ownership.binding(u)
    parts=sorted({b.part_staff for b in ownership.bindings if (b.page,b.system,b.part_id)==(scope.page,scope.system,part_id)})
    if set(parts)!={ownership.binding(e).part_staff for e in es}:
        return PlanProposals("unresolved-staff-coverage",())
    if len(parts)+1>4:return PlanProposals("unsupported-voice-count",())
    ps=scope.part_staff
    normal=tuple(VoiceSpec(str(i),(i,),cap) for i in parts)
    parallel=tuple(VoiceSpec(str(i),(i,),cap) for i in parts if i!=ps)+(VoiceSpec(f"{ps}.upper",(ps,),cap),VoiceSpec(f"{ps}.lower",(ps,),cap))
    roles=(VoiceRole(f"{ps}.upper",ps,"upper"),VoiceRole(f"{ps}.lower",ps,"lower"))
    plain=propose_onset_columns(tuple(e for e in es if source_id(e) not in grace_ids),spacing)
    if plain is None:return PlanProposals("unresolved-onset-geometry",())
    hypotheses=propose_displaced_onsets(es,stack_read,spacing=spacing,excluded_graces=grace_ids)
    if not hypotheses:return PlanProposals("unresolved-onset-hypotheses",())
    merged_rhythm=replace(ru,dot_sources=tuple(sorted(set(ru.dot_sources+rv.dot_sources))),
                         coverage_references=tuple(dict.fromkeys(ru.coverage_references+rv.coverage_references)))
    merged=replace(u,x=min(u.x,v.x),heads=tuple(sorted(u.heads+v.heads,key=lambda h:h.step)),
                   rhythm=merged_rhythm,group_reference="provisional displaced-stack merge")
    merged_es=tuple(e for e in es if source_id(e) not in ids)+(merged,)
    merged_links=tuple(replace(g,anchor=source_id(merged),reference=g.reference+" / provisional merged anchor") if g.anchor in ids else g for g in links)
    events_by_id={source_id(e):e for e in es}
    if any(events_by_id[g.source].x>=merged.x for g in links if g.anchor in ids):
        return PlanProposals("unresolved-merged-grace-anchor",())
    merged_cols=propose_onset_columns(tuple(e for e in merged_es if source_id(e) not in grace_ids),spacing)
    if merged_cols is None:return PlanProposals("unresolved-merged-onsets",())
    plans=[InterpretationPlan("sequential-stacks",es,normal,plain,(),links),
           InterpretationPlan("displaced-merged-chord",merged_es,normal,merged_cols,(),merged_links)]
    for i,h in enumerate(hypotheses):
        plans.append(InterpretationPlan(f"parallel-stacks-{i+1}",es,parallel,h.columns,roles,links))
    return PlanProposals("geometry-hypotheses",tuple(plans))

def reviewed_voice_boundary(measure,*,ordinal,context,reference):
    """Derive a weak continuation anchor from an export-eligible reviewed bar.

    Keep only the last pitched event of each voice, never ornaments or
    inferred rests. Context identifies compatible clef/staff interpretation.
    A provisional result cannot become a reviewed prior.
    """
    from .native_score import validate_part_measure
    validate_part_measure(measure)
    rows=[]
    for voice in measure.voices:
        es=[e for e in measure.events if e.voice==voice.id and e.source.heads]
        if not es:continue
        e=max(es,key=lambda e:e.onset)
        rows.append((voice.id,e.binding.part_staff,Fraction(median(h.step for h in e.source.heads))))
    return VoiceBoundary(measure.part_id,ordinal,context,tuple(rows),reference)

@dataclass(frozen=True)
class VerticalStackPartition:
    source_stacks: tuple[tuple[int,...],...]
    evidence: OpposedAccentPair
    gap_steps: int
    displaced_heads: tuple[int,...]

def propose_vertical_stack_partitions(stack_read,accents):
    """Propose split/extension of a vertically separated, doubly accented stack.

    A unique large diatonic gap plus one independently attached accent on
    each side suggests two components, even when their x-columns coincide.
    One adjacent stack can be allocated only when all its distinct steps
    fit exactly one of the proposed pitch ranges (including a neighboring
    step). A mere pitch gap or a lone accent never suffices.
    """
    by={};uncertain=set()
    for r in accents:
        p=r.preferred
        if p:by.setdefault(p.head_ids,[]).append(p)
        else:uncertain.update(c.head_ids for c in r.candidates)
    lookup={s.head_ids:s for s in stack_read.stacks};result=[]
    for st in stack_read.stacks:
        if st.head_ids in uncertain or len(st.steps)<4:continue
        marks=by.get(st.head_ids,())
        if len(marks)!=2 or {x.side for x in marks}!={"above","below"} or len({x.operation_id for x in marks})!=2:continue
        gaps=[b-a for a,b in zip(st.steps,st.steps[1:])]
        biggest=max(gaps)
        if biggest<4 or gaps.count(biggest)!=1 or biggest-max((x for x in gaps if x!=biggest),default=0)<2:continue
        i=gaps.index(biggest)+1
        if i<2 or len(st.steps)-i<2:continue
        upper=list(zip(st.steps[:i],st.head_ids[:i]));lower=list(zip(st.steps[i:],st.head_ids[i:]))
        neighbor_ids=[b if a==st.head_ids else a for a,b in stack_read.adjacent_stacks if st.head_ids in (a,b)]
        if len(neighbor_ids)>1:continue
        displaced=();sources=(st.head_ids,)
        if neighbor_ids:
            n=lookup[neighbor_ids[0]]
            if (n.page,n.staff,n.measure)!=(st.page,st.staff,st.measure) or n.head_ids in uncertain or by.get(n.head_ids):continue
            def fits(rows):
                steps={x for x,_ in rows}
                return not steps.intersection(n.steps) and all(min(steps)-1<=s<=max(steps)+1 for s in n.steps)
            candidates=(fits(upper),fits(lower))
            if sum(candidates)!=1:continue
            (upper if candidates[0] else lower).extend(zip(n.steps,n.head_ids))
            displaced=n.head_ids;sources+=(n.head_ids,)
        u=tuple(k for _,k in sorted(upper));l=tuple(k for _,k in sorted(lower))
        if max(x for x,_ in upper)>=min(x for x,_ in lower):continue
        a=next(x.operation_id for x in marks if x.side=="above")
        b=next(x.operation_id for x in marks if x.side=="below")
        result.append(VerticalStackPartition(sources,OpposedAccentPair(st.page,st.staff,st.measure,u,l,a,b,
                                "vertical-gap-with-opposed-accents"),biggest,displaced))
    return tuple(result)

def competing_whole_stack_groups(stack_read,accents):
    """Conservative stack split blockers from independent accent readings.

    A competing attachment or multiple positive accent marks on one
    whole stack prevents an automatic conventional grouping. Adjacent
    displaced-stack relations are independently blocked by the caller.
    """
    stacks={s.head_ids for s in stack_read.stacks};by={};blocked=set()
    for r in accents:
        p=r.preferred
        if p is None:
            blocked.update(c.head_ids for c in r.candidates if c.head_ids in stacks)
        elif p.head_ids in stacks:
            by.setdefault(p.head_ids,[]).append(p)
    blocked.update(k for k,marks in by.items() if len(marks)>1)
    return tuple(sorted(blocked))
