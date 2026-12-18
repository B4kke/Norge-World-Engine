"""Extract existing photo mesh faces, without refit or invented walls.

Map polygons are attribution/search hints only, not measured roof outlines.
An elevated surface can include trees, facade returns and attachments.
"""
import numpy as np
from shapely import intersects_xy,polygons,intersection,area
from shapely.geometry import Polygon
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

def read_ply(path,origin,*,max_vertices=1_500_000,max_faces=3_000_000):
    with path.open("rb") as f:
        header=[]
        for _ in range(32):
            line=f.readline(256)
            if not line:raise ValueError("truncated PLY header")
            header.append(line.decode("ascii").strip())
            if header[-1]=="end_header":break
        if header[:2]!=["ply","format binary_little_endian 1.0"] or header[-1]!="end_header":
            raise ValueError("unexpected PLY format")
        nv=int(next(x.split()[-1] for x in header if x.startswith("element vertex ")))
        nf=int(next(x.split()[-1] for x in header if x.startswith("element face ")))
        props=[x for x in header if x.startswith("property ")]
        if props!=["property float x","property float y","property float z","property list uchar int vertex_indices"]:
            raise ValueError("unexpected PLY properties")
        if not 0<=nv<=max_vertices or not 0<=nf<=max_faces:raise ValueError("PLY budget")
        v=np.fromfile(f,dtype="<f4",count=3*nv).reshape(-1,3).astype(float)+origin
        faces=np.fromfile(f,dtype=[("n","u1"),("ids","<i4",(3,))],count=nf)
        if len(v)!=nv or len(faces)!=nf or np.any(faces["n"]!=3) or f.read(1):raise ValueError("invalid PLY payload")
        t=faces["ids"].astype(np.int64)
        if not np.isfinite(v).all() or np.any(t<0) or np.any(t>=nv):raise ValueError("invalid geometry")
    return v,t

def photo_grid(bounds):
    """Use the complete photo extent for both extraction and closure."""
    from nwe_compiler.reconstruction_grid import Grid
    w,s,e,n=bounds
    cell=.2
    grid=Grid(west=w,north=n,cell=cell,width=int(np.ceil((e-w)/cell)),height=int(np.ceil((n-s)/cell)))
    if max(grid.shape)>3000:
        raise ValueError("grid budget")
    return grid

def terrain_at(vertices,grid,ground):
    if ground.shape!=grid.shape:raise ValueError("unaligned ground")
    col=np.floor((vertices[:,0]-grid.west)/grid.cell).astype(int)
    row=np.floor((grid.north-vertices[:,1])/grid.cell).astype(int)
    ok=(col>=0)&(col<grid.width)&(row>=0)&(row<grid.height)
    z=np.full(len(vertices),np.nan);z[ok]=ground[row[ok],col[ok]]
    return z

def face_components(t):
    """Use common edges, not corner-only touches, for connectivity."""
    if not len(t):return np.empty(0,int),np.empty((0,2),int),0
    edges=np.sort(np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])),axis=1)
    ids=np.tile(np.arange(len(t)),3)
    order=np.lexsort((ids,edges[:,1],edges[:,0]));edges,ids=edges[order],ids[order]
    _,starts,counts=np.unique(edges,axis=0,return_index=True,return_counts=True)
    if np.any(counts>2):raise ValueError("nonmanifold source mesh")
    pair=starts[counts==2];a,b=ids[pair],ids[pair+1]
    graph=coo_matrix((np.ones(2*len(a),bool),(np.r_[a,b],np.r_[b,a])),shape=(len(t),len(t))).tocsr()
    _,labels=connected_components(graph,directed=False)
    return labels,edges[starts[counts==1]],int(len(starts))

def missing_support(raw,relative,poly,v,t):
    """Audit original returns in uncovered footprint area, without changing selection."""
    from shapely import contains_xy,union_all
    inside=contains_xy(poly,raw[:,0],raw[:,1])
    xy=raw[inside,:2]
    missing=poly.difference(union_all(polygons(v[t,:2]))) if len(t) else poly
    h=relative[inside][contains_xy(missing,xy[:,0],xy[:,1])]
    finite=h[np.isfinite(h)]
    return dict(area_m2=float(missing.area),returns=len(h),unknown=len(h)-len(finite),
                at_or_below_1_8m=int((finite<=1.8).sum()),
                median_height_m=float(np.median(finite)) if len(finite) else None)

