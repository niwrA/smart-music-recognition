"""Initial generic geometric recognizer; no musical semantics are inferred."""
from dataclasses import dataclass
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

@dataclass(frozen=True)
class Staff:
    lines_y: tuple[float, ...]
    spacing: float
    left: int
    right: int
    crop: tuple[int, int, int, int]

@dataclass(frozen=True)
class Candidate:
    x: int
    y: int
    staff_step_from_top: int
    match_score: float

def _runs(values):
    return [g for g in np.split(values, np.flatnonzero(np.diff(values)>1)+1) if len(g)]

def _ink(image: Image.Image, threshold: int = 170):
    return np.asarray(image.convert("L")) < threshold

def detect_staffs(image: Image.Image, min_page_width_fraction: float = .54) -> list[Staff]:
    """Find five long equally spaced lines; coordinates in input-page pixels."""
    if not 0 < min_page_width_fraction <= 1:
        raise ValueError("min_page_width_fraction must be in (0, 1]")
    a = _ink(image)
    rows = _runs(np.flatnonzero(a.sum(1) > min_page_width_fraction*a.shape[1]))
    centers = np.array([g.mean() for g in rows])
    groups = []
    i = 0
    while i + 4 < len(rows):
        ys = centers[i:i+5]
        s = (ys[-1]-ys[0])/4
        if s > 4 and np.max(np.abs(np.diff(ys)-s)) < .18*s:
            coverage = np.stack([a[g,:].any(0) for g in rows[i:i+5]]).sum(0)
            span = np.flatnonzero(coverage >= 4)
            if len(span):
                groups.append((ys, s, int(span[0]), int(span[-1])))
            i += 5
        else:
            i += 1
    result = []
    for i, (ys,s,left,right) in enumerate(groups):
        top = max(0, round(ys[0]-5*s))
        bottom = min(a.shape[0], round(ys[-1]+5*s)+1)
        if i:
            top = max(top, round((groups[i-1][0][-1]+ys[0])/2))
        if i+1 < len(groups):
            bottom = min(bottom, round((ys[-1]+groups[i+1][0][0])/2))
        x0 = max(0, left-round(.8*s))
        x1 = min(a.shape[1], right+round(.8*s)+1)
        result.append(Staff(tuple(map(float,ys)), float(s), left,right,(x0,top,x1,bottom)))
    return result

def barline_candidates(image: Image.Image, staff: Staff) -> dict:
    """Return vertical strokes spanning the staff (not verified measures)."""
    a = _ink(image)
    y0,y4 = staff.lines_y[0], staff.lines_y[-1]
    density = a[round(y0):round(y4)+1,:].mean(0)
    xs = np.arange(a.shape[1])
    raw = [round(float(g.mean())) for g in _runs(np.flatnonzero(
        (density >= .985) & (xs >= staff.left) & (xs <= staff.right)))]
    merged = []
    for x in raw:
        if merged and x-merged[-1][-1] <= .65*staff.spacing:
            merged[-1].append(x)
        else:
            merged.append([x])
    return {"raw_x": raw, "candidates_x": [round(float(np.mean(g))) for g in merged]}

def filled_head_candidates(image: Image.Image, staff: Staff,
                           skip_staff_spaces: float = 0.0,
                           min_match: float = .80) -> list[Candidate]:
    """Search a staff-position lattice with an ellipse template.

    Match score is heuristic (not a probability). Prefix exclusion is caller
    supplied and can hide valid notes; default searches the entire staff.
    """
    if skip_staff_spaces < 0:
        raise ValueError("skip_staff_spaces must be nonnegative")
    a = _ink(image)
    s = staff.spacing
    y0, y4 = staff.lines_y[0],staff.lines_y[-1]
    b = a.astype(float)
    for y in staff.lines_y:
        q = int(np.floor(y))
        if q >= 1 and q+2 < b.shape[0]:
            b[q:q+2,:] = (b[q-1,:]+b[q+2,:])/2
    ymin=max(staff.crop[1],round(y0-2.85*s))
    ymax=min(staff.crop[3],round(y4+3.1*s))
    xmin=min(staff.right+1,round(staff.left+skip_staff_spaces*s))
    xmax=min(a.shape[1],staff.right+1)
    if xmin>=xmax or ymin>=ymax:
        return []
    Y,X=np.mgrid[-round(.82*s):round(.82*s)+1,-round(s):round(s)+1]
    theta=-.30
    xx=X*np.cos(theta)+Y*np.sin(theta)
    yy=-X*np.sin(theta)+Y*np.cos(theta)
    d=(xx/(.6875*s))**2+(yy/(.444*s))**2
    pos=d<=1
    neg=(d>1.3)&(d<=2.1)
    kernel=pos/pos.sum()-.45*neg/neg.sum()
    sc=ndi.correlate(b[ymin:ymax,xmin:xmax],kernel,mode="constant")
    mask=np.zeros_like(sc,dtype=bool)
    tol=max(1,round(s/8))
    for k in range(-5,15):
        y=round(y0+k*s/2-ymin)
        if 0<=y<sc.shape[0]:
            mask[max(0,y-tol):y+tol+1,:]=True
    sc=np.where(mask,sc,0)
    peaks=(sc==ndi.maximum_filter(sc,size=(max(1,round(.75*s)),max(1,round(.94*s)))))&(sc>min_match)
    heads=[Candidate(int(x+xmin),int(y+ymin),round((y+ymin-y0)/(s/2)),
                     round(float(sc[y,x]),3)) for y,x in zip(*np.where(peaks))]
    kept=[]
    for h in sorted(heads,key=lambda h:h.match_score,reverse=True):
        if not any(abs(h.x-k.x)<.65*s and abs(h.y-k.y)<.35*s for k in kept):
            kept.append(h)
    return sorted(kept,key=lambda h:h.x)
