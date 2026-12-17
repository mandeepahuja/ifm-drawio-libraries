"""Adds the masters that were missing from the libraries: AL1000 / AL1010 / AL1020 / AL1030 (IP67, 4 Class A + 4 Class B ports), the cabinet masters
AL1901 / AL1921 / AL1930 / AL1940 / AL1950 / AL1970 (IP20, push-in terminals) and AL1322 (same housing and picture as the AL13x2 entry).

  - two new library entries (AL1000 family, AL1010) with the product picture from ifm.com and one snap point per socket
  - the two existing cabinet entries (3x RJ45, 2x RJ45) get a snap point for every connector the datasheet lists, and the scale of the libraries
    (1.154 px per mm: 125.7 mm tall = 145 px)
  - catalog-index.json (part number -> entry) and parts-index.json (description, US list price)

Snap point order is the one diagram-engine.js expects of a master: Ethernet in, Ethernet out (or the two IoT ports), power in, [power out], [IoT], then the IO-Link ports.
The pictures were read from ifm.com with a real browser (see the log of the work in BUILD_LOG); the positions were measured on a 2x grid and checked with
drawio_lib verify. Run once; running it again replaces the same entries.

usage:  python add_new_masters.py <folder with the downloaded pictures AL1000.png AL1010.png AL1950.png> [--apply]
"""
import argparse
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
SKILL = Path.home() / ".copilot" / "skills" / "drawio-ifm-library" / "scripts"
sys.path.insert(0, str(SKILL))
import drawio_lib as d  # noqa: E402

LIB = REPO / "ifm - IO-Link masters, hubs & switches.xml"
PX_PER_MM = 240 / 208.0     # the master library scale: 208 mm = 240 px

# Ethernet in/out, power in/out, then X01...X08: the picture of the IP67 master has the sockets in two columns
COLS = (0.275, 0.746)
IP67_POINTS = [(COLS[0], 0.163), (COLS[1], 0.163), (COLS[0], 0.375), (COLS[1], 0.375),
               (COLS[0], 0.513), (COLS[1], 0.513), (COLS[0], 0.632), (COLS[1], 0.632),
               (COLS[0], 0.756), (COLS[1], 0.756), (COLS[0], 0.880), (COLS[1], 0.880)]

# Cabinet masters: the terminal plugs sit on the top and bottom edge (two plugs deep on each side); the snap points are at the left / right of the
# plug block, one per port, so the cable leaves sideways. The X31 supply plug is at the bottom of the housing; its point is on the left, above the RJ45 sockets.
TERM = [(0.18, 0.30)] + [(0.18, 0.05), (0.18, 0.15), (0.18, 0.89), (0.18, 0.96), (0.82, 0.05), (0.82, 0.15), (0.82, 0.89), (0.82, 0.96)]
CAB3_POINTS = [(0.285, 0.515), (0.580, 0.515), TERM[0], (0.285, 0.650)] + TERM[1:]      # X22, X21, X31, X23 (IoT), X01...X08
CAB2_POINTS = [(0.255, 0.505), (0.565, 0.505)] + TERM                                   # IoT in, IoT out, X31, X01...X08

NEW = {
    "AL1000": {"title": "AL1000 / AL1020 / AL1030 - IO-Link master IP67 8P, 4 Class A + 4 Class B (3 models)", "label": "AL1000", "mm": 212, "points": IP67_POINTS,
               "skus": ["AL1000", "AL1020", "AL1030"]},
    "AL1010": {"title": "AL1010 - IO-Link master IP67 8P, 4 Class A + 4 Class B (PROFIBUS)", "label": "AL1010", "mm": 212, "points": IP67_POINTS, "skus": ["AL1010"]},
}
CABINET = {
    "Cabinet IO-Link master AL19xx (3x RJ45)": {"title": "AL19x1 - Cabinet IO-Link master IP20, 3x RJ45 (5 models)", "label": "AL1921", "points": CAB3_POINTS,
                                                "skus": ["AL1901", "AL1921", "AL1930", "AL1940", "AL1970"]},
    "Cabinet IO-Link master AL19xx (2x RJ45)": {"title": "AL1950 - Cabinet IO-Link master IP20, IoT, 2x RJ45", "label": "AL1950", "points": CAB2_POINTS, "skus": ["AL1950"],
                                                "picture": "AL1950"},     # the old library picture of this one was mirrored
}
DESC = {   # description for parts-index.json: product type; interface; size
    "AL1322": "IO-Link master with EtherNet/IP interface; Ethernet; IO-Link; EtherNet/IP; 208 x 59.3 x 38.4 mm",
    "AL1901": "IO-Link master with Profinet interface; Ethernet; IO-Link; PROFINET; 125.7 x 50 x 105.3 mm; IP 20",
    "AL1921": "IO-Link master with EtherNet/IP interface; Ethernet; IO-Link; EtherNet/IP; 125.7 x 50 x 105.3 mm; IP 20",
    "AL1930": "IO-Link master with EtherCAT interface; Ethernet; IO-Link; EtherCAT; 125.7 x 50 x 105.3 mm; IP 20",
    "AL1940": "IO-Link master with Modbus TCP interface; Ethernet; IO-Link; Modbus TCP; 125.7 x 50 x 105.3 mm; IP 20",
    "AL1950": "IO-Link master with IoT interface; Ethernet; IO-Link; 125.7 x 50 x 105.3 mm; IP 20",
    "AL1970": "IO-Link master with POWERLINK interface; Ethernet; IO-Link; POWERLINK; 125.7 x 50 x 105.3 mm; IP 20",
    "AL1000": "IO-Link master with Profinet interface; Ethernet; IO-Link; PROFINET; 212 x 60 x 30.5 mm",
    "AL1010": "IO-Link master with Profibus interface; IO-Link; PROFIBUS; 212 x 60 x 30.5 mm",
    "AL1020": "IO-Link master with EtherNet/IP interface; Ethernet; IO-Link; EtherNet/IP; 212 x 60 x 30.5 mm",
    "AL1030": "IO-Link master with EtherCAT interface; Ethernet; IO-Link; EtherCAT; 212 x 60 x 30.5 mm",
}
PRICE = {"AL1322": 517.87, "AL1901": 560.99, "AL1921": 560.99, "AL1930": 560.99, "AL1940": 560.99, "AL1950": 539.10, "AL1970": 560.99,
         "AL1000": 991.27, "AL1010": 782.15, "AL1020": 991.27, "AL1030": 991.27}


