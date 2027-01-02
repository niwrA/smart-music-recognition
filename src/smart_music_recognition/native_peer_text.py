"""Positive earlier-page lyric/text evidence for native written clocks.

The original GlyphMatch remains unchanged. Text may explain exactly its
own paint but never supplies a head, timing, pitch or playback event.
"""
from dataclasses import dataclass

from .glyph_evidence import GlyphOccurrence
from .native_articulations import articulation_anchors
from .native_chord_lanes import ReviewedChordLane,calibrate_chord_lane,read_chord_lane
from .native_lyrics import calibrate_lyric_lane, read_native_lyrics
from .native_measure_scopes import MeasureScope
from .native_peer_auxiliary import _source_context, _validated_event_heads, _inside
from .native_rhythmic_slashes import SLASH_HEADS
from .native_spanning_annotations import TextAnnotationSpan, exclusive_annotation_spans
from .vector_evidence import VectorStaff
from .vector_notes import HEADS


@dataclass(frozen=True)
class ReviewedLyricLane:
    """Explicit earlier-page reviewed letters and their physical lane."""
    glyphs: tuple[GlyphOccurrence, ...]
    staff: VectorStaff
    scope: MeasureScope
    staff_index: int
    reference: str


@dataclass(frozen=True)
class PeerTextSources:
    lyric_lanes: tuple[ReviewedLyricLane, ...] = ()
    chord_lanes: tuple[ReviewedChordLane, ...] = ()


def _profile(training, page, document):
    if (not isinstance(training, ReviewedLyricLane) or not training.reference.strip()
            or not isinstance(training.staff, VectorStaff)
            or not isinstance(training.scope, MeasureScope)
            or training.scope.page >= page
            or len(training.staff.lines)!=5 or training.staff.spacing<=0
            or any(abs((r.y0+r.y1)/2-(training.staff.top+i*training.staff.spacing))
                   >.15*training.staff.spacing for i,r in enumerate(training.staff.lines))
            or not training.scope.region[1]<training.staff.top<training.staff.bottom<training.scope.region[3]
            or any(not isinstance(g,GlyphOccurrence) or g.key.document!=document
                   or g.outline_box is None or not _inside(g.outline_box,training.scope.region)
                   or g.outline_box[1]<=training.staff.bottom
                   for g in training.glyphs)):
        raise ValueError('reviewed earlier-page lyric letters in a physical staff lane required')
    return calibrate_lyric_lane(training.glyphs,training.staff,training.scope,
                                staff_index=training.staff_index)


