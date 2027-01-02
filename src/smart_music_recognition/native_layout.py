"""Native system/instrument layout and physical measure order.

A spanning system line is not a part connector; a shared group barline
(e.g. strings) is not evidence that the staves are one instrument.
Text labels aligned to one staff or the midpoint of a bounded staff group
provide the independent part anchor. Never merge unlabeled staves by pitch.
"""
from dataclasses import dataclass
from math import isfinite
from statistics import median
from .vector_evidence import paired_bar_boundaries
from .native_score import StaffBinding, StaffOwnership

@dataclass(frozen=True)
class MarginLabel:
    text: str
    box: tuple[float,float,float,float]
    source: str
    def __post_init__(self):
        l,t,r,b=self.box
        if not self.text.strip() or not self.source or not all(isfinite(x) for x in self.box) or l>=r or t>=b:
            raise ValueError("invalid margin label")

@dataclass(frozen=True)
class PartGroup:
    staffs: tuple[int,...]
    label: MarginLabel|None
    support: tuple[str,...]

@dataclass(frozen=True)
class SystemLayout:
    page: int
    index: int
    staffs: tuple[int,...]
    parts: tuple[PartGroup,...]
    boundaries: tuple[float,...]
    boundary_sources: tuple[tuple[str,...],...]
    status: str

def margin_labels(page,*,text_fonts):
    """Extract native text words from explicitly selected ordinary text fonts.
    Music font glyphs and neighboring system/bar numbers are not name words.
    Merge adjacent words only at the same baseline and close horizontal gap.
    """
    fonts=set(text_fonts)
    rows=[]
    for i,w in enumerate(page.extract_words(extra_attrs=["fontname"])):
        if w["fontname"] not in fonts or not any(c.isalpha() for c in w["text"]) and not w["text"].isdigit():continue
        rows.append((w["x0"],w["top"],w["x1"],w["bottom"],w["text"],f"word:{i}"))
    groups=[]
    for l,t,r,b,word,source in sorted(rows,key=lambda a:((a[1]+a[3])/2,a[0])):
        # Compare baseline and gap; normal text-only words may contain digits.
        candidates=[g for g in groups if abs((g[1]+g[3]-t-b)/2)<=.18*(b-t) and 0<=l-g[2]<=.8*(b-t)]
        if len(candidates)==1:
            g=candidates[0];g[2]=r;g[1]=min(g[1],t);g[3]=max(g[3],b);g[4]+=" "+word;g[5]+=","+source
        else:groups.append([l,t,r,b,word,source])
    return tuple(MarginLabel(g[4],tuple(g[:4]),g[5]) for g in groups)

def _same_edge(a,b):
    s=min(a.spacing,b.spacing)
    return abs(a.left-b.left)<=.2*s and abs(a.right-b.right)<=.2*s

def _connectors(rules,a,b,*,exact=False):
    s=min(a.spacing,b.spacing)
    return tuple(r for r in rules if abs((r.x0+r.x1)/2-a.left)<=.3*s
                 and r.x1-r.x0<=.6*s and r.thickness<=.6*s
                 and r.y0<=a.top+.25*s and r.y1>=b.bottom-.25*s
                 and (not exact or abs(r.y0-a.top)<=.35*s and abs(r.y1-b.bottom)<=.35*s))

def _bar_grid(rules,staves,indices):
    # Independent within-staff spans. A consensus grid must cover every
    # staff, including split groups, even if a barline spans many staves.
    grids=[]
    for i in indices:
        a=staves[i];s=a.spacing; candidates=[]
        for r in rules:
            x=(r.x0+r.x1)/2
            if (r.x1-r.x0<=.65*s and r.thickness<=.65*s
                and r.y0<=a.top+.2*s and r.y1>=a.bottom-.2*s
                and a.left-.4*s<=x<=a.right+.4*s):
                candidates.append((x,r.source))
        groups=[]
        for x,src in sorted(candidates):
            if groups and x-groups[-1][-1][0]<=1.1*s:groups[-1].append((x,src))
            else:groups.append([(x,src)])
        grids.append(tuple((median(x for x,_ in g),tuple(k for _,k in g)) for g in groups))
    if not grids:return (),()
    s=min(staves[i].spacing for i in indices)
    positions=[];sources=[]
    # Intersect independently visible vertical spans, avoiding isolated
    # full-height stems. Multiple close matches are not silently resolved.
    for x,ids in grids[0]:
        col=[(x,ids)]
        for grid in grids[1:]:
            found=[(y,ss) for y,ss in grid if abs(y-x)<=.5*s]
            if len(found)!=1:break
            col.append(found[0])
        if len(col)!=len(grids):continue
        xs=[y for y,_ in col]
        if max(xs)-min(xs)>.5*s:return (),()
        # Two-staff and larger systems require some spanning evidence,
        # not merely vertically coincident notes or stems.
        if len(indices)>1:
            all_ids={k for _,ss in col for k in ss}
            spanning=any(r.source in all_ids and any(r.y0<=staves[i].top+.25*s and r.y1>=staves[j].bottom-.25*s for i,j in zip(indices,indices[1:])) for r in rules)
            if not spanning:continue
        positions.append(median(xs));sources.append(tuple(sorted({k for _,ss in col for k in ss})))
    if len(positions)<2:return (),()
    a=staves[indices[0]]
    if not all(any(r.source in ids and abs((r.x0+r.x1)/2-edge)<=.5*s for r in rules) for ids,edge in ((sources[0],a.left),(sources[-1],a.right))):return (),()
    return tuple(positions),tuple(sources)

