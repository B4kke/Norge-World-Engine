"""Opt-in, evidence-gated epoch policy for experimental reconstruction.

Acquisition intervals are caller-verified metadata, not inferred from filenames,
snapshot labels, publication times, or nominal survey years. No datum correction,
semantic demolition claim, canonical promotion or automatic historical deletion.
"""
from datetime import date
import numpy as np
from shapely import contains_xy
from shapely.geometry import shape

MIN_EPOCH_GAP_DAYS=365

def acquisition_epochs(sources):
    out={}
    for name,s in sorted(sources.items()):
        value=s.get("acquisition")
        if value is None: continue
        if not isinstance(value,dict) or set(value)!={"start","end","evidence"}:
            raise ValueError("invalid acquisition contract: "+name)
        if not isinstance(value["evidence"],str) or not value["evidence"].strip():
            raise ValueError("acquisition evidence required: "+name)
        try:
            a,b=(date.fromisoformat(value[k]) for k in ("start","end"))
        except (ValueError,TypeError) as e:
            raise ValueError("invalid acquisition date: "+name) from e
        if a.isoformat()!=value["start"] or b.isoformat()!=value["end"] or a>b:
            raise ValueError("invalid acquisition interval: "+name)
        out[name]=dict(value)
    return out

def newer(epochs,new,old):
    if new not in epochs or old not in epochs:return False
    return (date.fromisoformat(epochs[new]["start"])-date.fromisoformat(epochs[old]["end"])).days>=MIN_EPOCH_GAP_DAYS

