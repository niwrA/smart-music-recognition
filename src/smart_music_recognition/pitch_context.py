"""Bounded key-signature evidence and explicit clef-relative pitch mapping.

A caller confirms the header interval and the clef. A blank candidate region
is not an assertion that the whole score is in C major. Naturals/cancellations,
mixed signatures, ambiguous glyphs and unconfirmed openings abstain.
"""
from dataclasses import dataclass
import numpy as np
from .vision import _ink, _runs
from .marks import Mark, _accidentals

LETTERS="CDEFGAB"
TOP={"treble-clef":5*7+3,"bass-clef":3*7+5}
SHARPS="FCGDAEB";FLATS="BEADGCF"
ALTER={"sharp":1,"flat":-1,"natural":0,"double_sharp":2,"double_flat":-2}


@dataclass(frozen=True)
class Pitch:
    letter: str
    octave: int
    alter: int | None

    def __post_init__(self):
        if self.letter not in LETTERS or len(self.letter)!=1 or not isinstance(self.octave,int) or (self.alter is not None and not isinstance(self.alter,int)):
            raise ValueError("invalid spelled pitch")

    @property
    def midi(self):
        if self.alter is None:return None
        return 12*(self.octave+1)+(0,2,4,5,7,9,11)[LETTERS.index(self.letter)]+self.alter


@dataclass(frozen=True)
class KeySignature:
    fifths: int
    marks: tuple[Mark,...] = ()
    steps: tuple[int,...] = ()

    def __post_init__(self):
        if not isinstance(self.fifths,int) or not -7<=self.fifths<=7:
            raise ValueError("invalid signature fifths")

    def alteration(self,letter):
        if self.fifths>0:return int(letter in SHARPS[:self.fifths])
        if self.fifths<0:return -int(letter in FLATS[:-self.fifths])
        return 0


@dataclass(frozen=True)
class KeyRead:
    status: str
    candidates: tuple[KeySignature,...]
    unexplained_groups: tuple[tuple[int,int,int,int],...]
    evidence: tuple[Mark,...]


def staff_pitch(clef,step,key=None,accidental=None):
    """Map a lattice step to a spelled pitch; leave unknown alteration unknown."""
    if clef not in TOP:raise ValueError("unsupported clef")
    if not isinstance(step,int):raise ValueError("integer staff step required")
    octave,letter=divmod(TOP[clef]-step,7);letter=LETTERS[letter]
    if accidental is not None:
        if accidental not in ALTER:raise ValueError("unsupported accidental")
        alter=ALTER[accidental]
    else:alter=key.alteration(letter) if key is not None else None
    return Pitch(letter,octave,alter)


def state_pitches(state,clef,key=None):
    """Use measure-scoped explicit alterations before the confirmed signature.

    The decoder already propagates explicit accidentals by absolute lattice
    step within its measure. The caller must reset at barlines and handle ties
    across bars separately. Rest slots remain None.
    """
    return tuple(staff_pitch(clef,e.hypothesis.step,key,e.effective_accidental)
                 if e.hypothesis.kind=="note" else None for e in state.events)


