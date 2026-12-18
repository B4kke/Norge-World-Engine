"""Experimental secondary DOM roof proposal with untouched photo validation.

No fusion into source grids, no historical override, no adaptive threshold
search. The secondary DTM is a datum/ground check, not a replacement floor.
Same-project LiDAR is descriptive consistency evidence, not independent truth.
"""
import numpy as np
from datetime import date
from scipy.spatial import cKDTree
from shapely import contains_xy
from .reconstruction_segmented_roof import segmented_roof_preview, _design
from .reconstruction_roof_fusion import _bins, _epoch_compatible


def donor_provenance_independent(photo_provenance, donor_provenance):
    """A donor must be a distinct source artifact, not a photo-derived layer.

    The compiler cannot authenticate actual flight separation from project
    metadata; it can refuse candidates that share any declared dataset,
    snapshot or source digest with the validating photogeometry.
    """
    fields=("dataset","snapshot","sha256")
    if not all(isinstance(d.get(k),str) and d[k].strip()
               for d in (photo_provenance,donor_provenance) for k in fields):
        return False
    return all(photo_provenance[k]!=donor_provenance[k] for k in fields)


def donor_epoch_rejection(epochs, donor_name):
    """One shared eligibility rule for ranking and final validation."""
    if not _epoch_compatible(epochs,"photogeometry",donor_name):
        return "unknown-or-newer-donor-epoch"
    if date.fromisoformat(epochs[donor_name]["end"])>=date.fromisoformat(epochs["photogeometry"]["start"]):
        return "donor-epoch-not-strictly-older"
    return None


def rank_secondary_donors(candidates, epochs):
    """Select only eligible candidates; never rank by validation residuals."""
    eligible=[candidate for candidate in candidates if donor_epoch_rejection(epochs,candidate[1]) is None]
    return min(eligible,default=None)