def control_alignment(grid, photo, lidar_ground, footprints, *, support_m=1.):
    """Cross-sensor ground check, not georegistration or accuracy calibration.

    Classified LiDAR ground and photo surface outside mapped buildings.
    One median residual per 1m spatial bin, to avoid counting resampled cells
    as independent observations. No residual-based prefilter or bias correction.
    Trees and changed terrain can make this conservative check fail.
    """
    report={"status":"insufficient-control","authority":"cross-sensor-ground-consistency-not-registration-proof"}
    if photo is None or lidar_ground is None:return report
    if not np.isfinite(support_m) or support_m<=0:raise ValueError("invalid control support scale")
    support_m=max(1.,grid.cell,support_m)
    a=np.asarray(photo,float);b=np.asarray(lidar_ground,float)
    if a.shape!=grid.shape or b.shape!=grid.shape:raise ValueError("unaligned epoch control")
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    geoms=[]
    for f in footprints["features"]:
        p=shape(f["geometry"])
        if p.is_valid and not p.is_empty and p.geom_type in ("Polygon","MultiPolygon"):
            geoms.append((p.buffer(2.),1))
    excluded=rasterize(geoms,out_shape=grid.shape,transform=from_origin(grid.west,grid.north,grid.cell,grid.cell),
                        fill=0,dtype="uint8").astype(bool) if geoms else np.zeros(grid.shape,bool)
    rr,cc=np.nonzero(np.isfinite(a)&np.isfinite(b)&~excluded)
    if not len(rr):return report
    xy=np.column_stack((cc*grid.cell,rr*grid.cell))
    bins=np.floor(xy/support_m).astype(np.int64)
    _,inv=np.unique(bins,axis=0,return_inverse=True)
    order=np.argsort(inv,kind="stable")
    delta=(a[rr,cc]-b[rr,cc])[order];ids=inv[order]
    _,starts,counts=np.unique(ids,return_index=True,return_counts=True)
    # Vectorized median per spatial bin, sorting by bin then residual.
    order=np.lexsort((delta,ids));delta=delta[order]
    med=(delta[starts+(counts-1)//2]+delta[starts+counts//2])/2
    blocks=len(np.unique(np.floor(xy/max(5.,5*support_m)).astype(np.int64),axis=0))
    report.update(control_cells=len(rr),control_bins=len(med),spatial_blocks=blocks,support_m=float(support_m),
                  median_delta_m=float(np.median(med)),absolute_p90_m=float(np.quantile(np.abs(med),.9)))
    if len(med)>=20 and blocks>=4:
        report["status"]="consistent" if abs(report["median_delta_m"])<=.15 and report["absolute_p90_m"]<=.35 else "inconsistent"
    return report

def supported_heights(inside,relative,*,grid_cell,support_cell):
    """Equal-area support bins, not filled geometry.

    A bin is supported by observed cells only. Weight coverage by the
    number of footprint cells in that bin, including clipped boundaries.
    Return one median per supported bin, plus actual raw coverage.
    """
    if not np.isfinite([grid_cell,support_cell]).all() or grid_cell<=0 or support_cell<grid_cell:
        raise ValueError("invalid support scale")
    rr,cc=np.nonzero(inside)
    if not len(rr):return np.empty(0),np.empty(0),0.
    # Work in metric support bins rather than rounding a 0.5m source
    # to an inflated 0.6m support on a 0.2m raster.
    bins=np.floor(np.column_stack((rr+.5,cc+.5))*grid_cell/support_cell+1e-10).astype(np.int64)
    _,inv,counts=np.unique(bins,axis=0,return_inverse=True,return_counts=True)
    values=relative[rr,cc];ok=np.isfinite(values)
    if not ok.any():return np.empty(0),np.empty(0),0.
    ids=inv[ok];z=values[ok];order=np.lexsort((z,ids));ids,z=ids[order],z[order]
    keys,starts,n=np.unique(ids,return_index=True,return_counts=True)
    med=(z[starts+(n-1)//2]+z[starts+n//2])/2
    return med,counts[keys]/len(rr),float(ok.sum()/len(rr))


def roof_epoch_decision(epochs, alignment, inside, surface, ground, fits, *, model_conflicts=(),grid_cell=1.,support_cell=None):
    """Resolve only photo-supported building changes; all meaningful rivals
    must be demonstrably older. Preserve all original conflict evidence.
    """
    photo=surface.get("photogeometry")
    rec={"status":"not-selected","authority":"experimental-epoch-selection-not-confirmed-change"}
    if photo is None or alignment.get("status")!="consistent":
        return {**rec,"reason":"missing-photo-or-consistent-ground-control"}
    domain=inside&np.isfinite(ground)
    total=int(inside.sum())
    if not total:return {**rec,"reason":"empty-footprint"}
    observed=domain&np.isfinite(photo)
    roof=observed&(photo-ground>1.8)&(photo-ground<100)
    scale=grid_cell if support_cell is None else max(grid_cell,support_cell)
    rel=np.where(observed,photo-ground,np.nan)
    heights,weights,raw=supported_heights(inside,rel,grid_cell=grid_cell,support_cell=scale)
    rec.update(photo_coverage=float(weights.sum()),photo_roof_coverage=float(weights[(heights>1.8)&(heights<100)].sum()),
               photo_groundlike_coverage=float(weights[np.abs(heights)<=.35].sum()),
               raw_photo_coverage=raw,raw_photo_roof_coverage=float(roof.sum()/total),
               support_cell_m=float(scale),support_bins=len(heights))
    rivals=[];disagreements=[]
    for name,a in sorted(surface.items()):
        if name=="photogeometry":continue
        valid=inside&np.isfinite(a)
        if not valid.any():continue
        rivals.append(name)
        overlap=observed&valid
        if overlap.sum()>=20:
            d=photo[overlap]-a[overlap]
            fraction=float(np.mean(np.abs(d)>.8))
            if fraction>.25:disagreements.append({"source":name,"overlap_cells":int(overlap.sum()),"fraction_over_0_8m":fraction,"median_delta_m":float(np.median(d))})
    rec.update(rival_sources=rivals,disagreements=disagreements)
    if not rivals or not all(newer(epochs,"photogeometry",n) for n in rivals):
        return {**rec,"reason":"rival-epoch-unknown-overlapping-or-not-older"}
    # A current footprint with a newer low surface can be stale. Never
    # assert demolition, but do not resurrect an old roof in this mode.
    if rec["support_bins"]>=20 and rec["photo_groundlike_coverage"]>=.85 and any(d["median_delta_m"]<-.8 and fits.get(d["source"],{}).get("status")=="inferred" for d in disagreements):
        return {**rec,"status":"withhold-historical-roof","reason":"newer-groundlike-surface"}
    fit=fits.get("photogeometry",{})
    if rec["support_bins"]<20 or rec["photo_roof_coverage"]<.75 or fit.get("status")!="inferred" or fit.get("holdout_rmse_m",float("inf"))>.35:
        return {**rec,"reason":"insufficient-newer-roof-evidence"}
    return {**rec,"status":"prefer-newer-photo","reason":"supported-newer-roof","possible_change":bool(disagreements or model_conflicts)}

def crown_epoch_check(grid,crown,profile,photo,ground,epochs,alignment,*,support_cell=None):
    """Historical LiDAR structure is retained; do not assert current trees
    when newer surface coverage disagrees or cannot corroborate."""
    if photo is None or not newer(epochs,"photogeometry","lidar"):
        return {"status":"not-comparable"}
    if alignment.get("status")!="consistent":
        return {"status":"unverified","reason":"cross-sensor-control-failed"}
    poly=shape(crown["geometry"]);w,s,e,n=poly.bounds
    c0=max(0,int(np.floor((w-grid.west)/grid.cell)));c1=min(grid.width,int(np.ceil((e-grid.west)/grid.cell)))
    r0=max(0,int(np.floor((grid.north-n)/grid.cell)));r1=min(grid.height,int(np.ceil((grid.north-s)/grid.cell)))
    rr,cc=np.mgrid[r0:r1,c0:c1]
    inside=contains_xy(poly,grid.west+(cc+.5)*grid.cell,grid.north-(rr+.5)*grid.cell)
    z=photo[r0:r1,c0:c1]-ground[r0:r1,c0:c1]
    scale=grid.cell if support_cell is None else max(grid.cell,support_cell)
    heights,weights,raw=supported_heights(inside,z,grid_cell=grid.cell,support_cell=scale)
    coverage=float(weights.sum())
    rec={"status":"unverified","photo_coverage":coverage,"raw_photo_coverage":raw,
         "support_cell_m":float(scale),"support_bins":len(heights),"authority":"surface-height-consistency-not-tree-identity"}
    if len(heights)<8 or coverage<.65:return {**rec,"reason":"insufficient-newer-crown-coverage"}
    old=profile.get("height_p98_m",crown.get("height_p95_m"))
    if old is None or not np.isfinite(old) or old<=0:return {**rec,"reason":"invalid-historical-height"}
    new=float(np.quantile(heights,.95));delta=new-old
    rec.update(lidar_height_m=float(old),photo_height_p95_m=new,delta_m=float(delta))
    if new<2 or abs(delta)>max(1.,.15*old):
        return {**rec,"status":"potential-change","reason":"newer-crown-height-disagreement"}
    return {**rec,"status":"height-consistent"}
