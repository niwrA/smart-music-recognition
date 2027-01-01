"""Reviewed bounded voice-per-staff bridge for pitched, slash and tuplet notation.

This is a bounded export contract, not an automatic tuplet recognition claim.
All rows retain physical glyph IDs and staff bindings. The caller must attest
complete source coverage and review pitch/tuplet interpretation independently.
"""
from dataclasses import dataclass, replace
from fractions import Fraction as F
from math import lcm
import xml.etree.ElementTree as ET
from .native_export import CLEFS, TYPES, _sub
from .native_score import StaffOwnership, validate_part_measure
from .native_slash_rhythm import SlashRhythmScreen
from .native_export_guard import verify_native_mxl, _shape, _attribute_shape
from .mxl_container import pack_musicxml
from .pitch_context import staff_pitch
from .native_lyrics import LyricToken
from .native_octave_export import HybridOctaveSpan, plan_octave_export, OctaveDirection


@dataclass(frozen=True)
class HybridEvent:
    staff: int
    glyphs: tuple[int,...]
    written: F
    pitches: tuple = ()
    accidentals: tuple = ()
    slash: bool = False
    stem: str | None = None
    whole_rest: bool = False
    voice: int = 1  # staff-local, one or two independently complete voices
    slash_open: bool = False


@dataclass(frozen=True)
class TupletGroup:
    """Explicit reviewed numeral/ratio and consecutive event membership.

    Supports nonnested groups of a single staff voice; unequal written values
    require an explicitly reviewed subdivision unit. A meter mismatch never creates a group.
    """
    staff: int
    glyphs: tuple[int,...]  # ordered primary glyph of each member
    numeral: int           # separate physical numeral glyph
    actual: int
    normal: int
    reference: str
    bracket: bool = False  # independently reviewed written bracket visibility
    unit: F | None = None  # reviewed written subdivision; required for unequal values


@dataclass(frozen=True)
class HybridMeasure:
    number: str
    document: str
    scope: object
    events: tuple[HybridEvent,...]  # physical order within each staff voice
    tuplets: tuple[TupletGroup,...] = ()
    reference: str = ''
    lyrics: tuple[LyricToken,...] = ()


@dataclass(frozen=True)
class HybridPart:
    id: str
    name: str
    clefs: tuple[str,...]
    fifths: int
    meter: tuple[int,int]
    measures: tuple[HybridMeasure,...]
    octave_spans: tuple[HybridOctaveSpan,...] = ()


def from_slash_candidate(number, scope, rhythm, *, pitches, reference):
    """Adapt a fully screened slash or mixed measure; pitches independently reviewed."""
    if (not isinstance(rhythm,SlashRhythmScreen) or rhythm.status not in
            ('unique-ordinary-slash-candidate','unique-mixed-slash-candidate') or not rhythm.events
            or not reference.strip()):
        raise ValueError('unique screened measure and review required')
    docs={e.document for e in rhythm.events};events=[];used=set();cursor={s:F(0) for s in scope.staffs}
    for e in rhythm.events:
        if (e.scope_id!=scope.id or e.page!=scope.page or e.staff not in cursor
                or e.onset!=cursor[e.staff] or e.duration<=0):
            raise ValueError('source scope or timeline differs')
        cursor[e.staff]+=e.duration
        if e.native is not None:
            n=e.native
            if (e.head is not None or e.rest is not None or n.page!=scope.page or n.staff!=e.staff
                    or n.measure!=scope.measure or n.rhythm.durations!=(e.duration,)
                    or not n.heads or n.rest_id is not None):
                raise ValueError('pitched source conflicts with screened event')
            out=_pitched(n,e.duration,pitches); used.update(n.head_ids)
        elif e.head is not None:
            if (e.rest is not None or e.direction not in ('up','down') or not e.stem
                    or e.slash_open and (e.flag is not None or e.duration!=F(2))
                    or not e.slash_open and e.duration==F(2)):
                raise ValueError('invalid slash source')
            out=HybridEvent(e.staff,(e.head,)+((e.flag,) if e.flag is not None else ()),e.duration,slash=True,stem=e.direction,slash_open=e.slash_open)
        elif e.rest is not None:
            out=HybridEvent(e.staff,(e.rest,),e.duration,whole_rest=e.whole_measure_rest)
        else:raise ValueError('unidentified source event')
        events.append(out)
    if len(docs)!=1 or set(pitches)!=used:raise ValueError('one document and exact reviewed pitch coverage required')
    return HybridMeasure(str(number),docs.pop(),scope,tuple(events),reference=reference)


