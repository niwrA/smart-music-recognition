"""Conventional shared-stem filled chord evidence, separate from voice decoding.

A chord candidate contains distinct pitch steps and one candidate duration;
simultaneous notes are not flattened into successive monophonic events.
Supports same-side stacks and bounded displaced-second geometry.
"""
from dataclasses import dataclass,replace
from fractions import Fraction
from .vision import Candidate,_ink,filled_head_candidates
from .measure_evidence import FlagEvidence,stem_evidence

@dataclass(frozen=True)
class ChordCandidate:
    heads: tuple[Candidate,...]
    stem_x: int
    stem_tip: int
    direction: int
    duration: Fraction
    stem_coverage: float
    support_boxes: tuple[tuple[int,int,int,int],...]

    @property
    def steps(self):return tuple(h.staff_step_from_top for h in self.heads)
    @property
    def x(self):
        # The conventional head column defines the rhythmic position;
        # displaced heads should not move the onset towards another voice.
        conventional=[h.x for h in self.heads if (h.x-self.stem_x)*self.direction>0]
        xs=conventional or [h.x for h in self.heads]
        return round(sum(xs)/len(xs))

def chord_candidates(image,staff,start,end):
    """Find independent filled heads joined by one independently verified stem.

    A chord hypothesis must explain all heads at that x, with a unique
    direction, one continuous shared stroke and no substantial flag/beam
    near its free tip. Opposing stems and mixed lengths abstain. Displaced seconds use the
    duration-neutral physical relationship below.
    """
    if not staff.left<=start<end<=staff.right+1:raise ValueError("invalid chord region")
    s=staff.spacing
    ink=_ink(image)
    hs=filled_head_candidates(image,replace(staff,left=start,right=end-1),min_match=.80)
    groups=[]
    for h in sorted(hs,key=lambda h:h.x):
        if groups and h.x-groups[-1][0].x<=.55*s:groups[-1].append(h)
        else:groups.append([h])
    out=[]
    for g in groups:
        if not 2<=len(g)<=5:continue
        g=tuple(sorted(g,key=lambda h:h.y))
        if any(b.staff_step_from_top-a.staff_step_from_top<2 for a,b in zip(g,g[1:])):continue
        candidates=[]
        for direction in (-1,1):
            # The head nearest the free tip must itself have a conventional,
            # unflagged stem; the remaining heads must share that exact stroke.
            extreme=g[0] if direction<0 else g[-1]
            stems=stem_evidence(ink,staff,extreme,start,end)
            for stem in stems:
                if stem.direction!=direction or stem.flag_columns_fraction>.20:continue
                sx=stem.stem_x;tip=stem.stem_tip
                if any(abs(sx-(h.x-direction*.52*s))>.28*s for h in g):continue
                far=g[-1] if direction<0 else g[0]
                a,b=sorted((tip,far.y));b+=1
                if a<staff.crop[1] or b>staff.crop[3]:continue
                coverage=float(ink[a:b,sx].mean())
                if coverage<.98:continue
                # A second independently supported stem on the opposite side
                # can indicate a separate voice rather than a chord.
                # Only a stem beyond the outermost head is independent;
                # a stack of closely spaced heads can imitate a short
                # opposite stroke inside the chord itself.
                if any(d.direction!=direction for d in stem_evidence(ink,staff,far,start,end)):continue
                boxes=tuple((round(h.x-.8*s),round(h.y-.6*s),round(h.x+.8*s)+1,round(h.y+.6*s)+1) for h in g)
                stem_box=(round(sx-.15*s),a,round(sx+.15*s)+1,b)
                candidates.append(ChordCandidate(g,sx,tip,direction,Fraction(2),coverage,boxes+(stem_box,)))
        if len(candidates)==1:out.append(candidates[0])
    displaced,_=shared_stem_chords(image,staff,start,end,heads=hs)
    for c in displaced:
        if not _has_displacement(c):continue
        if c.stem.flag_columns_fraction>.20:continue
        if any(h not in c.heads and abs(h.x-c.x)<=1.55*s for h in hs):continue
        out=[q for q in out if not set(q.heads)&set(c.heads)]
        out.append(c.as_chord(2))
    return tuple(sorted(out,key=lambda q:q.x))


