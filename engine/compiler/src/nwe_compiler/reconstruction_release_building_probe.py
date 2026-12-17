"""Bounded real-building reconstruction experiment on verified release inputs.

OSM outlines are a separately dated map snapshot, not survey truth.
Select test windows by footprint/photo support before seeing model outcomes.
Each photo campaign is an independent anchor, never an epoch-blind mosaic.
"""
from __future__ import annotations
import argparse, json, math, struct, zipfile, shutil, time, os
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import laspy
import numpy as np
import rasterio
from shapely.geometry import Polygon, box, mapping, shape
from .acquisition import acquire_source, osm_contract, sha256_bytes
from .sources.osm_buildings import normalize_osm_buildings
from .canonical import canonical_bytes
from .reconstruction_cli import compile_candidate, digest
from .reconstruction_grid import Grid
from .reconstruction_scene import glb_bytes
from .reconstruction_release_layers import extract_release_layers

CORE=200.
HALO=12.
CELL=.2
# Project-year intervals only; no claim of exact local flight dates.
DENSITIES={"lidar-416":2,"lidar-417":5,"photo-5679":25,"photo-5997":4}

def footprint_snapshot(raw, bounds):
    # Refuse open ways rather than allowing the generic normalizer to close
    # them. It is a map adapter, not building-shape reconstruction.
    payload=json.loads(raw)
    elements=payload["elements"]
    ways=[e for e in elements if e.get("type")=="way" and e.get("tags",{}).get("building")]
    closed={e["id"] for e in ways if len(e.get("nodes",[]))>=4 and e["nodes"][0]==e["nodes"][-1]}
    filtered={"elements":[e for e in elements if e.get("type")!="way" or e.get("id") in closed]}
    features=[];skipped=Counter()
    for b in normalize_osm_buildings(filtered,bounds=bounds):
        if b.clipped:
            skipped["source-boundary-clipped"]+=1
            continue
        geom=Polygon(b.polygon)
        if not geom.is_valid or geom.is_empty:
            skipped["invalid"]+=1
            continue
        features.append({"type":"Feature","id":b.source_id,"geometry":mapping(geom),"properties":{"building":b.tags.get("building","yes")}})
    skipped["open-way"]=len(ways)-len(closed)
    skipped["building-relations-not-supported"]=sum(e.get("type")=="relation" and bool(e.get("tags",{}).get("building")) for e in elements)
    return features,dict(skipped)

def occupied_photo_cells(path,bounds):
    w,s,e,n=bounds
    cols=math.ceil((e-w)/10);rows=math.ceil((n-s)/10)
    occupied=np.zeros((rows,cols),bool)
    with laspy.open(path) as reader:
        for p in reader.chunk_iterator(500_000):
            x=np.asarray(p.x);y=np.asarray(p.y);z=np.asarray(p.z)
            good=np.isfinite(x)&np.isfinite(y)&np.isfinite(z)&~np.asarray(p.withheld,bool)&~np.isin(p.classification,[7,18])
            good &= (x>=w)&(x<e)&(y>s)&(y<=n)
            c=np.floor((x[good]-w)/10).astype(int);r=np.floor((n-y[good])/10).astype(int)
            valid=(r>=0)&(r<rows)&(c>=0)&(c<cols)
            occupied[r[valid],c[valid]]=True
    return occupied

