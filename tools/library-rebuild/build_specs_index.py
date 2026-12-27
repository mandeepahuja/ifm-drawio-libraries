"""Compiles tools/library-rebuild/specs-map.json into compact web-ready specs-index.json.

Purpose: distill raw ifm.com datasheet attributes into short flags used by
  quote-editor-beta.html for environment-aware cable selection and spec badges:
    ip  - highest IP rating ("69K", "68", "67", "65", "20")
    env - "w" washdown/hygienic, "e" welding, "i" industrial/oils & coolants
    ss  - 1 if 316L / 1.4404 stainless steel nut or socket
    ep  - 1 if EPDM seal
    dr  - 1 if drag-chain suitable
    sf  - 1 if silicone-free
    sh  - 1 if screened / shielded
    a   - max current load total in A (number)
    w   - wire count x gauge (e.g. "4x0.34", "5x2.5")
Tested: python build_specs_index.py
On: Python 3.11+, Windows.
Tests: deterministic transform of specs-map.json -> specs-index.json.
Source: tools/library-rebuild/specs-map.json (from survey_specs.py).
Limits: only covers SKUs already present in specs-map.json; rerun after backfill finishes.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SRC = HERE / "specs-map.json"
PC_SRC = HERE / "port-class-map.json"
DST = REPO / "specs-index.json"


def parse_ip(s):
    if not s:
        return ""
    for k in ("69K", "68", "67", "66", "65", "54", "20"):
        if re.search(r"IP\s*" + k, s, re.I):
            return k
    return ""


def parse_wire(s):
    if not s:
        return ""
    m = re.search(r"(\d+)\s*[xX×]\s*(\d+(?:[.,]\d+)?)\s*mm", s)
    if not m:
        return ""
    return f"{m.group(1)}x{m.group(2).replace(',', '.')}"


def parse_amp(s):
    if not s:
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)", str(s))
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    return int(v) if v.is_integer() else v


def compact(raw):
    out = {}
    ip = parse_ip(raw.get("ip", ""))
    if ip:
        out["ip"] = ip
    app = (raw.get("app", "") + " " + raw.get("design", "")).lower()
    feat = (raw.get("feat", "") + " " + raw.get("cable", "")).lower()
    if any(w in app for w in ("washdown", "hygien", "food")):
        out["env"] = "w"
    elif "weld" in app or "weld" in feat:
        out["env"] = "e"
    elif any(w in app for w in ("industrial", "coolant", "oil")):
        out["env"] = "i"
    mat = (raw.get("nut", "") + " " + raw.get("mat", "")).lower()
    if "316l" in mat or "1.4404" in mat:
        out["ss"] = 1
    if "epdm" in raw.get("seal", "").lower():
        out["ep"] = 1
    if "yes" in raw.get("drag", "").lower() or "drag chain" in feat:
        out["dr"] = 1
    if "yes" in raw.get("si", "").lower() or "free from silicone" in feat:
        out["sf"] = 1
    if "screened" in feat or "shielded" in feat:
        out["sh"] = 1
    amp = parse_amp(raw.get("amp"))
    if amp is not None:
        out["a"] = amp
    ma = parse_amp(raw.get("ma"))
    if ma is not None:
        out["ma"] = ma
    temp = (raw.get("temp") or "").replace("...", "..").strip()
    if temp and re.match(r"^-?\d+\s*\.\.\s*-?\d+$", temp):
        out["t"] = re.sub(r"\s+", "", temp)
    wire = parse_wire(raw.get("cable", ""))
    if wire:
        out["w"] = wire
    return out


def main():
    data = json.loads(SRC.read_text(encoding="utf-8"))
    pc_map = json.loads(PC_SRC.read_text(encoding="utf-8")).get("p", {}) if PC_SRC.exists() else {}
    out = {}
    class_b = 0
    for sku, raw in sorted(data.get("p", {}).items()):
        c = compact(raw)
        pc = (pc_map.get(sku, {}).get("cls") or "").strip().upper()
        if pc.startswith("B"):
            c["pc"] = "B"
            class_b += 1
        if c:
            out[sku] = c
    for sku, rec in sorted(pc_map.items()):
        pc = (rec.get("cls") or "").strip().upper()
        if pc.startswith("B") and sku not in out:
            out[sku] = {"pc": "B"}
            class_b += 1
    DST.write_text(
        json.dumps({"asof": data.get("asof", ""), "p": out}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"wrote {len(out)} SKUs (Class B={class_b}) -> {DST} ({DST.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