def analyze_native_layout(rules,staves,labels,*,page):
    """Propose ordered systems and part groups with source provenance.

    A labeled system requires a unique exhaustive tiling by single-staff
    labels and centered multi-staff labels with shared internal bar evidence.
    An unlabeled two-staff system is a geometric anonymous pair only.
    """
    staves=tuple(staves);labels=tuple(labels);rules=tuple(rules)
    if page<1 or any(a.bottom>=b.top for a,b in zip(staves,staves[1:])):raise ValueError("ordered page staff lattices required")
    if not staves:return ()
    systems=[[0]]
    for i,(a,b) in enumerate(zip(staves,staves[1:]),1):
        if _same_edge(a,b) and _connectors(rules,a,b):systems[-1].append(i)
        else:systems.append([i])
    out=[]
    for ix,inds in enumerate(systems):
        a,b=staves[inds[0]],staves[inds[-1]];s=min(staves[i].spacing for i in inds)
        bounds,bsources=_bar_grid(rules,staves,inds)
        local=[l for l in labels if l.box[2]<a.left-.15*s and a.top-s< (l.box[1]+l.box[3])/2 <b.bottom+s]
        options={}
        for start in range(len(inds)):
            rows=[]
            for end in range(start,min(start+3,len(inds))):
                ss=tuple(inds[start:end+1]);u,v=staves[ss[0]],staves[ss[-1]]
                center=(u.top+v.bottom)/2
                names=[l for l in local if abs((l.box[1]+l.box[3])/2-center)<=.85*s and u.left-24*s<l.box[0]]
                if len(names)!=1:continue
                if len(ss)>1:
                    # An individually centered label inside a wider
                    # barline group is evidence against merging parts.
                    if any(l is not names[0] and any(abs((l.box[1]+l.box[3])/2-(staves[i].top+staves[i].bottom)/2)<=.85*s for i in ss) for l in local):continue
                    try:bars=paired_bar_boundaries(rules,u,v)
                    except ValueError:continue
                    internal=tuple(r.source for x in bars if x.role=="internal" for r in x.rules)
                    if not internal:continue
                else:internal=tuple(r.source for r in u.lines)
                rows.append((end+1,PartGroup(ss,names[0],internal)))
            options[start]=rows
        solutions=[]
        def walk(start,parts):
            if len(solutions)>1:return
            if start==len(inds):
                if len({p.label.source for p in parts})==len(parts):solutions.append(tuple(parts))
                return
            for end,g in options[start]:walk(end,parts+[g])
        walk(0,[])
        if len(solutions)==1:parts=solutions[0];status="labeled-candidate"
        elif not local and len(inds) in (1,2) and (len(inds)==1 or _connectors(rules,a,b,exact=True)):
            parts=(PartGroup(tuple(inds),None,tuple(r.source for r in _connectors(rules,a,b,exact=True))),);status="anonymous-candidate"
        else:parts=();status="unresolved-parts"
        out.append(SystemLayout(page,ix,tuple(inds),parts,bounds,bsources,status))
    return tuple(out)

def bind_layout(layout,*,part_ids,expected_labels=None):
    """Bind one resolved system, explicitly selecting stable part identities.
    If label aliases are supplied, every observed label must match its
    corresponding independent allowed spelling; never silently shift parts.
    """
    ids=tuple(part_ids)
    if not layout.parts or len(ids)!=len(layout.parts) or len(set(ids))!=len(ids) or not all(ids):
        raise ValueError("exact resolved group count required")
    if expected_labels is not None:
        if len(expected_labels)!=len(ids):raise ValueError("alias scope mismatch")
        for group,aliases in zip(layout.parts,expected_labels):
            if group.label is None or group.label.text.casefold() not in {x.casefold() for x in aliases}:
                raise ValueError("unconfirmed instrument label")
    return StaffOwnership(tuple(StaffBinding(layout.page,layout.index,i,p,j+1,
          f"native layout: {group.label.text if group.label else 'anonymous'}; {','.join(group.support)}")
          for p,group in zip(ids,layout.parts) for j,i in enumerate(group.staffs)))

