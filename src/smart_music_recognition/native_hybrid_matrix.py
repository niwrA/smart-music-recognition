"""Explicit sparse candidate matrix: no replacement of missing score material."""
from dataclasses import dataclass
from fractions import Fraction as F
from .native_hybrid import HybridPart, HybridMeasure, timing_rows
from .native_export import CLEFS
from .native_octave_export import HybridOctaveSpan, plan_octave_export


@dataclass(frozen=True)
class HybridPartContext:
    id: str
    name: str
    clefs: tuple[str,...]
    fifths: int
    meter: tuple[int,int]


@dataclass(frozen=True)
class MatrixOctaveSpan:
    """Reviewed octave span with explicit inclusive start-to-stop measure run."""
    part_id: str
    measure_numbers: tuple[str,...]
    span: HybridOctaveSpan


@dataclass(frozen=True)
class HybridMatrix:
    contexts: tuple[HybridPartContext,...]
    measure_numbers: tuple[str,...]
    cells: tuple[HybridMeasure,...]
    missing: tuple[tuple[str,str],...]
    complete_runs: tuple[tuple[str,...],...]
    octave_spans: tuple[MatrixOctaveSpan,...] = ()

    @property
    def complete(self):
        return not self.missing

    def parts(self,measure_numbers=None):
        """Assemble all cells or one explicitly requested contiguous complete run."""
        selected=self.measure_numbers if measure_numbers is None else tuple(map(str,measure_numbers))
        if not selected or selected[0] not in self.measure_numbers:
            raise ValueError('explicit nonempty declared measure run required')
        start=self.measure_numbers.index(selected[0])
        if self.measure_numbers[start:start+len(selected)]!=selected:
            raise ValueError('noncontiguous or unordered measure selection')
        if any(n in selected for _,n in self.missing):
            raise ValueError('incomplete score matrix; no missing material synthesized')
        for bound in self.octave_spans:
            if set(selected)&set(bound.measure_numbers) and not set(bound.measure_numbers)<=set(selected):
                raise ValueError('selection cuts through reviewed octave span')
        by={(m.scope.part_id,m.number):m for m in self.cells}
        return tuple(HybridPart(p.id,p.name,p.clefs,p.fifths,p.meter,
                                tuple(by[p.id,n] for n in selected),
                                tuple(b.span for b in self.octave_spans
                                      if b.part_id==p.id and set(b.measure_numbers)<=set(selected)))
                     for p in self.contexts)