def _pitched(n,duration,pitches):
    ps=tuple(pitches[h.id] for h in n.heads)
    if any(p is None or p.alter is None or h.pitch is None or h.accidental_conflict or
           (p.letter,p.octave)!=(h.pitch.letter,h.pitch.octave) or
           (h.explicit_accidental is not None and h.pitch.alter!=p.alter)
           for h,p in zip(n.heads,ps)):
        raise ValueError('reviewed pitch conflicts with source geometry')
    ids=n.head_ids+n.rhythm.flag_sources+n.rhythm.dot_sources+tuple(i for h in n.heads for i in h.accidental_sources)
    return HybridEvent(n.staff,ids,F(duration),ps,tuple(h.explicit_accidental for h in n.heads))


def from_pitched_measure(scope,measure,*,document,reference):
    """Adapt an existing strict reviewed pitched measure, limited to one voice/staff."""
    validate_part_measure(measure)
    if (measure.part_id!=scope.part_id or measure.graces or len(measure.voices)!=len(scope.staffs)
            or {v.staff_numbers for v in measure.voices}!={(i,) for i in range(1,len(scope.staffs)+1)}):
        raise ValueError('one reviewed voice per physical staff required')
    events=[]
    for e in sorted(measure.events,key=lambda e:(e.binding.part_staff,e.onset)):
        n=e.source
        if (e.binding.page,e.binding.system,n.measure,e.binding.staff)!=(scope.page,scope.system,scope.measure,scope.staffs[e.binding.part_staff-1]):
            raise ValueError('physical scope differs from owned pitched measure')
        if n.heads:out=_pitched(n,e.duration,dict(zip(n.head_ids,e.pitches)))
        else:out=HybridEvent(n.staff,(n.rest_id,)+n.rhythm.dot_sources,e.duration,whole_rest=n.rhythm.basis=='whole-measure-rest')
        events.append(out)
    return HybridMeasure(measure.number,document,scope,tuple(events),reference=reference)


def _written(d):
    choices=[(name,dots) for base,name in TYPES.items() for dots in (0,1) if base*(F(3,2) if dots else 1)==d]
    if len(choices)!=1:raise ValueError('unsupported written value')
    return choices[0]


def _lyric_anchor(m, token):
    """Match the exact set of independently recognized pitched heads."""
    if (not isinstance(token,LyricToken) or token.document!=m.document
            or token.page!=m.scope.page or token.scope_id!=m.scope.id
            or not token.head_ids or len(set(token.head_ids))!=len(token.head_ids)
            or not token.glyph_ids or len(set(token.glyph_ids))!=len(token.glyph_ids)
            or any(type(i) is not int or i<1 for i in token.head_ids+token.glyph_ids)
            or not isinstance(token.text,str) or not any(c.isalpha() for c in token.text)
            or any(not(c.isalpha() or c in "'’.,!?") for c in token.text)
            or token.syllabic not in (None,'single','begin','middle','end')):
        raise ValueError('invalid scoped literal lyric evidence')
    choices=[e for e in m.events if e.pitches and not e.slash
             and set(e.glyphs[:len(e.pitches)])==set(token.head_ids)]
    return choices[0].glyphs[0] if len(choices)==1 else None


def attach_native_lyric_tokens(m, tokens):
    """Return enriched measure and unresolved tokens; never change its music.

    All tokens must refer to this exact cell. A rejected or competing anchor
    remains explicit; there is no nearest-note reassignment during export.
    """
    if m.lyrics:raise ValueError('measure already has lyric evidence')
    tokens=tuple(tokens);anchors=[_lyric_anchor(m,t) for t in tokens]
    occupied={i for e in m.events for i in e.glyphs}|{g.numeral for g in m.tuplets}
    from collections import Counter
    counts=Counter(i for t in tokens for i in t.glyph_ids)
    accepted=[];unresolved=[]
    for t,a in zip(tokens,anchors):
        if (a is None or anchors.count(a)!=1 or occupied.intersection(t.glyph_ids)
                or any(counts[i]!=1 for i in t.glyph_ids)):
            unresolved.append(t)
        else:accepted.append(t)
    return replace(m,lyrics=tuple(accepted)),tuple(unresolved)


def _lyrics_by_anchor(m):
    result={}
    for t in m.lyrics:
        a=_lyric_anchor(m,t)
        if a is None or a in result:raise ValueError('missing or competing lyric note anchor')
        result[a]=t
    return result


