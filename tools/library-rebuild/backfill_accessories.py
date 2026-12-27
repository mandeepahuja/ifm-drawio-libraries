"""Backfills missing accessory metadata (image UUID, description, US list price) into accessories-index.json.

Purpose: any accessory SKU referenced by compat-accessories.json that is not yet in
  accessories-index.json (e.g. protective caps E12839/E12598, device protection,
  reflectors, thermowells, label tags, tools, certificates) is fetched gently from
  ifm.com so Search Parts -> Accessories and Quick Build show its real description,
  US list price, and live media.ifm.com picture. No .xml shape library is modified.
Tested: python backfill_accessories.py
On: Windows, Microsoft Edge via Playwright (visible window; ifm.com returns 403 to hidden browsers).
Tests: prints added/skipped counts and updates repo-root accessories-index.json.
Source: https://www.ifm.com/us/en/product/<SKU> and /restservices/us/en/productdetail/<SKU>.
Limits: sequential single-tab fetches with a 0.25 s pause to avoid 403 rate limits.
"""
import json
import re
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
ACC_PATH = REPO / "accessories-index.json"
COMPAT_PATH = REPO / "compat-accessories.json"

JS_ONE = """async (sku) => {
  try {
    const [rp, rd] = await Promise.all([
      fetch('/us/en/product/' + sku),
      fetch('/restservices/us/en/productdetail/' + sku),
    ]);
    let pic = '', title = '', price = 0;
    if (rp.status === 200) {
      const html = await rp.text();
      const im = html.match(/og:image" content="[^"]*\\/dam\\/([0-9a-f-]+)\\//);
      if (im) pic = im[1];
      const tm = html.match(/<title>(.*?) - [A-Z0-9]+ - ifm<\\/title>/);
      if (tm) title = tm[1].trim();
      const pm = html.match(/"price"\\s*:\\s*"?([0-9]+(?:\\.[0-9]+)?)"?/);
      if (pm) price = parseFloat(pm[1]);
    }
    if (rd.status === 200) {
      const j = await rd.json();
      const a = (j && (j.attributes || j)) || {};
      if (!title && a.at_produktbezeichnung) title = String(a.at_produktbezeichnung).trim();
      if (!price && a.at_price) price = parseFloat(a.at_price) || 0;
      if (!price && j && j.price && j.price.value) price = parseFloat(j.price.value) || 0;
    }
    if (rp.status === 403 || rd.status === 403) return { _err: 403 };
    if (!title && !pic) return { _err: rp.status + '/' + rd.status };
    return { pic, title, price: Math.round((price || 0) * 100) / 100 };
  } catch (e) {
    return { _err: String(e) };
  }
}"""


def main():
    acc = json.loads(ACC_PATH.read_text(encoding="utf-8"))
    ca = json.loads(COMPAT_PATH.read_text(encoding="utf-8"))
    groups = acc.get("g", [])
    if "compat" not in groups:
        groups.append("compat")
        acc["g"] = groups
    gi = groups.index("compat")
    p = acc["p"]
    missing = sorted({sku for entries in ca["p"].values() for _, skus in entries for sku in skus if sku not in p})
    print(f"existing={len(p)}, missing={len(missing)}")
    if not missing:
        return

    added = skipped = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge", headless=False)
        pg = br.new_page()
        pg.goto("https://www.ifm.com/us/en/product/E12839", wait_until="domcontentloaded", timeout=60000)
        for i, sku in enumerate(missing, 1):
            rec = pg.evaluate(JS_ONE, sku)
            if isinstance(rec, dict) and "_err" not in rec:
                desc = re.sub(r"\s+", " ", rec.get("title", "")).strip()
                p[sku] = [rec.get("pic", ""), desc, rec.get("price", 0), gi]
                added += 1
            else:
                skipped += 1
                st = rec.get("_err") if isinstance(rec, dict) else rec
                print(f"  skip {sku}: {st}")
                if st == 403:
                    print("  rate-limited; stopping early")
                    break
            if i % 50 == 0:
                print(f"  progress {i}/{len(missing)} (added={added}, skipped={skipped})")
            time.sleep(0.25)
        br.close()

    acc["asof"] = date.today().isoformat()
    ACC_PATH.write_text(json.dumps(acc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"done: added={added}, skipped={skipped}, total={len(p)} -> {ACC_PATH} ({ACC_PATH.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