def extract_patch(v,t,relative,poly,neighbours=(),margin=.8):
    if not isinstance(poly,Polygon) or not poly.is_valid or poly.is_empty:raise ValueError("invalid map attribution polygon")
    # Preserve holes and exclude nearby mapped buildings. A face is used
    # only when its WHOLE projection is covered, not merely its centre.
    domain=Polygon(poly.exterior).buffer(margin)
    for ring in poly.interiors:domain=domain.difference(Polygon(ring))
    for other in neighbours:
        # Shared halo area belongs to neither building, except where it
        # intersects the original attribution polygon. Avoid first-wins
        # ownership and preserve the neighbour's own core plus .15m buffer.
        domain=domain.difference(other.buffer(max(margin,.15)).difference(poly))
        domain=domain.difference(other.buffer(.15))
    if domain.is_empty:return np.empty((0,3)),np.empty((0,3),int),{"status":"empty-attribution-domain","faces":0},np.empty(0,int)
    w,s,e,n=domain.bounds
    eps=1e-8  # numeric boundary only; no meaningful geometric expansion
    local=(v[:,0]>=w-eps)&(v[:,0]<=e+eps)&(v[:,1]>=s-eps)&(v[:,1]<=n+eps)
    face_ids=np.flatnonzero(local[t].all(axis=1))
    tri=t[face_ids]
    z=relative[tri]
    high=np.isfinite(z).all(axis=1)&(z>1.8).all(axis=1)&(z<100.).all(axis=1)
    from shapely import covers
    geom=polygons(v[tri,:2])
    covered=covers(domain.buffer(eps),geom)
    # Account for missing area before selecting faces. Keep missing terrain
    # distinct from finite samples outside the elevation range.
    candidate_core=area(intersection(geom,poly))
    known=np.isfinite(z).all(axis=1)
    rejected_area={
        "outside_attribution":float(candidate_core[~covered].sum()),
        "unknown_terrain":float(candidate_core[covered&~known].sum()),
        "outside_height_range":float(candidate_core[covered&known&~high].sum()),
        "without_candidate":max(0.,float(poly.area-candidate_core.sum())),
    }
    selected=high&covered
    face_ids=face_ids[selected];tri=tri[selected];geom=geom[selected]
    if not len(tri):return np.empty((0,3)),np.empty((0,3),int),{"status":"no-elevated-patch","faces":0,"rejected_core_m2":rejected_area},face_ids
    # Delaunay source is single-valued in XY: triangle interiors are
    # disjoint. Sum exact intersections rather than counting centres.
    a=np.asarray(area(geom),float)
    core=candidate_core[selected]
    labels,boundary,edge_count=face_components(tri)
    comp_area=np.bincount(labels,weights=core)
    counts=np.bincount(labels)
    ranked=np.argsort(-comp_area,kind="stable")
    used=np.unique(tri.ravel())
    remap=np.full(len(v),-1,int);remap[used]=np.arange(len(used))
    perimeter=float(np.linalg.norm(v[boundary[:,0],:2]-v[boundary[:,1],:2],axis=1).sum())
    report={"status":"elevated-observed-surface-patch","authority":"photo-surface-not-classified-roof",
            "faces":len(tri),"vertices":len(used),"components":len(counts),
            "component_faces":counts[ranked].tolist(),"component_core_area_m2":comp_area[ranked].tolist(),
            "core_covered_area_m2":float(core.sum()),"footprint_area_m2":float(poly.area),
            "core_coverage":float(core.sum()/poly.area),
            "largest_component_core_coverage":float(comp_area.max()/poly.area),
            "exterior_projected_area_m2":float((a-core).sum()),"projected_area_m2":float(a.sum()),
            "open_boundary_edges":len(boundary),"open_boundary_length_m":perimeter,
            "rejected_core_m2":rejected_area,"source_face_candidates":len(selected),"rejected_non_elevated_or_unknown":int((covered&~high).sum()),
            "closed_shell":False,"margin_m":margin}
    return v[used],remap[tri],report,face_ids

def svg_preview(v,t,poly,*,oblique=False,bounds=None):
    """Own-data rendering, no texture or map pixels. Fixed orthographic views."""
    if not len(t):return '<svg viewBox="0 0 512 512"><text x="30" y="50">No elevated surface</text></svg>'
    origin=np.r_[np.array(poly.centroid.coords[0]),float(v[:,2].min())]
    q=v-origin
    if oblique:
        # camera east/south/up; orthographic with depth sort
        right=np.array([.8,.6,0.]);up=np.array([-.36,.48,.8]);depth=np.cross(right,up)
        xy=np.column_stack((q@right,q@up));d=q@depth
    else:
        xy=q[:,:2];d=q[:,2]
    if bounds is not None and not oblique:
        lo=np.asarray(bounds[:2])-origin[:2];hi=np.asarray(bounds[2:])-origin[:2]
    else:lo=xy.min(axis=0);hi=xy.max(axis=0)
    span=max(float((hi-lo).max()),1.);scale=(512 if bounds is not None and not oblique else 460)/span;mid=(lo+hi)/2
    px=(xy-mid)*scale;px[:,0]+=256;px[:,1]=256-px[:,1]
    faces=v[t];norm=np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])
    norm/=np.maximum(1e-12,np.linalg.norm(norm,axis=1,keepdims=True))
    norm*=np.where(norm[:,2:3]<0,-1.,1.)
    shade=np.clip(norm@np.array([-.4,-.5,.768]),.05,1.)
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" fill="#f2f5f7"/>']
    for i in np.argsort(d[t].mean(axis=1),kind="stable"):
        rgb=tuple(map(int,np.clip(np.array([88,135,164])*(.55+.6*shade[i]),0,255)))
        pts=" ".join("%.2f,%.2f"%tuple(p) for p in px[t[i]])
        out.append(f'<polygon points="{pts}" fill="rgb{rgb}" stroke="rgb{rgb}" stroke-width=".28"/>')
    if not oblique:
        for ring in (poly.exterior,*poly.interiors):
            r=np.asarray(ring.coords)-origin[:2];r=(r-mid)*scale;r[:,0]+=256;r[:,1]=256-r[:,1]
            pts=" ".join("%.2f,%.2f"%tuple(p) for p in r)
            out.append(f'<polyline points="{pts}" fill="none" stroke="#b34d27" stroke-width="2" stroke-dasharray="5 3"/>')
    return "".join(out)+"</svg>"
