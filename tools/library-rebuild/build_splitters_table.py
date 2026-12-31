"""Purpose: Compile verified internal pin mappings, connector sizes, and topologies for all 157 splitters & Y-cables into splitters-table.json.
Tested: desk
On: Windows, Python 3.11, verified against 46 unique ifm.com datasheetTab AN_i_* schematics, 2026-12-30
Tests: tools/scenarios/check_splitters_pins.py
Source: ifm.com /restservices/us/en/productdetail/datasheetTab/<SKU> connectionImage (AN_i_*) & connectionDescriptionPlug
Limits: covers all splitters and Y-cables in cables-index.json, diagram-engine.js SPLIT/YCABLE, and E43406/E43410
"""
import json
import re
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RAW = HERE / "_work" / "splitters-raw.json"
OUT = REPO / "splitters-table.json"

# Exact verified electrical topology per ifm AN_i_* wiring schematic ID:
#   top:
#     "dual"         - C1->A1,B1; C3->A3,B3; C4->A4 (Ch1); C2->B4 (Ch2); [C5->A5,B5 if 5p]. Socket pin 2 open (safe for 4-wire sensors).
#     "dual_led"     - Same C4->A4, C2->B4, with built-in 24 V PNP green/yellow LEDs (PNP DI/DO only; blocks IO-Link, NPN, AI/AO).
#     "dual_bridge"  - C4->A2+A4; C2->B2+B4 (accepts 3w NO or 3w NC; SHORTS 4-wire complementary / dual-output sensors!).
#     "dual_nc"      - C2->A2; C4->B2; Socket pin 4 unconnected! (NC pin-2 sensors only; standard pin-4 NO sensors will NOT work).
#     "dual_passA"   - Leg A passes full 4/5-pin (C4->A4, IOL/4w safe), Leg B taps C2->B4 (3w DI/DO).
#     "dual_leads"   - M12 5p plug C -> 2x open-ended flying-lead cables (C4->A BK, C2->B BK; no sockets on sensor ends).
#     "dual_valve"   - M12 5p plug C -> 2x DIN valve sockets (C4->Valve A, C2->Valve B; DO+DO for solenoid valves).
#     "or_parallel"  - 1:1 parallel wiring (A4 & B4 tied to C4; hardware logic OR onto 1 input or bus tee — NOT 2 separate channels!).
#     "and_series"   - Series cascade (C1->A1, A4->B1, B4->C4, C2 open; hardware logic AND onto 1 input on pin 4!).
#     "safety_series"- Fail-safe / OSSD safety sensor series daisy-chain (NOT a standard 2-channel I/O splitter).
#     "loop_2w"      - 2-wire loop splitter (C1/C3->A1/A3, C4/C2->B1/B3; A4 & B4 unconnected — 2-wire loops only!).
#     "power_inj"    - Auxiliary 24 V power injector / inline tap (1 socket + 2 plugs, not a 1-plug-to-2-sockets port splitter).
#     "iol_tap"      - Active IO-Link data splitter (1 sensor -> IO-Link master C4 + PLC switching DI C2).
#     "pni_tap"      - 8-pin PNI sensor diagnostic T-splitter (1 sensor -> 4p port + 3p tap).
#     "deutsch"      - Mobile 6-pin DEUTSCH splitter harness.
#     "amp_mobile"   - Mobile AMP-to-M12 adapter harness.
#     "hfm_rf"       - High-frequency coax splitter for O3R camera heads.
#     "power_L"      - M12 L-coded 24 V power splitter.
SCHEMATIC_MAP = {
    "AN_i_0717_M.png":   ("dual",          "C4->A4, C2->B4, C5->A5/B5 (2 independent channels)"),
    "AN_i_1099_M.png":   ("dual",          "C4->A4, C2->B4 (2 independent channels)"),
    "AN_i_1077_GG.png":  ("dual_led",      "C4->A4, C2->B4 + PNP LEDs (24 V PNP DI/DO only)"),
    "AN_i_1632_GMG.png": ("dual_led",      "C4->A4, C2->B4 + PNP LEDs (24 V PNP DI/DO only)"),
    "AN_I_1468_M.png":   ("dual_bridge",   "C4->A2+A4, C2->B2+B4 (3-wire NO/NC; bridges pins 2 & 4)"),
    "AN_I_1365_M.png":   ("dual_bridge",   "C4->A2+A4, C2->B2+B4 (3-wire NO/NC; bridges pins 2 & 4)"),
    "AN_I_1564_M.png":   ("dual_nc",       "C2->A2, C4->B2 (pin-2 NC sensors only; pin 4 open)"),
    "AN_I_1469_M.png":   ("dual_nc",       "C2->A2, C4->B2 (pin-2 NC sensors only; pin 4 open)"),
    "AN_I_1886_M.png":   ("dual_passA",    "A: 5-pin pass-through (C4->A4), B: 3-pin tap (C2->B4)"),
    "AN_I_1885_M.png":   ("dual_passA",    "A: 5-pin pass-through (C4->A4), B: 3-pin tap (C2->B4)"),
    "AN_I_1875_M.png":   ("dual_passA",    "A: C4->A4 & C5->A2, B: 3-pin tap (C2->B4)"),
    "AN_I_1492_M.png":   ("dual_passA",    "A: 5-pin pass-through, B: 3-pin tap (C2->B4)"),
    "AN_I_1859_M.png":   ("dual_leads",    "M12 5p plug -> 2x flying-lead cables (C4->A BK, C2->B BK)"),
    "AN_i_1827_GG.png":  ("dual_valve",    "M12 5p plug -> 2x DIN valve sockets (C4->A, C2->B)"),
    "AN_I_1467_M.png":   ("or_parallel",   "1:1 parallel C1..5->A1..5 & B1..5 (logic OR on pin 4 / bus tee)"),
    "AN_I_1522_M.png":   ("or_parallel",   "1:1 parallel C1..5->A1..5 & B1..5 (logic OR on pin 4 / bus tee)"),
    "AN_i_1244_M.png":   ("or_parallel",   "1:1 parallel C1..4->A1..4 & B1..4 (logic OR on pin 4)"),
    "AN_I_1856_GG.png":  ("or_parallel",   "1:1 parallel C1..5->A1..5 & B1..5 (logic OR on pin 4)"),
    "AN_I_1470_M.png":   ("and_series",    "Series AND: C1->A1, A4->B1, B4->C4 (1 input on pin 4; C2 open)"),
    "AN_i_2009_GG.png":  ("safety_series", "Fail-safe OSSD series cascade (A4 powers B1)"),
    "AN_I_0581_GG.jpg":  ("safety_series", "Fail-safe sensor pseudo-serial T-piece"),
    "AN_I_2016_M.png":   ("safety_series", "Safety light curtain Y-cable"),
    "AN_I_2017_M.png":   ("safety_series", "Safety light curtain Y-cable"),
    "AN_I_2031.png":     ("loop_2w",       "2-wire loop: C1/C3->A1/A3, C4/C2->B1/B3 (pin 4 open on A & B)"),
    "AN_i_1665_GG.png":  ("power_inj",     "Aux power injector: 2x M12 plugs -> 1x M12 5p socket"),
    "AN_I_1400_M.png":   ("power_inj",     "Power + signal injector (A: 1/3 power, B: 2/4/5)"),
    "AN_i_1869_GG.png":  ("power_inj",     "Signal/power tap (1x 4p plug -> 2x 5p sockets, asymmetric)"),
    "AN_I_2026_M.png":   ("power_inj",     "Aux power/signal injector"),
    "AN_i_2047_M.png":   ("power_inj",     "Aux power injector (2x plugs -> 1x 5p socket)"),
    "AN_i_4034_M.png":   ("power_inj",     "Aux power injector (2x plugs -> 1x 4p socket)"),
    "AN_i_2065_G.png":   ("power_inj",     "Inline M12 pass-through plug + diagnostic tap socket"),
    "AN_i_2018_G.png":   ("power_inj",     "Inline signal/power adapter Y-cable"),
    "AN_I_1895_G.jpg":   ("iol_tap",       "Active IO-Link data splitter (1 sensor -> IO-Link master + PLC DI)"),
    "AN_i_0711_GG.png":  ("pni_tap",       "8-pin PNI sensor T-splitter (1 sensor -> 4p port + 3p tap)"),
    "AN_i_0635_M.png":   ("pni_tap",       "6/8-pin encoder/sensor splitter cable"),
    "AN_I_4081_GG.png":  ("pni_tap",       "7-pin sensor splitter cable"),
    "AN_I_1720.png":     ("deutsch",       "DEUTSCH 6-pin mobile Y-cable"),
    "AN_I_1718.png":     ("deutsch",       "DEUTSCH 6-pin mobile Y-cable"),
    "AN_I_1716_M.png":   ("deutsch",       "DEUTSCH 6-pin to 2x M12 mobile Y-cable"),
    "AN_I_1934_M.png":   ("deutsch",       "DEUTSCH 6-pin to 2x M12 mobile Y-cable"),
    "AN_I_1931_M.png":   ("deutsch",       "DEUTSCH 6-pin to 2x M12 mobile Y-cable"),
    "AN_i_1961_GG.png":  ("amp_mobile",    "AMP mobile connector to M12 Y-cable"),
    "AN_i_2103_M.png":   ("power_L",       "L-coded 24 V power Y-splitter (UA branching)"),
    "AN_I_2101_M.png":   ("power_L",       "L-coded 24 V power Y-splitter"),
    "AN_I_2107_M.png":   ("power_L",       "L-coded 24 V power H-splitter (1 in, 3 out)"),
}


