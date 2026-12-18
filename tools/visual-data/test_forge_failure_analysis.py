import unittest

import forge_failure_analysis as fa


def building(source_id="osm:way:1", status="source-conflict", exported=False,
             preview_reason="insufficient-roof-coverage",
             dom="complex-or-unsupported", lidar="insufficient-points",
             photo="complex-or-unsupported", dom_coverage=1.0, photo_coverage=1.0):
    return {
        "source_id": source_id, "status": status, "exported": exported,
        "preview_reason": preview_reason,
        "fit_quality": {
            "dom": {"status": dom, "coverage": dom_coverage,
                    "holdout_rmse_m": 0.5, "inlier_fraction": 0.8},
            "lidar": {"status": lidar},
            "photogeometry": {"status": photo, "coverage": photo_coverage,
                              "holdout_rmse_m": 0.4, "inlier_fraction": 0.8},
        },
    }


class FailureAnalysisTest(unittest.TestCase):
    def test_complex_roof_with_present_data_is_algorithmic(self):
        row = fa.analyze_building("area", building())
        self.assertEqual(row["primary"], "complex-roof-or-algorithm")
        self.assertIn("lidar-density", row["categories"])
        self.assertEqual(row["evidence_quality"], "data-present")
        self.assertEqual(row["assessment"], "algorithmic-or-complexity")

    def test_missing_photogeometry_is_data_limited(self):
        row = fa.analyze_building("area", building(
            dom="complex-or-unsupported", photo="insufficient-coverage",
            photo_coverage=0.1, preview_reason=None, status="unresolved"))
        self.assertEqual(row["primary"], "photogeometry-coverage")
        self.assertEqual(row["assessment"], "data-limited")

    def test_unstable_fit_outranks_complexity(self):
        row = fa.analyze_building("area", building(preview_reason="unstable-boundary-height"))
        self.assertEqual(row["primary"], "unstable-fit")

    def test_boundary_support_is_geometry(self):
        row = fa.analyze_building("area", building(
            preview_reason="insufficient-local-boundary-support"))
        self.assertEqual(row["primary"], "boundary-support")
        self.assertEqual(row["assessment"], "geometry-or-topology")

    def test_source_conflict_is_kept_as_conflicting_sources(self):
        row = fa.analyze_building("area", building(
            preview_reason=None, dom="inferred", photo="insufficient-points"))
        self.assertEqual(row["primary"], "source-conflict")
        self.assertEqual(row["assessment"], "conflicting-sources")

    def test_no_recorded_cause_is_explicit(self):
        row = fa.analyze_building("area", building(
            preview_reason=None, dom=None, lidar=None, photo=None, status="unresolved",
            dom_coverage=None, photo_coverage=None))
        self.assertEqual(row["primary"], "unresolved-other")
        self.assertEqual(row["evidence_quality"], "data-missing")

    def test_area_report_counts_only_unexported(self):
        report = {"archive": "area.zip", "archive_sha256": "a" * 64,
                  "samples": [{"variants": {"F": {"buildings": [
                      building("osm:way:1", exported=True),
                      building("osm:way:2"),
                      building("osm:way:3", status="unresolved",
                              preview_reason="unstable-boundary-height"),
                  ]}}}]}
        result = fa.analyze_report(report, "area")
        self.assertEqual(result["buildings"], 3)
        self.assertEqual(result["exported"], 1)
        self.assertEqual(result["not_exported"], 2)
        self.assertEqual(result["categories"]["complex-roof-or-algorithm"], 2)
        self.assertEqual(result["categories"]["lidar-density"], 2)
        self.assertEqual(result["categories"]["source-conflict"], 1)
        document = fa.aggregate([result])
        self.assertEqual(document["totals"]["not_exported"], 2)
        self.assertIn("complex-roof-or-algorithm", document["recommendations"])

    def test_all_campaign_samples_are_counted(self):
        report={"samples":[{"photo":"photo-a","variants":{"F":{"buildings":[building()]}}},
                           {"photo":"photo-b","variants":{"F":{"buildings":[building(exported=True)]}}}]}
        result=fa.analyze_report(report)
        self.assertEqual(result["buildings"],2)
        self.assertEqual(result["exported"],1)
        self.assertEqual([r["photo"] for r in result["rows"]],["photo-a","photo-b"])

    def test_missing_variant_is_rejected(self):
        with self.assertRaises(ValueError):
            fa.analyze_report({"samples": [{"variants": {}}]}, "area", "F")


if __name__ == "__main__":
    unittest.main()
