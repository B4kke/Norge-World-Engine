"""Export the compact, renderer-neutral measured-tree plan for PR90.

This does not copy or publish data to a web deployment. The caller stages
the output in a development viewer and explicitly supplies its SHA-256.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import math
from .canonical import canonical_bytes

def tree_runtime_plan(candidate, *, candidate_sha256):
    if candidate.get("status")!="EXPERIMENT_ONLY" or candidate.get("schema")!="nwe.multisource-reconstruction/0.1-experiment" or candidate.get("horizontal_crs")!="EPSG:25832" or candidate.get("vertical_datum")!="NN2000":
        raise ValueError("invalid experimental candidate")
    fits=candidate.get("hybrid_assets",{}).get("tree_fits")
    if not isinstance(fits,list) or len(fits)>200_000: raise ValueError("invalid tree fits/budget")
    keys=("crown_id","root_xy","anchor_xy","root_ground_z_m","anchor_ground_z_m","height_m",
          "crown_base_m","crown_top_m","crown_diameter_major_m","trunk_radius_m","shape_group",
          "root_authority","trunk_radius_authority","ground_authority","root_ground_inferred")
    section_keys=("height_m","center_xy","radius_major_m","radius_minor_m","azimuth_deg")
    trees=[];seen=set();unresolved=0
    for fit in sorted(fits,key=lambda x:x["crown_id"]):
        ident=fit["crown_id"]
        if not isinstance(ident,int) or isinstance(ident,bool) or ident<=0 or ident in seen:
            raise ValueError("invalid/duplicate crown ID")
        seen.add(ident)
        if fit.get("status")!="fit-candidate":
            unresolved+=1;continue
        rec={k:fit[k] for k in keys}
        if "temporal_check" in fit:
            if fit["temporal_check"]["status"] in ("potential-change","unverified"):
                raise ValueError("historical tree fit not corroborated")
            rec["temporal_check"]=fit["temporal_check"]
        rec["fit_mode"]=fit.get("fit_mode","measured-slices")
        rec["canopy_return_authority"]=fit.get("canopy_return_authority","source-classified")
        rec["classified_vegetation_returns"]=fit.get("classified_vegetation_returns",0)
        rec["inferred_canopy_returns"]=fit.get("inferred_canopy_returns",0)
        rec["section_authority"]=fit.get("section_authority","observed-return-sections")
        if rec["fit_mode"] not in ("measured-slices","sparse-envelope-proxy"): raise ValueError("unknown fit mode")
        rec["sections"]=[{k:s[k] for k in section_keys} for s in fit["sections"]]
        # Keep invalid geometry out before browser validation.
        if not all(math.isfinite(rec[k]) for k in keys[3:10]) or not 2.5<=rec["height_m"]<=60 or not .5<=rec["crown_diameter_major_m"]<=45 or not 0<rec["trunk_radius_m"]<=1 or not 0<rec["crown_base_m"]<rec["crown_top_m"]<=70:
            raise ValueError("invalid tree dimensions")
        if rec["shape_group"] not in ("narrow-tapered","raised-crown","broad-crown","unknown") or not 3<=len(rec["sections"])<=10:
            raise ValueError("invalid tree shape")
        if any(len(rec[k])!=2 or not all(math.isfinite(x) for x in rec[k]) for k in ("root_xy","anchor_xy")):
            raise ValueError("invalid tree position")
        if rec["anchor_ground_z_m"]+rec["crown_base_m"]<=rec["root_ground_z_m"]:
            raise ValueError("invalid crown root relationship")
        previous=0.
        for s in rec["sections"]:
            if len(s["center_xy"])!=2 or not all(math.isfinite(x) for x in s["center_xy"]) or not all(math.isfinite(s[k]) for k in section_keys if k!="center_xy") or not previous<s["height_m"] or not 0<s["radius_minor_m"]<=s["radius_major_m"]<=22.5:
                raise ValueError("invalid tree section")
            previous=s["height_m"]
        trees.append(rec)
    return {"schema":"nwe.tree-runtime-plan/1","status":"EXPERIMENT_ONLY",
            "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","candidate_sha256":candidate_sha256,
            "source_digests":{name:source["sha256"] for name,source in sorted(candidate.get("sources",{}).items())},
            "grid":candidate.get("grid"),"trees":trees,"unresolved_count":unresolved,
            "tree_diagnostics":candidate.get("tree_diagnostics",{}),
            "temporal_fusion":candidate.get("temporal_fusion",{}),
            "fit_mode_counts":{mode:sum(t["fit_mode"]==mode for t in trees) for mode in ("measured-slices","sparse-envelope-proxy")},
            "authority":"source-return-descriptors-and-illustrative-trunk-not-species"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args()
    data=args.candidate.read_bytes()
    plan=tree_runtime_plan(json.loads(data),candidate_sha256=hashlib.sha256(data).hexdigest())
    out=canonical_bytes(plan)
    if len(out)>32*1024*1024: raise ValueError("plan byte budget exceeded")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("xb") as f: f.write(out)
    print(json.dumps({"trees":len(plan["trees"]),"fit_mode_counts":plan["fit_mode_counts"],"tree_diagnostics":plan["tree_diagnostics"],"bytes":len(out),"sha256":hashlib.sha256(out).hexdigest()}))

if __name__=="__main__": main()
