#!/usr/bin/env python3
"""Original synthetic Vietnamese showcase using PPStudio's existing native exporter."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from xml.etree import ElementTree as ET

from ppstudio_design import PROFILES, SKILL, contract
sys.path.insert(0, str(SKILL / "scripts"))

from attribution_guard import require_skill_integrity
from svg_quality.checker import SVGQualityChecker
from svg_to_pptx.pptx_package.builder import create_pptx_with_native_svg
from text_measure import wrap_text
from ppstudio_pptx_layout import audit_layout
from ppstudio_render_audit import audit_rendered_text
from kiem_co_chu import kiem_trang
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
TITLE = "AI trong công việc văn phòng"
SUBTITLE = "Soạn thảo, tự động hóa và kiểm tra."
STEPS = (("Soạn thảo", "Gợi ý dàn ý và bản nháp."),
         ("Tự động hóa", "Chuẩn hóa tác vụ lặp lại."),
         ("Kiểm tra", "Đối chiếu nguồn và dữ liệu."))
COUNTS = (4, 3, 3)
PRINCIPLES = ("Bảo mật dữ liệu", "Đối chiếu nguồn", "Duyệt bản cuối")
NOTE = "Nguồn: Số liệu giả định để minh họa."
CLOSING = "AI hỗ trợ. Con người quyết định."
EXPECTED = (
    ("PPSTUDIO / DEMO", TITLE, SUBTITLE),
    ("Ba điểm AI tăng tốc", *(v for pair in STEPS for v in pair)),
    ("Ví dụ: 10 đầu việc", "10", "Tổng số đầu việc",
     *(v for (name, _), n in zip(STEPS, COUNTS) for v in (name, str(n))), NOTE),
    (CLOSING, *PRINCIPLES),
)


def el(parent, tag, **attrs):
    return ET.SubElement(parent, f"{{{NS}}}{tag}", {k: str(v) for k, v in attrs.items()})


class Page:
    def __init__(self, design, role):
        self.design = design
        self.p = design["palette"]
        self.t = design["type_px"]
        self.root = ET.Element(f"{{{NS}}}svg", {"viewBox": "0 0 1280 720",
                               "data-pptx-page-role": role})
        self.serial = 0
        self.rect(0, 0, 1280, 720, "background")

    def group(self, bounds):
        # The existing SVG checker requires ordinary root modules to declare
        # their actual root-coordinate layout zones. Never default to canvas.
        x, y, w, h = bounds
        if not all(math.isfinite(v) for v in bounds) or (
                x < 0 or y < 0 or w <= 0 or h <= 0 or
                x + w > 1280 or y + h > 720):
            raise ValueError(f"Invalid showcase module bounds: {bounds}")
        self.serial += 1
        return el(self.root, "g", id=f"module-{self.serial:02}",
                  **{"data-pptx-bounds": " ".join(map(str, bounds))})

    def rect(self, x, y, w, h, fill, radius=0, parent=None):
        attrs = dict(x=x, y=y, width=w, height=h, fill=self.p[fill])
        if radius:
            attrs["rx"] = radius
        return el(self.root if parent is None else parent, "rect", **attrs)

    def circle(self, x, y, r, fill):
        el(self.root, "circle", cx=x, cy=y, r=r, fill=self.p[fill])

    def rule(self, x1, y1, x2, y2, color="accent", width=2, parent=None):
        el(self.root if parent is None else parent, "line",
           x1=x1, y1=y1, x2=x2, y2=y2,
           stroke=self.p[color], **{"stroke-width": width})

    def document_motif(self, x, y, w, h, parent=None):
        # Original native vector illustration: a draft with a checked line.
        # No new copy, fabricated data, image dependencies or font glyphs.
        self.rect(x, y, w, h, "background", 12, parent)
        self.rect(x+18, y+17, w-36, 9, "accent", 3, parent)
        for j, frac in enumerate((.74, .58, .68)):
            self.rect(x+18, y+44+22*j, (w-36)*frac, 6, "muted", 3, parent)
        cy = y+h-26
        self.rule(x+w-42, cy-2, x+w-32, cy+7, width=4, parent=parent)
        self.rule(x+w-32, cy+7, x+w-15, cy-12, width=4, parent=parent)

    def block(self, text, x, y, w, h, role="body", color="ink",
              bold=False, parent=None):
        size = self.t[role]
        family = self.design["fonts"]["title" if role in ("cover", "title") else "body"]
        weight = "700" if bold else "400"
        lines, _, oversized = wrap_text(text, size=size, family=family,
                                        weight=weight, max_width=w - 20)
        leading = math.ceil(size * 1.35)
        if oversized or (len(lines)-1)*leading + 1.5*size > h:
            raise ValueError(f"Showcase text does not fit: {text!r}")
        if " ".join(lines) != text:
            raise ValueError("Unexpected change to fixture copy")
        node = self.group((x, y, w, h)) if parent is None else parent
        for i, line in enumerate(lines):
            el(node, "text", x=x, y=y+size+leading*i, fill=self.p[color],
               **{"font-family": family, "font-size": size,
                  "font-weight": weight}).text = line

    def heading(self, text):
        self.block(text, 72, 48, 1130, 100, "title", bold=True)
        self.rule(72, 160, 1208, 160, width=1)

    def panel(self, x, y, w, h):
        node = self.group((x, y, w, h))
        self.rect(x, y, w, h, "surface", self.design["space_px"]["radius"], node)
        return node

    def svg(self):
        return ET.tostring(self.root, encoding="unicode") + "\n"


def cover(d):
    p = Page(d, "cover")
    if d["id"] == "executive-editorial":
        p.rule(72, 98, 72, 610, width=4)
        # Visual review of a3c0922: the original vertical empty panel did
        # not communicate anything. A document motif relates to office work.
        p.rect(970, 140, 238, 402, "surface", 4)
        p.document_motif(994, 213, 190, 246)
        p.block("PPSTUDIO / DEMO", 106, 100, 700, 55, "label", "accent", True)
        p.block(TITLE, 106, 190, 820, 252, "cover", bold=True)
        p.block(SUBTITLE, 106, 465, 820, 140, color="muted")
    elif d["id"] == "learning-story":
        p.rect(72, 84, 1136, 520, "surface", 28)
        p.block("PPSTUDIO / DEMO", 120, 116, 900, 55, "label", "accent", True)
        # Bring the subtitle into the reading block. The lower journey
        # graphic conveys the three successive office activities without
        # adding or repeating any of the slide's text.
        p.block(TITLE, 120, 190, 1000, 156, "cover", bold=True)
        p.block(SUBTITLE, 120, 351, 1000, 100, color="muted")
        p.rule(170, 526, 1110, 526, width=3)
        for i, x in enumerate((170, 640, 1110)):
            p.circle(x, 526, 24 if i == 2 else 16, "accent")
    else:
        p.block("PPSTUDIO / DEMO", 72, 90, 650, 60, "label", "accent", True)
        p.block(TITLE, 72, 188, 690, 285, "cover", bold=True)
        p.block(SUBTITLE, 72, 490, 690, 140, color="muted")
        p.rect(820, 88, 388, 544, "surface", 36)
        p.rule(1014, 218, 1014, 500, width=3)
        for y in (218, 359, 500):
            p.circle(1014, y, 42, "accent")
            p.rule(998, y, 1011, y+13, "on_accent", 5)
            p.rule(1011, y+13, 1032, y-12, "on_accent", 5)
    return p.svg()


def applications(d):
    p = Page(d, "content")
    p.heading(EXPECTED[1][0])
    if d["id"] == "modern-soft":
        slots = ((72, 205, 504, 420), (616, 205, 592, 197), (616, 428, 592, 197))
        for i, ((label, desc), (x, y, w, h)) in enumerate(zip(STEPS, slots)):
            card = p.panel(x, y, w, h)
            p.block(label, x+32, y+(38 if i == 0 else 16), w-64, 72,
                    "body", "accent", True, card)
            p.block(desc, x+32, y+(112 if i == 0 else 84), w-64,
                    105 if i == 0 else 110, parent=card)
            if i == 0:
                # Fill the useful lower region of the asymmetric hero card
                # with an editable drafting illustration, not another label.
                p.document_motif(x+32, y+239, w-64, 151, card)
    else:
        learning = d["id"] == "learning-story"
        if learning:
            p.rule(112, 258, 112, 548, width=3)
        for i, (label, desc) in enumerate(STEPS):
            y = 202+145*i
            if learning:
                p.circle(112, y+55, 27, "accent")
            left = 166 if learning else 72
            p.block(label, left, y+10, 385, 100, bold=True)
            p.block(desc, 565 if learning else 510, y+10,
                    625 if learning else 680, 106, color="muted")
            p.rule(left, y+127, 1208, y+127, width=1)
    return p.svg()


def data_example(d):
    p = Page(d, "content")
    p.heading(EXPECTED[2][0])
    style = d["id"]
    if style == "modern-soft":
        card = p.panel(72, 204, 332, 385)
        p.block("10", 108, 260, 260, 130, "cover", "accent", True, card)
        p.block("Tổng số đầu việc", 108, 412, 260, 155, parent=card)
    else:
        p.block("10", 72, 254, 310, 130, "cover", "accent", True)
        p.block("Tổng số đầu việc", 72, 403, 310, 150)
        p.rule(409, 217, 409, 590, width=1)
    for i, ((label, _), n) in enumerate(zip(STEPS, COUNTS)):
        y = 213+123*i
        p.block(label, 450, y, 440, 65, "label", bold=True)
        p.block(str(n), 1118, y, 80, 65, "label", "accent", True)
        if style == "learning-story":
            for j in range(4):
                p.circle(470+64*j, y+84, 18, "accent" if j<n else "surface")
        else:
            radius = 10 if style == "modern-soft" else 0
            p.rect(450, y+65, 630, 24, "surface", radius)
            p.rect(450, y+65, 630*n/max(COUNTS), 24, "accent", radius)
    p.block(NOTE, 72, 630, 1130, 55, "source", "muted")
    return p.svg()


def closing(d):
    p = Page(d, "ending")
    style = d["id"]
    if style == "executive-editorial":
        p.block(CLOSING, 72, 146, 640, 380, "cover", bold=True)
        p.rule(722, 124, 722, 596)
        for i, label in enumerate(PRINCIPLES):
            y = 180+135*i
            p.block(label, 770, y, 420, 100, bold=True)
            p.rule(770, y+108, 1208, y+108, width=1)
    else:
        p.block(CLOSING, 72, 85, 1130, 275, "cover", bold=True)
        p.rect(72, 378, 1136, 242, "surface", 28)
        learning = style == "learning-story"
        if learning:
            p.rule(124, 438, 1156, 438, width=3)
        for i, label in enumerate(PRINCIPLES):
            x = 104+368*i
            if learning:
                p.circle(x+22, 438, 17, "accent")
            elif i < 2:
                p.rule(x+340, 433, x+340, 576, width=1)
            p.block(label, x, 482, 320, 120, "label", "accent", True)
    return p.svg()


def pages(profile_id):
    design = contract(profile_id)
    return tuple(fn(design) for fn in (cover, applications, data_example, closing))


def tokens(text):
    return Counter(unicodedata.normalize("NFC", text).split())


def native_text(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from native_text(shape.shapes)
        elif shape.has_text_frame and shape.text_frame.text.strip():
            yield shape.text_frame.text


def render_preview(pptx, output, expected=EXPECTED):
    """Secondary LibreOffice evidence, not native PowerPoint acceptance."""
    soffice, raster = shutil.which("soffice"), shutil.which("pdftoppm")
    extractor = shutil.which("pdftotext")
    if not soffice or not raster or not extractor:
        raise RuntimeError("LibreOffice Impress and Poppler required for preview")
    output.mkdir()
    with tempfile.TemporaryDirectory(prefix="ppstudio-preview-") as tmp:
        tmp = Path(tmp)
        subprocess.run([soffice, "-env:UserInstallation="+(tmp/"profile").as_uri(),
                        "--headless", "--convert-to", "pdf", "--outdir", str(tmp),
                        str(pptx.resolve())], check=True, timeout=120)
        pdf = tmp / (pptx.stem+".pdf")
        if not pdf.is_file() or not pdf.stat().st_size:
            raise RuntimeError("No preview PDF")
        # Extract text from the same PDF used for rasterization.
        bbox = tmp / "render-text.html"
        subprocess.run([extractor, "-bbox-layout", str(pdf), str(bbox)],
                       check=True, timeout=120)
        text_report = audit_rendered_text(bbox, expected, expected_page_pt=(960, 540))
        text_report["pdf_sha256"] = hashlib.sha256(pdf.read_bytes()).hexdigest()
        subprocess.run([raster, "-r", "96", "-png", str(pdf), str(output/"slide")],
                       check=True, timeout=120)
    from PIL import Image
    images = sorted(output.glob("slide-*.png"))
    if len(images) != len(expected):
        raise RuntimeError("Preview count mismatch")
    for image in images:
        with Image.open(image) as im:
            im.load()
            if im.width<800 or im.height<450 or abs(im.width/im.height-16/9)>.02:
                raise RuntimeError("Preview geometry mismatch")
            if all(a==b for a,b in im.convert("RGB").getextrema()):
                raise RuntimeError("Uniform blank preview")
    return [x.name for x in images], text_report


def review_evidence(svg_files, preview_dir, preview_names, pptx_sha256):
    """Bind pending visual review to the exact SVG/PPTX/PNG bytes."""
    rubric = SKILL / "references" / "visual-review.md"
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    if len(svg_files) != len(preview_names):
        raise ValueError("Review evidence page count mismatch")
    return {
        "schema": "ppstudio.visual-evidence.v1",
        "status": "PENDING_VISUAL_REVIEW",
        "renderer": "libreoffice-secondary",
        "pptx_sha256": pptx_sha256,
        "rubric": "references/visual-review.md",
        "rubric_sha256": digest(rubric),
        "pages": [{
            "slide": i,
            "source": f"svg_output/{svg.name}",
            "source_sha256": digest(svg),
            "preview": f"preview/{name}",
            "preview_sha256": digest(preview_dir / name),
            "page_role": ET.parse(svg).getroot().get("data-pptx-page-role"),
        } for i, (svg, name) in enumerate(zip(svg_files, preview_names), 1)],
        "visual_acceptance": False,
    }


def build_deck(profile_id, output, svg_pages, expected, preview=False):
    """Shared synthetic-deck QA and export; caller supplies original pages/copy."""
    if not svg_pages or len(svg_pages) != len(expected):
        raise ValueError("Showcase source and expected page count mismatch")
    require_skill_integrity()
    work = Path(output) / profile_id
    svg_dir = work / "svg_output"
    svg_dir.mkdir(parents=True, exist_ok=False)
    svg_files = []
    checker = SVGQualityChecker(quick_generate=True)
    for i, svg in enumerate(svg_pages, 1):
        path = svg_dir / f"{i:02}_showcase.svg"
        path.write_text(svg, encoding="utf-8")
        result = checker.check_file(str(path), expected_format="ppt169")
        if result["errors"]:
            raise RuntimeError(f"{profile_id}/{path.name}: {result['errors']}")
        _, font_errors, _ = kiem_trang(path, 24., 28.)
        if font_errors:
            raise RuntimeError(f"{profile_id}/{path.name}: {font_errors}")
        svg_files.append(path)
    out = work / f"{profile_id}.pptx"
    if not create_pptx_with_native_svg(
            svg_files, out, resource_root=work, canvas_format="ppt169",
            pptx_structure="flat", transition=None, animation=None,
            enable_notes=False, verbose=False, workers=1, primary_language="vi-VN"):
        raise RuntimeError("Native PPTX export failed")
    report = audit_layout(out, len(expected))
    deck = Presentation(out)
    report["native_content_preserved"] = len(deck.slides)==len(expected) and all(
        tokens(" ".join(native_text(slide.shapes)))==tokens(" ".join(expected_copy))
        for slide, expected_copy in zip(deck.slides, expected))
    report["profile"] = profile_id
    report["preview_engine"] = "libreoffice-secondary" if preview else None
    report["preview_files"] = []
    if preview:
        report["preview_files"], rendered = render_preview(out, work/"preview", expected)
        rendered["pptx_sha256"] = report["sha256"]
        report["render_text_audit"] = rendered
        render_report = work/"render-text-audit.json"
        render_report.write_text(json.dumps(rendered, indent=2), encoding="utf-8")
        evidence = review_evidence(svg_files, work/"preview",
                                   report["preview_files"], report["sha256"])
        evidence["render_text_audit"] = {
            "path": render_report.name,
            "sha256": hashlib.sha256(render_report.read_bytes()).hexdigest(),
            "status": rendered["status"],
        }
        (work/"visual-evidence.json").write_text(
            json.dumps(evidence, indent=2), encoding="utf-8")
    (work/"report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if report["status"]!="STATIC_CLEAR" or not report["native_content_preserved"]:
        raise RuntimeError(f"{profile_id}: layout or native content check failed: {report}")
    if preview and report["render_text_audit"]["status"] != "RENDER_TEXT_CLEAR":
        raise RuntimeError(f"{profile_id}: rendered text needs review: {report['render_text_audit']}")
    return report


def build_profile(profile_id, output, preview=False):
    return build_deck(profile_id, output, pages(profile_id), EXPECTED, preview)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--profile", choices=tuple(PROFILES))
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=False)
    reports = [build_profile(p, args.output, args.preview)
               for p in ([args.profile] if args.profile else PROFILES)]
    print(json.dumps({"status": "STATIC_CLEAR", "profiles": reports,
                      "visual_acceptance": False}, ensure_ascii=True, indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
