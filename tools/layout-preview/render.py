import json, sys
from PIL import Image, ImageDraw

d = json.load(open(sys.argv[1]))
out = sys.argv[2]
label = sys.argv[3] if len(sys.argv) > 3 else ""
S = 0.9
W = int(d["bounds"]["w"] * S) + 40
H = int(d["bounds"]["h"] * S) + 40
im = Image.new("RGB", (W, H), (255, 255, 255))
g = ImageDraw.Draw(im)
COL = {"eth": (95, 185, 142), "pwr": (255, 0, 0), "io": (46, 46, 46), "sio": (31, 111, 209)}
FILL = {"master": (255, 214, 170), "hub": (255, 214, 170), "plc": (200, 200, 200), "cr": (200, 200, 200), "psu": (255, 190, 130), "switch": (255, 214, 170), "sensor": (225, 230, 240)}


def P(p):
    return (20 + p["x"] * S, 20 + p["y"] * S)


for n in d["nodes"]:
    a, b = P({"x": n["x"], "y": n["y"]}), P({"x": n["x"] + n["w"], "y": n["y"] + n["h"]})
    g.rectangle((*a, *b), fill=FILL.get(n["role"], (230, 230, 230)), outline=(120, 120, 120))
    g.text((a[0], a[1] - 12), n["label"], fill=(0, 0, 0))
for c, pl in zip(d["cables"], d["routes"]):
    col = COL[c["kind"]]
    g.line([P(p) for p in pl], fill=col, width=3)
    for p in (pl[0], pl[-1]):
        x, y = P(p)
        g.ellipse((x - 3, y - 3, x + 3, y + 3), fill=col)
sc = d["score"]
v = d["variant"]
txt = "len=%d crossings=%d(+%d junctions) through=%d overlaps=%d size=%dx%d  variant=%s/%s/%s/%s/%s" % (
    sc["length"], sc["crossings"], sc["junctions"], sc["through"], sc["overlaps"], d["bounds"]["w"], d["bounds"]["h"],
    v["sources"], v.get("srcOrder","default"), "top" if v["topRow"] else "notop", v["split"], v["hubSide"]) + "  routing=" + d.get("routing","")
g.text((20, 4), txt, fill=(200, 0, 0))
im.save(out)
print(label.ljust(12), txt)



