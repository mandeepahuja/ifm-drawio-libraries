"""Writes points.json: size and snap points of the library picture of every master, hub and Ethernet module (plus a few partners the tests need).
usage: python extract_points.py     (DRAWIO_LIB_DIR = folder of drawio_lib.py)"""
import json, os, re, sys

sys.path.insert(0, os.environ.get("DRAWIO_LIB_DIR", r"C:\Git\ai-coding\.github\skills\drawio-ifm-library\scripts"))
import drawio_lib as d

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
tbl = json.load(open(os.path.join(ROOT, "ports-table.json"), encoding="utf-8"))["p"]
idx = json.load(open(os.path.join(ROOT, "catalog-index.json"), encoding="utf-8"))
libs = {}
out = {}
for part in list(tbl) + ["CONTROLLOGIX", "DN4012", "PN2094"]:
    hit = idx["skus"].get(part)
    if not hit:
        continue
    lib = idx["libs"][hit[0]]
    if lib not in libs:
        libs[lib] = d.load_library(os.path.join(ROOT, lib))
    it = libs[lib][hit[1]]
    m = re.search(r"points=(\[\[.*?\]\]);", it["xml"])
    pts = [[float(a), float(b)] for a, b in re.findall(r"\[([\d.]+),([\d.]+),0\]", m.group(1))] if m else []
    out[part] = {"w": it["w"], "h": it["h"], "points": pts}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "points.json"), "w"), separators=(",", ":"))
print("points:", len(out))
