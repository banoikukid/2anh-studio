"""Regression for original editable illustration motifs and real native export."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "vi"))
from ppstudio_illustrations import illustration, catalog, DEFAULT_PALETTE
import ppstudio_illustration_showcase as sample
from ppstudio_showcase import tokens
from ppstudio_design import contract


class IllustrationTests(unittest.TestCase):
    def test_library_respects_slot_and_palette(self):
        self.assertEqual({x["id"] for x in catalog()["motifs"]}, set(sample.MOTIFS))
        palette = contract("learning-story")["palette"]
        for motif in sample.MOTIFS:
            for slot in ((712,60,500,600), (70,90,270,170)):
                with self.subTest(motif=motif, slot=slot):
                    g = illustration(motif, slot, palette=palette)
                    self.assertEqual(g.get("data-pptx-bounds"), " ".join(map(str, slot)))
                    self.assertEqual(ET.tostring(g), ET.tostring(
                        illustration(motif, slot, palette=palette)))
                    self.assertTrue(len(g) > 1)
                    self.assertTrue(all(node.tag in (sample.S+"path", sample.S+"circle")
                                        for node in g))
                    self.assertTrue(any("C " in node.get("d","") for node in g))
                    for node in g:
                        self.assertNotIn("transform", node.attrib)
                        self.assertNotIn("href", node.attrib)
                        self.assertIn(node.get("fill"), (*palette.values(), "none"))
                        if node.get("stroke"):
                            self.assertIn(node.get("stroke"), palette.values())

    def test_invalid_requests_fail_closed(self):
        for motif, slot, opts in (
                ("unknown",(70,90,270,170),{}),
                ("botanical",(1200,90,270,170),{}),
                ("open-book",(70,90,20,170),{}),
                ("office-desk",(70,90,float("nan"),170),{}),
                ("botanical",(70,90,270,170),{"module_id":"../x"}),
                ("botanical",(70,90,270,170),
                 {"palette":dict(DEFAULT_PALETTE,accent="url(remote)")})):
            with self.subTest(motif=motif, slot=slot):
                with self.assertRaises(ValueError):
                    illustration(motif, slot, **opts)

    def test_sampler_semantic_content_and_nonoverlapping_slots(self):
        pages = sample.pages()
        self.assertEqual(pages, sample.pages())
        self.assertEqual(len(pages), len(sample.EXPECTED))
        for svg, expected in zip(pages, sample.EXPECTED):
            root = ET.fromstring(svg)
            self.assertEqual(tokens(" ".join(
                node.text or "" for node in root.iter(sample.S+"text"))),
                tokens(" ".join(expected)))
            groups = root.findall(sample.S+"g")
            art = [g for g in groups if g.get("id") == "hero-illustration"]
            self.assertEqual(len(art), 1)
            x,y,w,h = map(float, art[0].get("data-pptx-bounds").split())
            for group in groups:
                if group is art[0]:
                    continue
                a,b,c,d = map(float,group.get("data-pptx-bounds").split())
                self.assertTrue(x+w<=a or a+c<=x or y+h<=b or b+d<=y,
                                "Illustration overlaps a reserved text zone")

    def test_botanical_title_reserves_full_native_frame(self):
        root=ET.fromstring(sample.botanical())
        title=next(g for g in root.findall(sample.S+"g")
                   if g.get("data-pptx-bounds")=="72 133 610 270")
        lines=title.findall(sample.S+"text")
        self.assertEqual(len(lines),3)
        self.assertEqual(" ".join(line.text for line in lines),sample.EXPECTED[0][1])
        for i,line in enumerate(lines):
            self.assertEqual(line.get("font-family"),"Georgia")
            self.assertEqual(line.get("font-size"),"64")
            self.assertEqual(line.get("data-pptx-frame"),f"72 {133+i*87} 610 87")

    def test_real_native_export_and_raster_negative(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = sample.build(root, preview=False)
            proof = result["native_vector_audit"]
            self.assertEqual(result["status"], "STATIC_CLEAR", result)
            self.assertTrue(result["native_content_preserved"])
            self.assertEqual(proof["status"], "NATIVE_VECTOR_CLEAR", proof)
            self.assertFalse(proof["visual_acceptance"])
            self.assertEqual(len(proof["slides"]), 3)
            for slide in proof["slides"]:
                self.assertEqual(slide["native_paths"],slide["expected_paths"])
                self.assertEqual(slide["native_circles"],slide["expected_circles"])
                self.assertGreater(slide["curve_commands"],0)
                self.assertEqual(slide["picture_shapes"],0)
            original = root / sample.DECK / (sample.DECK+".pptx")
            self.assertEqual(proof["pptx_sha256"],
                             hashlib.sha256(original.read_bytes()).hexdigest())
            # The former renderer guessed individual frame widths; verify
            # the actual native XML uses the entire reserved column and
            # fixed frames, not just metadata that the exporter ignored.
            with ZipFile(original) as src:
                xml=ET.fromstring(src.read("ppt/slides/slide1.xml"))
                title_shapes=[]
                for shape in xml.findall(".//"+sample.P+"sp"):
                    text=" ".join(n.text or "" for n in shape.findall(".//"+sample.A+"t"))
                    if text in ("Thực vật tạo ra","thức ăn như thế","nào?"):
                        title_shapes.append(shape)
                self.assertEqual(len(title_shapes),3)
                for shape in title_shapes:
                    ext=shape.find(sample.P+"spPr/"+sample.A+"xfrm/"+sample.A+"ext")
                    body=shape.find(sample.P+"txBody/"+sample.A+"bodyPr")
                    self.assertEqual(int(ext.get("cx")),610*9525)
                    self.assertEqual(int(ext.get("cy")),87*9525)
                    self.assertEqual(body.get("wrap"),"none")
                    self.assertIsNotNone(body.find(sample.A+"noAutofit"))
            # Mutate a copy of the real native package to add a picture
            # marker. The scoped XML audit must reject it, never approve
            # raster substitution merely because a vector group still exists.
            bad = root / "raster-marker.pptx"
            with ZipFile(original) as src, ZipFile(bad,"w") as dest:
                for info in src.infolist():
                    data=src.read(info.filename)
                    if info.filename=="ppt/slides/slide1.xml":
                        xml=ET.fromstring(data)
                        tree=xml.find(sample.P+"cSld/"+sample.P+"spTree")
                        ET.SubElement(tree,sample.P+"pic")
                        data=ET.tostring(xml,encoding="utf-8")
                    dest.writestr(info,data)
            rejected=sample.native_vector_audit(bad,sample.pages())
            self.assertEqual(rejected["status"],"FAILED",rejected)
            self.assertFalse(rejected["slides"][0]["native_vector_clear"])


if __name__ == "__main__":
    unittest.main()
