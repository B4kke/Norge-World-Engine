"""Experimental roof construction: separate supported edge strips from shell.

No assumed wall-vs-roof footprint reference, no invented thickness or
structural engineering claims. The strips are open presentation surfaces;
the existing watertight shell remains the collision/volume hypothesis.
"""
from __future__ import annotations
from collections import Counter
import numpy as np
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union
from .reconstruction_structural_roof import structural_roof_preview


def recover_boundary_roof(diagnostic,index,grid,ground,footprint,x,y,inside,surface,local_ground,*,support_cell,ground_at):
    model=diagnostic.get("expanded_model")
    if model is None:
        return {"status":"unresolved","reason":"no-expanded-only-validated-fit"}
    raw=index.query(footprint,grid,ground)
    # Expanded training does not authorize missing interior support. Keep the
    # original structural interior/raster/foundation/closed-shell vetoes.
    result=structural_roof_preview(x,y,inside,surface,local_ground,footprint,model,
        support_cell=support_cell,ground_at=ground_at,native_xyz=raw)
    result["method"]="boundary-assisted-structural-roof"
    result["fit_domain"]="expanded-search-hypothesis-original-shell-footprint"
    return result


def roof_edge_strips(shell,footprint,raw,*,support_cell,neighbours=()):
    report={"status":"unresolved","authority":"source-supported-inferred-roof-edge-not-surveyed-eave",
            "footprint_reference":"unknown","collision_policy":"retain-original-closed-shell",
            "edges":[],"geometry":{"vertices":[],"triangles":[]}}
    if shell.get("status")!="candidate":
        return {**report,"reason":"no-closed-shell"}
    raw=np.asarray(raw,float)
    v=np.asarray(shell["vertices"],float)
    faces=np.asarray(shell["triangles"][:shell["roof_triangle_count"]],int)
    if len(raw)>50_000 or len(faces)>20_000:
        return {**report,"reason":"construction-budget"}
    if raw.ndim!=2 or raw.shape[1]!=3 or not np.isfinite(raw).all():
        raise ValueError("invalid construction observations")
    counts=Counter(tuple(sorted((int(t[i]),int(t[(i+1)%3])))) for t in faces for i in range(3))
    accepted=[]
    exterior=LineString(footprint.exterior.coords)
    # Width is a sampled strip hypothesis, not a measured full eave width.
    # Require coverage in both radial bands and close to the proposed edge.
    if not np.isfinite(support_cell) or support_cell<=0:raise ValueError("invalid support scale")
    step=max(.25,min(.5,float(support_cell)/2))
    for t in faces:
        for i in range(3):
            ia,ib,ic=map(int,(t[i],t[(i+1)%3],t[(i+2)%3]))
            if counts[tuple(sorted((ia,ib)))]!=1:continue
            a,b,c=v[[ia,ib,ic]]
            d=b[:2]-a[:2];length=float(np.linalg.norm(d))
            if length<max(1.,2*support_cell):continue
            line=LineString([a[:2],b[:2]])
            if not exterior.buffer(1e-6).covers(line):continue
            tangent=d/length;out=np.array([tangent[1],-tangent[0]])
            if np.dot(c[:2]-a[:2],out)>0:out=-out
            matrix=np.stack((b[:2]-a[:2],c[:2]-a[:2]))
            if abs(np.linalg.det(matrix))<1e-8:continue
            slope=np.linalg.solve(matrix,[b[2]-a[2],c[2]-a[2]])
            if np.linalg.norm(slope)>2.:continue
            q=raw[:,:2]-a[:2];u=q@tangent;r=q@out
            z=a[2]+q@slope;err=np.abs(raw[:,2]-z)
            near=(u>=0)&(u<=length)&(r>0)&(r<=1.)
            bins=max(2,int(np.ceil(length/max(.5,support_cell))))
            if bins>200:continue
            chosen=None
            for width in np.arange(2*step,1.00001,step):
                # Do not fill corners or cross another footprint; avoid
                # strips that overlap concave/self-neighbour roof sections.
                points=np.array([a[:2],b[:2],b[:2]+out*width,a[:2]+out*width])
                poly=Polygon(points)
                if (poly.intersection(footprint).area>1e-7 or
                    any(poly.intersects(p) for p in neighbours) or
                    any(poly.intersection(p).area>1e-7 for p in accepted)):break
                inside=near&(r<=width)
                # Every tangential bin needs actual interior/exterior-band
                # support. Reject vegetation/other surfaces rather than
                # selecting a small agreeing subset and ignoring conflicts.
                lower=inside&(r<=width/2);upper=inside&(r>width/2)
                def occupancy(mask):
                    return len(np.unique(np.minimum(bins-1,np.floor(u[mask]/length*bins).astype(int))))
                if occupancy(lower&(err<=.35))!=bins or occupancy(upper&(err<=.35))!=bins:break
                if occupancy(upper&(r>=width-step/2)&(err<=.35))!=bins:break
                if np.quantile(err[inside],.9)>.35:break
                chosen=(float(width),points,poly,int(inside.sum()),float(np.quantile(err[inside],.9)))
            if chosen is None:continue
            width,points,poly,count,p90=chosen
            accepted.append(poly)
            xyz=np.column_stack((points,a[2]+(points-a[:2])@slope))
            ids=report["geometry"]["vertices"];tri=report["geometry"]["triangles"];base=len(ids)
            ids.extend(xyz.tolist())
            # Positive XY winding => upward facing after ENU->glTF transform.
            winding=float(np.linalg.det(np.stack((points[1]-points[0],points[2]-points[0]))))
            local=((0,1,2),(0,2,3)) if winding>0 else ((0,2,1),(0,3,2))
            tri.extend([[base+k for k in f] for f in local])
            report["edges"].append({"shell_edge":[ia,ib],"supported_strip_width_m":width,
                "length_m":length,"support_bins_per_band":bins,"elevated_returns":count,
                "residual_p90_m":p90,"authority":"same-campaign-plane-agreement-not-independent-survey"})
    if accepted:
        report.update(status="candidate",projected_area_m2=float(unary_union(accepted).area))
    else:report["reason"]="no-continuously-supported-exterior-strip"
    return report
