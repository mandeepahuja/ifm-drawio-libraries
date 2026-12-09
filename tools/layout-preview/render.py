import json, sys, math
from PIL import Image, ImageDraw

d = json.load(open(sys.argv[1]))
out = sys.argv[2]
S = 0.9
W = int(d["bounds"]["w"] * S) + 40
H = int(d["bounds"]["h"] * S) + 40
im = Image.new("RGB", (W, H), (255, 255, 255))
g = ImageDraw.Draw(im)
byid = {n["id"]: n for n in d["nodes"]}
COL = {"eth": (95, 185, 142), "pwr": (255, 0, 0), "io": (46, 46, 46), "sio": (31, 111, 209)}
FILL = {"master": (255, 214, 170), "hub": (255, 214, 170), "plc": (200, 200, 200), "cr": (200, 200, 200), "psu": (255, 190, 130), "switch": (255, 214, 170), "sensor": (225, 230, 240)}


def P(x, y):
    return (20 + x * S, 20 + y * S)


for n in d["nodes"]:
    x0, y0 = P(n["x"], n["y"])
    x1, y1 = P(n["x"] + n["w"], n["y"] + n["h"])
    g.rectangle((x0, y0, x1, y1), fill=FILL.get(n["role"], (230, 230, 230)), outline=(120, 120, 120))
    g.text((x0, y0 - 12), n["label"], fill=(0, 0, 0))

segs = []
length = 0
for c in d["cables"]:
    s, t = byid[c["src"]], byid[c["tgt"]]
    a = (s["x"] + s["w"] * c["ex"], s["y"] + s["h"] * c["ey"])
    b = (t["x"] + t["w"] * c["enx"], t["y"] + t["h"] * c["eny"])
    pts = [a] + [(p["x"], p["y"]) for p in c.get("wps") or []] + [b]
    # draw.io orthogonal routing: insert an elbow between waypoints that are not axis aligned
    full = [pts[0]]
    for q in pts[1:]:
        p = full[-1]
        if abs(p[0] - q[0]) > 0.5 and abs(p[1] - q[1]) > 0.5:
            full.append((q[0], p[1]) if c["kind"] != "x" else (p[0], q[1]))
        full.append(q)
    col = COL[c["kind"]]
    for i in range(len(full) - 1):
        g.line([P(*full[i]), P(*full[i + 1])], fill=col, width=3)
        segs.append((full[i], full[i + 1], c))
        length += abs(full[i][0] - full[i + 1][0]) + abs(full[i][1] - full[i + 1][1])
    g.ellipse((*(lambda p: (p[0] - 3, p[1] - 3))(P(*full[0])), *(lambda p: (p[0] + 3, p[1] + 3))(P(*full[0]))), fill=col)
    g.ellipse((*(lambda p: (p[0] - 3, p[1] - 3))(P(*full[-1])), *(lambda p: (p[0] + 3, p[1] + 3))(P(*full[-1]))), fill=col)


def cross(s1, s2):
    (a, b, c1), (c, e, c2) = s1, s2
    if c1 is c2:
        return False
    h1 = abs(a[1] - b[1]) < 0.5
    h2 = abs(c[1] - e[1]) < 0.5
    if h1 == h2:
        return False
    if h1:
        hz, vt = (a, b), (c, e)
    else:
        hz, vt = (c, e), (a, b)
    x = vt[0][0]
    y = hz[0][1]
    return min(hz[0][0], hz[1][0]) + 1 < x < max(hz[0][0], hz[1][0]) - 1 and min(vt[0][1], vt[1][1]) + 1 < y < max(vt[0][1], vt[1][1]) - 1


crossings = sum(1 for i in range(len(segs)) for j in range(i + 1, len(segs)) if cross(segs[i], segs[j]))


def through_node(seg):
    a, b, c = seg
    hits = 0
    for n in d["nodes"]:
        if n["id"] in (c["src"], c["tgt"]):
            continue
        x0, y0, x1, y1 = n["x"], n["y"], n["x"] + n["w"], n["y"] + n["h"]
        if abs(a[1] - b[1]) < 0.5 and y0 < a[1] < y1 and min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0:
            hits += 1
        if abs(a[0] - b[0]) < 0.5 and x0 < a[0] < x1 and min(a[1], b[1]) < y1 and max(a[1], b[1]) > y0:
            hits += 1
    return hits


thru = sum(through_node(s) for s in segs)
g.text((20, 4), "len=%d crossings=%d through-device=%d size=%dx%d" % (length, crossings, thru, d["bounds"]["w"], d["bounds"]["h"]), fill=(200, 0, 0))
im.save(out)
print(sys.argv[3] if len(sys.argv) > 3 else "", "len=%d crossings=%d through=%d bounds=%dx%d" % (length, crossings, thru, d["bounds"]["w"], d["bounds"]["h"]))
