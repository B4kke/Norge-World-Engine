"""Reduce a 5 km Kartverket NHM DTM/DOM pair to 10 m horizon samples."""
import sys
from pathlib import Path
import hashlib
import json
import numpy as np
import rasterio
from scipy import ndimage


def compile_horizon(dtm, dom, destination):
    rasters = []
    for source in [dtm, dom]:
        with rasterio.open(source) as raster:
            if (raster.crs.to_epsg() != 25832 or list(raster.bounds) != [609000, 6675000, 614000, 6680000]
                    or raster.shape != (1250, 1250) or raster.transform.a != 4 or raster.transform.e != -4):
                raise ValueError("Expected 4 m EPSG:25832 around Nannestad")
            rasters.append(raster.read(1))
    terrain, surface = rasters
    if not np.isfinite(rasters).all() or terrain.min() < 0 or surface.max() > 1000:
        raise ValueError("Unexpected height range")
    y, x = np.mgrid[0:501, 0:501] * 2.5 - .5
    def reduce(values):
        return ndimage.map_coordinates(values, [y, x], order=1, mode="nearest")
    heights = reduce(ndimage.gaussian_filter(terrain, .85))
    relief = reduce(ndimage.maximum_filter(surface-terrain, 3))
    packed = np.empty(heights.shape, dtype=[("terrain_dm", "<u2"), ("relief_dm", "u1")])
    packed["terrain_dm"] = np.rint(heights*10)
    packed["relief_dm"] = np.rint(relief*10).clip(0, 255)
    packed.tofile(destination / "horizon.bin")
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [dtm,dom,destination/"horizon.bin"]}
    (destination / "horizon.sha256.json").write_text(json.dumps(hashes, indent=2)+"\n")


if __name__ == "__main__":
    compile_horizon(*(Path(arg) for arg in sys.argv[1:]))
