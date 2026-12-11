#!/usr/bin/env python3
"""Illustration sampler: three original editable vector slides and real QA.

The botanical composition is inspired by a paper/editorial visual direction;
no source image is copied or embedded. These are independent synthetic
examples rather than an actual lesson or a user document.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from ppstudio_design import contract
from ppstudio_illustrations import illustration, NS
from ppstudio_showcase import Page, build_deck

DECK = "illustration-editorial"
MOTIFS = ("botanical", "open-book", "office-desk")
EXPECTED = (
    ("KHÁM PHÁ THIÊN NHIÊN", "Thực vật tạo ra thức ăn như thế nào?",
     "MỤC TIÊU BÀI HỌC", "Hiểu sự quang hợp.", "Nêu các yếu tố cần thiết."),
    ("HỌC TẬP", "Đọc để hiểu", "Kết nối ý tưởng với kiến thức.",
     "Ghi lại điều quan trọng."),
    ("CÔNG VIỆC", "AI trong công việc", "Soạn thảo và kiểm tra.",
     "Con người duyệt bản cuối."),
)
PALETTE = {"background":"#F6F2E7", "surface":"#E9E5D5", "ink":"#30382C",
           "muted":"#536143", "accent":"#3F633B", "on_accent":"#FFFFFF"}
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
S = "{"+NS+"}"


def _design():
    # Reuse the editorial typography and standard Page/QA pipeline.
    d=contract("executive-editorial")
    d["palette"]=dict(PALETTE)
    d["type_px"]={"cover":64,"title":48,"body":38,"label":32,"source":24}
    d["space_px"]["radius"]=4
    return d


def _paper():
    p=Page(_design(),"cover")
    # Thin framing, not an extra card or a competing decoration.
    for inset,color,width in ((20,"muted",1),(27,"surface",2)):
        ET.SubElement(p.root,S+"rect",{
            "x":str(inset),"y":str(inset),"width":str(1280-2*inset),
            "height":str(720-2*inset),"fill":"none",
            "stroke":p.p[color],"stroke-width":str(width)})
    return p


def _art(p,motif,slot):
    p.root.append(illustration(motif,slot,module_id="hero-illustration",
                               palette=p.p))


def botanical():
    p=_paper()
    copy=EXPECTED[0]
    p.block(copy[0],72,60,610,54,"label","accent",True)
    # Render failure 48780242329: the ordinary Georgia title frames were
    # estimated at 492/509px instead of using the reserved 610px column.
    # LibreOffice rewrapped two lines and collided with their successors.
    # Reuse the exporter's explicit native text frame contract. Keep the
    # editorial font, font size, copy and baseline grid unchanged.
    p.block(copy[1],72,133,610,270,"cover")
    title=p.root[-1]
    for line in title.findall(S+"text"):
        top=int(line.get("y"))-64
        line.set("data-pptx-frame",f"72 {top} 610 87")
    panel=p.panel(72,428,610,212)
    p.block(copy[2],96,447,562,55,"label","accent",True,panel)
    p.block(copy[3],96,508,562,60,parent=panel)
    p.block(copy[4],96,568,562,62,parent=panel)
    _art(p,"botanical",(712,60,500,600))
    return p.svg()


def book():
    p=_paper()
    copy=EXPECTED[1]
    _art(p,"open-book",(72,92,530,536))
    p.block(copy[0],646,102,550,54,"label","accent",True)
    p.block(copy[1],646,182,550,120,"cover")
    p.rule(646,326,1196,326,width=1)
    p.block(copy[2],646,362,550,115)
    p.block(copy[3],646,505,550,115,color="muted")
    return p.svg()


def office():
    p=_paper()
    copy=EXPECTED[2]
    p.block(copy[0],72,102,590,54,"label","accent",True)
    p.block(copy[1],72,182,590,210,"cover")
    p.rule(72,410,662,410,width=1)
    p.block(copy[2],72,438,590,80)
    p.block(copy[3],72,534,590,110,color="muted")
    _art(p,"office-desk",(702,92,510,536))
    return p.svg()


def pages():
    return (botanical(),book(),office())


def native_vector_audit(pptx,svg_pages):
    """Prove the authored illustration groups are native editable geometry.

    For this restricted fixture there is exactly one motif group per slide.
    Compare expected path/circle counts to native group children, require
    custom path geometry including curves, and reject pictures. This is not
    a pixel-fidelity or aesthetic assessment.
    """
    report={"schema":"ppstudio.native-vector-evidence.v1","status":"FAILED",
            "pptx_sha256":hashlib.sha256(Path(pptx).read_bytes()).hexdigest(),
            "slides":[],"visual_acceptance":False}
    with ZipFile(pptx) as package:
        for i,(motif,svg) in enumerate(zip(MOTIFS,svg_pages),1):
            source=ET.fromstring(svg)
            group=next(g for g in source.findall(S+"g")
                       if g.get("id")=="hero-illustration")
            paths=len(group.findall(S+"path"))
            circles=len(group.findall(S+"circle"))
            slide=ET.fromstring(package.read(f"ppt/slides/slide{i}.xml"))
            pictures=len(slide.findall(".//"+P+"pic"))
            matches=[]
            for native in slide.findall(".//"+P+"grpSp"):
                children=native.findall(P+"sp")
                geometry=[sp.find(P+"spPr/"+A+"custGeom") for sp in children]
                native_paths=[g for g in geometry if g is not None]
                native_circles=sum(
                    geom is not None and geom.get("prst")=="ellipse"
                    for geom in (sp.find(P+"spPr/"+A+"prstGeom") for sp in children))
                if (len(children)==paths+circles and len(native_paths)==paths
                        and native_circles==circles and len(native)==len(children)+2):
                    curves=sum(len(g.findall(".//"+A+"cubicBezTo"))+
                               len(g.findall(".//"+A+"quadBezTo")) for g in native_paths)
                    matches.append((len(native_paths),native_circles,curves))
            valid=(paths>0 and len(matches)==1 and matches[0][2]>0 and pictures==0)
            report["slides"].append({
                "slide":i,"motif":motif,"expected_paths":paths,
                "expected_circles":circles,"matching_native_groups":len(matches),
                "native_paths":matches[0][0] if len(matches)==1 else 0,
                "native_circles":matches[0][1] if len(matches)==1 else 0,
                "curve_commands":matches[0][2] if len(matches)==1 else 0,
                "picture_shapes":pictures,"native_vector_clear":valid,
            })
    if len(report["slides"])==len(MOTIFS) and all(
            item["native_vector_clear"] for item in report["slides"]):
        report["status"]="NATIVE_VECTOR_CLEAR"
    return report


def build(output,preview=False):
    source=pages()
    result=build_deck(DECK,output,source,EXPECTED,preview)
    work=Path(output)/DECK
    proof=native_vector_audit(work/(DECK+".pptx"),source)
    (work/"native-vector-audit.json").write_text(json.dumps(proof,indent=2),encoding="utf-8")
    if proof["status"]!="NATIVE_VECTOR_CLEAR":
        raise RuntimeError(f"Native vector verification failed: {proof}")
    result["native_vector_audit"]=proof
    (work/"report.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--preview",action="store_true")
    args=parser.parse_args(argv)
    print(json.dumps(build(args.output,args.preview),ensure_ascii=True,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
