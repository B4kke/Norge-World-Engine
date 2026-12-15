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


def terrain_break_mask(height, *, min_step_m=.08):
    """Detect discrete second-difference features at the native raster scale.

    Protect both sides of abrupt slope changes. This is a heuristic feature
    detector, not a semantic curb/ditch classification.
    """
    a=np.asarray(height,dtype=float)
    if a.ndim!=2 or not math.isfinite(min_step_m) or min_step_m<=0:
        raise ValueError("invalid break mask inputs")
    mask=np.zeros(a.shape,bool)
    for axis in (0,1):
        v=a if axis==0 else a.T
        m=mask if axis==0 else mask.T
        if v.shape[0]<3: continue
        d=np.abs(v[:-2]-2*v[1:-1]+v[2:])
        hit=np.isfinite(d)&(d>=min_step_m)
        m[:-2]|=hit;m[1:-1]|=hit;m[2:]|=hit
    return mask

def main():
    import argparse,json,hashlib
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .canonical import canonical_bytes
    from .reconstruction_grid import Grid
    from .reconstruction_cli import digest
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("grids",type=Path)
    parser.add_argument("output",type=Path,help="New directory; contains indexed compressed mesh and evidence")
    parser.add_argument("--tolerance-m",type=float,default=.03)
    parser.add_argument("--break-step-m",type=float,default=.08)
    parser.add_argument("--max-triangles",type=int,default=2_000_000)
    args=parser.parse_args()
    if args.output.exists(): raise ValueError("refusing to overwrite terrain output")
    candidate=json.loads(args.candidate.read_text(encoding="utf-8"))
    if candidate.get("status")!="EXPERIMENT_ONLY" or candidate.get("horizontal_crs")!="EPSG:25832" or candidate.get("vertical_datum")!="NN2000":
        raise ValueError("invalid experimental candidate")
    entry=candidate["grid_artifacts"]["ground_candidate"]
    path=args.grids/entry["file"]
    if path.resolve().parent!=args.grids.resolve() or digest(path)!=entry["sha256"]:
        raise ValueError("terrain grid path/hash mismatch")
    z=np.load(path,allow_pickle=False)
    grid=Grid(**candidate["grid"])
    mesh=adaptive_terrain(grid,z,tolerance_m=args.tolerance_m,protected=terrain_break_mask(z,min_step_m=args.break_step_m),
                          max_triangles=args.max_triangles)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as tmp:
        staging=Path(tmp)/"terrain";staging.mkdir()
        # Indexed arrays retain float64 world coordinates. Compression is
        # lossless; separate runtime quantization remains a future stage.
        np.savez_compressed(staging/"terrain.npz",vertices=mesh["vertices"],triangles=mesh["triangles"])
        report={**mesh["report"],"status":"EXPERIMENT_ONLY","grid":grid.__dict__,
                "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                "break_step_m":args.break_step_m,"source_grid_sha256":entry["sha256"],
                "candidate_sha256":hashlib.sha256(canonical_bytes(candidate)).hexdigest(),
                "mesh_sha256":digest(staging/"terrain.npz"),"mesh_bytes":(staging/"terrain.npz").stat().st_size}
        (staging/"report.json").write_bytes(canonical_bytes(report))
        staging.rename(args.output)
    print(json.dumps(report))

if __name__=="__main__": main()