def propose_peer_text_spans(scopes,event_read,rest_read,matches,placements,attachment_sources,text_sources):
    """Rederive literal lyrics from training evidence and current head geometry.

    Every claimed text glyph must be an unclassified, noncompeting musical
    match from the exact current page. Anchor placements must be independently
    validated. A token can span adjacent bars of one part, never instruments.
    """
    scopes,matches,placements=map(tuple,(scopes,matches,placements))
    if not isinstance(text_sources,PeerTextSources) or attachment_sources is None:
        raise ValueError('independent source geometry and earlier reviewed text required')
    head_by,rule_by,owners=_source_context(scopes,matches,attachment_sources)
    page=scopes[0].page; doc=matches[0].occurrence.key.document
    if event_read.page!=page or rest_read.page!=page:
        raise ValueError('same-page event membership required')
    profiles=tuple(_profile(t,page,doc) for t in text_sources.lyric_lanes)
    if len({(p.part_id,p.staff_index) for p in profiles})!=len(profiles):
        raise ValueError('one reviewed lyric profile per part staff required')
    by={m.operation_id:m for m in matches}
    protected=set(event_read.unresolved_heads+event_read.unresolved_relations)
    protected.update(p.numeral for p in placements)
    for e in (*event_read.events,*rest_read.events):
        protected.update(e.head_ids+e.rhythm.flag_sources+e.rhythm.dot_sources)
        protected.update(i for h in e.heads for i in h.accidental_sources)
        if e.rest_id is not None:protected.add(e.rest_id)
    valid=_validated_event_heads(event_read,attachment_sources,head_by,rule_by,owners)
    allanchors=articulation_anchors(event_read.events,attachment_sources.heads,(),page=page)
    competing=[m for m in matches if m.operation_id not in valid and
               (m.preferred in HEADS|SLASH_HEADS or any(a[0] in HEADS|SLASH_HEADS for a in m.alternatives))]
    # Keep every positively placed anchor for ambiguity detection; a nearby
    # unresolved/slash head can block a lyric attachment but never create one.
    anchors=tuple(a for a in allanchors if all(i in valid for i in a.head_ids)
                  and not any(m.operation_id not in a.head_ids
                     and (box:=m.box or m.occurrence.outline_box) is not None
                     and abs((box[0]+box[2])/2-a.centre_x)<=.8*attachment_sources.staves[a.staff].spacing
                     and box[1]<a.box[3]+3*attachment_sources.staves[a.staff].spacing
                     and box[3]>a.box[1]-3*attachment_sources.staves[a.staff].spacing
                     for m in competing))
    anchor_ids={a.head_ids for a in anchors}
    raw=tuple(m.occurrence for m in matches)
    byscope={s.id:s for s in scopes}
    def text_ok(ids):
        return all(i not in protected and i in by and by[i].status=='unresolved'
                   and by[i].preferred is None and not by[i].alternatives
                   and by[i].occurrence.outline_box is not None for i in ids)
    def span(s,ids,box,role,literal,anchors):
        if not text_ok(ids):return None
        local=sorted((q for q in scopes if (q.system,q.part_id,q.staffs)==(s.system,s.part_id,s.staffs)
                      and box[0]<q.region[2] and box[2]>q.region[0]),key=lambda q:q.measure)
        if (s not in local or not local or box[0]<local[0].region[0] or box[2]>local[-1].region[2]
                or any(not q.region[1]<=box[1]<box[3]<=q.region[3] for q in local)
                or any(b.measure!=a.measure+1 or abs(a.region[2]-b.region[0])>1e-6
                       for a,b in zip(local,local[1:]))):
            return None
        # The token must be below the selected staff and away from every
        # other physical staff lattice; an unrelated above-staff label is
        # not positive lyric evidence, regardless of textual syntax.
        if any(box[1]<st.bottom+.15*st.spacing and box[3]>st.top-.15*st.spacing
               for st in attachment_sources.staves):
            return None
        return TextAnnotationSpan(doc,page,s.system,s.part_id,tuple(q.id for q in local),
                              role,tuple(f'glyph:{i}' for i in ids),box,literal,anchors)
    out=[]
    for profile in profiles:
        tokens,seps=read_native_lyrics(profile,raw,scopes,attachment_sources.staves,anchors,page=page,document=doc)
        accepted=set()
        for t in tokens:
            s=byscope[t.scope_id]
            st=attachment_sources.staves[s.staffs[profile.staff_index]]
            if t.head_ids not in anchor_ids or t.box[1]<=st.bottom:continue
            if (r:=span(s,t.glyph_ids,t.box,'lyric-token',t.text,(t.head_ids,))) is not None:
                out.append(r);accepted.add(t.head_ids)
        for h in seps:
            if h.left_heads not in accepted or h.right_heads not in accepted:continue
            box=by[h.glyph_id].occurrence.outline_box
            if box is None:continue
            if (r:=span(byscope[h.scope_id],(h.glyph_id,),box,'lyric-separator','-',(h.left_heads,h.right_heads))) is not None:
                out.append(r)
    chord_profiles=tuple(calibrate_chord_lane(t,page=page,document=doc) for t in text_sources.chord_lanes)
    if len({(p.part_id,p.slot) for p in chord_profiles})!=len(chord_profiles):
        raise ValueError('one earlier-page chord profile per physical part lane required')
    eligible={m.operation_id for m in matches if text_ok((m.operation_id,))}
    for p in chord_profiles:
        out.extend(read_chord_lane(p,raw,scopes,attachment_sources.staves,eligible,page=page,document=doc))
    return exclusive_annotation_spans(out)


def confirmed_text_members(spans,results):
    """Use only the complete independently replayed, atomically exact roles.

    A span is not confirmed if any member is absent, any observing scope is
    missing, a member appears outside the declared span, or an atomic text
    operation also contains an unsupported member.
    """
    results=tuple(results);result=dict(results); out={sid:set() for sid in result}
    if len(result)!=len(results):raise ValueError('distinct independent regional replays required')
    for s in spans:
        if (not isinstance(s,TextAnnotationSpan) or not s.literal
                or s.role not in ('lyric-token','lyric-separator','chord-label')):continue
        wanted=set(s.members);seen=set();local={};ok=True
        for sid,r in result.items():
            here=set()
            for op in r.inventory:
                if not wanted.intersection(op.members):continue
                if (r.document!=s.document or r.page!=s.page or sid not in s.scope_ids or op.kind!='text'
                        or op.id not in r.accounted or not set(op.members)<=wanted):
                    ok=False;break
                here.update(op.members)
            if here:local[sid]=here;seen.update(here)
            if not ok:break
        if ok and seen==wanted and set(local)==set(s.scope_ids):
            for sid,ids in local.items():out[sid].update(ids)
    return out
