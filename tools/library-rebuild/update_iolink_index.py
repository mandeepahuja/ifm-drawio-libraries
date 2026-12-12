"""Writes the list of parts that are NOT IO-Link devices ("nio") into catalog-index.json, from iolink-map.json (survey_iolink.py).

Quick Build decides "IO-Link device or not" by the first letters of the part number (SM, SU, SF, PN ... are treated as IO-Link).
That is right for most parts, but 262 parts with those prefixes have no IO-Link at all on their ifm.com page. Those go into "nio",
and the tool lets them onto a hub or a splitter like any standard sensor.

Only the safe direction is stored: a part is listed only when its page never mentions IO-Link. A part that supports IO-Link next to its
switching output (an IF6123 on a hub port runs in standard mode) is NOT in the list, so nothing that worked before changes.

usage:  python update_iolink_index.py
"""
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PREFIX = re.compile(r"^(PN|PQ|SM|SA|SB|SD|SF|SI|SU|SV|SL|SP|TW|TN|TA|TV|TM|TD|TT|TP|LR|LMT|LMC|LDL|LDH|LK|LT|VVB|VVQ|VSA|VSE|VSP|O6D|O5D|O3D|O2D|O1D|OGD|R1D|JN|DI|DP)\w*")


def main():
    idx_path = REPO / "catalog-index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    m = json.loads(Path(__file__).with_name("iolink-map.json").read_text(encoding="utf-8"))["p"]
    nio = sorted(s for s, v in m.items() if s in idx["skus"] and PREFIX.match(s) and v[0] == 0 and v[2] == 0)
    idx["nio"] = nio
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(nio)} parts written to catalog-index.json as nio")


if __name__ == "__main__":
    main()
