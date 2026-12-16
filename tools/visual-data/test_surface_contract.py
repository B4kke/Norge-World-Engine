import copy
import json
import unittest

import surface_contract as sc


def variant(role, path, digest, pixels=(1024, 1024), size=1000, space="sRGB"):
    return {"role": role, "path": path, "sha256": digest, "pixels": list(pixels),
            "bytes": size, "color_space": space}


def material(source_id="Asphalt007", category="road", scale=(200, 200)):
    return {
        "id": "surface:ambientcg:" + source_id.lower(),
        "source_id": source_id,
        "provider": "ambientCG",
        "license": "CC0-1.0",
        "source_page": "https://ambientcg.com/a/" + source_id,
        "category": category,
        "declared_scale_cm": list(scale) if scale else None,
        "source_sha256": ["a" * 64],
        "variants": [
            variant("base_color", "dir/diffuse.jpg", "b" * 64, space="sRGB"),
            variant("base_color", "dir/web-diffuse.jpg", "c" * 64, pixels=(512, 512),
                    size=200, space="sRGB"),
            variant("normal_gl", "dir/normal.jpg", "d" * 64, space="linear"),
            variant("roughness", "dir/rough.jpg", "e" * 64, space="linear"),
        ],
        "missing_required_maps": [],
        "runtime_ready": False,
    }


def registry(materials):
    return {"schema": "nwe.surface.registry.v1", "materials": materials,
            "rejected": {}, "semantic_counts": {}, "candidate_coverage_by_name": {},
            "identical_base_color": []}


class ContractTest(unittest.TestCase):
    def test_projection_preserves_verified_fields_and_labels_estimates(self):
        contract = sc.build_contract(registry({m["id"]: m for m in [material()]}))
        entry = contract["materials"]["surface:ambientcg:asphalt007"]
        self.assertEqual(entry["physical"]["extent_m"], [2.0, 2.0])
        self.assertEqual(entry["physical"]["basis"], "provider-declared")
        density = entry["maps"]["base_color"]["texel_density_px_per_m"]
        self.assertEqual((density["x"], density["y"]), (512.0, 512.0))
        self.assertIn("not observed VRAM", entry["maps"]["base_color"]["gpu_estimate"]["basis"])
        self.assertEqual(entry["cost"]["transfer_bytes"], 200)
        self.assertEqual(entry["maps"]["base_color"]["color_space"], "sRGB")
        self.assertEqual(entry["maps"]["normal_gl"]["color_space"], "linear")
        self.assertEqual(sc.validate_contract(contract), [])

    def test_unknown_scale_stays_unknown(self):
        contract = sc.build_contract(registry({m["id"]: m for m in [material(scale=None)]}))
        entry = contract["materials"]["surface:ambientcg:asphalt007"]
        self.assertIsNone(entry["physical"]["extent_m"])
        self.assertEqual(entry["physical"]["basis"], "unknown")
        for record in entry["maps"].values():
            self.assertIsNone(record["texel_density_px_per_m"])

    def test_validator_rejects_unlabelled_extent(self):
        contract = sc.build_contract(registry({m["id"]: m for m in [material(scale=None)]}))
        entry = contract["materials"]["surface:ambientcg:asphalt007"]
        entry["physical"]["extent_m"] = [2.0, 2.0]
        self.assertTrue(any("unknown extent" in e for e in sc.validate_contract(contract)))

    def test_validator_rejects_renderer_and_location_leakage(self):
        contract = sc.build_contract(registry({m["id"]: m for m in [material()]}))
        entry = contract["materials"]["surface:ambientcg:asphalt007"]
        entry["semantics"]["note"] = "use MeshStandardMaterial"
        self.assertTrue(any("renderer-specific" in e for e in sc.validate_contract(contract)))
        entry["semantics"]["note"] = "made for Nannestad"
        self.assertTrue(any("location constant" in e for e in sc.validate_contract(contract)))

    def test_validator_rejects_wrong_color_space_and_missing_role(self):
        contract = sc.build_contract(registry({m["id"]: m for m in [material()]}))
        entry = contract["materials"]["surface:ambientcg:asphalt007"]
        entry["maps"]["base_color"]["color_space"] = "linear"
        del entry["maps"]["roughness"]
        errors = sc.validate_contract(contract)
        self.assertTrue(any("color space" in e for e in errors))
        self.assertTrue(any("missing required map roughness" in e for e in errors))

    def test_layer_stack_is_deterministic_and_bounded(self):
        stack = {"schema": sc.LAYER_SCHEMA, "material_id": "surface:ambientcg:asphalt007",
                 "layers": [
                     {"kind": "macro_color", "params": {"scale_m": 12, "contrast": 0.4}, "seed": 7},
                     {"kind": "detail_normal", "material_id": "surface:ambientcg:asphalt007",
                      "params": {"scale_m": 0.5, "strength": 0.3}, "seed": 7},
                     {"kind": "wetness", "params": {"amount": 0.5, "roughness_scale": 0.2},
                      "seed": 7},
                 ]}
        self.assertEqual(sc.validate_layer_stack(stack), [])
        first = sc.layer_digest(stack)
        reordered = copy.deepcopy(stack)
        reordered["layers"][0]["params"] = {"contrast": 0.4, "scale_m": 12}
        self.assertEqual(first, sc.layer_digest(reordered))
        self.assertNotEqual(first, sc.layer_digest({**stack, "material_id": "surface:x:y"}))

    def test_layer_stack_rejects_invalid_layers(self):
        stack = {"schema": sc.LAYER_SCHEMA, "material_id": "surface:ambientcg:asphalt007",
                 "layers": [{"kind": "blend", "params": {"factor": 2}, "seed": 1}]}
        errors = sc.validate_layer_stack(stack)
        self.assertTrue(any("requires material_id" in e for e in errors))
        stack["layers"] = [{"kind": "unknown", "seed": 1}]
        self.assertTrue(any("unknown kind" in e for e in sc.validate_layer_stack(stack)))
        stack["layers"] = [{"kind": "wetness", "params": {"amount": 1}, "seed": "x"}]
        self.assertTrue(any("integer seed" in e for e in sc.validate_layer_stack(stack)))
        stack["layers"] = [{"kind": "wetness", "params": {"amount": 1}, "seed": 1,
                            "shader": "wgsl"}]
        self.assertTrue(any("renderer-specific" in e for e in sc.validate_layer_stack(stack)))


    def test_layer_presets_validate_and_have_stable_digests(self):
        self.assertEqual(len(sc.LAYER_PRESETS), 7)
        for name, document in sc.LAYER_PRESETS.items():
            self.assertEqual(sc.validate_layer_stack(document), [], name)
            self.assertEqual(sc.layer_digest(document),
                             sc.layer_digest(copy.deepcopy(document)), name)

    def test_layer_preset_rejects_invalid_mask_and_blend(self):
        document = copy.deepcopy(sc.LAYER_PRESETS["wet-asphalt"])
        document["layers"][0]["blend"] = "invert"
        document["layers"][1]["mask"] = {"source": "nope", "range": [0.8, 0.2]}
        document["layers"][2]["id"] = document["layers"][1]["id"]
        errors = sc.validate_layer_stack(document)
        self.assertTrue(any("blend mode" in e for e in errors))
        self.assertTrue(any("mask source" in e for e in errors))
        self.assertTrue(any("mask range" in e for e in errors))
        self.assertTrue(any("duplicate id" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