def timing_rows(m,capacity):
    """Validate complete staff-voice timelines, with actual rather than written tuplet time."""
    cap=F(capacity);groups={};source=set();rows=[]
    if not m.reference.strip() or not m.document or not m.number or not m.events or not m.scope.staffs:
        raise ValueError('explicit reviewed complete source measure required')
    for e in m.events:
        if (e.staff not in m.scope.staffs or type(e.voice) is not int or e.voice not in (1,2) or not e.glyphs or any(type(i) is not int or i<1 for i in e.glyphs)
                or len(set(e.glyphs))!=len(e.glyphs) or source.intersection(e.glyphs)
                or e.written<=0 or (e.slash and (e.pitches or e.stem not in ('up','down') or e.whole_rest))
                or (not e.slash and e.stem is not None) or (e.whole_rest and e.pitches)
                or len(e.pitches)!=len(e.accidentals) or len(e.pitches)>len(e.glyphs)
                or any(p.letter not in tuple('ABCDEFG') or type(p.alter) is not int or type(p.octave) is not int for p in e.pitches)
                or any(a not in (None,'sharp','flat','natural','double_sharp','double_flat') for a in e.accidentals)
                or any(a is not None and {'sharp':1,'flat':-1,'natural':0,'double_sharp':2,'double_flat':-2}[a]!=p.alter for a,p in zip(e.accidentals,e.pitches))
                or type(e.slash_open) is not bool or (e.slash_open and (not e.slash or e.written!=F(2)))
                or (e.slash and not e.slash_open and e.written not in (F(1),F(1,2),F(1,4),F(1,8)))):
            raise ValueError('invalid or reused physical source event')
        source.update(e.glyphs)
        if not e.whole_rest:_written(e.written)
    for t in m.tuplets:
        local=[e for e in m.events if e.staff==t.staff]
        anchors=[e for e in local if e.glyphs[0] in t.glyphs]
        voices={e.voice for e in anchors}
        if len(voices)!=1:raise ValueError('tuplet must belong to one physical staff voice')
        local=[e for e in local if e.voice in voices];ids=[e.glyphs[0] for e in local]
        if (not t.reference.strip() or type(t.actual) is not int or type(t.normal) is not int
                or not 2<=t.actual<=9 or not 1<=t.normal<=8 or t.actual==t.normal
                or not 2<=len(t.glyphs)<=18 or len(set(t.glyphs))!=len(t.glyphs) or not set(t.glyphs)<=set(ids)
                or type(t.numeral) is not int or t.numeral<1 or t.numeral in source or type(t.bracket) is not bool):
            raise ValueError('invalid or unevidenced tuplet group')
        first=ids.index(t.glyphs[0]);members=local[first:first+len(t.glyphs)]
        if (tuple(e.glyphs[0] for e in members)!=t.glyphs
                or any(e.whole_rest or e.glyphs[0] in groups for e in members)):
            raise ValueError('noncontiguous or overlapping tuplet')
        if t.unit is None:
            if len(members)!=t.actual or len({e.written for e in members})!=1:
                raise ValueError('unequal written values require a reviewed subdivision unit')
        elif (t.unit not in TYPES or sum((e.written for e in members),F(0))!=t.actual*t.unit):
            raise ValueError('written values do not fill the reviewed subdivision')
        source.add(t.numeral)
        for i,k in enumerate(t.glyphs):groups[k]=(t,i)
    for token in _lyrics_by_anchor(m).values():
        if source.intersection(token.glyph_ids):raise ValueError('reused lyric source glyph')
        source.update(token.glyph_ids)
    for staff in m.scope.staffs:
        es=[e for e in m.events if e.staff==staff]
        voices=sorted({e.voice for e in es})
        if voices not in ([1],[1,2]):raise ValueError('unrepresented or noncanonical staff voices')
        if any(e.whole_rest for e in es) and len(es)!=1:
            raise ValueError('whole rest not sole staff event')
        for voice in voices:
            cursor=F(0)
            for e in (e for e in es if e.voice==voice):
                g=groups.get(e.glyphs[0]);d=F(e.written)
                if g:d*=F(g[0].normal,g[0].actual)
                if e.whole_rest and d!=cap:raise ValueError('whole rest not sole staff event')
                rows.append((staff,cursor,d,e,g));cursor+=d
            if cursor!=cap:raise ValueError('staff capacity not satisfied; no implicit rests or tuplets')
    return tuple(rows),source


def _octave_direction(bar,direction):
    q=_sub(bar,'direction',placement=direction.placement)
    _sub(_sub(q,'direction-type'),'octave-shift',type=direction.shift_type,size=str(direction.size),number=str(direction.staff))
    _sub(q,'staff',direction.staff)


