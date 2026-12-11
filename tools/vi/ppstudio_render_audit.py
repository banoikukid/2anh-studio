#!/usr/bin/env python3
"""Scoped read-only text audit of Poppler bbox-layout output.

This checks extracted text and word boxes, not visible ink, reading order,
font fidelity, arbitrary shape collisions or design quality.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import math
from pathlib import Path
import unicodedata
from xml.etree import ElementTree as ET

NS = "{http://www.w3.org/1999/xhtml}"
SCHEMA = "ppstudio.render-text-audit.v1"
MAX_XML_BYTES = 32 * 1024 * 1024
MAX_PAGES = 100
MAX_WORDS_PER_PAGE = 2000
TOLERANCE_PT = 2.0
OVERLAP_FRACTION = .5


def _tokens(text):
    return Counter(unicodedata.normalize("NFC", text).split())


def _box(word):
    values = tuple(float(word.attrib[k]) for k in ("xMin", "yMin", "xMax", "yMax"))
    x, y, r, b = values
    if not all(math.isfinite(v) for v in values) or r <= x or b <= y:
        raise ValueError("invalid word geometry")
    return values


def _overlap(a, b):
    dx = min(a[2], b[2]) - max(a[0], b[0])
    dy = min(a[3], b[3]) - max(a[1], b[1])
    if dx <= TOLERANCE_PT or dy <= TOLERANCE_PT:
        return False
    smaller = min((a[2]-a[0])*(a[3]-a[1]), (b[2]-b[0])*(b[3]-b[1]))
    return dx*dy > OVERLAP_FRACTION*smaller


def audit_rendered_text(layout_path, expected_pages, *, expected_page_pt=None):
    """Compare per-page NFC token counts against trusted source fragments."""
    path = Path(layout_path)
    report = {"schema": SCHEMA, "status": "FAILED", "layout_sha256": None,
              "page_count": 0, "pages": [], "issues": [],
              "measurement": "poppler-pdf-text-bounds",
              "visual_acceptance": False}

    def issue(code, **fields):
        report["issues"].append({"code": code, **fields})

    try:
        if not 1 <= len(expected_pages) <= MAX_PAGES:
            raise ValueError("invalid expected page count")
        if not path.is_file() or not 0 < path.stat().st_size <= MAX_XML_BYTES:
            issue("INVALID_RENDER_TEXT_LAYOUT")
            return report
        with path.open("rb") as stream:
            data = stream.read(MAX_XML_BYTES + 1)
        if len(data) > MAX_XML_BYTES:
            issue("INVALID_RENDER_TEXT_LAYOUT")
            return report
        report["layout_sha256"] = hashlib.sha256(data).hexdigest()
        root = ET.fromstring(data)
        if root.tag != NS+"html":
            raise ValueError("unexpected layout format")
        pages = root.findall(NS+"body/"+NS+"doc/"+NS+"page")
        report["page_count"] = len(pages)
        if len(pages) != len(expected_pages):
            issue("RENDER_PAGE_COUNT_MISMATCH", expected=len(expected_pages),
                  actual=len(pages))
            return report
        for index, (page, expected) in enumerate(zip(pages, expected_pages), 1):
            w, h = float(page.attrib["width"]), float(page.attrib["height"])
            if not all(math.isfinite(v) and v > 0 for v in (w, h)):
                raise ValueError("invalid rendered page size")
            if expected_page_pt is not None and (
                    abs(w-expected_page_pt[0]) > TOLERANCE_PT or
                    abs(h-expected_page_pt[1]) > TOLERANCE_PT):
                issue("RENDER_PAGE_GEOMETRY_MISMATCH", slide=index)
            words = page.findall(".//"+NS+"word")
            if len(words) > MAX_WORDS_PER_PAGE:
                issue("RENDER_WORD_LIMIT", slide=index)
                return report
            source = _tokens(" ".join(expected))
            rendered = _tokens(" ".join("".join(word.itertext()) for word in words))
            missing, extra = sum((source-rendered).values()), sum((rendered-source).values())
            if missing or extra:
                issue("RENDER_TEXT_MISMATCH", slide=index,
                      missing_tokens=missing, extra_tokens=extra)
            boxes = [_box(word) for word in words]
            outside = [i+1 for i, (x,y,r,b) in enumerate(boxes)
                       if x < -TOLERANCE_PT or y < -TOLERANCE_PT or
                       r > w+TOLERANCE_PT or b > h+TOLERANCE_PT]
            # Count intersections without storing an unbounded pair list.
            count, sample = 0, []
            ordered = sorted(enumerate(boxes, 1), key=lambda pair: pair[1][1])
            active = []
            for j, box in ordered:
                active = [(k, other) for k, other in active
                          if other[3] > box[1]+TOLERANCE_PT]
                for k, other in active:
                    if _overlap(box, other):
                        count += 1
                        if len(sample) < 10:
                            sample.append((k, j))
                active.append((j, box))
            if outside:
                issue("RENDER_WORD_OUTSIDE_PAGE_RISK", slide=index,
                      word_indices=outside)
            if count:
                issue("RENDER_WORD_OVERLAP_RISK", slide=index,
                      pair_count=count, sample_pairs=sample)
            report["pages"].append({
                "slide": index, "expected_tokens": sum(source.values()),
                "rendered_tokens": sum(rendered.values()),
                "missing_tokens": missing, "extra_tokens": extra,
                "outside_words": len(outside), "overlapping_pairs": count,
            })
        report["status"] = "NEEDS_REVIEW" if report["issues"] else "RENDER_TEXT_CLEAR"
    except (OSError, ET.ParseError, KeyError, ValueError, TypeError, OverflowError) as exc:
        issue("RENDER_TEXT_AUDIT_FAILED", reason=type(exc).__name__)
    return report
