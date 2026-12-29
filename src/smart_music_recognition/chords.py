"""Conventional shared-stem filled chord evidence, separate from voice decoding.

A chord candidate contains distinct pitch steps and one candidate duration;
simultaneous notes are not flattened into successive monophonic events.
Version 1 handles isolated, unflagged same-side heads (thirds or wider).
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
    def x(self):return round(sum(h.x for h in self.heads)/len(self.heads))

def chord_candidates(image,staff,start,end):
    """Find independent filled heads joined by one independently verified stem.

    A chord hypothesis must explain all heads at that x, with a unique
    direction, one continuous shared stroke and no substantial flag/beam
    near its free tip. Seconds, opposing stems and mixed lengths abstain.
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
    return tuple(out)


@dataclass(frozen=True)
class SharedStemChord:
    """Physical stem/head relationship, deliberately without duration."""
    heads: tuple[Candidate,...]
    stem: FlagEvidence
    stem_coverage: float
    support_boxes: tuple[tuple[int,int,int,int],...]

    @property
    def x(self):return round(sum(h.x for h in self.heads)/len(self.heads))

    def as_chord(self,duration):
        return ChordCandidate(self.heads,self.stem.stem_x,self.stem.stem_tip,
                              self.stem.direction,Fraction(duration),self.stem_coverage,self.support_boxes)


def shared_stem_chords(image,staff,start,end,*,heads=None):
    """Propose disjoint conventional same-side stacks from a physical stem.

    Unlike the isolated-quarter detector, a stack need not own every
    head in an x-column, and a flag/beam does not determine its duration.
    Overlapping ownership is returned separately rather than resolved by
    picking the higher-scoring stack. Seconds and shared heads abstain.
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
    # A far head may appear to have the neighbouring voice's stem when
    # closely spaced head outlines nearly touch. Accept that apparent
    # opposite stroke only when it is accounted for by a disjoint,
    # independently validated stack. Otherwise ownership is uncertain.
    invalid=set()
    for i,c in enumerate(candidates):
        far=c.heads[-1] if c.stem.direction<0 else c.heads[0]
        for d in stems[far]:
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
