import argparse,json,hashlib,zipfile,time
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from shapely.geometry import shape
from shapely import contains_xy
from nwe_compiler.reconstruction_grid import Grid
from nwe_compiler.reconstruction_ingest import read_las_tile,align_raster
from nwe_compiler.reconstruction_release_layers import extract_release_layers
from nwe_compiler.reconstruction_release_building_probe import source_record
from ramstad_review import read_evidence,square_bbox,xy_points
from photo_first_surface import native_mesh,write_ply

def main():
    p=argparse.ArgumentParser();p.add_argument("--evidence",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();start=time.perf_counter()
    prior,sample,features,records=read_evidence(a.evidence)
    with a.archive.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
    if sha!=prior["archive_sha256"]:raise ValueError("release mismatch")
    grid=Grid(**sample["grid"])
    w,s,e,n=square_bbox([xy for f in features.values() for xy in xy_points(f)],margin=8.,minimum=100.)
    # The reference review's square includes context beyond the earlier
    # reconstruction grid. Expand only the ingestion grid on its original
    # 0.2 m lattice; the release reader does not extrapolate observations.
    import math
    gw=min(grid.west,grid.west+math.floor((w-grid.west)/grid.cell)*grid.cell)
    gn=max(grid.north,grid.north+math.ceil((n-grid.north)/grid.cell)*grid.cell)
    ge=max(e,grid.west+grid.width*grid.cell)
    gs=min(s,grid.north-grid.height*grid.cell)
    width=math.ceil((ge-gw)/grid.cell);height=math.ceil((gn-gs)/grid.cell)
    if max(width,height)>3000:raise ValueError("expanded source window budget")
    grid=Grid(west=gw,north=gn,cell=grid.cell,width=width,height=height)
    output=a.output;output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp,zipfile.ZipFile(a.archive) as z:
        m,files=extract_release_layers(z,Path(tmp))
        def src(k):return source_record(k,m["layers"][k],files[k])
        photo=sample["photo"];xyz,cls,info=read_las_tile(files[photo],grid,src(photo))
        keep=(xyz[:,0]>=w)&(xyz[:,0]<=e)&(xyz[:,1]>=s)&(xyz[:,1]<=n)
        raw=xyz[keep];cls=cls[keep]
        if not len(raw):raise ValueError("empty photo window")
        origin=np.array([w,s,np.floor(raw[:,2].min())])
        write_ply(output/"photo-2022-original-returns.ply",raw,np.empty((0,3),int),origin)
        # Source-noise exclusion only, not a roof/ground classification.
        eligible=~np.isin(cls,[7,18]);v,t,stats=native_mesh(raw[eligible])
        write_ply(output/"photo-2022-open-surface.ply",v,t,origin)
        rows=[]
        for ident,f in sorted(features.items()):
            poly=shape(f["geometry"])
            # OSM used AFTER surface construction, solely to report support.
            inside=contains_xy(poly,raw[:,0],raw[:,1])
            vertex_inside=contains_xy(poly,v[:,0],v[:,1])
            cent=v[t,:2].mean(axis=1)
            tri_inside=contains_xy(poly,cent[:,0],cent[:,1])
            zraw=raw[inside,2]
            row={"source_id":ident,"previous_exported":records[ident]["exported"],
                 "raw_returns":int(inside.sum()),"mesh_vertices_inside":int(vertex_inside.sum()),
                 "triangle_centers_inside":int(tri_inside.sum()),
                 "raw_z_p05_p50_p95_m":np.quantile(zraw,[.05,.5,.95]).tolist() if len(zraw) else None}
            rows.append(row)
            print("PHOTO_FIRST_BUILDING",json.dumps(row),flush=True)
        history=[]
        for k in ("lidar-416","lidar-417"):
            if k not in files:continue
            p,c,_=read_las_tile(files[k],grid,src(k))
            p=p[(p[:,0]>=w)&(p[:,0]<=e)&(p[:,1]>=s)&(p[:,1]<=n)]
            write_ply(output/(k+"-2015-original-returns.ply"),p,np.empty((0,3),int),origin)
            history.append({"source":src(k),"points":len(p),"role":"separate-historical-reference"})
        report={"source_run":49934374741,"archive_sha256":sha,"osm_sha256":prior["osm"]["raw_sha256"],
                "source":src(photo),"source_ingest":info,"origin_xyz_epsg25832_nn2000":origin.tolist(),
                "bounds_epsg25832":[w,s,e,n],"mesh":stats,"buildings":rows,"historical":history,
                "fkb":"separate live WMS reference only; no imported coordinates","canonical_geometry_modified":False,
                "seconds":time.perf_counter()-start}
    (output/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print("PHOTO_FIRST_SUMMARY",json.dumps({"mesh":stats,"seconds":report["seconds"],"buildings":len(rows)}),flush=True)
if __name__=="__main__":main()
