"""Reads the ifm.com picture ID of every part number in catalog-index.json and saves it to picture-map.json.

A library entry holds ONE picture. When the parts that point at it have different pictures on ifm.com, some parts show
the wrong product. picture-map.json is what rebuild_by_picture.py and the audit use to find and fix those entries.

usage:  python survey_pictures.py
needs:  playwright (Edge channel). Reads https://www.ifm.com/us/en/product/<part> (about 2 minutes for 2,400 parts).
"""
import json
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("picture-map.json")

# reads only the start of each page (the picture is in <head>), 8 pages at a time
JS = """async (list) => {
  const out = {};
  let i = 0;
  async function one(s) {
    try {
      const r = await fetch('/us/en/product/' + s);
      if (r.status !== 200) { out[s] = 'HTTP' + r.status; return; }
      const rd = r.body.getReader(); const dec = new TextDecoder(); let buf = '';
      while (true) {
        const {done, value} = await rd.read();
        if (done) break;
        buf += dec.decode(value, {stream: true});
        const m = buf.match(/og:image" content="[^"]*\\/dam\\/([0-9a-f-]+)\\//);
        if (m) { out[s] = m[1]; rd.cancel(); return; }
        if (buf.length > 120000) break;
      }
      rd.cancel(); out[s] = 'NOIMG';
    } catch (e) { out[s] = 'ERR'; }
  }
  async function worker() { while (i < list.length) { const s = list[i++]; await one(s); } }
  await Promise.all(Array.from({length: 8}, worker));
  return out;
}"""


def main():
    idx = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    skus = [s for s in idx["skus"] if not s.endswith("X")]   # family codes such as CR107X have no page
    res = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        pg = br.new_page()
        pg.goto("https://www.ifm.com/us/en/product/CR1142", wait_until="domcontentloaded", timeout=60000)
        t = time.time()
        for b in range(0, len(skus), 150):
            res.update(pg.evaluate(JS, skus[b:b + 150]))
            print(f"{min(b + 150, len(skus))}/{len(skus)} {round(time.time() - t)} s", flush=True)
        br.close()
    OUT.write_text(json.dumps({"asof": date.today().isoformat(), "p": res}, separators=(",", ":")), encoding="utf-8")
    ok = sum(1 for v in res.values() if "-" in v)
    print(f"{ok} pictures read, {len(res) - ok} parts without one -> {OUT}")


if __name__ == "__main__":
    main()
