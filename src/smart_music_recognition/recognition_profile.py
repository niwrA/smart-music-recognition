"""Evidence inventory, scoped morphology and demand-driven recognition policy.

No learned masks are serialized by the diagnostics API. Establishing a
profile candidate never verifies a symbol, pitch, duration or software brand.
"""
from dataclasses import dataclass, field
from math import isfinite, log
from statistics import median
from typing import Optional, Any

from .symbol_dictionary import DICTIONARY, DICTIONARY_VERSION, definition, competing_symbols


@dataclass(frozen=True)
class EngravingScope:
    document: str
    context: str
    size_class: str = "unspecified"

    def __post_init__(self):
        if not all(v and v.strip() for v in (self.document,self.context,self.size_class)):
            raise ValueError("explicit document, engraving context and size class required")


@dataclass(frozen=True)
class Region:
    page: int
    staff: int
    box: tuple[int,int,int,int]

    def __post_init__(self):
        x0,y0,x1,y1=self.box
        if self.page<1 or self.staff<1 or min(x0,y0)<0 or x1<=x0 or y1<=y0:
            raise ValueError("invalid source region")


def _same_region(a,b):
    if (a.page,a.staff)!=(b.page,b.staff):return False
    x0,y0,x1,y1=a.box;u0,v0,u1,v1=b.box
    intersect=max(0,min(x1,u1)-max(x0,u0))*max(0,min(y1,v1)-max(y0,v0))
    union=(x1-x0)*(y1-y0)+(u1-u0)*(v1-v0)-intersect
    return intersect/union>=.50


@dataclass(frozen=True)
class SymbolObservation:
    symbol: str
    region: Region
    detector: str
    score: Optional[float] = None
    supports: tuple[str,...] = ()
    disposition: str = "candidate"
    review_reference: Optional[str] = None
    geometry: tuple[tuple[str,float],...] = () # measured normalized glyph features

    def __post_init__(self):
        definition(self.symbol)
        if not self.detector:raise ValueError("detector provenance required")
        if self.score is not None and (not isfinite(self.score) or not 0<=self.score<=1):
            raise ValueError("heuristic score must be within [0,1]")
        if self.disposition not in ("candidate","reviewed","rejected"):
            raise ValueError("invalid disposition")
        if self.disposition!="candidate" and not self.review_reference:
            raise ValueError("external review reference required")
        if len({k for k,_ in self.geometry})!=len(self.geometry) or any(not k or not isfinite(v) for k,v in self.geometry):
            raise ValueError("invalid measured geometry")


@dataclass(frozen=True)
class FrozenTemplate:
    symbol: str
    scope: EngravingScope
    algorithm: str
    spacing: float
    training_regions: tuple[Region,...]
    training_through: tuple[int,int,int] # page/staff/exclusive right edge
    geometry: tuple[tuple[str,float],...]
    payload: Any = field(repr=False,compare=False)


@dataclass(frozen=True)
class RecognitionNeed:
    expected: bool
    generic: str = "not-evaluated"
    musical_conflict: bool = False
    reason: str = ""

    def __post_init__(self):
        if self.generic not in ("not-evaluated","strong","weak","missing","competing"):
            raise ValueError("invalid generic evidence category")


@dataclass(frozen=True)
class Strategy:
    kind: str
    reason: str


