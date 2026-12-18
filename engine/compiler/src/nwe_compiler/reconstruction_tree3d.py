"""3D crown descriptors from classified returns, not botanical identification.

Raw returns are attributed only where the watershed contains an accepted
crown and ground is valid. No nearest-tree assignment across missing data.
"""
from __future__ import annotations
import numpy as np

def tree_profiles(grid, xyz, classification, ground, labels, crowns, *, ground_inferred_mask=None,inferred_canopy_mask=None):
    xyz=np.asarray(xyz,dtype=np.float64); cls=np.asarray(classification)
    g=np.asarray(ground,dtype=float); labels=np.asarray(labels)
    if xyz.ndim!=2 or xyz.shape[1]!=3 or cls.shape!=(len(xyz),):
        raise ValueError("invalid point data")
    if g.shape!=grid.shape or labels.shape!=grid.shape or labels.dtype.kind not in "iu":
        raise ValueError("unaligned crown labels")
    inferred=np.zeros(grid.shape,bool) if ground_inferred_mask is None else np.asarray(ground_inferred_mask,dtype=bool)
    if inferred.shape!=grid.shape: raise ValueError("unaligned inferred ground mask")
    if len(xyz)>8_000_000: raise ValueError("point budget exceeded")
    ids={int(c["crown_id"]):c for c in crowns}
    if len(ids)!=len(crowns) or any(i<=0 for i in ids): raise ValueError("invalid crown ids")
    classified=np.isin(cls,[3,4,5])
    extra=np.zeros(len(xyz),bool) if inferred_canopy_mask is None else np.asarray(inferred_canopy_mask,dtype=bool)
    if extra.shape!=cls.shape or np.any(extra&~np.isin(cls,[0,1])): raise ValueError("invalid inferred canopy mask")
    keep=np.isfinite(xyz).all(axis=1)&(classified|extra)
    xyz,extra=xyz[keep],extra[keep]
    c=np.floor((xyz[:,0]-grid.west)/grid.cell).astype(int)
    r=np.floor((grid.north-xyz[:,1])/grid.cell).astype(int)
    inside=(r>=0)&(r<grid.height)&(c>=0)&(c<grid.width)
    xyz,r,c,extra=xyz[inside],r[inside],c[inside],extra[inside]
    h=xyz[:,2]-g[r,c]; assigned=labels[r,c]; inferred_returns=inferred[r,c]
    valid=np.isfinite(h)&(h>=.25)&(h<=60)&(assigned>0)
    xyz,h,assigned=xyz[valid],h[valid],assigned[valid]
    inferred_returns=inferred_returns[valid];extra=extra[valid]
    order=np.lexsort((xyz[:,2],xyz[:,1],xyz[:,0],assigned))
    xyz,h,assigned=xyz[order],h[order],assigned[order]
    inferred_returns=inferred_returns[order];extra=extra[order]
    unique,start,n=np.unique(assigned,return_index=True,return_counts=True)
    ranges={int(i):(j,j+k) for i,j,k in zip(unique,start,n)}
    result=[]
    for ident,crown in sorted(ids.items()):
        lo,hi=ranges.get(ident,(0,0)); p=xyz[lo:hi]; z=h[lo:hi]
        record={"crown_id":ident,"raw_vegetation_returns":len(p),"classified_vegetation_returns":int(len(p)-extra[lo:hi].sum()),"inferred_canopy_returns":int(extra[lo:hi].sum()),"returns_over_inferred_ground":int(inferred_returns[lo:hi].sum()),"status":"insufficient-3d-support",
                "authority":"geometric-canopy-hypothesis-not-semantic-class-or-species" if extra[lo:hi].any() else "classified-return-shape-not-species-or-surveyed-stem"}
        if len(p)<8:
            record["reason"]="fewer-than-eight-eligible-returns"
            result.append(record);continue
        apex=np.asarray(crown["apex_xy"]); xy=p[:,:2]-apex
        ac=int(np.floor((apex[0]-grid.west)/grid.cell));ar=int(np.floor((grid.north-apex[1])/grid.cell))
        anchor=float(g[ar,ac]) if 0<=ar<grid.height and 0<=ac<grid.width and np.isfinite(g[ar,ac]) else None
        height=float(np.quantile(z,.98))
        if height<2.5:
            result.append(record);continue
        # Horizontal crown dimensions can be supported even when airborne
        # returns only see the upper canopy. Do not require trunk returns.
        upper=z>=max(2.5,height*.55)
        q=p[upper,:2]; footprint=None
        if len(q)>=8:
            center=np.median(q,axis=0);delta=q-center
            radius=np.linalg.norm(delta,axis=1)
            cov=delta.T@delta/len(q)
            eig,vec=np.linalg.eigh(cov);axis=vec[:,1]
            quadrants=len(np.unique((delta[:,0]>=0).astype(int)+2*(delta[:,1]>=0)))
            spread=float(np.quantile(radius,.9))
            if quadrants>=3 and eig[0]>.025 and spread>=.4:
                footprint={"center_xy":center.tolist(),"radius_major_m":spread,
                           "radius_minor_m":float(spread*np.clip(np.sqrt(eig[0]/eig[1]),.25,1)),
                           "azimuth_deg":float(np.degrees(np.arctan2(axis[0],axis[1]))%180),
                           "returns":int(len(q)),"support_quadrants":int(quadrants),
                           "authority":"upper-return-horizontal-extent-not-full-crown"}
        # Equal relative height slices; keep unsupported slices explicit.
        bins=np.minimum(9,np.floor(z/height*10).astype(int))
        sections=[]
        for i in range(10):
            selected=bins==i
            q=xy[selected]
            item={"relative_height_range":[i/10,(i+1)/10],"returns":len(q)}
            if len(q)>=8:
                center=np.median(q,axis=0)
                delta=q-center
                radius=np.linalg.norm(delta,axis=1)
                # Robust covariance of central 90% to reduce outlier influence.
                central=delta[radius<=np.quantile(radius,.9)]
                cov=central.T@central/max(1,len(central))
                eig,vec=np.linalg.eigh(cov);axis=vec[:,1]
                item.update(center_offset_m=center.tolist(),
                            relative_z_median_m=float(np.median(z[selected])),
                            absolute_z_median_m=float(np.median(p[selected,2])),
                            radius_p90_m=float(np.quantile(radius,.9)),
                            principal_spread_m=np.sqrt(np.maximum(eig[::-1],0)).tolist(),
                            major_axis_azimuth_deg=float(np.degrees(np.arctan2(axis[0],axis[1]))%180),
                            support_quadrants=int(len(np.unique((delta[:,0]>=0).astype(int)+2*(delta[:,1]>=0)))))
            sections.append(item)
        supported=[s for s in sections if "radius_p90_m" in s]
        # Narrow consistent lower columns can be stem hypotheses; sparse
        # airborne returns often contain no trunk. Do not invent a DBH.
        lower=[]
        for i in range(3):
            q=sections[i]
            if q.get("radius_p90_m",99)<=.55 and q.get("support_quadrants",0)>=3:
                lower.append(q)
        stem=None
        if len(lower)==3:
            centers=np.array([s["center_offset_m"] for s in lower])
            center=np.median(centers,axis=0)
            drift=float(np.max(np.linalg.norm(centers-center,axis=1)))
            if drift<=.35:
                stem={"xy":(apex+center).tolist(),"max_center_drift_m":drift,
                      "status":"narrow-lower-column-hypothesis","dbh_m":None}
        middle=[s["radius_p90_m"] for s in sections[4:7] if "radius_p90_m" in s]
        upper=[s["radius_p90_m"] for s in sections[7:9] if "radius_p90_m" in s]
        taper=None
        if len(middle)>=2 and len(upper)>=2 and np.median(middle)>.1:
            taper=float(np.median(upper)/np.median(middle))
        record.update(status="profiled" if len(p)>=40 and len(supported)>=4 else "partial-profile",
                      horizontal_crown_support=footprint,
                      apex_xy=apex.tolist(),anchor_ground_z_m=anchor,
                      anchor_ground_inferred=bool(inferred[ar,ac]) if anchor is not None else None,
                      height_p98_m=height, height_p50_m=float(np.median(z)),
                      height_p10_m=float(np.quantile(z,.1)),
                      returns_per_m2=float(len(p)/max(crown["area_m2"],.01)),
                      supported_slices=len(supported),sections=sections,
                      upper_to_middle_radius_ratio=taper,stem_candidate=stem,
                      species=None, touches_tile_edge=bool(crown.get("touches_tile_edge",False)))
        result.append(record)
    return result
