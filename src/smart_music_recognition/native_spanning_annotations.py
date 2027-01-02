"""Conservative same-part annotation spans across physical measure fences.

Positive recognition happens in a joined, vertically fenced annotation
lane. Independent paint replay must then corroborate every shared source
operation. Cross-part crossings and unknown roles always remain blocked.
"""
from collections import defaultdict
from dataclasses import dataclass
from math import isfinite

from .native_annotations import (filled_hairpin, stroked_hairpins,
    chord_label_candidates, dynamic_label_candidates, embedded_dynamic_candidates, performance_label_candidates)
from .native_measure_scopes import _matching_region


@dataclass(frozen=True)
class AnnotationSpan:
    document: str
    page: int
    system: int
    part_id: str
    scope_ids: tuple[str,...]
    role: str
    members: tuple[str,...]
    box: tuple[float,float,float,float]


@dataclass(frozen=True)
class TextAnnotationSpan(AnnotationSpan):
    """Literal source text plus source-owned lyric anchor groups, if any."""
    literal: str
    anchor_heads: tuple[tuple[int,...], ...] = ()


@dataclass(frozen=True)
class SpanCrossingRead:
    explained: tuple
    unresolved: tuple


def propose_annotation_spans(scopes,staves,glyphs,paths,*,document,page,
                             text_font_objects=(),slash_keys=(),strokes=(),dynamic_matches=(),chord_accidental_keys=None):
    """Search contiguous same-part lanes without clipping at a barline.

    Only bounded, positive hairpin and chord/dynamic label geometries
    are proposed. Paired stroke hairpins also receive whole-local claims;
    each joined lane must exist in every participating measure. There is
    no tie/slur, lyric, rhythmic or cross-system assignment.
    Candidate sources with competing roles are omitted.
    """
    scopes=tuple(scopes);glyphs=tuple(glyphs);paths=tuple(paths);strokes=tuple(strokes);dynamic_matches=tuple(dynamic_matches)
    if (len({s.id for s in scopes})!=len(scopes) or any(s.page!=page for s in scopes)
            or any(g.page!=page or g.key.document!=document for g in glyphs)
            or any(p.page!=page for p in paths)):
        raise ValueError('distinct same-page scopes and source evidence required')
    # Validate dynamic evidence even when no annotation lane is available.
    if dynamic_matches:
        embedded_dynamic_candidates(dynamic_matches,document=document,page=page,region=(0,0,0,0),spacing=1)
    groups=defaultdict(list)
    for s in scopes:groups[s.system,s.part_id,s.staffs].append(s)
    candidates=[]
    for (system,part,staffs),ss in groups.items():
        ss.sort(key=lambda s:s.measure)
        if not staffs or any(not 0<=i<len(staves) for i in staffs):
            raise ValueError('valid staff scope required')
        spacing=min(staves[i].spacing for i in staffs)
        if not isfinite(spacing) or spacing<=0:raise ValueError('positive staff spacing required')
        if any(b.measure!=a.measure+1 or abs(a.region[2]-b.region[0])>1e-6
               or a.region[1]!=b.region[1] or a.region[3]!=b.region[3]
               for a,b in zip(ss,ss[1:])):
            continue
        # Partition each vertical lane into maximal contiguous runs.
        # A narrow measure with no eligible lane need not suppress all
        # other measures, but a candidate may never bridge that gap.
        lane_rows=defaultdict(list)
        for k,scope in enumerate(ss):
            for lane in scope.annotation_lanes:
                lane_rows[lane[1],lane[3]].append(k)
        for (t,b),indices in sorted(lane_rows.items()):
            runs=[]
            for k in sorted(set(indices)):
                if not runs or k!=runs[-1][-1]+1:runs.append([k])
                else:runs[-1].append(k)
            for run in runs:
                local=[ss[k] for k in run]
                region=(local[0].region[0]+.15*spacing,t,local[-1].region[2]-.15*spacing,b)
                def add(role,members,box,*,allow_local=False):
                    ids=tuple(s.id for s in local if box[0]<s.region[2] and box[2]>s.region[0])
                    if len(ids)>1 or (allow_local and len(ids)==1):
                        candidates.append(AnnotationSpan(document,page,system,part,ids,role,tuple(sorted(members)),box))
                for h in stroked_hairpins(strokes,spacing=spacing,region=region):
                    add('hairpin',h.sources,h.box,allow_local=True)
                for c in embedded_dynamic_candidates(dynamic_matches,document=document,page=page,
                                                     region=region,spacing=spacing):
                    add('dynamic:'+c.label,(f'glyph:{i}' for i in c.glyph_ids),c.box,allow_local=True)
                for c in performance_label_candidates(glyphs,document=document,page=page,region=region,
                                                      text_font_objects=text_font_objects):
                    add('performance:'+c.label,(f'glyph:{i}' for i in c.glyph_ids),c.box,allow_local=True)
                for p in paths:
                    h=filled_hairpin(p,spacing=spacing,region=region)
                    if h:add('hairpin',(f'paint:{h.operation_id}',),h.box,allow_local=True)
                if len(local)<2:continue
                kw=dict(document=document,page=page,region=region,text_font_objects=text_font_objects)
                for c in chord_label_candidates(glyphs,**kw,slash_keys=slash_keys,accidental_keys=chord_accidental_keys):
                    add('chord-label',(f'glyph:{i}' for i in c.glyph_ids),c.box)
                for c in dynamic_label_candidates(glyphs,**kw):
                    add('dynamic-label',(f'glyph:{i}' for i in c.glyph_ids),c.box)
    return exclusive_annotation_spans(candidates)


