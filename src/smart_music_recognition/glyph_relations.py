"""Conservative note-to-glyph relations in one native PDF page.

A recognized symbol's meaning and its attachment are different evidence.
No duration or accidental state is invented when a relation is absent.
"""
from dataclasses import dataclass, replace
from math import isfinite
from typing import Mapping, Sequence
from .glyph_evidence import GlyphMatch
from .vector_notes import PlacedHead
from .vector_evidence import VectorStaff

from .glyph_attachment_profile import FLAGS, ACCIDENTALS, DOT, FrozenAttachmentProfile

SUPPORTED=FLAGS|ACCIDENTALS|{DOT}

@dataclass(frozen=True)
class EventInterval:
    """Independently confirmed body interval, excluding headers/repeats.

    The caller owns the interval provenance. No automatic barline or
    key-signature claim follows from this object.
    """
    left: float
    right: float
    reference: str
    def __post_init__(self):
        if not (isfinite(self.left) and isfinite(self.right) and self.left<self.right
                and self.reference.strip()):
            raise ValueError("confirmed event interval and provenance required")

@dataclass(frozen=True)
class Attachment:
    staff: int
    measure: int|None
    head_ids: tuple[int,...]
    stem: str|None
    # Positive geometric residuals in staff spaces; not probabilities.
    residual_x: float
    residual_y: float
    interval_reference: str|None=None
    anchor_references: tuple[tuple[int,int,int,str],...]=()

@dataclass(frozen=True)
class GlyphRelation:
    mark: GlyphMatch
    candidates: tuple[Attachment,...]
    conflict: str|None=None
    # Retain original local alternatives when a joint source constraint
    # establishes a unique complete chord assignment.
    prior_candidates: tuple[Attachment,...]=()
    resolution: str|None=None

    @property
    def status(self):
        if not self.candidates:return "unresolved"
        if len(self.candidates)!=1 or self.conflict:return "ambiguous"
        return "preferred"

    @property
    def preferred(self):
        return self.candidates[0] if self.status=="preferred" else None