def choose_window(bounds,features,occupied):
    w,s,e,n=bounds
    windows=[]
    for row in range(math.ceil((n-s)/CORE)):
        for col in range(math.ceil((e-w)/CORE)):
            left=w+col*CORE;top=n-row*CORE
            right=min(e,left+CORE);bottom=max(s,top-CORE)
            # Bounds are integer offsets on the analysis grid, relative
            # to the release origin, even if that origin is fractional.
            halo=(max(w,left-HALO),max(s,bottom-HALO),min(e,right+HALO),min(n,top+HALO))
            envelope=box(*halo)
            owned=[];score=0
            for f in features:
                g=shape(f["geometry"]);c=g.centroid
                if not (left<=c.x<right and bottom<c.y<=top and envelope.covers(g)):continue
                owned.append(f)
                rr=int((n-c.y)//10);cc=int((c.x-w)//10)
                if 0<=rr<occupied.shape[0] and 0<=cc<occupied.shape[1] and occupied[rr,cc]:score+=1
            windows.append((score,len(owned),-row,-col,halo,owned))
    winner=max(windows,key=lambda a:a[:4])
    if not winner[0]:return None
    return winner[4],winner[5],winner[0]

def expand_control_window(selection_bounds, release_bounds, control_halo):
    """Keep the historically selected core/ownership; expand only context."""
    if not math.isfinite(control_halo) or control_halo<HALO or control_halo>80 or control_halo%1:
        raise ValueError("control halo must be an integer from 12 to 80 m")
    w,s,e,n=selection_bounds;rw,rs,re,rn=release_bounds
    extra=control_halo-HALO
    return (max(rw,w-extra),max(rs,s-extra),min(re,e+extra),min(rn,n+extra))


def source_record(key,layer,path):
    project=layer["project"]
    year=2015 if project in (416,417) else 2022
    if project not in (416,417,5679,5997):raise ValueError("unreviewed survey project")
    out={"path":path.name,"sha256":layer["coverage"]["sha256"],"horizontal_crs":"EPSG:25832",
         "vertical_datum":"NN2000","dataset":"Kartverket/Geovekst project "+str(project),
         "snapshot":"release member "+key,"license":"CC-BY-4.0","attribution":"Kartverket / Geovekst",
         "acquisition":{"start":f"{year}-01-01","end":f"{year}-12-31","evidence":"release README project acquisition year; local interval unknown"}}
    if key.startswith(("dtm-","dom-")):
        out["alignment"]="nearest"
        # Conservative support floor; the 416 originals are reported as
        # 0.5m in earlier project metadata, but release files are 0.25m.
        # Do not claim independently verified source-native resolution.
        if project==416:
            out["native_resolution"]={"pixel_size_m":[.5,.5],"evidence":"conservative support assumption based on earlier local project metadata; original raster headers not in release"}
    return out

def exported_buildings(candidate):
    try:
        blob=glb_bytes(candidate,completed_preview=True)
    except ValueError as e:
        if str(e)!="no exportable geometry":raise
        return None,{}
    n=struct.unpack_from("<I",blob,12)[0];doc=json.loads(blob[20:20+n])
    meshes={m["extras"]["source_id"]:m["extras"] for m in doc["meshes"]}
    if len(meshes)!=len(doc["meshes"]):raise ValueError("duplicate exported building identity")
    return blob,meshes

def summarize(candidate,meshes):
    records=[]
    for b in candidate["buildings"]:
        p=b.get("preview_completion",{})
        q=b.get("multisource_roof_evidence",{})
        shell=p.get("shell") if meshes.get(b["source_id"],{}).get("completion_hypothesis") else b.get("shell")
        shell_digest=sha256_bytes(canonical_bytes({"vertices":shell["vertices"],"triangles":shell["triangles"]})) if b["source_id"] in meshes else None
        detail_digests={key:sha256_bytes(canonical_bytes(b[key]["geometry"])) for key in ("roof_construction","roof_upstands") if b["source_id"] in meshes and b.get(key,{}).get("status")=="candidate"}
        records.append({"source_id":b["source_id"],"exported_shell_sha256":shell_digest,"construction_geometry_sha256":detail_digests,"status":b["status"],"exported":b["source_id"] in meshes,
            "shell_status":b.get("shell",{}).get("status"),"preview_status":p.get("status"),
            "preview_method":p.get("method"),"preview_reason":p.get("reason"),
            "selected_source":meshes.get(b["source_id"],{}).get("selected_source"),
            "donor_evidence":q,"roof_source_evidence":b.get("roof_source_evidence",{}),
            "fit_quality":{name:{k:v for k,v in fit.items() if k in ("status","coverage","cells","holdout_rmse_m","selection_rmse_m","support_cell_m","sample_basis","inlier_fraction")} for name,fit in b.get("fits",{}).items()},
            "shell_reason":b.get("shell",{}).get("reason"),
            "multisource_failure":b.get("multisource_roof_attempt",{}).get("reason"),
            "segmented_failure":p.get("segmented_roof_attempt",{}).get("reason"),
            "native_tin_evidence":p.get("native_support",p.get("native_roof_tin_attempt",{})),
            "temporal_selection":b.get("temporal_selection"),
            "completed_facade_evidence":b.get("completed_facade_evidence"),
            "roof_boundary_diagnostic":b.get("roof_boundary_diagnostic"),
            "roof_upstands":{k:v for k,v in b.get("roof_upstands",{}).items() if k!="geometry"},
            "roof_upstand_attempt":b.get("roof_upstand_attempt"),
            "oriented_upstand_attempt":b.get("oriented_upstand_attempt"),
            "piecewise_upstand_attempt":b.get("piecewise_upstand_attempt"),
            "boundary_roof_attempt":b.get("boundary_roof_attempt"),
            **({"vertical_roof_evidence":b["vertical_roof_attempt"]} if "vertical_roof_attempt" in b else {}),
            **({"native_segmented_evidence":{k:v for k,v in (p if p.get("method")=="native-xyz-piecewise-planar" else b["native_segmented_roof_attempt"]).items() if k not in ("shell","prior_completion_failure")}} if p.get("method")=="native-xyz-piecewise-planar" or "native_segmented_roof_attempt" in b else {}),
            **({"native_local_evidence":{k:v for k,v in (p if p.get("method")=="native-local-support-tin" else b["native_local_roof_attempt"]).items() if k not in ("shell","prior_completion_failure")}} if p.get("method")=="native-local-support-tin" or "native_local_roof_attempt" in b else {}),
            **({"native_exterior_evidence":{k:v for k,v in (p if p.get("method")=="native-local-exterior-tin" else b["native_exterior_roof_attempt"]).items() if k not in ("shell","prior_completion_failure")}} if p.get("method")=="native-local-exterior-tin" or "native_exterior_roof_attempt" in b else {}),
            **({"scoped_exterior_evidence":{k:v for k,v in (p if p.get("method")=="native-local-exterior-scoped-tin" else b["scoped_exterior_roof_attempt"]).items() if k not in ("shell","prior_completion_failure")}} if p.get("method")=="native-local-exterior-scoped-tin" or "scoped_exterior_roof_attempt" in b else {}),
            "secondary_dom_roof_evidence":{k:v for k,v in (p if p.get("method")=="secondary-dom-photo-validated" else b.get("secondary_dom_roof_attempt",{})).items() if k not in ("shell","prior_completion_failure")},
            "roof_construction":{k:v for k,v in b.get("roof_construction",{}).items() if k!="geometry"},
            "structural_evidence":{k:v for k,v in (p if p.get("method")=="supported-structural-roof" else b.get("structural_roof_attempt",{})).items() if k not in ("shell","prior_completion_failure")},
            "native_photo_evidence":{k:v for k,v in (p if p.get("method")=="native-photo-structural-roof" else b.get("native_photo_roof_attempt",{})).items() if k not in ("shell","prior_completion_failure")}})
    return {"metrics":candidate["metrics"],"building_count":len(records),"exported_count":len(meshes),
            "status_counts":dict(Counter(b["status"] for b in records)),"buildings":records}

def checkpoint(path,report):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    os.replace(tmp,path)

def replay_osm_snapshot(replay,archive_sha,request_url):
    prior=json.loads((replay/"area-report.json").read_text())
    if prior["archive_sha256"]!=archive_sha or prior["osm"]["request_url"]!=request_url:
        raise ValueError("replay archive or OSM request mismatch")
    raw=(replay/"osm-source.json").read_bytes()
    if sha256_bytes(raw)!=prior["osm"]["raw_sha256"]:raise ValueError("replay OSM digest mismatch")
    return raw

def variant_plan(*,extended=False,recovery=False,last_variant=None,first_variant=None):
    """Return cumulative configuration order and actually compiled variants."""
    limit=last_variant or ("P" if recovery else "K" if extended else "C")
    if limit not in ("C","J","K","L","M","N","O","P"):raise ValueError("unsupported variant limit")
    variants=tuple("ABCDEFGHIJKLMNOP"[:ord(limit)-ord("A")+1])
    if first_variant is None:return variants,variants
    if first_variant not in variants[6:-1]:raise ValueError("focused mode requires at least two variants from G onward")
    return variants,variants[variants.index(first_variant):]


def compare_focused(before,after,owned_ids):
    """Fail closed on any loss, ground change or existing mesh change."""
    def by_id(summary):
        records=summary["buildings"]
        mapping={r["source_id"]:r for r in records}
        if len(mapping)!=len(records) or set(mapping)!=set(owned_ids):raise ValueError("focused ownership changed")
        return {k:r for k,r in mapping.items() if r["exported"]}
    old,new=by_id(before),by_id(after)
    if before["ground_grid_sha256"]!=after["ground_grid_sha256"]:raise ValueError("focused ground changed")
    if old.keys()-new.keys():raise ValueError("focused existing building lost")
    for k,v in old.items():
        if not v["exported_shell_sha256"] or new[k]["exported_shell_sha256"]!=v["exported_shell_sha256"]:
            raise ValueError("focused existing shell changed")
        if any(new[k]["construction_geometry_sha256"].get(role)!=sha for role,sha in v["construction_geometry_sha256"].items()):
            raise ValueError("focused existing detail changed")
    return sorted(new.keys()-old.keys())


def probe(archive,output,*,osm_replay=None,extended=False,control_halo=HALO,recovery=False,last_variant=None,first_variant=None):
    variants,run_variants=variant_plan(extended=extended,recovery=recovery,last_variant=last_variant,first_variant=first_variant)
    extended=len(variants)>3
    with TemporaryDirectory() as temp,zipfile.ZipFile(archive) as z:
        root=Path(temp)
        m,files=extract_release_layers(z,root)
        bounds=tuple(m["bounds_epsg25832"])
        if m["vertical_datum"]!="NN2000":raise ValueError("unexpected height datum")
        with rasterio.open(files["dtm-2pkt"]) as ds:
            if not np.allclose(tuple(ds.bounds),bounds,rtol=0,atol=1e-6):raise ValueError("archive bounds mismatch")
        # Reuse the project's established OSM adapter; no map imagery or
        # invented outlines. Fetch once per clip, keep immutable raw bytes.
        contract=osm_contract(bounds)
        replay=None if osm_replay is None else osm_replay/archive.stem
        if replay is not None:
            raw=replay_osm_snapshot(replay,digest(archive),contract.request_url)
            acquired=acquire_source(contract,root/"osm-cache",fetcher=lambda url,timeout:raw)
        else:
            acquired=acquire_source(contract,root/"osm-cache",timeout=60)
        features,skipped=footprint_snapshot(acquired.raw_bytes,bounds)
        output.mkdir(parents=True,exist_ok=False)
        report={"archive":archive.name,"archive_sha256":digest(archive),"status":"EXPERIMENT_ONLY",
            "osm":{"request_url":acquired.contract.request_url,"raw_sha256":acquired.raw_sha256,
                   "license":"ODbL-1.0","attribution":"© OpenStreetMap contributors","normalized_count":len(features),"skipped":skipped},
            "sampling":"one preselected 200m core per available photo campaign; fixed 12m selection halo; expanded analysis context; not a census",
            "control_halo_m":control_halo,"compiled_variants":list(run_variants),"focused":first_variant is not None,
            "samples":[],"execution_status":"in-progress","osm_replayed":replay is not None}
        (output/"osm-source.json").write_bytes(acquired.raw_bytes)
        checkpoint(output/"area-report.json",report)
        print("BUILDING_INPUT",json.dumps({"archive":archive.name,"osm_sha256":acquired.raw_sha256,"outlines":len(features)}),flush=True)
        for photo in sorted(k for k in files if k.startswith("photo-")):
            selected=choose_window(bounds,features,occupied_photo_cells(files[photo],bounds))
            if selected is None:
                report["samples"].append({"photo":photo,"status":"no-footprint-photo-support"})
                checkpoint(output/"area-report.json",report)
                continue
            selection_bounds,owned,score=selected
            w,s,e,n=expand_control_window(selection_bounds,bounds,control_halo)
            grid=Grid(w,n,CELL,round((e-w)/CELL),round((n-s)/CELL))
            # Include neighboring outlines in halo to constrain context,
            # but only export/evaluate objects owned by this core.
            envelope=box(w,s,e,n)
            context=[f for f in features if envelope.intersects(shape(f["geometry"]))]
            fp=root/"footprints.json";fp.write_bytes(canonical_bytes({"type":"FeatureCollection","features":context}))
            ownership={f["id"] for f in owned}
            keys={"dtm":"dtm-2pkt","dom":"dom-2pkt","lidar":"lidar-416","photogeometry":photo}
            source_map={k:source_record(v,m["layers"][v],files[v]) for k,v in keys.items()}
            source_map["photogeometry"]["allow_empty_tile"]=True
            source_map["footprints"]={"path":fp.name,"sha256":digest(fp),"horizontal_crs":"EPSG:25832",
                "dataset":"OpenStreetMap building ways","snapshot":acquired.raw_sha256,"license":"ODbL-1.0","attribution":"© OpenStreetMap contributors"}
            densities={"lidar":2,"photogeometry":DENSITIES[photo]}
            manifest={"horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","grid":grid.__dict__,
                "sources":source_map,"nominal_point_densities_m2":densities,
                "complete_building_previews":True,"adaptive_building_foundations":True,
                "adaptive_roof_edges":True,"segmented_roof_previews":True}
            sample={"photo":photo,"grid":grid.__dict__,"selection_bounds":list(selection_bounds),"owned_ids":sorted(ownership),"photo_supported_centroids":score,"owned_count":len(owned),"variants":{}}
            report["samples"].append(sample)
            checkpoint(output/"area-report.json",report)
            target=output/photo;target.mkdir()
            (target/"footprints.json").write_bytes(fp.read_bytes())
            for variant in variants:
                if variant=="B":
                    manifest["multisource_roof_previews"]=True
                    for name,key in (("roof_lidar_secondary","lidar-417"),("roof_dom_secondary","dom-5pkt"),("roof_dtm_secondary","dtm-5pkt")):
                        if key in files:source_map[name]=source_record(key,m["layers"][key],files[key])
                    densities["roof_lidar_secondary"]=5
                if variant=="C":manifest["native_roof_tin_previews"]=True
                if variant=="D":manifest["temporal_fusion"]=True
                if variant=="E":manifest["structural_roof_previews"]=True
                if variant=="F":
                    manifest["native_photo_roof_previews"]=True
                    manifest["measure_completed_facades"]=True
                    manifest["diagnose_roof_boundaries"]=True
                if variant=="G":manifest["roof_construction_previews"]=True
                if variant=="H":manifest["roof_upstand_previews"]=True
                if variant=="I":manifest["oriented_roof_upstands"]=True
                if variant=="J":manifest["piecewise_roof_upstands"]=True
                if variant=="K":manifest["secondary_dom_roof_previews"]=True
                if variant=="L":manifest["local_vertical_roof_recovery"]=True
                if variant=="M":manifest["native_segmented_roof_recovery"]=True
                if variant=="N":manifest["native_local_tin_recovery"]=True
                if variant=="O":manifest["native_exterior_tin_recovery"]=True
                if variant=="P":manifest["scoped_exterior_tin_recovery"]=True
                if variant not in run_variants:continue
                grid_dir=root/"candidate-grids"
                print("BUILDING_VARIANT_START",json.dumps({"archive":archive.name,"photo":photo,"variant":variant,"owned":len(owned),"grid":grid.__dict__}),flush=True)
                start=time.perf_counter()
                candidate=compile_candidate(manifest,root,grid_output=grid_dir)
                compile_seconds=time.perf_counter()-start
                ground_hashes={k:candidate["grid_artifacts"][k]["sha256"] for k in ("ground_observed","ground_candidate","ground_source")}
                shutil.rmtree(grid_dir)
                # Diagnostic grid files were used for the bitwise comparison;
                # do not leave references to discarded files in the export.
                candidate["grid_artifacts"]={}
                candidate["buildings"]=[b for b in candidate["buildings"] if b["source_id"] in ownership]
                if len(candidate["buildings"])!=len(ownership):raise ValueError("lost owned building records")
                blob,meshes=exported_buildings(candidate)
                summary=summarize(candidate,meshes)
                summary["ground_grid_sha256"]=ground_hashes
                summary["compile_seconds"]=round(compile_seconds,3)
                if variant=="F":
                    ev=[b["completed_facade_evidence"] for b in summary["buildings"] if b["exported"] and b.get("completed_facade_evidence",{}).get("status")=="measured"]
                    summary["facade_totals"]={"measured_buildings":len(ev),"supported_edges":sum(e["supported_edge_count"] for e in ev),"edges":sum(e["edge_count"] for e in ev)}
                    print("COMPLETED_FACADE_EVIDENCE",json.dumps({"archive":archive.name,"photo":photo,**summary["facade_totals"]}),flush=True)
                    diagnostics=[b["roof_boundary_diagnostic"] for b in summary["buildings"] if b.get("roof_boundary_diagnostic") and b["roof_boundary_diagnostic"].get("status")=="diagnostic-only"]
                    comparisons=[d["fit_comparison"] for d in diagnostics if "fit_comparison" in d]
                    summary["roof_boundary_totals"]={"measured":len(diagnostics),"exterior_points":sum(d["exterior_elevated_points"] for d in diagnostics),"fit_comparisons":len(comparisons),"expanded_only_inferred":sum(c["original"]["status"]!="inferred" and c["expanded"]["status"]=="inferred" for c in comparisons)}
                    print("ROOF_BOUNDARY_DIAGNOSTIC",json.dumps({"archive":archive.name,"photo":photo,**summary["roof_boundary_totals"]}),flush=True)
                if variant=="G":
                    details=[b["roof_construction"] for b in summary["buildings"] if b.get("roof_construction",{}).get("status")=="candidate"]
                    summary["construction_totals"]={"buildings_with_supported_strips":len(details),"supported_edges":sum(len(d["edges"]) for d in details),"projected_area_m2":sum(d["projected_area_m2"] for d in details)}
                    print("ROOF_CONSTRUCTION",json.dumps({"archive":archive.name,"photo":photo,**summary["construction_totals"]}),flush=True)
                if variant in ("H","I","J"):
                    details=[b["roof_upstands"] for b in summary["buildings"] if b.get("roof_upstands",{}).get("status")=="candidate"]
                    summary["upstand_totals"]={"buildings_with_upstands":len(details),"components":sum(len(d["components"]) for d in details),"oriented_components":sum(c.get("proposal_frame")=="footprint-aligned" for d in details for c in d["components"]),"piecewise_buildings":sum(d.get("attachment")=="piecewise-roof" for d in details)}
                    print("ROOF_UPSTANDS",json.dumps({"archive":archive.name,"photo":photo,"variant":variant,**summary["upstand_totals"]}),flush=True)
                    # Each method is counted separately: retries are not
                    # unique objects or independent source observations.
                    attempts={}
                    for key in ("roof_upstands","roof_upstand_attempt","oriented_upstand_attempt","piecewise_upstand_attempt"):
                        reasons=Counter();stages=Counter();totals=Counter()
                        for b in summary["buildings"]:
                            attempt=b.get(key) or {}
                            if not attempt:continue
                            reasons[attempt.get("reason",attempt.get("status","unknown"))]+=1
                            d=attempt.get("proposal_diagnostics",{})
                            stages.update(d.get("rejected_components",{}))
                            if d.get("proposal_stop"):stages["stop:"+d["proposal_stop"]]+=1
                            for field in ("raw_positive_points","raw_positive_bins","median_positive_bins","positive_bins_lost_to_median"):
                                if field in d:totals[field]+=d[field]
                            if "raw_positive_bins" in d:totals["measured_attempts"]+=1
                        attempts[key]={"outcomes":dict(reasons),"rejected_components_or_stops":dict(stages),"diagnostic_sums":dict(totals)}
                    summary["upstand_attempt_diagnostics"]=attempts
                    print("ROOF_UPSTAND_ATTEMPTS",json.dumps({"archive":archive.name,"photo":photo,"variant":variant,"attempts":attempts}),flush=True)
                if variant=="K":
                    attempts=[b["secondary_dom_roof_evidence"] for b in summary["buildings"] if b["secondary_dom_roof_evidence"]]
                    summary["secondary_dom_totals"]={"outcomes":dict(Counter(a.get("reason",a["status"]) for a in attempts)),
                        "accepted":sum(a["status"]=="preview-candidate" for a in attempts)}
                    print("SECONDARY_DOM_ROOFS",json.dumps({"archive":archive.name,"photo":photo,**summary["secondary_dom_totals"]}),flush=True)
                    # Per-building rejection traces distinguish lack of control
                    # support from measured disagreement, and preserve the
                    # earliest photo/structural failure without re-fitting.
                    for b in summary["buildings"]:
                        if b["exported"]:continue
                        control=(b.get("temporal_selection") or {}).get("ground_control",{})
                        print("ROOF_REJECTION_TRACE",json.dumps({
                            "archive":archive.name,"photo":photo,"source_id":b["source_id"],
                            "status":b["status"],"fit_quality":b["fit_quality"],
                            "shell_reason":b["shell_reason"],"preview_reason":b["preview_reason"],
                            "segmented_failure":b["segmented_failure"],"multisource_failure":b["multisource_failure"],
                            "structural_reason":b["structural_evidence"].get("reason"),
                            "native_photo_reason":b["native_photo_evidence"].get("reason"),
                            "secondary_reason":b["secondary_dom_roof_evidence"].get("reason"),
                            "ground_control":control},allow_nan=False),flush=True)
                if variant in ("L","M","N","O","P"):
                    field={"L":"vertical_roof_evidence","M":"native_segmented_evidence","N":"native_local_evidence","O":"native_exterior_evidence","P":"scoped_exterior_evidence"}[variant]
                    attempts=[b[field] for b in summary["buildings"] if field in b]
                    summary["recovery_totals"]={"outcomes":dict(Counter(a.get("reason",a["status"]) for a in attempts)),
                        "accepted":sum(a["status"]=="preview-candidate" for a in attempts)}
                    print("ROOF_RECOVERY",json.dumps({"archive":archive.name,"variant":variant,**summary["recovery_totals"]}),flush=True)
                    for b in summary["buildings"]:
                        if field in b:
                            print("ROOF_RECOVERY_TRACE",json.dumps({"archive":archive.name,"variant":variant,"source_id":b["source_id"],"evidence":b[field]},allow_nan=False),flush=True)
                (target/(variant+"-manifest.json")).write_bytes(canonical_bytes(manifest))
                (target/(variant+"-candidate.json")).write_bytes(canonical_bytes(candidate))
                if blob is not None:
                    path=target/(variant+".glb");path.write_bytes(blob)
                    summary["glb_sha256"]=digest(path);summary["glb_bytes"]=len(blob)
                    if variant in ("C","E","F"):
                        ready=target/(variant+"-material-ready.glb")
                        ready.write_bytes(glb_bytes(candidate,completed_preview=True,material_ready=True))
                        summary["material_ready_glb_sha256"]=digest(ready)
                        summary["material_ready_glb_bytes"]=ready.stat().st_size
                    if variant in ("G","H","I","J","K","L","M","N","O","P"):
                        construction=target/(variant+"-construction.glb")
                        construction.write_bytes(glb_bytes(candidate,completed_preview=True,construction_preview=True))
                        summary["construction_glb_sha256"]=digest(construction);summary["construction_glb_bytes"]=construction.stat().st_size
                sample["variants"][variant]=summary
                checkpoint(output/"area-report.json",report)
                print("BUILDING_VARIANT_DONE",json.dumps({"archive":archive.name,"photo":photo,"variant":variant,"exported":len(meshes),"seconds":summary["compile_seconds"]}),flush=True)
            if first_variant is not None:
                # Recompile both arms on exactly the same fresh inputs.
                # Skipped historical variants are configuration only, not cached evidence.
                for old,new in zip(run_variants[:-1],run_variants[1:]):
                    before,after=sample["variants"][old],sample["variants"][new]
                    sample[new+"_new_closed_ids"]=compare_focused(before,after,ownership)
                    sample[new+"_lost_closed_ids"]=[]
                    sample[new+"_previous_shell_geometry_identical"]=True
                    sample[new+"_previous_detail_geometry_identical"]=True
                sample["ground_grid_byte_identical"]=True
                checkpoint(output/"area-report.json",report)
                print("FOCUSED_BUILDING_PROBE",json.dumps({"archive":archive.name,"photo":photo,"owned":len(owned),
                    "variants":{v:sample["variants"][v]["exported_count"] for v in run_variants},
                    "seconds":{v:sample["variants"][v]["compile_seconds"] for v in run_variants},
                    "new_ids":{v:sample[v+"_new_closed_ids"] for v in run_variants[1:]},
                    "unchanged_previous_geometry":True}),flush=True)
                continue
            a,b=sample["variants"]["A"],sample["variants"]["B"]
            aset={x["source_id"] for x in a["buildings"] if x["exported"]}
            bset={x["source_id"] for x in b["buildings"] if x["exported"]}
            sample["new_closed_ids"]=sorted(bset-aset);sample["lost_closed_ids"]=sorted(aset-bset)
            if a["ground_grid_sha256"]!=b["ground_grid_sha256"] or a["metrics"]["ground_cells"]!=b["metrics"]["ground_cells"] or a["metrics"]["ground_conflicts"]!=b["metrics"]["ground_conflicts"]:
                raise ValueError("ground policy unexpectedly changed")
            c=sample["variants"]["C"]
            cset={x["source_id"] for x in c["buildings"] if x["exported"]}
            if b["ground_grid_sha256"]!=c["ground_grid_sha256"]:raise ValueError("native TIN changed ground policy")
            sample["native_tin_new_closed_ids"]=sorted(cset-bset)
            sample["native_tin_lost_closed_ids"]=sorted(bset-cset)
            if extended:
                previous=c
                for name in variants[3:]:
                    current=sample["variants"][name]
                    if current["ground_grid_sha256"]!=c["ground_grid_sha256"]:
                        raise ValueError("extended roof policy changed primary ground")
                    before={x["source_id"] for x in previous["buildings"] if x["exported"]}
                    after={x["source_id"] for x in current["buildings"] if x["exported"]}
                    sample[name+"_new_closed_ids"]=sorted(after-before)
                    sample[name+"_lost_closed_ids"]=sorted(before-after)
                    if name in ("E","F","G","H","I","J","K","L","M","N","O","P") and before-after:
                        raise ValueError("additive roof fallback lost an existing preview")
                    if name in ("G","H","I","J","K","L","M","N","O","P"):
                        old={x["source_id"]:x["exported_shell_sha256"] for x in previous["buildings"] if x["exported"]}
                        new={x["source_id"]:x["exported_shell_sha256"] for x in current["buildings"] if x["exported"]}
                        if any(new.get(k)!=v for k,v in old.items()):raise ValueError("construction changed existing shell geometry")
                        sample[name+"_previous_shell_geometry_identical"]=True
                        old_details={x["source_id"]:x["construction_geometry_sha256"] for x in previous["buildings"] if x["exported"]}
                        new_details={x["source_id"]:x["construction_geometry_sha256"] for x in current["buildings"] if x["exported"]}
                        if any(new_details.get(k,{}).get(role)!=sha for k,d in old_details.items() for role,sha in d.items()):
                            raise ValueError("construction changed or lost existing detail geometry")
                        sample[name+"_previous_detail_geometry_identical"]=True
                    previous=current
                print("EXTENDED_BUILDING_PROBE",json.dumps({"archive":archive.name,"photo":photo,"owned":len(owned),**{name:sample["variants"][name]["exported_count"] for name in variants[2:]},**{name+"_"+kind+"_closed_ids":sample[name+"_"+kind+"_closed_ids"] for name in variants[3:] for kind in ("new","lost")}}),flush=True)
            sample["ground_grid_byte_identical"]=True
            checkpoint(output/"area-report.json",report)
            print("BUILDING_PROBE",json.dumps({"archive":archive.name,"photo":photo,"owned":len(owned),
                "A":len(aset),"B":len(bset),"C":len(cset),"new":sample["new_closed_ids"],"lost":sample["lost_closed_ids"],
                "native_tin_new":sample["native_tin_new_closed_ids"],"native_tin_lost":sample["native_tin_lost_closed_ids"],
                "reasons":dict(Counter(x["preview_reason"] or x["status"] for x in c["buildings"] if not x["exported"]))},allow_nan=False),flush=True)
        report["execution_status"]="complete"
        checkpoint(output/"area-report.json",report)
        return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archives",nargs="+",type=Path);p.add_argument("--output",required=True,type=Path)
    p.add_argument("--osm-replay",type=Path,help="Prior evidence directory with exact OSM snapshot and archive binding; no map API request")
    p.add_argument("--extended",action="store_true",help="D: temporal policy; E: structural roof fallback; F: native photo XYZ fallback; K: independent secondary DOM proposal")
    p.add_argument("--control-halo",type=int,default=int(HALO),help="Analysis context in metres; selection/ownership retain original 12 m halo")
    p.add_argument("--recovery",action="store_true",help="Add L vertical, M native segmented, N local TIN, O exterior and P scoped exterior recovery")
    p.add_argument("--last-variant",choices=("C","J","K","L","M","N","O","P"),help="Exact historical variant limit for replay")
    p.add_argument("--first-variant",choices=("G","H","I","J","K","L","M","N","O"),help="Focused cumulative comparison; skip historical compiles, always compare at least two fresh arms")
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    reports=[probe(archive,a.output/archive.stem,osm_replay=a.osm_replay,extended=a.extended,control_halo=a.control_halo,recovery=a.recovery,last_variant=a.last_variant,first_variant=a.first_variant) for archive in a.archives]
    (a.output/"report.json").write_text(json.dumps({"status":"EXPERIMENT_ONLY","areas":reports},indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main()