def inspect_hybrid_matrix(contexts,measure_numbers,candidates,*,octave_spans=()):
    """Inspect explicit ordered cells, retaining gaps instead of padding them.

    Validate candidate timing, document/part membership, aligned physical
    columns and exclusive glyph ownership before reporting complete runs.
    Final export still checks staff bindings and serialized XML independently.
    Complete means only the declared musical subset, not all score markings.
    A supplied octave span must already have complete reviewed source evidence.
    Runs cannot clip that span or silently omit its sounding-pitch projection.
    """
    contexts=tuple(contexts);numbers=tuple(map(str,measure_numbers));cells=tuple(candidates)
    if (not contexts or not numbers or any(not n for n in numbers) or len(set(numbers))!=len(numbers)
            or any(not isinstance(p,HybridPartContext) or not p.id or not p.name or not p.clefs
                   or any(c not in CLEFS for c in p.clefs)
                   or type(p.fifths) is not int or not -7<=p.fifths<=7
                   or len(p.meter)!=2 or any(type(i) is not int or i<=0 for i in p.meter) for p in contexts)
            or len({p.id for p in contexts})!=len(contexts)):
        raise ValueError('explicit unique part contexts and measure order required')
    ctx={p.id:p for p in contexts};by={};docs=set();columns={};sources=set()
    for m in cells:
        if not isinstance(m,HybridMeasure):raise ValueError('physical hybrid measure required')
        s=m.scope;k=(s.part_id,m.number);p=ctx.get(s.part_id)
        if p is None or m.number not in numbers or k in by or len(s.staffs)!=len(p.clefs) or len(set(s.staffs))!=len(s.staffs):
            raise ValueError('duplicate, unexpected or incomplete candidate cell')
        docs.add(m.document);loc=(s.page,s.system,s.measure)
        if len(docs)!=1 or s.page<1 or min(s.system,s.measure)<0 or columns.setdefault(m.number,loc)!=loc:
            raise ValueError('different document or unaligned physical column')
        _,ids=timing_rows(m,F(4*p.meter[0],p.meter[1]));physical={(m.document,s.page,i) for i in ids}
        if sources&physical:raise ValueError('reused source glyph across candidate cells')
        sources.update(physical);by[k]=m
    locs=[columns[n] for n in numbers if n in columns]
    if any(a>=b for a,b in zip(locs,locs[1:])):raise ValueError('physical measure order differs')
    missing=tuple((p.id,n) for n in numbers for p in contexts if (p.id,n) not in by)
    spans=tuple(octave_spans);strokes=set();labels=set();occupied=set()
    if spans:
        try: numeric=[int(n) for n in numbers]
        except ValueError:raise ValueError('matrix octave spans require numeric measure order')
        if any(b!=a+1 for a,b in zip(numeric,numeric[1:])):
            raise ValueError('matrix octave spans require an explicit consecutive measure order')
    for b in spans:
        if not isinstance(b,MatrixOctaveSpan) or b.part_id not in ctx or not b.measure_numbers:
            raise ValueError('explicit part and measure coverage required for matrix octave span')
        bn=b.measure_numbers
        if not isinstance(bn,tuple) or bn[0] not in numbers:
            raise ValueError('octave coverage outside declared matrix')
        start=numbers.index(bn[0])
        if numbers[start:start+len(bn)]!=bn or any((b.part_id,n) not in by for n in bn):
            raise ValueError('octave span requires contiguous present cells in its own part')
        p=ctx[b.part_id]
        part=HybridPart(p.id,p.name,p.clefs,p.fifths,p.meter,
                        tuple(by[p.id,n] for n in bn),(b.span,))
        plan=plan_octave_export(part)
        if ({n for n,_ in plan.before}!={bn[0]} or {n for n,_ in plan.after}!={bn[-1]}):
            raise ValueError('declared octave coverage differs from actual endpoints')
        keys={(b.part_id,n,g) for n,g in plan.shifts}
        if (labels&plan.glyph_sources or sources&plan.glyph_sources
                or strokes&plan.stroke_sources or occupied&keys):
            raise ValueError('reused octave annotation or overlapping shifted event')
        labels.update(plan.glyph_sources);strokes.update(plan.stroke_sources);occupied.update(keys)
    # Independent span plans can share an unshifted rest even if their
    # shifted pitched-event sets do not overlap. Recheck all touching span
    # ranges together, while allowing unrelated missing runs elsewhere.
    for p in contexts:
        remaining=[b for b in spans if b.part_id==p.id]
        while remaining:
            group=[remaining.pop()];covered=set(group[0].measure_numbers)
            while True:
                touching=[b for b in remaining if covered.intersection(b.measure_numbers)]
                if not touching:break
                for b in touching:
                    remaining.remove(b);group.append(b);covered.update(b.measure_numbers)
            if len(group)>1:
                plan_octave_export(HybridPart(p.id,p.name,p.clefs,p.fifths,p.meter,
                    tuple(by[p.id,n] for n in numbers if n in covered),tuple(b.span for b in group)))
    # Any missing ensemble column inside a span makes the entire span unsafe
    # to export as an ensemble fragment. Propagate through intersecting spans.
    gaps={n for _,n in missing}
    while True:
        expanded=gaps.union(*(set(b.measure_numbers) for b in spans if gaps.intersection(b.measure_numbers)))
        if expanded==gaps:break
        gaps=expanded
    runs=[];run=[]
    for n in numbers:
        if n in gaps:
            if run:runs.append(tuple(run));run=[]
        else:run.append(n)
    if run:runs.append(tuple(run))
    return HybridMatrix(contexts,numbers,cells,missing,tuple(runs),spans)