def hybrid_musicxml_bytes(parts,ownership: StaffOwnership,*,measure_numbers,expected_part_ids,reference):
    """Combine reviewed complete physical part bars; refuse missing or aliased cells."""
    parts=tuple(parts);nums=tuple(map(str,measure_numbers));columns=None;source=set();docs=set();physical_staves={};octave_strokes=set()
    if (not parts or not nums or len(set(nums))!=len(nums) or not reference.strip()
            or tuple(p.id for p in parts)!=tuple(expected_part_ids) or len({p.id for p in parts})!=len(parts)):
        raise ValueError('explicit complete part/measure matrix required')
    root=ET.Element('score-partwise',version='4.0');misc=_sub(_sub(root,'identification'),'miscellaneous')
    ET.SubElement(misc,'miscellaneous-field',{'name':'recognition-scope'}).text='reviewed bounded notation subset; literal source lyric candidates and reviewed octave lines where supplied; other annotations and slash playback not established'
    pl=_sub(root,'part-list')
    for p in parts:_sub(_sub(pl,'score-part',id=p.id),'part-name',p.name)
    for p in parts:
        if (not p.id or not p.name or not p.clefs or any(c not in CLEFS for c in p.clefs)
                or type(p.fifths) is not int or not -7<=p.fifths<=7 or len(p.meter)!=2
                or any(type(i) is not int or i<=0 for i in p.meter) or tuple(m.number for m in p.measures)!=nums):
            raise ValueError('missing or unsupported part context')
        cap=F(4*p.meter[0],p.meter[1]);part=_sub(root,'part',id=p.id);locs=[]
        octave=plan_octave_export(p)
        if source&octave.glyph_sources or octave_strokes&octave.stroke_sources:raise ValueError('reused octave annotation source across parts')
        source.update(octave.glyph_sources);octave_strokes.update(octave.stroke_sources)
        for j,m in enumerate(p.measures):
            s=m.scope;loc=(s.page,s.system,s.measure);locs.append(loc);docs.add(m.document)
            if (len(docs)!=1 or s.part_id!=p.id or len(s.staffs)!=len(p.clefs) or len(set(s.staffs))!=len(s.staffs)
                    or s.page<1 or min(s.system,s.measure)<0):raise ValueError('invalid physical part scope')
            for i,staff in enumerate(s.staffs,1):
                b=[b for b in ownership.bindings if (b.page,b.system,b.staff)==(s.page,s.system,staff)]
                if len(b)!=1 or (b[0].part_id,b[0].part_staff)!=(p.id,i):raise ValueError('foreign or missing staff ownership')
                key=(s.page,staff)
                if physical_staves.setdefault(key,(s.system,p.id,i))!=(s.system,p.id,i):raise ValueError('physical staff alias')
            rows,ids=timing_rows(m,cap);keys={(m.document,s.page,k) for k in ids}
            if source&keys:raise ValueError('physical glyph reused across bars or parts')
            source.update(keys);div=lcm(cap.denominator,*(r[2].denominator for r in rows))
            bar=_sub(part,'measure',number=m.number);a=_sub(bar,'attributes');_sub(a,'divisions',div)
            if j==0:
                _sub(_sub(a,'key'),'fifths',p.fifths);t=_sub(a,'time');_sub(t,'beats',p.meter[0]);_sub(t,'beat-type',p.meter[1]);_sub(a,'staves',len(p.clefs))
                for i,c in enumerate(p.clefs,1):
                    cl=_sub(a,'clef',number=str(i));sign,line=CLEFS[c];_sub(cl,'sign',sign);_sub(cl,'line',line)
            previous=None;lyrics=_lyrics_by_anchor(m)
            for staff,onset,d,e,g in rows:
                i=s.staffs.index(staff)+1
                lane=(staff,e.voice)
                if previous is not None and lane!=previous:_sub(_sub(bar,'backup'),'duration',int(cap*div))
                previous=lane
                voice=i+(e.voice-1)*len(s.staffs)
                event_key=(m.number,e.glyphs[0])
                if event_key in octave.before:_octave_direction(bar,octave.before[event_key])
                shift=octave.shifts.get(event_key,0)
                for k,pitch in enumerate(e.pitches or (None,)):
                    n=_sub(bar,'note',**({'dynamics':'0'} if e.slash else {}))
                    if k:_sub(n,'chord')
                    if e.slash:
                        display=staff_pitch(p.clefs[i-1],4);u=_sub(n,'unpitched');_sub(u,'display-step',display.letter);_sub(u,'display-octave',display.octave)
                    elif pitch is not None:
                        q=_sub(n,'pitch');_sub(q,'step',pitch.letter)
                        if pitch.alter:_sub(q,'alter',pitch.alter)
                        _sub(q,'octave',pitch.octave+shift)
                    else:_sub(n,'rest',**({'measure':'yes'} if e.whole_rest else {}))
                    _sub(n,'duration',int(d*div));_sub(n,'voice',voice)
                    if not e.whole_rest:
                        typ,dots=_written(e.written);_sub(n,'type',typ)
                        for _ in range(dots):_sub(n,'dot')
                    if pitch is not None and e.accidentals[k]:_sub(n,'accidental',{'double_sharp':'double-sharp','double_flat':'flat-flat'}.get(e.accidentals[k],e.accidentals[k]))
                    if g:
                        t,index=g;q=_sub(n,'time-modification');_sub(q,'actual-notes',t.actual);_sub(q,'normal-notes',t.normal)
                        if t.unit is not None:_sub(q,'normal-type',TYPES[t.unit])
                    if e.slash:_sub(n,'stem',e.stem);_sub(n,'notehead','slash',filled='no' if e.slash_open else 'yes')
                    _sub(n,'staff',i)
                    if g and not k and index in (0,len(t.glyphs)-1):
                        _sub(_sub(n,'notations'),'tuplet',type='start' if index==0 else 'stop',number=str(e.voice),**({'bracket':'yes' if t.bracket else 'no'} if index==0 else {}))
                    if not k and (lyric:=lyrics.get(e.glyphs[0])) is not None:
                        q=_sub(n,'lyric')
                        if lyric.syllabic is not None:_sub(q,'syllabic',lyric.syllabic)
                        _sub(q,'text',lyric.text)
                if event_key in octave.after:_octave_direction(bar,octave.after[event_key])
        if any(a>=b for a,b in zip(locs,locs[1:])) or (columns is not None and columns!=locs):raise ValueError('unaligned or repeated physical bars')
        columns=locs
    xml=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    verify_hybrid_xml(xml,parts);return xml


