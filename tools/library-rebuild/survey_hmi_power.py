"""Finds which ecomatDisplays are powered through the 40-pole AMP connector, and writes them into catalog-index.json as "pwr".

These displays (CR107x, CR110x, CR115x, CR120x, CR1213 ...) cannot be powered without a cordset on that connector. ifm.com lists the
2.5 m cordset EC0705 as an accessory of exactly these displays, so "pwr" is read from the accessory list of every CR1xxx display of the
catalog:  {"EC0705": ["CR1074", ...]}.  Quick Build adds the cordset to the quote when such a display is used.

usage:  python survey_hmi_power.py
needs:  playwright (Edge channel)
"""
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
CORDSET = "EC0705"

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


def main():
    idx_path = REPO / "catalog-index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    displays = [s for s in idx["skus"] if re.fullmatch(r"CR1\d{3}", s)]
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        pg = br.new_page()
        pg.goto("https://www.ifm.com/us/en/product/CR1204", wait_until="domcontentloaded", timeout=60000)
        acc = pg.evaluate(JS, displays)
        br.close()
    with_cordset = sorted(s for s, v in acc.items() if v and CORDSET in v)
    for s in displays:
        print(s, "-> " + CORDSET if s in with_cordset else ("no accessory page" if acc[s] is None else "no power cordset listed"))
    idx["pwr"] = {CORDSET: with_cordset}
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(with_cordset)} displays take {CORDSET} -> catalog-index.json (pwr)")


if __name__ == "__main__":
    main()
