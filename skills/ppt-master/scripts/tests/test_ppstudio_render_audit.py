"""Regression checks for rendered PDF text evidence."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import unicodedata
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "vi"))
from ppstudio_render_audit import audit_rendered_text, NS


class RenderAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "bbox.html"

    def write(self, pages, width=960, height=540):
        root = ET.Element(NS+"html")
        doc = ET.SubElement(ET.SubElement(root, NS+"body"), NS+"doc")
        for words in pages:
            page = ET.SubElement(doc, NS+"page", width=str(width), height=str(height))
            line = ET.SubElement(page, NS+"line")
            for text, box in words:
                attrs = dict(zip(("xMin","yMin","xMax","yMax"), map(str, box)))
                ET.SubElement(line, NS+"word", attrs).text = text
        ET.ElementTree(root).write(self.path, encoding="utf-8", xml_declaration=True)

    def test_clear_canonical_text_and_digest(self):
        self.write([[("Tự", (10,20,45,50)),
                     (unicodedata.normalize("NFD", "động"), (55,20,110,50))]])
        report = audit_rendered_text(self.path, [("Tự động",)], expected_page_pt=(960,540))
        self.assertEqual(report["status"], "RENDER_TEXT_CLEAR", report)
        self.assertEqual(report["pages"][0]["rendered_tokens"], 2)
        self.assertEqual(report["layout_sha256"], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertFalse(report["visual_acceptance"])

    def test_missing_extra_and_duplicate_tokens(self):
        self.write([[("Kiểm",(10,20,50,40)), ("Kiểm",(60,20,100,40))]])
        report = audit_rendered_text(self.path, [("Kiểm tra",)])
        self.assertEqual(report["status"], "NEEDS_REVIEW")
        issue = report["issues"][0]
        self.assertEqual(issue["code"], "RENDER_TEXT_MISMATCH")
        self.assertEqual((issue["missing_tokens"],issue["extra_tokens"]), (1,1))
        self.assertNotIn("Kiểm", str(report))

    def test_strong_overlap_and_outside_detected(self):
        self.write([[("AI",(10,20,50,50)), ("AI",(12,21,48,48)),
                     ("Việt",(940,520,990,552))]])
        report = audit_rendered_text(self.path, [("AI AI Việt",)])
        self.assertEqual(report["status"], "NEEDS_REVIEW")
        self.assertEqual({i["code"] for i in report["issues"]},
                         {"RENDER_WORD_OUTSIDE_PAGE_RISK","RENDER_WORD_OVERLAP_RISK"})
        self.assertEqual(report["pages"][0]["overlapping_pairs"],1)
        self.assertEqual(report["pages"][0]["outside_words"],1)

    def test_minor_font_bounding_box_overlap_not_rejected(self):
        self.write([[("AI",(10,20,40,50)), ("AI",(38,20,68,50)),
                     ("AI",(10,46,40,76))]])
        report = audit_rendered_text(self.path, [("AI AI AI",)])
        self.assertEqual(report["status"], "RENDER_TEXT_CLEAR",report)

    def test_page_count_and_geometry(self):
        self.write([[("AI",(10,20,50,50))]], width=720)
        report = audit_rendered_text(self.path, [("AI",)], expected_page_pt=(960,540))
        self.assertEqual(report["status"], "NEEDS_REVIEW")
        self.assertEqual(report["issues"][0]["code"], "RENDER_PAGE_GEOMETRY_MISMATCH")
        self.assertEqual(audit_rendered_text(self.path,[("AI",),("AI",)])["status"],"FAILED")

    def test_invalid_geometry_and_xml_never_clear(self):
        self.write([[("AI",(10,20,float("nan"),50))]])
        self.assertEqual(audit_rendered_text(self.path,[("AI",)])["status"],"FAILED")
        self.path.write_text("<broken")
        self.assertEqual(audit_rendered_text(self.path,[("AI",)])["status"],"FAILED")


if __name__ == "__main__":
    unittest.main()