@dataclass(frozen=True)
class SharedStemChord:
    """Physical stem/head relationship, deliberately without duration."""
    heads: tuple[Candidate,...]
    stem: FlagEvidence
    stem_coverage: float
    support_boxes: tuple[tuple[int,int,int,int],...]

    @property
    def x(self):return self.as_chord(2).x

    def as_chord(self,duration):
        return ChordCandidate(self.heads,self.stem.stem_x,self.stem.stem_tip,
                              self.stem.direction,Fraction(duration),self.stem_coverage,self.support_boxes)


def shared_stem_chords(image,staff,start,end,*,heads=None):
    """Propose disjoint conventional same-side stacks from a physical stem.

    Unlike the isolated-quarter detector, a stack need not own every
    head in an x-column, and a flag/beam does not determine its duration.
    Overlapping ownership is returned separately rather than resolved by
    picking the higher-scoring stack. Bounded seconds use opposite-side
    attachments with an alternating adjacent-step pattern; shared heads abstain.
    """
    if not staff.left<=start<end<=staff.right+1:raise ValueError("invalid chord region")
    s=staff.spacing;ink=_ink(image)
    hs=tuple(heads) if heads is not None else tuple(filled_head_candidates(
        image,replace(staff,left=start,right=end-1),min_match=.80))
    stems={h:stem_evidence(ink,staff,h,start,end) for h in hs}
    candidates=[]
    for h in hs:
        for stem in stems[h]:
            direction=stem.direction;sx=stem.stem_x;tip=stem.stem_tip
            stack=[h]
            for other in hs:
                if other==h or abs(other.x-h.x)>.55*s:continue
                if (other.y-h.y)*direction>=0:continue
                if abs(sx-(other.x-direction*.52*s))>.28*s:continue
                a,b=sorted((tip,other.y));b+=1
                if a<staff.crop[1] or b>staff.crop[3] or ink[a:b,sx].mean()<.98:continue
                stack.append(other)
            stack=tuple(sorted(stack,key=lambda q:q.y))
            if not 2<=len(stack)<=5:continue
            if any(b.staff_step_from_top-a.staff_step_from_top<2 for a,b in zip(stack,stack[1:])):continue
            # A nearer head on the same stroke means this is a subset,
            # not an independently discovered stem anchor.
            if any(other not in stack and abs(other.x-h.x)<=.55*s and
                   (other.y-h.y)*direction>0 and abs(sx-(other.x-direction*.52*s))<=.28*s and
                   min(tip,h.y)<other.y<max(tip,h.y) and ink[other.y,sx] for other in hs):continue
            far=stack[-1] if direction<0 else stack[0]
            a,b=sorted((tip,far.y));b+=1
            if a<staff.crop[1] or b>staff.crop[3]:continue
            coverage=float(ink[a:b,sx].mean())
            if coverage<.98:continue
            boxes=tuple((round(q.x-.8*s),round(q.y-.6*s),round(q.x+.8*s)+1,round(q.y+.6*s)+1) for q in stack)
            sb=(round(sx-.15*s),a,round(sx+.15*s)+1,b)
            candidates.append(SharedStemChord(stack,stem,coverage,boxes+(sb,)))
    # Only consider weaker head peaks in an already corroborated stroke
    # neighbourhood. They stay out of the global filled-head detector.
    weak=()
    if any((1<=abs(a.staff_step_from_top-b.staff_step_from_top)<=3 and
            .65*s<=abs(a.x-b.x)<=1.4*s) or
           (abs(a.staff_step_from_top-b.staff_step_from_top)==2 and abs(a.x-b.x)<=.55*s)
           for i,a in enumerate(hs) for b in hs[i+1:]):
        weak=tuple(h for h in filled_head_candidates(
            image,replace(staff,left=start,right=end-1),min_match=.74)
            if not any(abs(h.x-q.x)<=.45*s and h.staff_step_from_top==q.staff_step_from_top for q in hs))
    all_heads=hs+weak
    expanded={**stems,**{h:stem_evidence(ink,staff,h,start,end) for h in weak}}
    displaced=_displaced_stacks(ink,staff,all_heads,expanded,strong=frozenset(hs))
    # A verified displaced stack is the maximal supported membership of
    # its stroke, not an alternative to its own same-side subset.
    candidates=[c for c in candidates if not any(
        c.stem.direction==q.stem.direction and abs(c.stem.stem_x-q.stem.stem_x)<=.2*s
        and set(c.heads)<set(q.heads) for q in displaced)]
    candidates.extend(displaced)
    # A far head may appear to have the neighbouring voice's stem when
    # closely spaced head outlines nearly touch. Accept that apparent
    # opposite stroke only when it is accounted for by a disjoint,
    # independently validated stack. Otherwise ownership is uncertain.
    invalid=set()
    for i,c in enumerate(candidates):
        far=c.heads[-1] if c.stem.direction<0 else c.heads[0]
        for d in expanded[far]:
            if d.direction==c.stem.direction:continue
            if not any(j!=i and not set(c.heads)&set(other.heads) and
                       other.stem.direction==d.direction and abs(other.stem.stem_x-d.stem_x)<=.2*s
                       for j,other in enumerate(candidates)):
                invalid.add(i)
    for i,a in enumerate(candidates):
        for j,b in enumerate(candidates[i+1:],i+1):
            if set(a.heads)&set(b.heads):invalid.update((i,j))
    return (tuple(q for i,q in enumerate(candidates) if i not in invalid),
            tuple(q for i,q in enumerate(candidates) if i in invalid))

