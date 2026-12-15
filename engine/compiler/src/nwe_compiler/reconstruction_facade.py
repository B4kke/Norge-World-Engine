"""Measure vertical photogrammetry support against building perimeter edges.

An observed wall is a geometric candidate, not a surveyed facade. Openings
are deliberately not inferred from missing triangle coverage.
"""
from __future__ import annotations
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

class FacadeIndex:
    def __init__(self, vertices, triangles, *, cell=8., max_triangles=2_000_000):
        v=np.asarray(vertices,dtype=float); t=np.asarray(triangles)
        if v.ndim!=2 or v.shape[1]!=3 or not np.isfinite(v).all():
            raise ValueError("invalid facade vertices")
        if t.ndim!=2 or t.shape[1]!=3 or t.dtype.kind not in "iu" or len(t)>max_triangles:
            raise ValueError("invalid facade triangles")
        if len(t) and (t.min()<0 or t.max()>=len(v)):
            raise ValueError("invalid facade triangle index")
        if not np.isfinite(cell) or cell<=0: raise ValueError("invalid index cell")
        self.v=v; self.t=t; self.cell=cell; self.index={}
        # Index only near-vertical triangles; roof and ground do not
        # constitute facade evidence. Keep actual triangle IDs.
        a,b,c=v[t[:,0]],v[t[:,1]],v[t[:,2]]
        cross=np.cross(b-a,c-a); norm=np.linalg.norm(cross,axis=1)
        selected=np.flatnonzero((norm>1e-8)&(np.abs(cross[:,2])<=.28*norm))
        self.normals=cross/np.maximum(norm[:,None],1e-12)
        self.selected_count=len(selected)
        entries=0
        for i in selected:
            pts=v[t[i],:2]
            lo=np.floor(pts.min(axis=0)/cell).astype(int)
            hi=np.floor(pts.max(axis=0)/cell).astype(int)
            entries+=int(np.prod(hi-lo+1))
            if entries>8_000_000: raise ValueError("facade index budget exceeded")
            for x in range(lo[0],hi[0]+1):
                for y in range(lo[1],hi[1]+1):
                    self.index.setdefault((x,y),[]).append(int(i))

    def nearby(self,a,b,tol):
        lo=np.floor((np.minimum(a,b)-tol)/self.cell).astype(int)
        hi=np.floor((np.maximum(a,b)+tol)/self.cell).astype(int)
        ids=set()
        for x in range(lo[0],hi[0]+1):
            for y in range(lo[1],hi[1]+1): ids.update(self.index.get((x,y),()))
        return sorted(ids)

    def measure(self, footprint, ground_at, roof_at, *, tolerance=.65):
        from shapely.geometry.polygon import orient
        if not isinstance(footprint,Polygon) or not footprint.is_valid: raise ValueError("invalid footprint")
        footprint=orient(footprint,sign=1.)
        result=[]
        for ring_id,ring in enumerate([footprint.exterior,*footprint.interiors]):
            coords=np.asarray(ring.coords)
            for edge_id,(a,b) in enumerate(zip(coords[:-1],coords[1:])):
                length=float(np.linalg.norm(b-a))
                if length<.7: continue
                tangent=(b-a)/length; normal=np.array([tangent[1],-tangent[0]])
                # Sample the roof profile along the whole edge, including
                # intermediate gable peaks, not merely its two corners.
                u=np.linspace(0,length,max(2,int(np.ceil(length/.25))+1))
                xy=a+u[:,None]*tangent
                base=[ground_at(*p) for p in xy]
                top=[roof_at(*p) for p in xy]
                item={"ring":ring_id,"edge":edge_id,"start_xy":a.tolist(),"end_xy":b.tolist(),
                      "outward_normal_xy":normal.tolist(),"length_m":length}
                if any(v is None or not np.isfinite(v) for v in (*base,*top)) or min(np.array(top)-base)<1:
                    result.append({**item,"status":"unresolved-height"});continue
                bounds=Polygon(list(zip(u,base))+list(zip(u[::-1],top[::-1])))
                polys=[]; offsets=[]; ids=[]
                for i in self.nearby(a,b,tolerance):
                    if abs(self.normals[i,:2]@normal)<.92: continue
                    p=self.v[self.t[i]]
                    rel=p[:,:2]-a; along=rel@tangent; off=rel@normal
                    if np.max(np.abs(off))>tolerance: continue
                    face=Polygon(np.column_stack((along,p[:,2])))
                    if not face.is_valid or face.area<1e-7: continue
                    clipped=face.intersection(bounds)
                    if clipped.area<1e-7: continue
                    polys.append(clipped);offsets.append(float(np.mean(off)));ids.append(i)
                area=float(unary_union(polys).area) if polys else 0.
                coverage=min(1.,area/bounds.area)
                result.append({**item,"status":"observed-wall-support" if coverage>=.55 else "insufficient-wall-support",
                               "coverage":coverage,"supported_area_m2":area,"expected_area_m2":float(bounds.area),
                               "source_triangles":len(ids),"median_offset_m":float(np.median(offsets)) if offsets else None,
                               "authority":"photogrammetry-vertical-support-not-openings"})
        return result
