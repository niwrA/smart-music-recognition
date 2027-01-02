"""Local staff-line geometry for distorted page rasters.

Five independently visible, regularly spaced lines seed each observation.
Overlapping windows track their top and spacing; no note or meter inference.
Coordinates remain in original pixels. A flattened raster is a resampled view,
not a restoration of information missing from the source.
"""
from dataclasses import dataclass
from math import ceil
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from .vision import Staff, _runs


@dataclass(frozen=True)
class StaffObservation:
    x: float
    left: int
    right: int
    top: float
    spacing: float
    slope: float
    lines: tuple[float | None, ...]
    support: tuple[float, ...]

    @property
    def score(self):
        return float(np.mean(self.support))


@dataclass(frozen=True)
class StaffGeometry:
    observations: tuple[StaffObservation, ...]
    left: int
    right: int

    @property
    def spacing(self):
        return float(np.median([o.spacing for o in self.observations]))

    @property
    def score(self):
        return float(np.mean([o.score for o in self.observations]))

    def at(self, x):
        """Return (top, staff spacing), including local slope at edge windows."""
        if not self.left <= x <= self.right:
            raise ValueError("outside observed staff interval")
        obs=self.observations
        if x<obs[0].x:
            return obs[0].top+(x-obs[0].x)*obs[0].slope,obs[0].spacing
        if x>obs[-1].x:
            return obs[-1].top+(x-obs[-1].x)*obs[-1].slope,obs[-1].spacing
        xs=[o.x for o in obs]
        return float(np.interp(x,xs,[o.top for o in obs])),float(np.interp(x,xs,[o.spacing for o in obs]))

    def source_y(self,x,step):
        top,s=self.at(x)
        return top+step*s/2

    def staff_step(self,x,y):
        top,s=self.at(x)
        return 2*(y-top)/s


@dataclass(frozen=True)
class Rectification:
    geometry: StaffGeometry
    target_spacing: float
    margin_spaces: float

    @property
    def scale_x(self):
        return self.target_spacing/self.geometry.spacing

    def to_source(self,x,y):
        sx=self.geometry.left+x/self.scale_x
        top,s=self.geometry.at(sx)
        return sx,top+(y/self.target_spacing-self.margin_spaces)*s

    def from_source(self,x,y):
        top,s=self.geometry.at(x)
        return ((x-self.geometry.left)*self.scale_x,
                ((y-top)/s+self.margin_spaces)*self.target_spacing)


@dataclass(frozen=True)
class RectifiedStaff:
    image: Image.Image
    staff: Staff
    mapping: Rectification


def _local_ink(image):
    gray=np.asarray(image.convert("L"),dtype=np.float32)
    # A local bright envelope removes slowly varying paper illumination, not
    # individual marks. Cap the threshold so blank white JPEG noise stays blank.
    radius=max(9,round(min(gray.shape)*.035))
    bg=ndi.maximum_filter(gray,size=(radius,radius))
    bg=ndi.gaussian_filter(bg,max(1,radius/5))
    return (bg-gray>=19)&(gray<238)


