"""Measure visible image colours without claiming physical material albedo.

True orthophoto and conventional orthophoto have different roof displacement
properties. Report the declared image geometry and never infer facade texture.
"""
from __future__ import annotations
import numpy as np
from pyproj import Transformer
from shapely.ops import transform
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds, Window
from rasterio.enums import ColorInterp
from .reconstruction_ingest import horizontal_crs

def validate_rgb(ds, source):
    crs=horizontal_crs(ds.crs)
    if crs.to_epsg()!=int(source["horizontal_crs"].split(":")[1]):
        raise ValueError("orthophoto header CRS differs from manifest")
    if source.get("image_geometry") not in ("true-ortho","conventional-ortho"):
        raise ValueError("orthophoto image geometry must be explicit")
    if source.get("color_encoding")!="sRGB":
        raise ValueError("explicit sRGB encoding required")
    bands=source.get("rgb_bands",[1,2,3])
    if len(bands)!=3 or len(set(bands))!=3 or not all(isinstance(i,int) and 1<=i<=ds.count for i in bands):
        raise ValueError("invalid RGB band mapping")
    if any(ds.dtypes[i-1]!="uint8" for i in bands):
        raise ValueError("only 8-bit RGB orthophoto currently supported")
    if ds.transform.b or ds.transform.d or ds.transform.a<=0 or ds.transform.e>=0:
        raise ValueError("north-up orthophoto required")
    return crs,bands

def sample_roof_colour(ds, source, footprint, *, max_pixels=2_000_000):
    crs,bands=validate_rgb(ds,source)
    # Exclude uncertain eaves and adjacent vegetation. Small roofs may be
    # unresolved rather than sampled with an invented colour.
    interior=footprint.buffer(-max(.40,2*max(ds.res)))
    if interior.is_empty: return {"status":"insufficient-interior"}
    if crs.to_epsg()!=25832:
        project=Transformer.from_crs("EPSG:25832",crs,always_xy=True)
        interior=transform(project.transform,interior)
    w=from_bounds(*interior.bounds,transform=ds.transform)
    c0=max(0,int(np.floor(w.col_off)));r0=max(0,int(np.floor(w.row_off)))
    c1=min(ds.width,int(np.ceil(w.col_off+w.width)));r1=min(ds.height,int(np.ceil(w.row_off+w.height)))
    if c1<=c0 or r1<=r0: return {"status":"outside-image"}
    if (r1-r0)*(c1-c0)>max_pixels: return {"status":"pixel-budget-exceeded"}
    window=Window(c0,r0,c1-c0,r1-r0)
    rgb=ds.read(bands,window=window,masked=True)
    inside=geometry_mask([interior.__geo_interface__],out_shape=(r1-r0,c1-c0),
                         transform=ds.window_transform(window),invert=True)
    valid=inside&~np.ma.getmaskarray(rgb).any(axis=0)
    coverage=min(1.,float(valid.sum()*abs(ds.transform.a*ds.transform.e)/interior.area))
    if valid.sum()<20 or coverage<.65:
        return {"status":"insufficient-image-coverage","pixels":int(valid.sum()),"coverage":coverage}
    colors=rgb.data[:,valid].T.astype(float)
    # Robustly reject extreme luminance (deep shadow and highlights), without
    # claiming that illumination or true reflectance can be recovered.
    lum=colors@np.array([.2126,.7152,.0722])
    lo,hi=np.quantile(lum,[.1,.9])
    keep=(lum>=lo)&(lum<=hi)
    samples=colors[keep]
    median=np.median(samples,axis=0)
    mad=np.median(np.abs(samples-median),axis=0)
    return {"status":"observed-image-colour","median_srgb":[int(round(x)) for x in median],
            "mad_srgb":mad.tolist(),"pixels":int(len(samples)),"coverage":coverage,
            "image_geometry":source["image_geometry"],
            "authority":"image-footprint-colour-not-albedo-or-facade",
            "roof_alignment":"declared-true-ortho" if source["image_geometry"]=="true-ortho" else "roof-displacement-possible"}


def aligned_rgb(ds,source,grid,*,max_pixels=32_000_000):
    """Explicit nearest-neighbour sampling of image and validity on target grid."""
    from rasterio.warp import transform_bounds,reproject,Resampling
    from rasterio.transform import from_origin
    crs,bands=validate_rgb(ds,source)
    bounds=transform_bounds("EPSG:25832",crs,grid.west,grid.north-grid.height*grid.cell,
                            grid.west+grid.width*grid.cell,grid.north,densify_pts=21)
    w=from_bounds(*bounds,transform=ds.transform)
    c0=max(0,int(np.floor(w.col_off))-1);r0=max(0,int(np.floor(w.row_off))-1)
    c1=min(ds.width,int(np.ceil(w.col_off+w.width))+1);r1=min(ds.height,int(np.ceil(w.row_off+w.height))+1)
    out=np.zeros((3,*grid.shape),np.uint8)
    valid=np.zeros(grid.shape,np.uint8)
    if c1<=c0 or r1<=r0: return out,valid.astype(bool)
    if (c1-c0)*(r1-r0)>max_pixels: raise ValueError("image source window budget exceeded")
    window=Window(c0,r0,c1-c0,r1-r0)
    a=ds.read(bands,window=window,masked=True)
    support=(~np.ma.getmaskarray(a).any(axis=0)).astype(np.uint8)
    args=dict(src_transform=ds.window_transform(window),src_crs=crs,
              dst_transform=from_origin(grid.west,grid.north,grid.cell,grid.cell),
              dst_crs="EPSG:25832",resampling=Resampling.nearest,num_threads=1)
    for i in range(3): reproject(a.data[i],out[i],**args)
    reproject(support,valid,dst_nodata=0,**args)
    out[:,valid==0]=0
    return out,valid.astype(bool)
