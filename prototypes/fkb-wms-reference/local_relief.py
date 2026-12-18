"""North-up diagnostic rasters. Never sample the reference WMS."""
import numpy as np
from PIL import Image


def upper_returns(xyz, grid):
    rows = np.floor((grid.north - xyz[:, 1]) / grid.cell).astype(int)
    cols = np.floor((xyz[:, 0] - grid.west) / grid.cell).astype(int)
    a = np.full(grid.shape, np.nan)
    ok = (rows >= 0) & (cols >= 0) & (rows < a.shape[0]) & (cols < a.shape[1])
    np.fmax.at(a, (rows[ok], cols[ok]), xyz[ok, 2])
    return a


def relief(folder, site, grid, data):
    records = {}
    for key, src in sorted(data.items()):
        path = folder / f"{site}-{key}.png"
        if key.startswith("dtm-"):
            # Illuminate from northwest. Keep gaps, including missing neighbours.
            south, east = np.gradient(src, grid.cell)
            shade = (east + south + 1) / np.sqrt(3 * (1 + east**2 + south**2))
            values = np.where(np.isfinite(src), shade, np.nan)
            rgb = np.repeat((128 + 120 * values[..., None]), 3, axis=2)
            label = "Terrengskygge fra nordvest"
        else:
            ground = "dtm-417" if key.endswith("-417") else "dtm-416"
            z = src if key.startswith("dom-") else upper_returns(src, grid)
            values = z - data[ground]
            label = f"Høyde over {ground.upper()} · blå 0 m, grønn 1 m, gul 5 m, rød ≥ 12 m"
            colors = [(24, 55, 99), (29, 161, 132), (255, 208, 68), (195, 57, 35)]
            rgb = np.stack([np.interp(values, [0, 1, 5, 12], c) for c in zip(*colors)], -1)
        valid = np.isfinite(values)
        records[key] = {"cells": int(valid.sum()), "total": values.size, "label": label}
        if valid.any():
            rgb[~valid] = [236, 236, 236]
            Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).save(path)
            records[key]["file"] = path.name
    return records
