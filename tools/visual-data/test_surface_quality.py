import contextlib
import io
import json
import pathlib
import random
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageDraw

from surface_inventory import variant_role
from surface_quality import (analyze_material, grid_correlation, header_audit,
                             load_provider_dimensions, main, pair_metrics,
                             perceptual_hash, scale_audit, seam_metrics,
                             variant_for_role, write_contact_sheet)


def noise_image(size=(64, 64), seed=7):
    generator = random.Random(seed)
    image = Image.new("RGB", size)
    image.putdata([(generator.randrange(256), generator.randrange(256),
                    generator.randrange(256)) for _ in range(size[0] * size[1])])
    return image


def tileable_noise(size=(64, 64), seed=7):
    image = noise_image(size, seed)
    width, height = size
    pixels = image.load()
    for y in range(height):
        pixels[width - 1, y] = pixels[0, y]
    for x in range(width):
        pixels[x, height - 1] = pixels[x, 0]
    return image


def hard_seam(size=(64, 64)):
    image = Image.new("RGB", size, (0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((size[0] // 2, 0, size[0] - 1, size[1] - 1), fill=(255, 255, 255))
    return image


class SurfaceQualityTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name).resolve()
        self.assets = self.root / "assets"
        self.assets.mkdir()
        self.output = self.root / "report.json"

    def save(self, name, image, fmt=None):
        path = self.assets / name
        image.save(path, fmt)
        return name

    def material(self, identity, base, normal=None, category="road", scale=None,
                 provider="ambientCG", pixels=(64, 64)):
        variants = [{"role": "base_color", "path": base, "sha256": "0" * 64,
                     "pixels": list(pixels), "color_space": "sRGB", "bytes": 1}]
        if normal:
            variants.append({"role": "normal_gl", "path": normal, "sha256": "1" * 64,
                             "pixels": list(pixels), "color_space": "linear", "bytes": 1})
        return {"id": identity, "source_id": identity, "provider": provider,
                "license": "CC0-1.0", "source_page": "https://example.invalid",
                "category": category, "declared_scale_cm": scale,
                "variants": variants, "missing_required_maps": [],
                "runtime_ready": False}

    def analyze(self, material, max_side=64):
        return analyze_material(self.assets, material, max_side, max_side)

    def test_variant_role_handles_web_ambient_and_polyhaven_names(self):
        self.assertEqual(variant_role("web-diffuse.jpg"), "base_color")
        self.assertEqual(variant_role("bundles/Rock001-2K/normal_dx.jpg"), "normal_dx")
        self.assertEqual(variant_role("aerial_grass_rock_diff_2k.jpg"), "base_color")
        self.assertEqual(variant_role("aerial_grass_rock_nor_gl_2k.jpg"), "normal_gl")
        self.assertIsNone(variant_role("thumbnail.png"))

    def test_variant_for_role_prefers_original(self):
        material = {"variants": [
            {"role": "base_color", "path": "web-diffuse.jpg", "pixels": [512, 512]},
            {"role": "base_color", "path": "diffuse.jpg", "pixels": [2048, 2048]}]}
        self.assertEqual(variant_for_role(material, "base_color")["path"], "diffuse.jpg")

    def test_seam_metrics_flags_hard_edge_and_passes_tileable_noise(self):
        hard = seam_metrics(hard_seam())
        self.assertTrue(hard["horizontal"]["flagged"])
        self.assertGreater(hard["horizontal"]["seam"], 0.15)
        smooth = seam_metrics(tileable_noise())
        self.assertFalse(smooth["horizontal"]["flagged"])
        self.assertFalse(smooth["vertical"]["flagged"])
        self.assertLess(smooth["horizontal"]["seam"], 0.001)

    def test_perceptual_hash_is_stable_under_recompression_and_brightness(self):
        image = noise_image((128, 128), seed=11)
        jpeg = io.BytesIO()
        image.save(jpeg, "JPEG", quality=80)
        loaded = Image.open(io.BytesIO(jpeg.getvalue())).convert("RGB")
        distance = (perceptual_hash(image) ^ perceptual_hash(loaded)).bit_count()
        self.assertLessEqual(distance, 2)
        brighter = image.point(lambda value: min(255, value + 10))
        self.assertLessEqual((perceptual_hash(image) ^ perceptual_hash(brighter)).bit_count(), 2)

    def test_grid_correlation_separates_matching_and_distinct_layouts(self):
        first = noise_image(seed=1)
        second = noise_image(seed=2)
        left = list(first.convert("L").resize((16, 16)).get_flattened_data())
        right = list(second.convert("L").resize((16, 16)).get_flattened_data())
        self.assertGreater(grid_correlation(left, list(left)), 0.99)
        self.assertLess(grid_correlation(left, right), 0.5)

    def test_pair_metrics_finds_near_duplicates_variants_and_distinct_content(self):
        base = tileable_noise(seed=3)
        brighter = base.point(lambda value: min(255, value + 6))
        normal = noise_image(seed=4)
        near_a = self.analyze(self.material("A", self.save("a.png", base)))
        near_b = self.analyze(self.material("B", self.save("b.png", brighter)))
        metrics = pair_metrics(near_a, near_b)
        self.assertIn("near_duplicate", metrics["reasons"])

        family = self.analyze(self.material("C", self.save("c.png", base),
                                           normal=self.save("n.png", normal)))
        family_2 = self.analyze(self.material("D", self.save("d.png", brighter),
                                              normal=self.save("n2.png", normal)))
        metrics = pair_metrics(family, family_2)
        self.assertIn("structural_family", metrics["reasons"])

        distinct = self.analyze(self.material("E", self.save("e.png", noise_image(seed=9))))
        self.assertFalse(pair_metrics(near_a, distinct)["reasons"])

    def test_header_audit_checks_dimensions_and_format(self):
        path = self.save("small.png", Image.new("RGB", (32, 32)))
        audit = header_audit(self.assets, {"variants": [
            {"path": path, "pixels": [64, 64]}]})
        self.assertEqual(audit["checked"], 1)
        self.assertEqual(len(audit["mismatches"]), 1)
        self.assertEqual(audit["mismatches"][0]["actual"], [32, 32])

        audit = header_audit(self.assets, {"variants": [
            {"path": path, "pixels": [32, 32]}]})
        self.assertEqual(audit["mismatches"], [])

        png = self.assets / "wrong.png"
        Image.new("RGB", (8, 8)).save(png, "PNG")
        png.rename(self.assets / "wrong.jpg")
        audit = header_audit(self.assets, {"variants": [
            {"path": "wrong.jpg", "pixels": [8, 8]}]})
        self.assertEqual(audit["checked"], 1)
        self.assertEqual(audit["mismatches"][0]["actual_format"], "PNG")

        audit = header_audit(self.assets, {"variants": [
            {"path": "missing.jpg", "pixels": [8, 8]}]})
        self.assertEqual(audit["checked"], 0)
        self.assertEqual(len(audit["mismatches"]), 1)

    def test_main_rejects_recorded_dimension_mismatch(self):
        path = self.save("small.png", Image.new("RGB", (32, 32)))
        material = self.material("A", path)
        material["variants"][0]["pixels"] = [64, 64]
        registry_path = self.root / "registry.json"
        registry_path.write_text(json.dumps({
            "schema": "nwe.surface.registry.v1",
            "materials": {"A": material}}), encoding="utf-8")
        argv = ["surface_quality.py", "--registry", str(registry_path),
                "--source", str(self.assets), "--output", str(self.output)]
        with mock.patch("sys.argv", argv):
            self.assertEqual(main(), 1)

    def test_main_rejects_a_registry_that_was_not_exported(self):
        registry_path = self.root / "raw.json"
        registry_path.write_text(json.dumps({"assets": {}}), encoding="utf-8")
        argv = ["surface_quality.py", "--registry", str(registry_path),
                "--source", str(self.assets), "--output", str(self.output)]
        with mock.patch("sys.argv", argv), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                main()
        self.assertEqual(raised.exception.code, 2)
        self.assertFalse(self.output.exists())

    def test_scale_audit_matches_conflicts_gaps_and_density(self):
        base = self.save("tile.png", tileable_noise())
        materials = {
            "A": self.material("A", base, scale=[100, 50], pixels=(1000, 500)),
            "B": self.material("B", base, scale=[100, 50]),
            "C": self.material("C", base),
            "D": self.material("D", base),
            "E": self.material("E", base, scale=[200, 200], provider="Poly Haven"),
        }
        details, files = load_provider_dimensions([str(self._provider_file({
            "A": [100, 50], "B": [90, 50], "C": [100, 50]}))])
        report = scale_audit(materials, details)
        self.assertEqual(files, ["provider.json"])
        self.assertEqual(report["status_counts"]["declared_conflicts_with_provider"], 1)
        self.assertEqual(report["status_counts"]["provider_record_not_in_registry"], 1)
        self.assertEqual(report["status_counts"]["undeclared"], 1)
        self.assertEqual(report["status_counts"]["declared_without_provider_record"], 1)
        self.assertEqual(len(report["conflicts"]), 1)
        self.assertEqual(report["materials"]["A"]["densities"][0]["px_per_cm"], [10.0, 10.0])

        anisotropic = scale_audit(
            {"A": self.material("A", base, scale=[90, 90], pixels=(2048, 1024))}, {})
        self.assertTrue(anisotropic["materials"]["A"]["densities"][0]["nonuniform"])

    def _provider_file(self, dimensions):
        payload = {"assets": [{"id": key, "dimensions": {"width": value[0], "height": value[1]}}
                              for key, value in dimensions.items()]}
        path = self.root / "provider.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_main_writes_report_and_rejects_output_inside_source(self):
        base = self.save("tile.png", tileable_noise())
        registry = {"schema": "nwe.surface.registry.v1",
                    "materials": {"A": self.material("A", base, scale=[100, 50])}}
        registry_path = self.root / "registry.json"
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        argv = ["surface_quality.py", "--registry", str(registry_path),
                "--source", str(self.assets), "--output", str(self.output)]
        with mock.patch("sys.argv", argv):
            self.assertEqual(main(), 0)
        self.assertTrue(self.output.is_file())
        report = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(report["material_count"], 1)
        self.assertIn("scale", report)

        inside = self.assets / "report.json"
        argv[-1] = str(inside)
        with mock.patch("sys.argv", argv), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                main()
        self.assertEqual(raised.exception.code, 2)
        self.assertFalse(inside.exists())

    def test_main_returns_failure_on_provider_scale_conflict(self):
        base = self.save("tile.png", tileable_noise())
        registry = {"schema": "nwe.surface.registry.v1",
                    "materials": {"A": self.material("A", base, scale=[100, 50])}}
        registry_path = self.root / "registry.json"
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        provider = self._provider_file({"A": [90, 50]})
        argv = ["surface_quality.py", "--registry", str(registry_path),
                "--source", str(self.assets), "--output", str(self.output),
                "--provider-details", str(provider)]
        with mock.patch("sys.argv", argv):
            self.assertEqual(main(), 1)

    def test_contact_sheet_is_written_for_candidates(self):
        base = tileable_noise(seed=3)
        brighter = base.point(lambda value: min(255, value + 6))
        left = self.analyze(self.material("A", self.save("a.png", base)))
        right = self.analyze(self.material("B", self.save("b.png", brighter)))
        metrics = pair_metrics(left, right)
        pair = {"a": "A", "b": "B", **metrics}
        path = self.root / "sheet.png"
        self.assertTrue(write_contact_sheet(self.assets, {"A": left, "B": right},
                                            [pair], path))
        self.assertTrue(path.is_file())


if __name__ == "__main__":
    unittest.main()
