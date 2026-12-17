"""Candidate compiler for one explicitly aligned tile, offline only.

The caller supplies the source contract. Unknown datum is rejected.
No resampling, source promotion, or renderer-specific geometry here.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import rasterio
from shapely.geometry import shape, Polygon
from .canonical import canonical_bytes
from .reconstruction_appearance import sample_roof_colour, validate_rgb, aligned_rgb
from .reconstruction_cover import source_cover, surface_evidence, ground_presentation_masks
from .reconstruction_photogeometry import read_mesh, mesh_arrays
from .reconstruction_facade import FacadeIndex
from .reconstruction_point_facade import PointFacadeIndex
from .reconstruction_ingest import read_las_tile, align_raster, check_crs, NoTileCoverage, horizontal_crs
from .reconstruction_resolution import resolution_plan, split_grid, crown_support_grid, expand_crown_labels
from .reconstruction_raw_roof import RoofPointIndex
from .reconstruction_grid import Grid, grid_points, lidar_layers, fuse_candidates, relative_height, infer_local_ground
from .reconstruction_vegetation import canopy_candidates, individual_crowns
from .reconstruction_tree3d import tree_profiles
from .reconstruction_canopy_inference import infer_canopy_returns
from .reconstruction_roof_detail import roof_detail
from .reconstruction_completion import complete_from_surface
from .reconstruction_segmented_roof import segmented_roof_preview
from .reconstruction_roof_fusion import fuse_roof_evidence, roof_source_codes, audit_fused_roof, roof_without_photo
from .reconstruction_ground_fusion import ground_fusion
from .reconstruction_ground_conflict import conflict_ground_preview
from .reconstruction_asset_fit import fit_tree_assets
from .reconstruction_object_fit import object_candidates, building_fidelity, clearance_checker
from .reconstruction_roof import fit_roof, roof_facets, closed_building_shell
from .reconstruction_temporal import acquisition_epochs, control_alignment, roof_epoch_decision, crown_epoch_check
from .reconstruction_spatial_control import SpatialGroundControl

def digest(path):
    h=hashlib.sha256()
    with open(path,"rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def load_raster(path,grid):
    with rasterio.open(path) as ds:
        expected=(grid.cell,0,grid.west,0,-grid.cell,grid.north)
        if ds.crs is None or horizontal_crs(ds.crs).to_epsg()!=25832 or ds.count!=1 or (ds.height,ds.width)!=grid.shape or tuple(ds.transform)[:6]!=expected:
            raise ValueError("raster not exactly aligned EPSG:25832: "+str(path))
        a=ds.read(1,masked=True).astype(np.float64).filled(np.nan)
        if not np.isfinite(a).any(): raise NoTileCoverage("empty raster "+str(path))
        return a

def compile_candidate(manifest, root, *, grid_output=None):
    if manifest.get("horizontal_crs")!="EPSG:25832" or manifest.get("vertical_datum")!="NN2000":
        raise ValueError("explicit EPSG:25832 / NN2000 required")
    grid=Grid(**manifest["grid"])
    if grid.width*grid.height>4_000_000: raise ValueError("tile exceeds 4 million cells; partition before compile")
    density=manifest.get("nominal_point_densities_m2",{})
    resolution=resolution_plan(density) if density else {}
    if resolution:
        resolution["actual_grid_cell_m"]=grid.cell
        resolution["coarser_than_suggested"]=grid.cell>resolution["suggested_grid_cell_m"]+1e-9
    high_detail=manifest.get("preserve_sparse_returns") is True or grid.cell<=.25
    min_count=1 if high_detail else 2
    allowed={"dtm","dom","lidar","photogeometry","footprints","orthophoto","landcover","objects","object_clearance"}
    sources=manifest["sources"]
    import re
    extra_roles={}
    for name in sorted(set(sources)-allowed):
        match=re.fullmatch(r"roof_(lidar|dom|dtm)_[a-z0-9_]{1,32}",name)
        if manifest.get("multisource_roof_previews") is not True or match is None:raise ValueError("invalid source set: "+name)
        extra_roles[name]=match.group(1)
    if len(extra_roles)>6 or "footprints" not in sources:raise ValueError("invalid supplemental source budget or missing footprints")
    temporal_enabled=manifest.get("temporal_fusion") is True
    epochs=acquisition_epochs(sources)
    paths={}; provenance={}
    for name,source in sorted(sources.items()):
        if source.get("horizontal_crs") not in (("EPSG:25832",) if name in ("footprints","landcover","objects","object_clearance") else ("EPSG:25832","EPSG:25833")) or (name not in ("footprints","orthophoto","landcover","objects","object_clearance") and source.get("vertical_datum")!="NN2000"):
            raise ValueError("source datum/CRS missing or mismatched: "+name)
        if not all(isinstance(source.get(k),str) and source[k].strip() for k in ("dataset","snapshot","license","attribution","sha256")):
            raise ValueError("source provenance incomplete: "+name)
        path=(root/source["path"]).resolve()
        # A checkout with Git LFS pointers is not an actual survey file.
        with path.open("rb") as stream:
            if stream.read(43).startswith(b"version https://git-lfs.github.com/spec/v1"):
                raise ValueError("unmaterialized Git LFS source: "+name+"; fetch actual object before compiling")
        actual=digest(path)
        if actual!=source["sha256"]: raise ValueError("source digest mismatch: "+name)
        paths[name]=path
        provenance[name]={k:source[k] for k in ("dataset","snapshot","license","attribution","sha256","horizontal_crs")}
        if name in epochs: provenance[name]["acquisition"]=epochs[name]
        if name not in ("footprints","orthophoto","landcover","objects","object_clearance"): provenance[name]["vertical_datum"]=source["vertical_datum"]
        if name=="orthophoto":
            with rasterio.open(path) as ds: _,bands=validate_rgb(ds,source)
            provenance[name].update(image_geometry=source["image_geometry"],color_encoding=source["color_encoding"],rgb_bands=bands)
    def raster(name):
        if sources[name].get('alignment'):
            a,report=align_raster(paths[name],grid,sources[name])
        else:
            with rasterio.open(paths[name]) as ds: check_crs(ds.crs,sources[name])
            a=load_raster(paths[name],grid)
            report={'horizontal_transform':'identity','resampling':'none','native_pixel_size_m':[grid.cell,grid.cell]}
        declared=sources[name].get("native_resolution")
        if declared is not None:
            if not isinstance(declared,dict) or set(declared)!={"pixel_size_m","evidence"} or not isinstance(declared["evidence"],str) or not declared["evidence"].strip():
                raise ValueError("invalid native resolution provenance: "+name)
            size=np.asarray(declared["pixel_size_m"],float)
            if size.shape!=(2,) or not np.isfinite(size).all() or np.any(size<=0):
                raise ValueError("invalid native resolution: "+name)
            loaded=np.asarray(report["native_pixel_size_m"],float)
            report["input_pixel_size_m"]=loaded.tolist()
            report["declared_original_pixel_size_m"]=size.tolist()
            report["native_resolution_evidence"]=declared["evidence"]
            report["native_pixel_size_m"]=np.maximum(loaded,size).tolist()
            report["upsampled"]=bool(grid.cell<max(report["native_pixel_size_m"])-1e-9)
        provenance[name]['normalization']=report
        return a
    terrain={}; surface={}; roof_sources={}
    if "dtm" in paths: terrain["dtm"]=raster("dtm")
    if "dom" in paths:
        surface["dom"]=raster("dom")
        roof_sources["dom"]=surface["dom"]
    xyz=cls=None
    if "lidar" in paths:
        if paths["lidar"].suffix.lower() in (".las",".laz"):
            xyz,cls,report=read_las_tile(paths["lidar"],grid,sources["lidar"])
            provenance["lidar"]["normalization"]=report
            layers=lidar_layers(grid,xyz,cls,min_count=min_count)
        elif paths["lidar"].suffix.lower()==".npz" and sources["lidar"]["horizontal_crs"]=="EPSG:25832":
            with np.load(paths["lidar"],allow_pickle=False) as data:
                xyz,cls=data["xyz"],data["classification"]
                if len(xyz)>8_000_000: raise ValueError("NPZ point budget exceeded")
                layers=lidar_layers(grid,xyz,cls,min_count=min_count)
        else: raise ValueError("unsupported point source format/CRS")
        terrain["lidar"]=layers["ground"]; surface["lidar"]=layers["surface"]; roof_sources["lidar"]=layers["roof"]
    else: layers={}
    raw_roof={};raw_grids={}
    if xyz is not None:
        if high_detail:
            raw_roof["lidar"]=RoofPointIndex(xyz[cls==6])
        for key in ("ground","roof","vegetation","surface"):
            raw_grids["lidar_"+key+"_return_count"]=layers[key+"_count"]
    mesh_grids={}; facade_index=None;point_facade_index=None;native_photo_index=None
    if "photogeometry" in paths:
        try:
            if paths["photogeometry"].suffix.lower()==".npz":
                a,spread,count,report=read_mesh(paths["photogeometry"],grid,sources["photogeometry"])
                if not np.isfinite(a).any(): raise NoTileCoverage("photogeometry mesh has no covered cells")
                surface["photogeometry"]=a
                mesh_grids={"photogeometry_vertical_spread":spread,"photogeometry_triangle_count":count}
                provenance["photogeometry"]["normalization"]=report
                if manifest.get("measure_facades") is True or manifest.get("retain_facade_patches") is True or manifest.get("measure_completed_facades") is True:
                    vertices,triangles=mesh_arrays(paths["photogeometry"],sources["photogeometry"])
                    rgb=None
                    if sources["photogeometry"].get("vertex_color_encoding")=="sRGB":
                        with np.load(paths["photogeometry"],allow_pickle=False) as data:
                            rgb=data["vertex_rgb"]
                    facade_index=FacadeIndex(vertices,triangles,vertex_rgb=rgb)
                    provenance["photogeometry"]["facade_vertical_triangles"]=facade_index.selected_count
                    if rgb is not None: provenance["photogeometry"]["vertex_color_encoding"]="sRGB"
            elif paths["photogeometry"].suffix.lower() in (".las",".laz"):
                photo_xyz,photo_cls,report=read_las_tile(paths["photogeometry"],grid,sources["photogeometry"])
                valid_photo=~np.isin(photo_cls,[7,18])
                photo_xyz,photo_cls=photo_xyz[valid_photo],photo_cls[valid_photo]
                if manifest.get("native_photo_roof_previews") is True or manifest.get("diagnose_roof_boundaries") is True:
                    native_photo_index=RoofPointIndex(photo_xyz[np.isin(photo_cls,[0,1,6])])
                if manifest.get("measure_facades") is True or manifest.get("retain_facade_patches") is True or manifest.get("measure_completed_facades") is True:
                    point_facade_index=PointFacadeIndex(photo_xyz[np.isin(photo_cls,[0,1,6])])
                surface["photogeometry"],photo_count=grid_points(grid,photo_xyz,quantile=.9,min_count=1)
                if not np.isfinite(surface["photogeometry"]).any(): raise NoTileCoverage("no valid photogeometry returns")
                raw_grids["photogeometry_return_count"]=photo_count
                report["surface_policy"]="p90 per occupied cell; generic photo points"
                provenance["photogeometry"]["normalization"]=report
            else:
                surface["photogeometry"]=raster("photogeometry")
            roof_sources["photogeometry"]=surface["photogeometry"]
            provenance["photogeometry"]["tile_coverage"]="available"
        except NoTileCoverage as error:
            if sources["photogeometry"].get("allow_empty_tile") is not True:raise
            surface.pop("photogeometry",None);roof_sources.pop("photogeometry",None)
            facade_index=point_facade_index=None
            provenance["photogeometry"].update(tile_coverage="none",coverage_reason=str(error))
    # Supplemental campaigns are diagnostic roof contributors only.
    # Keep their survey identity, classes and lineage independent.
    supplemental_roofs={};supplemental_surface={};supplemental_ground={};supplemental_indices={}
    donor_roles={name:role for name,role in extra_roles.items() if role!="dtm"}
    supplemental_points=0
    conflict_preview_enabled=manifest.get("raw_supported_ground_preview") is True
    if conflict_preview_enabled and manifest.get("multisource_ground_fusion") is not True:
        raise ValueError("raw supported ground preview requires multisource ground fusion")
    raw_ground_campaigns={}
    seen_ground_hashes=set()
    def register_ground_campaign(name,points):
        ident=sources[name].get("ground_campaign")
        if not isinstance(ident,str) or not ident.strip():
            raise ValueError("raw supported ground preview requires explicit ground_campaign: "+name)
        if ident in raw_ground_campaigns or provenance[name]["sha256"] in seen_ground_hashes:
            raise ValueError("duplicate ground campaign or source bytes: "+name)
        raw_ground_campaigns[ident]=points
        provenance[name]["ground_campaign"]=ident
        seen_ground_hashes.add(provenance[name]["sha256"])
    if conflict_preview_enabled and xyz is not None:
        register_ground_campaign("lidar",xyz[cls==2])
    for name,role in extra_roles.items():
        try:
            if role=="lidar":
                if paths[name].suffix.lower() in (".las",".laz"):
                    p,k,ingest=read_las_tile(paths[name],grid,sources[name])
                    provenance[name]["normalization"]=ingest
                elif paths[name].suffix.lower()==".npz" and sources[name]["horizontal_crs"]=="EPSG:25832":
                    with np.load(paths[name],allow_pickle=False) as data:p,k=data["xyz"],data["classification"]
                    if p.ndim!=2 or p.shape[1]!=3 or k.shape!=(len(p),) or len(p)>8_000_000:raise ValueError("invalid supplemental NPZ shape/budget")
                    keep=np.isfinite(p).all(axis=1)&(p[:,0]>=grid.west)&(p[:,0]<grid.west+grid.width*grid.cell)&(p[:,1]<=grid.north)&(p[:,1]>grid.north-grid.height*grid.cell)
                    provenance[name]["normalization"]={"tile_points":int(keep.sum()),"raw_points_scanned":len(p),"horizontal_transform":"identity","vertical_transform":"none-NN2000-declared"}
                    p,k=p[keep],k[keep]
                    if not len(p):raise NoTileCoverage("no valid LiDAR points in tile")
                else:raise ValueError("unsupported supplemental point format/CRS")
                supplemental_points+=len(p)
                if supplemental_points>8_000_000:raise ValueError("supplemental point budget exceeded: partition tile")
                lay=lidar_layers(grid,p,k,min_count=min_count)
                supplemental_roofs[name]=lay["roof"];supplemental_surface[name]=lay["surface"]
                supplemental_ground[name]=lay["ground"]
                if conflict_preview_enabled:
                    register_ground_campaign(name,p[k==2])
                supplemental_indices[name]=RoofPointIndex(p[np.isin(k,[0,1])])
                provenance[name]["class_counts"]={str(int(v)):int(c) for v,c in zip(*np.unique(k,return_counts=True))}
                provenance[name]["tile_valid_surface_cells"]=int(np.isfinite(lay["surface"]).sum())
                for layer in ("ground","roof","surface"):raw_grids[name+"_"+layer+"_return_count"]=lay[layer+"_count"]
            else:
                a=raster(name)
                provenance[name]["tile_valid_cells"]=int(np.isfinite(a).sum())
                if role=="dtm":supplemental_ground[name]=a
                else:supplemental_roofs[name]=a;supplemental_surface[name]=a
            provenance[name]["supplemental_coverage"]="available"
        except NoTileCoverage as error:
            # Coverage gaps are not contract, CRS or checksum errors.
            provenance[name]["supplemental_coverage"]="none"
            provenance[name]["coverage_reason"]=str(error)
    fusion_surfaces={**roof_sources,**supplemental_roofs}
    if not terrain or not surface: raise ValueError("ground and surface evidence required")
    # These are conservative experiment settings, not a source-approval policy.
    ground=fuse_candidates(grid,terrain,tolerance_m=.35,priority=[k for k in ("lidar","dtm") if k in terrain])
    ground_report={"enabled":False};primary_ground=None
    if manifest.get("multisource_ground_fusion") is True:
        ground_roles={name:("lidar" if name=="lidar" else "dtm") for name in terrain}
        ground_roles.update({name:extra_roles[name] for name in supplemental_ground})
        ground_scales={}
        for name,role in ground_roles.items():
            native=provenance[name].get("normalization",{}).get("native_pixel_size_m",[])
            nominal=density.get(name)
            ground_scales[name]=max([grid.cell,*native,1.2/np.sqrt(float(nominal)) if nominal and role=="lidar" else (.5 if role=="lidar" else grid.cell)])
        ground,primary_ground,ground_report=ground_fusion(grid,terrain,supplemental_ground,ground_scales,ground_roles)
        ground_report["enabled"]=True
    if conflict_preview_enabled:
        raster_candidates={n:a for n,a in {**terrain,**supplemental_ground}.items() if n=="dtm" or extra_roles.get(n)=="dtm"}
        preview_z,preview_codes,preview_reasons,preview_report=conflict_ground_preview(grid,ground,raster_candidates,raw_ground_campaigns)
        ground_report["raw_supported_preview"]=preview_report
    top=fuse_candidates(grid,surface,tolerance_m=.8,priority=[k for k in ("photogeometry","lidar","dom") if k in surface])
    # Keep observed ground immutable. Local interpolation is opt-in and
    # appears only in the experimental presentation ground.
    observed_ground=ground["height"]
    ground_residual=np.full(grid.shape,np.nan)
    inferred_mask=np.zeros(grid.shape,bool)
    if manifest.get("infer_local_ground") is True:
        inferred,ground_residual=infer_local_ground(grid,observed_ground,ground["conflict"])
        inferred_mask=np.isfinite(inferred)
        ground["height"]=np.where(inferred_mask,inferred,observed_ground)
    nhm,negative=relative_height(ground["height"],top["height"])
    features=json.loads(paths["footprints"].read_text(encoding="utf-8"))
    if features.get("type")!="FeatureCollection": raise ValueError("GeoJSON FeatureCollection required")
    photo_support=max([grid.cell,*provenance.get("photogeometry",{}).get("normalization",{}).get("native_pixel_size_m",[])])
    if density.get("photogeometry"):photo_support=max(photo_support,1.2/np.sqrt(float(density["photogeometry"])))
    multisource_enabled=manifest.get("multisource_roof_previews") is True
    source_scales={}
    for name in fusion_surfaces:
        native=provenance[name].get("normalization",{}).get("native_pixel_size_m",[])
        nominal=density.get(name)
        source_scales[name]=max([grid.cell,*native,1.2/np.sqrt(float(nominal)) if nominal else (.5 if name=="lidar" or donor_roles.get(name)=="lidar" else grid.cell)])
    unclassified_roof_index=RoofPointIndex(xyz[np.isin(cls,[0,1])]) if multisource_enabled and xyz is not None else None
    fused_roof_source=np.zeros(grid.shape,np.uint8) if multisource_enabled else None
    fused_roof_height=np.full(grid.shape,np.nan) if multisource_enabled else None
    fused_roof_overlap=np.zeros(grid.shape,bool) if multisource_enabled else None
    control_support=max(1.,photo_support)
    temporal_control=control_alignment(grid,surface.get("photogeometry"),terrain.get("lidar"),features,support_m=control_support) if temporal_enabled else {"status":"disabled"}
    spatial_enabled=temporal_enabled and manifest.get("spatial_temporal_control",True) is True
    spatial_control=SpatialGroundControl(grid,surface.get("photogeometry"),terrain.get("lidar"),features,lidar_surface=surface.get("lidar"),support_m=control_support) if spatial_enabled else None
    raw_surface_conflict=top["conflict"].copy() if temporal_enabled else None
    temporal_surface_mask=np.zeros(grid.shape,bool) if temporal_enabled else None
    def ground_at(x,y):
        col=int(np.floor((x-grid.west)/grid.cell)); row=int(np.floor((grid.north-y)/grid.cell))
        if 0<=row<grid.height and 0<=col<grid.width: return ground['height'][row,col]
        return None
    boundary_context=None
    if manifest.get("diagnose_roof_boundaries") is True and native_photo_index is not None:
        from .reconstruction_roof_boundary import RoofBoundaryContext
        boundary_context=RoofBoundaryContext(features["features"])
    buildings=[]; seen=set();landmarks=set()
    for feature in features["features"]:
        ident=str(feature.get("id") or feature.get("properties",{}).get("source_id") or "")
        if not ident or ident in seen: raise ValueError("unique footprint ID required")
        seen.add(ident)
        if feature.get("properties",{}).get("landmark") is True: landmarks.add(ident)
        geom=shape(feature["geometry"])
        if not isinstance(geom,Polygon) or not geom.is_valid or geom.is_empty:
            buildings.append({"source_id":ident,"status":"unsupported-footprint"});continue
        west,south,east,north=geom.bounds
        c0=max(0,int(np.floor((west-grid.west)/grid.cell)));c1=min(grid.width,int(np.ceil((east-grid.west)/grid.cell)))
        r0=max(0,int(np.floor((grid.north-north)/grid.cell)));r1=min(grid.height,int(np.ceil((grid.north-south)/grid.cell)))
        if c1<=c0 or r1<=r0:
            buildings.append({"source_id":ident,"status":"outside-tile"});continue
        # Do not fit clipped footprints as complete buildings.
        if west<grid.west or east>grid.west+grid.width*grid.cell or north>grid.north or south<grid.north-grid.height*grid.cell:
            buildings.append({"source_id":ident,"status":"partial-footprint"});continue
        row,col=np.mgrid[r0:r1,c0:c1]
        x=grid.west+(col+.5)*grid.cell; y=grid.north-(row+.5)*grid.cell
        from shapely import contains_xy
        inside=contains_xy(geom,x,y)
        # Independently fit each source. A high-quality fit cannot erase a
        # disagreement between sensors; retain source-level evidence.
        fits={}
        for name,a in roof_sources.items():
            z=a[r0:r1,c0:c1]; g=ground["height"][r0:r1,c0:c1]
            valid=inside&np.isfinite(z)&np.isfinite(g)&(z-g>1.8)&(z-g<100)
            samples=np.column_stack((x[valid],y[valid],z[valid]))
            support_cell=grid.cell
            native=provenance[name].get("normalization",{}).get("native_pixel_size_m",[])
            if native: support_cell=max(support_cell,*native)
            nominal=density.get(name)
            if name in raw_roof:
                samples=raw_roof[name].query(geom,grid,ground["height"])
                support_cell=max(support_cell,1.2/np.sqrt(float(nominal))) if nominal else max(.5,support_cell)
            elif nominal:
                support_cell=max(support_cell,1.2/np.sqrt(float(nominal)))
            fits[name]=fit_roof(samples,geom,cell=support_cell)
            fits[name]["support_cell_m"]=float(support_cell)
            fits[name]["sample_basis"]="raw-classified-xyz" if name in raw_roof else "surface-cell-estimates"
        # Reject strong cell-level disagreement even when the other source
        # cannot fit a roof model. This is not a calibrated accuracy threshold.
        conflicts=[]
        names=sorted(roof_sources)
        for i,first in enumerate(names):
            for second in names[i+1:]:
                a=roof_sources[first][r0:r1,c0:c1]; b=roof_sources[second][r0:r1,c0:c1]
                overlap=inside&np.isfinite(a)&np.isfinite(b)
                if overlap.sum()>=20:
                    fraction=float(np.mean(np.abs(a[overlap]-b[overlap])>.8))
                    if fraction>.25: conflicts.append({'sources':[first,second],'fraction_over_0_8m':fraction})
        good=[(name,m) for name,m in fits.items() if m["status"]=="inferred"]
        record={"source_id":ident,"fits":fits,"status":"unresolved"}
        if conflicts:
            record.update(status='source-conflict',cell_disagreements=conflicts)
        elif good:
            good.sort(key=lambda item:(item[1]["selection_rmse_m"],item[0]))
            name,model=good[0]
            from .reconstruction_roof import height_at
            sample_x=x[inside]; sample_y=y[inside]
            disagreements=[float(np.sqrt(np.mean([(height_at(model,a,b)-height_at(m,a,b))**2 for a,b in zip(sample_x,sample_y)]))) for _,m in good[1:]]
            if any(d>.55 for d in disagreements):
                record.update(status="source-conflict",model_disagreement_rmse_m=disagreements)
            else:
                record.update(status="inferred",selected_source=name,model=model,model_disagreement_rmse_m=disagreements,
                              roof_triangles=roof_facets(model,geom))
                record['shell']=closed_building_shell(record['roof_triangles'],ground_at)
                if point_facade_index is not None and (manifest.get("measure_facades") is True or manifest.get("retain_facade_patches") is True):
                    record['point_facade_support']=point_facade_index.measure(geom,ground_at,lambda x,y:height_at(model,x,y))
                if facade_index is not None and (manifest.get("measure_facades") is True or manifest.get("retain_facade_patches") is True):
                    record['facade_support']=facade_index.measure(geom,ground_at,lambda x,y:height_at(model,x,y),retain_patches=manifest.get('retain_facade_patches') is True)
        if temporal_enabled:
            local_control=spatial_control.at(geom.centroid.x,geom.centroid.y) if spatial_control is not None else temporal_control
            decision=roof_epoch_decision(epochs,local_control,inside,
                {k:v[r0:r1,c0:c1] for k,v in surface.items()},ground["height"][r0:r1,c0:c1],fits,
                model_conflicts=record.get("model_disagreement_rmse_m",[]) if record["status"]=="source-conflict" else [],grid_cell=grid.cell,support_cell=photo_support)
            decision["ground_control"]=local_control
            record["temporal_selection"]=decision
            if decision["status"] in ("prefer-newer-photo","withhold-historical-roof"):
                record["pre_temporal_status"]=record["status"]
                for key in ("selected_source","model","roof_triangles","shell","facade_support","point_facade_support"):
                    record.pop(key,None)
                photo=surface["photogeometry"][r0:r1,c0:c1]
                local_ground=ground["height"][r0:r1,c0:c1]
                if decision["status"]=="prefer-newer-photo":
                    model=fits["photogeometry"]
                    record.update(status="inferred",selected_source="photogeometry",model=model,roof_triangles=roof_facets(model,geom))
                    record["shell"]=closed_building_shell(record["roof_triangles"],ground_at)
                    from .reconstruction_roof import height_at
                    if point_facade_index is not None and (manifest.get("measure_facades") is True or manifest.get("retain_facade_patches") is True):
                        record["point_facade_support"]=point_facade_index.measure(geom,ground_at,lambda x,y:height_at(model,x,y))
                    if facade_index is not None and (manifest.get("measure_facades") is True or manifest.get("retain_facade_patches") is True):
                        record["facade_support"]=facade_index.measure(geom,ground_at,lambda x,y:height_at(model,x,y),retain_patches=manifest.get("retain_facade_patches") is True)
                    eligible=inside&np.isfinite(photo)&np.isfinite(local_ground)&(photo-local_ground>1.8)&(photo-local_ground<100)
                else:
                    record["status"]="historical-roof-withheld"
                    eligible=inside&np.isfinite(photo)&np.isfinite(local_ground)&(np.abs(photo-local_ground)<=.35)
                # Keep original conflict/spread/count rasters. The explicit
                # temporal candidate may resolve only supported photo cells.
                eligible &= top["conflict"][r0:r1,c0:c1]
                top["height"][r0:r1,c0:c1][eligible]=photo[eligible]
                top["source"][r0:r1,c0:c1][eligible]=top["priority"].index("photogeometry")+1
                temporal_surface_mask[r0:r1,c0:c1] |= eligible
        if manifest.get("retain_roof_detail") is True and "photogeometry" in roof_sources:
            record["observed_roof_detail"]=roof_detail(grid,geom,roof_sources["photogeometry"],ground["height"],record.get("model"))
            record["observed_roof_detail"]["source_normalization"]=provenance["photogeometry"].get("normalization",{})
        if manifest.get("complete_building_previews") is True and record["status"]!="historical-roof-withheld" and record.get("shell",{}).get("status")!="candidate" and "photogeometry" in roof_sources:
            completion=complete_from_surface(grid,geom,roof_sources["photogeometry"],ground["height"],
                adaptive_foundation=manifest.get("adaptive_building_foundations") is True,
                adaptive_roof_edges=manifest.get("adaptive_roof_edges") is True)
            if completion["status"]!="preview-candidate" and manifest.get("segmented_roof_previews",manifest.get("adaptive_roof_edges") is True) is True:
                alternate=segmented_roof_preview(grid,geom,roof_sources["photogeometry"],ground["height"],support_cell=photo_support)
                alternate["method"]="continuous-piecewise-planar"
                if alternate["status"]=="preview-candidate":
                    alternate["prior_completion_failure"]=completion
                    completion=alternate
                else:
                    completion["segmented_roof_attempt"]=alternate
            if completion["status"]!="preview-candidate" and manifest.get("native_roof_tin_previews") is True:
                alternate=complete_from_surface(grid,geom,roof_sources["photogeometry"],ground["height"],
                    adaptive_foundation=manifest.get("adaptive_building_foundations") is True,
                    adaptive_roof_edges=manifest.get("adaptive_roof_edges") is True,native_support_cell=photo_support)
                alternate["method"]="native-support-validated-roof-tin"
                if alternate["status"]=="preview-candidate":
                    alternate["prior_completion_failure"]=completion
                    completion=alternate
                else:completion["native_roof_tin_attempt"]=alternate
            completion.update(source="photogeometry",original_status=record["status"],
                              source_normalization=provenance["photogeometry"].get("normalization",{}))
            record["preview_completion"]=completion
        if multisource_enabled:
            # Independent source evidence counts, even for rejected models.
            local_ground=ground["height"][r0:r1,c0:c1]
            evidence={}
            for name,z in {**surface,**supplemental_surface}.items():
                a=z[r0:r1,c0:c1];valid=inside&np.isfinite(a)&np.isfinite(local_ground)
                elevated=valid&(a-local_ground>1.8)&(a-local_ground<100)
                evidence[name]={"observed_cells":int((inside&np.isfinite(a)).sum()),
                    "paired_ground_cells":int(valid.sum()),"elevated_cells":int(elevated.sum()),
                    "height_p95_m":float(np.quantile((a-local_ground)[elevated],.95)) if elevated.any() else None}
            record["roof_source_evidence"]=evidence
            if record["status"]!="historical-roof-withheld" and "photogeometry" in roof_sources:
                lg,mixed,base,code,qa,sl=fuse_roof_evidence(grid,geom,ground["height"],fusion_surfaces,source_scales,epochs,raw_index=unclassified_roof_index,extra_roles=donor_roles,extra_raw_indices=supplemental_indices)
                qa["used_in_preview"]=False
                record["multisource_roof_evidence"]=qa
                # Do not supersede an already accepted shell. Diagnostic
                # fused cells are separate from canonical surface candidates.
                if mixed is not None:
                    used=code>0
                    overlap=used&(fused_roof_source[sl]>0)
                    fused_roof_overlap[sl]|=overlap
                    take=used&~fused_roof_overlap[sl]
                    fused_roof_source[sl][take]=code[take]
                    fused_roof_height[sl][take]=mixed[take]
                    fused_roof_source[sl][fused_roof_overlap[sl]]=0
                    fused_roof_height[sl][fused_roof_overlap[sl]]=np.nan
                old_preview=record.get("preview_completion",{})
                if (manifest.get("complete_building_previews") is True and mixed is not None and qa.get("admitted_donor_cells",0)>0
                    and record.get("shell",{}).get("status")!="candidate" and old_preview.get("status")!="preview-candidate"):
                    # The coarsest contributing source governs support.
                    scale=max(source_scales[name] for name in fusion_surfaces if name=="photogeometry" or qa["donors"].get(name,{}).get("admitted_cells",0)>0)
                    candidate=segmented_roof_preview(lg,geom,mixed,base,support_cell=scale)
                    candidate.update(method="compatible-multisource-piecewise-planar",source="multisource-roof-hypothesis",
                        original_status=record["status"],source_contributions=qa,prior_completion_failure=old_preview)
                    if candidate["status"]=="preview-candidate":
                        candidate["source_residual_audit"]=audit_fused_roof(lg,mixed,code,candidate)
                        if candidate["source_residual_audit"]["status"]!="consistent":
                            candidate.update(status="unresolved",reason="per-source-residual-failed")
                            candidate.pop("shell",None)
                    if candidate["status"]=="preview-candidate":
                        qa["used_in_preview"]=True
                        record["preview_completion"]=candidate
                    else:record["multisource_roof_attempt"]=candidate
        if (multisource_enabled and manifest.get("historical_roof_previews") is True
                and manifest.get("complete_building_previews") is True
                and record["status"]!="historical-roof-withheld"
                and record.get("shell",{}).get("status")!="candidate"
                and record.get("preview_completion",{}).get("status")!="preview-candidate"):
            indices=dict(supplemental_indices)
            if unclassified_roof_index is not None:indices["lidar"]=unclassified_roof_index
            historical=roof_without_photo(grid,geom,ground["height"],fusion_surfaces,source_scales,epochs,
                generic_surfaces={**surface,**supplemental_surface},raw_indices=indices)
            if historical["status"]=="preview-candidate":
                historical["original_status"]=record["status"]
                record["preview_completion"]=historical
            else:record["historical_roof_attempt"]=historical
        if (manifest.get("structural_roof_previews") is True
                and manifest.get("complete_building_previews") is True
                and record["status"]!="historical-roof-withheld"
                and record.get("shell",{}).get("status")!="candidate"
                and record.get("preview_completion",{}).get("status")!="preview-candidate"
                and "photogeometry" in roof_sources):
            from .reconstruction_structural_roof import structural_roof_preview
            alternative=structural_roof_preview(x,y,inside,
                roof_sources["photogeometry"][r0:r1,c0:c1],
                ground["height"][r0:r1,c0:c1],geom,fits["photogeometry"],
                support_cell=photo_support,ground_at=ground_at)
            if alternative["status"]=="preview-candidate":
                alternative.update(original_status=record["status"],
                    source_normalization=provenance["photogeometry"].get("normalization",{}),
                    prior_completion_failure=record.get("preview_completion",{}))
                record["preview_completion"]=alternative
            else:
                record["structural_roof_attempt"]=alternative
        if (manifest.get("native_photo_roof_previews") is True
                and manifest.get("complete_building_previews") is True
                and native_photo_index is not None and "photogeometry" in roof_sources
                and record["status"]!="historical-roof-withheld"
                and record.get("shell",{}).get("status")!="candidate"
                and record.get("preview_completion",{}).get("status")!="preview-candidate"):
            from .reconstruction_structural_roof import native_photo_roof_preview
            raw=native_photo_index.query(geom,grid,ground["height"])
            alternative=native_photo_roof_preview(x,y,inside,
                roof_sources["photogeometry"][r0:r1,c0:c1],
                ground["height"][r0:r1,c0:c1],geom,raw,
                support_cell=photo_support,ground_at=ground_at)
            if alternative["status"]=="preview-candidate":
                alternative.update(original_status=record["status"],
                    source_normalization=provenance["photogeometry"].get("normalization",{}),
                    prior_completion_failure=record.get("preview_completion",{}))
                record["preview_completion"]=alternative
            else:
                record["native_photo_roof_attempt"]=alternative
        if "orthophoto" in paths:
            with rasterio.open(paths["orthophoto"]) as ds:
                record["roof_image_colour"]=sample_roof_colour(ds,sources["orthophoto"],geom)
        if boundary_context is not None and "photogeometry" in roof_sources:
            from .reconstruction_roof_boundary import boundary_diagnostic
            record["roof_boundary_diagnostic"]=boundary_diagnostic(native_photo_index,grid,ground["height"],geom,
                support_cell=photo_support,neighbours=boundary_context.neighbours(geom.buffer(1.),ident),
                existing_model=fits.get("photogeometry"),compare_fit=(record["status"]!="historical-roof-withheld" and record.get("shell",{}).get("status")!="candidate" and record.get("preview_completion",{}).get("status")!="preview-candidate"),include_expanded_model=manifest.get("roof_construction_previews") is True)
            if manifest.get("roof_construction_previews") is True and record["status"]!="historical-roof-withheld":
                from .reconstruction_roof_construction import recover_boundary_roof,roof_edge_strips
                diagnostic=record["roof_boundary_diagnostic"]
                if record.get("shell",{}).get("status")!="candidate" and record.get("preview_completion",{}).get("status")!="preview-candidate":
                    attempt=recover_boundary_roof(diagnostic,native_photo_index,grid,ground["height"],geom,x,y,inside,
                        roof_sources["photogeometry"][r0:r1,c0:c1],ground["height"][r0:r1,c0:c1],support_cell=photo_support,ground_at=ground_at)
                    if attempt["status"]=="preview-candidate":
                        attempt.update(original_status=record["status"],source_normalization=provenance["photogeometry"].get("normalization",{}),prior_completion_failure=record.get("preview_completion",{}))
                        record["preview_completion"]=attempt
                    else:record["boundary_roof_attempt"]=attempt
                diagnostic.pop("expanded_model",None)
                shell=record.get("shell",{});selected=record.get("selected_source")
                if record.get("status")!="inferred" or shell.get("status")!="candidate":
                    completion=record.get("preview_completion",{});shell=completion.get("shell",{});selected=completion.get("source")
                if shell.get("status")=="candidate" and selected=="photogeometry" and diagnostic.get("status")=="diagnostic-only":
                    raw=native_photo_index.query(geom.buffer(1.),grid,ground["height"])
                    record["roof_construction"]=roof_edge_strips(shell,geom,raw,support_cell=photo_support,neighbours=boundary_context.neighbours(geom.buffer(1.),ident))
        if (manifest.get("roof_upstand_previews") is True and native_photo_index is not None
                and "photogeometry" in roof_sources and record["status"]!="historical-roof-withheld"):
            from .reconstruction_roof_upstands import compact_upstand_preview,existing_shell_upstands
            raw=native_photo_index.query(geom,grid,ground["height"])
            shell=record.get("shell",{});selected=record.get("selected_source")
            if record.get("status")!="inferred" or shell.get("status")!="candidate":
                completion=record.get("preview_completion",{});shell=completion.get("shell",{});selected=completion.get("source")
            if shell.get("status")=="candidate":
                if selected=="photogeometry":
                    record["roof_upstands"]=existing_shell_upstands(shell,geom,raw,support_cell=photo_support)
                    if manifest.get("oriented_roof_upstands") is True and record["roof_upstands"]["status"]!="candidate":
                        oriented=existing_shell_upstands(shell,geom,raw,support_cell=photo_support,oriented=True)
                        if oriented["status"]=="candidate":record["roof_upstands"]=oriented
                        else:record["oriented_upstand_attempt"]=oriented
                    if manifest.get("piecewise_roof_upstands") is True and record["roof_upstands"]["status"]!="candidate":
                        for rotated,prior in ((False,record["roof_upstands"]),(True,record.get("oriented_upstand_attempt",{}))):
                            if prior.get("reason")!="detail-base-not-planar-or-supported":continue
                            attached=existing_shell_upstands(shell,geom,raw,support_cell=photo_support,oriented=rotated,piecewise=True)
                            if attached["status"]=="candidate":
                                record["roof_upstands"]=attached;break
                            record["piecewise_upstand_attempt"]=attached
            else:
                attempt=compact_upstand_preview(x,y,inside,roof_sources["photogeometry"][r0:r1,c0:c1],
                    ground["height"][r0:r1,c0:c1],geom,raw,support_cell=photo_support,ground_at=ground_at)
                if manifest.get("oriented_roof_upstands") is True and attempt["status"]!="preview-candidate":
                    oriented=compact_upstand_preview(x,y,inside,roof_sources["photogeometry"][r0:r1,c0:c1],
                        ground["height"][r0:r1,c0:c1],geom,raw,support_cell=photo_support,ground_at=ground_at,oriented=True)
                    if oriented["status"]=="preview-candidate":attempt=oriented
                    else:record["oriented_upstand_attempt"]=oriented
                if manifest.get("piecewise_roof_upstands") is True and attempt["status"]!="preview-candidate":
                    for rotated,prior in ((False,attempt),(True,record.get("oriented_upstand_attempt",{}))):
                        if prior.get("reason")!="detail-base-not-planar-or-supported":continue
                        attached=compact_upstand_preview(x,y,inside,roof_sources["photogeometry"][r0:r1,c0:c1],
                            ground["height"][r0:r1,c0:c1],geom,raw,support_cell=photo_support,ground_at=ground_at,oriented=rotated,piecewise=True)
                        if attached["status"]=="preview-candidate":
                            attempt=attached;break
                        record["piecewise_upstand_attempt"]=attached
                if attempt["status"]=="preview-candidate":
                    record["roof_upstands"]=attempt.pop("details")
                    attempt.update(original_status=record["status"],source_normalization=provenance["photogeometry"].get("normalization",{}),prior_completion_failure=record.get("preview_completion",{}))
                    record["preview_completion"]=attempt
                    if boundary_context is not None and record.get("roof_boundary_diagnostic",{}).get("status")=="diagnostic-only":
                        from .reconstruction_roof_construction import roof_edge_strips
                        record["roof_construction"]=roof_edge_strips(attempt["shell"],geom,native_photo_index.query(geom.buffer(1.),grid,ground["height"]),support_cell=photo_support,neighbours=boundary_context.neighbours(geom.buffer(1.),ident))
                else:record["roof_upstand_attempt"]=attempt
        # K: only unresolved objects after A-J. Select one independent
        # secondary DOM proposal by source contract, never by photo error.
        if (manifest.get("secondary_dom_roof_previews") is True and multisource_enabled
                and manifest.get("complete_building_previews") is True
                and native_photo_index is not None and "photogeometry" in roof_sources
                and record["status"]!="historical-roof-withheld"
                and record.get("shell",{}).get("status")!="candidate"
                and record.get("preview_completion",{}).get("status")!="preview-candidate"):
            from .reconstruction_secondary_roof import secondary_roof_preview, donor_provenance_independent, rank_secondary_donors, donor_epoch_rejection
            candidates=[];dependent_donor=False
            for name,role in donor_roles.items():
                if role!="dom" or name not in supplemental_roofs:continue
                suffix=name.removeprefix("roof_dom_")
                dtm="roof_dtm_"+suffix;lidar="roof_lidar_"+suffix
                if dtm not in supplemental_ground:continue
                if provenance[name]["dataset"]!=provenance[dtm]["dataset"] or epochs.get(name)!=epochs.get(dtm):continue
                if not donor_provenance_independent(provenance["photogeometry"],provenance[name]):
                    dependent_donor=True;continue
                candidates.append((max(.5,source_scales[name]),name,dtm,lidar))
            selected_donor=rank_secondary_donors(candidates,epochs)
            if selected_donor is not None:
                scale,name,dtm,lidar=selected_donor
                raw_lidar=np.empty((0,3))
                if lidar in supplemental_indices and provenance[lidar]["dataset"]==provenance[name]["dataset"] and epochs.get(lidar)==epochs.get(name):
                    raw_lidar=supplemental_indices[lidar].query(geom,grid,ground["height"])
                raw_photo=native_photo_index.query(geom,grid,ground["height"])
                def attempt_secondary(**kwargs):
                    return secondary_roof_preview(lg,geom,base,roof_sources["photogeometry"][sl],
                        supplemental_roofs[name][sl],supplemental_ground[dtm][sl],
                        raw_photo,raw_lidar,photo_scale=photo_support,donor_scale=scale,
                        lidar_scale=source_scales.get(lidar,.5),epochs=epochs,donor_name=name,
                        ground_control=record.get("temporal_selection",{}).get("ground_control",{}),**kwargs)
                alternative=attempt_secondary()
                if (manifest.get("local_vertical_roof_recovery") is True and spatial_control is not None
                        and alternative.get("reason")=="unverified-photo-ground-alignment"):
                    calibration=spatial_control.vertical_calibration_at(geom.centroid.x,geom.centroid.y)
                    recovered=attempt_secondary(vertical_calibration=calibration)
                    record["vertical_roof_attempt"]={k:v for k,v in recovered.items() if k!="shell"}
                    if recovered["status"]=="preview-candidate":
                        record["secondary_dom_roof_attempt"]=alternative
                        alternative=recovered
                alternative["source_contributions"]={**alternative.get("source_contributions",{}),
                    "secondary_dtm":dtm,"secondary_lidar_source":lidar if len(raw_lidar) else None}
                if alternative["status"]=="preview-candidate":
                    alternative.update(original_status=record["status"],prior_completion_failure=record.get("preview_completion",{}))
                    record["preview_completion"]=alternative
                else:record["secondary_dom_roof_attempt"]=alternative
            else:
                reason=("no-epoch-eligible-secondary-dom" if candidates else
                        "secondary-donor-not-independent-of-photogeometry" if dependent_donor else "no-paired-secondary-dom-dtm")
                record["secondary_dom_roof_attempt"]={"status":"unresolved","reason":reason,
                    "epoch_rejections":{name:donor_epoch_rejection(epochs,name) for _,name,_,_ in candidates}}
        # M: native XYZ piecewise planar proposal after all earlier arms.
        if (manifest.get("native_segmented_roof_recovery") is True
                and manifest.get("complete_building_previews") is True
                and native_photo_index is not None and "photogeometry" in roof_sources
                and record["status"]!="historical-roof-withheld"
                and record.get("shell",{}).get("status")!="candidate"
                and record.get("preview_completion",{}).get("status")!="preview-candidate"):
            raw=native_photo_index.query(geom,grid,ground["height"])
            alternative=segmented_roof_preview(grid,geom,roof_sources["photogeometry"],ground["height"],
                                               support_cell=photo_support,native_xyz=raw)
            alternative.update(method="native-xyz-piecewise-planar",source="photogeometry")
            if alternative["status"]=="preview-candidate":
                alternative.update(original_status=record["status"],prior_completion_failure=record.get("preview_completion",{}),
                                   source_normalization=provenance["photogeometry"].get("normalization",{}))
                record["preview_completion"]=alternative
            else:record["native_segmented_roof_attempt"]=alternative
        # N: local native TIN, only after the global native model has failed.
        if (manifest.get("native_local_tin_recovery") is True
                and record.get("native_segmented_roof_attempt",{}).get("reason") in
                    ("segmented-roof-holdout-failed","local-roof-holdout-failed","insufficient-edge-holdout","unsupported-roof-region")
                and record["status"]!="historical-roof-withheld"
                and record.get("shell",{}).get("status")!="candidate"
                and record.get("preview_completion",{}).get("status")!="preview-candidate"):
            from .reconstruction_local_roof import local_native_roof_preview
            alternative=local_native_roof_preview(grid,geom,roof_sources["photogeometry"],ground["height"],
                native_photo_index.query(geom,grid,ground["height"]),support_cell=photo_support,ground_at=ground_at)
            if alternative["status"]=="preview-candidate":
                alternative.update(original_status=record["status"],prior_completion_failure=record.get("preview_completion",{}),
                    source_normalization=provenance["photogeometry"].get("normalization",{}))
                record["preview_completion"]=alternative
            else:record["native_local_roof_attempt"]=alternative
        # O: exterior points can support edge estimates, never interior
        # vertices or a changed building outline.
        if (manifest.get("native_exterior_tin_recovery") is True
                and boundary_context is not None and native_photo_index is not None
                and record.get("native_local_roof_attempt",{}).get("reason") in
                    ("local-tin-observed-boundary-gap","holdout-local-tin-unstable-boundary","local-tin-unstable-boundary","holdout-local-tin-boundary-gap")
                and record["status"]!="historical-roof-withheld"
                and record.get("shell",{}).get("status")!="candidate"
                and record.get("preview_completion",{}).get("status")!="preview-candidate"):
            from .reconstruction_local_roof import local_native_roof_preview,exterior_roof_observations
            ext=exterior_roof_observations(native_photo_index,grid,ground["height"],geom,
                boundary_context.neighbours(geom.buffer(1.25),ident))
            alternative=local_native_roof_preview(grid,geom,roof_sources["photogeometry"],ground["height"],
                native_photo_index.query(geom,grid,ground["height"]),support_cell=photo_support,ground_at=ground_at,exterior_raw=ext)
            if alternative["status"]=="preview-candidate":
                alternative.update(original_status=record["status"],prior_completion_failure=record.get("preview_completion",{}),
                    source_normalization=provenance["photogeometry"].get("normalization",{}))
                record["preview_completion"]=alternative
            else:record["native_exterior_roof_attempt"]=alternative
        # P: localize O's exterior mixed-height veto. All conflicting
        # returns remain evidence; an edge depending on them still fails.
        if (manifest.get("scoped_exterior_tin_recovery") is True
                and record.get("native_exterior_roof_attempt",{}).get("reason")=="local-tin-exterior-mixed-height-bin"
                and record.get("shell",{}).get("status")!="candidate"
                and record.get("preview_completion",{}).get("status")!="preview-candidate"):
            from .reconstruction_local_roof import local_native_roof_preview,exterior_roof_observations
            ext=exterior_roof_observations(native_photo_index,grid,ground["height"],geom,
                boundary_context.neighbours(geom.buffer(1.25),ident))
            alternative=local_native_roof_preview(grid,geom,roof_sources["photogeometry"],ground["height"],
                native_photo_index.query(geom,grid,ground["height"]),support_cell=photo_support,ground_at=ground_at,
                exterior_raw=ext,localize_exterior_conflicts=True)
            if alternative["status"]=="preview-candidate":
                alternative.update(original_status=record["status"],prior_completion_failure=record.get("preview_completion",{}),
                    source_normalization=provenance["photogeometry"].get("normalization",{}))
                record["preview_completion"]=alternative
            else:record["scoped_exterior_roof_attempt"]=alternative
        if manifest.get("measure_completed_facades") is True:
            from .reconstruction_completed_facade import completed_facade_evidence
            record["completed_facade_evidence"]=completed_facade_evidence(
                record,geom,point_index=point_facade_index,mesh_index=facade_index)
        buildings.append(record)
    if temporal_enabled:
        top["conflict"]=raw_surface_conflict&~temporal_surface_mask
        nhm,negative=relative_height(ground["height"],top["height"])
    canopy=[];crowns=[];tree_records=[];tree_grids={};crown_resolution={}
    sparse_enabled=manifest.get("allow_sparse_tree_fits",manifest.get("hybrid_asset_fitting") is True) is True
    inferred_canopy_mask=None;canopy_inference={}
    if manifest.get("infer_unclassified_canopy") is True and xyz is not None:
        inferred_canopy_mask,canopy_inference=infer_canopy_returns(grid,xyz,cls,ground["height"],features)
    if "vegetation" in layers:
        support=grid;veg=layers["vegetation"];base=ground["height"];factor=1
        if high_detail or inferred_canopy_mask is not None:
            # When nominal density is absent, estimate from finite in-tile
            # raw returns. This affects segmentation support only.
            inside=np.isfinite(xyz).all(axis=1)&(xyz[:,0]>=grid.west)&(xyz[:,0]<grid.west+grid.width*grid.cell)&(xyz[:,1]<=grid.north)&(xyz[:,1]>grid.north-grid.height*grid.cell)
            nominal=density.get("lidar")
            effective=float(nominal) if nominal else float(np.clip(inside.sum()/(grid.width*grid.height*grid.cell**2),.5,25.))
            support,veg,base,support_count,factor=crown_support_grid(grid,xyz,cls,ground["height"],effective,inferred_canopy_mask=inferred_canopy_mask)
            tree_grids["crown_support_return_count"]=support_count
            crown_resolution={"support_grid":support.__dict__,"factor":factor,"support_density_m2":effective,"density_authority":"declared" if nominal else "tile-average-all-returns-heuristic",
                              "authority":"segmentation-support-not-fine-observed-coverage"}
        canopy=canopy_candidates(support,veg,base)
        if inferred_canopy_mask is not None and inferred_canopy_mask.any():
            for record in canopy: record["authority"]="mixed-classified-or-geometric-canopy-hypothesis"
        if (manifest.get("profile_trees_3d") is True or manifest.get("hybrid_asset_fitting") is True):
            crowns,labels=individual_crowns(support,veg,base,return_labels=True)
            labels=expand_crown_labels(grid,labels,factor)
            tree_grids["crown_labels"]=labels
        else:
            crowns=individual_crowns(support,veg,base)
        if factor>1:
            # The final support cell can extend beyond the exact read window.
            # Clip presentation polygons to its true bounds, without creating
            # new crowns. Edge-touching hypotheses remain flagged.
            from shapely.geometry import box,mapping
            bounds=box(grid.west,grid.north-grid.height*grid.cell,grid.west+grid.width*grid.cell,grid.north)
            for record in canopy+crowns:
                poly=shape(record["geometry"]).intersection(bounds)
                record["geometry"]=mapping(poly)
                record["area_m2"]=float(poly.area)
                record["equivalent_diameter_m"]=float(2*np.sqrt(poly.area/np.pi))
                record["support_cell_m"]=support.cell
                record["authority"]+=";support-scale-hypothesis"
        if (manifest.get("profile_trees_3d") is True or manifest.get("hybrid_asset_fitting") is True):
            tree_records=tree_profiles(grid,xyz,cls,ground["height"],labels,crowns,ground_inferred_mask=inferred_mask,inferred_canopy_mask=inferred_canopy_mask)
    if temporal_enabled:
        by_id={c["crown_id"]:c for c in crowns}
        for profile in tree_records:
            crown=by_id[profile["crown_id"]]
            local_control=spatial_control.at(*crown["apex_xy"]) if spatial_control is not None else temporal_control
            profile["temporal_check"]=crown_epoch_check(grid,crown,profile,
                surface.get("photogeometry"),ground["height"],epochs,local_control,support_cell=photo_support)
            profile["temporal_check"]["ground_control"]=local_control
    cover_grids={}; cover_report={}
    if "landcover" in paths or manifest.get("measure_surface_evidence") is True or manifest.get("prepare_ground_materials") is True:
        if "landcover" in paths:
            codes,count,cover_report=source_cover(grid,json.loads(paths["landcover"].read_text(encoding="utf-8")))
        else:
            codes=np.zeros(grid.shape,np.int16);count=np.zeros(grid.shape,np.uint8)
        rgb=rgb_valid=None
        if "orthophoto" in paths:
            with rasterio.open(paths["orthophoto"]) as ds:
                rgb,rgb_valid=aligned_rgb(ds,sources["orthophoto"],grid)
            cover_grids.update(image_rgb=rgb,image_rgb_valid=rgb_valid)
        veg=layers["vegetation"]-ground["height"] if "vegetation" in layers else None
        evidence=surface_evidence(nhm,codes,rgb=rgb,rgb_valid=rgb_valid,vegetation_height=veg)
        cover_grids.update(cover_source_class=codes,cover_source_label_count=count,surface_evidence_bits=evidence)
        cover_report.update(evidence_bits={"1":"low surface","2":"tall surface","4":"green image appearance","8":"classified elevated vegetation","16":"low cover label with tall surface"},
                            source_conflict_cells=int((codes==-1).sum()),authority="source labels and independent evidence; no inferred material class")
        if manifest.get("prepare_ground_materials") is True:
            masks,material_report=ground_presentation_masks(grid,features,crowns,nhm,codes,rgb=rgb,rgb_valid=rgb_valid)
            cover_grids.update(masks);cover_report["ground_presentation"]=material_report
    def finite_count(a): return int(np.isfinite(a).sum())
    hybrid={}
    if manifest.get("hybrid_asset_fitting") is True:
        def root_inferred(x,y):
            c=int(np.floor((x-grid.west)/grid.cell));r=int(np.floor((grid.north-y)/grid.cell))
            return bool(inferred_mask[r,c]) if 0<=r<grid.height and 0<=c<grid.width else False
        blocked=clearance_checker(json.loads(paths["object_clearance"].read_text(encoding="utf-8"))) if "object_clearance" in paths else None
        hybrid={"tree_fits":fit_tree_assets(tree_records,crowns,ground_at,ground_is_inferred=root_inferred,allow_sparse=sparse_enabled),
                "building_fidelity":[building_fidelity(b,landmark=b["source_id"] in landmarks) for b in sorted(buildings,key=lambda b:b["source_id"])],
                "object_candidates":object_candidates(json.loads(paths["objects"].read_text(encoding="utf-8")),grid,ground_at,blocked=blocked) if "objects" in paths else [],
                "authority":"experimental-fit-plan-not-runtime-admission"}
    if temporal_enabled:
        checks={p["crown_id"]:p["temporal_check"] for p in tree_records}
        for fit in hybrid.get("tree_fits",[]):
            check=checks[fit["crown_id"]]
            fit["temporal_check"]=check
            if fit["status"]=="fit-candidate" and check["status"] in ("potential-change","unverified"):
                fit.update(status="unresolved",reason="historical-canopy-not-corroborated")
    from collections import Counter
    tree_diagnostics={"lidar_present":xyz is not None,"class_counts":{str(int(k)):int(v) for k,v in zip(*np.unique(cls,return_counts=True))} if cls is not None else {},
                      "vegetation_returns":int(np.isin(cls,[3,4,5]).sum()) if cls is not None else 0,
                      "vegetation_cells_with_ground":int((np.isfinite(layers["vegetation"])&np.isfinite(ground["height"])).sum()) if "vegetation" in layers else 0,
                      "attributed_returns":sum(p["raw_vegetation_returns"] for p in tree_records),
                      "canopy_inference":canopy_inference,
                      "attributed_inferred_returns":sum(p.get("inferred_canopy_returns",0) for p in tree_records),
                      "canopy_components":len(canopy),"crown_candidates":len(crowns),
                      "profile_status":dict(Counter(p["status"] for p in tree_records)),
                      "profile_reasons":dict(Counter(p.get("reason","unspecified") for p in tree_records if p["status"]!="profiled")),
                      "fit_status":dict(Counter(p["status"] for p in hybrid.get("tree_fits",[]))),
                      "fit_modes":dict(Counter(p["fit_mode"] for p in hybrid.get("tree_fits",[]) if p["status"]=="fit-candidate")),
                      "fit_rejections":dict(Counter(p.get("reason","unspecified") for p in hybrid.get("tree_fits",[]) if p["status"]!="fit-candidate")),
                      "hybrid_enabled":manifest.get("hybrid_asset_fitting") is True,
                      "sparse_enabled":sparse_enabled}
    grids={**mesh_grids,**cover_grids,**tree_grids,**raw_grids,"ground_observed":observed_ground,"ground_candidate":ground["height"],"surface_candidate":top["height"],"relative_height":nhm,"ground_source":ground["source"],"surface_source":top["source"],"ground_source_count":ground["count"],"surface_source_count":top["count"],"ground_spread":ground["spread"],"surface_spread":top["spread"],"ground_inferred_mask":inferred_mask,"ground_fit_rmse":ground_residual,"negative_height_conflicts":negative}
    if conflict_preview_enabled:
        grids.update(ground_conflict_preview_height=preview_z,ground_conflict_preview_source=preview_codes,
                     ground_conflict_preview_reason=preview_reasons)
    if primary_ground is not None:
        grids.update(ground_primary_candidate=primary_ground["height"],ground_primary_conflict=primary_ground["conflict"],
                     ground_combined_conflict=ground["conflict"],ground_combined_added=np.isfinite(observed_ground)&~np.isfinite(primary_ground["height"]),
                     ground_combined_lost=~np.isfinite(observed_ground)&np.isfinite(primary_ground["height"]))
    if multisource_enabled:
        grids.update(roof_fusion_source=fused_roof_source,roof_fusion_height=fused_roof_height,roof_fusion_overlap=fused_roof_overlap)
        # Export native source-pair heights, never derived from a selected
        # surface with conflict cells erased.
        if "dtm" in terrain:
            for name,a in {**surface,**supplemental_surface}.items():
                delta,negative_pair=relative_height(terrain["dtm"],a)
                grids[name+"_minus_dtm"]=delta
                grids[name+"_minus_dtm_negative"]=negative_pair
        for name,a in supplemental_surface.items():
            suffix=name.removeprefix("roof_lidar_") if donor_roles[name]=="lidar" else name.removeprefix("roof_dom_")
            pair="roof_dtm_"+suffix
            if pair in supplemental_ground:
                delta,negative_pair=relative_height(supplemental_ground[pair],a)
                grids[name+"_minus_"+pair]=delta
                grids[name+"_minus_"+pair+"_negative"]=negative_pair
    temporal_report={"enabled":temporal_enabled,"acquisition":epochs,"ground_control":temporal_control,
        "authority":"experimental-feature-specific-epoch-policy-not-source-promotion"}
    if spatial_control is not None:
        grids.update(ground_control_residual=spatial_control.residual,ground_control_mask=spatial_control.mask)
        temporal_report["spatial_ground_control"]=spatial_control.report
    temporal_report["spatial_enabled"]=spatial_enabled
    if temporal_enabled:
        grids.update(surface_original_conflict=raw_surface_conflict,surface_temporal_selection=temporal_surface_mask)
        temporal_report.update(resolved_surface_cells=int(temporal_surface_mask.sum()),
            original_surface_conflicts=int(raw_surface_conflict.sum()),
            building_decisions=dict(Counter(b.get("temporal_selection",{}).get("status","not-evaluated") for b in buildings)),
            crown_decisions=dict(Counter(p["temporal_check"]["status"] for p in tree_records)))
    grid_artifacts=write_grid_artifacts(grid_output,grids) if grid_output is not None else {}
    return {"schema":"nwe.multisource-reconstruction/0.1-experiment","status":"EXPERIMENT_ONLY",
            "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":manifest["grid"],"sources":provenance,
            "grid_artifacts":grid_artifacts,"temporal_fusion":temporal_report,"multisource_ground_fusion":ground_report,"multisource_roof_fusion":{"enabled":multisource_enabled,"source_codes":roof_source_codes(donor_roles),"supplemental_roles":extra_roles,"historical_roof_previews":manifest.get("historical_roof_previews") is True,"source_support_m":source_scales if multisource_enabled else {},"authority":"diagnostic-only"},"hybrid_assets":hybrid,"resolution":resolution,"crown_resolution":crown_resolution,"tree_diagnostics":tree_diagnostics,"lidar_min_returns_per_cell":min_count,"surface_cover":cover_report,"grid_source_codes":{"missing":0,"conflict":-1,"ground_priority":ground["priority"],"surface_priority":top["priority"],"positive_codes":"1-based priority index","inferred_ground":"separate mask; source code remains missing"},"settings":{**({k:True for k in ("local_vertical_roof_recovery","native_segmented_roof_recovery","native_local_tin_recovery","native_exterior_tin_recovery","scoped_exterior_tin_recovery") if manifest.get(k) is True}),**({"secondary_dom_roof_previews":True} if manifest.get("secondary_dom_roof_previews") is True else {}),"profile_trees_3d":(manifest.get("profile_trees_3d") is True or manifest.get("hybrid_asset_fitting") is True),"measure_facades":(manifest.get("measure_facades") is True or manifest.get("retain_facade_patches") is True),"retain_facade_patches":manifest.get("retain_facade_patches") is True,"retain_roof_detail":manifest.get("retain_roof_detail") is True,"complete_building_previews":manifest.get("complete_building_previews") is True,"adaptive_building_foundations":manifest.get("adaptive_building_foundations") is True,"adaptive_roof_edges":manifest.get("adaptive_roof_edges") is True,"infer_local_ground":manifest.get("infer_local_ground") is True,"infer_unclassified_canopy":manifest.get("infer_unclassified_canopy") is True,"ground_tolerance_m":.35,"surface_tolerance_m":.8,"roof_disagreement_rmse_m":.55,"roof_cell_conflict_m":.8,"roof_cell_conflict_fraction":.25},
            "metrics":{"ground_observed_cells":finite_count(observed_ground),"ground_inferred_cells":int(inferred_mask.sum()),"ground_cells":finite_count(ground["height"]),"surface_cells":finite_count(top["height"]),
                       "relative_height_cells":finite_count(nhm),"ground_conflicts":int(ground["conflict"].sum()),
                       "surface_conflicts":int(top["conflict"].sum()),"negative_height_conflicts":int(negative.sum())},
            "buildings":sorted(buildings,key=lambda b:b["source_id"]),"canopy_components":canopy,"individual_crown_candidates":crowns,"tree_profiles_3d":tree_records}

def write_grid_artifacts(directory,grids):
    """Emit typed, deterministic, little-endian NPY arrays with hashes.
    Directory must not exist, preventing accidental overwrite of a dataset.
    """
    from tempfile import TemporaryDirectory
    import os
    directory=Path(directory)
    if directory.exists(): raise ValueError("grid output already exists")
    directory.parent.mkdir(parents=True,exist_ok=True)
    result={}
    with TemporaryDirectory(dir=directory.parent) as tmp:
        staging=Path(tmp)/"grids";staging.mkdir()
        for name,a in sorted(grids.items()):
            a=np.asarray(a)
            dtype="<f4" if a.dtype.kind=="f" else "?" if a.dtype.kind=="b" else "|u1" if a.dtype==np.uint8 else "<u4" if a.dtype.kind=="u" else "<i4"
            path=staging/(name+".npy")
            np.save(path,np.asarray(a,dtype=dtype,order="C"),allow_pickle=False)
            result[name]={"file":path.name,"sha256":digest(path),"bytes":path.stat().st_size,"dtype":dtype,"shape":list(a.shape)}
        os.rename(staging,directory)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--plan-tiles",action="store_true",help="Write tile plan instead of compiling")
    p.add_argument("--halo-m",type=float,default=8.,help="Tile planning halo in metres")
    p.add_argument("--grid-output",type=Path,help="Optional new directory of candidate grid arrays")
    args=p.parse_args()
    if args.output.exists(): raise ValueError("refusing to overwrite existing candidate")
    manifest=json.loads(args.manifest.read_text(encoding="utf-8"))
    if args.plan_tiles:
        import math
        grid=Grid(**manifest["grid"])
        result={"status":"EXPERIMENT_ONLY","grid":grid.__dict__,"tiles":list(split_grid(grid,halo_cells=math.ceil(args.halo_m/grid.cell))),
                "resolution":resolution_plan(manifest["nominal_point_densities_m2"]) if manifest.get("nominal_point_densities_m2") else {}}
    else:
        result=compile_candidate(manifest,args.manifest.parent.resolve(),grid_output=args.grid_output)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    payload=canonical_bytes(result)
    with args.output.open("xb") as out: out.write(payload)
    print(json.dumps({"status":"EXPERIMENT_ONLY","sha256":hashlib.sha256(payload).hexdigest(),"metrics":result.get("metrics",{})}))

if __name__=="__main__": main()
