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
    occupied-cell weighted mean of those estimates and exact return count.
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