def verify_hybrid_xml(xml,parts):
    """Independent XML cursor and notation replay; not a renderer or schema check."""
    root=ET.fromstring(xml);parts=tuple(parts);actual=root.findall('part')
    _shape(root, ('identification','part-list')+('part',)*len(parts), ('version',))
    identification=root.find('identification');_shape(identification, ('miscellaneous',))
    misc=identification[0];_shape(misc, ('miscellaneous-field',));_shape(misc[0], (), ('name',))
    if misc[0].get('name')!='recognition-scope':raise ValueError('unexpected generated identification')
    pl=root.find('part-list');_shape(pl, ('score-part',)*len(parts))
    for q in pl:
        _shape(q, ('part-name',), ('id',));_shape(q[0], ())
    if (root.tag!='score-partwise' or root.get('version')!='4.0' or root.findall('.//midi-instrument') or root.findall('.//instrument')
            or [q.get('id') for q in actual]!=[p.id for p in parts]
            or [(q.get('id'),q.findtext('part-name')) for q in root.findall('part-list/score-part')]!=[(p.id,p.name) for p in parts]):
        raise ValueError('serialized part matrix differs')
    types={k:F(4,2**i) for i,k in enumerate(('whole','half','quarter','eighth','16th','32nd'))}
    for p,part in zip(parts,actual):
        cap=F(4*p.meter[0],p.meter[1]);bars=part.findall('measure');octave=plan_octave_export(p)
        _shape(part, ('measure',)*len(p.measures), ('id',))
        if [b.get('number') for b in bars]!=[m.number for m in p.measures]:raise ValueError('serialized bar matrix differs')
        for j,(bar,m) in enumerate(zip(bars,p.measures)):
            _shape(bar, tuple(c.tag for c in bar), ('number',))
            a=bar.find('attributes')
            if a is None or bar[0] is not a or len(bar.findall('attributes'))!=1:raise ValueError('invalid serialized context')
            _attribute_shape(a,j==0,len(p.clefs))
            div=int(a.findtext('divisions','0'))
            if div<=0:raise ValueError('invalid serialized divisions')
            if j==0:
                if (a.findtext('key/fifths')!=str(p.fifths) or a.findtext('time/beats')!=str(p.meter[0])
                        or a.findtext('time/beat-type')!=str(p.meter[1]) or a.findtext('staves')!=str(len(p.clefs))
                        or [(q.get('number'),q.findtext('sign'),q.findtext('line')) for q in a.findall('clef')]
                        !=[(str(i),CLEFS[c][0],str(CLEFS[c][1])) for i,c in enumerate(p.clefs,1)]):raise ValueError('serialized musical context differs')
            elif any(q.tag!='divisions' for q in a):raise ValueError('unexpected context change')
            rows=[];directions=[];cursor=F(0);anchor=None
            lanes=[(i,v) for i,physical in enumerate(m.scope.staffs,1)
                   for v in sorted({e.voice for e in m.events if e.staff==physical})]
            if not lanes:raise ValueError('missing serialized voices')
            lane_index=0;staff,local_voice=lanes[0]
            voice=staff+(local_voice-1)*len(p.clefs)
            for child in list(bar)[1:]:
                if child.tag=='backup':
                    _shape(child, ('duration',));_shape(child[0], ())
                    if cursor!=cap or F(int(child.findtext('duration')),div)!=cap:raise ValueError('invalid backup')
                    cursor=F(0);lane_index+=1;anchor=None
                    if lane_index>=len(lanes):raise ValueError('unexpected serialized voice')
                    staff,local_voice=lanes[lane_index];voice=staff+(local_voice-1)*len(p.clefs)
                    continue
                if child.tag=='direction':
                    dt=child.find('direction-type');mark=None if dt is None else dt.find('octave-shift')
                    if ([c.tag for c in child]!=['direction-type','staff'] or dt is None or len(dt)!=1
                            or dt.attrib or mark is None or len(mark) or mark.text not in (None,'')
                            or set(mark.attrib)!={'type','size','number'} or set(child.attrib)!={'placement'}
                            or child.findtext('staff')!=str(staff) or mark.get('number')!=str(staff)
                            or child.get('placement') not in ('above','below')):
                        raise ValueError('invalid serialized octave direction')
                    _shape(child.find('staff'), ())
                    directions.append((cursor,OctaveDirection(staff,mark.get('type'),int(mark.get('size')),child.get('placement'))))
                    anchor=None
                    continue
                if child.tag!='note' or staff>len(p.clefs) or child.findtext('staff')!=str(staff) or child.findtext('voice')!=str(voice):raise ValueError('serialized staff scope differs')
                n=child
                order=('chord','pitch','rest','unpitched','duration','voice','type','dot','accidental',
                       'time-modification','stem','notehead','staff','notations','lyric')
                tags=tuple(c.tag for c in n)
                if tags!=tuple(t for t in order if t in tags):raise ValueError('unexpected generated hybrid note order or cardinality')
                if n.attrib!=({'dynamics':'0'} if 'unpitched' in tags else {}):raise ValueError('unsupported generated note attributes')
                for q in n:
                    if q.tag in ('notations','lyric','time-modification'):continue
                    if q.tag=='pitch':
                        _shape(q, ('step','alter','octave') if q.find('alter') is not None else ('step','octave'))
                        for v in q:_shape(v, ())
                    elif q.tag=='unpitched':
                        _shape(q, ('display-step','display-octave'))
                        for v in q:_shape(v, ())
                    else:
                        _shape(q, (), ('measure',) if q.tag=='rest' else ('filled',) if q.tag=='notehead' else ())
                        if q.tag=='rest' and q.get('measure') not in (None,'yes'):raise ValueError('unsupported generated rest attribute')
                        if q.tag in ('chord','dot','rest') and q.text not in (None,''):raise ValueError('unexpected generated empty element text')
                for q in n.findall('notations'):
                    if q.attrib or len(q)!=1 or q[0].tag!='tuplet' or len(q[0]) or q[0].text not in (None,''):
                        raise ValueError('unsupported serialized notation')
                    mark=q[0];attrs={'type','number','bracket'} if mark.get('type')=='start' else {'type','number'}
                    if set(mark.attrib)!=attrs:raise ValueError('unsupported generated tuplet attributes')
                d=F(int(n.findtext('duration')),div);chord=n.find('chord') is not None
                if d<=0:raise ValueError('nonpositive serialized duration')
                pitch=n.find('pitch');rest=n.find('rest');slash=n.find('unpitched');head=n.find('notehead');stem=n.findtext('stem')
                if sum(q is not None for q in (pitch,rest,slash))!=1:raise ValueError('one explicit event type required')
                whole=rest is not None and rest.get('measure')=='yes';ratio=n.find('time-modification');tuplet=n.find('notations/tuplet');dots=len(n.findall('dot'))
                if whole:
                    if n.find('type') is not None or dots or ratio is not None:raise ValueError('invalid whole rest')
                    written=d
                else:
                    if n.findtext('type') not in types or dots not in (0,1):raise ValueError('unsupported written rhythm')
                    written=types[n.findtext('type')]*(F(3,2) if dots else 1)
                if ratio is not None and (ratio.attrib or [c.tag for c in ratio] not in (['actual-notes','normal-notes'],['actual-notes','normal-notes','normal-type'])
                        or any(c.attrib or len(c) for c in ratio)):raise ValueError('unexpected time-modification context')
                r=None if ratio is None else (int(ratio.findtext('actual-notes')),int(ratio.findtext('normal-notes')),ratio.findtext('normal-type'))
                if (r and (min(r[:2])<=0 or (r[2] is not None and r[2] not in types) or d!=written*F(r[1],r[0]))) or (not r and d!=written):raise ValueError('serialized tuplet timing differs')
                mark=None if tuplet is None else (tuplet.get('type'),tuplet.get('bracket'),tuplet.get('number'))
                ps=None if pitch is None else (pitch.findtext('step'),int(pitch.findtext('alter','0')),int(pitch.findtext('octave')),n.findtext('accidental'))
                if slash is not None:
                    display=staff_pitch(p.clefs[staff-1],4)
                    if (head is None or head.text!='slash' or head.get('filled') not in ('yes','no') or (head.get('filled')=='no')!=(written==F(2)) or stem not in ('up','down') or n.get('dynamics')!='0'
                            or slash.findtext('display-step')!=display.letter or slash.findtext('display-octave')!=str(display.octave)):
                        raise ValueError('serialized slash semantics differs')
                elif head is not None or stem is not None or n.get('dynamics') is not None:raise ValueError('unintended slash semantics')
                lyric=None;ls=n.findall('lyric')
                if ls:
                    if (len(ls)!=1 or chord or ps is None or ls[0].attrib
                            or [c.tag for c in ls[0]] not in (['text'],['syllabic','text'])
                            or any(c.attrib or len(c) for c in ls[0])):
                        raise ValueError('unsupported serialized lyric')
                    lyric=(ls[0].findtext('text'),ls[0].findtext('syllabic'))
                if chord:
                    if anchor is None or ps is None or mark is not None or anchor[2:8]!=(d,written,False,None,False,r):raise ValueError('invalid chord membership')
                    rows.append((staff,anchor[1],d,written,False,None,False,r,None,ps,voice,None))
                else:
                    anchor=(staff,cursor,d,written,slash is not None,stem,whole,r,mark,ps,voice,lyric);rows.append(anchor);cursor+=d
                if cursor>cap:raise ValueError('voice exceeds capacity')
            if lane_index!=len(lanes)-1 or cursor!=cap:raise ValueError('incomplete serialized timeline')
            expected=[];expected_directions=[];lyrics=_lyrics_by_anchor(m)
            for i,t,d,e,g in timing_rows(m,cap)[0]:
                staff=m.scope.staffs.index(i)+1;r=None if g is None else (g[0].actual,g[0].normal,TYPES[g[0].unit] if g[0].unit is not None else None)
                event_key=(m.number,e.glyphs[0]);shift=octave.shifts.get(event_key,0)
                if event_key in octave.before:expected_directions.append((t,octave.before[event_key]))
                for k,ps in enumerate(e.pitches or (None,)):
                    mark=None
                    if g and not k:
                        group,index=g
                        if index==0:mark=('start','yes' if group.bracket else 'no',str(e.voice))
                        elif index==len(group.glyphs)-1:mark=('stop',None,str(e.voice))
                    pitch=None if ps is None else (ps.letter,ps.alter,ps.octave+shift,{'double_sharp':'double-sharp','double_flat':'flat-flat'}.get(e.accidentals[k],e.accidentals[k]))
                    lyric=lyrics.get(e.glyphs[0]) if not k else None
                    expected.append((staff,t,d,e.written,e.slash,e.stem,e.whole_rest,r,mark,pitch,staff+(e.voice-1)*len(p.clefs),
                                     (lyric.text,lyric.syllabic) if lyric is not None else None))
                if event_key in octave.after:expected_directions.append((t+d,octave.after[event_key]))
            if directions!=expected_directions:raise ValueError('serialized octave directions differ from reviewed source boundaries')
            if rows!=expected:raise ValueError('serialized hybrid notation differs from reviewed source events')


