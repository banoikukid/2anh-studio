#!/usr/bin/env python3
"""Read-only, scoped PPTX layout diagnostics for PPStudio flat SVG exports.

This is NOT a PowerPoint renderer. Widths use the shared upstream estimator.
A clear report cannot certify glyph rasterization, clipping or aesthetics.
No repair, font substitution, external resources or model calls are performed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "ppt-master" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.enum.shapes import MSO_SHAPE_TYPE
from svg_to_pptx.drawingml.elements import _estimate_text_runs_width

SCHEMA = "ppstudio.pptx-layout.v1"
EMU_PER_PT = 12700
EMU_PER_PX = 9525
# Advisory threshold, not a native renderer's error bound.
TOLERANCE_PT = 2.0
MAX_BYTES = 25 * 1024 * 1024
MAX_SLIDES = 100
MAX_SHAPES = 10000


class ReviewRequired(ValueError):
    pass


def _rect(shape):
    return tuple(float(getattr(shape, x)) / EMU_PER_PT
                 for x in ("left", "top", "width", "height"))


def _contains(outer, inner, tol=TOLERANCE_PT):
    x, y, w, h = outer
    a, b, c, d = inner
    return (a >= x - tol and b >= y - tol and
            a + c <= x + w + tol and b + d <= y + h + tol)


def _positive_rect(rect):
    return all(math.isfinite(x) for x in rect) and rect[2] > 0 and rect[3] > 0


def _truth(value):
    return value in ("1", "true")


def _unrotated(xfrm):
    return (xfrm is not None and int(xfrm.get("rot", "0")) % 21600000 == 0
            and not _truth(xfrm.get("flipH")) and not _truth(xfrm.get("flipV")))


def _xfrm(shape):
    return shape._element.find(qn("p:spPr") + "/" + qn("a:xfrm"))


def _backing(shape):
    """Only simple filled rectangles can be candidate card backings."""
    pr = shape._element.find(qn("p:spPr"))
    if pr is None or not _unrotated(_xfrm(shape)):
        return False
    geom = pr.find(qn("a:prstGeom"))
    fill = pr.find(qn("a:solidFill"))
    return (geom is not None and geom.get("prst") in ("rect", "roundRect")
            and fill is not None and not shape.has_text_frame
            or geom is not None and geom.get("prst") in ("rect", "roundRect")
            and fill is not None and shape.has_text_frame
            and not shape.text_frame.text.strip())


def _explicit_lines(shape):
    """Read emitted native runs. Decline complex text instead of guessing."""
    tx = shape._element.find(qn("p:txBody"))
    if tx is None or not _unrotated(_xfrm(shape)) or shape.is_placeholder:
        raise ReviewRequired("non-flat-or-rotated-text")
    body = tx.find(qn("a:bodyPr"))
    if (body is None or body.get("wrap") != "none"
            or body.get("vert", "horz") != "horz"
            or body.get("anchor", "t") != "t"
            or body.find(qn("a:normAutofit")) is not None
            or int(body.get("numCol", "1")) != 1
            or int(body.get("rot", "0")) != 0):
        raise ReviewRequired("wrapped-autofit-or-complex-text")
    insets = [int(body.get(name, default)) / EMU_PER_PT for name, default in
              (("lIns", "91440"), ("tIns", "45720"),
               ("rIns", "91440"), ("bIns", "45720"))]
    if any(value < 0 for value in insets):
        raise ReviewRequired("negative-text-inset")
    # Support a single paragraph, or explicitly positioned fixed-spacing
    # paragraphs / breaks. Mixed sizes and bullets require native review.
    lines = []
    align = None
    for paragraph in tx.findall(qn("a:p")):
        pr = paragraph.find(qn("a:pPr"))
        if pr is None:
            raise ReviewRequired("inherited-paragraph-style")
        a = pr.get("algn", "l")
        if (a not in ("l", "ctr", "r") or align not in (None, a)
                or _truth(pr.get("rtl")) or int(pr.get("marL", "0"))
                or int(pr.get("marR", "0")) or int(pr.get("indent", "0"))
                or any(e.tag in {qn("a:buChar"), qn("a:buAutoNum"), qn("a:buBlip")}
                       for e in pr)):
            raise ReviewRequired("paragraph-alignment-or-bullet")
        align = a
        spacing = pr.find(qn("a:lnSpc") + "/" + qn("a:spcPts"))
        spacing_pt = int(spacing.get("val")) / 100 if spacing is not None else None
        for name in ("spcBef", "spcAft"):
            node = pr.find(qn("a:" + name))
            if node is not None and any(e.get("val", "0") != "0" for e in node):
                raise ReviewRequired("paragraph-spacing")
        current = []
        for item in paragraph:
            if item.tag == qn("a:br"):
                if not current:
                    raise ReviewRequired("empty-explicit-line")
                lines.append((current, spacing_pt))
                current = []
            elif item.tag == qn("a:r"):
                rpr = item.find(qn("a:rPr"))
                text = item.findtext(qn("a:t"), "")
                latin = rpr.find(qn("a:latin")) if rpr is not None else None
                family = latin.get("typeface", "") if latin is not None else ""
                if (rpr is None or not family or family.startswith("+") or
                        rpr.get("sz") is None or int(rpr.get("baseline", "0"))
                        or rpr.find(qn("a:rtl")) is not None
                        or "\t" in text or "\n" in text):
                    raise ReviewRequired("inherited-font-or-complex-run")
                size = int(rpr.get("sz")) / 75
                if not 1 <= size <= 400000 / 75:
                    raise ReviewRequired("invalid-font-size")
                current.append({
                    "text": text, "font_size": size, "font_family": family,
                    "font_weight": "700" if _truth(rpr.get("b")) else "400",
                    "font_style": "italic" if _truth(rpr.get("i")) else "normal",
                    "letter_spacing": int(rpr.get("spc", "0")) / 75,
                })
            elif item.tag not in (qn("a:pPr"), qn("a:endParaRPr")):
                raise ReviewRequired("unsupported-native-text-content")
        if not current:
            raise ReviewRequired("empty-paragraph")
        lines.append((current, spacing_pt))
    if not lines:
        raise ReviewRequired("no-explicit-lines")
    sizes = {r["font_size"] for runs, _ in lines for r in runs}
    if len(sizes) != 1:
        raise ReviewRequired("mixed-font-sizes")
    size_pt = sizes.pop() * .75
    if len(lines) > 1 and any(spacing is None or spacing <= 0 for _, spacing in lines[:-1]):
        raise ReviewRequired("inherited-line-spacing")
    widths = [_estimate_text_runs_width(runs, include_headroom=False) * .75
              for runs, _ in lines]
    if not all(math.isfinite(w) and w >= 0 for w in widths):
        raise ReviewRequired("invalid-estimated-width")
    # Approximate visible line height, consistent with the existing SVG
    # estimator's 0.85em ascent + 0.35em descent. Native rendering can differ.
    height = size_pt * 1.2 + sum(spacing for _, spacing in lines[:-1])
    return insets, align or "l", max(widths), height


def _group_identity(shape):
    """Flat Studio groups have equal ext/chExt and off/chOff.
    Reject nonidentity transformations rather than invent slide coordinates.
    """
    x = shape._element.find(qn("p:grpSpPr") + "/" + qn("a:xfrm"))
    if not _unrotated(x):
        return False
    for first, second, attrs in (("off", "chOff", ("x", "y")),
                                  ("ext", "chExt", ("cx", "cy"))):
        a, b = x.find(qn("a:" + first)), x.find(qn("a:" + second))
        if a is None or b is None:
            return False
        if any(a.get(k) != b.get(k) for k in attrs):
            return False
    return True


def audit_layout(path, expected_slides=None):
    path = Path(path)
    report = {"schema": SCHEMA, "status": "FAILED", "sha256": None,
              "slide_count": 0, "native_text_shapes": 0, "measured_text_shapes": 0,
              "issues": [], "visual_acceptance": False,
              "measurement": "shared-estimator-not-native-render"}

    def issue(code, slide=None, shape=None, **details):
        item = {"code": code, **details}
        if slide is not None:
            item["slide"] = slide
        if shape is not None:
            item["shape_id"] = int(shape.shape_id)
        report["issues"].append(item)

    if (path.suffix.lower() != ".pptx" or not path.is_file()
            or not 0 < path.stat().st_size <= MAX_BYTES):
        issue("INVALID_PPTX_FILE")
        return report
    try:
        report["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        deck = Presentation(path)
        report["slide_count"] = len(deck.slides)
        if not 1 <= len(deck.slides) <= MAX_SLIDES:
            issue("SLIDE_COUNT_LIMIT")
            return report
        if expected_slides is not None and len(deck.slides) != expected_slides:
            issue("SLIDE_COUNT_MISMATCH", expected=expected_slides)
            return report
        canvas = (0., 0., deck.slide_width / EMU_PER_PT, deck.slide_height / EMU_PER_PT)
        total = 0

        def walk(shapes, index, in_group=False, identity=True):
            nonlocal total
            backgrounds = []
            for shape in shapes:
                total += 1
                if total > MAX_SHAPES:
                    raise ReviewRequired("shape-count-limit")
                if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                    if not _group_identity(shape):
                        issue("UNSUPPORTED_GROUP_TRANSFORM", index, shape)
                        walk(shape.shapes, index, True, False)
                    else:
                        walk(shape.shapes, index, True, identity)
                    continue
                if in_group and identity and _backing(shape):
                    rect = _rect(shape)
                    if _positive_rect(rect):
                        backgrounds.append(rect)
                if not shape.has_text_frame or not shape.text_frame.text.strip():
                    continue
                report["native_text_shapes"] += 1
                if not identity:
                    continue
                try:
                    frame = _rect(shape)
                    if not _positive_rect(frame):
                        raise ReviewRequired("invalid-frame")
                    (l, t, r, b), align, width, height = _explicit_lines(shape)
                    x, y, w, h = frame
                    available_w, available_h = w - l - r, h - t - b
                    if available_w <= 0 or available_h <= 0:
                        raise ReviewRequired("no-text-area")
                    report["measured_text_shapes"] += 1
                    if width > available_w + TOLERANCE_PT or height > available_h + TOLERANCE_PT:
                        issue("TEXT_FRAME_OVERFLOW_RISK", index, shape,
                              estimated_pt=[round(width, 2), round(height, 2)],
                              available_pt=[round(available_w, 2), round(available_h, 2)])
                    start = x + l
                    if align == "ctr":
                        start += (available_w - width) / 2
                    elif align == "r":
                        start += available_w - width
                    visible = (start, y + t, width, height)
                    if not _contains(canvas, visible):
                        issue("TEXT_OUTSIDE_SLIDE_RISK", index, shape)
                    # Only earlier, same-group, filled rectangular siblings
                    # are considered. No global card inference. Multiple
                    # possible containers are ambiguous, not an automatic fix.
                    candidates = [bg for bg in backgrounds
                                  if _contains(bg, (start, y + t, 0., 0.))]
                    if len(candidates) == 1 and not _contains(candidates[0], visible):
                        issue("TEXT_OUTSIDE_BACKING_RISK", index, shape)
                    elif len(candidates) > 1:
                        issue("AMBIGUOUS_TEXT_BACKING", index, shape)
                except (ReviewRequired, ValueError, TypeError) as exc:
                    # No slide text in diagnostics.
                    issue("TEXT_REVIEW_REQUIRED", index, shape,
                          reason=str(exc) if isinstance(exc, ReviewRequired)
                          else "unsupported-native-geometry")

        for index, slide in enumerate(deck.slides, 1):
            before = report["native_text_shapes"]
            walk(slide.shapes, index)
            if report["native_text_shapes"] == before:
                issue("NO_NATIVE_TEXT_ON_SLIDE", index)
        report["status"] = "NEEDS_REVIEW" if report["issues"] else "STATIC_CLEAR"
    except Exception as exc:
        issue("PPTX_LAYOUT_AUDIT_FAILED", reason=type(exc).__name__)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pptx", type=Path)
    parser.add_argument("--expected-slides", type=int)
    args = parser.parse_args(argv)
    if args.expected_slides is not None and not 1 <= args.expected_slides <= MAX_SLIDES:
        parser.error("--expected-slides must be 1..100")
    report = audit_layout(args.pptx, args.expected_slides)
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return {"STATIC_CLEAR": 0, "NEEDS_REVIEW": 2, "FAILED": 1}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
