"""Positive evidence for stemmed rhythmic slash notation, without invented pitch.

A rhythmic slash is not a pitched oval head, a repeat sign, or a grace
stroke. Reviewed identity, a central staff placement, an independent stem
and exclusive physical scope must all agree. Duration remains unresolved.
"""
from dataclasses import dataclass, replace
from math import isfinite
from .glyph_evidence import GlyphMatch

SLASH_HEADS=frozenset(('notehead.slash','notehead.slash.open'))


@dataclass(frozen=True)
class SlashPlacement:
    scope_id: str
    staff: int
    measure: int
    stem: str
    direction: str
    x: float


@dataclass(frozen=True)
class SlashRead:
    mark: GlyphMatch
    candidates: tuple[SlashPlacement, ...]
    conflict: str | None = None

    @property
    def preferred(self):
        return self.candidates[0] if self.mark.status=='preferred' and len(self.candidates)==1 and self.conflict is None else None


def read_native_slashes(matches, rules, scopes, staves, *, page, document, occupied_stems=()):
    """Retain all corroborated slash/stem placements; no rhythm or pitch claim.

    The caller supplies independent staff geometry and part/measure scopes
    and already owned ordinary stems. No scope or stem is guessed by nearest
    distance, and a shared or structurally claimed rule cannot be reused.
    """
    matches=tuple(matches);rules=tuple(rules);scopes=tuple(scopes)
    if (any(not isinstance(m,GlyphMatch) or m.page!=page or m.occurrence.key.document!=document for m in matches)
            or len({m.operation_id for m in matches})!=len(matches)
            or len({r.source for r in rules})!=len(rules)
            or len({s.id for s in scopes})!=len(scopes)
            or any(s.page!=page or not s.staffs or any(not 0<=i<len(staves) for i in s.staffs) for s in scopes)
            or any(not isfinite(s.spacing) or s.spacing<=0 for s in staves)):
        raise ValueError('distinct same-page evidence and resolved staff scopes required')
    forbidden=set(occupied_stems)|{r for s in scopes for r in s.structural_rules}
    out=[]
    for m in matches:
        if m.preferred not in SLASH_HEADS:continue
        candidates=[]
        if m.status=='preferred' and m.box is not None:
            l,t,r,b=m.box;cx=(l+r)/2;cy=(t+b)/2
            for scope in scopes:
                if not (scope.region[0]<=l<r<=scope.region[2] and scope.region[1]<=t<b<=scope.region[3]):continue
                for i in scope.staffs:
                    sf=staves[i];s=sf.spacing
                    min_width,max_width=(2.0,3.8) if m.preferred=='notehead.slash.open' else (.7,2.4)
                    if not (min_width*s<=r-l<=max_width*s and 1.1*s<=b-t<=3*s
                            and abs(cy-(sf.top+sf.bottom)/2)<=.25*s
                            and sf.left<=l<r<=sf.right
                            and scope.region[0]+.1*s<l<r<scope.region[2]-.1*s):continue
                    for rule in rules:
                        if rule.source in forbidden or not (rule.x1-rule.x0<=.24*s and rule.thickness<=.24*s
                                      and 1.2*s<=rule.y1-rule.y0<=5*s):continue
                        x=(rule.x0+rule.x1)/2
                        # A slash may join a stem at its outer corner, not its
                        # geometric centre (unlike a conventional oval head).
                        # Reject rules that extend outside the same part region.
                        if not (scope.region[0]<=x<=scope.region[2] and
                                scope.region[1]<=rule.y0<rule.y1<=scope.region[3]):continue
                        if abs(x-l)<=.24*s and abs(rule.y0-b)<=.4*s and rule.y1-b>=.95*s:
                            candidates.append(SlashPlacement(scope.id,i,scope.measure,rule.source,'down',cx))
                        if abs(x-r)<=.24*s and abs(rule.y1-t)<=.4*s and t-rule.y0>=.95*s:
                            candidates.append(SlashPlacement(scope.id,i,scope.measure,rule.source,'up',cx))
        out.append(SlashRead(m,tuple(candidates)))
    # A stem that could belong to two separate marks remains unresolved,
    # including when one of the two marks has other competing candidates.
    used={}
    for j,read in enumerate(out):
        for c in read.candidates:used.setdefault(c.stem,set()).add(j)
    for j,read in enumerate(out):
        if any(len(used[c.stem])>1 for c in read.candidates):
            out[j]=replace(read,conflict='competing-slash-stem')
    return tuple(out)


def slash_scope_claims(scope, reads, *, document):
    """Claim only the uniquely placed slash glyph and its independent stem."""
    claims=set()
    for r in reads:
        if r.mark.page!=scope.page or r.mark.occurrence.key.document!=document:
            raise ValueError('slash belongs to another source')
        p=r.preferred
        if p and p.scope_id==scope.id:
            if p.staff not in scope.staffs or p.measure!=scope.measure or p.stem in scope.structural_rules:
                raise ValueError('slash scope differs from positive placement')
            claims.update((f'glyph:{r.mark.operation_id}',p.stem))
    return tuple(sorted(claims))


def slash_articulation_anchors(reads, rules, *, page, document):
    """Let slash anchors compete with ordinary anchors for attached marks.

    These are geometric event anchors only; they do not create pitched
    NativeEvents or establish a written duration.
    """
    from .native_articulations import ArticulationAnchor
    rules=tuple(rules);reads=tuple(reads)
    by={r.source:r for r in rules}
    if (len(by)!=len(rules) or len({r.mark.operation_id for r in reads})!=len(reads)
            or any(r.mark.page!=page or r.mark.occurrence.key.document!=document for r in reads)):
        raise ValueError('unique same-page slash evidence required')
    out=[]
    for r in reads:
        p=r.preferred
        if not p:continue
        stem=by.get(p.stem)
        if stem is None or r.mark.box is None or p.direction not in ('up','down'):
            raise ValueError('missing placed slash stem or box')
        tip=((stem.x0+stem.x1)/2,stem.y0 if p.direction=='up' else stem.y1)
        out.append(ArticulationAnchor(page,p.staff,p.measure,(r.mark.operation_id,),
                                      r.mark.box,p.x,tip,p.direction,"rhythmic-slash"))
    return tuple(out)
