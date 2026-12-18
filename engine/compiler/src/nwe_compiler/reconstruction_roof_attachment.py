"""Piecewise roof attachment for compact upstands across ridges/valleys.

Only the inferred presentation mesh changes. No roof shell modification,
no invented thickness, no classified chimney and no collision admission.
"""
from __future__ import annotations
import numpy as np
from shapely import get_coordinates
from shapely.geometry import Polygon, LineString
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from .reconstruction_completed_facade import ShellHeightSampler


def piecewise_upstand_geometry(shell,details):
    try:
        sampler=ShellHeightSampler(shell)
    except (ValueError,np.linalg.LinAlgError):
        return None
    vertices=[];triangles=[]
    for detail in details:
        w,s,e,n=detail["bounds_xy_m"]
        world=np.asarray(detail.get("corners_xy_m",[[w,s],[e,s],[e,n],[w,n]]),float)
        if world.shape!=(4,2) or not np.isfinite(world).all():return None
        top=float(detail["top_z_m"])
        if not np.isfinite(top):return None
        poly=Polygon(world-sampler.origin)
        if not poly.is_valid or poly.area<=1e-8 or not poly.equals(poly.convex_hull):return None
        poly=orient(poly,sign=1.)
        parts=[]
        # Local metre coordinates avoid UTM-scale cancellation. A coverage
        # union and sum test rejects gaps and positive-area overlapping faces.
        for i in sorted(sampler.tree.query(poly)):
            part=poly.intersection(sampler.polygons[i])
            if part.area<=1e-10:continue
            if not isinstance(part,Polygon) or len(part.interiors):return None
            parts.append(part)
            if len(parts)>512:return None
            for q in np.asarray(part.exterior.coords):
                uv=sampler.inverse[i]@(q-sampler.xy[i,0])
                h=float(np.array([1.-uv.sum(),*uv])@sampler.roof[i])
                actual=sampler.roof_at(*(q+sampler.origin))
                # The linear face reaches its extrema at clipped vertices.
                # Check internal ridge peaks and discontinuities as well as
                # corners, not just the exterior ring of the upstand.
                if actual is None or abs(h-actual)>1e-4 or top-h<.5:return None
        if not parts:return None
        union=unary_union(parts)
        tol=max(1e-9,1e-7*poly.area)
        if poly.symmetric_difference(union).area>tol or sum(p.area for p in parts)-union.area>tol:return None
        corners=np.asarray(poly.exterior.coords)[:-1]
        ring=[]
        # Split each side at all roof-face intersections so bottom segments
        # follow the roof exactly, including changes of slope at a ridge.
        for a,b in zip(corners,np.roll(corners,-1,axis=0)):
            d=b-a;length=float(np.linalg.norm(d))
            if length<=1e-7:return None
            line=LineString([a,b]);params=[0.,1.]
            for part in parts:
                for q in get_coordinates(line.intersection(part)):
                    t=float(np.dot(q-a,d)/(length*length))
                    if -1e-7<=t<=1.+1e-7:params.append(float(np.clip(t,0.,1.)))
            unique=[]
            for t in sorted(params):
                if not unique or (t-unique[-1])*length>1e-7:unique.append(t)
            unique[0]=0.
            if (1.-unique[-1])*length<=1e-7:unique[-1]=1.
            else:unique.append(1.)
            for t0,t1 in zip(unique[:-1],unique[1:]):
                q0=a+t0*d;q1=a+t1*d
                z0=sampler.roof_at(*(q0+sampler.origin));z1=sampler.roof_at(*(q1+sampler.origin))
                zm=sampler.roof_at(*((q0+q1)/2+sampler.origin))
                if None in (z0,z1,zm) or min(top-z0,top-z1,top-zm)<.5:return None
                if abs(zm-(z0+z1)/2)>1e-4:return None
                ring.append([*(q0+sampler.origin),z0])
                if len(ring)>2048:return None
        if len(ring)<4:return None
        bottom=np.asarray(ring,float);count=len(bottom);j=len(vertices)
        cap=bottom.copy();cap[:,2]=top
        center=np.asarray(poly.centroid.coords[0])+sampler.origin
        vertices.extend(bottom.tolist());vertices.extend(cap.tolist());vertices.append([*center,top])
        for a in range(count):
            b=(a+1)%count
            # CCW ring, upward cap and outward side normals. The fan keeps
            # even collinear boundary nodes, preventing top-edge T junctions.
            triangles.extend([[j+count*2,j+count+a,j+count+b],
                [j+a,j+b,j+count+b],[j+a,j+count+b,j+count+a]])
    if not triangles:return None
    p=np.asarray(vertices)[np.asarray(triangles)]
    if np.any(np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)<=1e-10):return None
    return {"vertices":vertices,"triangles":triangles}
