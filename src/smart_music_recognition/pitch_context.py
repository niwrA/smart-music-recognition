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
TOP={"treble-clef":5*7+3,"bass-clef":3*7+5,
     "alto-clef":4*7+4,"tenor-clef":4*7+2}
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


def _ordered_flat_geometry(local,valid,start,y0,staff,clef):
    """Alternative evidence channel for narrow or touching engraved flats.

    Consume the complete observed prefix from left to right. A long single
    stem at the expected diatonic step and a right-hand bowl are separately
    necessary; nothing is removed merely because the previous key predicts it.
    Adjacent glyphs may touch in x projection but may not share ink.
    """
    s=staff.spacing
    yy=np.arange(len(local))+y0
    results=[];nodes=0;truncated=False
    def visit(left,marks,steps):
        nonlocal nodes,truncated
        nodes+=1
        if nodes>512 or len(results)>32:
            truncated=True;return
        remaining=np.flatnonzero(local[:,left:].any(0))
        if not len(remaining):
            if marks:results.append(KeySignature(-len(marks),tuple(marks),tuple(steps)))
            return
        if len(marks)==7:return
        a=left+int(remaining[0])
        if marks and a-left>1.3*s:return
        positions=[k for k in range(-1,10) if staff_pitch(clef,k).letter==FLATS[len(marks)]]
        for k in positions:
            cy=staff.lines_y[0]+k*s/2
            upper=(yy>=cy-1.25*s)&(yy<=cy-.65*s)
            lower=(yy>=cy-.55*s)&(yy<=cy+.48*s)
            above=(yy<cy-.65*s)
            outside=(yy<cy-2.0*s)|(yy>cy+1.05*s)
            if upper.sum()<4 or lower.sum()<4:continue
            for b in range(a+max(4,round(.58*s)),min(local.shape[1],a+round(1.20*s))+1):
                g=local[:,a:b];v=valid[:,a:b]
                if not g[:,-1].any() or g[outside].any():continue
                # A continuous left vertical, including across masked rows.
                top_support=(g[upper].sum(0)/np.maximum(1,v[upper].sum(0)))
                stem=np.flatnonzero(top_support>=.80)
                if not len(stem) or stem[0]>1 or stem[-1]>=.34*s or len(stem)>.30*s:continue
                if len(stem)>1 and np.any(np.diff(stem)>1):continue
                edge=int(stem[-1])+1
                if b-a-edge<.35*s:continue
                stemcol=int(stem[0])
                # Meter digits, naturals and sharps have a second upper
                # limb/crossbar. A flat's right bowl is confined near pitch.
                upper_right=int(g[above,edge:].sum())
                if upper_right>max(1,round(.035*s*s)):continue
                lower_rows=np.flatnonzero(v[lower,stemcol])
                if not len(lower_rows) or g[lower,stemcol].sum()/max(1,v[lower,stemcol].sum())<.65:continue
                ys,xs=np.where(g)
                t,z=yy[ys.min()],yy[ys.max()]
                if not cy-1.95*s<=t<=cy-1.1*s or not cy+.36*s<=z<=cy+.98*s:continue
                bowl=g[lower,edge:]
                if bowl.sum()<max(5,.12*s*s) or not bowl[:,-1].any():continue
                # Require the bowl to taper towards the bottom of the stem.
                bottom=(yy>=cy+.53*s)
                if g[bottom,edge+max(1,round(.22*s)):].sum()>max(1,.035*s*s):continue
                # Don't take a narrow fragment of a wider glyph: the next
                # consumed glyph must itself be a valid expected flat.
                box=(start+a,int(t),start+b,int(z)+1)
                m=Mark("accidental.flat",box,.88,start+a,"stem-bowl",None,"ordered-geometry")
                visit(b,marks+[m],steps+[k])
    visit(0,[],[])
    # Multiple equivalent pixel partitions are not conflicting semantics.
    if truncated:return ()
    by={}
    for q in results:
        by.setdefault((q.fifths,q.steps),q)
    return tuple(by.values())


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
        geometric=_ordered_flat_geometry(local,valid,start,y0,staff,clef)
        if len(geometric)==1:return KeyRead("candidate",geometric,(),geometric[0].marks)
        return KeyRead("ambiguous" if geometric else "unresolved",geometric,tuple(boxes),())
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
    if not candidates:
        candidates.extend(_ordered_flat_geometry(local,valid,start,y0,staff,clef))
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
