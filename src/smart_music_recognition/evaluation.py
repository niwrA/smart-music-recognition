"""Private-input-compatible comparison of explicitly aligned monophonic measures.

No source music, automatic reference alignment or assumed ground truth. The
caller supplies authorized MusicXML and a confirmed part/measure/staff/voice.
Uncertain candidates may be evaluated but not mistaken for verified readings.
"""
from dataclasses import dataclass
from fractions import Fraction
import xml.etree.ElementTree as ET
from .pitch_context import Pitch,state_pitches


@dataclass(frozen=True)
class Event:
    kind: str
    duration: Fraction
    pitch: Pitch | None

    def __post_init__(self):
        if self.kind not in ("note","rest") or self.duration<=0 or (self.kind=="note")!=(self.pitch is not None):
            raise ValueError("invalid event")


@dataclass(frozen=True)
class Comparison:
    reference_events: int
    prediction_events: int
    exact_events: int
    pitch_matches: int
    duration_matches: int
    substitutions: int
    insertions: int
    deletions: int
    unknown_pitch: int
    # Match indices or None for insertion/deletion. No event material exposed.
    alignment: tuple[tuple[int|None,int|None],...]

    @property
    def exact_measure(self):
        return not (self.substitutions or self.insertions or self.deletions or self.unknown_pitch)


def state_events(state,clef,key=None):
    pitches=state_pitches(state,clef,key)
    return tuple(Event(e.hypothesis.kind,e.hypothesis.duration,p) for e,p in zip(state.events,pitches))


def musicxml_measure(path, *, part_id, measure_number, staff=None, voice=None):
    """Read one explicitly identified reference stream; reject chords/grace.

    Distinct streams are not combined. Divisions may change within a part.
    Standard score-partwise MusicXML only, no network retrieval.
    """
    root=ET.parse(path).getroot()
    # Namespaces from notation exporters are not semantic here.
    for e in root.iter():e.tag=e.tag.rsplit("}",1)[-1]
    if root.tag!="score-partwise":raise ValueError("score-partwise reference required")
    parts=[p for p in root.findall("part") if p.get("id")==part_id]
    if len(parts)!=1:raise ValueError("reference part not unique")
    measures=parts[0].findall("measure")
    if sum(m.get("number")==str(measure_number) for m in measures)!=1:
        raise ValueError("reference measure not unique")
    divisions=None
    for m in measures:
        target=m.get("number")==str(measure_number)
        found=[];streams=set()
        for e in m:
            if e.tag=="attributes" and e.findtext("divisions") is not None:
                divisions=Fraction(e.findtext("divisions"))
                if divisions<=0:raise ValueError("invalid divisions")
            if not target or e.tag!="note":continue
            st=e.findtext("staff","1");vo=e.findtext("voice","1")
            if (staff is not None and st!=str(staff)) or (voice is not None and vo!=str(voice)):continue
            streams.add((st,vo))
            if e.find("chord") is not None or e.find("grace") is not None:
                raise ValueError("unsupported chord/grace reference stream")
            if divisions is None or e.findtext("duration") is None:raise ValueError("missing reference duration")
            duration=2*Fraction(e.findtext("duration"))/divisions
            p=e.find("pitch")
            if e.find("rest") is not None:found.append(Event("rest",duration,None))
            elif p is not None:
                alter=Fraction(p.findtext("alter","0"))
                if alter.denominator!=1:raise ValueError("microtonal reference unsupported")
                found.append(Event("note",duration,Pitch(p.findtext("step"),int(p.findtext("octave")),int(alter))))
            else:raise ValueError("unknown reference note type")
        if target:
            if len(streams)>1:raise ValueError("explicit staff and voice mapping required")
            if not found:raise ValueError("empty reference stream")
            return tuple(found)
    raise ValueError("unreachable")


def compare_events(reference,prediction):
    """Deterministic sequence alignment; exact pitch spelling and duration.

    Each insertion/deletion/substitution costs one. On ties prefer more
    exact events, then more pitch/rhythm matches, then diagonal alignment.
    Unknown alterations are not counted as matches.
    """
    ref=tuple(reference);pred=tuple(prediction);n,m=len(ref),len(pred)
    def pitch(a,b):
        if a.kind!=b.kind:return False
        return a.kind=="rest" or (a.pitch.alter is not None and b.pitch.alter is not None and a.pitch==b.pitch)
    def duration(a,b):return a.kind==b.kind and a.duration==b.duration
    table=[[None]*(m+1) for _ in range(n+1)]
    table[0][0]=((0,0,0,0),())
    for i in range(n+1):
        for j in range(m+1):
            if i==j==0:continue
            options=[]
            if i and j:
                cost,path=table[i-1][j-1];p=pitch(ref[i-1],pred[j-1]);d=duration(ref[i-1],pred[j-1])
                options.append(((cost[0]+int(not(p and d)),cost[1]-int(p and d),cost[2]-int(p),cost[3]-int(d)),path+((i-1,j-1),)))
            if i:
                cost,path=table[i-1][j];options.append(((cost[0]+1,*cost[1:]),path+((i-1,None),)))
            if j:
                cost,path=table[i][j-1];options.append(((cost[0]+1,*cost[1:]),path+((None,j-1),)))
            table[i][j]=min(options,key=lambda x:x[0])
    _,alignment=table[n][m];exact=pm=dm=sub=ins=dele=unknown=0
    for i,j in alignment:
        if j is not None and pred[j].kind=="note" and pred[j].pitch.alter is None:unknown+=1
        if i is None:ins+=1;continue
        if j is None:dele+=1;continue
        p=pitch(ref[i],pred[j]);d=duration(ref[i],pred[j])
        pm+=p;dm+=d;exact+=p and d;sub+=not(p and d)
    return Comparison(n,m,exact,pm,dm,sub,ins,dele,unknown,alignment)
