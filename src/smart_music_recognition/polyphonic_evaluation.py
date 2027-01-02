"""Independent, explicitly aligned polyphonic reference scoring.

Voice labels must be mapped by the caller, not optimized against the
candidate under test. MusicXML is a comparator, never assumed ground truth.
All durations/onsets use exact eighth-note units, as in the voice decoder.
"""
from collections import Counter
from dataclasses import dataclass,replace
from fractions import Fraction
import xml.etree.ElementTree as ET
from .pitch_context import Pitch

@dataclass(frozen=True)
class PolyHead:
    staff: int
    pitch: Pitch

    def __post_init__(self):
        if self.staff<1:raise ValueError("invalid staff")

@dataclass(frozen=True)
class PolyEvent:
    voice: str
    onset: Fraction
    duration: Fraction
    heads: tuple[PolyHead,...] = ()
    rest_staff: int | None = None
    grace: bool = False
    written_duration: Fraction | None = None
    slash: bool | None = None
    grace_order: int | None = None

    def __post_init__(self):
        object.__setattr__(self,"onset",Fraction(self.onset))
        object.__setattr__(self,"duration",Fraction(self.duration))
        if not self.voice or self.onset<0 or self.duration<0:raise ValueError("invalid event")
        if self.grace:
            if self.duration or not self.heads or self.rest_staff is not None or self.grace_order is None or self.grace_order<0:
                raise ValueError("grace groups have zero metrical consumption and positive source order")
            if self.written_duration is not None:
                object.__setattr__(self,"written_duration",Fraction(self.written_duration))
                if self.written_duration<=0:raise ValueError("invalid written grace duration")
        elif self.duration<=0 or any(v is not None for v in (self.written_duration,self.slash,self.grace_order)):
            raise ValueError("timed event requires positive duration and no grace metadata")
        if bool(self.heads)==(self.rest_staff is not None):raise ValueError("note or explicit rest required")
        if self.rest_staff is not None and self.rest_staff<1:raise ValueError("invalid rest staff")
        if len(set(self.heads))!=len(self.heads):raise ValueError("duplicate chord head")
        object.__setattr__(self,"heads",tuple(sorted(self.heads,key=lambda h:(h.staff,h.pitch.octave,h.pitch.letter,
                       h.pitch.alter is None,h.pitch.alter or 0))))

@dataclass(frozen=True)
class PolyComparison:
    reference_events: int
    prediction_events: int
    exact_events: int
    missing_events: int
    extra_events: int
    exact_ignoring_voice: int
    reference_note_memberships: int
    prediction_note_memberships: int
    exact_note_memberships: int
    unknown_pitch_events: int

    @property
    def exact_measure(self):return self.missing_events==self.extra_events==0

def compare_polyphonic(reference,prediction):
    """Multiset comparison: chord completeness, onset, duration, staff, voice.

    Missing and extra are unmatched exact events, not claimed edit distance.
    Unknown pitches never match. Voice-agnostic and head membership counts
    make errors in voice identity and chord grouping visible separately.
    """
    r,p=tuple(reference),tuple(prediction)
    def known(e):return all(h.pitch.alter is not None for h in e.heads)
    def key(e,voice=True):return (e.voice if voice else None,e.onset,e.duration,e.heads,e.rest_staff,e.grace,e.written_duration,e.slash,e.grace_order)
    def members(es):
        return Counter((e.voice,e.onset,e.duration,e.grace_order,h) for e in es for h in e.heads if h.pitch.alter is not None)
    def exact(voice):
        return sum((Counter(key(e,voice) for e in r if known(e)) &
                    Counter(key(e,voice) for e in p if known(e))).values())
    n=exact(True)
    return PolyComparison(len(r),len(p),n,len(r)-n,len(p)-n,exact(False),
        sum(len(e.heads) for e in r),sum(len(e.heads) for e in p),sum((members(r)&members(p)).values()),
        sum(not known(e) for e in p))

