"""Observed fine roof surfaces and residual components, independent of proxy shells.

Use original fine cell elevations, not the fitted roof's Z. A patch is
evidence only: vegetation, HVAC and roof geometry are not automatically
distinguishable from airborne height data. Do not close holes or invent walls.
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage as ndi
from shapely import contains_xy
from .reconstruction_roof import height_at

def roof_detail(grid, footprint, surface, ground, model=None, *, min_residual_m=.25,
                min_area_m2=.5, max_step_m=.6, max_triangles=100_000):
    z=np.asarray(surface,dtype=float);g=np.asarray(ground,dtype=float)
    if z.shape!=grid.shape or g.shape!=grid.shape: raise ValueError("unaligned roof detail raster")
    if not np.isfinite([min_residual_m,min_area_m2,max_step_m]).all() or min(min_residual_m,min_area_m2,max_step_m)<=0:
        raise ValueError("invalid roof detail thresholds")
    x0,y0,x1,y1=footprint.bounds
    c0=max(0,int(np.floor((x0-grid.west)/grid.cell)));c1=min(grid.width,int(np.ceil((x1-grid.west)/grid.cell)))
    r0=max(0,int(np.floor((grid.north-y1)/grid.cell)));r1=min(grid.height,int(np.ceil((grid.north-y0)/grid.cell)))
    if c1<=c0 or r1<=r0: return {"status":"outside-tile"}
    rr,cc=np.mgrid[r0:r1,c0:c1];x=grid.west+(cc+.5)*grid.cell;y=grid.north-(rr+.5)*grid.cell
    z=z[r0:r1,c0:c1];g=g[r0:r1,c0:c1]
    # Erode by half a cell diagonal so each exported triangle is wholly
    # within the footprint even near concave edges and courtyard holes.
    safe=footprint.buffer(-grid.cell*np.sqrt(2)/2)
    inside=contains_xy(footprint,x,y)
    supported=inside&np.isfinite(z)&np.isfinite(g)&(z-g>1.8)&(z-g<100)
    valid=supported&contains_xy(safe,x,y)
    record={"status":"evidence-only","valid_cells":int(supported.sum()),"footprint_cells":int(inside.sum()),
            "coverage":float(supported.sum()/max(1,inside.sum())),"cell_m":grid.cell,
            "authority":"observed-photogeometry-cell-surface-not-confirmed-roof-components",
            "residual_components":[]}
    if min(z.shape)<2 or not valid.any():return {**record,"status":"insufficient-observed-surface"}
    # At large steps leave gaps; no triangles that bridge a roof discontinuity.
    mask=valid[:-1,:-1]&valid[1:,:-1]&valid[:-1,1:]&valid[1:,1:]
    hi=np.maximum.reduce([z[:-1,:-1],z[1:,:-1],z[:-1,1:],z[1:,1:]])
    lo=np.minimum.reduce([z[:-1,:-1],z[1:,:-1],z[:-1,1:],z[1:,1:]])
    mask &= hi-lo<=max_step_m
    r,c=np.nonzero(mask)
    if 2*len(r)>max_triangles: return {**record,"status":"triangle-budget-exceeded"}
    w=z.shape[1];nw=r*w+c;sw=nw+w;se=sw+1;ne=nw+1
    faces=np.stack((np.column_stack((nw,sw,se)),np.column_stack((nw,se,ne))),axis=1).reshape(-1,3)
    ids,inv=np.unique(faces,return_inverse=True)
    record["mesh"]={"vertices":np.column_stack((x.ravel()[ids],y.ravel()[ids],z.ravel()[ids])).tolist(),
                    "triangles":inv.reshape(-1,3).tolist(),"authority":"fine-observed-surface-open-mesh"}
    record["triangles"]=len(faces);record["omitted_quads"]=int(mask.size-mask.sum())
    if model is None or model.get("status")!="inferred":return record
    residual=np.full(z.shape,np.nan)
    residual[supported]=z[supported]-np.array([height_at(model,a,b) for a,b in zip(x[supported],y[supported])])
    record["residual_rmse_m"]=float(np.sqrt(np.mean(residual[supported]**2)))
    for sign in (1,-1):
        labels,n=ndi.label(supported&(sign*residual>=min_residual_m))
        for i,sl in enumerate(ndi.find_objects(labels),1):
            local=labels[sl]==i;count=int(local.sum())
            if count*grid.cell**2<min_area_m2:continue
            vals=residual[sl][local];xx=x[sl][local];yy=y[sl][local]
            record["residual_components"].append({"kind":"above-model" if sign>0 else "below-model",
                "area_m2":count*grid.cell**2,"center_xy":[float(np.median(xx)),float(np.median(yy))],
                "median_delta_m":float(np.median(vals)),"max_absolute_delta_m":float(np.max(np.abs(vals))),
                "bounds_en":[float(xx.min()-grid.cell/2),float(yy.min()-grid.cell/2),float(xx.max()+grid.cell/2),float(yy.max()+grid.cell/2)],
                "authority":"height-anomaly-not-object-classification"})
    return record
