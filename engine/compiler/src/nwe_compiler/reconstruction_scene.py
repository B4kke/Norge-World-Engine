"""Renderer-neutral experimental GLB exporter.

Building shells retain their original topology. Tree envelopes are explicitly
illustrative geometry derived from supported raw-return slices, not botanical
meshes. No terrain, windows, textures or fabricated stems are exported.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import struct
from pathlib import Path
import numpy as np
from .canonical import canonical_bytes

def crown_envelope(profile,sides=12):
    if sides not in (6,12,24): raise ValueError("supported ring resolutions: 6, 12, 24")
    if profile.get("status")!="profiled" or profile.get("touches_tile_edge") or profile.get("anchor_ground_z_m") is None:
        return None
    # Longest contiguous supported sequence only; no filling missing slices.
    runs=[]; run=[]
    for i,sec in enumerate(profile["sections"]):
        if sec.get("radius_p90_m",0)>=.20 and sec.get("support_quadrants",0)>=3:
            run.append((i,sec))
        else:
            if run: runs.append(run)
            run=[]
    if run: runs.append(run)
    if not runs: return None
    run=max(runs,key=lambda r:(len(r),r[-1][0]))
    if len(run)<3: return None
    apex=np.asarray(profile["apex_xy"],dtype=float)
    z_values=[sec["absolute_z_median_m"] for _,sec in run]
    if not np.isfinite(z_values).all() or np.any(np.diff(z_values)<=.02): return None
    vertices=[]; faces=[]
    for i,sec in run:
        center=apex+sec["center_offset_m"]
        radius=sec["radius_p90_m"]
        major,minor=sec["principal_spread_m"]
        ratio=np.clip(minor/max(major,.01),.25,1)
        az=np.deg2rad(sec["major_axis_azimuth_deg"])
        u=np.array([np.sin(az),np.cos(az)]); v=np.array([-u[1],u[0]])
        # u,v form a positively oriented horizontal basis.
        for j in range(sides):
            theta=2*np.pi*j/sides
            p=center+radius*(np.cos(theta)*u+np.sin(theta)*ratio*v)
            vertices.append([float(p[0]),float(p[1]),float(sec["absolute_z_median_m"])])
    for k in range(len(run)-1):
        for j in range(sides):
            a=k*sides+j;b=k*sides+(j+1)%sides
            c=b+sides;d=a+sides
            faces.extend([[a,b,c],[a,c,d]])
    # End caps are presentation-only; not inferred measured top/bottom.
    for j in range(1,sides-1):
        faces.append([0,j+1,j])
        k=(len(run)-1)*sides;faces.append([k,k+j,k+j+1])
    return {"vertices":vertices,"triangles":faces,
            "authority":"illustrative-return-envelope-not-tree-surface",
            "supported_slice_indices":[i for i,_ in run]}

def glb_bytes(candidate, *, crown_sides=12, max_triangles=1_000_000, allow_diagnostic=False, evidence_only=False, completed_preview=False, material_ready=False, construction_preview=False):
    if candidate.get("status")!="EXPERIMENT_ONLY" or candidate.get("schema")!="nwe.multisource-reconstruction/0.1-experiment":
        raise ValueError("expected experimental reconstruction candidate")
    if candidate.get("horizontal_crs")!="EPSG:25832" or candidate.get("vertical_datum")!="NN2000":
        raise ValueError("invalid candidate georeference")
    if evidence_only and completed_preview: raise ValueError("choose one export mode")
    if construction_preview and not completed_preview:raise ValueError("construction preview requires completed shells")
    if candidate.get("hybrid_assets") and not (allow_diagnostic or evidence_only or completed_preview):
        raise ValueError("hybrid candidate requires explicit diagnostic export; generic shells are not final assets")
    if crown_sides not in (6,12,24): raise ValueError("unsupported crown resolution")
    grid=candidate["grid"]
    origin=np.array([grid["west"],grid["north"],0.],dtype=float)
    if not np.isfinite(origin).all(): raise ValueError("invalid scene origin")
    binary=bytearray();views=[];accessors=[];meshes=[];nodes=[];materials=[];material_map={}
    count=0
    def accessor(data,kind):
        data=np.ascontiguousarray(data,dtype="<f4")
        if not np.isfinite(data).all(): raise ValueError("nonfinite mesh data")
        while len(binary)%4: binary.append(0)
        offset=len(binary);blob=data.tobytes();binary.extend(blob)
        views.append({"buffer":0,"byteOffset":offset,"byteLength":len(blob),"target":34962})
        record={"bufferView":len(views)-1,"componentType":5126,"count":len(data),"type":"VEC2" if kind=="TEXCOORD_0" else "VEC3"}
        if kind=="POSITION":
            record.update(min=data.min(axis=0).astype(float).tolist(),max=data.max(axis=0).astype(float).tolist())
        accessors.append(record)
        return len(accessors)-1
    def material(rgb,authority,role=None):
        rgb=tuple(rgb); key=(rgb,authority,role)
        if key not in material_map:
            # glTF baseColorFactor is linear, whereas observed RGB is sRGB.
            srgb=np.asarray(rgb,dtype=float)/255.
            linear=np.where(srgb<=.04045,srgb/12.92,((srgb+.055)/1.055)**2.4)
            materials.append({"name":authority,"pbrMetallicRoughness":{"baseColorFactor":[*linear.tolist(),1.],
                              "metallicFactor":0.,"roughnessFactor":.9},
                              "extras":{"colour_authority":authority,"roughness_authority":"illustrative-default",**({"material_role":role,"uv_unit_m":1.,"material_assignment":"unassigned-semantic-role"} if role else {})}})
            material_map[key]=len(materials)-1
        return material_map[key]
    def add(name,geometry,groups,extras):
        nonlocal count
        v=np.asarray(geometry["vertices"],dtype=float);t=np.asarray(geometry["triangles"])
        if v.ndim!=2 or v.shape[1]!=3 or not np.isfinite(v).all() or t.ndim!=2 or t.shape[1]!=3 or t.dtype.kind not in "iu":
            raise ValueError("invalid scene geometry")
        if not len(t) or t.min()<0 or t.max()>=len(v): raise ValueError("invalid scene face indices")
        count+=len(t)
        if count>max_triangles: raise ValueError("scene triangle budget exceeded")
        # ENU to right-handed glTF Y-up: X=east, Y=up, Z=-north.
        q=v-origin; q=q[:,[0,2,1]];q[:,2]*=-1
        primitives=[]
        for group in groups:
            start,end,rgb,authority=group[:4]
            role=group[4] if len(group)==5 else None
            if end<=start: continue
            p=q[t[start:end]]
            n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
            lengths=np.linalg.norm(n,axis=1)
            if np.any(lengths<1e-10): raise ValueError("degenerate scene triangle")
            n=n/lengths[:,None]
            attrs={"POSITION":accessor(p.reshape(-1,3),"POSITION"),
                   "NORMAL":accessor(np.repeat(n,3,axis=0),"NORMAL")}
            if material_ready and role:
                # Metre-scaled planar UV, phase anchored to building origin.
                # Roof/floor use horizontal projection; walls share a stable
                # horizontal tangent and vertical height for each wall plane.
                # Sloped roofs can use renderer triplanar mapping instead.
                anchor=q[0]
                rel=p-anchor
                if role=="building.facade":
                    tangent=np.column_stack((-n[:,2],np.zeros(len(n)),n[:,0]))
                    length=np.linalg.norm(tangent,axis=1)
                    if np.any(length<1e-8):raise ValueError("nonvertical facade UV basis")
                    tangent/=length[:,None]
                    sign=np.where((tangent[:,0]<-1e-8)|((np.abs(tangent[:,0])<=1e-8)&(tangent[:,2]<0)),-1.,1.)
                    tangent*=sign[:,None]
                    u=np.einsum("nvc,nc->nv",rel,tangent);v=rel[:,:,1]
                else:u=rel[:,:,0];v=-rel[:,:,2]
                uv=np.stack((u,v),axis=-1).reshape(-1,2)
                attrs["TEXCOORD_0"]=accessor(uv,"TEXCOORD_0")
            primitives.append({"attributes":attrs,"material":material(rgb,authority,role),"mode":4})
        meshes.append({"name":name,"primitives":primitives,"extras":extras})
        nodes.append({"name":name,"mesh":len(meshes)-1})
    for b in sorted(candidate.get("buildings",[]),key=lambda b:b["source_id"]):
        if evidence_only:
            mesh=b.get("observed_roof_detail",{}).get("mesh",{})
            if mesh.get("triangles"):
                add("roof-evidence:"+b["source_id"],mesh,[(0,len(mesh["triangles"]),[150,150,150],"illustrative-neutral-roof")],
                    {"source_id":b["source_id"],"geometry_authority":mesh["authority"]})
            for edge in b.get("facade_support",[]):
                patch=edge.get("observed_patch",{})
                if patch.get("triangles"):
                    add("facade-evidence:"+b["source_id"]+":"+str(edge["ring"])+":"+str(edge["edge"]),patch,
                        [(0,len(patch["triangles"]),[185,178,166],"illustrative-neutral-wall")],
                        {"source_id":b["source_id"],"geometry_authority":patch["authority"]})
            continue
        shell=b.get("shell",{})
        completion=b.get("preview_completion",{})
        if b.get("status")=="historical-roof-withheld": continue
        alternative=completed_preview and completion.get("status")=="preview-candidate" and (b.get("status")!="inferred" or shell.get("status")!="candidate")
        if alternative: shell=completion["shell"]
        if not alternative and (b.get("status")!="inferred" or shell.get("status")!="candidate"): continue
        n=shell["roof_triangle_count"]; total=len(shell["triangles"])
        if not isinstance(n,int) or not 0<n<=total: raise ValueError("invalid shell groups")
        colour=b.get("roof_image_colour",{})
        rgb=[145,145,145]; authority="illustrative-neutral-roof"
        if colour.get("status")=="observed-image-colour" and colour.get("image_geometry")=="true-ortho":
            rgb=colour["median_srgb"]
            if len(rgb)!=3 or any(not isinstance(x,int) or not 0<=x<=255 for x in rgb): raise ValueError("invalid roof RGB")
            authority="observed-true-ortho-colour-not-albedo"
        groups=[(0,n,rgb,authority),(n,total,[185,178,166],"illustrative-neutral-wall-floor")]
        if material_ready:
            if total<2*n:raise ValueError("invalid building shell floor group")
            groups=[(0,n,rgb,authority,"building.roof"),(n,2*n,[185,178,166],"illustrative-neutral-floor","building.floor"),
                    (2*n,total,[185,178,166],"illustrative-neutral-facade","building.facade")]
        add("building:"+b["source_id"],shell,groups,
            {"source_id":b["source_id"],"geometry_authority":shell.get("authority"),"roof_kind":b.get("model",{}).get("kind"),"original_status":b.get("pre_temporal_status",b.get("status")),"candidate_status":b.get("status"),"selected_source":completion.get("source") if alternative else b.get("selected_source"),"temporal_selection":b.get("temporal_selection"),"completion_hypothesis":bool(alternative),"completion_method":completion.get("method") if alternative else None,"source_contributions":completion.get("source_contributions") if alternative else None,"source_residual_audit":completion.get("source_residual_audit") if alternative else None,**({"completed_facade_evidence":b["completed_facade_evidence"]} if material_ready and "completed_facade_evidence" in b else {})})
        if construction_preview:
            detail=b.get("roof_construction",{})
            if detail.get("status")=="candidate":
                geo=detail["geometry"]
                add("roof-edge:"+b["source_id"],geo,[(0,len(geo["triangles"]),rgb,authority,"building.roof")],
                    {"source_id":b["source_id"],"geometry_authority":detail["authority"],
                     "collision_policy":"presentation-only-original-shell-retained","footprint_reference":"unknown"})
            upstand=b.get("roof_upstands",{})
            if upstand.get("status")=="candidate":
                geo=upstand["geometry"]
                add("roof-upstand:"+b["source_id"],geo,[(0,len(geo["triangles"]),[145,145,145],"illustrative-neutral-upstand")],
                    {"source_id":b["source_id"],"geometry_authority":upstand["authority"],"collision_policy":"presentation-only-original-shell-retained"})
    for p in sorted([] if (evidence_only or completed_preview) else candidate.get("tree_profiles_3d",[]),key=lambda p:p["crown_id"]):
        if p.get("temporal_check",{}).get("status") in ("potential-change","unverified"): continue
        envelope=crown_envelope(p,crown_sides)
        if envelope is not None:
            add("crown:"+str(p["crown_id"]),envelope,[(0,len(envelope["triangles"]),[68,111,65],"illustrative-canopy-colour")],
                {"crown_id":p["crown_id"],"geometry_authority":envelope["authority"],"supported_slice_indices":envelope["supported_slice_indices"],"temporal_check":p.get("temporal_check")})
    if not meshes: raise ValueError("no exportable geometry")
    doc={"asset":{"version":"2.0","generator":"NWE experimental reconstruction scene"},
         "scene":0,"scenes":[{"nodes":list(range(len(nodes)))}],"nodes":nodes,
         "meshes":meshes,"materials":materials,"accessors":accessors,"bufferViews":views,
         "buffers":[{"byteLength":len(binary)}],
         "extras":{"status":"EXPERIMENT_ONLY","horizontal_crs":"EPSG:25832","vertical_datum":"NN2000",
                   "origin_enu_m":origin.tolist(),"axes":"X=east,Y=up,Z=-north","crown_sides":crown_sides,
                   "candidate_canonical_sha256":hashlib.sha256(canonical_bytes(candidate)).hexdigest(),
                   "triangle_count":count,"terrain_included":False,"diagnostic_only":True,"evidence_only":bool(evidence_only),"completed_preview":bool(completed_preview),**({"construction_preview":True} if construction_preview else {}),**({"material_contract":"nwe.semantic-metric-uv/1","uv_projection":"building-local-horizontal-roof-floor-and-vertical-facade","textures_embedded":False} if material_ready else {})}}
    payload=canonical_bytes(doc)
    payload+=b" "*((-len(payload))%4)
    return (struct.pack("<4sII",b"glTF",2,12+8+len(payload)+8+len(binary))+
            struct.pack("<I4s",len(payload),b"JSON")+payload+
            struct.pack("<I4s",len(binary),b"BIN\x00")+binary)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--crown-sides",type=int,choices=[6,12,24],default=12)
    parser.add_argument("--allow-diagnostic",action="store_true",help="Explicitly export proxy geometry from a hybrid candidate")
    parser.add_argument("--evidence-only",action="store_true",help="Export observed roof and facade mesh patches only; no generic shells or crowns")
    parser.add_argument("--material-ready",action="store_true",help="Export semantic building material slots and metric planar UV; no textures embedded")
    parser.add_argument("--completed-preview",action="store_true",help="Export closed experimental buildings, including explicit single-source alternatives; no floating patches")
    args=parser.parse_args()
    if args.output.exists(): raise ValueError("refusing to overwrite scene")
    candidate=json.loads(args.candidate.read_text(encoding="utf-8"))
    data=glb_bytes(candidate,crown_sides=args.crown_sides,allow_diagnostic=args.allow_diagnostic,evidence_only=args.evidence_only,completed_preview=args.completed_preview,material_ready=args.material_ready)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("xb") as stream: stream.write(data)
    print(json.dumps({"status":"EXPERIMENT_ONLY","bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}))

if __name__=="__main__": main()
