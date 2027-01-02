"""Reviewed part-local chord text lanes, without harmonic inference.

A document-local font or chord-like string alone is not a role. Earlier
reviewed labels establish a physical lane, size and special-glyph mapping.
The target page must independently contain multiple positive labels on a
consistent baseline of that same part and lane.
"""
from collections import defaultdict
from dataclasses import dataclass
from math import isfinite
from statistics import median

from .glyph_evidence import GlyphKey,GlyphOccurrence
from .native_annotations import chord_label_candidates
from .native_measure_scopes import MeasureScope
from .native_spanning_annotations import TextAnnotationSpan,exclusive_annotation_spans
from .vector_evidence import VectorStaff


@dataclass(frozen=True)
class ReviewedChordLabel:
    glyphs: tuple[GlyphOccurrence,...]
    scope: MeasureScope
    staves: tuple[VectorStaff,...]


@dataclass(frozen=True)
class ReviewedChordLane:
    labels: tuple[ReviewedChordLabel,...]
    text_font_objects: tuple[int,...]
    slash_keys: tuple[GlyphKey,...]
    accidental_keys: tuple[tuple[GlyphKey,str],...]
    reference: str


@dataclass(frozen=True)
class ChordLaneProfile:
    document: str
    training_through: int
    part_id: str
    staff_count: int
    slot: int
    em_spaces: float
    training: ReviewedChordLane


def _inside(box,fence):
    return (len(box)==4 and all(isfinite(v) for v in box) and
            fence[0]<=box[0]<box[2]<=fence[2] and fence[1]<=box[1]<box[3]<=fence[3])


def _slots(scope,staves):
    if (not isinstance(scope,MeasureScope) or not staves or len(staves)!=len(scope.staffs)
            or any(not isinstance(st,VectorStaff) or len(st.lines)!=5 or
                   not isfinite(st.spacing) or st.spacing<=0 or
                   not scope.region[1]<st.top<st.bottom<scope.region[3]
                   or any(abs((r.y0+r.y1)/2-(st.top+i*st.spacing))>.15*st.spacing
                          for i,r in enumerate(st.lines)) for st in staves)
            or any(a.bottom>=b.top for a,b in zip(staves,staves[1:]))):
        raise ValueError('independent ordered physical staff lattices required')
    d=.15*min(st.spacing for st in staves)
    ys=[(scope.region[1],staves[0].top-d)]
    ys.extend((a.bottom+d,b.top-d) for a,b in zip(staves,staves[1:]))
    ys.append((staves[-1].bottom+d,scope.region[3]))
    return tuple((scope.region[0],t,scope.region[2],b) for t,b in ys)


def calibrate_chord_lane(training,*,page,document):
    """Validate explicitly reviewed earlier-page token examples and source keys."""
    if (not isinstance(training,ReviewedChordLane) or not training.reference.strip()
            or len(training.labels)<2
            or any(not isinstance(e,ReviewedChordLabel) or not isinstance(e.scope,MeasureScope)
                   or e.scope.page>=page or len(e.glyphs)<2
                   or any(not isinstance(g,GlyphOccurrence) or g.page!=e.scope.page or
                          g.key.document!=document or g.outline_box is None for g in e.glyphs)
                   for e in training.labels)
            or len({e.scope.part_id for e in training.labels})!=1
            or len({len(e.staves) for e in training.labels})!=1
            or len({e.scope.id for e in training.labels})<2
            or len({(g.page,g.operation_id) for e in training.labels for g in e.glyphs})
                !=sum(len(e.glyphs) for e in training.labels)):
        raise ValueError('distinct reviewed chord labels in earlier physical measures required')
    keys={g.key for e in training.labels for g in e.glyphs}
    if (not training.text_font_objects or len(set(training.text_font_objects))!=len(training.text_font_objects)
            or len(dict(training.accidental_keys))!=len(training.accidental_keys)
            or len(set(training.slash_keys))!=len(training.slash_keys)
            or not set(training.slash_keys)<=keys or not set(dict(training.accidental_keys))<=keys
            or not set(training.text_font_objects)<={g.key.font_object for e in training.labels for g in e.glyphs}):
        raise ValueError('text and special-glyph identities must occur in reviewed training')
    slots=[];sizes=[]
    for e in training.labels:
        gs=e.glyphs
        region=_slots(e.scope,e.staves)
        fits=[i for i,r in enumerate(region) if all(_inside(g.outline_box,r) for g in gs)]
        if len(fits)!=1:raise ValueError('one nonstaff lane per reviewed chord required')
        slots.extend(fits)
        rows=chord_label_candidates(gs,document=document,page=e.scope.page,region=region[fits[0]],
              text_font_objects=training.text_font_objects,slash_keys=training.slash_keys,
              accidental_keys=dict(training.accidental_keys))
        if len(rows)!=1 or set(rows[0].glyph_ids)!={g.operation_id for g in gs}:
            raise ValueError('complete explicit reviewed chord label required')
        scale=min(st.spacing for st in e.staves)
        sizes.extend(g.em_height/scale for g in gs if g.key.font_object in training.text_font_objects)
    if len(set(slots))!=1 or not sizes or max(sizes)/min(sizes)>1.12:
        raise ValueError('one consistent earlier-page chord lane and text size required')
    return ChordLaneProfile(document,max(e.scope.page for e in training.labels),
            training.labels[0].scope.part_id,len(training.labels[0].staves),slots[0],median(sizes),training)