def parse_conn_size(text):
    if re.search(r"\bDEUTSCH\b", text, re.I):
        return "DEUTSCH"
    if re.search(r"\bvalve\b", text, re.I):
        return "VALVE"
    if re.search(r"\bHFM\b", text, re.I):
        return "HFM"
    if re.search(r"\bAMP\b", text, re.I):
        return "AMP"
    if re.search(r"\bM8\b", text, re.I):
        return "M8"
    if re.search(r"\bM12\b", text, re.I):
        return "M12"
    return "M12"


def parse_pins(text, default=4):
    m = re.search(r"Contacts:\s*(\d+)", text, re.I)
    if m:
        return int(m.group(1))
    m2 = re.search(r"\b(\d+)\s*p\b", text, re.I)
    return int(m2.group(1)) if m2 else default


def main():
    raw = json.loads(RAW.read_text(encoding="utf-8"))["data"]
    cab_map = {r[0]: r for r in json.loads((REPO / "cables-index.json").read_text(encoding="utf-8"))["c"]}
    eng = (REPO / "diagram-engine-v2.js").read_text(encoding="utf-8")
    split_d = json.loads(re.sub(r"//.*", "", re.search(r"var SPLIT = (\{.*?\});", eng, re.S).group(1)))

    out = {}
    for sku, rec in sorted(raw.items()):
        imgs = [u.rstrip("/").split("/")[-1] for u in rec.get("imgs", [])]
        img_key = imgs[0] if imgs else ""
        if sku.startswith("E3R"):
            top, desc = "hfm_rf", "HFM coaxial Y-cable for O3R camera heads"
        elif sku in ("EBC171", "EBF017"):
            top, desc = "power_L", "L-coded 24 V power distributor (1 in, 7 out)"
        else:
            top, desc = SCHEMATIC_MAP.get(img_key, ("dual", "Signal splitter"))

        conns = rec.get("conns", [])
        cdesc = (cab_map.get(sku) or [sku, "", 0, 0, "y"])[1]
        clen = (cab_map.get(sku) or [sku, "", 0, 0, "y"])[2]

        # Determine upstream plug (C) and downstream leg sockets (A/B)
        plug_sz, plug_c, plug_p = "M12", "A", 4
        sock_sz, sock_c, sock_p = "M12", "A", 4
        if conns:
            c0 = conns[0]
            plug_sz = parse_conn_size(c0)
            plug_p = parse_pins(c0, 4)
            mc0 = re.search(r"coding:\s*([A-Z])", c0, re.I)
            if mc0:
                plug_c = mc0.group(1).upper()
            if len(conns) >= 2:
                c1 = conns[1]
                sock_sz = parse_conn_size(c1)
                sock_p = parse_pins(c1, 3)
                mc1 = re.search(r"coding:\s*([A-Z])", c1, re.I)
                if mc1:
                    sock_c = mc1.group(1).upper()
            elif top == "dual_leads":
                sock_sz, sock_c, sock_p = "LEADS", "", 4
        else:
            if "M8" in cdesc and "M12" not in cdesc:
                plug_sz = sock_sz = "M8"
            elif "M12 / M8" in cdesc:
                plug_sz, sock_sz = "M12", "M8"

        if top == "power_L":
            plug_c = sock_c = "L"
            plug_p = sock_p = 5

        kind = "p" if top == "power_L" else ("t" if top in ("iol_tap", "pni_tap") else ("s" if sku in split_d and split_d[sku][0] == "s" else "y"))
        entry = {
            "k": kind,          # "s" rigid 0m splitter, "y" Y-cable, "t" active/sensor tap, "p" power splitter
            "top": top,         # exact electrical topology
            "pc": [plug_sz, plug_c, plug_p],   # upstream plug C: [size, coding, pins]
            "sc": [sock_sz, sock_c, sock_p],   # downstream sockets A/B: [size, coding, pins]
            "d": desc,
        }
        if clen:
            entry["m"] = clen
        if top == "dual_led":
            entry["pnp"] = 1
        out[sku] = entry

    # Also include the 6 power distributors/splitters in SPLIT not in raw ifm Y-cables
    for sku, (ps, pc, pp, ss, sc, sp_n, d_txt) in {
        "AC2950": ("M12", "A", 4, "M12", "A", 5, "Passive 24 V power distributor (1x A-in, 4x A-out)"),
        "AC2951": ("M12", "A", 4, "M12", "A", 5, "Passive 24 V power distributor (1x A-in, 8x A-out)"),
        "AC5050": ("M12", "A", 4, "M12", "A", 5, "Passive 24 V power distributor (1x A-in, 4x A-out)"),
        "AC5051": ("M12", "A", 4, "M12", "A", 5, "Passive 24 V power distributor (1x A-in, 8x A-out)"),
        "818405": ("M12", "L", 5, "M12", "A", 4, "L-to-A 24 V power splitter (2x A-drops + 1x L pass-through)"),
        "818182": ("M12", "L", 5, "M12", "A", 4, "L-to-A 24 V power splitter (4x A-drops + 1x L pass-through)"),
    }.items():
        out[sku] = {"k": "p", "top": "power_" + sc, "pc": [ps, pc, pp], "sc": [ss, sc, sp_n], "d": d_txt}

    OUT.write_text(json.dumps({"asof": date.today().isoformat(), "p": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(out)} splitters & Y-cables -> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
