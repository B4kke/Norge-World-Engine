import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from nwe_compiler.reconstruction_grid import Grid
from shapely.geometry import box

from ramstad_native import verified
from ramstad_support import interior_check, measure, nearest, platforms


class NativeTests(unittest.TestCase):
    def test_corrupt_archive_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input"
            path.write_bytes(b"abc")
            with zipfile.ZipFile(Path(tmp) / "source.zip", "w") as archive:
                archive.write(path, "input")
                member = archive.getinfo("input")
                self.assertEqual(len(verified(path, member)), 64)
                path.write_bytes(b"xyz")
                with self.assertRaises(ValueError):
                    verified(path, member)

    def test_nearest_xy_never_selects_by_height(self):
        q = np.array([[0.0, 0.0, 10.0], [5.0, 5.0, 9.0]])
        raw = np.array([[0.2, 0.0, 10.0], [0.1, 0.0, 3.0]])
        np.testing.assert_allclose(nearest(raw, q, 0.45), [3.0, np.nan])
        self.assertTrue(np.isnan(nearest(raw[:0], q, 0.45)).all())

    def test_ground_is_project_specific(self):
        grid = Grid(0, 1, 0.25, 4, 4)
        q = np.array([[0.1, 0.1, 104.0]])
        data = {
            "dtm-416": np.full(grid.shape, 100.0),
            "dtm-417": np.full(grid.shape, 103.0),
            "dom-416": np.full(grid.shape, 104.0),
            "dom-417": np.full(grid.shape, 104.0),
        }
        clouds = {"lidar-416": q, "lidar-417": q, "photo-5997": q}
        r = measure(grid, data, clouds, q)
        self.assertEqual(r["dom-416"][0], 104)
        self.assertEqual(r["lidar-416"][0], 104)
        self.assertTrue(np.isnan(r["dom-417"][0]))
        self.assertTrue(np.isnan(r["lidar-417"][0]))

    def test_platform_needs_two_sources_and_excludes_neighbours(self):
        grid = Grid(0, 5, 0.25, 20, 20)
        x, y = grid.xy()
        raw = np.c_[x[:4, :4].ravel(), y[:4, :4].ravel(), np.full(16, 101.0)]
        poly = box(1.2, 2, 4, 5)
        data = {"dtm-416": np.full(grid.shape, 100.0)}
        clouds = {"photo-5679": raw, "photo-5997": raw}
        self.assertEqual(len(platforms(poly, [], grid, data, clouds)), 1)
        self.assertFalse(platforms(poly, [box(0, 4, 1, 5)], grid, data, clouds))
        clouds["photo-5997"] = raw[:0]
        self.assertFalse(platforms(poly, [], grid, data, clouds))

    def test_interior_excludes_border_and_reports_external_conflict(self):
        x, y = np.meshgrid(np.arange(0.1, 6, 0.2), np.arange(0.1, 6, 0.2))
        z = np.where(x < 0.8, 3.0, 9.0)
        a = np.c_[x.ravel(), y.ravel(), z.ravel()]
        r = interior_check(box(0, 0, 6, 6), {"photo-5679": a, "photo-5997": a + [0, 0, 2]})
        self.assertEqual(r["model"]["status"], "inferred")
        self.assertEqual(r["other_projects"]["photo-5997"]["within_35cm"], 0)
