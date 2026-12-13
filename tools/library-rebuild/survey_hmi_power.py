"""Finds which ecomatDisplays are powered through the 40-pole AMP connector, and writes them into catalog-index.json as "pwr".

These displays (CR107x, CR110x, CR115x, CR120x, CR1213 ...) cannot be powered without a power cable. ifm.com lists the AMP cordset
EC0705 as an accessory of exactly these displays (the marker), so they are found from the accessory list of every CR1xxx display of the
catalog. They are written as  {"E70450": ["CR1074", ...]}  where E70450 is the default power cable Quick Build adds (ifm.com lists it
for all of them except CR1213).

usage:  python survey_hmi_power.py
needs:  playwright (Edge channel)
"""
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
MARKER = "EC0705"
DEFAULT = "E70450"
# the power cables that fit these displays; their ifm.com picture is drawn on the cable ("pwrpic")
POWER_PARTS = ["E70450", "E70451", "EC0705", "EC0706"]

JS = """async (list) => {
  const out = {};
  for (const s of list) {
    const r = await fetch('/restservices/us/en/productdetail/accessories/' + s);
    if (r.status !== 200) { out[s] = null; continue; }
    const j = await r.json();
    out[s] = [].concat(...j.categories.map(c => c.productsAndAttributes.products));
  }
  return out;
}"""

JS_PIC = """async (list) => {
  const out = {};
  for (const s of list) {
    const r = await fetch('/restservices/us/en/productdetail/photoAssetIds/' + s);
    const j = r.status === 200 ? await r.json() : [];
    if (j.length) out[s] = j[0];
  }
  return out;
}"""


def main():
    idx_path = REPO / "catalog-index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    displays = [s for s in idx["skus"] if re.fullmatch(r"CR1\d{3}", s)]
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        pg = br.new_page()
        pg.goto("https://www.ifm.com/us/en/product/CR1204", wait_until="domcontentloaded", timeout=60000)
        acc = pg.evaluate(JS, displays)
        pics = pg.evaluate(JS_PIC, POWER_PARTS)
        br.close()
    with_cordset = sorted(s for s, v in acc.items() if v and MARKER in v)
    for s in displays:
        print(s, "-> " + DEFAULT if s in with_cordset else ("no accessory page" if acc[s] is None else "no power cordset listed"))
    idx["pwr"] = {DEFAULT: with_cordset}
    idx["pwrpic"] = pics
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(with_cordset)} displays take {DEFAULT}, {len(pics)} pictures -> catalog-index.json (pwr, pwrpic)")


if __name__ == "__main__":
    main()
