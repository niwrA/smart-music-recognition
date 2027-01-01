"""Explicit sparse candidate matrix: no replacement of missing score material."""
from dataclasses import dataclass
from fractions import Fraction as F
from .native_hybrid import HybridPart, HybridMeasure, timing_rows
from .native_export import CLEFS


@dataclass(frozen=True)
class HybridPartContext:
    id: str
    name: str
    clefs: tuple[str,...]
    fifths: int
    meter: tuple[int,int]


@dataclass(frozen=True)
class HybridMatrix:
    contexts: tuple[HybridPartContext,...]
    measure_numbers: tuple[str,...]
    cells: tuple[HybridMeasure,...]
    missing: tuple[tuple[str,str],...]
    complete_runs: tuple[tuple[str,...],...]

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
        by={(m.scope.part_id,m.number):m for m in self.cells}
        return tuple(HybridPart(p.id,p.name,p.clefs,p.fifths,p.meter,
                                tuple(by[p.id,n] for n in selected)) for p in self.contexts)


def inspect_hybrid_matrix(contexts,measure_numbers,candidates):
    """Inspect explicit ordered cells, retaining gaps instead of padding them.

    Validate candidate timing, document/part membership, aligned physical
    columns and exclusive glyph ownership before reporting complete runs.
    Final export still checks staff bindings and serialized XML independently.
    Complete means only the declared musical subset, not all score markings.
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
    gaps={n for _,n in missing};runs=[];run=[]
    for n in numbers:
        if n in gaps:
            if run:runs.append(tuple(run));run=[]
        else:run.append(n)
    if run:runs.append(tuple(run))
    return HybridMatrix(contexts,numbers,cells,missing,tuple(runs))
