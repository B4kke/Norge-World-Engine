"""Rasterize georeferenced triangulated photogrammetry geometry offline.

NPZ interchange contains vertices (Nx3) and integer triangles (Mx3).
Coordinates: projected east/north/height, optionally translated by an
explicit local origin. No inferred axis swaps, scale, or vertical datum.
Only observed triangle coverage is emitted; vertical faces are not textures.
"""
from __future__ import annotations
import numpy as np
from pyproj import Transformer

def rasterize_mesh(grid,vertices,triangles,*,source_crs="EPSG:25832",origin=(0,0,0),
                   max_triangles=2_000_000,max_cell_tests=100_000_000):
    v=np.asarray(vertices,dtype=np.float64)
    t=np.asarray(triangles)
    offset=np.asarray(origin,dtype=float)
    if v.ndim!=2 or v.shape[1]!=3 or not np.isfinite(v).all() or offset.shape!=(3,) or not np.isfinite(offset).all():
        raise ValueError("invalid photogeometry vertices/origin")
    if t.ndim!=2 or t.shape[1]!=3 or t.dtype.kind not in "iu" or len(t)>max_triangles or not len(t):
        raise ValueError("invalid triangle indices/budget")
    if t.min()<0 or t.max()>=len(v): raise ValueError("triangle index out of range")
    if source_crs not in ("EPSG:25832","EPSG:25833"): raise ValueError("unsupported mesh CRS")
    v=v+offset
    if source_crs!="EPSG:25832":
        transform=Transformer.from_crs(source_crs,"EPSG:25832",always_xy=True)
        v[:,0],v[:,1]=transform.transform(v[:,0],v[:,1])
    if not np.isfinite(v).all(): raise ValueError("nonfinite transformed mesh")
    # Local pixel coordinates avoid cancellation in absolute UTM arithmetic.
    v[:,0]=(v[:,0]-grid.west)/grid.cell-.5
    v[:,1]=(grid.north-v[:,1])/grid.cell-.5
    surface=np.full(grid.shape,-np.inf); low=np.full(grid.shape,np.inf)
    counts=np.zeros(grid.shape,dtype=np.uint32)
    tests=0; degenerate=0
    for ids in t:
        a,b,c=v[ids]
        ab=b-a;ac=c-a
        det=ab[0]*ac[1]-ab[1]*ac[0]
        if abs(det)<1e-9:
            degenerate+=1;continue
        c0=max(0,int(np.ceil(min(a[0],b[0],c[0])-1e-8)))
        c1=min(grid.width-1,int(np.floor(max(a[0],b[0],c[0])+1e-8)))
        r0=max(0,int(np.ceil(min(a[1],b[1],c[1])-1e-8)))
        r1=min(grid.height-1,int(np.floor(max(a[1],b[1],c[1])+1e-8)))
        if c1<c0 or r1<r0: continue
        tests+=(r1-r0+1)*(c1-c0+1)
        if tests>max_cell_tests: raise ValueError("mesh rasterization budget exceeded; partition input")
        y,x=np.ogrid[r0:r1+1,c0:c1+1]
        dx=x-a[0];dy=y-a[1]
        u=(dx*ac[1]-dy*ac[0])/det
        w=(ab[0]*dy-ab[1]*dx)/det
        mask=(u>=-1e-8)&(w>=-1e-8)&(u+w<=1+1e-8)
        z=a[2]+u*ab[2]+w*ac[2]
        window=(slice(r0,r1+1),slice(c0,c1+1))
        hi=surface[window];lo=low[window];n=counts[window]
        hi[mask]=np.maximum(hi[mask],z[mask]);lo[mask]=np.minimum(lo[mask],z[mask]);n[mask]+=1
    valid=counts>0
    surface[~valid]=np.nan;low[~valid]=np.nan
    return surface,surface-low,counts,{"triangles":len(t),"vertical_or_degenerate":degenerate,
        "covered_cells":int(valid.sum()),"cell_tests":tests,"policy":"highest-covered-triangle-at-cell-center",
        "horizontal_transform":source_crs+"->EPSG:25832","origin":offset.tolist()}

def mesh_arrays(path,source):
    if source.get("vertical_datum")!="NN2000" or source.get("mesh_axes")!="east,north,up" or source.get("mesh_units")!="m":
        raise ValueError("explicit metric ENU mesh and NN2000 declaration required")
    with np.load(path,allow_pickle=False) as data:
        vertices=np.asarray(data["vertices"],dtype=np.float64)
        triangles=data["triangles"]
    origin=np.asarray(source.get("mesh_origin",[0,0,0]),dtype=float)
    if vertices.ndim!=2 or vertices.shape[1]!=3 or origin.shape!=(3,) or not np.isfinite(vertices).all() or not np.isfinite(origin).all():
        raise ValueError("invalid photogeometry vertices/origin")
    vertices=vertices+origin
    if source["horizontal_crs"] not in ("EPSG:25832","EPSG:25833"): raise ValueError("unsupported mesh CRS")
    if source["horizontal_crs"]!="EPSG:25832":
        transformer=Transformer.from_crs(source["horizontal_crs"],"EPSG:25832",always_xy=True)
        vertices[:,0],vertices[:,1]=transformer.transform(vertices[:,0],vertices[:,1])
    return vertices,triangles

def read_mesh(path,grid,source):
    vertices,triangles=mesh_arrays(path,source)
    a,spread,count,report=rasterize_mesh(grid,vertices,triangles)
    report.update(horizontal_transform=source["horizontal_crs"]+"->EPSG:25832",origin=source.get("mesh_origin",[0,0,0]))
    return a,spread,count,report
