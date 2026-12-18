"""Vertical facade candidates from raw photogrammetric point clouds.

Not all points near a footprint are wall points. Require vertical
distribution and a coherent near-perimeter offset; preserve the observed
samples separately. Missing evidence is not a window or door.
"""
from __future__ import annotations
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry.polygon import orient

class PointFacadeIndex:
    def __init__(self,xyz,*,max_points=8_000_000):
        p=np.asarray(xyz,dtype=float)
        if p.ndim!=2 or p.shape[1]!=3 or len(p)>max_points:raise ValueError("invalid point facade source")
        self.xyz=p[np.isfinite(p).all(axis=1)]
        self.tree=cKDTree(self.xyz[:,:2])

    def measure(self,footprint,ground_at,roof_at,*,tolerance=.65,cell=.3,max_points=50_000,retain_points=True):
        if not np.isfinite([tolerance,cell]).all() or min(tolerance,cell)<=0:raise ValueError("invalid facade support scale")
        result=[];retained=0
        for ring_id,ring in enumerate([orient(footprint,sign=1).exterior,*orient(footprint,sign=1).interiors]):
            xy=np.asarray(ring.coords)
            for edge_id,(a,b) in enumerate(zip(xy[:-1],xy[1:])):
                length=float(np.linalg.norm(b-a))
                if length<.7:continue
                tangent=(b-a)/length;normal=np.array([tangent[1],-tangent[0]])
                rec={"ring":ring_id,"edge":edge_id,"start_xy":a.tolist(),"end_xy":b.tolist(),"length_m":length,
                     "status":"insufficient-wall-support","authority":"point-cloud-wall-candidate-not-openings-or-survey"}
                n=max(2,int(np.ceil(length/cell)));u=(np.arange(n)+.5)*length/n
                base=np.array([ground_at(*(a+tangent*d)) for d in u],dtype=float)
                top=np.array([roof_at(*(a+tangent*d)) for d in u],dtype=float)
                if not np.isfinite(base).all() or not np.isfinite(top).all() or np.any(top-base<1):
                    result.append({**rec,"status":"unresolved-height"});continue
                q=self.xyz[self.tree.query_ball_point((a+b)/2,np.hypot(length/2,tolerance),return_sorted=True)]
                rel=q[:,:2]-a;along=rel@tangent;off=rel@normal
                keep=(along>=0)&(along<length)&(np.abs(off)<=tolerance)
                q,along,off=q[keep],along[keep],off[keep]
                col=np.minimum(n-1,np.floor(along/length*n).astype(int))
                keep=(q[:,2]>=base[col]+.15)&(q[:,2]<=top[col]-.15)
                q,col,off=q[keep],col[keep],off[keep]
                area=float(np.mean(top-base)*length)
                rec.update(expected_area_m2=area,supported_area_m2=0.,coverage=0.,source_points=len(q))
                if len(q)<12:result.append(rec);continue
                # Dominant offset peak; exclude mixed vegetation and
                # secondary parallel surfaces using a tight band.
                edges=np.linspace(-tolerance,tolerance,max(3,int(np.ceil(2*tolerance/.15))+1))
                counts,_=np.histogram(off,bins=edges);k=int(np.argmax(counts))
                center=(edges[k]+edges[k+1])/2
                select=np.abs(off-center)<=.16
                if select.sum()<12 or select.mean()<.55:result.append(rec);continue
                q,col,off=q[select],col[select],off[select]
                z0=float(base.min());rows=int(np.ceil((top.max()-z0)/cell))
                if rows*n>200_000:result.append({**rec,"status":"support-budget-exceeded"});continue
                row=np.floor((q[:,2]-z0)/cell).astype(int)
                bins=np.unique(np.column_stack((row,col)),axis=0)
                # Demand spread across height and facade length, not just eaves.
                if len(np.unique(bins[:,0]))<4 or len(np.unique(bins[:,1]))<3:
                    result.append(rec);continue
                supported=min(area,len(bins)*(length/n)*cell)
                rec.update(supported_area_m2=float(supported),coverage=float(supported/area),
                           median_offset_m=float(np.median(off)),coherent_points=len(q),
                           status="point-wall-support-candidate" if supported/area>=.55 else "insufficient-wall-support")
                if retain_points:
                    retained+=len(q)
                    if retained>max_points:raise ValueError("point facade patch budget exceeded")
                    # Retain original XYZ, not projected or reconstructed wall planes.
                    rec["observed_points"]=q[np.lexsort((q[:,2],q[:,1],q[:,0]))].tolist()
                rec["point_support_cell_m"]=cell
                result.append(rec)
        return result
