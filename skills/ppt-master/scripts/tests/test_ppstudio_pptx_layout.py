"""Post-export PPTX diagnostics: real native export plus synthetic mutations."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "vi"))
from ppstudio_pptx_layout import audit_layout
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.shapes import MSO_SHAPE_TYPE
from svg_to_pptx.pptx_package.builder import create_pptx_with_native_svg


class PptxLayoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.svg = self.root / "01_native.svg"
        self.pptx = self.root / "fixture.pptx"

    def export(self, overflow=False):
        # A minimal synthetic deck, not the original PC2 Workshop deck.
        text = "Tự động hóa" if not overflow else "Tự động hóa công việc văn phòng"
        card_width = 540 if not overflow else 190
        self.svg.write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" data-pptx-page-role="content">
<rect x="0" y="0" width="1280" height="720" fill="#F8FAF8"/>
<g id="title" data-pptx-bounds="64 44 1100 120"><text x="72" y="112" font-size="48" font-family="Calibri" font-weight="700" fill="#18352F">Ứng dụng AI</text></g>
<g id="card" data-pptx-bounds="72 220 1080 330">
<rect x="72" y="220" width="{card_width}" height="260" rx="24" fill="#E6EFEA"/>
<text x="104" y="320" font-size="38" font-family="Calibri" fill="#18352F">{text}</text>
</g></svg>''', encoding="utf-8")
        self.assertTrue(create_pptx_with_native_svg(
            [self.svg], self.pptx, resource_root=self.root, canvas_format="ppt169",
            pptx_structure="flat", transition=None, animation=None,
            enable_notes=False, verbose=False, workers=1, primary_language="vi-VN"))
        self.assertTrue(self.pptx.is_file())

    def test_native_export_clear_read_only(self):
        self.export()
        sha = hashlib.sha256(self.pptx.read_bytes()).hexdigest()
        report = audit_layout(self.pptx, 1)
        self.assertEqual(report["status"], "STATIC_CLEAR", report)
        self.assertEqual(report["native_text_shapes"], 2)
        self.assertEqual(report["measured_text_shapes"], 2)
        self.assertEqual(report["sha256"], sha)
        self.assertFalse(report["visual_acceptance"])
        self.assertEqual(hashlib.sha256(self.pptx.read_bytes()).hexdigest(), sha)

    def test_native_export_detects_card_overflow_risk(self):
        self.export(overflow=True)
        report = audit_layout(self.pptx, 1)
        self.assertEqual(report["status"], "NEEDS_REVIEW", report)
        self.assertIn("TEXT_OUTSIDE_BACKING_RISK", [i["code"] for i in report["issues"]])

    def test_native_frame_narrowed_after_export(self):
        self.export()
        deck = Presentation(self.pptx)
        for shape in deck.slides[0].shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                for child in shape.shapes:
                    if child.has_text_frame and child.text_frame.text.strip():
                        child.width = Pt(40)
        deck.save(self.pptx)
        report = audit_layout(self.pptx, 1)
        self.assertEqual(report["status"], "NEEDS_REVIEW", report)
        self.assertIn("TEXT_FRAME_OVERFLOW_RISK", [i["code"] for i in report["issues"]])

    def test_unsupported_wrap_and_group_transform_never_clear(self):
        self.export()
        deck = Presentation(self.pptx)
        for shape in deck.slides[0].shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                shape.rotation = 10
        deck.save(self.pptx)
        report = audit_layout(self.pptx)
        self.assertEqual(report["status"], "NEEDS_REVIEW", report)
        self.assertIn("UNSUPPORTED_GROUP_TRANSFORM", [i["code"] for i in report["issues"]])

    def test_count_mismatch_and_invalid_package(self):
        self.export()
        self.assertEqual(audit_layout(self.pptx, 2)["status"], "FAILED")
        self.pptx.write_bytes(b"not a pptx")
        self.assertEqual(audit_layout(self.pptx)["status"], "FAILED")


if __name__ == "__main__":
    unittest.main()
