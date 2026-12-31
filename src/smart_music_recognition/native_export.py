"""Strict MusicXML/MXL projection of resolved owned measures (not OMR guesses)."""
from dataclasses import dataclass
from fractions import Fraction
from math import lcm
from pathlib import Path
from io import BytesIO
import xml.etree.ElementTree as ET
import zipfile
from .native_score import validate_part_measure, source_id
from .pitch_context import TOP
from .native_export_guard import validate_export_source_matrix, verify_native_musicxml, verify_native_mxl

CLEFS={"treble-clef":("G",2),"bass-clef":("F",4),"alto-clef":("C",3),"tenor-clef":("C",4)}
TYPES={Fraction(4):"whole",Fraction(2):"half",Fraction(1):"quarter",
       Fraction(1,2):"eighth",Fraction(1,4):"16th",Fraction(1,8):"32nd"}

@dataclass(frozen=True)
class ExportPart:
    id: str
    name: str
    clefs: tuple[str,...]
    fifths: int
    meter: tuple[int,int]
    measures: tuple
    def __post_init__(self):
        if (not self.id or not self.name or not self.clefs or any(c not in CLEFS for c in self.clefs)
                or not -7<=self.fifths<=7 or len(self.meter)!=2 or min(self.meter)<=0):
            raise ValueError("explicit supported part context required")

def _sub(p,name,value=None,**attrs):
    q=ET.SubElement(p,name,attrs)
    if value is not None:q.text=str(value)
    return q

def musicxml_bytes(parts,*,measure_numbers,expected_part_ids,scope_reference,title=None):
    """Export a complete declared measure matrix; no silent omitted voices.

    Fixed clef/key/meter per part in this increment. A caller must confirm
    the declared matrix is the intended full score, or explicitly a complete
    excerpt. Unknown pitches and partial voice timelines are refused.
    """
    parts=tuple(parts);nums=tuple(map(str,measure_numbers))
    if not parts or not nums or len(set(nums))!=len(nums) or not scope_reference.strip() or len({p.id for p in parts})!=len(parts) or tuple(p.id for p in parts)!=tuple(expected_part_ids):
        raise ValueError("complete declared score scope required")
    validate_export_source_matrix(parts)
    physical=set();physical_staves={};root=ET.Element("score-partwise",version="4.0")
    if title:_sub(root,"movement-title",title)
    pl=_sub(root,"part-list")
    for p in parts:
        q=_sub(pl,"score-part",id=p.id);_sub(q,"part-name",p.name)
    for p in parts:
        if tuple(m.number for m in p.measures)!=nums:raise ValueError("part measure matrix incomplete")
        part=_sub(root,"part",id=p.id)
        for index,m in enumerate(p.measures):
            validate_part_measure(m)
            if m.part_id!=p.id:raise ValueError("part ownership mismatch")
            capacity=Fraction(4*p.meter[0],p.meter[1])
            if any(v.capacity!=capacity for v in m.voices):raise ValueError("unsupported pickup or changing meter")
            for e in m.events+m.graces:
                if e.binding.part_staff>len(p.clefs):raise ValueError("unknown part staff")
                staff_key=(e.binding.page,e.binding.staff)
                owner=(e.binding.part_id,e.binding.part_staff,e.binding.system)
                if staff_key in physical_staves and physical_staves[staff_key]!=owner:
                    raise ValueError("physical staff reused by another part")
                physical_staves[staff_key]=owner
                ids=e.source.head_ids if e.source.heads else (e.source.rest_id,)
                for k in ids:
                    key=(e.source.page,k)
                    if key in physical:raise ValueError("source glyph reused across score")
                    physical.add(key)
            div=lcm(*(e.duration.denominator for e in m.events),capacity.denominator)
            mm=_sub(part,"measure",number=m.number)
            a=_sub(mm,"attributes");_sub(a,"divisions",div)
            if index==0:
                k=_sub(a,"key");_sub(k,"fifths",p.fifths)
                t=_sub(a,"time");_sub(t,"beats",p.meter[0]);_sub(t,"beat-type",p.meter[1])
                _sub(a,"staves",len(p.clefs))
                for i,c in enumerate(p.clefs,1):
                    q=_sub(a,"clef",number=str(i));sign,line=CLEFS[c];_sub(q,"sign",sign);_sub(q,"line",line)
            for vi,v in enumerate(m.voices):
                if vi:
                    back=_sub(mm,"backup");_sub(back,"duration",int(capacity*div))
                for timed in sorted((e for e in m.events if e.voice==v.id),key=lambda e:e.onset):
                    ornaments=sorted((g for g in m.graces if g.link.anchor==source_id(timed.source)),key=lambda g:g.source.x)
                    for e in ornaments+[timed]:
                        _write_event(mm,e,div,v.id)
    xml=ET.tostring(root,encoding="utf-8",xml_declaration=True)
    verify_native_musicxml(xml,parts)
    return xml

def _write_event(mm,e,div,voice):
    grace=hasattr(e,"link")
    duration=e.link.written_duration if grace else e.duration
    whole_rest=e.source.rhythm.basis=="whole-measure-rest"
    typ=None;dots=0
    if not whole_rest:
        choices=[(name,d) for base,name in TYPES.items() for d in (0,1)
                 if base*(Fraction(3,2) if d else 1)==duration]
        if len(choices)!=1:raise ValueError("unsupported written duration")
        typ,dots=choices[0]
    for j,pitch in enumerate(e.pitches or (None,)):
        n=_sub(mm,"note")
        if grace:_sub(n,"grace",slash="yes" if e.link.slash else "no")
        if j:_sub(n,"chord")
        if pitch is None:
            _sub(n,"rest",**({"measure":"yes"} if whole_rest else {}))
        else:
            pitch_xml=_sub(n,"pitch");_sub(pitch_xml,"step",pitch.letter)
            if pitch.alter:_sub(pitch_xml,"alter",pitch.alter)
            _sub(pitch_xml,"octave",pitch.octave)
        if not grace:_sub(n,"duration",int(e.duration*div))
        _sub(n,"voice",voice)
        if typ:_sub(n,"type",typ)
        for _ in range(dots):_sub(n,"dot")
        if pitch is not None and e.source.heads[j].explicit_accidental:
            _sub(n,"accidental",e.source.heads[j].explicit_accidental.replace("double_sharp","double-sharp").replace("double_flat","flat-flat"))
        _sub(n,"staff",e.binding.part_staff)

def write_native_score(path,parts,*,measure_numbers,expected_part_ids,scope_reference,title=None):
    path=Path(path);xml=musicxml_bytes(parts,measure_numbers=measure_numbers,expected_part_ids=expected_part_ids,scope_reference=scope_reference,title=title)
    if path.suffix.lower()==".mxl":
        container=b'<?xml version="1.0" encoding="UTF-8"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="score.musicxml" media-type="application/vnd.recordare.musicxml+xml"/></rootfiles></container>'
        buffer=BytesIO()
        with zipfile.ZipFile(buffer,"w") as z:
            z.writestr("mimetype","application/vnd.recordare.musicxml",compress_type=zipfile.ZIP_STORED)
            z.writestr("META-INF/container.xml",container,compress_type=zipfile.ZIP_DEFLATED)
            z.writestr("score.musicxml",xml,compress_type=zipfile.ZIP_DEFLATED)
        data=buffer.getvalue()
        verify_native_mxl(data,xml)
        path.write_bytes(data)
    elif path.suffix.lower() in (".xml",".musicxml"):path.write_bytes(xml)
    else:raise ValueError("MusicXML or MXL extension required")
