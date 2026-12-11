#!/usr/bin/env python3
"""Bounded, opt-in repair proposal for a plain text label in a flat SVG card.

The caller must authorize the exact module and source digest, retain the
original bytes, run the existing SVG/font gates, export and audit the native
PPTX again, then review the render. This function does not write or publish.
It is deliberately not a general SVG editor, validator or sanitizer.
"""
from __future__ import annotations

import hashlib
import math
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "ppt-master" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from text_measure import measure_text, wrap_text

NS = "{http://www.w3.org/2000/svg}"
SCHEMA = "ppstudio.card-reflow.v1"
MAX_BYTES = 256 * 1024
MAX_LINES = 3
NUMBER = re.compile(r"-?\d+(?:\.\d+)?\Z")
COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")
FONTS = frozenset(("Arial", "Calibri", "Verdana", "Georgia", "Times New Roman"))


class NeedsReview(ValueError):
    pass


def _number(value):
    if not isinstance(value, str) or not NUMBER.fullmatch(value):
        raise NeedsReview("unsupported-coordinate")
    n = float(value)
    if not math.isfinite(n):
        raise NeedsReview("nonfinite-coordinate")
    return n


def _rect(node):
    values = tuple(_number(node.get(k)) for k in ("x", "y", "width", "height"))
    x, y, w, h = values
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x+w > 1280 or y+h > 720:
        raise NeedsReview("card-outside-canvas")
    return values


def _format(n):
    return format(n, ".6f").rstrip("0").rstrip(".")


def propose_card_reflow(source: bytes, module_id: str, expected_sha256: str):
    """Return (candidate_bytes, receipt); non-proposals return original bytes.

    Handles exactly one explicit root group containing a solid rect followed by
    one plain, left-aligned, explicitly styled text element. Refuse ambiguous
    modules, transforms, rich text, unknown fonts and insufficient room.
    No font size, family, color, card geometry or copy is changed.
    """
    digest = hashlib.sha256(source).hexdigest()
    receipt = {"schema": SCHEMA, "source_sha256": digest,
               "candidate_sha256": None, "module_id": module_id,
               "status": "NEEDS_REVIEW", "reason": None,
               "visual_acceptance": False, "iterations": 0}

    def stop(reason, status="NEEDS_REVIEW"):
        receipt["reason"], receipt["status"] = reason, status
        return source, receipt

    if digest != expected_sha256:
        return stop("stale-source")
    if not isinstance(module_id, str) or not re.fullmatch(r"[A-Za-z_][\w.-]{0,79}", module_id):
        return stop("invalid-module-id")
    if not 0 < len(source) <= MAX_BYTES:
        return stop("unsupported-source-size")
    # No DTD/entity expansion, and no change to comments/PIs elsewhere.
    if b"<!DOCTYPE" in source.upper() or b"<!ENTITY" in source.upper():
        return stop("unsupported-xml-declaration")
    try:
        root = ET.fromstring(source, parser=ET.XMLParser(
            target=ET.TreeBuilder(insert_comments=True, insert_pis=True)))
        if (root.tag != NS+"svg" or root.get("viewBox") != "0 0 1280 720" or
                set(root.attrib)-{"viewBox", "width", "height", "data-pptx-page-role"}):
            raise NeedsReview("unsupported-root")
        matches = [node for node in root.iter() if node.get("id") == module_id]
        if len(matches) != 1 or matches[0] not in list(root):
            raise NeedsReview("ambiguous-or-nested-module")
        group = matches[0]
        if group.tag != NS+"g" or set(group.attrib) != {"id", "data-pptx-bounds"}:
            raise NeedsReview("unsupported-module")
        if len(group) != 2 or (group.text or "").strip():
            raise NeedsReview("complex-card")
        card, label = group
        if (card.tag != NS+"rect" or label.tag != NS+"text" or
                len(card) or len(label) or (card.text or "").strip() or
                (card.tail or "").strip() or (label.tail or "").strip()):
            raise NeedsReview("complex-card")
        if set(card.attrib)-{"x","y","width","height","fill","rx","ry"}:
            raise NeedsReview("complex-card-style")
        if set(label.attrib)-{"x","y","font-family","font-size","font-weight","fill","text-anchor"}:
            raise NeedsReview("complex-text-style")
        if (not COLOR.fullmatch(card.get("fill","")) or
                not COLOR.fullmatch(label.get("fill","")) or
                card.get("fill").lower() == label.get("fill").lower() or
                label.get("text-anchor","start") != "start"):
            raise NeedsReview("unsupported-fill-or-anchor")
        x, y, w, h = _rect(card)
        bounds = tuple(_number(v) for v in group.get("data-pptx-bounds","").split())
        if bounds != (x,y,w,h):
            raise NeedsReview("card-module-boundary-mismatch")
        rx = _number(card.get("rx", card.get("ry","0")))
        ry = _number(card.get("ry", card.get("rx","0")))
        if not 0 <= rx <= w/2 or not 0 <= ry <= h/2:
            raise NeedsReview("unsupported-corner-radius")
        family = label.get("font-family")
        weight = label.get("font-weight","400")
        size = _number(label.get("font-size"))
        if family not in FONTS or weight not in {"400","700","normal","bold"} or not 32 <= size <= 96:
            raise NeedsReview("unsupported-font")
        text = label.text or ""
        if not 1 <= len(text) <= 180 or not text.isprintable() or " ".join(text.split()) != text:
            raise NeedsReview("unsupported-copy")
        tx, ty = _number(label.get("x")), _number(label.get("y"))
        pad = max(16., rx+4, ry+4)
        # Keep the original anchor and reserve a little additional horizontal
        # headroom for differences between the estimator and native render.
        budget = x+w-pad-tx-12
        if tx < x+pad or ty-size < y+pad or budget <= 0 or ty+size*.5 > y+h-pad:
            raise NeedsReview("insufficient-original-anchor-room")
        opts = {"size":size, "family":family, "weight":weight}
        before = measure_text(text, **opts)
        if before <= budget:
            return stop("already-fits-estimated-budget", "NO_CHANGE")
        lines, widths, oversized = wrap_text(text, max_width=budget, **opts)
        leading = math.ceil(size*1.35)
        if (oversized or not 2 <= len(lines) <= MAX_LINES or
                " ".join(lines) != text or
                ty+(len(lines)-1)*leading+size*.5 > y+h-pad or
                any(width > budget for width in widths)):
            raise NeedsReview("insufficient-room-without-font-shrink")
        # One bounded edit: replace this plain label with explicit visual
        # lines. All other elements and all font/style attributes are retained.
        # This may yield multiple editable text boxes (not a raster image).
        group.remove(label)
        for i, line in enumerate(lines):
            attrs = dict(label.attrib)
            if i:
                attrs["y"] = _format(ty+i*leading)
            node = ET.SubElement(group, NS+"text", attrs)
            node.text = line
            if i == len(lines)-1:
                node.tail = label.tail
        ET.register_namespace("", NS[1:-1])
        candidate = ET.tostring(root, encoding="utf-8")
        receipt.update(status="CANDIDATE_REQUIRES_QA", reason="plain-card-line-reflow",
                       candidate_sha256=hashlib.sha256(candidate).hexdigest(),
                       iterations=1, lines=len(lines),
                       original_width_px=round(before,2),
                       max_line_width_px=round(max(widths),2),
                       available_width_px=round(budget,2))
        return candidate, receipt
    except NeedsReview as exc:
        return stop(str(exc))
    except (ET.ParseError, TypeError, ValueError, OverflowError):
        return stop("unsupported-or-malformed-svg")