class RecognitionProfile:
    def __init__(self,scope: EngravingScope):
        self.scope=scope
        self._observations=[]
        self._templates={}

    @property
    def observations(self):
        return tuple(self._observations)

    def record(self,observation: SymbolObservation):
        # Keep distinct detector evidence; exact repeat is idempotent.
        if observation not in self._observations:self._observations.append(observation)

    def _groups(self,symbol):
        groups=[]
        for o in self._observations:
            if o.symbol!=symbol:continue
            g=next((g for g in groups if _same_region(g[0].region,o.region)),None)
            if g is None:groups.append([o])
            else:g.append(o)
        return groups

    def _active_conflict(self,symbol,region):
        for other in self._observations:
            if other.disposition=="rejected" or not competing_symbols(symbol,other.symbol) or not _same_region(other.region,region):
                continue
            if not any(o.symbol==other.symbol and o.disposition=="rejected" and _same_region(o.region,other.region) for o in self._observations):
                return True
        return False

    def _invalid_template(self,template):
        return any(self._active_conflict(template.symbol,r) or
            any(o.disposition=="rejected" and o.symbol==template.symbol and _same_region(o.region,r)
                for o in self._observations) for r in template.training_regions)

    def install(self,template: FrozenTemplate):
        d=definition(template.symbol)
        if d.adaptation!="consensus-shape":raise ValueError("no learner for this symbol yet")
        if template.scope!=self.scope or not template.algorithm or not isfinite(template.spacing) or template.spacing<=0:
            raise ValueError("incompatible template scope or spacing")
        if template.payload is None or not template.geometry or any(not isfinite(v) for _,v in template.geometry):
            raise ValueError("missing or invalid template morphology")
        if len(template.training_regions)<3:
            raise ValueError("three independent exemplars required")
        for i,r in enumerate(template.training_regions):
            if any(_same_region(r,q) for q in template.training_regions[:i]):
                raise ValueError("duplicate physical exemplars")
            page,staff,end=template.training_through
            if (r.page,r.staff)>(page,staff) or ((r.page,r.staff)==(page,staff) and r.box[2]>end):
                raise ValueError("training region beyond frozen boundary")
            matches=[o for o in self._observations if o.symbol==template.symbol and _same_region(o.region,r)]
            if not any(o.disposition!="rejected" and "independent-stem" in o.supports for o in matches) or any(o.disposition=="rejected" for o in matches):
                raise ValueError("training exemplar lacks eligible independent evidence")
        if self._invalid_template(template):
            raise ValueError("unresolved competing or rejected training evidence")
        if template.symbol in self._templates:
            raise ValueError("existing template is frozen; explicit refinement policy not implemented")
        self._templates[template.symbol]=template

    def template_for(self,symbol,*,scope,spacing,page,staff,start_x):
        t=self._templates.get(symbol)
        if not t or scope!=self.scope or not .9<=spacing/t.spacing<=1.1:return None
        if (page,staff,start_x)<t.training_through:return None
        # A reviewed rejection invalidates the previously installed profile.
        if self._invalid_template(t):return None
        return t

    def choose(self,symbol,need,*,scope,spacing,page,staff,start_x):
        d=definition(symbol)
        if not need.expected:return Strategy("not-requested","not currently expected; absence is unknown")
        if d.recognition=="planned":return Strategy("unsupported","dictionary definition exists; detector is not implemented")
        if need.generic=="strong" and not need.musical_conflict:
            return Strategy("generic-only","sufficient generic evidence; no additional search requested")
        if need.generic=="not-evaluated":
            return Strategy("generic-first","generic evidence must be evaluated before adaptation")
        if d.adaptation!="consensus-shape":
            return Strategy("unresolved","no adaptive learner for this symbol class")
        if self.template_for(symbol,scope=scope,spacing=spacing,page=page,staff=staff,start_x=start_x):
            return Strategy("reuse-profile","compatible prior profile candidate; search independent pixels")
        if symbol in self._templates:
            return Strategy("generic-only-unresolved","existing template not reusable here; no silent replacement")
        if scope!=self.scope:
            return Strategy("unresolved","new context requires its own profile")
        return Strategy("learn-if-supported","generic evidence insufficient or challenged; require independent consensus")

    def summary(self):
        rows=[]
        for sid,d in DICTIONARY.items():
            groups=self._groups(sid)
            reviewed=sum(any(o.disposition=="reviewed" for o in g) and not any(o.disposition=="rejected" for o in g) for g in groups)
            rejected=sum(any(o.disposition=="rejected" for o in g) for g in groups)
            t=self._templates.get(sid)
            invalid=bool(t and self._invalid_template(t))
            conflicting=sum(self._active_conflict(sid,g[0].region) for g in groups)
            features={}
            for g in groups:
                if any(o.disposition=="rejected" for o in g) or self._active_conflict(sid,g[0].region):continue
                # A detector agreement does not increase feature sample size.
                sample={}
                for o in g:
                    for k,v in o.geometry:sample.setdefault(k,v)
                for k,v in sample.items():features.setdefault(k,[]).append(v)
            observed_geometry={k:{"median":float(median(v)),"min":min(v),"max":max(v),
                                  "independent_regions":len(v)} for k,v in features.items()}
            # Encounter and morphology have separate axes: observation is never
            # implicitly upgraded because several detectors agree.
            rows.append(dict(symbol=sid,family=d.family,recognition=d.recognition,
                             encounter="observed-candidate" if groups else "not-encountered",
                             distinct_regions=len(groups),reviewed_regions=reviewed,rejected_regions=rejected,
                             evidence_records=sum(len(g) for g in groups),competing_regions=conflicting,
                             morphology="invalidated" if invalid else "profile-candidate" if t else "not-learned",
                             template_examples=len(t.training_regions) if t else 0,
                             observed_geometry=observed_geometry,
                             template_algorithm=t.algorithm if t else None,
                             template_geometry=dict(t.geometry) if t else None))
        return {"dictionary_version":DICTIONARY_VERSION,
                "scope":{"document":self.scope.document,"context":self.scope.context,"size_class":self.scope.size_class},
                "symbols":rows}

@dataclass(frozen=True)
class EngravingComparison:
    status: str
    common_symbols: tuple[str,...]
    relative_distance: Optional[float]
    per_symbol_distance: tuple[tuple[str,float],...]


def compare_engraving_profiles(a: RecognitionProfile,b: RecognitionProfile,*,min_common_symbols=3,min_regions=2):
    """Compare observed dimension signatures, not infer scoring software.

    Only comparable positive measured features with enough distinct samples
    count. No transfer or identification follows from this heuristic metric.
    Candidate geometry does not become verified because profiles are similar.
    """
    return compare_engraving_summaries(a.summary(),b.summary(),min_common_symbols=min_common_symbols,min_regions=min_regions)


def compare_engraving_summaries(a,b,*,min_common_symbols=3,min_regions=2):
    """Compare versioned, serialization-safe geometry inventories."""
    if min_common_symbols<2 or min_regions<1:raise ValueError("comparison requires multiple symbols")
    if a.get("dictionary_version")!=DICTIONARY_VERSION or b.get("dictionary_version")!=DICTIONARY_VERSION:
        return EngravingComparison("incompatible-dictionary-version",(),None,())
    aa={r["symbol"]:r for r in a["symbols"]}
    bb={r["symbol"]:r for r in b["symbols"]}
    distances=[]
    for sid,ra in aa.items():
        if sid not in bb:continue
        rb=bb[sid];ga=ra["observed_geometry"];gb=rb["observed_geometry"]
        vals=[]
        for k in sorted(ga.keys()&gb.keys()):
            av,bv=ga[k],gb[k]
            if min(av["independent_regions"],bv["independent_regions"])<min_regions:continue
            if min(av["median"],bv["median"])<=0:continue
            vals.append(abs(log(av["median"]/bv["median"])))
        if vals:distances.append((sid,sum(vals)/len(vals)))
    common=tuple(sid for sid,_ in distances)
    if len(common)<min_common_symbols:
        return EngravingComparison("insufficient-common-evidence",common,None,tuple(distances))
    return EngravingComparison("geometry-comparison",common,
        sum(v for _,v in distances)/len(distances),tuple(distances))
