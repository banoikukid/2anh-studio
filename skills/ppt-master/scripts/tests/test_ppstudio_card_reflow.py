"""Bounded Card Reflow and native export regression."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/"tools"/"vi"))
from ppstudio_card_reflow import propose_card_reflow, NS
from ppstudio_showcase import SVGQualityChecker, create_pptx_with_native_svg, kiem_trang
from ppstudio_pptx_layout import audit_layout


def fixture(text="Tự động hóa công việc văn phòng", width=350, height=300):
    return f'''<svg xmlns="{NS[1:-1]}" viewBox="0 0 1280 720" data-pptx-page-role="content">
<rect x="0" y="0" width="1280" height="720" fill="#FFFFFF"/>
<g id="title" data-pptx-bounds="64 44 1100 120"><text x="72" y="112" font-family="Calibri" font-size="48" font-weight="700" fill="#18352F">Ứng dụng AI</text></g>
<g id="card" data-pptx-bounds="72 220 {width} {height}"><rect x="72" y="220" width="{width}" height="{height}" rx="16" fill="#E6EFEA"/><text x="104" y="300" font-family="Calibri" font-size="38" fill="#18352F">{text}</text></g>
</svg>'''.encode("utf-8")


def propose(source, module="card"):
    return propose_card_reflow(source,module,hashlib.sha256(source).hexdigest())


class CardReflowTests(unittest.TestCase):
    def test_reflow_preserves_style_card_and_other_module(self):
        source=fixture()
        candidate,r=propose(source)
        self.assertEqual(r["status"],"CANDIDATE_REQUIRES_QA",r)
        self.assertFalse(r["visual_acceptance"])
        self.assertEqual(r["iterations"],1)
        self.assertEqual(r["candidate_sha256"],hashlib.sha256(candidate).hexdigest())
        original=ET.fromstring(source)
        revised=ET.fromstring(candidate)
        self.assertEqual(ET.tostring(original[0]),ET.tostring(revised[0]))
        self.assertEqual(ET.tostring(original[1]),ET.tostring(revised[1]))
        self.assertEqual(ET.tostring(original[2][0]),ET.tostring(revised[2][0]))
        self.assertEqual(original[2].attrib,revised[2].attrib)
        lines=revised[2].findall(NS+"text")
        self.assertIn(len(lines),(2,3))
        self.assertEqual(" ".join(n.text for n in lines),original[2][1].text)
        for n in lines:
            for key,value in original[2][1].attrib.items():
                if key!="y":
                    self.assertEqual(n.get(key),value)
        self.assertEqual(propose(candidate)[0],candidate)

    def test_fail_closed_and_no_change(self):
        source=fixture()
        self.assertEqual(propose_card_reflow(source,"card","0"*64)[1]["reason"],"stale-source")
        for s in (fixture(height=110),source.replace(b"Calibri",b"Unknown"),
                  source.replace(b"</text></g>",b"<tspan>extra</tspan></text></g>"),
                  source.replace(b'id="title"',b'id="card"')):
            with self.subTest(source=s[:70]):
                candidate,r=propose(s)
                self.assertEqual(candidate,s)
                self.assertEqual(r["status"],"NEEDS_REVIEW")
        short=fixture("AI")
        self.assertEqual(propose(short)[1]["status"],"NO_CHANGE")

    def test_reflow_candidate_native_export_and_existing_qa(self):
        source=fixture()
        candidate,r=propose(source)
        self.assertEqual(r["status"],"CANDIDATE_REQUIRES_QA",r)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name,data in (("before",source),("after",candidate)):
                work=root/name
                svgdir=work/"svg_output"
                svgdir.mkdir(parents=True)
                svg=svgdir/"01_fixture.svg"
                svg.write_bytes(data)
                if name=="after":
                    result=SVGQualityChecker(quick_generate=True).check_file(
                        str(svg),expected_format="ppt169")
                    self.assertEqual(result["errors"],[],result)
                    self.assertEqual(kiem_trang(svg,24.,28.)[1],[])
                out=work/"fixture.pptx"
                self.assertTrue(create_pptx_with_native_svg(
                    [svg],out,resource_root=work,canvas_format="ppt169",
                    pptx_structure="flat",transition=None,animation=None,
                    enable_notes=False,verbose=False,workers=1,primary_language="vi-VN"))
                report=audit_layout(out,1)
                if name=="before":
                    self.assertIn("TEXT_OUTSIDE_BACKING_RISK",
                                  [i["code"] for i in report["issues"]],report)
                else:
                    self.assertEqual(report["status"],"STATIC_CLEAR",report)


if __name__=="__main__":
    unittest.main()
