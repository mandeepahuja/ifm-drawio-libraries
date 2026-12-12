"""Reads, for every part number in catalog-index.json, whether ifm.com lists IO-Link as a communication interface.

The short description in parts-index.json is NOT reliable for this (it is cut off: PN2094 is an IO-Link sensor but its description
does not say so). The product page carries the real data: "Communication interface" and "IO-Link revision".
Writes iolink-map.json  {"asof": date, "p": {part: [1|0, "Communication interface value", number of "IO-Link" mentions on the page]}}  (parts without a page are left out).

usage:  python survey_iolink.py
needs:  playwright (Edge channel); about 4 minutes for 2,400 parts
"""
import json
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("iolink-map.json")

JS = """async (list) => {
  const out = {};
  let i = 0;
  async function one(s) {
    try {
      const r = await fetch('/us/en/product/' + s);
      if (r.status !== 200) { out[s] = 'HTTP' + r.status; return; }
      const t = await r.text();
      const m = t.match(/"name":\\s*"Communication interface",\\s*"value":\\s*"([^"]*)"/);
      const rev = /"name":\\s*"IO-Link revision"/.test(t);
      out[s] = [m ? m[1] : '', rev ? 1 : 0, (t.match(/IO-Link/g) || []).length];
    } catch (e) { out[s] = 'ERR'; }
  }
  async function worker() { while (i < list.length) { const s = list[i++]; await one(s); } }
  await Promise.all(Array.from({length: 8}, worker));
  return out;
}"""


def main():
    idx = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    skus = [s for s in idx["skus"] if not s.endswith("X")]
    raw = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        pg = br.new_page()
        pg.goto("https://www.ifm.com/us/en/product/CR1142", wait_until="domcontentloaded", timeout=60000)
        t = time.time()
        for b in range(0, len(skus), 100):
            raw.update(pg.evaluate(JS, skus[b:b + 100]))
            print(f"{min(b + 100, len(skus))}/{len(skus)} {round(time.time() - t)} s", flush=True)
        br.close()
    res = {}
    for s, v in raw.items():
        if isinstance(v, list):
            iface, rev, mentions = v
            res[s] = [1 if ("IO-Link" in iface or rev) else 0, iface, mentions]
    OUT.write_text(json.dumps({"asof": date.today().isoformat(), "p": res}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{len(res)} pages read, {len(raw) - len(res)} without a page, {sum(1 for v in res.values() if v[0])} IO-Link -> {OUT}")


if __name__ == "__main__":
    main()
