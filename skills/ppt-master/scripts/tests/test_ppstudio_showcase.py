"""Deterministic showcase fixture checks."""
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "vi"))
import ppstudio_showcase as showcase


class ShowcaseTests(unittest.TestCase):
    def test_same_content_and_distinct_composition(self):
        all_pages = {}
        for profile in showcase.PROFILES:
            pages = showcase.pages(profile)
            all_pages[profile] = pages
            self.assertEqual(pages, showcase.pages(profile))
            self.assertEqual(len(pages), 4)
            for svg, expected in zip(pages, showcase.EXPECTED):
                root = ET.fromstring(svg)
                text = " ".join(t.text or "" for t in root.iter("{" + showcase.NS + "}text"))
                self.assertEqual(showcase.tokens(text), showcase.tokens(" ".join(expected)))
                self.assertEqual(root.get("viewBox"), "0 0 1280 720")
                self.assertFalse(any(t.tag.split("}")[-1] in
                                     ("image", "foreignObject", "filter", "script")
                                     for t in root.iter()))
        for i in range(4):
            self.assertEqual(len({p[i] for p in all_pages.values()}), 3)

    def test_impossible_budget_is_rejected_not_shrunk(self):
        page = showcase.Page(showcase.contract("modern-soft"), "content")
        with self.assertRaises(ValueError):
            page.block("Tự động hóa công việc", 72, 80, 40, 40)


if __name__ == "__main__":
    unittest.main()