def _has_displacement(c):
    return any((h.x-c.stem.stem_x)*c.stem.direction<0 for h in c.heads)


def _displaced_stacks(ink,staff,heads,stems,*,strong):
    """Match independently detected heads to both sides of one stroke.

    Search from the farthest conventional head towards the tip. Adjacent
    staff steps alternate sides; a larger interval returns to the ordinary
    side. A competing direction or a missing head is not resolved by rhythm.
    """
    s=staff.spacing;unique={}
    for anchor in heads:
        for stem in stems[anchor]:
            d=stem.direction;sx=stem.stem_x;tip=stem.stem_tip
            stack=[];sides={}
            for h in heads:
                offset=(h.x-sx)*d/s
                if not .30<=abs(offset)<=.80:continue
                if (tip-h.y)*d<1.6*s:continue
                a,b=sorted((tip,h.y));b+=1
                if a<staff.crop[1] or b>staff.crop[3] or ink[a:b,sx].mean()<.98:continue
                stack.append(h);sides[h]=1 if offset>0 else -1
            if not 2<=len(stack)<=5 or -1 not in sides.values():continue
            if len(set(stack)&strong)<2 or not any(h in strong and sides[h]==1 for h in stack):continue
            # Recovery is only for a head immediately adjacent to a strong
            # supported head on the other side, not arbitrary weak peaks.
            if any(not any(q in strong and sides[q]!=sides[h] and
                           abs(q.staff_step_from_top-h.staff_step_from_top)==1 for q in stack)
                   for h in stack if h not in strong):continue
            ordered=sorted(stack,key=lambda h:h.y*d)
            # Direction -1: largest y is farthest; +1: smallest y.
            if sides[ordered[0]]!=1:continue
            expected=1;valid=True
            for prev,h in zip(ordered,ordered[1:]):
                gap=abs(h.staff_step_from_top-prev.staff_step_from_top)
                if gap==0:valid=False;break
                expected=-expected if gap==1 else 1
                if sides[h]!=expected:valid=False;break
            if not valid:continue
            # A displaced head with a separate conventional stem is a
            # competing voice hypothesis, not proof of a shared chord.
            if any(q.direction!=d or abs(q.stem_x-sx)>.2*s
                   for h in stack for q in stems[h]):continue
            # Anchor closest to the tip among conventional heads; otherwise
            # a long stem may be clipped in the local head-conditioned search.
            near=next(h for h in reversed(ordered) if sides[h]==1)
            if anchor!=near:continue
            stack=tuple(sorted(stack,key=lambda h:h.y))
            a,b=sorted((tip,ordered[0].y));b+=1
            boxes=tuple((round(h.x-.8*s),round(h.y-.6*s),round(h.x+.8*s)+1,round(h.y+.6*s)+1) for h in stack)
            sb=(round(sx-.15*s),a,round(sx+.15*s)+1,b)
            c=SharedStemChord(stack,stem,float(ink[a:b,sx].mean()),boxes+(sb,))
            key=(stack,d)
            if key not in unique or stem.stem_tip*d>unique[key].stem.stem_tip*d:unique[key]=c
    return tuple(unique.values())