def secondary_roof_preview(grid, footprint, ground, photo, donor, donor_ground,
                           photo_xyz, lidar_xyz, *, photo_scale, donor_scale,
                           lidar_scale, epochs, donor_name, ground_control, vertical_calibration=None):
    report={"status":"unresolved","method":"secondary-dom-photo-validated",
            "authority":"dated-secondary-surface-hypothesis-not-surveyed",
            "donor":donor_name,"ground_control":ground_control}
    def reject(reason):return {**report,"reason":reason}
    epoch_failure=donor_epoch_rejection(epochs,donor_name)
    if epoch_failure is not None:return reject(epoch_failure)
    offset=0.
    if vertical_calibration is not None:
        report["vertical_calibration"]=vertical_calibration
        if vertical_calibration.get("status")!="validated-offset":
            return reject("unverified-local-vertical-calibration")
        offset=vertical_calibration.get("photo_minus_ground_m")
        if (ground_control.get("status")!="inconsistent" or not isinstance(offset,(float,int))
            or not np.isfinite(offset) or not .05<=abs(offset)<=.5):
            return reject("invalid-local-vertical-calibration")
    elif ground_control.get("status")!="consistent":
        return reject("unverified-photo-ground-alignment")
    ground,photo,donor,donor_ground=map(lambda a:np.asarray(a,float),(ground,photo,donor,donor_ground))
    if any(a.shape!=grid.shape for a in (ground,photo,donor,donor_ground)):
        raise ValueError("unaligned secondary roof surfaces")
    if not all(np.isfinite(v) and v>0 for v in (photo_scale,donor_scale,lidar_scale)):
        raise ValueError("invalid secondary roof support scale")
    x,y=grid.xy()
    inside=contains_xy(footprint,x,y)
    if not 20<=inside.sum()<=250_000:return reject("secondary-domain-budget")
    origin=np.array([footprint.centroid.x,footprint.centroid.y])
    ring=contains_xy(footprint.buffer(1.).difference(footprint),x,y)
    paired=ring&np.isfinite(ground)&np.isfinite(donor_ground)
    if not ring.any() or paired.sum()/ring.sum()<.5:
        return reject("insufficient-secondary-ground-overlap")
    # Equal-area support, not 0.2 m interpolated raster pseudoreplication.
    delta=_bins(np.column_stack((x[paired],y[paired],donor_ground[paired]-ground[paired])),
                max(1.,donor_scale),origin)
    if len(delta)<8:return reject("insufficient-secondary-ground-bins")
    report["secondary_ground"]={"bins":len(delta),"median_m":float(np.median(delta[:,2])),
        "absolute_p90_m":float(np.quantile(np.abs(delta[:,2]),.9))}
    if abs(report["secondary_ground"]["median_m"])>.15 or report["secondary_ground"]["absolute_p90_m"]>.35:
        return reject("secondary-ground-disagreement")
    for a in (photo_xyz,lidar_xyz):
        if a.ndim!=2 or a.shape[1]!=3 or not np.isfinite(a).all():
            raise ValueError("invalid native secondary roof observations")
        if not contains_xy(footprint,a[:,0],a[:,1]).all():
            raise ValueError("secondary roof observations outside footprint")
    if not 20<=len(photo_xyz)<=50_000 or len(lidar_xyz)>50_000:
        return reject("secondary-native-point-budget")
    # Only temporary validation observations are corrected.
    if vertical_calibration is not None:
        photo=photo-offset
        photo_xyz=photo_xyz.astype(float,copy=True)
        photo_xyz[:,2]-=offset
    observed=inside&np.isfinite(photo)&np.isfinite(ground)
    elevated=observed&(photo-ground>1.8)&(photo-ground<100.)
    if not observed.any() or (observed&~elevated).sum()/observed.sum()>.10:
        return reject("current-photo-nonroof-veto")
    if not np.isfinite(ground[inside]).all():return reject("incomplete-ground-support")
    # Coverage is measured before fitting the donor and at photo support scale.
    raw=_bins(photo_xyz,photo_scale,origin)
    full=np.unique(np.floor((np.column_stack((x[inside],y[inside]))-origin)/photo_scale+1e-9).astype(np.int64),axis=0)
    if len(raw)<20:return reject("insufficient-current-photo-bins")
    coverage=min(1.,len(raw)/max(1,len(full)))
    distance=cKDTree(photo_xyz[:,:2]).query(np.column_stack((x[inside],y[inside])))[0]
    report["photo_support"]={"bins":len(raw),"coverage":coverage,
        "distance_p95_m":float(np.quantile(distance,.95)),"distance_max_m":float(distance.max())}
    if coverage<.55 or report["photo_support"]["distance_p95_m"]>max(.75,photo_scale) or distance.max()>1.5:
        return reject("insufficient-current-photo-spatial-support")
    # Fit on donor only. No photo sample participates in model selection.
    model=segmented_roof_preview(grid,footprint,donor,ground,support_cell=donor_scale)
    report["donor_fit"]={k:v for k,v in model.items() if k not in ("shell","model_parameters","model_hinges")}
    if model["status"]!="preview-candidate":return reject("secondary-dom-fit-failed")
    params=model["model_parameters"];base_origin=np.asarray(params["origin_xy"])
    hinges=[(np.asarray(h["normal"]),h["offset_m"]) for h in model["model_hinges"]]
    coef=np.asarray(params["coefficients"])
    def predict(xy):return _design(xy-base_origin,hinges)@coef+params["z_origin"]
    def score(points):
        error=np.abs(predict(points[:,:2])-points[:,2])
        return {"samples":len(error),"rmse_m":float(np.sqrt(np.mean(error**2))),
                "p90_m":float(np.quantile(error,.9)),"max_m":float(error.max())}
    def acceptable(s):return s["rmse_m"]<=.35 and s["p90_m"]<=.35 and s["max_m"]<=.8
    raster=np.column_stack((x[observed],y[observed],photo[observed]))
    report["photo_validation"]={"native_bins":score(raw),"native_returns":score(photo_xyz),
                               "all_observed_raster_cells":score(raster)}
    if not all(acceptable(s) for s in report["photo_validation"].values()):
        return reject("current-photo-model-disagreement")
    # Every actual donor roof face region needs independent photo evidence.
    def regions(xy):
        q=xy-base_origin;ids=np.zeros(len(q),int)
        for i,(normal,offset) in enumerate(hinges):ids|=((q@normal)>offset).astype(int)<<i
        return ids
    required=np.unique(regions(np.column_stack((x[inside],y[inside]))))
    ids=regions(raw[:,:2]);region_scores={}
    for region in required:
        part=raw[ids==region]
        if len(part)<3:return reject("unvalidated-current-photo-roof-region")
        region_scores[str(int(region))]=score(part)
        if not acceptable(region_scores[str(int(region))]):return reject("current-photo-region-disagreement")
    report["photo_region_validation"]=region_scores
    # Secondary raw LiDAR is from the donor family. It can veto a model
    # when supported, but is not an independent campaign validation.
    lidar=_bins(lidar_xyz,lidar_scale,origin)
    report["secondary_lidar"]={"bins":len(lidar),"authority":"same-family-consistency-only"}
    if len(lidar)>=8:
        report["secondary_lidar"].update(score(lidar))
        if not acceptable(report["secondary_lidar"]):return reject("secondary-lidar-model-disagreement")
    else:report["secondary_lidar"]["status"]="insufficient-support-not-corroborated"
    heights=predict(np.column_stack((x[inside],y[inside])))
    if not np.isfinite(heights).all() or np.any(heights-ground[inside]<1.):
        return reject("secondary-roof-ground-intersection")
    return {**model,**report,"status":"preview-candidate","source":donor_name,
            "source_contributions":{"proposal":donor_name,"validation":"photogeometry",
                "ground":"unchanged-primary","secondary_lidar":report["secondary_lidar"]},
            "source_residual_audit":{"status":"consistent","photo":report["photo_validation"],
                "regions":region_scores,"authority":"photo-not-used-for-donor-fit"}}