def _windows(width, tile_width):
    stride=max(8,tile_width//2)
    starts=list(range(0,max(1,width-tile_width+1),stride))
    if starts[-1]!=width-tile_width:starts.append(width-tile_width)
    return [(x,x+tile_width) for x in starts]


def _projection(ink,left,right,slope):
    # Evaluate a straight local tangent. Shift each source column to the
    # window centre before measuring the fraction of supporting columns.
    a=ink[:,left:right]
    mid=(left+right-1)/2
    shifts=np.rint(slope*(np.arange(left,right)-mid)).astype(int)
    out=np.zeros(a.shape[0],dtype=float)
    for dx in np.unique(shifts):
        cols=shifts==dx
        count=a[:,cols].sum(1)
        if dx>0:out[:-dx]+=count[dx:]
        elif dx<0:out[-dx:]+=count[:dx]
        else:out+=count
    return out/(right-left)


def _tile(ink,left,right,min_spacing,max_spacing):
    smin,smax=min_spacing,max_spacing
    best=[]
    mid=(left+right-1)/2
    for slope in np.arange(-6,7)*.025:
        p=_projection(ink,left,right,float(slope))
        # A local line can be antialiased or slightly thick; collapse each
        # contiguous band. Wide dark bands are not line observations.
        rows=_runs(np.flatnonzero(p>=.42))
        peaks=[]
        for g in rows:
            if len(g)>max(3,.45*smax):continue
            val=float(p[g].max())
            center=float(np.average(g,weights=p[g]))
            peaks.append((center,val,len(g)))
        if len(peaks)<5:continue
        ys=np.array([q[0] for q in peaks])
        # Five consecutive strong bands, rather than regularly spaced
        # subsets of several unrelated staves. Fit ALL five simultaneously:
        # at small raster spacings one rounded gap is a poor spacing estimate.
        for i in range(len(peaks)-4):
            ids=list(range(i,i+5))
            observed=ys[ids]
            s,top=map(float,np.polyfit(np.arange(5),observed,1))
            if not smin<=s<=smax:continue
            if np.max(abs(np.diff(observed)-s))>max(1.05,.26*s):continue
            if np.max(abs(observed-(top+np.arange(5)*s)))>max(.78,.15*s):continue
            if any(peaks[q][2]>.78*s for q in ids):continue
            support=tuple(peaks[q][1] for q in ids)
            if min(support)<.42 or np.mean(support)<.51:continue
            best.append(StaffObservation(mid,left,right-1,top,s,float(slope),tuple(observed),support))
    # Keep one local observation per geometric staff, not one per slope.
    keep=[]
    for o in sorted(best,key=lambda q:(-q.score+.035*abs(q.slope),abs(q.slope))):
        if any(abs(o.top-k.top)<1.9*min(o.spacing,k.spacing)
               and abs(o.spacing-k.spacing)<.35*max(o.spacing,k.spacing) for k in keep):continue
        keep.append(o)
    return sorted(keep,key=lambda q:q.top)


def _follow(ink,left,right,previous):
    """Predict the next local five-line lattice, then demand visible support.

    Four strong observed bands plus weak evidence for the fifth can continue
    a seeded path. A missing band never masquerades as a measured line.
    """
    s=previous.spacing
    x=(left+right-1)/2;dx=x-previous.x
    predicted=previous.top+dx*previous.slope
    best=None
    for slope in np.arange(-6,7)*.025:
        if abs(slope-previous.slope)>.085:continue
        p=_projection(ink,left,right,float(slope))
        for top in np.arange(predicted-.56*s,predicted+.56*s+.01,.5):
            for spacing in np.linspace(.90*s,1.10*s,5):
                positions=top+np.arange(5)*spacing
                if positions[0]<0 or positions[-1]>=len(p):continue
                values=[];centers=[]
                for y in positions:
                    a=max(0,round(y-.28*s));b=min(len(p),round(y+.28*s)+1)
                    if a>=b:break
                    loc=p[a:b]
                    y0=int(np.argmax(loc))+a
                    v=float(p[y0])
                    values.append(v);centers.append(float(y0) if v>=.45 else None)
                if len(values)!=5 or sum(v>=.45 for v in values)<4 or min(values)<.21:continue
                if np.mean(values)<.50:continue
                # Require distinct observed rows, and don't shift one line
                # position just to collect strong neighbouring beam ink.
                observed=[(k,y) for k,y in enumerate(centers) if y is not None]
                if len(set(y for _,y in observed))!=len(observed):continue
                st,tt=map(float,np.polyfit([k for k,_ in observed],[y for _,y in observed],1))
                if not .88*s<=st<=1.12*s or abs(tt-predicted)>.60*s:continue
                if max(abs(y-(tt+k*st)) for k,y in observed)>max(.7,.18*s):continue
                utility=float(np.mean(values))-.16*abs(tt-predicted)/s-.12*abs(st-s)/s-.15*abs(slope-previous.slope)
                o=StaffObservation(x,left,right-1,tt,st,float(slope),tuple(centers),tuple(values))
                if best is None or utility>best[0]:best=(utility,o)
    return None if best is None else best[1]


def _extend(ink,path,windows):
    obs=list(path)
    indices={a:i for i,(a,_) in enumerate(windows)}
    for direction in (-1,1):
        for _ in range(len(windows)):
            previous=obs[0] if direction<0 else obs[-1]
            i=indices[previous.left]+direction
            if not 0<=i<len(windows):break
            a,b=windows[i]
            q=_follow(ink,a,b,previous)
            if q is None:break
            if direction<0:obs.insert(0,q)
            else:obs.append(q)
    return tuple(obs)


def _trim_span(ink,g):
    """Trim overlapping tile margins using direct column-level line support."""
    columns=np.arange(g.left,g.right+1)
    votes=np.zeros(len(columns),dtype=int)
    for i,x in enumerate(columns):
        top,s=g.at(int(x))
        for y in top+np.arange(5)*s:
            a=max(0,round(y-.2*s));b=min(ink.shape[0],round(y+.2*s)+1)
            if a<b and ink[a:b,x].any():votes[i]+=1
    # Short gaps due to notes/erasures do not define new staff starts.
    supported=ndi.uniform_filter1d((votes>=4).astype(float),size=max(3,round(1.5*g.spacing)),mode="constant")>=.55
    xs=np.flatnonzero(supported)
    if not len(xs):return None
    return StaffGeometry(g.observations,g.left+int(xs[0]),g.left+int(xs[-1]))

def detect_staff_geometry(image,*,min_spacing=2.8,max_spacing=None,
                          min_width_fraction=.45,tile_width=None):
    """Trace regular staff geometry across overlapping local image windows.

    Geometry-only candidates: a path must be supported by multiple independent
    windows. At most one missing window is bridged. Results are not instrument
    identities; difficult broken/overlapping lines can remain undetected.
    """
    if not 0<min_width_fraction<=1 or min_spacing<2:
        raise ValueError("invalid geometry bounds")
    ink=_local_ink(image)
    h,w=ink.shape
    if w<32 or h<20:return ()
    tile=tile_width or max(40,round(w*.09))
    tile=min(w,tile)
    if tile<24:raise ValueError("tile too narrow")
    smax=max_spacing if max_spacing is not None else max(12,min(48,h*.06))
    if smax<min_spacing:raise ValueError("invalid spacing bounds")
    windows=_windows(w,tile)
    active=[];finished=[]
    for index,(left,right) in enumerate(windows):
        candidates=_tile(ink,left,right,min_spacing,smax)
        pairs=[]
        for i,(path,last_index) in enumerate(active):
            last=path[-1]
            for j,o in enumerate(candidates):
                dx=o.x-last.x
                if dx<=0 or index-last_index>2:continue
                if abs(o.spacing-last.spacing)>max(.9,.22*last.spacing):continue
                # Predict local height from the preceding tangent. Allow
                # bounded changes in tangent but not arbitrary staff jumps.
                err=abs(o.top-(last.top+dx*last.slope))
                tol=max(1.65,.53*last.spacing,dx*.035)
                if err>tol:continue
                cost=err/tol+abs(o.spacing-last.spacing)/max(1,last.spacing)-.2*o.score
                pairs.append((cost,i,j))
        used_i=set();used_j=set();new=[]
        for _,i,j in sorted(pairs):
            if i in used_i or j in used_j:continue
            used_i.add(i);used_j.add(j)
            new.append((active[i][0]+[candidates[j]],index))
        for i,(path,last_index) in enumerate(active):
            if i not in used_i:
                (new if index-last_index<=1 else finished).append((path,last_index))
        for j,o in enumerate(candidates):
            if j not in used_j:new.append(([o],index))
        active=new
    finished.extend(active)
    proposals=[]
    for path,_ in finished:
        left,right=path[0].left,path[-1].right
        if len(path)<3 or right-left+1<min_width_fraction*w:continue
        if len(path)<.65*(1+(path[-1].x-path[0].x)/max(1,tile//2)):continue
        # Extend only a long enough independent seed. No extrapolation across
        # a tile with inadequate evidence.
        path=_extend(ink,path,windows)
        g=_trim_span(ink,StaffGeometry(path,path[0].left,path[-1].right))
        if g is not None and g.right-g.left+1>=min_width_fraction*w:proposals.append(g)
    # Reject duplicate overlapping traces; independent neighbouring staves
    # must remain distinct. Prefer the longest strongly supported path.
    keep=[]
    for g in sorted(proposals,key=lambda q:-(q.right-q.left)*q.score):
        duplicate=False
        for k in keep:
            a,b=max(g.left,k.left),min(g.right,k.right)
            if b-a<.5*min(g.right-g.left,k.right-k.left):continue
            x=(a+b)/2
            if abs(g.at(x)[0]-k.at(x)[0])<3.2*min(g.spacing,k.spacing):
                duplicate=True;break
        if not duplicate:keep.append(g)
    return tuple(sorted(keep,key=lambda g:g.at((g.left+g.right)/2)[0]))


def rectify_staff(image,geometry,*,target_spacing=None,margin_spaces=4):
    """Create a reversible normalized staff-local raster without deleting ink."""
    target=float(target_spacing if target_spacing is not None else geometry.spacing)
    if not np.isfinite(target) or target<3 or target>64 or not 0<=margin_spaces<=12:
        raise ValueError("invalid rectification scale")
    mapping=Rectification(geometry,target,float(margin_spaces))
    width=int(np.floor((geometry.right-geometry.left)*mapping.scale_x))+1
    height=ceil((2*margin_spaces+4)*target)+1
    xs=geometry.left+np.arange(width)/mapping.scale_x
    model=np.array([geometry.at(float(x)) for x in xs])
    ys=model[:,0][None,:]+(np.arange(height)[:,None]/target-margin_spaces)*model[:,1][None,:]
    gray=np.asarray(image.convert("L"),dtype=np.float32)
    raster=ndi.map_coordinates(gray,[ys,np.broadcast_to(xs,ys.shape)],order=1,mode="constant",cval=255)
    output=Image.fromarray(np.clip(np.rint(raster),0,255).astype(np.uint8))
    lines=tuple((margin_spaces+k)*target for k in range(5))
    staff=Staff(lines,target,0,width-1,(0,0,width,height))
    return RectifiedStaff(output,staff,mapping)
