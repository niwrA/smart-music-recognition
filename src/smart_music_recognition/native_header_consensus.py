"""Cross-staff continuation header fences, not complete header attestations.

A repeated conventional signature at aligned engraving columns provides
positive evidence for the split from the first bar. Never infer an empty
signature or inherit a meter from absence.
"""
from dataclasses import dataclass
from math import isfinite
from .glyph_evidence import GlyphMatch
from .native_pitch import NativeSignatureRead, SignatureInterval, read_native_signature
from .native_rests import RESTS, RestInterval
from .glyph_relations import EventInterval, SUPPORTED
from .native_rhythmic_slashes import SLASH_HEADS
from .native_articulations import ARTICULATIONS

KEYS=frozenset(('accidental.sharp','accidental.flat'))

@dataclass(frozen=True)
class HeaderFence:
    page: int
    staff: int
    document: str
    left: float
    right: float
    signature: NativeSignatureRead
    corroborating_staffs: tuple[int,...]
    reference: str
    def event_interval(self):
        return EventInterval(self.left,self.right,self.reference)
    def rest_interval(self):
        return RestInterval(self.left,self.right,0,self.reference)


def propose_continuation_fences(matches,heads,staves,contexts,*,page,boundaries,min_support=3,slash_reads=()):
    """Propose first-bar event intervals from repeated aligned key columns.

    Only nonempty, uninterrupted, conventional signatures are supported.
    The input matches should include unknown music-font occurrences as
    well as known glyphs. A visible meter or unknown prefix prevents a
    body fence. No cross-system grouping, pitch carry, or meter inference.
    A head candidate must already be uniquely placed in physical bar zero.
    """
    matches=tuple(matches);heads=tuple(heads);contexts=tuple(contexts);slash_reads=tuple(slash_reads)
    if (len(boundaries)<2 or not all(isfinite(x) for x in boundaries[:2])
            or boundaries[0]>=boundaries[1] or min_support<2
            or len({c.staff for c in contexts})!=len(contexts)
            or any(not 0<=c.staff<len(staves) for c in contexts)
            or any(not isinstance(m,GlyphMatch) or m.page!=page for m in matches)
            or len({m.operation_id for m in matches})!=len(matches)
            or any(not isinstance(h.match,GlyphMatch) or h.match.page!=page for h in heads)
            or any(not isinstance(r.mark,GlyphMatch) or r.mark.page!=page for r in slash_reads)
            or len({r.mark.operation_id for r in slash_reads})!=len(slash_reads)):
        raise ValueError('distinct same-page glyphs and system bounds required')
    docs={m.occurrence.key.document for m in matches}|{h.match.occurrence.key.document for h in heads}|{r.mark.occurrence.key.document for r in slash_reads}
    if len(docs)>1:raise ValueError('one exact source PDF required')
    if not docs:return ()
    doc=next(iter(docs));left,right=boundaries[:2];rows=[]
    for c in contexts:
        clef=c.preferred;sf=staves[c.staff];s=sf.spacing
        if not isfinite(s) or s<=0:raise ValueError('positive staff spacing required')
        if not clef or not isinstance(clef.match,GlyphMatch) or not clef.match.box:continue
        if clef.match.page!=page or clef.match.occurrence.key.document!=doc:raise ValueError('clef source differs')
        end=clef.match.box[2]
        if not left-.3*s<=clef.match.box[0]<end<right:continue
        local=[]
        for m in matches:
            if m.operation_id==clef.match.operation_id:continue
            ox,oy=m.occurrence.origin
            l,t,r,b=m.box if m.box is not None else (ox,oy,ox,oy)
            if end+.03*s<=l<right and sf.top-s<=oy<=sf.bottom+s:
                local.append((l,r,m))
        local.sort(key=lambda q:(q[0],q[2].operation_id))
        starts=[h.match.box[0] for h in heads if h.position is not None and h.position.staff==c.staff
                and h.position.measure==0 and h.match.box and h.match.status=='preferred']
        starts.extend(r.mark.box[0] for r in slash_reads if r.preferred and r.preferred.staff==c.staff
                      and r.preferred.measure==0 and r.mark.box and r.mark.preferred in SLASH_HEADS
                      and any(m==r.mark for m in matches))
        starts.extend(l for l,r,m in local if m.preferred in RESTS and m.status=='preferred' and m.box)
        if not starts:continue
        first=min(starts)
        prefix=[q for q in local if q[0]<first]
        # Only the contiguous conventional-key-shaped run immediately
        # after the clef. A gap separates later note accidentals.
        series=[];last=end
        for l,r,m in prefix:
            if m.status!='preferred' or m.preferred not in KEYS or m.box is None:break
            gap=(l-last)/s
            if gap<-.12 or gap>(2.0 if not series else 1.05):break
            series.append((l,r,m));last=r
        if not series or len(series)>7 or first-last<.45*s:continue
        # Unknown prefix material and explicit meters need a separate
        # parser. Other known body marks must be genuinely beyond the
        # signature; they are left for event-level matching.
        tail=prefix[len(series):]
        if any(m.status!='preferred' or m.preferred not in SUPPORTED|ARTICULATIONS
               or l<last+.15*s for l,r,m in tail):continue
        a=max(sf.left,end+.02*s);b=min(sf.right,last+.08*s)
        if a>=b:continue
        read=read_native_signature([m for _,_,m in series],sf,clef.clef,
                  SignatureInterval(a,b,'provisional aligned continuation header'),page=page)
        if read.key is None or read.glyph_ids!=tuple(m.operation_id for _,_,m in series):continue
        if last+.15*s>=min(first,right-.3*s):continue
        # Compare absolute columns scaled to the physical system origin.
        columns=tuple((l-left)/s for l,_,_ in series)
        rows.append((c.staff,read,columns,last+.15*s,min(sf.right,right-.3*s)))
    out=[]
    for i,read,cols,a,b in rows:
        peers=tuple(j for j,r,cs,_,_ in rows if r.key==read.key and len(cs)==len(cols)
              and all(abs(x-y)<=.22 for x,y in zip(cs,cols)))
        if len(peers)<min_support or a>=b:continue
        out.append(HeaderFence(page,i,doc,a,b,read,peers,
                   'aligned conventional signature candidate; physical first-bar fence'))
    return tuple(out)


def header_scope_claims(scope,fences,*,document):
    """Claim the positive signature glyphs only, never absence or meter."""
    out=set()
    for f in fences:
        if f.page!=scope.page or f.document!=document:raise ValueError('header source differs')
        if scope.measure==0 and f.staff in scope.staffs:
            out.update(f'glyph:{i}' for i in f.signature.glyph_ids)
    return tuple(sorted(out))
