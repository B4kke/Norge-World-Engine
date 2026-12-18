import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from shapely.geometry import box

from district_recovery import vertical_metrics
from district_trial import ORIGIN, PRIMARY, crop, process_building
from ramstad_barn import barn
from ramstad_envelope import evaluation
from ramstad_trial_report import result


class DistrictTests(unittest.TestCase):
    def setUp(self):
        self.x, self.y = ORIGIN[0] + 10, ORIGIN[1] - 40
        self.poly = box(self.x, self.y, self.x + 10, self.y + 10)
        self.grid = crop(self.poly.bounds)
        xx, yy = np.meshgrid(np.arange(0.25, 10, 0.5), np.arange(0.25, 10, 0.5))
        self.a = np.c_[self.x + xx.ravel(), self.y + yy.ravel(), 198 - 0.4 * abs(xx.ravel() - 5)]
        self.data = {
            "dtm-416": np.full(self.grid.shape, 190.0),
            "dom-416": np.full(self.grid.shape, 196.0),
            "photo-5679": np.empty((0, 3)),
            PRIMARY: self.a.copy(),
            "lidar-416": self.a.copy(),
        }

    def fit(self, folder, primary, adaptive):
        return process_building(
            (folder, "osm:way:10", self.poly, [], self.grid, self.data, adaptive, primary)
        )

    def test_independent_primary_selection_and_reserved_fold(self):
        with tempfile.TemporaryDirectory() as tmp:
            for primary in [PRIMARY, "lidar-416"]:
                first = self.fit(Path(tmp), primary, True)
                report = first["report"]
                self.assertIn("ply", report)
                self.assertNotIn(primary, report["cross_source"])
                self.assertFalse(report["geometry_admitted"])
                self.assertEqual(report["evaluation"][primary]["all"]["total"], first["held_out"])
                self.assertEqual(result(report, "all", primary), "Bestått")
                raw = self.data[primary]
                raw[evaluation(raw[:, :2]), 2] += 4
                other = self.fit(Path(tmp), primary, True)
                self.assertEqual(other["report"]["sha256"], report["sha256"])
                self.assertNotEqual(result(other["report"], "all", primary), "Bestått")
                self.data[primary] = self.a.copy()

    def test_empty_photo_stays_in_denominator(self):
        self.data[PRIMARY] = np.empty((0, 3))
        with tempfile.TemporaryDirectory() as tmp:
            row = self.fit(Path(tmp), PRIMARY, False)
            self.assertEqual(row["report"]["reason"], "no-primary")
            self.assertEqual(json.loads((Path(tmp) / "10.json").read_text())["held_out"], 0)

    def test_missing_roof_predictions_count_against_share(self):
        r = vertical_metrics(np.array([0.1, 0.2, np.nan]))
        self.assertEqual((r["total"], r["within"], r["predicted"]), (3, 2, 2))

    def test_barn_approximation_preserves_outline(self):
        poly = box(self.x, self.y, self.x + 25, self.y + 16.5)
        g = crop(poly.bounds)
        xx, yy = np.meshgrid(np.arange(0.1, 25, 0.2), np.arange(0.1, 16.5, 0.2))
        a = np.c_[self.x + xx.ravel(), self.y + yy.ravel(), 200 - 0.6 * abs(yy.ravel() - 8.25)]
        _, _, r = barn(poly, a, g, np.full(g.shape, 190.0))
        self.assertTrue(r["closed_shell"])
        self.assertAlmostEqual(r["core_coverage"], 1)
        self.assertFalse(r["building_review_eligible"])
        self.assertFalse(r["geometry_admitted"])
