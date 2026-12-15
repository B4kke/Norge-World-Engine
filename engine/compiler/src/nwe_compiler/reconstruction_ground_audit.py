"""Diagnose disagreements without changing any source or accepted terrain.
All comparisons are descriptive, not independent accuracy or registration tests.
"""
import numpy as np
from scipy.ndimage import binary_erosion

def residual_stats(delta):
    d=np.asarray(delta,dtype=float);d=d[np.isfinite(d)]
    if not len(d):return {"count":0}
    med=float(np.median(d))
    return {"count":len(d),"median_m":med,"mad_m":float(np.median(np.abs(d-med))),
            "p10_m":float(np.quantile(d,.1)),"p90_m":float(np.quantile(d,.9)),
            "absolute_p90_m":float(np.quantile(np.abs(d),.9)),
            "above_035_count":int((np.abs(d)>.35).sum()),
            "below_minus_015_count":int((d<-.15).sum())}

def audit_ground_pairs(grid,sources,reference="dtm",*,conflict_mask=None):
    """Compare pairwise source differences and distinguish raster support
    from slope effects and spatially concentrated differences.
    """
    if reference not in sources:raise ValueError("missing reference")
    if any(np.shape(a)!=grid.shape for a in sources.values()):raise ValueError("unaligned audit")
    if conflict_mask is not None and np.shape(conflict_mask)!=grid.shape:raise ValueError("unaligned conflict")
    ref=np.asarray(sources[reference],float)
    dy,dx=np.gradient(ref,grid.cell)
    slope=np.hypot(dx,dy)
    slope[~binary_erosion(np.isfinite(ref),border_value=0)]=np.nan
    pairs={}
    names=sorted(sources)
    for i,a in enumerate(names):
        for b in names[i+1:]:
            d=np.asarray(sources[b],float)-sources[a]
            valid=np.isfinite(d)
            stats=residual_stats(d)
            stats["direction"]=b+" minus "+a
            stats["by_reference_slope"]={label:residual_stats(d[mask]) for label,mask in (
                ("flat_under_0.1",slope<.1),("moderate_0.1_to_0.3",(slope>=.1)&(slope<.3)),
                ("steep_0.3_or_more",slope>=.3),("unknown",~np.isfinite(slope)))}
            if conflict_mask is not None:
                stats["pair_exceeds_035_in_combined_conflicts"]=int((valid&(np.abs(d)>.35)&conflict_mask).sum())
            # 10m reporting bins in global projected coordinates. Do not
            # average source arrays or classify an offset as a correction.
            rr,cc=np.nonzero(valid)
            east=grid.west+(cc+.5)*grid.cell;north=grid.north-(rr+.5)*grid.cell
            keys=np.floor(np.column_stack((east,north))/10).astype(np.int64)
            if len(keys):
                order=np.lexsort((keys[:,1],keys[:,0]));keys=keys[order]
                values=d[rr[order],cc[order]]
                unique,starts,counts=np.unique(keys,axis=0,return_index=True,return_counts=True)
                blocks=[{"west":int(k[0])*10,"south":int(k[1])*10,**residual_stats(values[s:s+n])}
                        for k,s,n in zip(unique,starts,counts) if n>=5]
                stats["blocks_10m"]=blocks
                stats["block_median_range_m"]=[min(v["median_m"] for v in blocks),max(v["median_m"] for v in blocks)] if blocks else None
            else:stats["blocks_10m"]=[]
            pairs[a+"__"+b]=stats
    return {"authority":"descriptive-pairwise-evidence-no-correction","pairs":pairs}

def sample_bilinear(grid,raster,xyz):
    """Evaluate height at the original XY, not at a rounded grid center.
    Refuse nodata and extrapolation. Input raster remains untouched.
    """
    a=np.asarray(raster,float);p=np.asarray(xyz,float)
    if a.shape!=grid.shape or p.ndim!=2 or p.shape[1]!=3:raise ValueError("unaligned point audit")
    out=np.full(len(p),np.nan)
    ids=np.flatnonzero(np.isfinite(p).all(axis=1))
    x=(p[ids,0]-grid.west)/grid.cell-.5;y=(grid.north-p[ids,1])/grid.cell-.5
    col=np.floor(x).astype(int);row=np.floor(y).astype(int)
    good=(row>=0)&(col>=0)&(row<grid.height-1)&(col<grid.width-1)
    ids=ids[good];r=row[good];c=col[good];u=x[good]-c;v=y[good]-r
    corners=np.column_stack((a[r,c],a[r,c+1],a[r+1,c],a[r+1,c+1]))
    weights=np.column_stack(((1-u)*(1-v),u*(1-v),(1-u)*v,u*v))
    valid=np.isfinite(corners).all(axis=1)
    out[ids[valid]]=np.sum(corners[valid]*weights[valid],axis=1)
    return out

def audit_points_against_raster(grid,raster,xyz):
    p=np.asarray(xyz,float)
    return residual_stats(p[:,2]-sample_bilinear(grid,raster,p))
