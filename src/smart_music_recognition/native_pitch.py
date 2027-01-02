"""Scoped native key-signature candidates and measure-local accidental state.

No blank-header or unmarked-note inference without an explicit coverage
reference. Notation grade, source IDs, and pitch spelling stay separate.
"""
from dataclasses import dataclass, replace
from math import isfinite
from .glyph_evidence import GlyphMatch
from .pitch_context import KeySignature, Pitch, SHARPS, FLATS, TOP, ALTER, staff_pitch
from .glyph_attachment_profile import FrozenAttachmentProfile

@dataclass(frozen=True)
class SignatureInterval:
    left: float
    right: float
    coverage_reference: str
    def __post_init__(self):
        if not (isfinite(self.left) and isfinite(self.right) and self.left<self.right
                and self.coverage_reference.strip()):
            raise ValueError("confirmed header interval and coverage required")

@dataclass(frozen=True)
class NativeSignatureRead:
    status: str
    key: KeySignature|None
    glyph_ids: tuple[int,...]
    steps: tuple[int,...]
    unresolved_ids: tuple[int,...]
    coverage_reference: str


def read_native_signature(matches,staff,clef,interval,*,page,attachment_profile=None,scope=None):
    """Read a conventional ordered sharp/flat sequence in a confirmed interval.

    Caller confirms complete coverage of the specific key-signature region
    (including otherwise unknown glyphs/paint), distinct from clef, meter
    and event body. Pass all candidate glyph occurrences, not only sharps.
    Mixed and cancellation signatures abstain rather than normalizing.
    """
    matches=tuple(matches);s=staff.spacing
    if clef not in TOP or page<1 or not isfinite(s) or s<=0 or not staff.left<=interval.left<interval.right<=staff.right:
        raise ValueError("confirmed clef, staff and header interval required")
    if any(not isinstance(m,GlyphMatch) or m.page!=page for m in matches) or len({m.operation_id for m in matches})!=len(matches):
        raise ValueError("distinct native glyphs on one page required")
    docs={m.occurrence.key.document for m in matches}
    if len(docs)>1:raise ValueError("one exact source PDF required")
    if attachment_profile is not None:
        attachment_profile.validate(next(iter(docs),attachment_profile.document),page,scope)
    local=[]
    for m in matches:
        ox,oy=m.occurrence.origin
        l,t,r,b=m.box if m.box is not None else (ox,oy,ox,oy)
        # Header symbols may protrude above/below the staff but belong to
        # this staff only when their ordinate lies in its expected band.
        if r<interval.left or l>interval.right or oy<staff.top-1.0*s or oy>staff.bottom+1.0*s:continue
        local.append((m,l,r))
    local.sort(key=lambda q:(q[1],q[0].operation_id))
    ids=tuple(m.operation_id for m,_,_ in local)
    def unresolved(steps=()):
        return NativeSignatureRead("unresolved",None,ids,tuple(steps),ids,interval.coverage_reference)
    if not local:return NativeSignatureRead("confirmed-empty-region",KeySignature(0),(),(),(),interval.coverage_reference)
    if len(local)>7:return unresolved()
    labels={m.preferred for m,_,_ in local}
    if labels=={"accidental.sharp"}:order,sign=SHARPS,1
    elif labels=={"accidental.flat"}:order,sign=FLATS,-1
    else:return unresolved()
    steps=[];prior_right=None
    for i,(m,l,r) in enumerate(local):
        if m.status!="preferred" or m.box is None or l<interval.left or r>interval.right:return unresolved(steps)
        if prior_right is not None and not -.15*s<=l-prior_right<=2.0*s:return unresolved(steps)
        prior_right=r
        y=m.occurrence.origin[1]
        if attachment_profile is not None:
            fit=attachment_profile.fit(m,s,None,scope=scope)
            if fit.status=="conflicting":return unresolved(steps)
            if fit.status=="calibrated":y=fit.y
        q=2*(y-staff.top)/s;step=round(q)
        if not -2<=step<=10 or abs(q-step)>.30 or staff_pitch(clef,step).letter!=order[i]:
            return unresolved(steps)
        if not m.box[1]-.15*s<=y<=m.box[3]+.15*s:return unresolved(steps)
        steps.append(step)
    return NativeSignatureRead("candidate",KeySignature(sign*len(steps)),ids,tuple(steps),(),interval.coverage_reference)


@dataclass(frozen=True)
class EffectivePitch:
    head_id: int
    pitch: Pitch|None
    basis: str
    source_accidentals: tuple[int,...]=()


@dataclass(frozen=True)
class MeasurePitchRead:
    pitches: tuple[EffectivePitch,...]
    scope_reference: str


def apply_native_accidental_state(events,key: KeySignature|None,*,scope_reference):
    """Resolve conventional octave-local state in one reviewed ordered staff measure.

    Caller confirms complete accidental evidence and onset order. An absent
    key is unknown, not zero. Conflicting explicit marks invalidate the
    affected pitch state until another unambiguous explicit mark. No ties,
    cross-bar carry, cross-staff or multi-voice simultaneity inference.
    """
    events=tuple(events)
    if (not events or not scope_reference.strip() or events[0].measure is None
            or len({(e.page,e.staff,e.measure) for e in events})!=1
            or any(b.x<=a.x for a,b in zip(events,events[1:]))
            or len({h.id for e in events for h in e.heads})!=sum(len(e.heads) for e in events)):
        raise ValueError("confirmed one staff, measure and event order required")
    if key is not None and not isinstance(key,KeySignature):raise ValueError("confirmed key signature or None required")
    state={};result=[];unscoped=False
    for e in events:
        # Without a pitch coordinate, a visible or competing accidental
        # cannot safely update one particular pitch class.
        if any(h.pitch is None and (h.explicit_accidental or h.accidental_conflict) for h in e.heads):
            unscoped=True;state.clear()
        for h in e.heads:
            if h.pitch is None:
                result.append(EffectivePitch(h.id,None,"unresolved-pitch",h.accidental_sources));continue
            p=h.pitch;slot=(p.letter,p.octave)
            if h.accidental_conflict:
                state[slot]=(None,h.accidental_sources);alter=None;basis="conflicting-accidental";sources=h.accidental_sources
            elif h.explicit_accidental is not None:
                expected=ALTER[h.explicit_accidental]
                if not h.accidental_sources or (p.alter is not None and p.alter!=expected):
                    alter=None;basis="conflicting-accidental";sources=h.accidental_sources
                else:alter=expected;basis="explicit-accidental";sources=h.accidental_sources
                state[slot]=(alter,sources)
            elif slot in state:
                alter,sources=state[slot];basis="measure-accidental" if alter is not None else "unresolved-accidental-state"
            elif not unscoped and key is not None:
                alter=key.alteration(p.letter);sources=();basis="key-signature"
            else:alter=None;sources=();basis="unknown-accidental-state"
            # Caller-pinned contradictory alteration is not silently replaced.
            if p.alter is not None and alter is not None and p.alter!=alter:
                alter=None;basis="conflicting-pinned-pitch";state[slot]=(None,sources)
            result.append(EffectivePitch(h.id,replace(p,alter=alter),basis,sources))
    return MeasurePitchRead(tuple(result),scope_reference)
