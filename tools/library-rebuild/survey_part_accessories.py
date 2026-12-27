"""Surveys official per-part compatible accessories from ifm.com.

Purpose: gently fetch /restservices/us/en/productdetail/accessories/<SKU> for
  library parts (masters, hubs, switches, PSUs, sensors) and write a compact
  lookup file compat-accessories.json mapping each part to its compatible
  non-cable accessory SKUs grouped by category (e.g. Mounting adapters,
  Device protection, Protective caps, O-rings and gaskets, Grounding clamps).
  Accessories stay image-only from media.ifm.com and are NOT added to any
  .xml shape library.
Tested: python survey_part_accessories.py pilot   (174 ports-table devices + scenario sensors)
        python survey_part_accessories.py all     (all ~2,597 non-cable library parts)
On: Windows, Microsoft Edge via Playwright (visible window; ifm.com returns 403 to hidden browsers).
Tests: resumable; saves tools/library-rebuild/compat-accessories-map.json every 50 parts
  and compiles repo-root compat-accessories.json when done.
Source: https://www.ifm.com/restservices/us/en/productdetail/accessories/<SKU>
Limits: sequential single-tab fetches with a 0.25 s pause to avoid 403 rate limits.
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RAW = HERE / "compat-accessories-map.json"
OUT = REPO / "compat-accessories.json"

JS_ONE = """async (sku) => {
  try {
    const r = await fetch('/restservices/us/en/productdetail/accessories/' + sku);
    if (r.status !== 200) return { _err: r.status };
    const j = await r.json();
    const cats = (j.categories || []).map(c => {
      const pid = String(c.platformId || '');
      const prods = ((c.productsAndAttributes && c.productsAndAttributes.products) || []);
      return [pid, String(c.headline || '').trim(), prods];
    });
    return { cats };
  } catch (e) {
    return { _err: String(e) };
  }
}"""


def load_targets(mode):
    cat = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    cab = {x[0] for x in json.loads((REPO / "cables-index.json").read_text(encoding="utf-8"))["c"]}
    pts = json.loads((REPO / "ports-table.json").read_text(encoding="utf-8"))["p"]
    pilot = sorted({k for k in pts if not k.startswith("818")} | {
        "PN2094", "PN2515", "SM6020", "O6D100", "TW7000", "VVB306", "R1D102",
        "IF6123", "TSM201", "TSM701", "UGT594", "TP3237", "SUC301", "SBY257", "LDH292", "DP2200"
    })
    if mode == "pilot":
        return pilot
    rest = [k for k in sorted(cat["skus"]) if k not in cab and not k.startswith("818") and k not in set(pilot)]
    return pilot + rest


# Non-cable accessory categories kept in compat-accessories.json:
# - 400_*: general Accessories tree (mounting, adapters, protection, caps, tools, certs, ...)
# - 245_030_020_*: IO-Link accessories (E30398, E30446, EIO330, E43406/10, E30444, ZZ1060) & Mounting (E30429, E78000, E78002, E89209)
# - 245_030_040_010: IO-Link displays (E30391, E30430, E30443)
# - 245_030_050_010: IO-Link converters (DP1213, DP1222, DP2200, ...)
# - 270_020_010_060_010: Bluetooth mesh IO-Link adapter (EIO344)
# - 290_020_030 / 290_030_020: Fuses (DF*) and passive power distributors (EBC171, EBF017)
# - 210_010_010_050: Vibration controller accessories (ZB0929, ZJ4005)
EXTRA_CAT_PREFIXES = (
    "400_",
    "245_030_020_",
    "245_030_040_010",
    "245_030_050_010",
    "270_020_010_060_010",
    "290_020_030",
    "290_030_020",
    "210_010_010_050",
)


def compile_out(raw_map):
    groups = []
    gidx = {}
    out = {}
    for sku, rec in sorted(raw_map.items()):
        entries = []
        for pid, head, prods in rec.get("cats", []):
            # Keep non-cable accessory categories; skip cables (280_*) since cables have their own picker
            if not pid.startswith(EXTRA_CAT_PREFIXES):
                continue
            if not prods or not head:
                continue
            if head not in gidx:
                gidx[head] = len(groups)
                groups.append(head)
            entries.append([gidx[head], prods])
        if entries:
            out[sku] = entries
    OUT.write_text(
        json.dumps({"asof": date.today().isoformat(), "g": groups, "p": out}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"compiled {len(out)} parts, {len(groups)} groups -> {OUT} ({OUT.stat().st_size // 1024} KB)")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "pilot"
    existing = {}
    if RAW.exists():
        existing = json.loads(RAW.read_text(encoding="utf-8")).get("p", {})
    targets = [s for s in load_targets(mode) if s not in existing]
    print(f"mode={mode} already={len(existing)} todo={len(targets)}")
    if targets:
        ok = err = 0
        with sync_playwright() as pw:
            br = pw.chromium.launch(channel="msedge", headless=False)
            pg = br.new_page()
            pg.goto("https://www.ifm.com/us/en/product/PN2094", wait_until="domcontentloaded", timeout=60000)
            for i, sku in enumerate(targets, 1):
                rec = pg.evaluate(JS_ONE, sku)
                if isinstance(rec, dict) and "_err" not in rec:
                    existing[sku] = rec
                    ok += 1
                else:
                    err += 1
                    st = rec.get("_err") if isinstance(rec, dict) else rec
                    print(f"  skip {sku}: {st}")
                    if st in (403, 429):
                        print("  rate-limited! stopping early and saving progress.")
                        break
                if i % 50 == 0:
                    RAW.write_text(json.dumps({"asof": date.today().isoformat(), "p": existing}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                    print(f"  saved {i}/{len(targets)} (ok={ok}, err={err})")
                time.sleep(0.25)
            br.close()
        RAW.write_text(json.dumps({"asof": date.today().isoformat(), "p": existing}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"done: ok={ok}, err={err}, total saved={len(existing)}")
    compile_out(existing)


if __name__ == "__main__":
    main()
