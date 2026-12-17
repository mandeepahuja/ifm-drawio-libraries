"""Reads, per part, what its ports are from ifm.com: connector sections (coding, pin assignment) and the product-page data (type, signal counts).

Every part is read from its OWN datasheet: masters, hubs, fieldbus modules, switches and power supplies differ in ports, power sockets,
port classes and signals, so no family rule is applied here.

Writes ports-map.json
  {"asof": date, "p": {part: {"title": product type, "a": {attribute: value}, "s": [[section, plug, [[port name, [pin rows]], ...]], ...]}}}

usage:  python survey_ports.py [regex of parts]      default: AL masters, hubs, modules, switches and the power supplies of the library
needs:  playwright (Edge channel)
"""
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("ports-map.json")
LIBS = ("masters", "Power supplies")
ATTRS = ["Number of digital inputs", "Number of digital outputs", "Number of analog inputs", "Number of analog outputs",
         "Number of inputs and outputs", "Total number of inputs and outputs", "Number of IO-Link ports", "Required master port class",
         "Master port class", "Number of ports", "Number of Ethernet ports", "Communication interface", "Operating voltage [V]",
         "Additional voltage supply [V]", "Max. current consumption from additional supply [mA]", "Current consumption [mA]",
         "Current rating total [A]", "Max. current load of the supply output [A]", "Output current [A]", "Output voltage [V]",
         "Number of outputs", "Number of inputs", "Number of PWM outputs", "Number of frequency inputs", "Max. current load per output [mA]",
         "Number of digital inputs/outputs", "Max. current load outputs total [A]", "IO-Link revision", "Number of IO-Link master ports"]

JS = """async (args) => {
  const list = args.list, attrs = args.attrs, out = {};
  let i = 0;
  function walk(o, acc) {
    if (Array.isArray(o)) { o.forEach(v => walk(v, acc)); return; }
    if (o && typeof o === 'object') {
      if (typeof o.sectionName === 'string' && o.sectionName.startsWith('Electrical connection') && o.anschlussbelegungSubSections) acc.push(o);
      Object.values(o).forEach(v => walk(v, acc));
    }
  }
  async function one(s) {
    try {
      const r = await fetch('/restservices/us/en/productdetail/datasheetTab/' + s);
      const rp = await fetch('/us/en/product/' + s);
      if (r.status !== 200 || rp.status !== 200) { out[s] = 'HTTP' + r.status + '/' + rp.status; return; }
      const j = await r.json(), page = await rp.text(), acc = [];
      walk(j, acc);
      const title = (page.match(/<title>(.*?) - [A-Z0-9]+ - ifm<\\/title>/) || [])[1] || '';
      const a = {};
      for (const m of page.matchAll(/"name":\\s*"([^"]+)",\\s*"value":\\s*"([^"]*)"/g)) {
        if (attrs.includes(m[1]) && !(m[1] in a)) a[m[1]] = m[2];
      }
      out[s] = { title: title, a: a, s: acc.map(x => [x.sectionName, x.connectionDescriptionPlug || '',
        (x.anschlussbelegungSubSections || []).map(ss => [(ss.subsectionName || '').trim(),
          (ss.pinAssignment || []).map(row => row.map(c => c[1]).join(' '))])]) };
    } catch (e) { out[s] = 'ERR'; }
  }
  async function worker() { while (i < list.length) { await one(list[i++]); } }
  await Promise.all(Array.from({length: 6}, worker));
  return out;
}"""


def main():
    pat = re.compile(sys.argv[1] if len(sys.argv) > 1 else r"AL[1-5]\d{3}S?|DN\d{4}|E8\d{4}")
    idx = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    skus = [s for s in idx["skus"] if pat.fullmatch(s) and any(k in idx["libs"][idx["skus"][s][0]] for k in LIBS)]
    print(len(skus), "parts")
    with sync_playwright() as pw:
        # ifm.com answers 403 to a hidden browser; set HEADED=1 to open a visible Edge window
        br = pw.chromium.launch(channel="msedge", headless=not os.environ.get("HEADED"))
        pg = br.new_page()
        pg.goto("https://www.ifm.com/us/en/product/AL2605", wait_until="domcontentloaded", timeout=60000)
        raw = pg.evaluate(JS, {"list": skus, "attrs": ATTRS})
        br.close()
    res = {s: v for s, v in raw.items() if isinstance(v, dict)}
    # a pattern on the command line surveys just those parts and keeps the rest of the map
    if len(sys.argv) > 1 and OUT.exists():
        res = {**json.loads(OUT.read_text(encoding="utf-8"))["p"], **res}
    OUT.write_text(json.dumps({"asof": date.today().isoformat(), "p": res}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(res), "read,", len(raw) - len(res), "without data ->", OUT)
    for s, v in raw.items():
        if not isinstance(v, dict):
            print("  not read:", s, v)


if __name__ == "__main__":
    main()
