"""Regression for headless design profiles; no model calls or rendering."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "vi"))
import ppstudio_design as design


def luminance(color):
    values = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
    return sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + .05) / (low + .05)


class DesignProfileTests(unittest.TestCase):
    def test_catalog_and_bundled_references(self):
        catalog = design.catalog()
        self.assertEqual(catalog["default"], "modern-soft")
        self.assertEqual({x["id"] for x in catalog["profiles"]}, set(design.PROFILES))
        for profile in design.PROFILES:
            with self.subTest(profile=profile):
                c = design.contract(profile)
                self.assertEqual(c["schema"], design.SCHEMA)
                self.assertEqual(c["canvas"], [1280, 720])
                self.assertFalse(c["visual_acceptance"])
                self.assertGreaterEqual(len(c["pages"]), 4)
                self.assertGreaterEqual(len(c["reference_guidance"]), 3)
                for path in c["references"].values():
                    self.assertTrue((design.SKILL / path).is_file())

    def test_typography_spacing_and_contrast(self):
        for profile in design.PROFILES:
            with self.subTest(profile=profile):
                c = design.contract(profile)
                t, s, p = c["type_px"], c["space_px"], c["palette"]
                self.assertGreater(t["cover"], t["title"])
                self.assertGreater(t["title"], t["body"])
                self.assertGreaterEqual(t["body"] * .75, 28)
                self.assertGreaterEqual(t["label"] * .75, 24)
                self.assertGreaterEqual(t["source"] * .75, 18)
                self.assertGreaterEqual(s["margin"], 64)
                self.assertGreaterEqual(s["padding"], 24)
                self.assertGreaterEqual(s["gutter"], 32)
                for bg in ("background", "surface"):
                    for fg in ("ink", "muted", "accent"):
                        self.assertGreaterEqual(contrast(p[fg], p[bg]), 4.5)
                self.assertGreaterEqual(contrast(p["on_accent"], p["accent"]), 4.5)

    def test_distinct_design_profiles_and_no_mutation(self):
        profiles = [design.contract(p) for p in design.PROFILES]
        self.assertEqual(len({p["palette"]["accent"] for p in profiles}), len(profiles))
        self.assertEqual(len({p["composition"] for p in profiles}), len(profiles))
        profiles[0]["palette"]["accent"] = "#000000"
        self.assertNotEqual(design.contract()["palette"]["accent"], "#000000")

    def test_unknown_profile_and_missing_reference_fail(self):
        for value in ("", "../outside", "not-a-profile"):
            with self.assertRaises(ValueError):
                design.contract(value)
        with patch.object(design, "_load_reference", return_value="broken"):
            with self.assertRaises(ValueError):
                design.contract()

    def test_headless_cli_and_context(self):
        script = ROOT / "tools" / "vi" / "ppstudio_design.py"
        raw = subprocess.check_output([sys.executable, str(script), "--list"], encoding="utf-8")
        self.assertEqual(json.loads(raw), design.catalog())
        for profile in design.PROFILES:
            context = design.authoring_context(profile)
            self.assertIn(profile, context)
            self.assertIn("flat-svg-guidance", context)
            self.assertLess(len(context.encode("utf-8")), 14500)
        raw = subprocess.check_output(
            [sys.executable, str(script), "--profile", "executive-editorial"],
            encoding="utf-8")
        self.assertEqual(json.loads(raw), design.contract("executive-editorial"))


if __name__ == "__main__":
    unittest.main()
