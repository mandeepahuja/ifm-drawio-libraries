"""Adds third-party power splitters to their own library, "Third-party - Power distribution.xml", so Quick Build and Auto-Wire can wire them.

  Banner 818405 (R50-M12LM5-M12LF5-2M12F5-P)    L-coded plug in (M1), L-coded pass-through socket (F3), 2 A-coded 4-pin drops (F1, F2)
  Banner 818182 (R95-M12LM5-M12LF5-4M12F5-P13)  L-coded plug in (P IN), L-coded pass-through socket (P OUT), 4 A-coded 4-pin drops (F1-F4)

They step an L-coded supply (16 A, e.g. DN4237) down to A-coded power drops (4 A each) for A-coded masters and hubs. Ports from the Banner product manuals
247576 (R50) and 253886 (R95); the R95 drops are wired on pins 1 and 3 only (US), the R50 drops in parallel on all pins.

  - the library file (one entry per part; picture from bannerengineering.com, white background removed; snap points: input, drops, pass-through last,
    the order diagram-engine.js expects of a splitter with a pass-through)
  - catalog-index.json (the library is appended to "libs"; part number -> entry) and parts-index.json (description, no list price: 0)
  - tools/library-rebuild/third_party_ports.json (the ports, hand-entered from the manuals; build_ports_table.py merges it) and ports-table.json

Size: the ifm power library scale, 1.154 px per mm (AC2951: 208 mm = 240 px). The R50 is 93 mm wide over the connectors (manual); the R95 width is taken
from its picture with the housing as 95 mm (derived, not from a drawing).

usage:  python add_third_party_power.py [--apply]     (downloads the two pictures into _work/imgs when they are missing)
"""
import argparse
import base64
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SKILL = Path.home() / ".copilot" / "skills" / "drawio-ifm-library" / "scripts"
sys.path.insert(0, str(SKILL))
import drawio_lib as d  # noqa: E402

LIB_NAME = "Third-party - Power distribution.xml"
PX_PER_MM = 240 / 208.0
IMG = "https://www.bannerengineering.com/content/dam/banner-engineering/3d-renders/product-renders/"

PARTS = {
    "818405": {
        "title": "818405 - Banner R50 power splitter, L-code in / pass-through, 2x A-code drops (R50-M12LM5-M12LF5-2M12F5-P)",
        "picture": IMG + "molded-junction-blocks/r50/R50-M12LM5-M12LF5-2M12F5-P_view_C.psd/jcr:content/renditions/cq5dam.web.1280.1280.jpeg",
        "width_mm": 93,
        # M1 (L plug, in), F1, F2 (A drops), F3 (L pass-through)
        "points": [(0.010, 0.700), (0.080, 0.290), (0.930, 0.290), (0.990, 0.710)],
        "desc": "Banner R50 M12 power splitter; L-code (M12, 5-pin) plug in and pass-through socket, 2 x A-code (M12, 4-pin) power drops; 16 A L-code, 4 A A-code; R50-M12LM5-M12LF5-2M12F5-P",
        "ports": {"t": "pdm", "title": "power splitter, L-code to A-code (Banner R50)", "pin": {"c": "L", "k": 5}, "outs": {"n": 2, "c": "A", "k": 4},
                  "thru": {"c": "L", "k": 5}, "cap": {"di": 0, "do": 0, "ai": 0, "ao": 0}, "src": "Banner manual 247576"},
    },
    "818182": {
        "title": "818182 - Banner R95 power splitter, L-code in / pass-through, 4x A-code drops (R95-M12LM5-M12LF5-4M12F5-P13)",
        "picture": IMG + "snap-signal/r95-m12lm5-m12lf5-4m12f5-p13/R95-M12LM5-M12LF5-4M12F5-P13_View_A_Flat.psd/jcr:content/renditions/cq5dam.web.1280.1280.jpeg",
        "housing_mm": 95, "housing_frac": 0.68,
        # P IN (L plug, in), F1-F4 (A drops), P OUT (L pass-through)
        "points": [(0.990, 0.200), (0.286, 0.970), (0.427, 0.970), (0.567, 0.970), (0.708, 0.970), (0.010, 0.200)],
        "desc": "Banner R95 M12 power splitter; L-code (M12, 5-pin) plug in and pass-through socket, 4 x A-code (M12, 4-pin) power drops (pins 1 and 3); 16 A L-code, 4 A per A-code port; R95-M12LM5-M12LF5-4M12F5-P13",
        "ports": {"t": "pdm", "title": "power splitter, L-code to A-code (Banner R95)", "pin": {"c": "L", "k": 5}, "outs": {"n": 4, "c": "A", "k": 4, "pins": "1, 3"},
                  "thru": {"c": "L", "k": 5}, "cap": {"di": 0, "do": 0, "ai": 0, "ao": 0}, "src": "Banner manual 253886"},
    },
}


def entry_xml(png_bytes, label, w, h, points):
    style = ("shape=image;verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=none;imageAspect=0;aspect=fixed;html=1;"
             f"image=data:image/png,{base64.b64encode(png_bytes).decode('ascii')};")
    style += "points=[" + ",".join(f"[{x:.3f},{y:.3f},0]" for x, y in points) + "];"
    return (f'<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/><mxCell id="2" value="{label}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="0" y="0" width="{w}" height="{h}" as="geometry"/></mxCell></root></mxGraphModel>')


def picture(part, url):
    folder = HERE / "_work" / "imgs"
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{part}.jpg"
    if not f.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    return Image.open(f).convert("RGBA")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    lib_path = REPO / LIB_NAME
    items = d.load_library(str(lib_path)) if lib_path.exists() else []
    by_title = {it["title"]: i for i, it in enumerate(items)}
    idx = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    parts = json.loads((REPO / "parts-index.json").read_text(encoding="utf-8"))
    if LIB_NAME not in idx["libs"]:
        idx["libs"].append(LIB_NAME)
    li = idx["libs"].index(LIB_NAME)
    tp_file = HERE / "third_party_ports.json"
    tp = json.loads(tp_file.read_text(encoding="utf-8")) if tp_file.exists() else {}

    for pn, spec in PARTS.items():
        clean = d.crop_and_resize(d.strip_white_bg_if_opaque(picture(pn, spec["picture"])), 400)
        mm = spec["width_mm"] if "width_mm" in spec else spec["housing_mm"] / spec["housing_frac"]
        w = round(mm * PX_PER_MM)
        h = round(w * clean.height / clean.width)
        entry = {"xml": entry_xml(d.quantize_rgba_png(clean), pn, w, h, spec["points"]), "w": w, "h": h, "title": spec["title"], "aspect": "fixed"}
        if spec["title"] in by_title:
            i = by_title[spec["title"]]
            items[i] = entry
        else:
            items.append(entry)
            i = len(items) - 1
        idx["skus"][pn] = [li, i]
        idx["t"][f"{li},{i}"] = [spec["title"], len(spec["points"])]
        parts["p"][pn] = [spec["desc"], 0]
        tp[pn] = spec["ports"]
        print("entry", li, i, spec["title"], f"{w}x{h}", len(spec["points"]), "points")

    table = json.loads((REPO / "ports-table.json").read_text(encoding="utf-8"))
    table["p"].update(tp)
    if a.apply:
        d.save_library(str(lib_path), items)
        (REPO / "catalog-index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (REPO / "parts-index.json").write_text(json.dumps(parts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tp_file.write_text(json.dumps(tp, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (REPO / "ports-table.json").write_text(json.dumps(table, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("written")
    else:
        print("dry run: nothing written (use --apply)")


if __name__ == "__main__":
    main()