def entry_xml(png_bytes, label, w, h, points):
    import base64
    style = ("shape=image;verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=none;imageAspect=0;aspect=fixed;html=1;"
             f"image=data:image/png,{base64.b64encode(png_bytes).decode('ascii')};")
    style += "points=[" + ",".join(f"[{x:.3f},{y:.3f},0]" for x, y in points) + "];"
    return (f'<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/><mxCell id="2" value="{label}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="0" y="0" width="{w}" height="{h}" as="geometry"/></mxCell></root></mxGraphModel>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pictures")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    pics = Path(a.pictures)
    items = d.load_library(str(LIB))
    idx = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    parts = json.loads((REPO / "parts-index.json").read_text(encoding="utf-8"))
    by_title = {it["title"]: i for i, it in enumerate(items)}
    sku_entry = {}

    # the two new IP67 entries (replaced when they exist)
    for key, spec in NEW.items():
        img = d.strip_white_bg_if_opaque(Image.open(pics / f"{key}.png").convert("RGBA"))
        clean = d.crop_and_resize(img, 420)
        h = round(spec["mm"] * PX_PER_MM)
        w = round(h * clean.width / clean.height)
        entry = {"xml": entry_xml(d.quantize_rgba_png(clean), spec["label"], w, h, spec["points"]), "w": w, "h": h, "title": spec["title"], "aspect": "fixed"}
        if spec["title"] in by_title:
            items[by_title[spec["title"]]] = entry
            i = by_title[spec["title"]]
        else:
            items.append(entry)
            i = len(items) - 1
        for s in spec["skus"]:
            sku_entry[s] = i
        idx["t"][f"0,{i}"] = [spec["title"], len(spec["points"])]
        print("entry", i, spec["title"], f"{w}x{h}", len(spec["points"]), "points")

    # the cabinet entries: all connectors, library scale, a title that says what they are
    for old, spec in CABINET.items():
        i = by_title.get(old, by_title.get(spec["title"]))
        it = items[i]
        xml = d.decode_mx_xml(it["xml"])
        h = round(125.7 * PX_PER_MM)
        w = round(h * it["w"] / it["h"])
        if spec.get("picture"):
            clean = d.crop_and_resize(d.strip_white_bg_if_opaque(Image.open(pics / f"{spec['picture']}.png").convert("RGBA")), 420)
            w = round(h * clean.width / clean.height)
            xml = entry_xml(d.quantize_rgba_png(clean), spec["label"], w, h, spec["points"])
        pts = "points=[" + ",".join(f"[{x:.3f},{y:.3f},0]" for x, y in spec["points"]) + "];"
        xml = re.sub(r"points=\[.*?\];", pts, xml)
        xml = re.sub(r'value="[^"]*"', f'value="{spec["label"]}"', xml, count=1)
        xml = re.sub(r'<mxGeometry x="0" y="0" width="\d+" height="\d+"', f'<mxGeometry x="0" y="0" width="{w}" height="{h}"', xml)
        it.update({"xml": xml, "w": w, "h": h, "title": spec["title"]})
        for s in spec["skus"]:
            sku_entry[s] = i
        idx["t"][f"0,{i}"] = [spec["title"], len(spec["points"])]
        print("entry", i, spec["title"], f"{w}x{h}", len(spec["points"]), "points")

    sku_entry["AL1322"] = by_title["AL13x2 - IO-Link master DataLine 8P + IoT (orange) (7 models)"]
    for s, i in sku_entry.items():
        idx["skus"][s] = [0, i]
        parts["p"][s] = [DESC[s], PRICE[s]]
    # the placeholder AL19XX (any other AL19xx) keeps pointing at the 3x RJ45 entry
    print("mapped:", {s: i for s, i in sorted(sku_entry.items())})
    if a.apply:
        d.save_library(str(LIB), items)
        (REPO / "catalog-index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (REPO / "parts-index.json").write_text(json.dumps(parts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("written")
    else:
        print("dry run: nothing written (use --apply)")


if __name__ == "__main__":
    main()