def exclusive_annotation_spans(candidates):
    """Filter competing positive roles across independently proposed families."""
    candidates=tuple(candidates)
    counts=defaultdict(int)
    for c in candidates:
        for m in c.members:counts[c.document,c.page,m]+=1
    return tuple(c for c in candidates if all(counts[c.document,c.page,m]==1 for m in c.members))


def spanning_scope_claims(scope,spans,*,document):
    members=set()
    for c in spans:
        if c.document!=document or c.page!=scope.page:raise ValueError('exact source page required')
        if scope.id in c.scope_ids:
            if (scope.system,scope.part_id)!=(c.system,c.part_id):
                raise ValueError('span ownership differs')
            members.update(c.members)
    return tuple(sorted(members))


def classify_annotation_crossings(scopes,results,crossings,spans,*,rule_members=None):
    """Explain only atomic crossings wholly supported by one positive span.

    A source operation may contain multiple glyphs or paths; all members
    must belong to the same candidate. Replay must independently account
    for the operation in every observed region. Do not remove crossings
    from the visual audit; return a separate semantic disposition.
    """
    scopes=tuple(scopes);results=tuple(results);crossings=tuple(crossings);spans=tuple(spans)
    by={s.id:s for s in scopes};rr=dict(results);aliases=dict(rule_members or {})
    if (len(by)!=len(scopes) or len(rr)!=len(results)
            or any(sid not in by or not _matching_region(by[sid],r) for sid,r in results)
            or len({r.document for _,r in results})>1):
        raise ValueError('matching source regions required')
    doc=next(iter(rr.values())).document if rr else None
    if any(c.document!=doc or any(sid not in by or
           (by[sid].page,by[sid].system,by[sid].part_id)!=(c.page,c.system,c.part_id)
           for sid in c.scope_ids) for c in spans):
        raise ValueError('span source and ownership must match')
    ops={sid:{p.id:p for p in r.inventory} for sid,r in results}
    explained=[];unresolved=[]
    for x in crossings:
        ids=x.scope_ids
        if (x.kind!='cross-measure' or len(x.part_ids)!=1 or len(ids)<2
                or len(set(ids))!=len(ids) or any(sid not in rr for sid in ids)
                or len({(by[sid].page,by[sid].system,by[sid].part_id) for sid in ids})!=1
                or any(x.operation_id not in ops[sid] or x.operation_id not in rr[sid].accounted for sid in ids)):
            unresolved.append(x);continue
        atom=ops[ids[0]][x.operation_id]
        if any(ops[sid][x.operation_id]!=atom for sid in ids):
            raise ValueError('source operation differs across regions')
        # All actual source members, not merely one recognized component.
        fits=[c for c in spans if set(ids)<=set(c.scope_ids) and atom.members
              and set(atom.members)<={aliases.get(m,m) for m in c.members}]
        if len(fits)==1:explained.append(x)
        else:unresolved.append(x)
    return SpanCrossingRead(tuple(explained),tuple(unresolved))