def associate_glyph_marks(matches: Sequence[GlyphMatch], heads: Sequence[PlacedHead],
                          staves: Sequence[VectorStaff], *, page: int,
                          event_intervals: Mapping[int,Sequence[EventInterval]]|None=None,
                          beamed_stems: Sequence[str]=(),
                          attachment_profile: FrozenAttachmentProfile|None=None, scope=None):
    """Attach supported glyphs to independently placed heads/stems.

    Flags need a unique filled-head stem endpoint, with compatible direction
    and extension toward the head. All heads sharing that stem are retained.
    Accidentals and augmentation dots require a confirmed event-body interval
    containing both glyph and head: a header accidental or repeat dot is not
    automatically an event mark. Optional frozen attachment profiles calibrate
    flag tip and accidental ordinate while preserving local geometry guards.
    Conflicts/nearby alternatives abstain.
    """
    intervals={} if event_intervals is None else event_intervals
    if page<1 or any(i<0 or i>=len(staves) for i in intervals):
        raise ValueError("valid page and staff indexes required")
    if any(not isfinite(sf.spacing) or sf.spacing<=0 for sf in staves):
        raise ValueError("positive staff spacing required")
    for bs in intervals.values():
        if any(b.left<a.right for a,b in zip(bs,bs[1:])):
            raise ValueError("event intervals must be sorted and nonoverlapping")
    if any(not isinstance(m,GlyphMatch) or m.page!=page for m in matches):
        raise ValueError("glyph-only matches from one page required")
    if any(not isinstance(h.match,GlyphMatch) or h.match.page!=page for h in heads):
        raise ValueError("glyph-only heads from one page required")
    if len({m.operation_id for m in matches})!=len(matches) or len({h.match.operation_id for h in heads})!=len(heads):
        raise ValueError("distinct native source glyphs required")
    docs={m.occurrence.key.document for m in matches}|{h.match.occurrence.key.document for h in heads}
    if len(docs)>1:raise ValueError("one exact source PDF required")
    if attachment_profile is not None:
        attachment_profile.validate(next(iter(docs),attachment_profile.document),page,scope)
    # Retain competing staff/voice scope when deciding whether a stem can
    # anchor a flag. A shared physical rule cannot choose a direction for us.
    claims={}
    for h in heads:
        for p in h.positions:
            if not 0<=p.staff<len(staves):raise ValueError("unknown staff index")
            for e in p.stems:claims.setdefault(e.rule.source,[]).append((h,p,e))
    stem_groups=[];chord_groups=[]
    for source,rows in claims.items():
        if any(h.position is None or len(p.stems)!=1 or h.match.status!="preferred"
               or h.match.preferred not in ("notehead.filled","notehead.open") for h,p,e in rows):
            continue
        keys={(p.staff,p.measure,e.direction,h.match.preferred) for h,p,e in rows}
        if len(keys)!=1 or len({p.step for h,p,e in rows})!=len(rows):continue
        i,measure,direction,kind=keys.pop()
        ids=tuple(sorted(h.match.operation_id for h,p,e in rows))
        if kind=="notehead.filled":
            stem_groups.append((i,measure,direction,rows[0][2].rule,ids))
        if measure is not None and len(ids)>1:
            chord_groups.append((i,measure,ids))
    relations=[]
    for m in matches:
        if m.preferred not in SUPPORTED or m.status!="preferred":continue
        candidates=[]
        conflict=None
        if m.box is None:
            relations.append(GlyphRelation(m,()));continue
        x,y,a,b=m.box;ox,oy=m.occurrence.origin
        if m.preferred in FLAGS:
            for i,measure,direction,r,ids in stem_groups:
                s=staves[i].spacing
                sx=(r.x0+r.x1)/2;sy=r.y0 if direction=="up" else r.y1
                if not x-.25*s<=sx<=a+.25*s or not y-.25*s<=sy<=b+.25*s:continue
                fit=attachment_profile.fit(m,s,direction,scope=scope) if attachment_profile else None
                if fit and fit.status=="conflicting":
                    conflict="conflicting-anchor-calibration";continue
                calibrated=fit is not None and fit.status=="calibrated"
                ax,ay=(fit.x,fit.y) if calibrated else (ox,oy)
                dx=abs(ax-sx)/s;dy=abs(ay-sy)/s
                inward=(b-sy if direction=="up" else sy-y)/s
                if dx>.22 or dy>.30 or inward<.6:continue
                candidates.append(Attachment(i,measure,ids,r.source,dx,dy,
                                             anchor_references=fit.references if calibrated else ()))
        else:
            for h in heads:
                if h.match.box is None:continue
                for p in h.positions:
                    sf=staves[p.staff];s=sf.spacing
                    l,t,r,z=h.match.box;cx=(l+r)/2;cy=sf.top+p.step*s/2
                    refs=[iv.reference for iv in intervals.get(p.staff,())
                          if iv.left<=min(x,l) and max(a,r)<=iv.right]
                    if len(refs)!=1:continue
                    refs_anchor=()
                    if m.preferred in ACCIDENTALS:
                        max_gap=1.55
                        if (l-a)/s>max_gap and _displaced_whole_accidental_gap(h,p,heads,staves[p.staff],a):
                            max_gap=2.5
                        if not -.18<=(l-a)/s<=max_gap or ox>=cx or not y-.15*s<=cy<=b+.15*s:continue
                        fit=attachment_profile.fit(m,s,None,scope=scope) if attachment_profile else None
                        if fit and fit.status=="conflicting":
                            conflict="conflicting-anchor-calibration";continue
                        calibrated=fit is not None and fit.status=="calibrated"
                        ay=fit.y if calibrated else oy
                        if calibrated:refs_anchor=fit.references
                        dx=(l-a)/s;dy=abs(ay-cy)/s
                        if not -.18<=dx<=max_gap or dy>.20 or ox>=cx or not y-.15*s<=cy<=b+.15*s:continue
                    else:
                        # Augmentation dots lie just to the right of a head.
                        # For a note on a line, neighboring spaces are possible.
                        # Do not use above/below articulation geometry as a dot.
                        dx=(x-r)/s
                        positions=(cy,) if p.step%2 else (cy-.5*s,cy+.5*s)
                        dy=min(abs((y+b)/2-v)/s for v in positions)
                        if not -.08<=dx<=1.2 or dy>.16:continue
                    candidates.append(Attachment(p.staff,p.measure,(h.match.operation_id,),None,abs(dx),dy,refs[0],refs_anchor))
                    if h.position is None:conflict="ambiguous-head-placement"
        candidates=tuple(sorted(candidates,key=lambda c:(c.staff,c.head_ids,c.stem or "")))
        relations.append(GlyphRelation(m,candidates,conflict))
    relations=_resolve_complete_chord_dots(relations,chord_groups)
    # More than one independent mark of the same family on one physical
    # target is unresolved, rather than silently accepting conflicting glyphs.
    owners={}
    for i,rel in enumerate(relations):
        for c in rel.candidates:
            family="flag" if rel.mark.preferred in FLAGS else "accidental" if rel.mark.preferred in ACCIDENTALS else "dot"
            target=(family,c.stem if family=="flag" else c.head_ids)
            owners.setdefault(target,set()).add(i)
    collisions={i for indexes in owners.values() if len(indexes)>1 for i in indexes}
    result=[]
    for i,rel in enumerate(relations):
        conflict="competing-marks" if i in collisions else rel.conflict
        if rel.mark.preferred in FLAGS and any(c.stem in beamed_stems for c in rel.candidates):
            conflict="beam-and-flag"
        result.append(replace(rel,conflict=conflict))
    return tuple(result)


