"""Conditional musical interpretation of positive source-local arc links.

Written events remain unchanged. A tie-compatible reading is not a
confirmed playback or MusicXML tie; same-pitch slurs are possible.
"""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from .native_arcs import ArcLink
from .native_rhythm_screen import RhythmScreen
from .native_pitch_screen import PitchScreen
from .native_measure_scopes import MeasureScope, _matching_region
from .native_pdf_inventory import RegionReplay
from .pitch_context import Pitch


@dataclass(frozen=True)
class ArcMeasureEvidence:
    document: str
    scope: MeasureScope
    staff: int
    rhythm: RhythmScreen
    pitch: PitchScreen
    capacity: Fraction
    source_members: frozenset[str]


def bind_arc_measure(scope, replay, staff, rhythm, pitch, *, capacity):
    """Bind provisional rhythm/pitch screens to a complete physical region.

    One staff represents one ordinary voice, as stipulated by the screen.
    No alternative polyphonic assignment is inferred here. For a joint
    staff pitch screen the supplied pitches may cover the other staffs too.
    """
    cap=Fraction(capacity)
    if (not isinstance(scope,MeasureScope) or not isinstance(replay,RegionReplay)
            or not isinstance(rhythm,RhythmScreen) or not isinstance(pitch,PitchScreen)
            or cap<=0 or staff not in scope.staffs or not _matching_region(scope,replay)):
        raise ValueError('matching source region, staff and positive capacity required')
    if (not replay.audit.eligible or replay.differing_pixels
            or set(replay.accounted)!={op.id for op in replay.inventory}
            or not rhythm.unique or not pitch.unique):
        return None
    es=rhythm.events;ds=rhythm.durations
    if (not es or len(es)!=len(ds) or any(d<=0 for d in ds) or sum(ds)!=cap
            or any((e.page,e.staff,e.measure)!=(scope.page,staff,scope.measure)
                   or not scope.region[0]<=e.x<=scope.region[2] for e in es)
            or any(a.x>=b.x for a,b in zip(es,es[1:]))):
        raise ValueError('complete ordered ordinary staff timeline required')
    ids=[h.id for e in es for h in e.heads]
    rests=[e.rest_id for e in es if e.rest_id is not None]
    source_members=frozenset(m for op in replay.inventory for m in op.members)
    members={int(m.split(':')[1]) for m in source_members if m.startswith('glyph:')}
    pids=[p.head_id for p in pitch.pitches]
    if (len(set(ids+rests))!=len(ids+rests) or not set(ids+rests)<=members
            or len(set(pids))!=len(pids) or not set(ids)<=set(pids)<=members
            or any(not e.heads and e.rest_id is None or e.heads and e.rest_id is not None for e in es)):
        raise ValueError('distinct source note, rest and pitch identities required')
    if any(p.pitch is None or p.pitch.alter is None for p in pitch.pitches if p.head_id in ids):
        return None
    # Ensure no independently supplied spelling contradicts the actual event.
    pm={p.head_id:p.pitch for p in pitch.pitches}
    if any(h.pitch is None or (h.pitch.letter,h.pitch.octave)!=(pm[h.id].letter,pm[h.id].octave)
           or h.accidental_conflict or (h.pitch.alter is not None and h.pitch.alter!=pm[h.id].alter)
           for e in es for h in e.heads):
        return None
    return ArcMeasureEvidence(replay.document,scope,staff,rhythm,pitch,cap,source_members)


@dataclass(frozen=True)
class ArcInterpretation:
    kind: str
    right_pitch: Pitch
    rationale: str


@dataclass(frozen=True)
class ArcSemanticRead:
    link: ArcLink
    status: str
    alternatives: tuple[ArcInterpretation,...]=()
    @property
    def favored(self):
        # Ordered suggestions are a musical prior, not a calibrated score.
        return self.alternatives[0] if self.alternatives and self.status not in ('competing-tie-links','tie-carry-ambiguous','unresolved-chain-pitch') else None


