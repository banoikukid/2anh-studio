"""Vietnamese advance regressions for the shared author/export estimator.

These tests exercise synthetic text and bundled metrics, not an actual
PowerPoint render. See docs/ppstudio-quality-v2.md for the visual release gate.
"""
from __future__ import annotations

import sys
import unicodedata
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from svg_to_pptx.drawingml.utils import (  # noqa: E402
    estimate_text_cluster_widths,
    get_font_advances,
    split_project_text_clusters,
)
from text_measure import measure_text, wrap_text  # noqa: E402


class VietnameseTextMeasureTests(unittest.TestCase):
    def test_canonical_forms_have_same_advance_and_tracking(self):
        lines = ('Soạn thảo tài liệu', 'TỰ ĐỘNG HÓA', 'Kiểm tra: Ứng dụng AI',
                 'ĐỪNG QUÊN', 'Tiếng Việt: ă â ê ô ơ ư')
        for family in ('Arial', 'Times New Roman', 'Georgia', 'Verdana',
                       'Calibri', 'Segoe UI', 'Unlisted Sans'):
            for weight in ('400', '700'):
                for line in lines:
                    with self.subTest(family=family, weight=weight, line=line):
                        nfd = unicodedata.normalize('NFD', line)
                        self.assertEqual(len(split_project_text_clusters(line)),
                                         len(split_project_text_clusters(nfd)))
                        self.assertEqual(
                            estimate_text_cluster_widths(line, 38, weight, font_family=family),
                            estimate_text_cluster_widths(nfd, 38, weight, font_family=family),
                        )
                        self.assertAlmostEqual(
                            measure_text(line, size=38, family=family, weight=weight,
                                         letter_spacing=1.25, include_headroom=False),
                            measure_text(nfd, size=38, family=family, weight=weight,
                                         letter_spacing=1.25, include_headroom=False),
                        )

    def test_exact_bundled_accented_glyph_is_used(self):
        for family in ('Arial', 'Calibri', 'Verdana'):
            for weight in ('400', '700'):
                for style in ('normal', 'italic'):
                    advances = get_font_advances(family, weight, style)
                    for glyph in ('é', 'í', 'â', 'ô', 'Ý'):
                        with self.subTest(family=family, weight=weight, style=style, glyph=glyph):
                            self.assertIn(glyph, advances)
                            expected = [advances[glyph] * 100]
                            for text in (glyph, unicodedata.normalize('NFD', glyph)):
                                self.assertEqual(estimate_text_cluster_widths(
                                    text, 100, weight, font_family=family, font_style=style,
                                ), expected)

    def test_missing_extended_glyph_uses_conservative_related_advance(self):
        cases = (('ự', 'u'), ('ệ', 'ê'), ('ộ', 'ô'), ('Đ', 'D'), ('Ứ', 'U'))
        for weight in ('400', '700'):
            advances = get_font_advances('Verdana', weight)
            for glyph, related in cases:
                with self.subTest(glyph=glyph, weight=weight):
                    self.assertNotIn(glyph, advances)
                    actual = estimate_text_cluster_widths(glyph, 100, weight,
                                                          font_family='Verdana')[0]
                    self.assertGreaterEqual(actual, advances[related] * 100)
                    self.assertGreaterEqual(actual, 55.0 * (1.05 if weight == '700' else 1.0)
                                            - 1e-9)
                    self.assertEqual(actual, estimate_text_cluster_widths(
                        unicodedata.normalize('NFD', glyph), 100, weight,
                        font_family='Verdana',
                    )[0])
        # Concrete baseline underestimation: Verdana regular u advances 0.6328 em,
        # but missing ự previously received only the generic 0.55 em.
        self.assertGreater(estimate_text_cluster_widths(
            'ự', 100, font_family='Verdana',
        )[0], 55.0)

    def test_wrap_is_canonically_equivalent_and_keeps_text(self):
        line = 'Soạn thảo tài liệu và tự động hóa công việc'
        opts = dict(size=32, max_width=220, family='Verdana')
        a, aw, ao = wrap_text(line, **opts)
        b, bw, bo = wrap_text(unicodedata.normalize('NFD', line), **opts)
        self.assertEqual(a, [unicodedata.normalize('NFC', text) for text in b])
        self.assertEqual(aw, bw)
        self.assertEqual(ao, [])
        self.assertEqual(bo, [])
        self.assertEqual(' '.join(a), line)
        self.assertTrue(all(w <= opts['max_width'] for w in aw))

    def test_unrelated_scripts_keep_existing_fallback(self):
        # Do not alter Greek, CJK, emoji or unrelated Latin combining clusters.
        for text in ('Ω', '中', '👩🏽‍💻', '🇻🇳', 'a\u0308'):
            with self.subTest(text=text):
                self.assertEqual(
                    estimate_text_cluster_widths(text, 20, font_family='Unlisted Sans'),
                    estimate_text_cluster_widths(text, 20),
                )


if __name__ == '__main__':
    unittest.main()
