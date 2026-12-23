"""Puts the product name from each part's own ifm datasheet in front of its parts-index.json description, where the description lacks it.

The parts index came from the US price list, whose text for some families is generic: every AL13xx DataLine master reads "IO-Link master DataLine;
152 x 59.3 x 38.4 mm; ...", without the fieldbus. The datasheet name says it ("IO-Link master with EtherNet/IP interface"), and it is in
ports-map.json (survey_ports.py) for the masters, hubs, modules, switches and supplies. Without it, Add Part cannot find an AL1324 by "EtherNet/IP"
and the quote line does not say which master it is.

  new description = datasheet name + "; " + the old description (its first words, when they repeat the start of the name, are kept as a short
  product line: "IO-Link master DataLine" -> "DataLine")
  Parts whose description already contains the name are left as they are.

usage:  python fix_part_titles.py [--apply]     (dry run lists every change)
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    parts = json.loads((REPO / "parts-index.json").read_text(encoding="utf-8"))
    pmap = json.loads((HERE / "ports-map.json").read_text(encoding="utf-8"))["p"]
    changed = 0
    for pn, v in sorted(pmap.items()):
        title = (v.get("title") or "").strip()
        if not title or pn not in parts["p"]:
            continue
        desc, price = parts["p"][pn]
        if title.lower() in desc.lower():
            continue
        first, _, rest = desc.partition(";")
        # "IO-Link master DataLine" against "IO-Link master with EtherNet/IP interface": keep what the name does not say ("DataLine")
        words = first.split()
        common = 0
        while common < len(words) and common < len(title.split()) and words[common].lower() == title.split()[common].lower():
            common += 1
        line = " ".join(words[common:]).strip()
        new = title + ("; " + line if line else "") + (";" + rest if rest else "")
        print("%-7s %s\n        -> %s" % (pn, desc[:90], new[:110]))
        parts["p"][pn] = [new, price]
        changed += 1
    print(changed, "descriptions to change")
    if a.apply and changed:
        (REPO / "parts-index.json").write_text(json.dumps(parts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("written")
    elif not a.apply:
        print("dry run: nothing written (use --apply)")


if __name__ == "__main__":
    main()
