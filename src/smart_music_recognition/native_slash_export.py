"""Notation-only diagnostic MusicXML projection of explicitly reviewed slash rhythms.

This is separate from the complete pitched score exporter. It intentionally
does not reconstruct harmonic voicings, synthesize playback, or claim to
export all annotations in the original score.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import lcm
import xml.etree.ElementTree as ET
from .native_export import CLEFS, TYPES, _sub
from .native_slash_rhythm import SlashRhythmScreen
from .pitch_context import staff_pitch


@dataclass(frozen=True)
class SlashExcerptMeasure:
    number: str
    scope: object
    rhythm: SlashRhythmScreen


def slash_rhythm_musicxml_bytes(measures, *, part_id, part_name, clefs, meter, fifths,
                                review_reference):
    """Project complete reviewed slash/rest timing as an explicitly partial excerpt.

    The caller must review source identity, meter, clefs, staff ownership
    and the timeline. Written slash heads have no sounding pitch. Display
    coordinates are the middle staff line; zero dynamics is a playback
    silence hint only, since downstream readers may ignore it.
    """
    measures=tuple(measures);clefs=tuple(clefs)
    if (not measures or not part_id or not part_name or not review_reference.strip()
            or not clefs or any(c not in CLEFS for c in clefs)
            or len(meter)!=2 or any(type(v) is not int or v<=0 for v in meter)
            or type(fifths) is not int or not -7<=fifths<=7
            or len({m.number for m in measures})!=len(measures)
            or any(not isinstance(m.number,str) or not m.number.strip() for m in measures)):
        raise ValueError('explicit reviewed excerpt context required')
    capacity=Fraction(4*meter[0],meter[1]);seen=set();stems=set();documents=set();scope_ids=set();locations=[]
    root=ET.Element('score-partwise',version='4.0')
    identification=_sub(root,'identification')
    misc=_sub(identification,'miscellaneous')
    ET.SubElement(misc,'miscellaneous-field',{'name':'recognition-scope'}).text='notation-only rhythmic slash/rest excerpt; annotations not exported; playback not established'
    parts=_sub(root,'part-list')
    p=_sub(parts,'score-part',id=part_id);_sub(p,'part-name',part_name)
    part=_sub(root,'part',id=part_id)
    for index,m in enumerate(measures):
        scope=m.scope;r=m.rhythm
        if (scope.id in scope_ids or scope.part_id!=part_id or len(scope.staffs)!=len(clefs)
                or len(set(scope.staffs))!=len(scope.staffs)
                or r.status!='unique-ordinary-slash-candidate' or not r.events
                or not any(e.head is not None for e in r.events)):
            raise ValueError('complete explicit slash candidate and physical scope required')
        scope_ids.add(scope.id)
        loc=(scope.page,scope.system,scope.measure)
        if locations and loc<=locations[-1]:raise ValueError('physical source bars reused or out of order')
        locations.append(loc)
        documents.update(e.document for e in r.events)
        if len(documents)!=1:raise ValueError('one exact source PDF required')
        div=lcm(capacity.denominator,*(e.duration.denominator for e in r.events))
        measure=_sub(part,'measure',number=m.number)
        a=_sub(measure,'attributes');_sub(a,'divisions',div)
        if index==0:
            k=_sub(a,'key');_sub(k,'fifths',fifths)
            t=_sub(a,'time');_sub(t,'beats',meter[0]);_sub(t,'beat-type',meter[1])
            _sub(a,'staves',len(clefs))
            for i,c in enumerate(clefs,1):
                q=_sub(a,'clef',number=str(i));sign,line=CLEFS[c];_sub(q,'sign',sign);_sub(q,'line',line)
        if any(e.staff not in scope.staffs or e.scope_id!=scope.id or e.page!=scope.page
               or (e.head is None)==(e.rest is None) or e.onset<0 or e.duration<=0 for e in r.events):
            raise ValueError('source event belongs to another staff or scope')
        for staff_number,(staff,clef) in enumerate(zip(scope.staffs,clefs),1):
            if staff_number>1:
                b=_sub(measure,'backup');_sub(b,'duration',int(capacity*div))
            events=sorted((e for e in r.events if e.staff==staff),key=lambda e:e.onset)
            cursor=Fraction(0)
            for e in events:
                if e.onset!=cursor:raise ValueError('noncontiguous staff timeline')
                glyphs=[e.head if e.head is not None else e.rest]
                if e.flag is not None:glyphs.append(e.flag)
                for g in glyphs:
                    if type(g) is not int or g<1 or (e.document,e.page,g) in seen:
                        raise ValueError('invalid or reused physical glyph')
                    seen.add((e.document,e.page,g))
                if e.head is not None:
                    if (not e.stem or e.direction not in ('up','down') or e.whole_measure_rest
                            or (e.document,e.page,e.stem) in stems
                            or e.duration not in (Fraction(1),Fraction(1,2),Fraction(1,4),Fraction(1,8))
                            or (e.flag is None)!=(e.duration==1)):
                        raise ValueError('unsupported or reused slash stem/duration')
                    stems.add((e.document,e.page,e.stem))
                    note=_sub(measure,'note',dynamics='0')
                    # Middle-line display coordinate, not a sounding pitch.
                    display=staff_pitch(clef,4)
                    u=_sub(note,'unpitched');_sub(u,'display-step',display.letter);_sub(u,'display-octave',display.octave)
                else:
                    if e.stem is not None or e.flag is not None or e.direction is not None:
                        raise ValueError('rest cannot own a stem or flag')
                    if e.whole_measure_rest and (len(events)!=1 or e.duration!=capacity):
                        raise ValueError('full-measure rest must be the sole staff event')
                    note=_sub(measure,'note')
                    _sub(note,'rest',**({'measure':'yes'} if e.whole_measure_rest else {}))
                _sub(note,'duration',int(e.duration*div));_sub(note,'voice',staff_number)
                if not e.whole_measure_rest:
                    if e.duration not in TYPES:raise ValueError('unsupported written slash/rest duration')
                    _sub(note,'type',TYPES[e.duration])
                if e.head is not None:
                    _sub(note,'stem',e.direction);_sub(note,'notehead','slash',filled='yes')
                _sub(note,'staff',staff_number)
                cursor+=e.duration
            if cursor!=capacity:raise ValueError('incomplete staff timeline')
    xml=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    validate_slash_projection(xml,measures,clefs=clefs,capacity=capacity,part_id=part_id)
    return xml


def validate_slash_projection(xml,measures,*,clefs,capacity,part_id):
    """Independently replay serialized XML cursors and compare source events.

    Not a general MusicXML schema validator or renderer. In particular,
    no claim is made that a receiving application honors silent dynamics.
    """
    root=ET.fromstring(xml);measures=tuple(measures);cap=Fraction(capacity)
    parts=root.findall('part')
    if (len(parts)!=1 or parts[0].get('id')!=part_id or root.findall('.//pitch')
            or root.findall('.//midi-instrument') or root.findall('.//instrument')):
        raise ValueError('unexpected pitched or instrument playback semantics')
    bars=parts[0].findall('measure')
    if [q.get('number') for q in bars]!=[m.number for m in measures]:
        raise ValueError('serialized measure scope differs')
    types=dict(zip(('whole','half','quarter','eighth','16th','32nd'),
                   (Fraction(4,2**i) for i in range(6))))
    for bar,m in zip(bars,measures):
        div=int(bar.findtext('attributes/divisions','0'))
        if div<=0:raise ValueError('invalid serialized divisions')
        cursor=Fraction(0);staff=1;rows=[]
        for q in bar:
            if q.tag=='attributes':
                if rows or staff!=1 or cursor:raise ValueError('unexpected attributes')
                continue
            if q.tag=='backup':
                back=Fraction(int(q.findtext('duration')),div)
                if cursor!=cap or back!=cap:raise ValueError('invalid serialized backup')
                staff+=1;cursor-=back;continue
            if q.tag!='note' or staff>len(clefs) or q.findtext('voice')!=str(staff) or q.findtext('staff')!=str(staff):
                raise ValueError('serialized voice or staff differs')
            d=Fraction(int(q.findtext('duration')),div)
            if d<=0:raise ValueError('invalid serialized duration')
            u=q.find('unpitched');rr=q.find('rest');stem=q.findtext('stem');head=q.find('notehead')
            if (u is None)==(rr is None):raise ValueError('expected exactly one rest or slash')
            whole=rr is not None and rr.get('measure')=='yes'
            if u is not None:
                display=staff_pitch(clefs[staff-1],4)
                if (head is None or head.text!='slash' or head.get('filled')!='yes' or q.get('dynamics')!='0'
                        or u.findtext('display-step')!=display.letter or u.findtext('display-octave')!=str(display.octave)
                        or stem not in ('up','down')):
                    raise ValueError('serialized slash notation differs')
            elif head is not None or stem is not None:
                raise ValueError('unintended rest notation')
            if ((whole and (d!=cap or q.find('type') is not None)) or
                    (not whole and types.get(q.findtext('type'))!=d)):
                raise ValueError('serialized written duration differs')
            rows.append((staff,cursor,d,u is not None,stem,whole));cursor+=d
        if staff!=len(clefs) or cursor!=cap:raise ValueError('serialized staff coverage differs')
        expected=sorted((m.scope.staffs.index(e.staff)+1,e.onset,e.duration,e.head is not None,
                         e.direction,e.whole_measure_rest) for e in m.rhythm.events)
        if rows!=expected:raise ValueError('serialized events differ from source candidate')

