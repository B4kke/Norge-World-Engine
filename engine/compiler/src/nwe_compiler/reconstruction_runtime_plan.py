"""Export the compact, renderer-neutral measured-tree plan for PR90.

This does not copy or publish data to a web deployment. The caller stages
the output in a development viewer and explicitly supplies its SHA-256.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from .canonical import canonical_bytes
from .reconstruction_tree_contract import tree_geometry_reason

def tree_runtime_plan(candidate, *, candidate_sha256):
    if candidate.get("status")!="EXPERIMENT_ONLY" or candidate.get("schema")!="nwe.multisource-reconstruction/0.1-experiment" or candidate.get("horizontal_crs")!="EPSG:25832" or candidate.get("vertical_datum")!="NN2000":
        raise ValueError("invalid experimental candidate")
    fits=candidate.get("hybrid_assets",{}).get("tree_fits")
    if not isinstance(fits,list) or len(fits)>200_000: raise ValueError("invalid tree fits/budget")
    keys=("crown_id","root_xy","anchor_xy","root_ground_z_m","anchor_ground_z_m","height_m",
          "crown_base_m","crown_top_m","crown_diameter_major_m","trunk_radius_m","shape_group",
          "root_authority","trunk_radius_authority","ground_authority","root_ground_inferred")
    section_keys=("height_m","center_xy","radius_major_m","radius_minor_m","azimuth_deg")
    trees=[];seen=set();unresolved=0;quarantined=[]
    for fit in sorted(fits,key=lambda x:x["crown_id"]):
        ident=fit["crown_id"]
        if not isinstance(ident,int) or isinstance(ident,bool) or ident<=0 or ident in seen:
            raise ValueError("invalid/duplicate crown ID")
        seen.add(ident)
        if fit.get("status")!="fit-candidate":
            unresolved+=1;continue
        reason=tree_geometry_reason(fit)
        if reason:
            unresolved+=1;quarantined.append({"crown_id":ident,"reason":reason});continue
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
        trees.append(rec)
    return {"schema":"nwe.tree-runtime-plan/1","status":"EXPERIMENT_ONLY",
            "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","candidate_sha256":candidate_sha256,
            "source_digests":{name:source["sha256"] for name,source in sorted(candidate.get("sources",{}).items())},
            "grid":candidate.get("grid"),"trees":trees,"unresolved_count":unresolved,"quarantined":quarantined,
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
