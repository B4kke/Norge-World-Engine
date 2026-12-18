"""Native classified ground TIN with explicit unsupported regions.

Delaunay in local metric XY, exact original XYZ at accepted vertices.
No raster quantization, extrapolation, synthetic Steiner points or claim
of constrained breakline triangulation. Source observations remain immutable.
"""
from __future__ import annotations
import numpy as np
from scipy.spatial import Delaunay, cKDTree, QhullError

_BARY_TOL = 1e-10


def _weights(triangulation, faces, points):
    transforms = triangulation.transform[faces]
    uv = np.einsum("nij,nj->ni", transforms[:, :2], points - transforms[:, 2])
    return np.column_stack((uv, 1 - uv.sum(axis=1)))


def _inside(weights):
    return ((weights >= -_BARY_TOL) & (weights <= 1 + _BARY_TOL)).all(axis=1)


class GroundTIN:
    def __init__(self,xyz,classification,*,max_edge_m=3.,spacing_factor=3.,
                 max_radius_m=2.,duplicate_tolerance_m=.15,max_points=500_000):
        p=np.asarray(xyz,dtype=np.float64);cls=np.asarray(classification)
        if p.ndim!=2 or p.shape[1]!=3 or cls.shape!=(len(p),):
            raise ValueError("invalid ground points")
        if not np.isfinite([max_edge_m,spacing_factor,max_radius_m,duplicate_tolerance_m]).all() or min(max_edge_m,spacing_factor,max_radius_m)<=0 or duplicate_tolerance_m<0:
            raise ValueError("invalid TIN parameters")
        p=p[(cls==2)&np.isfinite(p).all(axis=1)]
        if len(p)>max_points: raise ValueError("ground TIN point budget exceeded; partition without decimation")
        if len(p)<3: raise ValueError("insufficient ground points")
        p=p[np.lexsort((p[:,2],p[:,1],p[:,0]))]
        xy,starts,counts=np.unique(p[:,:2],axis=0,return_index=True,return_counts=True)
        # Retain an actual lower-median return, never fabricate its elevation.
        self.vertices=p[starts+(counts-1)//2].copy()
        conflict=(p[starts+counts-1,2]-p[starts,2])>duplicate_tolerance_m
        self.conflict=conflict
        self.origin=xy.min(axis=0)
        local=xy-self.origin
        if len(xy)<3 or np.linalg.matrix_rank(local-local.mean(axis=0))<2:
            raise ValueError("ground observations are collinear")
        try: self.delaunay=Delaunay(local)
        except QhullError as e: raise ValueError("ground triangulation failed") from e
        t=self.delaunay.simplices
        q=local[t]
        ab=q[:,1]-q[:,0];ac=q[:,2]-q[:,0]
        twice=ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
        edges=np.linalg.norm(q-np.roll(q,1,axis=1),axis=2)
        longest=edges.max(axis=1)
        radius=np.divide(np.prod(edges,axis=1),2*np.abs(twice),out=np.full(len(t),np.inf),where=np.abs(twice)>1e-12)
        # Four-neighbour median local spacing, not a nominal global density.
        # Use the smallest vertex spacing to avoid bridging dense/sparse seams.
        k=min(5,len(xy))
        dist,_=cKDTree(local).query(local,k=k,workers=1)
        spacing=np.median(dist[:,1:],axis=1)
        local_limit=spacing_factor*np.min(spacing[t],axis=1)
        bad_conflict=conflict[t].any(axis=1)
        bad_edge=(longest>max_edge_m)|(longest>local_limit)
        bad_radius=radius>max_radius_m
        bad_transform=~np.isfinite(self.delaunay.transform).all(axis=(1,2))
        self.accepted=~(bad_conflict|bad_edge|bad_radius|bad_transform|(np.abs(twice)<=1e-12))
        self.longest=longest;self.radius=radius
        faces=t[self.accepted].copy()
        reverse=twice[self.accepted]<0
        faces[reverse]=faces[reverse][:,[0,2,1]]
        # Canonical oriented faces: rotate smallest index to first, then sort.
        faces=np.take_along_axis(faces,(np.argmin(faces,axis=1)[:,None]+np.arange(3))%3,axis=1) if len(faces) else faces
        self.triangles=faces[np.lexsort((faces[:,2],faces[:,1],faces[:,0]))].astype(np.int32)
        self.report={"ground_returns":len(p),"unique_xy":len(xy),"duplicate_returns":len(p)-len(xy),
                     "conflicting_xy":int(conflict.sum()),"candidate_triangles":len(t),
                     "accepted_triangles":len(faces),"rejected_edge":int(bad_edge.sum()),
                     "rejected_radius":int(bad_radius.sum()),"rejected_conflict":int(bad_conflict.sum()),
                     "rejected_invalid_transform":int(bad_transform.sum()),
                     "unused_vertices":int(len(xy)-len(np.unique(faces))),
                     "covered_area_m2":float(np.abs(twice[self.accepted]).sum()/2),
                     "max_edge_m":max_edge_m,"spacing_factor":spacing_factor,"max_radius_m":max_radius_m,
                     "duplicate_tolerance_m":duplicate_tolerance_m,
                     "authority":"classified-ground-linear-interpolation-not-survey-accuracy"}

    def _resolve_boundary(self, local, simplex):
        """Follow only incident edges. A vertex can have a fan of rejected faces."""
        rejected = np.flatnonzero((simplex >= 0) & ~self.accepted[np.maximum(simplex, 0)])
        if not len(rejected):
            return
        tri = self.delaunay
        weights = _weights(tri, simplex[rejected], local[rejected])
        boundary = _inside(weights) & (abs(weights) <= _BARY_TOL).any(axis=1)
        for i in rejected[boundary]:
            pending = [simplex[i]]
            seen = {-1}
            while pending:
                face = pending.pop()
                if face in seen:
                    continue
                seen.add(face)
                w = _weights(tri, [face], local[i:i + 1])
                if not _inside(w)[0]:
                    continue
                if self.accepted[face]:
                    simplex[i] = face
                    break
                pending.extend(tri.neighbors[face, abs(w[0]) <= _BARY_TOL])

    def sample(self,xy):
        xy=np.asarray(xy,dtype=np.float64)
        if xy.ndim!=2 or xy.shape[1]!=2: raise ValueError("expected Nx2 query")
        z=np.full(len(xy),np.nan);edge=z.copy();radius=z.copy()
        valid=np.flatnonzero(np.isfinite(xy).all(axis=1))
        for start in range(0,len(valid),100_000):
            ids=valid[start:start+100_000]
            local=xy[ids]-self.origin
            simplex=self.delaunay.find_simplex(local)
            self._resolve_boundary(local, simplex)
            keep=(simplex>=0)&self.accepted[np.maximum(simplex,0)]
            ids,local,simplex=ids[keep],local[keep],simplex[keep]
            if not len(ids): continue
            weights = _weights(self.delaunay, simplex, local)
            ok = _inside(weights)
            ids,simplex,weights=ids[ok],simplex[ok],weights[ok]
            z[ids]=np.sum(self.vertices[self.delaunay.simplices[simplex],2]*weights,axis=1)
            edge[ids]=self.longest[simplex];radius[ids]=self.radius[simplex]
        return z,edge,radius

def spatial_holdout(xyz,classification,*,block_m=2.,**settings):
    """Same-source spatial holdout, not an independent surveyed checkpoint."""
    p=np.asarray(xyz,dtype=float);cls=np.asarray(classification)
    if p.ndim!=2 or p.shape[1]!=3 or cls.shape!=(len(p),) or not np.isfinite(block_m) or block_m<=0:
        raise ValueError("invalid holdout input")
    p=p[(cls==2)&np.isfinite(p).all(axis=1)]
    if not len(p): return {"status":"insufficient-ground"}
    block=np.floor((p[:,:2]-p[:,:2].min(axis=0))/block_m).astype(np.int64)
    test=(block[:,0]+2*block[:,1])%5==0
    if test.sum()<5 or (~test).sum()<3: return {"status":"insufficient-holdout","test_returns":int(test.sum())}
    try: tin=GroundTIN(p[~test],np.full((~test).sum(),2),**settings)
    except ValueError as e: return {"status":"unresolved-training-tin","reason":str(e)}
    pred,_,_=tin.sample(p[test,:2])
    ok=np.isfinite(pred);n=int(ok.sum())
    report={"status":"evaluated" if n else "no-supported-checkpoints","test_returns":int(test.sum()),
            "supported":n,"coverage":float(ok.mean()),"block_m":block_m,
            "authority":"same-source-spatial-holdout-not-survey-checkpoints"}
    if n:
        err=pred[ok]-p[test,2][ok]
        report.update(rmse_m=float(np.sqrt(np.mean(err**2))),bias_m=float(np.mean(err)),
                      absolute_p95_m=float(np.quantile(np.abs(err),.95)),max_absolute_m=float(np.max(np.abs(err))))
    return report


def sample_grid(tin,grid,*,reference=None,agreement_m=.35):
    """Sample TIN and independently compare against a reference, not blend."""
    if grid.width*grid.height>4_000_000 or not np.isfinite(agreement_m) or agreement_m<0:
        raise ValueError("invalid sampling budget/tolerance")
    z=np.full(grid.shape,np.nan);edge=z.copy();radius=z.copy()
    for r in range(0,grid.height,max(1,100_000//grid.width)):
        stop=min(grid.height,r+max(1,100_000//grid.width))
        rr,cc=np.mgrid[r:stop,0:grid.width]
        xy=np.column_stack((grid.west+(cc.ravel()+.5)*grid.cell,grid.north-(rr.ravel()+.5)*grid.cell))
        a,b,c=tin.sample(xy)
        z[r:stop]=a.reshape(rr.shape);edge[r:stop]=b.reshape(rr.shape);radius[r:stop]=c.reshape(rr.shape)
    grids={"tin_height":z,"tin_max_edge":edge,"tin_circumradius":radius}
    report={"supported_cells":int(np.isfinite(z).sum()),"total_cells":z.size,
            "support_fraction":float(np.isfinite(z).mean())}
    if reference is not None:
        ref=np.asarray(reference,dtype=float)
        if ref.shape!=grid.shape: raise ValueError("unaligned reference")
        overlap=np.isfinite(ref)&np.isfinite(z)
        delta=np.where(overlap,z-ref,np.nan)
        conflict=overlap&(np.abs(delta)>agreement_m)
        grids.update(tin_reference_delta=delta,tin_reference_conflict=conflict)
        report.update(reference_overlap_cells=int(overlap.sum()),reference_conflict_cells=int(conflict.sum()),
                      agreement_tolerance_m=agreement_m)
        if overlap.any():
            report.update(reference_rmse_m=float(np.sqrt(np.mean(delta[overlap]**2))),
                          reference_bias_m=float(np.mean(delta[overlap])))
    return grids,report

def main():
    import argparse,json,hashlib
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .canonical import canonical_bytes
    from .reconstruction_cli import digest,write_grid_artifacts
    from .reconstruction_grid import Grid
    from .reconstruction_ingest import read_las_tile,align_raster
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--max-edge-m",type=float,default=3.)
    parser.add_argument("--max-radius-m",type=float,default=2.)
    parser.add_argument("--spacing-factor",type=float,default=3.)
    parser.add_argument("--holdout-block-m",type=float,default=2.)
    args=parser.parse_args()
    if args.output.exists(): raise ValueError("refusing to overwrite TIN output")
    manifest=json.loads(args.manifest.read_text(encoding="utf-8"))
    if manifest.get("horizontal_crs")!="EPSG:25832" or manifest.get("vertical_datum")!="NN2000":
        raise ValueError("explicit EPSG:25832 / NN2000 required")
    grid=Grid(**manifest["grid"])
    if grid.width*grid.height>4_000_000: raise ValueError("partition grid before TIN")
    def source_path(name):
        source=manifest["sources"][name]
        if source.get("vertical_datum")!="NN2000" or source.get("horizontal_crs") not in ("EPSG:25832","EPSG:25833"):
            raise ValueError("invalid source CRS/datum")
        if not all(isinstance(source.get(k),str) and source[k].strip() for k in ("dataset","snapshot","license","attribution","sha256")):
            raise ValueError("source provenance incomplete")
        p=(args.manifest.parent/source["path"]).resolve()
        if digest(p)!=source["sha256"]: raise ValueError("source digest mismatch")
        return p,source
    path,source=source_path("lidar")
    if path.suffix.lower() in (".las",".laz"):
        xyz,cls,ingestion=read_las_tile(path,grid,source)
    elif path.suffix.lower()==".npz" and source["horizontal_crs"]=="EPSG:25832":
        with np.load(path,allow_pickle=False) as data: xyz,cls=data["xyz"],data["classification"]
        if xyz.ndim!=2 or xyz.shape[1]!=3 or cls.shape!=(len(xyz),) or len(xyz)>8_000_000:
            raise ValueError("invalid normalized point source")
        keep=(xyz[:,0]>=grid.west)&(xyz[:,0]<grid.west+grid.width*grid.cell)&(xyz[:,1]<=grid.north)&(xyz[:,1]>grid.north-grid.height*grid.cell)
        xyz,cls=xyz[keep],cls[keep]
        ingestion={"tile_points":len(xyz),"horizontal_transform":"identity"}
    else: raise ValueError("unsupported ground point format")
    settings=dict(max_edge_m=args.max_edge_m,max_radius_m=args.max_radius_m,spacing_factor=args.spacing_factor)
    tin=GroundTIN(xyz,cls,**settings)
    validation=spatial_holdout(xyz,cls,block_m=args.holdout_block_m,**settings)
    reference=None;reference_report=None
    if "dtm" in manifest["sources"]:
        refpath,refsource=source_path("dtm")
        # Explicit choice; no inferred resampling policy.
        reference,normalization=align_raster(refpath,grid,refsource)
        reference_report={"source":refsource,"normalization":normalization}
    grids,coverage=sample_grid(tin,grid,reference=reference)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as tmp:
        staging=Path(tmp)/"tin";staging.mkdir()
        np.savez_compressed(staging/"tin.npz",vertices=tin.vertices,triangles=tin.triangles,
                            conflicting_vertices=tin.conflict)
        artifacts=write_grid_artifacts(staging/"grids",grids)
        report={"status":"EXPERIMENT_ONLY","schema":"nwe.ground-tin/0.1","grid":grid.__dict__,
                "horizontal_crs":"EPSG:25832","vertical_datum":"NN2000","source":source,
                "ingestion":ingestion,"geometry":tin.report,"holdout":validation,"coverage":coverage,
                "reference":reference_report,"grid_artifacts":artifacts,
                "mesh_sha256":digest(staging/"tin.npz"),"mesh_bytes":(staging/"tin.npz").stat().st_size}
        (staging/"report.json").write_bytes(canonical_bytes(report))
        staging.rename(args.output)
    print(json.dumps(report))

if __name__=="__main__": main()
