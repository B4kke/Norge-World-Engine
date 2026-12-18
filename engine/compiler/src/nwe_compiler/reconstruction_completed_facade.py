"""Read-only facade evidence against the final experimental building shell.

Sample the actual roof/floor faces, not an unrelated earlier roof hypothesis.
No wall displacement, opening inference, or modification of closed geometry.
"""
from __future__ import annotations
import numpy as np
from shapely.geometry import Point, Polygon
from shapely.strtree import STRtree


class ShellHeightSampler:
    def __init__(self, shell):
        v=np.asarray(shell["vertices"],dtype=float)
        faces=np.asarray(shell["triangles"])
        n=shell["roof_triangle_count"]
        if (shell.get("status")!="candidate" or v.ndim!=2 or v.shape[1]!=3
            or not np.isfinite(v).all() or faces.ndim!=2 or faces.shape[1]!=3
            or faces.dtype.kind not in "iu" or not isinstance(n,int)
            or not 0<n<=100_000 or len(faces)<2*n or faces.min()<0 or faces.max()>=len(v)):
            raise ValueError("invalid completed shell")
        self.origin=v[0,:2].copy()
        roof=v[faces[:n]].copy()
        floor=v[faces[n:2*n][:,::-1]].copy()
        if not np.allclose(roof[:,:,:2],floor[:,:,:2],rtol=0,atol=1e-7):
            raise ValueError("roof-floor correspondence mismatch")
        self.xy=roof[:,:,:2]-self.origin
        self.roof=roof[:,:,2]
        self.floor=floor[:,:,2]
        self.polygons=[Polygon(a) for a in self.xy]
        if any(not p.is_valid or p.area<=1e-10 for p in self.polygons):
            raise ValueError("invalid projected shell face")
        self.tree=STRtree(self.polygons)
        self.inverse=np.linalg.inv(np.stack((self.xy[:,1]-self.xy[:,0],
                                              self.xy[:,2]-self.xy[:,0]),axis=2))

    def heights(self,x,y):
        q=np.asarray([x,y],dtype=float)-self.origin
        if not np.isfinite(q).all():return None,None
        # Shell vertices are rounded by the existing compiler. Use only a
        # sub-micrometre tolerance for rounding, not for extrapolation.
        point=Point(q)
        results=[]
        for i in sorted(self.tree.query(point.buffer(1e-6))):
            if self.polygons[i].distance(point)>1e-6:continue
            uv=self.inverse[i]@(q-self.xy[i,0])
            w=np.array([1.-uv.sum(),*uv])
            results.append((float(w@self.floor[i]),float(w@self.roof[i])))
        if not results:return None,None
        a=np.asarray(results)
        if np.ptp(a,axis=0).max()>1e-4:return None,None
        low,high=a.mean(axis=0)
        if high-low<1.:return None,None
        return float(low),float(high)

    def ground_at(self,x,y):return self.heights(x,y)[0]
    def roof_at(self,x,y):return self.heights(x,y)[1]


def completed_facade_evidence(record,footprint,*,point_index=None,mesh_index=None):
    if record.get("status")=="historical-roof-withheld":
        return {"status":"withheld","reason":"historical-roof-withheld"}
    shell=record.get("shell",{})
    method="primary-shell"
    source=record.get("selected_source")
    if record.get("status")!="inferred" or shell.get("status")!="candidate":
        p=record.get("preview_completion",{})
        if p.get("status")!="preview-candidate":
            return {"status":"unresolved","reason":"no-closed-shell"}
        shell=p["shell"];method=p.get("method");source=p.get("source")
    if point_index is None and mesh_index is None:
        return {"status":"unresolved","reason":"no-facade-source"}
    try:
        sampler=ShellHeightSampler(shell)
    except (ValueError,np.linalg.LinAlgError) as exc:
        return {"status":"unresolved","reason":"shell-height-sampler-invalid","detail":str(exc),"shell_method":method,"shell_source":source}
    if point_index is not None:
        edges=point_index.measure(footprint,sampler.ground_at,sampler.roof_at,retain_points=False)
        kind="native-photo-points"
        supported_status="point-wall-support-candidate"
    else:
        edges=mesh_index.measure(footprint,sampler.ground_at,sampler.roof_at)
        kind="photo-mesh-triangles"
        supported_status="observed-wall-support"
    compact=[{k:v for k,v in edge.items() if k not in
              ("observed_points","observed_patch","observed_coverage_uv")} for edge in edges]
    supported=[e for e in compact if e["status"]==supported_status]
    return {"status":"measured","authority":"facade-support-relative-to-inferred-shell-not-openings",
            "source_kind":kind,"shell_method":method,"shell_source":source,
            "edge_count":len(compact),"supported_edge_count":len(supported),
            "unresolved_height_edge_count":sum(e["status"]=="unresolved-height" for e in compact),
            "edges":compact}
