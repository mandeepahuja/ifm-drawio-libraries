"""Rewrites the snap points of the six power distribution modules from the socket centres measured on their pictures (detect_pdm.py logic).
Order the engine expects: point 0 = power input, then the outputs row by row, left then right.  usage: python fix_pdm_points.py [--apply]"""
import base64, io, json, re, sys
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw
sys.path.insert(0, r"C:\Users\usahujma\.copilot\skills\drawio-ifm-library\scripts")
import drawio_lib as d

R = r"C:\Git\ifm-drawio-libraries"
F = r"C:\Users\usahujma\.copilot\session-state\b3b0dd65-a907-4990-ab98-b2e8c3824b71\files"
LIB = R + r"\ifm - Power supplies & distribution.xml"
items = d.load_library(LIB)


def blobs_of(png):
    W, H = png.size
    bg = Image.new("RGBA", png.size, (255, 255, 255, 255)); bg.alpha_composite(png)
    lab, n = ndimage.label(np.array(bg.convert("L")).astype(float) < 95)
    out = []
    for i in range(1, n + 1):
        ys, xs = np.where(lab == i)
        bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        if 0.07 * W < bw < 0.30 * W and 0.7 < bw / bh < 1.4 and len(xs) > 0.5 * bw * bh * 0.55 and 0.07 < ys.mean() / H < 0.93:
            out.append((float(xs.mean() / W), float(ys.mean() / H)))
    return out


def points(name, b):
    left = sorted([p for p in b if p[0] < 0.5], key=lambda p: p[1]); right = sorted([p for p in b if p[0] >= 0.5], key=lambda p: p[1])
    if name in ("EBF017", "EBC171"):
        lo = left[1:] if name == "EBF017" else left          # EBF017: the silver X1 plug is also found, as a shifted blob
        xl = float(np.median([p[0] for p in lo])); xr = float(np.median([p[0] for p in right]))
        pts = [(xl, right[0][1]), (xr, right[0][1])]
        for k in range(1, 4):
            y = (lo[k - 1][1] + right[k][1]) / 2
            pts += [(xl, y), (xr, y)]
        return pts
    # AC: left[0] is the input, then pairs of outputs
    xl = float(np.median([p[0] for p in left[1:]])); xr = float(np.median([p[0] for p in right]))
    pts = [(left[0][0], left[0][1])]
    for k in range(len(right)):
        y = (left[k + 1][1] + right[k][1]) / 2
        pts += [(xl, y), (xr, y)]
    return pts


tiles = []
for it in items:
    m = re.match(r"(AC2950|AC2951|AC5050|AC5051|EBF017|EBC171) ", it["title"])
    if not m:
        continue
    name = m.group(1)
    xml = d.decode_mx_xml(it["xml"])
    png = Image.open(io.BytesIO(base64.b64decode(re.search(r"image=data:image/png,([A-Za-z0-9+/=]+)", xml).group(1)))).convert("RGBA")
    old = [tuple(map(float, q)) for q in re.findall(r"\[([\d.]+),([\d.]+),0\]", re.search(r"points=\[(.*?)\];", xml).group(1))]
    pts = points(name, blobs_of(png))
    assert len(pts) == len(old), (name, len(pts), len(old))
    print(name, "max shift %.3f" % max(max(abs(a[0] - b[0]), abs(a[1] - b[1])) for a, b in zip(old, pts)))
    S = 3
    W, H = int(it["w"]) * S, int(it["h"]) * S
    big = png.resize((W, H), Image.LANCZOS)
    bg = Image.new("RGBA", big.size, (255, 255, 255, 255)); bg.alpha_composite(big)
    dr = ImageDraw.Draw(bg)
    for n, (x, y) in enumerate(pts):
        dr.ellipse([x * W - 6, y * H - 6, x * W + 6, y * H + 6], outline=(255, 0, 0, 255), width=2); dr.text((x * W + 8, y * H - 5), str(n), fill=(0, 0, 255, 255))
    tiles.append(bg.convert("RGB"))
    if "--apply" in sys.argv:
        ps = ",".join("[%.3f,%.3f,0]" % p for p in pts)
        it["xml"] = re.sub(r"points=\[.*?\];", "points=[" + ps + "];", xml)
Wt = sum(t.width for t in tiles) + 20 * (len(tiles) + 1)
sheet = Image.new("RGB", (Wt, max(t.height for t in tiles) + 40), (235, 235, 235)); x = 20
for t in tiles:
    sheet.paste(t, (x, 20)); x += t.width + 20
sheet.save(F + r"\pdm_new_points.png")
if "--apply" in sys.argv:
    d.save_library(LIB, items); print("written")
else:
    print("dry run (use --apply)")
