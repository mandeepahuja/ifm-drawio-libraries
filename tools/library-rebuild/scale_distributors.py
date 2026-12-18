"""Scales the power distribution modules to the one px-per-mm of the master library (208 mm = 240 px), so they are drawn at their real size next to the masters.

The six entries had been made at 110 px tall for a 208 mm housing (the AC2951 looked half the size of the AL1322 it shares a housing size with).
  AC2951, AC5051: 208 x 59.3 mm (ifm.com)        -> 240 px tall
  AC2950, AC5050: 152 x 59.3 mm (ifm.com)        -> 175 px tall
  EBF017, EBC171: ifm.com gives no dimensions; the picture has the same width / height ratio and socket pitch as the 152 mm AC2950, so 152 mm
The picture and the snap points (normalised) are unchanged; only the canvas size of the entry changes.

usage:  python scale_distributors.py [--apply]
"""
import base64
import io
import re
import sys
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path.home() / ".copilot" / "skills" / "drawio-ifm-library" / "scripts"))
import drawio_lib as d  # noqa: E402

LIB = REPO / "ifm - Power supplies & distribution.xml"
PX_PER_MM = 240 / 208.0
MM = {"AC2950": 152, "AC2951": 208, "AC5050": 152, "AC5051": 208, "EBF017": 152, "EBC171": 152}


def main():
    items = d.load_library(str(LIB))
    for it in items:
        m = re.match(r"(AC2950|AC2951|AC5050|AC5051|EBF017|EBC171) ", it["title"])
        if not m:
            continue
        xml = d.decode_mx_xml(it["xml"])
        png = Image.open(io.BytesIO(base64.b64decode(re.search(r"image=data:image/png,([A-Za-z0-9+/=]+)", xml).group(1))))
        h = round(MM[m.group(1)] * PX_PER_MM)
        w = round(h * png.width / png.height)
        print(m.group(1).ljust(7), f"{it['w']}x{it['h']} -> {w}x{h}")
        xml = re.sub(r'<mxGeometry x="0" y="0" width="\d+" height="\d+"', f'<mxGeometry x="0" y="0" width="{w}" height="{h}"', xml)
        it.update({"xml": xml, "w": w, "h": h})
    if "--apply" in sys.argv:
        d.save_library(str(LIB), items)
        print("written")
    else:
        print("dry run (use --apply)")


if __name__ == "__main__":
    main()
