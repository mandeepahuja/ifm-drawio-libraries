"""Collect size and snap points of the shapes used by dump.js scenarios into shapes.json.
Needs the drawio-ifm-library skill's drawio_lib.py (set DRAWIO_LIB_DIR) and the libraries in the repo root."""
import glob, json, os, re, sys

sys.path.insert(0, os.environ.get("DRAWIO_LIB_DIR", r"C:\Git\ai-coding\.github\skills\drawio-ifm-library\scripts"))
import drawio_lib as d

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
WANT = {"EBC113": "EBC113", "EBC112": "EBC112", "E11569": "E11569", "E12787": "E12787", "E12788": "E12788", "E12789": "E12789", "AL5020": "AL5020", "AL2331": "AL2331", "AL2341": "AL2341", "AL2350": "AL2350", "AL2401": "AL2401", "AL2411": "AL2411", "AL2330": "AL2330", "AL2507": "AL25x7", "AL5228": "AL52xx", "AL5121": "AL51x1", "CONTROLLOGIX": "Rockwell ControlLogix", "DN4012": "DN401x", "AL1422": "AL14x2", "AL2384": "AL2384", "O6D100": "O6D100",
        "PN2094": "PE/PN (PNxxxx)", "SM6020": "SMxxxx", "TW7000": "TW7xxx", "TSM201": "TSMxxx", "VVB306": "VVB3xx", "AL1590": "AL1590",
        "AL1340": "AL13x0", "AE2400": "AE2400", "AL3050": "AL30x0", "IF6123": "IFxxxx", "AL2301": "AL230x", "R1D102": "R1D102",
        "AL1402": "AL14x0", "DN4218": "DN4218", "AL1352": "AL13x2", "DP2200": "DP2xxx",
        "EBF017": "EBF017", "EBC171": "EBC171", "AC2951": "AC2951", "AC2950": "AC2950", "AL1322": "AL13x2", "AL1921": "AL19x1", "AL1950": "AL1950", "AL1000": "AL1000 /", "AL1010": "AL1010 -",
        "818405": "818405 -", "818182": "818182 -", "AL5340": "AL5340 -", "DN4217": "DN4217 -",
        "AL2605": "NOPE-AL2605", "AL2305": "NOPE-AL2305", "AL2303": "NOPE-AL2303", "AL4102": "NOPE-AL4102", "AL4202": "NOPE-AL4202", "AL2240": "NOPE-AL2240", "DN4237": "NOPE-DN4237", "AL1350": "NOPE-AL1350", "AL1324": "NOPE-AL1324"}
out = {}
for f in glob.glob(os.path.join(ROOT, "*.xml")):
    try:
        lib = d.load_library(f)
    except Exception:
        continue
    for it in lib:
        for k, pref in WANT.items():
            if k not in out and (it["title"].startswith(pref) or k in (it.get("tags") or "").split()):
                m = re.search(r"points=(\[\[.*?\]\]);", it["xml"])
                pts = [[float(a), float(b)] for a, b in re.findall(r"\[([\d.]+),([\d.]+),0\]", m.group(1))] if m else []
                out[k] = {"w": it["w"], "h": it["h"], "points": pts}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shapes.json"), "w"))
print("shapes:", len(out), "missing:", sorted(set(WANT) - set(out)))