def physical_measure_ordinals(layouts):
    """Number physical intervals in page/system order; no printed numbering
    or reference notes enter this calculation. Missing grids break scope.
    """
    rows=[];ordinal=1;previous=None
    for layout in layouts:
        key=layout.page,layout.index
        if previous is not None and not (key==(previous[0],previous[1]+1) or key==(previous[0]+1,0)):
            raise ValueError("noncontiguous system scope")
        if len(layout.boundaries)<2:raise ValueError("unresolved physical bar grid")
        for i,(a,b) in enumerate(zip(layout.boundaries,layout.boundaries[1:])):
            rows.append((layout.page,layout.index,i,ordinal,a,b));ordinal+=1
        previous=key
    return tuple(rows)

def layout_bar_boundaries(layout,rules):
    """Project the corroborated geometry with retained source-rule IDs."""
    from .vector_evidence import BarBoundary
    by={r.source:r for r in rules}
    if len(layout.boundaries)!=len(layout.boundary_sources):raise ValueError("invalid boundary evidence")
    return tuple(BarBoundary(x,tuple(by[k] for k in ids),
                 "left-edge" if i==0 else "right-edge" if i==len(layout.boundaries)-1 else "internal")
                 for i,(x,ids) in enumerate(zip(layout.boundaries,layout.boundary_sources)))

@dataclass(frozen=True)
class HeadOwnershipCandidate:
    page: int
    operation_id: int
    part_id: str|None
    measure: int|None
    candidate_staffs: tuple[int,...]
    candidate_parts: tuple[str,...]

def inventory_head_ownership(heads,bindings):
    """Inventory notehead sources independently of pitch and rhythm.

    A head with competing staff positions inside one part may establish
    candidate part ownership, but ambiguity across parts or measures must
    remain unresolved. Never use a reference score to assign ownership.
    """
    lookup={(b.page,b.staff):b for b in bindings.bindings}
    result=[];seen=set()
    for h in heads:
        key=(h.match.page,h.match.operation_id)
        if key in seen:raise ValueError("duplicate source head")
        seen.add(key)
        positions=tuple(h.positions)
        staffs=tuple(sorted({p.staff for p in positions}))
        owners=[lookup.get((key[0],p.staff)) for p in positions]
        parts=tuple(sorted({b.part_id for b in owners if b is not None}))
        possible={(b.system,b.part_id,p.measure) for b,p in zip(owners,positions) if b is not None}
        unique=next(iter(possible)) if len(possible)==1 and all(b is not None for b in owners) else None
        result.append(HeadOwnershipCandidate(*key,unique[1] if unique else None,
                            unique[2] if unique else None,staffs,parts))
    return tuple(result)

def align_reference_ordinals(layouts,reference_numbers,*,alignment_basis):
    """Align the physical grid to reference measure order, not musical notes.

    Every explicitly mapped reference part must have the same number of
    unique measure labels in sequence. Equal total is necessary, not proof
    that split/merged bars do not compensate. Caller documents independent
    page/section anchors before interpreting agreement.
    """
    if not alignment_basis.strip() or not reference_numbers:raise ValueError("independent alignment basis required")
    physical=physical_measure_ordinals(layouts)
    result={}
    for part,labels in reference_numbers.items():
        nums=tuple(map(str,labels))
        if not part or len(nums)!=len(physical) or len(set(nums))!=len(nums) or not all(nums):
            raise ValueError("reference part measure sequence does not cover physical grid")
        result[part]=tuple((ordinal,num) for (_,_,_,ordinal,_,_),num in zip(physical,nums))
    return result

@dataclass(frozen=True)
class PartIdentity:
    part_id: str
    staff_count: int
    aliases: tuple[str,...]

class FrozenPartProfile:
    """Transfer explicitly established labels and staff counts to later systems.

    Abbreviations are reviewed aliases, not guessed by fuzzy similarity.
    A missing/reordered/new part or ambiguous alias stops the transfer.
    """
    def __init__(self,anchor,*,part_ids,additional_aliases=None):
        ids=tuple(part_ids);extra={} if additional_aliases is None else additional_aliases
        if anchor.status!="labeled-candidate" or not anchor.parts or not set(extra)<=set(ids):
            raise ValueError("named anchor and scoped aliases required")
        bind_layout(anchor,part_ids=ids)
        self.anchor=(anchor.page,anchor.index)
        self.parts=tuple(PartIdentity(p,len(g.staffs),tuple(dict.fromkeys((g.label.text,*extra.get(p,())))))
                         for p,g in zip(ids,anchor.parts))
        names=[a.casefold().strip() for p in self.parts for a in p.aliases]
        if len(set(names))!=len(names) or not all(names):
            raise ValueError("aliases must be nonempty and unique across parts")
    def bind(self,layout):
        if (layout.page,layout.index)<self.anchor or layout.status!="labeled-candidate":
            raise ValueError("layout outside named profile scope")
        if tuple(len(g.staffs) for g in layout.parts)!=tuple(p.staff_count for p in self.parts):
            raise ValueError("staff counts differ from anchored parts")
        return bind_layout(layout,part_ids=tuple(p.part_id for p in self.parts),
                           expected_labels=tuple(p.aliases for p in self.parts))
