"""Adds single parts to the existing libraries: a picture, the library's preset size, optional snap points, the catalog mapping (part numbers and
aliases) and, for parts that go on the quote, a description and list price in parts-index.json.

  AL5340        IO-Link illuminated pushbutton module (2 backlit keys; 1 x M12 A-coded 4-pin IO-Link connector, needs a Class A master port; no US list
                price). ifm - Display, signalling & converters.xml, next to the IO-Link displays and light towers. One snap point: the end of the M12 plug.
  Modicon M580  Schneider Electric M580 PLC (picture: the BMEP582040 processor). Controllers, PCs, IT & meters.xml, like the ControlLogix and S7 entries:
                no label, no snap points (the engine runs the Ethernet cable from the middle of the right edge), no parts-index entry (customer-supplied).

Pictures: ifm.com and se.com refuse plain downloads (403). Fetch them with a real browser (Playwright msedge, headless=False, ignore_https_errors,
ctx.request.get with the site as Referer) into tools/library-rebuild/_work/imgs:
  AL5340.png   https://media.ifm.com/dam/019ef06e-9128-7f12-b17b-df0e65ebd205/original,f_png,w_576,h_576/AL5340.png   (cropped to the module: the picture
               also shows the spare colour inserts)
  M580.jpg     https://download.se.com/files?p_Doc_Ref=BMEP582040_main_image&p_File_Type=rendition_1500_jpg

usage:  python add_parts.py [--apply]
"""
import argparse
import base64
import json
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SKILL = Path.home() / ".copilot" / "skills" / "drawio-ifm-library" / "scripts"
sys.path.insert(0, str(SKILL))
import drawio_lib as d  # noqa: E402

PARTS = [
    {"library": "ifm - Display, signalling & converters.xml", "picture": "AL5340.png", "crop": (105, 140, 255, 560),
     "title": "AL5340 - IO-Link illuminated pushbutton module (2 keys)", "label": "AL5340", "points": [(0.560, 0.985)],
     "skus": ["AL5340"], "aliases": [],
     "desc": "IO-Link illuminated pushbutton module; 2 freely programmable backlit function keys; IO-Link Class A; M12 connector A-coded 4-pin; IP 65 / IP 67",
     "price": 0},
    {"library": "Controllers, PCs, IT & meters.xml", "picture": "M580.jpg", "crop": None,
     "title": "Schneider Modicon M580 PLC", "label": "", "points": [],
     "skus": [], "aliases": ["M580", "MODICON", "MODICON M580", "SCHNEIDER", "SCHNEIDER M580", "BMEP582040"]},
]


def entry_xml(png_bytes, label, w, h, points):
    style = ("shape=image;verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=none;imageAspect=0;aspect=fixed;html=1;"
             f"image=data:image/png,{base64.b64encode(png_bytes).decode('ascii')};")
    if points:
        style += "points=[" + ",".join(f"[{x:.3f},{y:.3f},0]" for x, y in points) + "];"
    return (f'<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/><mxCell id="2" value="{label}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="0" y="0" width="{w}" height="{h}" as="geometry"/></mxCell></root></mxGraphModel>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    idx = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    parts = json.loads((REPO / "parts-index.json").read_text(encoding="utf-8"))
    libs = {}
    for spec in PARTS:
        lib = spec["library"]
        if lib not in libs:
            libs[lib] = d.load_library(str(REPO / lib))
        items = libs[lib]
        img = Image.open(HERE / "_work" / "imgs" / spec["picture"]).convert("RGBA")
        if spec["crop"]:
            img = img.crop(spec["crop"])
        canvas_max, png_max = d.preset_for(lib)
        clean = d.crop_and_resize(d.strip_white_bg_if_opaque(img), png_max)
        w, h = d.canvas_dims(clean.size, canvas_max)
        entry = {"xml": entry_xml(d.quantize_rgba_png(clean), spec["label"], w, h, spec["points"]), "w": w, "h": h, "title": spec["title"], "aspect": "fixed"}
        titles = [it["title"] for it in items]
        if spec["title"] in titles:
            i = titles.index(spec["title"])
            items[i] = entry
        else:
            items.append(entry)
            i = len(items) - 1
        li = idx["libs"].index(lib)
        idx["t"][f"{li},{i}"] = [spec["title"], len(spec["points"])]
        for s in spec["skus"]:
            idx["skus"][s] = [li, i]
            parts["p"][s] = [spec["desc"], spec["price"]]
        for al in spec["aliases"]:
            idx["aliases"][al] = [li, i]
        print("entry", li, i, spec["title"], f"{w}x{h}", len(spec["points"]), "points")
    if a.apply:
        for lib, items in libs.items():
            d.save_library(str(REPO / lib), items)
        (REPO / "catalog-index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (REPO / "parts-index.json").write_text(json.dumps(parts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("written")
    else:
        print("dry run: nothing written (use --apply)")


if __name__ == "__main__":
    main()
