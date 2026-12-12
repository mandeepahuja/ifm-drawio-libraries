"""Builds accessories-index.json: ifm US accessories (category 400) with their ifm.com picture, description and list price.

Quick Build loads it next to catalog-index.json. A part number that is not in a library but is in this index is drawn with its ifm.com
picture, which the page fetches when the diagram is built (media.ifm.com allows cross-origin reads), so no picture is stored in the repo.

  {"asof": date, "g": [group names], "p": {"E21043": [picture id, "description", list price, group index]}}

usage:  python survey_accessories.py [group ...]      default groups: 400_010 (mounting) 400_020 (adapters, process connection)
needs:  playwright (Edge channel). About 6 minutes. Parts already in a library or in cables-index.json are left out.
"""
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "accessories-index.json"
GROUPS = [a for a in sys.argv[1:]] or ["400_010", "400_020"]

PRODUCTS_JS = """async (ids) => { const out = {}; let i = 0;
  async function one(id) { try { const r = await fetch('/restservices/us/en/category/' + id + '/productsAndAttributes'); if (r.status !== 200) { out[id] = 'HTTP' + r.status; return; }
      const j = await r.json(); out[id] = (j.productResults || []).map(p => { const a = p.attributes || {};
        return [a.productId, a.at_produktbezeichnung || '', a.at_price || 0, a['at_montageart'] || '', a['at_werkstoff-kurz'] || '', a.at_dimensions || '']; }); } catch (e) { out[id] = 'ERR'; } }
  async function worker() { while (i < ids.length) await one(ids[i++]); }
  await Promise.all(Array.from({length: 6}, worker)); return out; }"""

PICTURE_JS = """async (list) => { const out = {}; let i = 0;
  async function one(s) { try { const r = await fetch('/us/en/product/' + s); if (r.status !== 200) { out[s] = 'HTTP' + r.status; return; }
      const rd = r.body.getReader(); const dec = new TextDecoder(); let buf = '';
      while (true) { const {done, value} = await rd.read(); if (done) break; buf += dec.decode(value, {stream: true});
        const m = buf.match(/og:image" content="[^"]*\\/dam\\/([0-9a-f-]+)\\//); if (m) { out[s] = m[1]; rd.cancel(); return; }
        if (buf.length > 120000) break; }
      rd.cancel(); out[s] = 'NOIMG'; } catch (e) { out[s] = 'ERR'; } }
  async function worker() { while (i < list.length) await one(list[i++]); }
  await Promise.all(Array.from({length: 8}, worker)); return out; }"""


def crawl(pg, root):
    """All categories below `root` (the sub-categories only exist in the rendered page)."""
    tree, queue = {}, [root]
    while queue:
        cid = queue.pop(0)
        if cid in tree:
            continue
        pg.goto(f"https://www.ifm.com/us/en/category/{cid}", wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(1200)
        links = pg.evaluate("""() => Array.from(document.querySelectorAll('a[href*="/category/"]')).map(a => [a.getAttribute('href'), (a.textContent||'').trim().replace(/\\s+/g,' ')])""")
        kids = {}
        for h, t in links:
            m = re.search(r"/category/(400(?:_\d{3})+)\b", h or "")
            if m and m.group(1).startswith(cid + "_") and m.group(1).count("_") == cid.count("_") + 1:
                kids[m.group(1)] = t
        tree[cid] = kids
        queue += [k for k in kids if k not in tree]
    return tree


def describe(name, mount, material, dims):
    bits = [name.strip()] + [x.strip() for x in (mount, material) if x and x.strip()]
    if dims and dims.strip():
        bits.append(dims.strip() + " mm")
    return "; ".join(re.sub(r"\s+", " ", b) for b in bits if b)


def main():
    idx = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    cables = {r[0] for r in json.loads((REPO / "cables-index.json").read_text(encoding="utf-8"))["c"]}
    prods = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        pg = br.new_page()
        names = []
        for gi, g in enumerate(GROUPS):
            tree = crawl(pg, g)
            names.append(g)
            print(g, len(tree), "categories", flush=True)
            res = pg.evaluate(PRODUCTS_JS, list(tree))
            for c, rows in res.items():
                if isinstance(rows, str):
                    print("  problem", c, rows)
                    continue
                for pid, name, price, mount, material, dims in rows:
                    prods.setdefault(pid, [describe(name, mount, material, dims), price, gi])
        skus = [s for s in prods if s not in idx["skus"] and s not in cables]
        print(len(prods), "parts,", len(skus), "not in a library or the cables catalog", flush=True)
        pg.goto("https://www.ifm.com/us/en/product/CR1142", wait_until="domcontentloaded", timeout=60000)
        pics, t = {}, time.time()
        for b in range(0, len(skus), 150):
            pics.update(pg.evaluate(PICTURE_JS, skus[b:b + 150]))
            print(min(b + 150, len(skus)), "/", len(skus), round(time.time() - t), "s", flush=True)
        br.close()
    p = {}
    for s in sorted(skus):
        pic = pics.get(s, "")
        if pic.count("-") >= 4:
            p[s] = [pic, prods[s][0], prods[s][1], prods[s][2]]
    OUT.write_text(json.dumps({"asof": date.today().isoformat(), "g": names, "p": p}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{len(p)} accessories with a picture ({len(skus) - len(p)} without) -> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
