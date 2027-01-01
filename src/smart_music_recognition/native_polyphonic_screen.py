"""Source-complete bounded ordinary polyphony, with unnamed voice symmetry.

Physical source events are indivisible and retain their staff ownership.
Only complete metrical voices are searched; no hidden rests, grace notes,
shared-head duplication, cross-staff reassignment or tuplets are inferred.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import product
from math import isfinite
from .native_rhythm_screen import _prepare_scope
from .native_score import source_id
from .native_events import NativeEvent


@dataclass(frozen=True)
class TimedNativeEvent:
    event: NativeEvent
    voice: int
    onset: Fraction
    duration: Fraction


@dataclass(frozen=True)
class StaffVoicePath:
    staff: int
    voices: int
    events: tuple[TimedNativeEvent,...]


@dataclass(frozen=True)
class StaffVoiceSearch:
    status: str
    paths: tuple[StaffVoicePath,...]
    nodes: int


@dataclass(frozen=True)
class PolyphonicScreen:
    status: str
    candidates: tuple[tuple[StaffVoicePath,...],...]
    reference: str
    provisional_whole_groups: tuple[tuple[int,...],...] = ()
    scope_id: str = ""
    document: str = ""
    @property
    def unique(self):return self.status=='unique-polyphonic-candidate'
    @property
    def staffs(self):return self.candidates[0] if self.unique else ()


def search_native_staff_voices(events,capacity,*,spacing,max_voices=2,max_nodes=50000,max_paths=128):
    """Ordinary full-voice search; tuplet scaling is a separate caller."""
    return _search_native_staff_voices(events,capacity,spacing=spacing,max_voices=max_voices,
                                       max_nodes=max_nodes,max_paths=max_paths)


def _search_native_staff_voices(events,capacity,*,spacing,max_voices=2,max_nodes=50000,max_paths=128,
                                elapsed_options=None,source_chains=()):
    """Enumerate exact ordinary full-voice paths, modulo voice-name symmetry.

    A voice is named by its first occurrence, not by stem direction. The
    source progression is left-to-right and simultaneous distinct events
    need close horizontal anchors; displaced opposing stems allow a
    somewhat wider onset column. Exact beam membership constrains the
    predecessor to the same voice with contiguous duration.
    """
    es=tuple(sorted(events,key=lambda e:(e.x,source_id(e))));cap=Fraction(capacity)
    if (not es or cap<=0 or not isfinite(spacing) or spacing<=0 or max_voices not in (1,2)
            or max_nodes<2 or max_paths<2 or es[0].measure is None
            or len({(e.page,e.staff,e.measure) for e in es})!=1
            or any(not isfinite(e.x) or (not e.heads)==(e.rest_id is None) for e in es)):
        raise ValueError('complete physical staff and bounded search required')
    source_ids=[h.id for e in es for h in e.heads]+[e.rest_id for e in es if e.rest_id is not None]
    if len(set(source_ids))!=len(source_ids):raise ValueError('exclusive physical events required')
    options=[e.rhythm.durations for e in es]
    if elapsed_options is not None:
        if not set(elapsed_options)<=set(map(source_id,es)):raise ValueError('unknown elapsed override source')
        options=[tuple(elapsed_options.get(source_id(e),q)) for e,q in zip(es,options)]
        if any(d<=0 for q in options for d in q):raise ValueError('positive elapsed override required')
    if any(not q for q in options):return StaffVoiceSearch('unresolved-event-evidence',(),0)
    if any(e.rhythm.basis=='whole-measure-rest' for e in es) and len(es)!=1:
        return StaffVoiceSearch('unresolved-whole-rest-scope',(),0)
    beam_stems={};beam_indices={}
    for i,e in enumerate(es):
        if len(e.rhythm.primary_beams)>1:return StaffVoiceSearch('unresolved-beam-scope',(),0)
        members=dict(e.rhythm.primary_members)
        if set(members)!=set(e.rhythm.primary_beams):return StaffVoiceSearch('unresolved-beam-scope',(),0)
        for k in e.rhythm.primary_beams:
            if k in beam_stems and beam_stems[k]!=members[k]:return StaffVoiceSearch('unresolved-beam-scope',(),0)
            beam_stems[k]=members[k];beam_indices.setdefault(k,[]).append(i)
    prev={}
    for k,ix in beam_indices.items():
        if len(ix)<2 or tuple(es[i].stem for i in ix)!=beam_stems[k] or len(set(beam_stems[k]))!=len(ix):
            return StaffVoiceSearch('unresolved-beam-scope',(),0)
        for a,b in zip(ix,ix[1:]):prev.setdefault(b,set()).add(a)
    indices={source_id(e):i for i,e in enumerate(es)}
    for chain in source_chains:
        if len(chain)<2 or len(set(chain))!=len(chain) or not set(chain)<=set(indices):
            raise ValueError('distinct source-owned chain required')
        ix=[indices[k] for k in chain]
        if any(a>=b for a,b in zip(ix,ix[1:])):return StaffVoiceSearch('unresolved-chain-order',(),0)
        for a,b in zip(ix,ix[1:]):prev.setdefault(b,set()).add(a)
    lo=[Fraction(0)]*(len(es)+1);hi=lo.copy()
    for i in range(len(es)-1,-1,-1):
        lo[i]=lo[i+1]+min(options[i]);hi[i]=hi[i+1]+max(options[i])
    paths=[];nodes=0;truncated=False
    def same_onset(a,b):
        dx=abs(a.x-b.x)/spacing
        if dx<=.25:return True
        return (dx<=1.05 and a.heads and b.heads and a.stem and b.stem
                and a.stem!=b.stem and {a.direction,b.direction}=={'up','down'})
    for nv in range(1,max_voices+1):
        if not lo[0]<=nv*cap<=hi[0]:continue
        # The path stack is bounded by the search-node budget. No pruning
        # by engraving preference, utility, or reference transcription.
        stack=[(0,(Fraction(0),)*nv,())]
        while stack:
            i,cursors,path=stack.pop();nodes+=1
            if nodes>max_nodes or len(paths)>=max_paths:
                truncated=True;break
            remaining=nv*cap-sum(cursors)
            if not lo[i]<=remaining<=hi[i]:continue
            if i==len(es):
                if all(t==cap for t in cursors):
                    paths.append(StaffVoicePath(es[0].staff,nv,path))
                continue
            e=es[i]
            used=max((r.voice for r in path),default=-1)+1
            for v in range(min(nv,used+1)):
                t=cursors[v]
                if path and t<path[-1].onset:continue
                if path and t==path[-1].onset and any(not same_onset(r.event,e) for r in path if r.onset==t):continue
                if path and t>path[-1].onset and e.heads and path[-1].event.heads and abs(e.x-path[-1].event.x)<=.12*spacing:
                    continue
                if i in prev:
                    if any(path[k].voice!=v or path[k].onset+path[k].duration!=t for k in prev[i]):continue
                for d in options[i]:
                    if t+d>cap:continue
                    nxt=list(cursors);nxt[v]+=d
                    stack.append((i+1,tuple(nxt),path+(TimedNativeEvent(e,v,t,d),)))
        if truncated:break
    return StaffVoiceSearch('truncated' if truncated else 'unique' if len(paths)==1 else 'ambiguous' if paths else 'no-complete-candidate',tuple(paths),nodes)


def _group_aligned_wholes(events,stack_read,opposed_marks):
    """Provisional conventional chord grouping after independent coverage.

    Restrict to one independently placed, isolated, unmarked whole stack.
    A same-column chord or isolated, shared-wide-ledger displaced pair
    is a useful conventional reading, not proof of original voice identity.
    Other displaced or separately accented stacks remain unresolved.
    """
    es=tuple(events)
    if stack_read is None:return es,()
    by={e.head_ids[0]:e for e in es if len(e.heads)==1}
    blocked=set(stack_read.unresolved_heads)
    # Opposed accent pairs and other caller-supplied competing stack ids
    # are explicit positive reasons not to assume a conventional chord.
    blocked.update(k for group in opposed_marks for k in group)
    consumed=set();groups=[];merged=[]
    # One isolated displaced pair with a positively shared extended ledger
    # supports the conventional chord reading. The entire staff's events
    # must be exactly these whole heads: no inferred rests, additional
    # notes or separate timed voices. Independent opposed marks still veto.
    stacks={s.head_ids:s for s in stack_read.stacks}
    for link in stack_read.wide_ledger_links:
        left,right=stacks.get(link.left),stacks.get(link.right)
        if left is None or right is None or (link.left,link.right) not in stack_read.adjacent_stacks:continue
        ids=tuple((*left.head_ids,*right.head_ids));key=set(ids)
        if (len(key)!=len(ids) or key&(blocked|consumed) or not key<=set(by)
                or not link.ledger_sources or len(set(link.ledger_sources))!=len(link.ledger_sources)
                or any(not isinstance(q,str) or not q for q in link.ledger_sources)
                or len(link.anchor_heads)!=2
                or link.anchor_heads[0] not in left.head_ids or link.anchor_heads[1] not in right.head_ids
                or (left.page,left.staff,left.measure)!=(right.page,right.staff,right.measure)
                or sum(bool(key.intersection((*a,*b))) for a,b in stack_read.adjacent_stacks)!=1):continue
        rows=[by[k] for k in ids]
        if (any((e.page,e.staff,e.measure)!=(left.page,left.staff,left.measure) for e in rows)
                or any(not st.box[0]<=by[k].x<=st.box[2] for st in (left,right) for k in st.head_ids)
                or tuple(by[k].heads[0].step for k in left.head_ids)!=left.steps
                or tuple(by[k].heads[0].step for k in right.head_ids)!=right.steps
                or len(set(e.heads[0].step for e in rows))!=len(rows)
                or abs(by[link.anchor_heads[0]].heads[0].step-by[link.anchor_heads[1]].heads[0].step)!=1
                or any(e.stem or e.rhythm.basis!='whole-head' or e.rhythm.durations!=(Fraction(4),)
                       or e.rhythm.dot_sources or e.rhythm.flag_sources or e.rhythm.primary_beams or e.rhythm.secondary_beams
                       or e.rhythm.conflicts for e in rows)
                or {k for e in es if (e.page,e.staff,e.measure)==(left.page,left.staff,left.measure)
                    for k in e.head_ids}!=key
                or any(e.rest_id is not None for e in es if (e.page,e.staff,e.measure)==(left.page,left.staff,left.measure))):
            continue
        rows.sort(key=lambda e:e.heads[0].step)
        r=rows[0].rhythm
        rhythm=replace(r,coverage_references=tuple(dict.fromkeys(q for e in rows for q in e.rhythm.coverage_references)))
        merged.append(replace(rows[0],x=min(e.x for e in rows),heads=tuple(e.heads[0] for e in rows),
                              rhythm=rhythm,group_reference='provisional isolated displaced whole-head stack / shared ledger '+','.join(link.ledger_sources)))
        consumed.update(ids);groups.append(tuple(e.head_ids[0] for e in rows))
    blocked.update(k for pair in stack_read.adjacent_stacks for group in pair for k in group)
    for st in stack_read.stacks:
        ids=st.head_ids
        if len(ids)<2 or len(set(ids))!=len(ids) or set(ids)&(blocked|consumed) or not set(ids)<=set(by):continue
        rows=[by[k] for k in ids]
        if (any((e.page,e.staff,e.measure)!=(st.page,st.staff,st.measure) for e in rows)
                or tuple(e.heads[0].step for e in rows)!=st.steps
                or len(set(st.steps))!=len(st.steps)
                or any(not st.box[0]<=e.x<=st.box[2] for e in rows)
                or any(e.stem or e.rhythm.basis!='whole-head' or e.rhythm.durations!=(Fraction(4),)
                       or e.rhythm.dot_sources or e.rhythm.flag_sources or e.rhythm.primary_beams or e.rhythm.secondary_beams
                       or e.rhythm.conflicts for e in rows)):
            continue
        r=rows[0].rhythm
        rhythm=replace(r,coverage_references=tuple(dict.fromkeys(q for e in rows for q in e.rhythm.coverage_references)))
        merged.append(replace(rows[0],x=min(e.x for e in rows),heads=tuple(e.heads[0] for e in rows),
                      rhythm=rhythm,group_reference='provisional isolated aligned whole-head stack'))
        consumed.update(ids);groups.append(ids)
    return tuple(e for e in es if not set(e.head_ids)&consumed)+tuple(merged),tuple(groups)


def screen_native_polyphony(scope,replay,crossings,event_read,rest_read,matches,*,capacity,spacing,
                            reference,max_nodes=50000,max_paths=128,max_combinations=512,
                            whole_stacks=None,competing_whole_groups=None,owned_overlaps=None):
    """Search one/two independent full voices per physical staff jointly.

    Reuse the exact visual and source-event membership preparation used by
    the ordinary screen. Distinct staff paths must agree with the shared
    horizontal ordering of pitched onsets. An optional isolated aligned or independently linked displaced
    whole-head stack is a separately declared provisional chord grouping;
    competing stack evidence must be explicitly supplied, even if empty.
    No reference-guided choices.
    """
    if not isfinite(spacing) or spacing<=0 or max_combinations<2:raise ValueError('positive spacing and finite combination budget required')
    def out(status,candidates=(),groups=()):
        return PolyphonicScreen(status,tuple(candidates),reference,groups,scope.id,replay.document)
    status,events=_prepare_scope(scope,replay,crossings,event_read,rest_read,matches,capacity=capacity,reference=reference,owned_overlaps=owned_overlaps)
    if status!='prepared':return out(status)
    if whole_stacks is not None and competing_whole_groups is None:
        raise ValueError('explicit stack separation evidence review required')
    events,groups=_group_aligned_wholes(events,whole_stacks,competing_whole_groups or ())
    paths=[]
    for staff in scope.staffs:
        row=search_native_staff_voices((e for e in events if e.staff==staff),capacity,
                    spacing=spacing,max_nodes=max_nodes,max_paths=max_paths)
        if row.status=='truncated':return out('candidate-search-truncated')
        if not row.paths:return out('unresolved-staff-voices')
        paths.append(row.paths)
    def compatible(rows):
        points=[(r.staff,e.onset,e.event.x) for r in rows for e in r.events if e.event.heads]
        for j,(a,t,x) in enumerate(points):
            for b,u,y in points[j+1:]:
                if a==b:continue
                if (t==u and abs(x-y)>1.2*spacing) or (t<u and x-y>.35*spacing) or (t>u and y-x>.35*spacing):return False
        return True
    candidates=[]
    for n,rows in enumerate(product(*paths),1):
        if n>max_combinations:return out('candidate-search-truncated',candidates,groups)
        if compatible(rows):candidates.append(rows)
    return out('unique-polyphonic-candidate' if len(candidates)==1 else 'ambiguous' if candidates else 'unresolved-parallel-onset-geometry',candidates,groups)


def project_polyphonic_candidate(scope,polyphony,pitch,ownership,*,measure_number,capacity,reference):
    """Project a conditional candidate into the existing native score model.

    The output remains geometry-provisional. The strict resolved MusicXML
    exporter must reject it until an independent source review establishes
    the measure, voice identity, spelling and notation completeness.
    """
    from .native_pitch_screen import PitchScreen
    from .native_score import VoiceSpec,OwnedEvent,ResolvedPartMeasure
    cap=Fraction(capacity)
    if (not isinstance(polyphony,PolyphonicScreen) or not polyphony.unique
            or not isinstance(pitch,PitchScreen) or not pitch.unique
            or cap<=0 or not str(measure_number) or not reference.strip()):
        raise ValueError('unique conditional rhythm and pitch evidence required')
    rows=polyphony.staffs
    if tuple(r.staff for r in rows)!=scope.staffs or any(not r.events or r.voices not in (1,2) for r in rows):
        raise ValueError('candidate must cover the exact physical staff scope')
    heads=[h for r in rows for e in r.events for h in e.event.heads]
    ps={p.head_id:p.pitch for p in pitch.pitches}
    if (len(ps)!=len(pitch.pitches) or len({h.id for h in heads})!=len(heads)
            or set(ps)!={h.id for h in heads}
            or any(ps[h.id] is None or ps[h.id].alter is None or h.pitch is None
                   or (ps[h.id].letter,ps[h.id].octave)!=(h.pitch.letter,h.pitch.octave)
                   or (h.pitch.alter is not None and h.pitch.alter!=ps[h.id].alter)
                   or h.accidental_conflict for h in heads)):
        raise ValueError('effective pitch must preserve the exact source head inventory')
    voices=[];events=[];source_ids=set()
    for r in rows:
        binding=ownership.binding(r.events[0].event)
        if (binding.page,binding.system,binding.part_id,binding.staff)!=(scope.page,scope.system,scope.part_id,r.staff):
            raise ValueError('candidate crosses physical owner')
        for v in range(r.voices):
            name=f'{binding.part_staff}.{v+1}'
            cursor=Fraction(0)
            for e in sorted((e for e in r.events if e.voice==v),key=lambda e:e.onset):
                src=e.event
                if ((src.page,src.staff,src.measure)!=(scope.page,r.staff,scope.measure)
                        or not scope.region[0]<=src.x<=scope.region[2]
                        or e.onset!=cursor or ownership.binding(src)!=binding):
                    raise ValueError('candidate scope or exact voice cursor differs')
                ids=src.head_ids if src.heads else (src.rest_id,)
                if source_ids.intersection(ids):raise ValueError('source event reused')
                source_ids.update(ids)
                events.append(OwnedEvent(src,binding,name,e.onset,e.duration,
                                         tuple(ps[h.id] for h in src.heads)))
                cursor+=e.duration
            if cursor!=cap:raise ValueError('candidate voice capacity differs')
            voices.append(VoiceSpec(name,(binding.part_staff,),cap))
        if any(not 0<=e.voice<r.voices for e in r.events):raise ValueError('unknown candidate voice')
    return ResolvedPartMeasure(scope.part_id,str(measure_number),tuple(voices),tuple(events),
                    reference+' / '+polyphony.reference+' / '+pitch.reference,'geometry-provisional')