def _resolve_complete_chord_dots(relations,chord_groups):
    """Use only a unique perfect matching of a complete shared-stem chord.

    A dot can occupy a neighboring space of either line head. The event's
    complete one-dot-per-head inventory is a joint constraint, not a local
    nearest-neighbor rule. Keep original candidates for audit; a rival
    outside the chord, missing dot, or multiple perfect matchings abstains.
    """
    out=list(relations)
    for staff,measure,heads in chord_groups:
        ids=set(heads)
        if not 2<=len(ids)<=8:continue
        indexes=[i for i,r in enumerate(relations) if r.mark.preferred==DOT
                 and any(ids.intersection(c.head_ids) for c in r.candidates)]
        if len(indexes)!=len(ids):continue
        choices={}
        for i in indexes:
            r=relations[i]
            if (r.conflict is not None or not r.candidates
                or any(c.staff!=staff or c.measure!=measure or c.stem is not None
                       or len(c.head_ids)!=1 or c.head_ids[0] not in ids
                       for c in r.candidates)
                or len({c.head_ids for c in r.candidates})!=len(r.candidates)):
                break
            choices[i]=r.candidates
        if len(choices)!=len(ids):continue
        order=sorted(indexes,key=lambda i:(len(choices[i]),i))
        solutions=[]
        def search(k,used,selected):
            if len(solutions)>=2:return
            if k==len(order):
                if used==ids:solutions.append(tuple(selected))
                return
            j=order[k]
            for c in choices[j]:
                h=c.head_ids[0]
                if h not in used:search(k+1,used|{h},selected+[(j,c)])
        search(0,set(),[])
        if len(solutions)!=1:continue
        for j,c in solutions[0]:
            r=relations[j]
            if len(r.candidates)>1:
                out[j]=replace(r,candidates=(c,),prior_candidates=r.candidates,
                               resolution="unique-complete-chord-dot-assignment")
    return out


def _displaced_whole_accidental_gap(head,position,heads,staff,mark_right):
    """Allow a longer left gap only across corroborated displaced columns.

    Ordinary horizontal accidental reach is unchanged. The target must
    share the right column of a positively placed adjacent whole-head pair
    with one extended ledger stroke. The mark must be normally adjacent
    to the left column. Pitch ordinate and body guards remain mandatory;
    this is no chord grouping or pitch inference by itself.
    """
    u=staff.spacing
    if (head.match.preferred!="notehead.whole" or head.position is None
            or position.measure is None or head.match.box is None):return False
    peers=[h for h in heads if h.position is not None and
           (h.position.staff,h.position.measure)==(position.staff,position.measure)
           and h.match.preferred=="notehead.whole" and h.match.status=="preferred"
           and h.match.box is not None]
    l=head.match.box[0]
    pairs=[]
    for a in peers:
        if not -.18*u<=a.match.box[0]-mark_right<=.65*u:continue
        for b in peers:
            if (a is b or abs(a.position.step-b.position.step)!=1
                    or abs(b.match.box[0]-l)>.18*u
                    or not -.25*u<=b.match.box[0]-a.match.box[2]<=.3*u):continue
            av={r.source for r in a.position.ledgers if r.x1-r.x0>3.4*u}
            bv={r.source for r in b.position.ledgers if r.x1-r.x0>3.4*u}
            if len(av&bv)==1:pairs.append((a,b))
    return len(pairs)==1
