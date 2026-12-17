import unittest

import numpy as np
from shapely.geometry import box

from ramstad_edge_audit import bands, on_surface


class EdgeAuditTests(unittest.TestCase):
    def test_retained_faces_only(self):
        v = np.array(
            [
                [610700, 6671100, 195],
                [610701, 6671100, 196],
                [610700, 6671101, 198],
                [610701, 6671101, 201],
            ],
            float,
        )
        q = np.array([[610700.25, 6671100.25, 195], [610700.9, 6671100.9, 195]])
        np.testing.assert_allclose(on_surface(v, np.array([[0, 1, 2]]), q), [196, np.nan])
        self.assertEqual(len(on_surface(v, np.array([[0, 1, 2]]), q[:0])), 0)

    def test_shared_edge_counted_once(self):
        v = np.array([[0, 0, 5], [1, 0, 6], [0, 1, 8], [1, 1, 10]], float)
        z = on_surface(v, np.array([[0, 1, 2], [2, 1, 3]]), np.array([[0.5, 0.5, 0]]))
        np.testing.assert_allclose(z, [7])

    def test_low_edge_misses_and_missing_terrain(self):
        q = np.array([[0.1, 0.1, 1], [1, 1, 4], [0.2, 0.2, 5], [1, 1, 6]])
        r = bands(box(0, 0, 3, 3), q, np.array([5.0, 0.1, np.nan, -1.0]), np.array([0, 0, 0, np.nan]))
        self.assertEqual(r["edge_low"]["squared_m2"], 25.0)
        self.assertEqual(r["edge_high"]["miss"], 1)
        self.assertEqual(r["unknown"]["total"], 1)
        self.assertEqual(r["all"]["within"], 1)
        for key in r["all"]:
            self.assertAlmostEqual(r["all"][key], r["core"][key] + r["edge"][key])
