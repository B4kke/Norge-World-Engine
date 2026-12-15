"""Bounded local LAS/LAZ ingestion and explicitly authorized raster alignment.

No implicit vertical transformation. All input checksums are verified by the
caller. Retain source coordinates and point classifications, not inferred ones.
"""
from __future__ import annotations
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
from pyproj import CRS, Transformer

class NoTileCoverage(ValueError):
    """Valid source, but no usable measurements inside the requested tile."""


def normalized_crs(crs):
    if crs is None:raise ValueError("source has no CRS metadata")
    # GDAL may serialize an EPSG compound CRS with a legacy local
    # horizontal datum name; preserve the recognized EPSG authority.
    # In particular Rasterio EPSG:5972 WKT may not resolve its horizontal
    # component to EPSG:25832 in PROJ, even though the full ID is known.
    if isinstance(crs,rasterio.crs.CRS):
        code=crs.to_epsg()
        if code is not None:return CRS.from_epsg(code)
    return CRS.from_user_input(crs)


def horizontal_crs(crs):
    crs=normalized_crs(crs)
    if crs.is_compound:
        crs=next((c for c in crs.sub_crs_list if c.is_projected),None)
    if crs is None or not crs.is_projected or crs.to_epsg() not in (25832,25833):
        raise ValueError("unsupported projected CRS")
    return crs

def check_crs(crs,source):
    actual=horizontal_crs(crs)
    if actual.to_epsg()!=CRS.from_user_input(source["horizontal_crs"]).to_epsg():
        raise ValueError("header CRS differs from manifest")
    complete=normalized_crs(crs)
    if complete.is_compound:
        vertical=[c for c in complete.sub_crs_list if c.is_vertical]
        if len(vertical)!=1 or vertical[0].to_epsg()!=5941:
            raise ValueError("embedded vertical CRS is not NN2000")
    elif len(complete.axis_info)>2:
        raise ValueError("3D CRS requires separate vertical normalization")
    if source.get("vertical_datum")!="NN2000":
        raise ValueError("explicit NN2000 declaration required")
    return actual

def read_las_tile(path,grid,source,*,chunk_size=500_000,max_points=8_000_000):
    import laspy
    if chunk_size<1 or max_points<1: raise ValueError("invalid point budget")
    points=[]; classes=[]; total=0; withheld=0; inside_count=0
    with laspy.open(path) as reader:
        crs=check_crs(reader.header.parse_crs(),source)
        transform=Transformer.from_crs(crs,"EPSG:25832",always_xy=True)
        for p in reader.chunk_iterator(chunk_size):
            total+=len(p)
            x,y=transform.transform(np.asarray(p.x),np.asarray(p.y))
            z=np.asarray(p.z,dtype=np.float64)
            good=~np.asarray(p.withheld,dtype=bool)
            withheld+=int((~good).sum())
            good &= np.isfinite(x)&np.isfinite(y)&np.isfinite(z)
            good &= (x>=grid.west)&(x<grid.west+grid.width*grid.cell)
            good &= (y<=grid.north)&(y>grid.north-grid.height*grid.cell)
            n=int(good.sum());inside_count+=n
            if inside_count>max_points:
                raise ValueError("tile point budget exceeded: partition tile; no silent decimation")
            if n:
                points.append(np.column_stack((x[good],y[good],z[good])))
                classes.append(np.asarray(p.classification,dtype=np.uint8)[good])
    if not points: raise NoTileCoverage("no valid LiDAR points in tile")
    return np.concatenate(points),np.concatenate(classes),{
        "raw_points_scanned":total,"withheld_excluded":withheld,
        "tile_points":inside_count,"horizontal_transform":str(crs.to_epsg())+"->25832",
        "vertical_transform":"none-NN2000-declared","chunk_size":chunk_size}

def align_raster(path,grid,source):
    """Warp only with explicit resampling policy and conservative coverage.

    The support raster disallows bilinear interpolation across nodata. The
    original source remains independently identified by its digest.
    """
    policy=source.get("alignment")
    if policy not in ("nearest","bilinear"):
        raise ValueError("explicit nearest or bilinear alignment required")
    target=from_origin(grid.west,grid.north,grid.cell,grid.cell)
    with rasterio.open(path) as ds:
        crs=check_crs(ds.crs,source)
        if ds.count!=1: raise ValueError("single-band height raster required")
        native_resolution=list(map(float,ds.res))
        # Read only the source window covering the projected tile + margin.
        from rasterio.warp import transform_bounds
        from rasterio.windows import from_bounds,Window
        if ds.transform.b!=0 or ds.transform.d!=0 or ds.transform.a<=0 or ds.transform.e>=0:
            raise ValueError("source raster must be north-up")
        bounds=transform_bounds("EPSG:25832",crs,grid.west,grid.north-grid.height*grid.cell,
                                grid.west+grid.width*grid.cell,grid.north,densify_pts=21)
        w=from_bounds(*bounds,transform=ds.transform)
        c0=max(0,int(np.floor(w.col_off))-2);r0=max(0,int(np.floor(w.row_off))-2)
        c1=min(ds.width,int(np.ceil(w.col_off+w.width))+2);r1=min(ds.height,int(np.ceil(w.row_off+w.height))+2)
        if c1<=c0 or r1<=r0: raise NoTileCoverage("raster does not overlap tile")
        if (c1-c0)*(r1-r0)>32_000_000: raise ValueError("source window too large; subdivide")
        window=Window(c0,r0,c1-c0,r1-r0)
        a=ds.read(1,window=window,masked=True).astype(np.float64).filled(np.nan)
        valid=np.isfinite(a)
        a[~valid]=np.nan
        out=np.full(grid.shape,np.nan);support=np.zeros(grid.shape)
        args=dict(src_transform=ds.window_transform(window),src_crs=crs,dst_transform=target,dst_crs="EPSG:25832",
                  resampling=Resampling[policy],num_threads=1)
        reproject(a,out,src_nodata=np.nan,dst_nodata=np.nan,**args)
        reproject(valid.astype(np.float64),support,src_nodata=None,dst_nodata=0,**args)
        out[support<.999999]=np.nan
        if not np.isfinite(out).any(): raise NoTileCoverage("no valid aligned raster coverage")
    return out,{"horizontal_transform":str(crs.to_epsg())+"->25832","resampling":policy,
                "vertical_transform":"none-NN2000-declared","valid_cells":int(np.isfinite(out).sum()),
                "native_pixel_size_m":native_resolution,"target_pixel_size_m":grid.cell,
                "upsampled":bool(grid.cell<max(native_resolution))}
