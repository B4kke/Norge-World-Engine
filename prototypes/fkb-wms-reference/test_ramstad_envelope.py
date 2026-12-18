import tempfile
import unittest
from pathlib import Path

import numpy as np
from nwe_compiler.reconstruction_grid import Grid
from shapely.geometry import box

from photo_first_surface import write_ply
from ramstad_envelope import candidate, evaluation
from ramstad_ridge import proposals
from ramstad_trial import verify_export


class Tests(unittest.TestCase):
    def setUp(self):
        self.grid = Grid(610700, 6671110, 0.25, 40, 40)
        self.ground = np.full(self.grid.shape, 190.0)
        self.poly = box(610701, 6671101, 610709, 6671109)
        x, y = np.meshgrid(np.arange(0.1, 8, 0.2), np.arange(0.1, 8, 0.2))
        self.raw = np.c_[610701 + x.ravel(), 6671101 + y.ravel(), 196 - 0.5 * abs(y.ravel() - 4)]

    def fit(self, a):
        return candidate(
            {"photo-5679": a, "lidar-416": self.raw[::2]}, self.poly, [], self.grid, self.ground
        )

    def test_test_z_cannot_modify_model_or_faces(self):
        v, t, r = self.fit(self.raw)
        self.assertEqual(r["evaluated_surface"], "closed-top")
        self.assertFalse(r["geometry_admitted"])
        bad = self.raw.copy()
        bad[evaluation(bad[:, :2]), 2] += 5
        v2, t2, r2 = self.fit(bad)
        np.testing.assert_array_equal(v, v2)
        np.testing.assert_array_equal(t, t2)
        self.assertEqual(r["model"], r2["model"])
        self.assertGreater(r2["evaluation"]["photo-5679"]["all"]["rmse_m"], 4)
        self.assertGreater(r["evaluation"]["photo-5679"]["all"]["within"], 100)

    def test_historical_laser_does_not_restore_missing_half(self):
        raw = self.raw[self.raw[:, 0] < 610705]
        v, t, r = self.fit(raw)
        self.assertIsNone(v)
        self.assertIsNone(t)
        self.assertEqual(r["reason"], "insufficient-dominant-observed-area")

    def test_contradictory_laser_cannot_seed_ridge(self):
        self.assertTrue(list(proposals(self.poly, self.raw, self.raw)))
        self.assertFalse(list(proposals(self.poly, self.raw, self.raw + [0, 0, -4])))

    def test_ground_not_a_roof(self):
        raw = self.raw.copy()
        raw[:, 2] = 190.0
        self.assertEqual(self.fit(raw)[2]["status"], "no-fit")

    def test_export_winding_and_reference_volume(self):
        v, t, r = self.fit(self.raw)
        origin = np.array([610700, 6671110, 180.0])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.ply"
            write_ply(path, v, t, origin)
            verify_export(path, origin, r)
            with self.assertRaisesRegex(ValueError, "volume"):
                verify_export(path, origin, dict(r, integral_volume_m3=0))
            t[0] = t[0, ::-1]
            write_ply(path, v, t, origin)
            with self.assertRaisesRegex(ValueError, "incidence"):
                verify_export(path, origin, r)

    def test_missing_predictions_count_against_fraction(self):
        from ramstad_trial_report import result

        metric = {"total": 10, "within": 8, "predicted": 8, "rmse_m": 0.0}
        r = {
            "evaluated_surface": "closed-top",
            "interior_voids": 0,
            "evaluation": {"photo-5679": {"all": metric}},
        }
        self.assertEqual(result(r, "all"), "andel")
        metric.update(within=9, predicted=10, rmse_m=0.35)
        self.assertEqual(result(r, "all"), "Bestått")
        metric["rmse_m"] = 0.351
        self.assertEqual(result(r, "all"), "RMSE")
        r["interior_voids"] = 1
        self.assertEqual(result(r, "all"), "Hull i taket")
        r["evaluated_surface"] = "open-proposal"
        self.assertEqual(result(r, "all"), "Ikke lukket")
