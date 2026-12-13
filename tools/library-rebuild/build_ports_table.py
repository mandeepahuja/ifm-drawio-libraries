"""Builds ports-table.json (what the ports of each master, hub, module, switch and power supply are) from ports-map.json (survey_ports.py).

One entry per part, read from that part's own datasheet. The table is what Quick Build / Auto-Wire use to wire the right port with the
right cable; the picture only tells where the sockets are drawn.

  t     master | fbio (Ethernet module with digital ports, no IO-Link) | hub (IO-Link module) | switch | psu
  eth   {"fb": fieldbus / switch ports, "iot": IoT ports, "c": coding}
  pin   {"c": coding}      power in           pout {"c": coding}    power out (daisy chain)
  aux   {"c": coding}      auxiliary power socket of a hub (UA)
  inp   {"c": coding}      IO-Link socket of a hub (towards the master)
  io    {"n": ports, "c": coding, "cls": "BBBBAAAA" (master; X = either, set per port), "spp": signal pins per port,
         "fn": "IIIIOOOO" (I = input port, O = output port, B = both), "ai": pin carrying the analog input, "pins": {pin: text}}
  outs  {"n": sockets, "c": coding}   output sockets of a power supply
  cap   {"di","do","ai","ao"}         signals of the whole part (product page)
  need  "A" | "B"                     master port class a hub needs
  warn  things the reader could not decide: review these by hand (an empty coding is "?", never guessed)

usage:  python build_ports_table.py     (reads ports-map.json, writes ports-table.json in the repository root)
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def rng(name):
    """'X01...X08' -> 8; 'X1.0...X1.7' -> 8; 'IN / OUT XF1, XF2' -> 2 (counted by names)."""
    n = 0
    for part in name.split(","):
        m = re.search(r"X(\d+)(?:\.(\d+))?\s*\.\.\.\s*X(\d+)(?:\.(\d+))?", part)
        if m:
            n += (int(m.group(4)) - int(m.group(2)) + 1) if m.group(2) is not None else (int(m.group(3)) - int(m.group(1)) + 1)
        elif re.search(r"\bX[A-Z]?\d", part):
            n += 1
    return n


def plug(s):
    m = re.search(r"(\d+)\s*x\s*M(?:8|12)", s)
    c = re.search(r"coding:\s*([A-Z])", s)
    k = re.search(r"Contacts:\s*(\d+)", s)
    return {"n": int(m.group(1)) if m else (1 if re.search(r"M(8|12)", s) else 0), "c": c.group(1) if c else "", "k": int(k.group(1)) if k else 0}


def classes(name):
    """'IO-Link Port Class B X1...X4,IO-Link Port Class A X5...X8' -> {1:'B',...,5:'A'...}; 'Class A/B X1...X8' -> 'X' (either) per port"""
    out = {}
    for m in re.finditer(r"Class\s*(A/B|A|B)\s*X(\d+)\s*\.\.\.\s*X(\d+)", name):
        for p in range(int(m.group(2)), int(m.group(3)) + 1):
            out[p] = "X" if m.group(1) == "A/B" else m.group(1)
    return out


def pins_of(rows):
    d = {}
    for r in rows:
        m = re.match(r"\s*(\d)\s*:?\s*(.*)", r)
        if m:
            d[m.group(1)] = m.group(2).strip()
    return d


SIGNAL = re.compile(r"\b(DI|DO|MP)\s?\d\b|\bIN\s?\d\b|\bOUT\s?\d?\b|\bDI\b|\bDO\b|digital (in|out)put|data input|^MP|\bI/O\s?\d\b|multifunctional input", re.I)
NOT_SIGNAL = re.compile(r"\s*(sensor supply|L\s?[+-]|GND|n\.?c|not used|FE)", re.I)


def signal_pins(pins):
    return [k for k, t in pins.items() if SIGNAL.search(t) and not NOT_SIGNAL.match(t)]


def fn_of(sec, sub):
    # the port group's own name decides ("Digital Output X1...X4"); otherwise the section ("inputs / outputs" = either)
    for s in (sub.lower(), sec.lower()):
        if re.search(r"inputs?\s*/\s*outputs?", s): return "B"
        if re.search(r"digital output|\boutputs?\b", s): return "O"
        if re.search(r"digital input|\binputs?\b", s): return "I"
    return "B"


def num(a, *keys):
    for k in keys:
        v = a.get(k)
        if v is not None:
            m = re.search(r"(\d+)", v)
            if m:
                return int(m.group(1))
    return 0


def kind(title):
    t = title.lower()
    if "power supply" in t: return "psu"
    if "amplifier" in t: return "amp"
    if "master" in t: return "master"
    if t.startswith("ethernet module"): return "fbio"
    if "switch" in t: return "switch"
    return "hub"


def rows_of(subs):
    return any(rows for _, rows in subs)


def build(part, v):
    secs, a, title = v["s"], v["a"], v["title"]
    e = {"t": kind(title), "title": title}
    warn = []
    eth = {"fb": 0, "iot": 0, "c": ""}
    ios = []
    vs = None
    for sec, pl, subs in secs:
        s = sec.lower()
        p = plug(pl)
        nm = " ".join(x[0] for x in subs)
        if e["t"] == "psu":
            if re.search(r"output voltage", s): e["outs"] = {"n": p["n"] or 1, "c": p["c"] or "?", "k": p["k"]}
            elif re.search(r"io-link", s): e["inp"] = {"c": p["c"] or "?", "k": p["k"]}
            elif s == "electrical connection" and p["c"]: e["outs"] = {"n": p["n"] or 1, "c": p["c"], "k": p["k"]}
            continue
        if "ethernet" in s or "profinet" in s:
            eth["c"] = p["c"] or eth["c"]
            for sub, rows in subs:
                if e["t"] == "switch":
                    eth["fb"] += rng(sub) or len(re.findall(r"X[A-Z]?\d+", sub))
                    continue
                # "EtherCAT X21, X22,IoT X23" / "IoT X21, X22" / "IN/OUT XF1, XF2" / "IN/OUT XI1, XI2": a word starts a group, the ports after it follow it
                iot = False
                for seg in sub.split(","):
                    if re.search(r"IoT", seg): iot = True
                    elif re.search(r"[A-Za-z]{2,}", re.sub(r"X[A-Z]?\d+", "", seg)): iot = False
                    for tok in re.findall(r"X([A-Z]?)\d+", seg):
                        if iot or tok == "I": eth["iot"] += 1
                        else: eth["fb"] += 1
            if not subs and e["t"] == "switch":
                eth["fb"] += p["n"]
        elif re.search(r"voltage supply in$|supply in$", s):
            if rows_of(subs) or p["c"]: e["pin"] = {"c": p["c"] or "?", "k": p["k"]}
        elif s.endswith("voltage supply out"):
            if rows_of(subs) or p["c"]: e["pout"] = {"c": p["c"] or "?", "k": p["k"]}
        elif s.endswith("aux"):
            e["aux"] = {"c": p["c"] or "?", "k": p["k"], "n": nm}
        elif s.endswith("voltage supply") or s.endswith("plug"):
            vs = {"c": p["c"] or "?", "k": p["k"], "n": nm}
        elif re.search(r"io-link$", s):
            if e["t"] == "master":
                ios.append((p, subs, sec, "master"))
            elif e["t"] == "fbio":
                ios.append((p, subs, sec, "io"))      # an Ethernet module lists its digital ports under "IO-Link" on some parts
            else:
                e["inp"] = {"c": p["c"] or "?", "k": p["k"]}
        elif re.search(r"inputs?|outputs?|socket|process connection|digital", s):
            ios.append((p, subs, sec, "io"))
        elif s == "electrical connection":
            if "terminals" in pl: e["terminals"] = True
        elif "usb" in s:
            e["usb"] = {"c": p["c"], "k": p["k"]}
        else:
            warn.append("section not understood: " + sec)
    if vs:
        if e["t"] == "hub" and "inp" in e: e["aux"] = vs      # the second power socket of a module (UA)
        elif e["t"] == "hub": e["inp"] = vs                    # an AirBox is powered and read through this one plug
        else: e["pin"] = vs
    if eth["fb"] or eth["iot"]:
        e["eth"] = eth
    if ios:
        n = 0; fn = ""; cls = {}; pins = {}; coding = ""; spp = 0
        for p, subs, sec, how in ios:
            for sub, rows in subs or [("", [])]:
                c = 0
                if rows and re.match(r"\s*1\s*-\s*(\d+)\s*I/O", " ".join(rows)):
                    c = int(re.match(r"\s*1\s*-\s*(\d+)\s*I/O", " ".join(rows)).group(1))     # "1-16 I/O": 16 terminals (X1.16 and X1.17 are the supply)
                    rows = []
                    spp = max(spp, 1)
                if not c:
                    c = rng(sub) or (rng(rows[0]) if rows else 0)
                if not c:
                    c = p["n"] if len(subs) <= 1 else 1
                n += c
                fn += (fn_of(sec, sub) if how == "io" else "B") * c
                cls.update(classes(sub))
                m1 = re.match(r"Port X(\d+)$", sub.strip())
                if m1:
                    pp0 = pins_of(rows)
                    cls[int(m1.group(1))] = "B" if any("UA" in t for t in pp0.values()) else "A"
                pp = pins_of(rows)
                if pp and not pins: pins = pp
                if pp: spp = max(spp, len(signal_pins(pp)))
            coding = coding or p["c"]
        if e.get("terminals") and spp == 2 and e["t"] == "hub":
            n *= 2; spp = 1      # terminal modules are drawn and counted pin by pin
        io = {"n": n, "c": coding or "?", "pins": pins, "spp": spp}
        if e["t"] != "master": io["fn"] = fn
        if cls and e["t"] == "master":
            io["cls"] = "".join(cls.get(i, "?") for i in range(1, n + 1))
        e["io"] = io
    di = num(a, "Number of digital inputs"); do = num(a, "Number of digital outputs")
    ai = num(a, "Number of analog inputs"); ao = num(a, "Number of analog outputs")
    if not (di or do):
        t = a.get("Number of inputs and outputs", "") or a.get("Total number of inputs and outputs", "")
        m = re.search(r"digital inputs?:\s*(\d+)", t); di = int(m.group(1)) if m else di
        m = re.search(r"digital outputs?:\s*(\d+)", t); do = int(m.group(1)) if m else do
    e["cap"] = {"di": di, "do": do, "ai": ai, "ao": ao}
    if "io" in e and e["t"] == "fbio" and not (di or do):
        io = e["io"]
        e["cap"]["di"] = sum(io["spp"] for f in io["fn"] if f == "I")
        e["cap"]["do"] = sum(io["spp"] for f in io["fn"] if f == "O")
    if ai and "io" in e and e["t"] == "hub" and "2" in e["io"]["pins"] and re.search(r"MP|DI", e["io"]["pins"]["2"]):
        e["io"]["ai"] = "2"       # pin 2 carries the analog input (confirmed for the AL2605; applied to the other MP hubs with analog inputs)
    cls = a.get("Required master port class") or a.get("Master port class")
    if cls and e["t"] == "hub":
        e["need"] = cls.strip()[:1]
    for k in ("pin", "pout", "aux", "inp"):
        if k in e and e[k]["c"] == "?":
            warn.append(k + ": the datasheet gives no coding for this socket")
    if "io" in e and e["io"]["c"] == "?":
        warn.append("io: the datasheet gives no coding for the port sockets")
    if e["t"] == "master" and "io" not in e:
        warn.append("master without IO-Link section")
    if warn:
        e["warn"] = warn
    return e


def main():
    m = json.loads((HERE / "ports-map.json").read_text(encoding="utf-8"))
    table = {p: build(p, v) for p, v in m["p"].items()}
    (REPO / "ports-table.json").write_text(json.dumps({"asof": m["asof"], "p": table}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    warned = [p for p, v in table.items() if v.get("warn")]
    print(len(table), "parts,", len(warned), "with something to review by hand")
    for p in warned:
        print(" ", p, table[p]["warn"])


if __name__ == "__main__":
    main()
