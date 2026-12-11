#!/usr/bin/env python3
"""Original, local editable vector motifs for PPStudio's flat SVG contract.

All geometry is emitted in root coordinates, without transforms, external
assets, fonts, gradients, raster images, or SVG-use references. The illustration
is a semantic support/focal element, not a mandatory decoration. The caller
chooses a relevant motif, provides a reserved layout slot and palette, and
runs the existing SVG/PPTX/render QA. This is not an unrestricted image API.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from xml.etree import ElementTree as ET

NS = "http://www.w3.org/2000/svg"
SCHEMA = "ppstudio.native-illustrations.v1"
COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,79}\Z")
ROLES = ("background", "surface", "ink", "muted", "accent", "on_accent")
DEFAULT_PALETTE = dict(background="#F6F2E7", surface="#DDD8BD",
                       ink="#354634", muted="#788653", accent="#52734A",
                       on_accent="#FFFFFF")
CATALOG = {
    "botanical": "Organic plant, leaves, stem and roots; nature, growth or introductory botany.",
    "open-book": "Curved open pages; learning, reading or knowledge.",
    "office-desk": "Person working at a laptop; office, productivity or training.",
}


def catalog():
    return {"schema": SCHEMA, "mode": "editable-flat-vector",
            "motifs": [{"id": key, "intent": value} for key, value in CATALOG.items()],
            "selection": "Use only when relevant to the intended message. Reserve a non-overlapping illustration slot. For other subjects, author original supported paths instead of forcing a motif."}


def _num(n):
    return format(n, ".4f").rstrip("0").rstrip(".") or "0"


class _Drawing:
    """Draw from a trusted 100x100 coordinate system with uniform fit."""
    def __init__(self, module_id, bounds, palette):
        if not isinstance(module_id, str) or not IDENT.fullmatch(module_id):
            raise ValueError("Invalid illustration module id")
        if len(bounds) != 4 or any(isinstance(v, bool) or not isinstance(v,(int,float))
                                   or not math.isfinite(v) for v in bounds):
            raise ValueError("Invalid illustration slot")
        x,y,w,h = bounds
        if min(w,h)<48 or min(x,y)<0 or x+w>1280 or y+h>720:
            raise ValueError("Illustration slot outside supported canvas")
        if set(palette) != set(ROLES) or any(not isinstance(v,str) or not COLOR.fullmatch(v)
                                             for v in palette.values()):
            raise ValueError("Invalid illustration palette")
        self.p = palette
        self.scale = min(w,h)/100
        self.x = x+(w-100*self.scale)/2
        self.y = y+(h-100*self.scale)/2
        self.group = ET.Element(f"{{{NS}}}g", {"id":module_id,
                        "data-pptx-bounds":" ".join(_num(v) for v in bounds)})

    def path(self, commands, fill=None, stroke=None, width=1):
        data=[]
        for op, *coords in commands:
            if op not in ("M","L","C","Q","Z") or len(coords)!={"M":2,"L":2,"C":6,"Q":4,"Z":0}[op]:
                raise ValueError("Invalid original motif geometry")
            if any(not 4<=v<=96 for v in coords):
                raise ValueError("Motif control point outside safe area")
            data.append(op)
            for i,v in enumerate(coords):
                data.append(_num((self.x if i%2==0 else self.y)+v*self.scale))
        attrs={"d":" ".join(data), "fill":self.p[fill] if fill else "none"}
        if stroke:
            attrs.update(stroke=self.p[stroke], **{"stroke-width":_num(width*self.scale)})
        ET.SubElement(self.group,f"{{{NS}}}path",attrs)

    def circle(self,cx,cy,r,fill):
        if min(cx-r,cy-r)<4 or max(cx+r,cy+r)>96:
            raise ValueError("Motif circle outside safe area")
        ET.SubElement(self.group,f"{{{NS}}}circle",
                      dict(cx=_num(self.x+cx*self.scale),cy=_num(self.y+cy*self.scale),
                           r=_num(r*self.scale),fill=self.p[fill]))


def _botanical(d):
    # Separate stems, leaves and roots remain individually editable.
    d.path([("M",48,83),("C",49,64,51,46,58,19)],stroke="muted",width=.75)
    for start,end in (((51,64),(33,54)),((54,48),(69,40)),
                      ((52,58),(33,36)),((49,73),(64,66))):
        x,y=start; a,b=end
        d.path([("M",x,y),("Q",(x+a)/2,y-5,a,b)],stroke="muted",width=.6)
    d.path([("M",58,33),("C",48,27,49,15,62,6),
            ("C",71,16,67,28,58,33),("Z",)],"accent")
    d.path([("M",45,45),("C",29,48,20,40,19,28),
            ("C",32,25,45,30,45,45),("Z",)],"ink")
    d.path([("M",55,53),("C",56,40,69,32,82,34),
            ("C",81,48,68,57,55,53),("Z",)],"accent")
    d.path([("M",45,64),("C",32,67,24,61,24,51),
            ("C",36,47,46,54,45,64),("Z",)],"muted")
    d.path([("M",50,76),("C",51,65,60,60,74,63),
            ("C",69,74,59,80,50,76),("Z",)],"ink")
    for x,y in ((34,94),(42,95),(49,96),(58,95),(64,91)):
        d.path([("M",48,82),("Q",48,y-6,x,y)],stroke="muted",width=.55)


def _open_book(d):
    # Curved page silhouette and intentionally open center gutter.
    d.path([("M",12,30),("C",29,23,42,27,50,38),
            ("C",59,26,74,23,88,30),("L",88,77),
            ("C",71,69,60,73,50,81),("C",38,73,26,70,12,77),
            ("Z",)],"accent")
    d.path([("M",17,25),("C",30,21,43,26,49,35),("L",49,73),
            ("C",39,66,28,64,17,69),("Z",)],"background",stroke="muted",width=.8)
    d.path([("M",51,35),("C",61,25,73,21,83,25),("L",83,69),
            ("C",72,64,62,66,51,73),("Z",)],"background",stroke="muted",width=.8)
    for y in (39,47,55):
        d.path([("M",23,y),("Q",35,y-3,43,y+3)],stroke="muted",width=.9)
        d.path([("M",57,y+3),("Q",69,y-3,77,y)],stroke="muted",width=.9)
    d.path([("M",66,26),("L",72,25),("L",72,46),
            ("L",69,43),("L",66,47),("Z",)],"accent")


def _office_desk(d):
    # Human silhouette, relaxed curved arm, screen and desk. Not a portrait.
    d.circle(44,29,12,"surface")
    d.path([("M",32,27),("C",32,10,57,10,57,29),
            ("C",51,24,46,20,41,23),("L",34,33),("Z",)],"ink")
    d.path([("M",40,42),("C",23,42,19,55,20,75),("L",56,75),
            ("C",59,61,53,48,48,43),("Z",)],"accent")
    d.path([("M",30,53),("C",33,65,44,69,59,66)],
           stroke="surface",width=3.2)
    d.path([("M",54,48),("L",89,48),("L",83,71),("L",48,71),("Z",)],"ink")
    d.path([("M",57,52),("L",84,52),("L",80,67),("L",53,67),("Z",)],"surface")
    d.path([("M",46,73),("L",88,73)],stroke="ink",width=2)
    d.path([("M",10,77),("L",93,77)],stroke="muted",width=2.5)
    d.path([("M",16,79),("L",16,91),("M",86,79),("L",86,91)],stroke="muted",width=1.5)


_BUILDERS={"botanical":_botanical,"open-book":_open_book,"office-desk":_office_desk}


def illustration(motif_id, bounds, *, module_id="illustration-01", palette=None):
    """Return one root SVG group. All generated paths are original geometry."""
    if not isinstance(motif_id,str) or motif_id not in _BUILDERS:
        raise ValueError("Unknown illustration motif")
    drawing=_Drawing(module_id,bounds,DEFAULT_PALETTE if palette is None else palette)
    _BUILDERS[motif_id](drawing)
    return drawing.group


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list",action="store_true")
    parser.add_argument("--motif",choices=tuple(CATALOG))
    parser.add_argument("--bounds",nargs=4,type=float,default=(760,120,440,480))
    parser.add_argument("--id",default="illustration-01")
    args=parser.parse_args(argv)
    if args.list == bool(args.motif):
        parser.error("Select --list or --motif")
    if args.list:
        print(json.dumps(catalog(),indent=2))
    else:
        ET.register_namespace("",NS)
        print(ET.tostring(illustration(args.motif,args.bounds,module_id=args.id),encoding="unicode"))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
