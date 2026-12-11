"""Opt-in fixed native line mode; ordinary exports retain default behavior."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "vi"))
from ppstudio_fixed_lines_probe import build
from svg_to_pptx.drawingml.context import resolve_text_flow, TEXT_FLOW_PRESERVE, TEXT_FLOW_FIXED


class FixedLinesTests(unittest.TestCase):
    def test_default_mode_unchanged(self):
        self.assertEqual(resolve_text_flow(), TEXT_FLOW_PRESERVE)
        self.assertEqual(resolve_text_flow(TEXT_FLOW_FIXED), TEXT_FLOW_FIXED)

    def test_reported_vietnamese_native_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(build(Path(folder)/"fixed").is_file())


if __name__ == "__main__":
    unittest.main()
