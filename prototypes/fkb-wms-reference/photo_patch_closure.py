"""Experimental terrain-closed observed surface, not surveyed building walls.

Retain exact source triangles. Report any exclusions at pinched boundaries. Unmapped interior holes
remain explicit vertical voids in the diagnostic volume, never silently capped.
Only a simple single-boundary surface can qualify for further building review.
"""
import numpy as np
from shapely import polygons,area,intersection,union_all
from shapely.geometry import Polygon
from photo_surface_patches import face_components

def edge_audit(t):
    e=np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]))
    keys=np.sort(e,axis=1)
    unique,inv,counts=np.unique(keys,axis=0,return_inverse=True,return_counts=True)
    sign=np.where(e[:,0]<e[:,1],1,-1)
    balance=np.bincount(inv,weights=sign,minlength=len(unique))
    return unique,counts,balance,e[counts[inv]==1]

def trim_pinches(t, core, projected):
    """Keep one edge-connected fan per pinch, without adding or moving vertices."""
    active=np.arange(len(t))
    for _ in range(8):
        current=t[active]
        labels,boundary,_=face_components(current)
        if labels.max()>0:
            main=np.argmax(np.bincount(labels,weights=core[active]))
            active=active[labels==main]
            continue
        pinches=np.flatnonzero(np.bincount(boundary.ravel())>2)
        if not len(pinches):
            return active
        keep=np.ones(len(current),bool)
        for vertex in pinches:
            incident=np.flatnonzero((current==vertex).any(axis=1))
            fans,_,_=face_components(current[incident])
            scores=np.bincount(fans,weights=projected[active[incident]])
            keep[incident[fans!=np.argmax(scores)]]=False
        if not keep.any() or keep.all():
            break
        active=active[keep]
    return None

