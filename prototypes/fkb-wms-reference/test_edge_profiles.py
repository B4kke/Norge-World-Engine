import unittest
from types import SimpleNamespace

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import box

from edge_profiles import profile, step
from local_relief import upper_returns


class ProfileTests(unittest.TestCase):
    def test_drop_and_gap(self):
        d = np.arange(-19, 20) / 10
        roof = np.where(d < 0.4, 5, 0)
        self.assertAlmostEqual(step(d, roof), 0.35)
        self.assertIsNone(step(d, 5 - d))
        keep = abs(d - 0.4) > 0.4
        self.assertIsNone(step(d[keep], roof[keep]))
        self.assertIsNone(step(d, roof[::-1]))

    def test_orientation_and_corroboration(self):
        xy = np.array([[x, 2] for x in np.arange(21, 60) / 10])
        tree = cKDTree(xy)
        laser = (tree, np.where(xy[:, 0] < 4.4, 6, 0))
        other = (tree, np.where(xy[:, 0] < 3.9, 6, 0))
        for ccw in (True, False):
            p = box(0, 0, 4, 4, ccw=ccw)
            def hits(src):
                return [r for r in profile(p, src) if "xy" in r]
            self.assertFalse(hits({"lidar-416": laser, "lidar-417": laser}))
            self.assertFalse(hits({"lidar-416": laser, "photo-5679": other}))
            rows = hits({"lidar-416": laser, "photo-5679": laser})
            self.assertEqual(len(rows), 1)
            np.testing.assert_allclose(rows[0]["xy"], [4.35, 2])

    def test_north_up_no_fill(self):
        grid = SimpleNamespace(north=1, west=0, shape=(2, 2), cell=0.25)
        xyz = np.array([[0, 1, 5], [0, 1, 7], [0.4, 0.6, 3], [-0.01, 1, 99]])
        np.testing.assert_allclose(upper_returns(xyz, grid), [[7, np.nan], [np.nan, 3]])