def hybrid_mxl_bytes(parts,ownership,**kwargs):
    """Use the verified MusicXML payload and shared MXL container contract."""
    xml=hybrid_musicxml_bytes(parts,ownership,**kwargs)
    data=pack_musicxml(xml);verify_native_mxl(data,xml);return data


def propose_tuplet_group(events,positions,*,staff,numeral,numeral_x,actual,normal,spacing,supports,reference):
    """Find one positive bracket/beam-supported run near a reviewed numeral.

    ``positions`` maps primary event glyphs to page x coordinates. Each support
    is (ordered glyph IDs, bracket-visible); its membership must already be
    obtained from source geometry, not from duration fitting. The numeral's
    identity and normal count are independently reviewed. A missing, conflicting
    or off-center support abstains. No meter input is used.
    """
    from math import isfinite
    if (not reference.strip() or not isfinite(numeral_x) or not isfinite(spacing) or spacing<=0
            or type(actual) is not int or type(normal) is not int or not 2<=actual<=9
            or not 1<=normal<=8 or actual==normal or type(numeral) is not int or numeral<1):
        raise ValueError('explicit positive numeral and ratio evidence required')
    events=tuple(events);local=[e for e in events if e.staff==staff];ids=[e.glyphs[0] for e in local]
    if (len(set(ids))!=len(ids) or set(ids)-set(positions) or any(not isfinite(positions[k]) for k in ids)
            or any(positions[a]>=positions[b] for a,b in zip(ids,ids[1:])) or any(numeral in e.glyphs for e in events)):
        raise ValueError('ordered exclusive physical event evidence required')
    candidates=set()
    for support,bracket in supports:
        support=tuple(support)
        if len(support)!=actual or not set(support)<=set(ids) or type(bracket) is not bool:continue
        i=ids.index(support[0]);segment=local[i:i+actual]
        if tuple(ids[i:i+actual])!=support or len({e.written for e in segment})!=1 or any(e.whole_rest for e in segment):continue
        midpoint=(positions[support[0]]+positions[support[-1]])/2
        if abs(numeral_x-midpoint)<=.75*spacing:candidates.add((support,bracket))
    if len(candidates)!=1:return None
    run,bracket=candidates.pop()
    return TupletGroup(staff,run,numeral,actual,normal,reference,bracket)