def close_patch(v,t,ground,footprint,*,min_coverage=.85):
    """No fit, no fill, no roof movement. Ground sampled at every roof vertex."""
    report={"status":"unresolved","authority":"observed-top-inferred-vertical-envelope-not-surveyed-walls",
            "canonical_geometry_modified":False,"collision_admitted":False}
    def reject(reason):return None,None,{**report,"reason":reason}
    v=np.asarray(v,float);t=np.asarray(t,int);ground=np.asarray(ground,float)
    if not len(t):return reject("empty-patch")
    if v.ndim!=2 or v.shape[1]!=3 or t.ndim!=2 or t.shape[1]!=3 or ground.shape!=(len(v),):
        raise ValueError("invalid arrays")
    if not np.isfinite(v).all() or np.any(t<0) or np.any(t>=len(v)):raise ValueError("invalid mesh")
    # Work in a local XY frame for robust polygon operations and volume.
    origin=np.r_[footprint.centroid.coords[0],0.]
    from shapely.affinity import translate
    poly=translate(footprint,xoff=-origin[0],yoff=-origin[1])
    xy=v[:,:2]-origin[:2]
    geom=polygons(xy[t])
    labels,_,_=face_components(t)
    core=area(intersection(geom,poly))
    scores=np.bincount(labels,weights=core)
    dominant=int(np.argmax(scores));take=labels==dominant
    coverage=float(scores[dominant]/poly.area)
    report.update(core_coverage=coverage,input_faces=len(t),retained_top_faces=int(take.sum()),
                  separate_component_faces=int((~take).sum()),minimum_core_coverage=min_coverage)
    if coverage<min_coverage:return reject("insufficient-dominant-observed-area")
    t=t[take].copy()
    ids=np.unique(t.ravel());remap=np.full(len(v),-1,int);remap[ids]=np.arange(len(ids))
    top=v[ids].copy();g=ground[ids];t=remap[t];n=len(top)
    if not np.isfinite(g).all() or np.min(top[:,2]-g)<1.8:return reject("invalid-foundation-support")
    p=top[t,:2]-origin[:2];cross=(p[:,1,0]-p[:,0,0])*(p[:,2,1]-p[:,0,1])-(p[:,1,1]-p[:,0,1])*(p[:,2,0]-p[:,0,0])
    if np.any(np.abs(cross)<1e-10):return reject("degenerate-top-face")
    flip=cross<0;t[flip]=t[flip][:,[0,2,1]]
    union=union_all(polygons(top[t,:2]-origin[:2]))
    if not isinstance(union,Polygon) or not union.is_valid:return reject("non-simple-projected-patch")
    projected=float(np.abs(cross).sum()/2)
    if abs(projected-union.area)>1e-7*max(1.,projected):return reject("overlapping-top-faces")
    holes=[Polygon(r) for r in union.interiors]
    # Actual mapped courtyards are not verified roof voids. Keep all
    # interior gaps visible as diagnostic voids and classify accordingly.
    report.update(projected_area_m2=projected,interior_voids=len(holes),
                  interior_void_area_m2=float(sum(h.area for h in holes)),
                  largest_void_area_m2=float(max([h.area for h in holes],default=0.)),
                  exterior_area_m2=float(union.difference(poly).area))
    _,counts,balance,boundary=edge_audit(t)
    if np.any(counts>2) or np.any(balance[counts==2]!=0):return reject("invalid-top-edge-incidence")
    # Each boundary vertex must have one entering and one leaving edge.
    if not len(boundary):return reject("no-open-boundary")
    incoming=np.bincount(boundary[:,1],minlength=n);outgoing=np.bincount(boundary[:,0],minlength=n)
    if np.any(incoming!=outgoing):return reject("unbalanced-boundary")
    if np.any(incoming>1):
        active=trim_pinches(t,core[take],np.abs(cross)/2)
        if active is None:return reject("pinched-boundary")
        excluded=np.ones(len(t),bool)
        excluded[active]=False
        # Re-run all gates on the subset. No welding, gap filling or lower coverage floor.
        verts,faces,result=close_patch(top,t[active],g,footprint,min_coverage=min_coverage)
        result.update(input_faces=len(take),separate_component_faces=int((~take).sum()),
                      original_core_coverage=coverage,original_reason="pinched-boundary",
                      excluded_source_faces=np.flatnonzero(take)[excluded].tolist(),
                      excluded_projected_m2=float(np.abs(cross[excluded]).sum()/2),
                      building_review_eligible=False,review_reason="trimmed-pinched-boundary")
        return verts,faces,result
    bottom=top.copy();bottom[:,2]=g
    verts=np.vstack((top,bottom))
    a,b=boundary.T
    # Upper faces point up; the lower faces point down. Vertical walls
    # reverse the top boundary edge, including inner void boundaries.
    wall=np.vstack((np.column_stack((b,a,a+n)),np.column_stack((b,a+n,b+n))))
    faces=np.vstack((t,t[:,[0,2,1]]+n,wall))
    _,counts,balance,_=edge_audit(faces)
    if not np.all(counts==2) or np.any(balance!=0):return reject("closure-edge-audit-failed")
    components,_,_=face_components(faces)
    if len(np.unique(components))!=1:return reject("disconnected-closed-envelope")
    # Check vertex links: closed manifold needs one connected cycle per
    # vertex, not just two faces per edge.
    links=[[] for _ in range(len(verts))]
    for a,b,c in faces:
        links[a].append((b,c));links[b].append((c,a));links[c].append((a,b))
    for pairs in links:
        adj={}
        for a,b in pairs:
            adj.setdefault(a,[]).append(b);adj.setdefault(b,[]).append(a)
        if not adj or any(len(q)!=2 for q in adj.values()):return reject("nonmanifold-vertex-link")
        seen=set();stack=[next(iter(adj))]
        while stack:
            k=stack.pop()
            if k in seen:continue
            seen.add(k);stack.extend(adj[k])
        if len(seen)!=len(adj):return reject("disconnected-vertex-link")
    local=verts-verts.mean(axis=0)
    tri=local[faces]
    volume=float(np.einsum("ij,ij->i",tri[:,0],np.cross(tri[:,1],tri[:,2])).sum()/6)
    # Independent integral of height above piecewise-linear DTM bottom.
    expected=float(np.sum(np.abs(cross)/2*(top[:,2]-g)[t].mean(axis=1)))
    if volume<=0 or abs(volume-expected)>1e-6*max(1.,expected):return reject("volume-integration-mismatch")
    report.update(status="closed-diagnostic-volume",closed_shell=True,watertight_edge_and_vertex_links=True,
                  roof_vertices_unchanged=True,top_faces=len(t),foundation_faces=len(t),wall_faces=len(wall),
                  vertices=len(verts),faces=len(faces),volume_m3=volume,integral_volume_m3=expected,
                  building_review_eligible=not holes,
                  review_reason="unmapped-interior-voids" if holes else "wall-position-and-roof-semantics-unverified")
    return verts,faces,report