def interpret_native_arcs(links, measures):
    """Rank semantic alternatives using complete conditional voice evidence.

    All measures traversed by an arc must be available on the same
    physical staff and part. Exact duration adjacency is necessary for
    a tie. A barline may reset ordinary accidental state; a tie hypothesis
    can instead carry the left pitch to the right endpoint only.
    No events, accidental state or notation are modified.
    """
    links=tuple(links);measures=tuple(m for m in measures if m is not None)
    if any(not isinstance(l,ArcLink) for l in links):raise ValueError('positive arc links required')
    def key(m):return (m.document,m.scope.page,m.scope.id,m.staff)
    by={key(m):m for m in measures}
    if len(by)!=len(measures):raise ValueError('exclusive staff-measure evidence required')
    if len({(l.document,l.ribbon.page,l.ribbon.operation_id) for l in links})!=len(links):
        raise ValueError('distinct arc source identities required')
    reads=[]
    for l in links:
        def unresolved(status):return ArcSemanticRead(l,status)
        rows=[by.get((l.document,l.ribbon.page,sid,l.staff)) for sid in l.span.scope_ids]
        if not rows or any(m is None for m in rows):
            reads.append(unresolved('unresolved-voice-coverage'));continue
        if (l.span.document!=l.document or l.span.page!=l.ribbon.page
                or l.span.role!='unresolved-arc'
                or l.span.members!=(f'paint:{l.ribbon.operation_id}',)
                or any((m.scope.system,m.scope.part_id)!=(l.span.system,l.span.part_id) for m in rows)
                or tuple(m.scope.measure for m in rows)!=tuple(range(l.measures[0],l.measures[1]+1))):
            raise ValueError('arc span and timeline ownership differ')
        if any(not set(l.span.members)<=m.source_members for m in rows):
            reads.append(unresolved('unresolved-arc-source-membership'));continue
        # Reconstruct the time axis without requiring identical capacities.
        clock=Fraction(0);events=[];heads={}
        for m in rows:
            pm={p.head_id:p for p in m.pitch.pitches}
            for e,d in zip(m.rhythm.events,m.rhythm.durations):
                for h in e.heads:
                    if h.id in heads:raise ValueError('head source reused across measures')
                    heads[h.id]=(len(events),clock,d,m,h,pm[h.id])
                events.append(e);clock+=d
        a=heads.get(l.left_head);b=heads.get(l.right_head)
        if a is None or b is None or a[0]>=b[0] or (a[3].scope.measure,b[3].scope.measure)!=l.measures:
            reads.append(unresolved('unresolved-endpoint-membership'));continue
        i,t,d,m,h,p=a;j,u,_,n,k,q=b
        slur=ArcInterpretation('slur',q.pitch,'ordinary written pitch at the right endpoint')
        adjacent=i+1==j and t+d==u
        same_slot=(p.pitch.letter,p.pitch.octave)==(q.pitch.letter,q.pitch.octave)
        if not adjacent or not same_slot:
            reads.append(ArcSemanticRead(l,'slur-only-candidate',(slur,)));continue
        if p.pitch==q.pitch:
            tie=ArcInterpretation('tie',q.pitch,'consecutive same-voice events and identical effective spelled pitch')
            reads.append(ArcSemanticRead(l,'tie-favored-ambiguous',(tie,slur)));continue
        if (n.scope.measure==m.scope.measure+1 and k.explicit_accidental is None
                and q.basis=='key-signature' and not k.accidental_sources and k.pitch.alter is None):
            tie=ArcInterpretation('tie',p.pitch,'conditional cross-bar accidental carry at this endpoint only')
            reads.append(ArcSemanticRead(l,'tie-carry-ambiguous',(tie,slur)));continue
        reads.append(ArcSemanticRead(l,'slur-only-candidate',(slur,)))
    # Multiple arcs leaving or entering one head cannot independently
    # favor a tie. Preserve all hypotheses but suppress tie preference.
    outgoing=Counter((r.link.document,r.link.ribbon.page,r.link.left_head) for r in reads if any(a.kind=='tie' for a in r.alternatives))
    incoming=Counter((r.link.document,r.link.ribbon.page,r.link.right_head) for r in reads if any(a.kind=='tie' for a in r.alternatives))
    carry_targets={(r.link.document,r.link.ribbon.page,r.link.right_head) for r in reads if r.status=='tie-carry-ambiguous'}
    # Any downstream arc can depend on a preceding unresolved carry.
    # Propagate the uncertainty, not a chosen pitch, through the graph.
    changed=True
    while changed:
        before=len(carry_targets)
        for r in reads:
            l=r.link
            if (l.document,l.ribbon.page,l.left_head) in carry_targets:
                carry_targets.add((l.document,l.ribbon.page,l.right_head))
        changed=len(carry_targets)!=before
    result=[]
    for r in reads:
        l=r.link
        if (l.document,l.ribbon.page,l.left_head) in carry_targets:
            result.append(ArcSemanticRead(l,'unresolved-chain-pitch'))
        elif any(a.kind=='tie' for a in r.alternatives) and (outgoing[l.document,l.ribbon.page,l.left_head]>1 or incoming[l.document,l.ribbon.page,l.right_head]>1):
            result.append(ArcSemanticRead(l,'competing-tie-links',r.alternatives))
        else:result.append(r)
    return tuple(result)
