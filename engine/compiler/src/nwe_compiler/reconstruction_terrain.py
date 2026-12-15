"""Error-bounded, conforming adaptive heightfield triangulation.

Reference: piecewise linear raster on the NW-SE diagonal of every unit quad.
This is a conservative rectangular subdivision method, not Garland's greedy
Delaunay insertion. Native raster samples are immutable.

For each accepted patch subtract any affine plane P. If all reference
vertices have residuals in [lo,hi], then both the reference surface and
any triangulation using those vertices (or convex combinations) stay in
that residual interval. Their vertical difference is bounded by hi-lo
everywhere in the patch, not just at sample locations.
"""
from __future__ import annotations
from bisect import bisect_left,bisect_right
from collections import defaultdict
import math
import numpy as np

def adaptive_terrain(grid, height, *, tolerance_m=.03, protected=None,
                     lock_boundary=True, max_triangles=2_000_000):
    z=np.asarray(height,dtype=np.float64)
    if z.shape!=grid.shape or min(z.shape)<2: raise ValueError("invalid terrain raster")
    if z.size>4_000_000: raise ValueError("terrain tile exceeds cell budget")
    if not math.isfinite(tolerance_m) or tolerance_m<0: raise ValueError("invalid tolerance")
    if not isinstance(max_triangles,int) or max_triangles<2: raise ValueError("invalid triangle budget")
    h,w=z.shape
    mask=np.zeros(z.shape,bool) if protected is None else np.asarray(protected,dtype=bool)
    if mask.shape!=z.shape: raise ValueError("unaligned protected mask")
    finite=np.isfinite(z)
    # Fully valid reference quads only; no interpolation across holes.
    valid=finite[:-1,:-1]&finite[1:,:-1]&finite[:-1,1:]&finite[1:,1:]
    def summed(a):
        return np.pad(np.cumsum(np.cumsum(a,dtype=np.int64,axis=0),dtype=np.int64,axis=1),((1,0),(1,0)))
    vprefix=summed(valid); pprefix=summed(mask)
    def total(p,r,c,b,e):
        return int(p[b,e]-p[r,e]-p[b,c]+p[r,c])
    leaves=[];stack=[(0,0,h-1,w-1)];max_bound=0.
    while stack:
        r,c,b,e=stack.pop();nr=b-r;nc=e-c
        n=total(vprefix,r,c,b,e)
        if not n: continue
        full=n==nr*nc
        unit=nr==nc==1
        if unit:
            leaves.append((r,c,b,e,0.))
        elif full and not total(pprefix,r,c,b+1,e+1):
            patch=z[r:b+1,c:e+1]
            # Subtract a plane in local raster coordinates.
            plane=z[r,c]+(z[b,c]-z[r,c])*np.arange(nr+1)[:,None]/nr+(z[r,e]-z[r,c])*np.arange(nc+1)[None,:]/nc
            residual=patch-plane
            bound=float(np.ptp(residual))
            if bound<=tolerance_m:
                leaves.append((r,c,b,e,bound));max_bound=max(max_bound,bound)
            else:
                full=False
        else:
            full=False
        if not unit and not full:
            rows=[r,(r+b)//2,b] if nr>1 else [r,b]
            cols=[c,(c+e)//2,e] if nc>1 else [c,e]
            children=[(a,x,d,y) for a,d in zip(rows,rows[1:]) for x,y in zip(cols,cols[1:])]
            stack.extend(reversed(children))
        if 2*len(leaves)>max_triangles: raise ValueError("terrain triangle budget exceeded")
    # All leaf corners on any common edge line become shared vertices.
    # This removes T-junctions without skirts, even for unbalanced leaves.
    horizontal=defaultdict(set);vertical=defaultdict(set)
    for r,c,b,e,_ in leaves:
        for rr in (r,b): horizontal[rr].update((c,e))
        for cc in (c,e): vertical[cc].update((r,b))
    if lock_boundary:
        for rr in (0,h-1): horizontal[rr].update(range(w))
        for cc in (0,w-1): vertical[cc].update(range(h))
    horizontal={i:sorted(v) for i,v in horizontal.items()}
    vertical={i:sorted(v) for i,v in vertical.items()}
    def between(a,lo,hi):
        return a[bisect_left(a,lo):bisect_right(a,hi)]
    vertices=[];faces=[];index={}
    def vertex(r,c,value=None):
        key=(r,c)
        if key not in index:
            value=float(z[int(r),int(c)]) if value is None else float(value)
            if not math.isfinite(value): raise ValueError("invalid terrain vertex")
            index[key]=len(vertices)
            # Native raster values are located at cell centres, not corners.
            vertices.append([grid.west+(c+.5)*grid.cell,grid.north-(r+.5)*grid.cell,value])
        return index[key]
    for r,c,b,e,_ in leaves:
        if b-r==e-c==1:
            nw,sw,se,ne=vertex(r,c),vertex(b,c),vertex(b,e),vertex(r,e)
            faces.extend(((nw,sw,se),(nw,se,ne)))
        else:
            # CCW in east/north/up. No duplicated corners.
            ring=([(rr,c) for rr in between(vertical[c],r,b)[:-1]]+
                  [(b,cc) for cc in between(horizontal[b],c,e)[:-1]]+
                  [(rr,e) for rr in reversed(between(vertical[e],r,b)[1:])]+
                  [(r,cc) for cc in reversed(between(horizontal[r],c,e)[1:])])
            ids=[vertex(*p) for p in ring]
            if len(ids)==4:
                faces.extend(((ids[0],ids[1],ids[2]),(ids[0],ids[2],ids[3])))
            else:
                # Interior point at exact patch midpoint. Bilinear weights
                # are convex and reproduce affine planes, preserving bound.
                rr=(r+b)/2;cc=(c+e)/2
                center=vertex(rr,cc,float(np.mean([z[r,c],z[b,c],z[b,e],z[r,e]])))
                faces.extend((center,a,d) for a,d in zip(ids,ids[1:]+ids[:1]))
        if len(faces)>max_triangles: raise ValueError("terrain triangle budget exceeded")
    verts=np.asarray(vertices,dtype=np.float64).reshape(-1,3)
    tris=np.asarray(faces,dtype=np.int32).reshape(-1,3)
    reference_triangles=2*int(valid.sum())
    return {"vertices":verts,"triangles":tris,
            "report":{"reference_triangles":reference_triangles,"triangles":len(tris),
                      "vertices":len(verts),"leaf_patches":len(leaves),
                      "vertical_error_bound_m":max_bound,"requested_tolerance_m":tolerance_m,
                      "omitted_invalid_quads":int(valid.size-valid.sum()),
                      "protected_samples":int(mask.sum()),"lock_boundary":bool(lock_boundary),
                      "reference":"NW-SE piecewise linear fine raster; excludes invalid quads",
                      "authority":"experimental-derived-mesh-not-survey-accuracy"}}