def from_tuplet_candidate(number,scope,rhythm,*,document,pitches,reference):
    """Adapt one unique conditional screen after separate pitch/source review."""
    from .native_tuplet_screen import TupletMeasureScreen
    if (not isinstance(rhythm,TupletMeasureScreen) or not rhythm.unique or not document or not reference.strip()
            or (rhythm.scope_id,rhythm.document)!=(scope.id,document)
            or tuple(r.staff for r in rhythm.staffs)!=scope.staffs):
        raise ValueError('unique scoped tuplet candidate and independent review required')
    events=[];groups=[];used=set()
    for r in rhythm.staffs:
        if len(r.paths)!=1 or len(r.events)!=len(r.paths[0].written):
            raise ValueError('unique complete staff timeline required')
        path=r.paths[0]
        for e,w in zip(r.events,path.written):
            if (e.page,e.staff,e.measure)!=(scope.page,r.staff,scope.measure) or w not in e.rhythm.durations:
                raise ValueError('scope or written duration differs')
            if e.heads:
                if not set(e.head_ids)<=set(pitches):raise ValueError('missing reviewed pitch')
                events.append(_pitched(e,w,pitches));used.update(e.head_ids)
            elif e.rest_id is not None:
                events.append(HybridEvent(e.staff,(e.rest_id,)+e.rhythm.dot_sources,w,
                                          whole_rest=e.rhythm.basis=='whole-measure-rest'))
            else:raise ValueError('missing source event')
        groups.extend(path.groups)
    if set(pitches)!=used:raise ValueError('exact reviewed pitch coverage required')
    return HybridMeasure(str(number),document,scope,tuple(events),tuple(groups),reference)


