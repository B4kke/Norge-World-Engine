import json
import unittest

import surface_resolver as sr


def contract(materials):
    return {"schema": "nwe.surface.material-contract/2",
            "materials": {m["id"]: m for m in materials}}


def material(identity, category, source_id):
    return {"id": identity, "source_id": source_id, "provider": "ambientCG",
            "license": "CC0-1.0", "semantics": {"class": category, "subclass": None}}


LIBRARY = contract([
    material("surface:ambientcg:asphalt007", "road", "Asphalt007"),
    material("surface:ambientcg:asphalt009", "road", "Asphalt009"),
    material("surface:ambientcg:pavingstones070", "paving", "PavingStones070"),
    material("surface:ambientcg:concrete030", "facade", "Concrete030"),
    material("surface:ambientcg:concrete031", "facade", "Concrete031"),
    material("surface:ambientcg:metal048a", "metal", "Metal048A"),
    material("surface:ambientcg:wood001", "wood", "Wood001"),
    material("surface:ambientcg:grass001", "grass", "Grass001"),
    material("surface:ambientcg:snow004", "winter", "Snow004"),
])


def request(domain, subclass, attributes=None, evidence=None, request_id="r1"):
    return {"schema": sr.REQUEST_SCHEMA, "request_id": request_id,
            "object": {"id": "obj:1", "class": domain, "subclass": subclass,
                       "attributes": attributes or {}},
            "evidence": evidence or []}


class ResolverTest(unittest.TestCase):
    def test_explicit_rule_is_documented(self):
        row = sr.resolve(LIBRARY, request("road", "main", {"surface": "asphalt"}))
        self.assertEqual(row["level"], "documented")
        self.assertEqual(row["rule"], "road.asphalt")
        self.assertTrue(row["material_id"].startswith("surface:ambientcg:asphalt0"))

    def test_class_and_keyword_can_be_probable(self):
        row = sr.resolve(LIBRARY, request("building", "plaza", {"surface": "pavingstones"}))
        self.assertEqual(row["level"], "probable")
        self.assertEqual(row["material_id"], "surface:ambientcg:pavingstones070")

    def test_unknown_domain_material_is_missing(self):
        row = sr.resolve(LIBRARY, request("water", "surface"))
        self.assertEqual(row["level"], "missing")
        self.assertIsNone(row["material_id"])
        self.assertEqual(row["gap"], "water surface")

    def test_documented_gap_is_not_filled_by_a_lookalike(self):
        row = sr.resolve(LIBRARY, request("building", "glass"))
        self.assertEqual(row["level"], "missing")
        self.assertIsNone(row["material_id"])

    def test_newest_evidence_wins_and_old_stays_as_provenance(self):
        evidence = [
            {"kind": "nvdb", "field": "surface", "value": "asphalt", "source": "NVDB",
             "observed_at": "2020-01-01"},
            {"kind": "nvdb", "field": "surface", "value": "gravel", "source": "NVDB",
             "observed_at": "2026-06-01"},
        ]
        row = sr.resolve(LIBRARY, request("road", "residential", evidence=evidence))
        self.assertEqual(row["evidence_used"][0]["value"], "gravel")
        self.assertEqual([e["value"] for e in row["evidence_superseded"]], ["asphalt"])

    def test_selection_is_deterministic_and_alternatives_sorted(self):
        req = request("building", "wood_vertical")
        first = sr.resolve(LIBRARY, req)
        second = sr.resolve(LIBRARY, req)
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        scores = [row["score"] for row in first["alternatives"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_rules_are_location_free_and_renderer_free(self):
        text = json.dumps(sr.RULES).lower()
        for forbidden in ("nannestad", "three", "webgpu", "webgl", "shader", "wgsl"):
            self.assertNotIn(forbidden, text)
        domains = {rule["domain"] for rule in sr.RULES}
        self.assertLessEqual(domains, set(sr.DOMAINS))
        for rule in sr.RULES:
            if "category" in rule:
                self.assertIn(rule["category"], {c for values in sr.DOMAINS.values() for c in values})

    def test_coverage_reports_levels_and_gaps(self):
        report = sr.coverage(LIBRARY)
        self.assertEqual(report["schema"], sr.COVERAGE_SCHEMA)
        self.assertEqual(report["requests"], len(sr.PRESETS))
        self.assertIn("missing", report["levels"])
        gaps = {row["gap"] for row in report["missing"]}
        self.assertIn("water surface", gaps)


if __name__ == "__main__":
    unittest.main()
