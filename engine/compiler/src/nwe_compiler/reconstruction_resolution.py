"""Density-aware grid policy; resolution is not positional accuracy.

The processing grid is independent from raw samples, statistical support
and runtime LOD. Fine cells with no observations stay empty.
"""
from __future__ import annotations
import math
from .reconstruction_grid import Grid

def resolution_plan(densities, *, max_cells=4_000_000):
    if not isinstance(max_cells,int) or max_cells<1: raise ValueError("invalid cell budget")
    if not densities: raise ValueError("declare nominal points per square metre")
    sources={}
    for name,density in sorted(densities.items()):
        density=float(density)
        if not math.isfinite(density) or density<=0: raise ValueError("invalid point density")
        spacing=1/math.sqrt(density)
        # Nominal point spacing, rounded down to practical sample grids.
        # This is a design heuristic, not a sensor accuracy estimate.
        cell=next((c for c in (1.,.5,.25,.2,.1,.05) if c<=spacing*(1+1e-9)),.05)
        sources[name]={"nominal_points_m2":density,"nominal_spacing_m":spacing,
                       "suggested_analysis_cell_m":cell,"expected_returns_per_cell":density*cell**2}
    # Default 20 cm presentation grid for dense photogeometry; preserve
    # original samples separately. Never silently upsample a source.
    cell=min(x["suggested_analysis_cell_m"] for x in sources.values())
    return {"sources":sources,"suggested_grid_cell_m":cell,
            "max_square_tile_side_m":math.floor(math.sqrt(max_cells))*cell,
            "authority":"nominal-density-planning-not-measured-accuracy"}

def split_grid(grid, *, max_cells=4_000_000, halo_cells=0):
    """Partition exact global lattice into disjoint cores with clipped halos.

    Windows carry integer offsets; never independently round UTM bounds.
    Halo supports local algorithms but must not be published twice.
    """
    if not isinstance(max_cells,int) or not isinstance(halo_cells,int) or halo_cells<0:
        raise ValueError("invalid tiling settings")
    side=math.isqrt(max_cells)-2*halo_cells if max_cells>0 else 0
    if side<1: raise ValueError("halo exceeds cell budget")
    for r0 in range(0,grid.height,side):
        for c0 in range(0,grid.width,side):
            r1=min(grid.height,r0+side);c1=min(grid.width,c0+side)
            rr0=max(0,r0-halo_cells);cc0=max(0,c0-halo_cells)
            rr1=min(grid.height,r1+halo_cells);cc1=min(grid.width,c1+halo_cells)
            tile=Grid(grid.west+cc0*grid.cell,grid.north-rr0*grid.cell,grid.cell,cc1-cc0,rr1-rr0)
            yield {"tile_id":f"r{r0}_c{c0}","grid":tile.__dict__,
                   "global_core_rc":[r0,c0,r1,c1],"global_read_rc":[rr0,cc0,rr1,cc1],
                   "local_core_rc":[r0-rr0,c0-cc0,r1-rr0,c1-cc0]}


def aggregate_support(grid, values, counts, factor):
    """Coarsen only statistical support, not the primary geometry.

    Values are per-cell estimates, not original raw returns. Return an
    equal-weight occupied-cell mean of those estimates and exact return count.
    Never represent a missing cell as zero elevation.
    """
    import numpy as np
    v=np.asarray(values,dtype=float); n=np.asarray(counts)
    if v.shape!=grid.shape or n.shape!=grid.shape or n.dtype.kind not in "iu":
        raise ValueError("unaligned support grids")
    if not isinstance(factor,int) or factor<1: raise ValueError("invalid factor")
    rows=math.ceil(grid.height/factor);cols=math.ceil(grid.width/factor)
    valid=np.isfinite(v)&(n>0)
    r,c=np.nonzero(valid)
    ids=(r//factor)*cols+c//factor
    occupied=np.bincount(ids,minlength=rows*cols)
    sum_z=np.bincount(ids,weights=v[r,c],minlength=rows*cols)
    means=np.divide(sum_z,occupied,out=np.full(rows*cols,np.nan),where=occupied>0)
    # Integer accumulation, including returns below any estimate threshold.
    counts_out=np.zeros(rows*cols,dtype=np.int64)
    r,c=np.nonzero(n)
    np.add.at(counts_out,(r//factor)*cols+c//factor,n[r,c])
    return means.reshape(rows,cols),counts_out.reshape(rows,cols),occupied.reshape(rows,cols)


def crown_support_grid(grid, xyz, classification, ground, nominal_density, *, inferred_canopy_mask=None):
    """Detect crowns at a support scale that can accommodate sparse returns.

    Fine geometry and observed point coordinates are unchanged. The coarse
    segmentation is a hypothesis; only raw returns in its labelled cells
    contribute to downstream profiles.
    """
    import numpy as np
    from .reconstruction_grid import grid_points
    nominal_density=float(nominal_density)
    if not math.isfinite(nominal_density) or nominal_density<=0:
        raise ValueError("invalid vegetation point density")
    factor=max(1,math.ceil(1.5/(math.sqrt(nominal_density)*grid.cell)))
    if factor==1:
        support=grid
    else:
        support=Grid(grid.west,grid.north,grid.cell*factor,
                     math.ceil(grid.width/factor),math.ceil(grid.height/factor))
    a=np.asarray(ground,dtype=float)
    if a.shape!=grid.shape: raise ValueError("unaligned ground")
    xyz=np.asarray(xyz,dtype=float);cls=np.asarray(classification)
    if xyz.ndim!=2 or xyz.shape[1]!=3 or cls.shape!=(len(xyz),):
        raise ValueError("invalid vegetation samples")
    selected=np.isin(cls,[3,4,5])
    if inferred_canopy_mask is not None:
        extra=np.asarray(inferred_canopy_mask,dtype=bool)
        if extra.shape!=cls.shape or np.any(extra&~np.isin(cls,[0,1])): raise ValueError('invalid inferred canopy mask')
        selected|=extra
    p=xyz[np.isfinite(xyz).all(axis=1)&selected]
    c=np.floor((p[:,0]-grid.west)/grid.cell).astype(int)
    r=np.floor((grid.north-p[:,1])/grid.cell).astype(int)
    inside=(c>=0)&(c<grid.width)&(r>=0)&(r<grid.height)
    p,c,r=p[inside],c[inside],r[inside]
    # Normalize each actual point against fine ground before aggregating.
    # Do not bias height on slopes by subtracting a coarse mean terrain.
    p=p.copy();p[:,2]-=a[r,c]
    v,n=grid_points(support,p,quantile=.9,min_count=1)
    return support,v,np.zeros(support.shape),n,factor

def expand_crown_labels(grid, support_labels, factor):
    import numpy as np
    a=np.asarray(support_labels)
    if factor<1 or a.shape!=(math.ceil(grid.height/factor),math.ceil(grid.width/factor)):
        raise ValueError("invalid support label lattice")
    return a[np.arange(grid.height)[:,None]//factor,np.arange(grid.width)[None,:]//factor]
