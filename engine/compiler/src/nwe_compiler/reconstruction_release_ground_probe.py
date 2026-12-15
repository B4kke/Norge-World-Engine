"""Real-source terrain probe; no synthetic building footprints or promotion."""
from pathlib import Path,PurePosixPath
from tempfile import TemporaryDirectory
import argparse,json,zipfile,hashlib
import numpy as np
import rasterio
from rasterio.windows import Window
from .reconstruction_grid import Grid,lidar_layers,grid_points,relative_height
from .reconstruction_ingest import read_las_tile,align_raster,NoTileCoverage
from .reconstruction_ground_fusion import ground_fusion
from .reconstruction_ground_conflict import conflict_ground_preview
from .reconstruction_ground_audit import audit_ground_pairs,audit_points_against_raster

def probe(path):
    with TemporaryDirectory() as tmp,zipfile.ZipFile(path) as z:
        root=Path(tmp)
        manifests=[i for i in z.infolist() if PurePosixPath(i.filename).name=="manifest.json"]
        if len(manifests)!=1 or manifests[0].file_size>1_000_000:raise ValueError("expected one source manifest")
        m=json.loads(z.read(manifests[0]));prefix=PurePosixPath(manifests[0].filename).parent
        files={}
        for key,layer in m["layers"].items():
            c=layer.get("coverage")
            if c is None:continue
            name=c["file"]
            if Path(name).name!=name or ":" in name or "\\" in name:raise ValueError("invalid layer path")
            info=z.getinfo(str(prefix/name))
            if info.file_size!=c["byte_size"] or info.file_size>1_000_000_000:raise ValueError("layer size mismatch")
            target=root/name
            with z.open(info) as src,target.open("xb") as dst:
                while chunk:=src.read(1024*1024):dst.write(chunk)
            with target.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
            if sha!=c["sha256"]:raise ValueError("layer digest mismatch")
            files[key]=target
        # Select samples by actual secondary-DTM coverage, not location IDs.
        # 100m square at 20cm; no claim of full area reconstruction.
        with rasterio.open(files["dtm-5pkt"]) as ds:
            if tuple(ds.res)!=(.25,.25):raise ValueError("unexpected delivered grid")
            blocks=[]
            for row in range(0,ds.height-399,400):
                for col in range(0,ds.width-399,400):
                    a=ds.read(1,window=Window(col,row,400,400),masked=True)
                    count=int(np.isfinite(a.compressed()).sum())
                    west,north=ds.transform*(col,row)
                    blocks.append((count,west,north))
        selected=[("maximum-secondary-coverage",max(blocks)),("minimum-secondary-coverage",min(blocks))]
        report={"archive":path.name,"verified_members":len(files),"samples":[],"authority":"actual-input-terrain-probe-not-building-reconstruction"}
        source={"horizontal_crs":"EPSG:25832","vertical_datum":m["vertical_datum"],"alignment":"nearest"}
        for label,(_,west,north) in selected:
            grid=Grid(west,north,.2,500,500)
            rasters={}
            for key in ("dtm-2pkt","dom-2pkt","dtm-5pkt","dom-5pkt"):
                try:rasters[key]=align_raster(files[key],grid,source)[0]
                except NoTileCoverage:rasters[key]=np.full(grid.shape,np.nan)
            lidar={};photos={};counts={};point_audit={};raw_ground={}
            # Read the delivered raster on its own grid for original-XY
            # comparisons: no nearest-neighbour upsampling before sampling.
            native_grid=Grid(west,north,.25,400,400)
            native={}
            for key in ('dtm-2pkt','dtm-5pkt'):
                try:native[key]=align_raster(files[key],native_grid,source)[0]
                except NoTileCoverage:native[key]=np.full(native_grid.shape,np.nan)
            for key,p in files.items():
                if not key.startswith(("lidar-","photo-")):continue
                try:xyz,cls,_=read_las_tile(p,grid,source)
                except NoTileCoverage:
                    counts[key]=0
                    continue
                counts[key]=len(xyz)
                if key.startswith("lidar-"):
                    lidar[key]=lidar_layers(grid,xyz,cls,min_count=1)["ground"]
                    raw_ground[key]=xyz[cls==2]
                    point_audit[key]={k:audit_points_against_raster(native_grid,a,xyz[cls==2]) for k,a in native.items()}
                else:
                    photos[key]=grid_points(grid,xyz[~np.isin(cls,[7,18])],quantile=.9)[0]
                    point_audit[key]={k:audit_points_against_raster(native_grid,a,xyz[~np.isin(cls,[7,18])]) for k,a in native.items()}
            primary={"dtm":rasters["dtm-2pkt"],"lidar":lidar.get("lidar-416",np.full(grid.shape,np.nan))}
            extra={"roof_dtm_secondary":rasters["dtm-5pkt"]}
            if "lidar-417" in lidar:extra["roof_lidar_secondary"]=lidar["lidar-417"]
            roles={k:("dtm" if "dtm" in k else "lidar") for k in (*primary,*extra)}
            # Original raster resolution unknown: use equal conservative
            # selection scales for both raster packages, not independent
            # measurement accuracy claims. LiDAR uses nominal support.
            scales={k:1. for k in roles}
            scales["lidar"]=1.2/np.sqrt(2)
            if "roof_lidar_secondary" in extra:scales["roof_lidar_secondary"]=1.2/np.sqrt(5)
            result,old,stats=ground_fusion(grid,primary,extra,scales,roles)
            _,_,_,conflict_preview=conflict_ground_preview(grid,result,{k:v for k,v in rasters.items() if k.startswith("dtm-")},raw_ground)
            pair_audit=audit_ground_pairs(grid,{**primary,**extra},conflict_mask=result["conflict"])
            heights={}
            for key,surface in {**{k:v for k,v in rasters.items() if k.startswith("dom-")},**photos}.items():
                h,negative=relative_height(result["height"],surface)
                finite=np.isfinite(h)
                heights[key]={"valid_cells":int(finite.sum()),"above_2m_cells":int((h>2).sum()),
                              "negative_cells":int(negative.sum()),"max_height_m":float(np.nanmax(h)) if finite.any() else None}
            report["samples"].append({"label":label,"grid":grid.__dict__,"actual_point_counts":counts,
                "ground_fusion":stats,"relative_surface_heights":heights,"ground_pair_audit":pair_audit,"original_xy_audit":point_audit,"raw_supported_conflict_preview":conflict_preview})
        return report

def main():
    p=argparse.ArgumentParser();p.add_argument("archives",nargs="+",type=Path);p.add_argument("--output",required=True,type=Path);a=p.parse_args()
    report={"schema":"nwe.real-source-ground-probe/1","status":"EXPERIMENT_ONLY","areas":[probe(z) for z in a.archives]}
    a.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    for area in report["areas"]:
        for sample in area["samples"]:
            summary={**sample,"ground_pair_audit":{k:{kk:vv for kk,vv in v.items() if kk!="blocks_10m"} for k,v in sample["ground_pair_audit"]["pairs"].items()}}
            print("GROUND_PROBE",json.dumps({"archive":area["archive"],**summary},allow_nan=False))
if __name__=="__main__":main()
