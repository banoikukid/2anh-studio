#!/usr/bin/env python3
"""Real native/LibreOffice regression for the reported Vietnamese text failure.

The fixture uses the reported cover heading, rule and problem words, with
synthetic surrounding content. It is not the complete PC2 presentation.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "ppt-master" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from attribution_guard import require_skill_integrity
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from svg_to_pptx.pptx_package.builder import create_pptx_with_native_svg
from svg_to_pptx.drawingml.context import TEXT_FLOW_FIXED
from svg_quality.checker import SVGQualityChecker
from kiem_co_chu import kiem_trang
from ppstudio_pptx_layout import audit_layout
from ppstudio_render_audit import audit_rendered_text

NS = "{http://www.w3.org/1999/xhtml}"
TITLE = ("Thực vật tạo", "ra thức ăn", "như thế nào?")
EXPECTED = (
    ("BÀI HỌC KHOA HỌC", *TITLE,
     "Quang hợp là cách cây dùng", "ánh sáng để tạo ra thức ăn."),
    ("Công thức của quang hợp", "Cây cần", "khí carbon", "dioxide",
     "diệp lục", "chiếc lá"),
)
PAGES = (
    '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" data-pptx-page-role="cover">
<rect x="0" y="0" width="1280" height="720" fill="#F6F2E7"/>
<g id="cover-text" data-pptx-bounds="72 70 680 570">
<text x="72" y="128" font-family="Georgia" font-size="32" fill="#6A8068">BÀI HỌC KHOA HỌC</text>
<text x="72" y="226" font-family="Georgia" font-size="68" fill="#254638"><tspan x="72" dy="0">Thực vật tạo</tspan><tspan x="72" dy="82">ra thức ăn</tspan><tspan x="72" dy="82">như thế nào?</tspan></text>
<line x1="74" y1="472" x2="228" y2="472" stroke="#8A9C78" stroke-width="6"/>
<text x="72" y="546" font-family="Calibri" font-size="38" fill="#4D6254"><tspan x="72" dy="0">Quang hợp là cách cây dùng</tspan><tspan x="72" dy="54">ánh sáng để tạo ra thức ăn.</tspan></text>
</g>
<g id="plant" data-pptx-bounds="770 78 438 602"><path d="M980 530 C974 420 984 260 963 126" fill="none" stroke="#37664A" stroke-width="14"/><path d="M980 416 C924 381 868 382 824 416 C870 449 924 449 980 416Z" fill="#78966D"/></g></svg>''',
    '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" data-pptx-page-role="content">
<rect x="0" y="0" width="1280" height="720" fill="#F6F2E7"/>
<g id="process-heading" data-pptx-bounds="72 48 1136 112"><text x="72" y="112" font-family="Georgia" font-size="52" fill="#254638">Công thức của quang hợp</text></g>
<g id="process-inputs" data-pptx-bounds="72 184 320 438">
<text x="96" y="240" font-family="Georgia" font-size="38" fill="#254638">Cây cần</text>
<text x="150" y="480" font-family="Calibri" font-size="38" fill="#4D6254"><tspan x="150" dy="0">khí carbon</tspan><tspan x="150" dy="48">dioxide</tspan></text>
<text x="150" y="590" font-family="Calibri" font-size="38" fill="#4D6254">diệp lục</text>
</g>
<g id="process-leaf" data-pptx-bounds="430 184 360 480"><path d="M610 520 L610 300 Q700 270 750 330 Q690 380 610 330" fill="none" stroke="#37664A" stroke-width="8"/><text x="512" y="636" font-family="Georgia" font-size="32" fill="#37664A">chiếc lá</text></g></svg>''',
)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def walk(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from walk(shape.shapes)
        elif shape.has_text_frame and shape.text_frame.text.strip():
            yield shape


def verify_native(path):
    deck = Presentation(path)
    check(len(deck.slides) == len(EXPECTED), "slide count changed")
    for slide, expected in zip(deck.slides, EXPECTED):
        shapes = list(walk(slide.shapes))
        check([s.text_frame.text for s in shapes] == list(expected),
              "authored line order or text changed")
        for shape in shapes:
            tx = shape._element.find(qn("p:txBody"))
            body = tx.find(qn("a:bodyPr"))
            check(body.get("wrap") == "none" and body.find(qn("a:noAutofit")) is not None
                  and body.find(qn("a:spAutoFit")) is None, "native fixed frame missing")
            check(len(tx.findall(qn("a:p"))) == 1, "unexpected extra paragraph")
            for pr in tx.iter(qn("a:rPr")):
                face = pr.find(qn("a:latin"))
                check(face is not None and face.get("typeface") == "Calibri",
                      "compatibility face mismatch")
                if shape.text_frame.text not in {"dioxide"}:
                    check(pr.get("lang") == "vi-VN", "Vietnamese run language missing")


def build(output):
    require_skill_integrity()
    output.mkdir(parents=True, exist_ok=False)
    svg = output / "svg_output"
    svg.mkdir()
    files = []
    checker = SVGQualityChecker(quick_generate=True, canonical_authoring=True)
    for i, source in enumerate(PAGES, 1):
        path = svg / f"{i:02}_slide.svg"
        path.write_text(source, encoding="utf-8")
        result = checker.check_file(str(path), expected_format="ppt169")
        check(not result["errors"], str(result["errors"]))
        _, errors, _ = kiem_trang(path, 24., 28.)
        check(not errors, "font QA failed")
        files.append(path)
    pptx = output / "fixed-lines.pptx"
    check(create_pptx_with_native_svg(files, pptx, resource_root=output,
          canvas_format="ppt169", pptx_structure="flat", transition=None,
          animation=None, enable_notes=False, verbose=False, workers=1,
          text_flow=TEXT_FLOW_FIXED, primary_language="vi-VN"), "native export failed")
    verify_native(pptx)
    layout = audit_layout(pptx, 2)
    check(layout["status"] == "STATIC_CLEAR", str(layout))
    return pptx


def preview(pptx, output):
    soffice = shutil.which("soffice")
    extractor = shutil.which("pdftotext")
    raster = shutil.which("pdftoppm")
    check(soffice and extractor and raster, "secondary renderer unavailable")
    with tempfile.TemporaryDirectory(prefix="ppstudio-fixed-preview-") as folder:
        profile = Path(folder) / "profile"
        subprocess.run([soffice, "-env:UserInstallation="+profile.as_uri(),
                        "--headless", "--convert-to", "pdf", "--outdir",
                        str(output.resolve()), str(pptx.resolve())], check=True, timeout=120)
    pdf = output / (pptx.stem+".pdf")
    check(pdf.is_file() and pdf.stat().st_size > 0, "missing PDF")
    bbox = output / "render-text.html"
    subprocess.run([extractor, "-bbox-layout", str(pdf), str(bbox)], check=True, timeout=120)
    report = audit_rendered_text(bbox, EXPECTED, expected_page_pt=(960, 540))
    check(report["status"] == "RENDER_TEXT_CLEAR", str(report))
    pages = ET.parse(bbox).getroot().findall(NS+"body/"+NS+"doc/"+NS+"page")
    for index, page in enumerate(pages):
        lines = []
        for line in page.findall(".//"+NS+"line"):
            text = " ".join("".join(word.itertext()) for word in line.findall(NS+"word"))
            lines.append((unicodedata.normalize("NFC", text), line))
        observed = Counter(t for t, _ in lines)
        expected = Counter(EXPECTED[index])
        check(observed == expected, "unexpected rendered line breaks on slide "+str(index+1))
        if index == 0:
            for text, line in lines:
                if text in TITLE:
                    check(float(line.get("yMax")) < 472*.75-3,
                          "title intersects the horizontal rule")
    subprocess.run([raster, "-r", "96", "-png", str(pdf), str(output/"slide")],
                   check=True, timeout=120)
    (output/"render-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    pptx = build(args.output)
    if args.preview:
        preview(pptx, args.output)
    print(json.dumps({"status":"PPSTUDIO_FIXED_LINES_PASS", "slides":2,
                      "native_editable_lines":sum(map(len,EXPECTED)),
                      "libreoffice_rendered":args.preview,
                      "visual_acceptance":False,"provider_calls":0}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
