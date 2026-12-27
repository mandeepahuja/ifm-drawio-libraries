"""Surveys real environment, rating, and material attributes from ifm.com datasheets.

Purpose: gently fetch /restservices/us/en/productdetail/datasheetTab/<SKU> for
  devices (ports-table.json) and cables (cables-index.json) so cable/device
  recommendations can use verified IP rating, application (washdown/hygienic vs
  oils & coolants), nut/socket material (316L stainless vs brass), sealing
  material (EPDM vs FKM), drag-chain, silicone-free, shielding, current rating,
  wire count/gauge, voltage, and temperature.
Tested: python survey_specs.py devices      (all 176 ports-table.json parts)
        python survey_specs.py cables 200   (first 200 cables by popularity)
        python survey_specs.py all          (backfill remaining cables)
On: Windows, Microsoft Edge via Playwright (visible window; ifm.com returns 403 to hidden browsers).
Tests: resumable; saves tools/library-rebuild/specs-map.json every 25 parts.
Source: https://www.ifm.com/restservices/us/en/productdetail/datasheetTab/<SKU>
Limits: sequential single-tab fetches with a polite pause to avoid 403 rate limits.
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("specs-map.json")

KEEP = {
    "Protection": "ip",
    "Application": "app",
    "Special feature": "feat",
    "Design": "design",
    "Material nut": "nut",
    "Material": "mat",
    "Molded-body material": "body",
    "Sealing material": "seal",
    "Drag chain suitability": "drag",
    "Free from silicone": "si",
    "Max. current load total": "amp",
    "Current consumption": "ma",
    "Operating voltage": "volt",
    "Ambient temperature": "temp",
    "Medium temperature": "mtemp",
    "IO-Link revision": "iol",
    "Cable": "cable",
}

JS_ONE = """async (args) => {
  const s = args.sku, keep = args.keep;
  try {
    const r = await fetch('/restservices/us/en/productdetail/datasheetTab/' + s);
    if (r.status !== 200) return { _err: r.status };
    const j = await r.json();
    const out = {};
    function walk(o) {
      if (Array.isArray(o)) { o.forEach(walk); return; }
      if (o && typeof o === 'object') {
        if (typeof o.name === 'string' && typeof o.value === 'string' && keep[o.name] && !(keep[o.name] in out)) {
          out[keep[o.name]] = o.value.trim();
        }
        Object.values(o).forEach(walk);
      }
    }
    walk(j);
    return out;
  } catch (e) {
    return { _err: String(e) };
  }
}"""


def load_targets(mode, limit):
    if mode == "devices":
        pts = json.loads((REPO / "ports-table.json").read_text(encoding="utf-8"))["p"]
        return [k for k in sorted(pts) if not k.startswith("818")]
    cab = json.loads((REPO / "cables-index.json").read_text(encoding="utf-8"))["c"]
    cab_set = {r[0] for r in cab}
    if mode == "sensors":
        cat = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))["skus"]
        skus = sorted(k for k in cat if k not in cab_set and "x" not in k.lower() and "*" not in k and not k.startswith("818") and k not in ("RJ45", "RUT240", "RUT955"))
        if limit:
            skus = skus[:limit]
        return skus
    skus = [r[0] for r in cab]
    if limit:
        skus = skus[:limit]
    if mode == "all":
        pts = json.loads((REPO / "ports-table.json").read_text(encoding="utf-8"))["p"]
        return [k for k in sorted(pts) if not k.startswith("818")] + skus
    return skus


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "devices"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    existing = {}
    if OUT.exists():
        existing = json.loads(OUT.read_text(encoding="utf-8")).get("p", {})
    targets = [s for s in load_targets(mode, limit) if s not in existing]
    print(f"mode={mode} limit={limit} already={len(existing)} todo={len(targets)}")
    if not targets:
        print("nothing to do")
        return

    ok = err = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge", headless=False)
        pg = br.new_page()
        pg.goto("https://www.ifm.com/us/en/product/EVC013", wait_until="domcontentloaded", timeout=60000)
        for i, sku in enumerate(targets, 1):
            rec = pg.evaluate(JS_ONE, {"sku": sku, "keep": KEEP})
            if isinstance(rec, dict) and "_err" not in rec:
                existing[sku] = rec
                ok += 1
            else:
                err += 1
                status = rec.get("_err") if isinstance(rec, dict) else rec
                print(f"  skip {sku}: {status}")
                if status == 403 or status == 429:
                    print("  rate-limited! stopping early and saving progress.")
                    break
            if i % 25 == 0:
                OUT.write_text(json.dumps({"asof": date.today().isoformat(), "p": existing}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                print(f"  saved {i}/{len(targets)} (ok={ok}, err={err})")
            time.sleep(0.25)
        br.close()

    OUT.write_text(json.dumps({"asof": date.today().isoformat(), "p": existing}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"done: ok={ok}, err={err}, total saved={len(existing)} -> {OUT}")


if __name__ == "__main__":
    main()
