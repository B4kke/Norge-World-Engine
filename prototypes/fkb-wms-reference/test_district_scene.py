import unittest

import numpy as np
from shapely import STRtree
from shapely.geometry import box

from district_scene import build, profile, survey


class SceneTests(unittest.TestCase):
    def setUp(self):
        self.poly = box(2, 2, 12, 10)
        self.style = {
            "policy": "gabled",
            "height": 5,
            "palette": {"family": "residential", "roof_hex": 0x655544, "wall_hex": 0x887744},
        }
        self.dtm = np.full((56, 56), 190.0)

    def survey(self, dom):
        return dict(survey(self.poly, dom, self.dtm, (0, 0, 14, 14)), kind="house", area=80)

    def test_flat_stays_flat_even_for_house(self):
        r = self.survey(self.dtm + 5)
        self.assertEqual(profile(r, self.style), (5, 0, 0.18))
        r.update(area=1200, relief=5, drop=0.5)
        self.assertEqual(profile(r, self.style)[1], 0)

    def test_ridge_direction_overhang_and_details(self):
        y = 14 - (np.indices(self.dtm.shape)[0] + 0.5) / 4
        r = self.survey(self.dtm + 5 - 0.55 * abs(y - 6))
        self.assertGreater(abs(r["normal"][1]), 0.99)
        s, d = build(r, self.style, self.poly, STRtree([self.poly]), lambda xy: 190.0)
        self.assertTrue(d["windows"] and d["doors"] and d["terrace"] and d["chimney"])
        pts = np.array(s.faces).reshape(-1, 3)
        self.assertAlmostEqual(pts[:, 0].min(), 2 - 0.42)
        self.assertTrue(np.isfinite(pts).all())

    def test_neighbor_blocks_deck(self):
        r = self.survey(self.dtm + 5)
        tree = STRtree([self.poly, box(1, 0, 13, 1)])
        _, d = build(r, self.style, self.poly, tree, lambda xy: 190.0)
        self.assertFalse(d["terrace"])

    def test_absent_dom_keeps_display_proxy(self):
        r = self.survey(self.dtm)
        self.style["height"] = None
        self.assertEqual(r["samples"], 0)
        self.assertGreater(profile(r, self.style)[0], 0)


class DiagnosticSourceTests(unittest.TestCase):
    def test_photo_requires_broad_level_support(self):
        from district_scene import photo_height

        poly = box(0, 0, 10, 10)
        x, y = np.meshgrid(np.arange(0.5, 10, 0.5), np.arange(0.5, 10, 0.5))
        points = np.c_[x.ravel(), y.ravel(), np.full(x.size, 202.0)]
        self.assertAlmostEqual(photo_height(points, poly, 190), 12)
        self.assertIsNone(photo_height(points[:20], poly, 190))
        self.assertIsNone(photo_height(points[points[:, 0] < 4], poly, 190))
        points[::2, 2] = 191
        self.assertIsNone(photo_height(points, poly, 190))

    def test_profile_retains_gaps_and_shared_datum(self):
        from district_profiles import profile

        r = {
            "outline": list(box(0, 0, 17, 10).exterior.coords),
            "normal": [1.0, 0.0],
            "center": [8.5, 5.0],
            "width": 17.0,
            "base": 190.0,
            "display": {"height": 6.0, "rise": 2.0},
        }
        samples = {
            "photo-5997": np.array([[8.5, 5.0, 196.0], [8.5, 5.0, 194.0], [8.5, 9.0, 200.0]]),
            "lidar-416": np.empty((0, 3)),
        }
        data = profile(r, samples)["series"]
        self.assertNotIn("lidar-416", data)
        self.assertEqual(data["photo-5997"][8], 5)
        self.assertIsNone(data["photo-5997"][9])
        self.assertEqual(data["model"][8], 6)

    def test_stepped_apartment_needs_broad_upper_surface(self):
        from district_scene import photo_height, profile

        poly = box(0, 0, 20, 20)
        x, y = np.meshgrid(np.arange(0.5, 20, 0.5), np.arange(0.5, 20, 0.5))
        points = np.c_[x.ravel(), y.ravel(), np.where(x.ravel() < 5, 200.0, 204.0)]
        self.assertIsNone(photo_height(points, poly, 190))
        self.assertEqual(photo_height(points, poly, 190, "apartments"), 14)
        points[:, 2] = np.where(x.ravel() < 8, 200.0, 204.0)
        self.assertIsNone(photo_height(points, poly, 190, "apartments"))
        r = {"kind": "apartments", "area": 400, "width": 20, "samples": 90, "relief": 6, "drop": 4}
        self.assertEqual(profile(r, {"height": 14, "source": "photo-5997", "policy": "flat"})[1], 0)