def from_polyphonic_tuplet_candidate(number,scope,rhythm,*,document,pitches,capacity,reference):
    """Adapt a unique scoped two-voice candidate, with separately reviewed pitch.

    Validate original cursor/onset/elapsed evidence against independently
    reconstructed written values and groups. No implicit voice padding.
    """
    from .native_tuplet_voices import TupletPolyphonicScreen
    if (not isinstance(rhythm,TupletPolyphonicScreen) or not rhythm.unique or len(rhythm.candidates)!=1
            or (rhythm.scope_id,rhythm.document)!=(scope.id,document) or not document or not reference.strip()):
        raise ValueError('unique scoped rhythm and independent review required')
    return _from_voice_paths(number,scope,rhythm.candidates[0],document,pitches,capacity,reference)


def _from_voice_paths(number,scope,rows,document,pitches,capacity,reference):
    cap=F(capacity)
    if cap<=0 or tuple(r.timeline.staff for r in rows)!=scope.staffs:
        raise ValueError('complete physical staff scope required')
    events=[];groups=[];used=set();elapsed={}
    for r in rows:
        path=r.timeline
        if len(path.events)!=len(r.written) or path.voices not in (1,2):
            raise ValueError('invalid complete voice timeline')
        if {t.voice for t in path.events}!=set(range(path.voices)):
            raise ValueError('voice inventory differs')
        for t,w in sorted(zip(path.events,r.written),key=lambda q:(q[0].voice,q[0].onset)):
            e=t.event
            if ((e.page,e.staff,e.measure)!=(scope.page,path.staff,scope.measure)
                    or w not in e.rhythm.durations or not 0<=t.voice<path.voices
                    or not scope.region[0]<=e.x<=scope.region[2]):
                raise ValueError('scope or written duration differs')
            if e.heads:
                if not set(e.head_ids)<=set(pitches):raise ValueError('missing reviewed pitch')
                out=_pitched(e,w,pitches);used.update(e.head_ids)
            elif e.rest_id is not None:
                out=HybridEvent(e.staff,(e.rest_id,)+e.rhythm.dot_sources,w,
                                whole_rest=e.rhythm.basis=='whole-measure-rest')
            else:raise ValueError('missing source event')
            out=replace(out,voice=t.voice+1)
            if out.glyphs[0] in elapsed:raise ValueError('source event reused')
            elapsed[out.glyphs[0]]=(t.onset,t.duration)
            events.append(out)
        groups.extend(r.groups)
    if set(pitches)!=used:raise ValueError('exact reviewed pitch coverage required')
    m=HybridMeasure(str(number),document,scope,tuple(events),tuple(groups),reference)
    out,_=timing_rows(m,cap)
    if any((onset,d)!=elapsed[e.glyphs[0]] for _,onset,d,e,_ in out):
        raise ValueError('candidate elapsed timeline differs from source tuplet interpretation')
    return m

def from_ordinary_polyphonic_candidate(number,scope,rhythm,*,document,pitches,capacity,reference):
    """Adapt scoped ordinary polyphony, conditioned on independent pitch review."""
    from .native_polyphonic_screen import PolyphonicScreen
    from .native_tuplet_voices import TupletVoicePath
    if (not isinstance(rhythm,PolyphonicScreen) or not rhythm.unique or len(rhythm.candidates)!=1
            or (rhythm.scope_id,rhythm.document)!=(scope.id,document) or not document or not reference.strip()):
        raise ValueError('unique scoped rhythm and independent review required')
    rows=tuple(TupletVoicePath(p,tuple(t.duration for t in p.events),()) for p in rhythm.staffs)
    return _from_voice_paths(number,scope,rows,document,pitches,capacity,reference)