def musicxml_poly_measure(path,*,part_id,measure_number,voice_map=None):
    """Read an explicit score-partwise part/measure, including backups/chords.

    A voice mapping is supplied independently or original labels are kept.
    Explicit zero-time grace groups are supported. No inferred grace-note timing, implicit rests, microtonal pitches or unpitched
    events. Unsupported input raises instead of silently omitting notes.
    """
    if voice_map is not None and len(set(map(str,voice_map.values())))!=len(voice_map):
        raise ValueError("voice mapping must be one-to-one")
    root=ET.parse(path).getroot()
    for e in root.iter():e.tag=e.tag.rsplit("}",1)[-1]
    if root.tag!="score-partwise":raise ValueError("score-partwise required")
    parts=[p for p in root.findall("part") if p.get("id")==part_id]
    if len(parts)!=1:raise ValueError("reference part not unique")
    measures=parts[0].findall("measure")
    if sum(m.get("number")==str(measure_number) for m in measures)!=1:raise ValueError("reference measure not unique")
    divisions=None
    for m in measures:
        target=m.get("number")==str(measure_number);cursor=Fraction(0);out=[];anchor=None;grace_counts=Counter()
        def duration(e):
            if divisions is None or e.findtext("duration") is None:raise ValueError("missing reference duration")
            d=2*Fraction(e.findtext("duration"))/divisions
            if d<=0:raise ValueError("invalid reference duration")
            return d
        for e in m:
            if e.tag=="attributes" and e.findtext("divisions") is not None:
                divisions=Fraction(e.findtext("divisions"))
                if divisions<=0:raise ValueError("invalid divisions")
            if not target:continue
            if e.tag in ("backup","forward"):
                cursor+=duration(e)*(-1 if e.tag=="backup" else 1);anchor=None
                if cursor<0:raise ValueError("negative reference cursor")
            if e.tag!="note":continue
            grace=e.find("grace")
            written=None;slash=None
            if grace is not None:
                if e.find("duration") is not None or any(k in grace.attrib for k in ("steal-time-previous","steal-time-following","make-time")):
                    raise ValueError("unsupported explicit grace performance timing")
                raw_type=e.findtext("type")
                bases={"whole":8,"half":4,"quarter":2,"eighth":1,"16th":Fraction(1,2),"32nd":Fraction(1,4)}
                if raw_type is not None:
                    if raw_type not in bases or len(e.findall("dot"))>1:raise ValueError("unsupported grace written value")
                    written=Fraction(bases[raw_type])*(Fraction(3,2) if e.find("dot") is not None else 1)
                if grace.get("slash") not in (None,"yes","no"):raise ValueError("invalid grace slash")
                slash=None if grace.get("slash") is None else grace.get("slash")=="yes"
            raw=e.findtext("voice","1")
            if voice_map is not None and raw not in voice_map:raise ValueError("unmapped reference voice")
            voice=str(voice_map[raw]) if voice_map is not None else raw
            staff=int(e.findtext("staff","1"));d=Fraction(0) if grace is not None else duration(e);pitch=e.find("pitch")
            if e.find("rest") is not None:heads=();rest=staff
            elif pitch is not None:
                alter=Fraction(pitch.findtext("alter","0"))
                if alter.denominator!=1:raise ValueError("microtonal reference unsupported")
                heads=(PolyHead(staff,Pitch(pitch.findtext("step"),int(pitch.findtext("octave")),int(alter))),);rest=None
            else:raise ValueError("unsupported reference note")
            if e.find("chord") is not None:
                if anchor is None or not heads or not out[anchor].heads or out[anchor].voice!=voice or out[anchor].duration!=d or out[anchor].grace!=(grace is not None) or out[anchor].written_duration!=written or out[anchor].slash!=slash:
                    raise ValueError("unsupported chord context")
                out[anchor]=replace(out[anchor],heads=out[anchor].heads+heads)
            else:
                order=None
                if grace is not None:
                    order=grace_counts[voice,cursor];grace_counts[voice,cursor]+=1
                out.append(PolyEvent(voice,cursor,d,heads,rest,grace is not None,written,slash,order));anchor=len(out)-1;cursor+=d
        if target:
            for i,g in enumerate(out):
                if g.grace and not any(not a.grace and a.heads and a.voice==g.voice and a.onset==g.onset for a in out[i+1:]):
                    raise ValueError("grace without same-onset timed anchor unsupported")
            return tuple(out)
    raise ValueError("unreachable")