def read_key_signature(image,staff,start,end,clef):
    if clef not in TOP or not staff.left<=start<end<=staff.right+1:
        raise ValueError("invalid confirmed header interval or clef")
    ink=_ink(image);s=staff.spacing;y0=max(staff.crop[1],round(staff.lines_y[0]-2*s))
    y1=min(staff.crop[3],round(staff.lines_y[-1]+2*s)+1)
    if s<8:return KeyRead("unresolved",(),(),())
    local=ink[y0:y1,start:end].copy();valid=np.ones_like(local,bool)
    for line in staff.lines_y:
        for y in range(max(y0,round(line-.13*s)),min(y1,round(line+.13*s)+1)):
            if ink[y,staff.left:staff.right+1].mean()>=.65:valid[y-y0]=False
    local &= valid
    runs=_runs(np.flatnonzero(local.any(0)));groups=[]
    for r in runs:
        l,b=int(r[0]),int(r[-1])+1
        if groups and l-groups[-1][1]<=.19*s:groups[-1]=(groups[-1][0],b)
        else:groups.append((l,b))
    if not groups:return KeyRead("blank-region-candidate",(KeySignature(0),),(),())
    boxes=[]
    for l,b in groups:
        ys=np.where(local[:,l:b])[0]
        boxes.append((start+l,y0+int(ys.min()),start+b,y0+int(ys.max())+1))
    candidates=[];all_evidence=[]
    if not 1<=len(groups)<=7 or any(not .18*s<=b-l<=1.55*s for l,b in groups):
        return KeyRead("unresolved",(),tuple(boxes),())
    # Evaluate both complete ordered signature hypotheses, not isolated
    # shape labels. A staff pitch class must be correct for each position.
    for sign,order in ((1,SHARPS),(-1,FLATS)):
        marks=[];steps=[];ok=True
        for index,(l,b) in enumerate(groups):
            group=local[:,l:b];v=valid[:,l:b]
            pad=round(2*s)
            r=np.pad(group,pad);v=np.pad(v,pad,constant_values=False)
            cx=start+(l+b-1)/2
            xs=range(round(cx-.28*s),round(cx+.28*s)+1,max(1,round(.08*s)))
            possible=[k for k in range(-1,10) if staff_pitch(clef,k).letter==order[index]]
            found=[]
            for step in possible:
                cy=round(staff.lines_y[0]+step*s/2)
                ys=range(round(cy-.12*s),round(cy+.12*s)+1,max(1,round(.08*s)))
                # Model padding outside this glyph is known blank within
                # the header, but not outside the original observation band.
                vv=np.ones_like(r,bool)
                vv[pad:pad+v.shape[0]-2*pad,pad:pad+v.shape[1]-2*pad]=v[pad:-pad,pad:-pad]
                for line in staff.lines_y:
                    for yy in range(max(y0,round(line-.13*s)),min(y1,round(line+.13*s)+1)):
                        if ink[yy,staff.left:staff.right+1].mean()>=.65:vv[yy-y0+pad]=False
                vv[:pad]=False;vv[-pad:]=False
                source_left=start+l-pad
                if source_left<start:vv[:,:start-source_left]=False
                source_right=source_left+vv.shape[1]
                if source_right>end:vv[:,end-source_left:]=False
                choices=_accidentals(r,vv,start+l-pad,y0-pad,round(cx),cy,s,centers_x=xs,centers_y=ys)
                all_evidence.extend(choices)
                desired="accidental.sharp" if sign>0 else "accidental.flat"
                if choices and choices[0].symbol==desired and choices[0].score>=.86 and (len(choices)==1 or choices[0].score-choices[1].score>=.055):
                    found.append((choices[0],step))
            if len(found)!=1:ok=False;break
            m,k=found[0];marks.append(m);steps.append(k)
        if ok:candidates.append(KeySignature(sign*len(marks),tuple(marks),tuple(steps)))
    status="candidate" if len(candidates)==1 else "ambiguous" if candidates else "unresolved"
    return KeyRead(status,tuple(candidates),() if len(candidates)==1 else tuple(boxes),tuple(all_evidence))


@dataclass(frozen=True)
class HeaderContext:
    status: str
    clef: str | None
    key: KeyRead | None
    meter: object | None
    event_start: int | None


def read_header_context(image,staff,opening=None):
    """Seek a supported key sequence followed by an explicit stacked 4/4.

    For subsequent systems without a printed meter the caller must carry a
    previously confirmed context. This API never guesses a header boundary.
    """
    from .opening import locate_opening, _meter, _masked, _groups, _box
    o=opening if opening is not None else locate_opening(image,staff)
    if o.clef is None or o.header_search_from_x is None:
        return HeaderContext("unresolved-clef",None,None,None,None)
    clef=o.clef.kind;start=o.header_search_from_x;s=staff.spacing
    ink=_ink(image)
    limit=min(staff.right+1,round(start+16*s),
              round(o.first_filled_head.x-.85*s) if o.first_filled_head else staff.right+1)
    meters=[]
    if o.meter:meters.append(o.meter)
    if limit>start:
        y0=max(staff.crop[1],round(staff.lines_y[0]-1.5*s))
        y1=min(staff.crop[3],round(staff.lines_y[-1]+1.5*s)+1)
        local=_masked(ink,staff,(start,y0,limit,y1))
        for g in _groups(local,s,bridge=.18):
            end=_box(local,g,start,y0)[2]
            if end>=limit:continue
            m=_meter(ink,staff,end,min(limit,round(end+4*s)))
            if m and not any(q.box==m.box for q in meters):meters.append(m)
    supported=[]
    for meter in meters:
        if meter.box[0]<=start:continue
        key=read_key_signature(image,staff,start,meter.box[0],clef)
        if key.status in ("candidate","blank-region-candidate"):
            supported.append((key,meter))
    if len(supported)!=1:return HeaderContext("unresolved-header",clef,None,None,None)
    key,meter=supported[0]
    return HeaderContext("candidate",clef,key,meter,meter.box[2])
