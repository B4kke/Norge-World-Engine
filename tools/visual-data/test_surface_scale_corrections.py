import copy
import unittest

import surface_scale_corrections as sc


class ScaleCorrectionsTest(unittest.TestCase):
    def test_contract_is_valid_and_complete(self):
        contract = sc.build_contract()
        self.assertEqual(sc.validate(contract), [])
        self.assertEqual(contract["summary"]["assets"], 3)
        self.assertEqual(contract["summary"]["bindings"], 8)
        self.assertTrue(contract["summary"]["preserve_geometry"])
        self.assertFalse(contract["geometry_policy"]["changed"])

    def test_recommended_tile_is_the_provider_patch(self):
        for row in sc.build_contract()["bindings"]:
            self.assertEqual(row["recommended_tile_m"], row["source_extent_m"])

    def test_roof_uv_multiplier(self):
        rows = {row["id"]: row for row in sc.build_contract()["bindings"]}
        self.assertAlmostEqual(rows["rooflines.gabled_faces"]["uv_multiplier"], 0.3)
        self.assertAlmostEqual(rows["rooflines.gabled_faces"]["correction_factor"],
                               8.0 / 2.4, places=3)
        self.assertAlmostEqual(rows["rooflines.gabled_faces"]["current_feature_m"],
                               38 / 1024 * 2.4, places=3)

    def test_embedded_bindings_are_model_owner_only(self):
        rows = {row["id"]: row for row in sc.build_contract()["bindings"]}
        for identity in ("smedstuvegen.roof_embedded", "smedstuvegen.wall_embedded",
                         "smedstuvegen.accent_embedded"):
            self.assertFalse(rows[identity]["lumen_fixable"])
            self.assertEqual(rows[identity]["owner"], "model owner")

    def test_validator_rejects_tampering(self):
        contract = sc.build_contract()
        bad = copy.deepcopy(contract)
        bad["bindings"][0]["recommended_tile_m"] = 4.0
        self.assertTrue(any("recommended tile" in e for e in sc.validate(bad)))
        bad = copy.deepcopy(contract)
        bad["bindings"][0]["owner"] = "FORGE"
        self.assertTrue(any("LUMEN owner" in e for e in sc.validate(bad)))
        bad = copy.deepcopy(contract)
        bad["geometry_policy"]["changed"] = True
        self.assertTrue(any("geometry_policy" in e for e in sc.validate(bad)))
        bad = copy.deepcopy(contract)
        bad["bindings"][0]["operation"] = "assign MeshStandardMaterial"
        self.assertTrue(any("renderer-specific" in e for e in sc.validate(bad)))


if __name__ == "__main__":
    unittest.main()