def read_chord_lane(profile,glyphs,scopes,staves,eligible,*,page,document):
    """Match complete labels in a physically joined lane, not arbitrary text.

    The eligible set comes from current noncompeting glyph evidence. A row is
    corroborated by at least two disjoint literal labels on the same baseline;
    a single chord-like fragment, a root letter alone or an unsupported
    intervening glyph is deliberately not enough.
    """
    glyphs,scopes=tuple(glyphs),tuple(scopes)
    if (document!=profile.document or page<=profile.training_through
            or any(g.page!=page or g.key.document!=document for g in glyphs)
            or len({g.operation_id for g in glyphs})!=len(glyphs)):
        raise ValueError('distinct later same-document glyph occurrences required')
    groups=defaultdict(list);by={g.operation_id:g for g in glyphs}
    for scope in scopes:
        if scope.page!=page:raise ValueError('exact source page scopes required')
        if scope.part_id==profile.part_id and len(scope.staffs)==profile.staff_count:
            groups[scope.system,scope.staffs].append(scope)
    t=profile.training;out=[]
    for (system,staff_ids),ss in sorted(groups.items()):
        ss.sort(key=lambda s:s.measure)
        local=tuple(staves[i] for i in staff_ids); spacing=min(st.spacing for st in local)
        if any(b.measure!=a.measure+1 or abs(a.region[2]-b.region[0])>1e-6
               for a,b in zip(ss,ss[1:])):continue
        regions=[_slots(s,local)[profile.slot] for s in ss]
        if len({r[1::2] for r in regions})!=1:continue
        region=(regions[0][0],regions[0][1],regions[-1][2],regions[-1][3])
        labels=chord_label_candidates(glyphs,document=document,page=page,region=region,
                    text_font_objects=t.text_font_objects,slash_keys=t.slash_keys,
                    accidental_keys=dict(t.accidental_keys))
        accepted=[]
        for c in labels:
            if not set(c.glyph_ids)<=eligible:continue
            if any(c.box[1]<st.bottom+.15*st.spacing and c.box[3]>st.top-.15*st.spacing
                   for st in staves):continue
            gs=[by[i] for i in c.glyph_ids]
            ordinary=[g for g in gs if g.key.font_object in t.text_font_objects]
            if not ordinary or any(abs(g.em_height/spacing/profile.em_spaces-1)>.15 for g in ordinary):continue
            y=median(g.origin[1] for g in ordinary)
            accepted.append((c,y))
        # Corroboration must be independent of the current string. Multiple
        # labels on an unrelated second baseline cannot validate one another.
        for c,y in accepted:
            if not any(d!=c and abs(z-y)<=.25*spacing for d,z in accepted):continue
            ids=tuple(s.id for s in ss if c.box[0]<s.region[2] and c.box[2]>s.region[0])
            if not ids:continue
            out.append(TextAnnotationSpan(document,page,system,profile.part_id,ids,'chord-label',
                                      tuple(f'glyph:{i}' for i in c.glyph_ids),c.box,c.label))
    return exclusive_annotation_spans(out)
