import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from nwe_compiler.reconstruction_grid import Grid
from shapely.geometry import box

from change_domain import changed_domain
from ramstad_envelope import evaluation
from ramstad_support import platforms
from ramstad_trial import fit_building, run
from ramstad_trial_report import compare_baseline, result
from shell_residual import exterior_distance
from step_support import transition


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.grid = Grid(610700, 6671110, 0.25, 40, 40)
        self.poly = box(610701, 6671101, 610709, 6671109)
        self.dtm = np.full(self.grid.shape, 190.0)
        x, y = np.meshgrid(np.arange(0.1, 8, 0.2), np.arange(0.1, 8, 0.2))
        self.raw = np.c_[610701 + x.ravel(), 6671101 + y.ravel(), 196 - 0.5 * abs(y.ravel() - 4)]

    def test_missing_primary_cannot_be_replaced_by_historical_returns(self):
        clouds = {"photo-5997": self.raw, "lidar-416": self.raw}
        v, t, r = fit_building(clouds, self.poly, [], self.grid, self.dtm, True)
        self.assertIsNone(v)
        self.assertIsNone(t)
        self.assertEqual(result(r, "all"), "Mangler fotogeometri 5679")
        self.assertFalse(r["geometry_admitted"])

    def test_missing_laser_disables_only_historical_proposals(self):
        v, _, r = fit_building({"photo-5679": self.raw}, self.poly, [], self.grid, self.dtm, True)
        self.assertIsNotNone(v)
        self.assertEqual(r["laser_416_role"], "no-coverage")
        self.assertFalse(r["geometry_admitted"])

    def test_missing_secondary_photo_writes_verified_model_and_report(self):
        data = {"dtm-416": self.dtm, "photo-5679": self.raw, "lidar-416": self.raw[::2]}
        self.assertEqual(platforms(self.poly, [], self.grid, data, data), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "address.json"
            source.write_text("{}")
            args = SimpleNamespace(
                output=root / "trial", root=root, archives=root, address=source, reconcile=True
            )
            areas = [("asvegen159", self.poly.bounds, {"osm:way:1": self.poly})]
            with (
                patch("ramstad_trial.sites", return_value=areas),
                patch("ramstad_trial.inventory", return_value=[]),
                patch("ramstad_trial.load", return_value=(self.grid, data, {})),
            ):
                run(args)
            row = json.loads((args.output / "asvegen159.json").read_text())["osm:way:1"]
            self.assertTrue((args.output / row["ply"]).is_file())
            self.assertEqual(row["cross_source"]["photo-5997"]["status"], "no-coverage")
            self.assertFalse(row["geometry_admitted"])
            self.assertEqual(
                row["exterior_3d"]["total"], row["evaluation"]["photo-5679"]["all"]["total"]
            )

    def test_domain_needs_both_photos_and_ignores_reserved_heights(self):
        photo = self.raw.copy()
        photo[photo[:, 0] > 610706.4, 2] = 190
        sources = {"photo-5679": photo, "lidar-416": self.raw}

        def fit():
            return changed_domain(sources, self.poly, self.grid, self.dtm)

        self.assertIsNone(fit()[1])
        sources["photo-5997"] = self.raw
        self.assertIsNone(fit()[1])
        sources["photo-5997"] = photo.copy()
        domain, conflict = fit()
        self.assertTrue(conflict)
        self.assertAlmostEqual(domain.area, 43.2, places=4)
        photo[evaluation(photo[:, :2]), 2] = 250
        self.assertTrue(fit()[0].equals(domain))
        self.assertEqual(self.poly.area, 64)

    def test_reduced_outline_never_passes_on_perfect_residuals(self):
        record = {
            "evaluated_surface": "closed-top",
            "interior_voids": 0,
            "minimum_core_coverage": 0.85,
            "core_coverage": 1,
            "coverage_original": 0.72,
            "evaluation": {"photo-5679": {"all": {"total": 10, "within": 10, "rmse_m": 0}}},
        }
        self.assertEqual(result(record, "all"), "For lav dekning")
        record["domain_conflict"] = {"status": "photo-laser-conflict"}
        self.assertEqual(result(record, "all"), "Kildekonflikt")

    def test_baseline_requires_matching_sources_and_evaluation_counts(self):
        metadata = {
            "origin_xyz_epsg25832_nn2000": [0, 0, 0],
            "axes": "ENU",
            "bounds": [0, 0, 1, 1],
            "source_sha256": "outline",
            "sources": {"photo-5679": {"sha256": "original"}},
        }
        rows = {
            "osm:way:1": {"evaluation": {"photo-5679": {"all": {"total": 10}, "elevated": {"total": 9}}}}
        }
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "pr91-sources.json").write_text(json.dumps(metadata))
            (folder / "pr91.json").write_text(json.dumps(rows))
            self.assertEqual(
                compare_baseline(folder, "pr91", metadata, rows)["still_open"], ["osm:way:1"]
            )
            with self.assertRaisesRegex(ValueError, "sources changed"):
                compare_baseline(folder, "pr91", dict(metadata, sources={}), rows)
            rows["osm:way:1"]["evaluation"]["photo-5679"]["all"]["total"] -= 1
            with self.assertRaisesRegex(ValueError, "count changed"):
                compare_baseline(folder, "pr91", metadata, rows)

    def test_vertical_walls_count_but_artificial_bottom_does_not(self):
        v = np.array([[0, 0, 5], [4, 0, 5], [0, 4, 5], [0, 0, 0], [4, 0, 0], [0, 4, 0]], float)
        t = np.array(
            [[0, 1, 2], [3, 5, 4], [1, 0, 3], [1, 3, 4], [2, 1, 4], [2, 4, 5], [0, 2, 5], [0, 5, 3]]
        )
        q = np.array([[1, 1, 5.2], [0.1, 1, 2], [1, 1, 0]])
        d, wall = exterior_distance(v, t, 1, q)
        np.testing.assert_allclose(d, [0.2, 0.1, 1])
        np.testing.assert_array_equal(wall, [False, True, True])

    def test_transition_does_not_invent_unobserved_heights(self):
        xy = np.array([[0.0, 0.0], [0.2, 0.0]])
        z = np.array([1.0, 3.0])
        fitted, info = transition(xy, z, np.array([0]), np.array([1]), np.empty((0, 3)), z)
        np.testing.assert_array_equal(fitted, z)
        self.assertEqual(info["changed_vertices"], 0)
