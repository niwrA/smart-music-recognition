"""Recognize paired engraved system-group bracket tips, not part identity.

A bracket can group several separately owned instruments. Only a reviewed
tip shape, the actual vertical connecting rule and matching staff endpoints
can authorize a source claim at the physical opening fence.
"""
from dataclasses import dataclass
from math import isfinite
from .glyph_evidence import GlyphMatch

TIPS=frozenset(('structure.bracket.top','structure.bracket.bottom'))

@dataclass(frozen=True)
class GroupBracket:
    document: str
    page: int
    system: int
    first_staff: int
    last_staff: int
    top_id: int
    bottom_id: int
    stroke: str


def read_group_brackets(layout,staves,rules,matches,*,document):
    ms=tuple(matches);rules=tuple(rules)
    if (any(not isinstance(m,GlyphMatch) or m.page!=layout.page or
            m.occurrence.key.document!=document for m in ms)
            or len({m.operation_id for m in ms})!=len(ms)
            or len({r.source for r in rules})!=len(rules)):
        raise ValueError('distinct same-page glyph and rule evidence required')
    idx=tuple(layout.staffs)
    if not idx or len(set(idx))!=len(idx) or any(not 0<=i<len(staves) for i in idx):
        raise ValueError('distinct system staves required')
    candidates=[]
    for a in ms:
        if a.status!='preferred' or a.preferred!='structure.bracket.top' or not a.box:continue
        for b in ms:
            if b.status!='preferred' or b.preferred!='structure.bracket.bottom' or not b.box:continue
            for i in idx:
                sa=staves[i];u=sa.spacing
                if not isfinite(u) or u<=0:raise ValueError('positive staff spacing required')
                l,t,r,d=a.box
                if not (sa.left-2*u<=l<sa.left<r<=sa.left+1.5*u
                        and .6*u<=r-l<=3*u and .4*u<=d-t<=1.8*u
                        and sa.top-.8*u<=d<=sa.top+.15*u):continue
                for j in idx:
                    if j<=i:continue
                    sb=staves[j];L,T,R,D=b.box
                    if (abs(sb.spacing/u-1)>.15 or abs(sb.left-sa.left)>.2*u
                        or not (sb.left-2*u<=L<sb.left<R<=sb.left+1.5*u
                        and .6*u<=R-L<=3*u and .4*u<=D-T<=1.8*u
                        and sb.bottom-.15*u<=T<=sb.bottom+.8*u)
                        or abs(L-l)>.2*u or abs(R-r)>.2*u):continue
                    strokes=[q for q in rules if
                             abs(q.x1-q.x0)<=.12*u and .25*u<=q.thickness<=.8*u
                             and l<=q.x0<=min(r,sa.left-.15*u)
                             and abs(q.y0-d)<=.15*u and abs(q.y1-T)<=.15*u]
                    if len(strokes)==1:
                        candidates.append(GroupBracket(document,layout.page,layout.index,i,j,
                                                       a.operation_id,b.operation_id,strokes[0].source))
    from collections import Counter
    glyphs=Counter(k for c in candidates for k in (c.top_id,c.bottom_id))
    strokes=Counter(c.stroke for c in candidates)
    return tuple(c for c in candidates if glyphs[c.top_id]==glyphs[c.bottom_id]==strokes[c.stroke]==1)


def group_bracket_scope_claims(scope,brackets,*,document):
    """Claim only the two actual tips in their own opening scopes.

    No grouping assignment or permission to discard rhythmic ink follows.
    The bracket shaft lies outside the measure; ordinary layout accounting
    still owns independently observed barlines and staff lines.
    """
    if any(c.document!=document or c.page!=scope.page for c in brackets):
        raise ValueError('exact source page required')
    if scope.measure!=0:return ()
    return tuple(sorted({f'glyph:{k}' for c in brackets if c.system==scope.system
                         for s,k in ((c.first_staff,c.top_id),(c.last_staff,c.bottom_id))
                         if s in scope.staffs}))
