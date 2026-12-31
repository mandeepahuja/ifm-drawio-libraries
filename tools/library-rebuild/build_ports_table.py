"""Builds ports-table.json (what the ports of each master, hub, module, switch and power supply are) from ports-map.json (survey_ports.py).

One entry per part, read from that part's own datasheet. The table is what Quick Build / Auto-Wire use to wire the right port with the
right cable; the picture only tells where the sockets are drawn.

  t     master | fbio (Ethernet module with digital ports, no IO-Link) | hub (IO-Link module) | switch | psu | pdm (power distribution module: AC2950, AC2951, AC5050, AC5051)
  eth   {"fb": fieldbus / switch ports, "iot": IoT ports, "c": coding}
  pin   {"c": coding}      power in           pout {"c": coding}    power out (daisy chain)
  aux   {"c": coding}      auxiliary power socket of a hub (UA)
  pb    {"c": coding}      PROFIBUS ports (M12 B) of a PROFIBUS master: it has no Ethernet
  terminals true           push-in terminals instead of M12 sockets (cabinet masters AL19xx); the coding of those sockets is "terminal"
  inp   {"c": coding}      IO-Link socket of a hub (towards the master)
  io    {"n": ports, "c": coding, "cls": "BBBBAAAA" (master; X = either, set per port), "spp": signal pins per port,
         "fn": "IIIIOOOO" (I = input port, O = output port, B = both), "ai": pin carrying the analog input, "pins": {pin: text}}
  outs  {"n": sockets, "c": coding}   output sockets of a power supply
  thru  {"c": coding}                 pass-through socket of a power splitter (third-party L-to-A splitters: the last snap point of the picture)
  cap   {"di","do","ai","ao"}         signals of the whole part (product page)
  need  "A" | "B"                     master port class a hub needs
  warn  things the reader could not decide: review these by hand (an empty coding is "?", never guessed)

Third-party parts have no ifm datasheet: their entries are hand-entered from the maker's manual in third_party_ports.json (add_third_party_power.py) and
merged in here, so a rebuild keeps them.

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


def kinds_of(text, ai_part, typ):
    """What one pin of a port can carry, from the datasheet text of that pin: DI, DO, AI, AO, IOL (IO-Link C/Q), TEMP (RTD / thermocouple).
    Supply, FE and unused pins carry nothing.  A master's C/Q pin is also a DI / DO in SIO mode.  Pin 2 of a multipurpose (MP) pin of a module
    that has analog inputs also carries the analog input (confirmed for the AL2605)."""
    u = text.strip().upper()
    if re.search(r"PT100|PT1000|TCK|TCJ", u): return ["TEMP"]
    if re.match(r"(N\.?C\.?\b|NOT USED|FE\b|FUNCTIONAL EARTH|RESERVED)", u): return []
    k = []
    if "IO-LINK" in u: k.append("IOL")
    if re.search(r"\bAI\b", u): k.append("AI")
    if re.search(r"\bAO\b", u): k.append("AO")
    if re.search(r"\bDI\d?\b|DIGITAL INPUT|DATA INPUT|\bIN ?\d\b|\bIN\b|\bI[12]\b|MULTIFUNCTIONAL INPUT|\bI/O\d?\b|\bI1/O1\b", u): k.append("DI")
    if re.search(r"\bDO\d?\b|DIGITAL OUTPUT|\bOUT ?\d?\b|\bO[12]\b|\bI/O\d?\b|\bI1/O1\b", u): k.append("DO")
    if "AI" in k and re.search(r"\bIN\b\s*AI", u) and "DI" in k: k.remove("DI")
    if "AO" in k and re.search(r"\bOUT\b\s*AO", u) and "DO" in k: k.remove("DO")
    if ai_part and (re.match(r"MP2\b", u) or "MULTIFUNCTIONAL INPUT" in u) and "AI" not in k: k.append("AI")
    if typ == "master" and "IOL" in k:
        for x in ("DI", "DO"):
            if x not in k: k.append(x)
    return k


def group_pins(pp, ai_part, typ):
    """{pin: [kinds]} of the pins that carry a signal; a temperature module uses all four pins for one signal."""
    kp = {}
    for pin, text in pp.items():
        kk = kinds_of(text, ai_part, typ)
        if kk: kp[pin] = kk
    if any("TEMP" in v for v in kp.values()):
        return {"2": ["TEMP"]}
    return kp


def fn_from(kp, fallback):
    ks = {x for v in kp.values() for x in v}
    if not ks: return fallback
    ins, outs = bool(ks & {"DI", "AI"}), bool(ks & {"DO", "AO"})
    return "B" if ins and outs else ("I" if ins else ("O" if outs else fallback))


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
    if "power distributor" in t or "power distribution" in t: return "pdm"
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
        if e["t"] == "pdm":
            # a passive power distributor: one power input and N power outputs ("IO-Link operation 1...8"), all the same coding
            if re.search(r"power in|\binput$", s): e["pin"] = {"c": p["c"] or "?", "k": p["k"]}
            elif re.search(r"power out|\boutput$", s):
                n = 0
                for sub, rows in subs:
                    m = re.search(r"(\d+)\s*\.\.\.\s*(\d+)", sub)      # "IO-Link operation 1...8" (8) or "X2...8" (7)
                    if m: n = max(n, int(m.group(2)) - int(m.group(1)) + 1)
                e["outs"] = {"n": n or 1, "c": p["c"] or "?", "k": p["k"]}
            continue
        if e["t"] == "psu":
            if re.search(r"output voltage", s): e["outs"] = {"n": p["n"] or 1, "c": p["c"] or "?", "k": p["k"]}
            elif re.search(r"io-link", s): e["inp"] = {"c": p["c"] or "?", "k": p["k"]}
            elif s == "electrical connection" and p["c"]: e["outs"] = {"n": p["n"] or 1, "c": p["c"], "k": p["k"]}
            continue
        if "ethernet" in s or "profinet" in s:
            eth["c"] = p["c"] or eth["c"]
            if "RJ45" in pl: eth["c"] = "RJ45"
            # a cabinet master with an IoT interface lists its two RJ45 sockets without a name
            if not subs and e["t"] == "master" and "RJ45" in pl:
                eth["iot" if "iot interface" in title.lower() else "fb"] += 2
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
        elif "profibus" in s:
            e["pb"] = {"c": p["c"] or "B"}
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
            # a cabinet master lists its supply and its IO-Link ports as named groups under this one heading: they are push-in terminals
            for sub, rows in subs:
                if re.search(r"voltage supply", sub, re.I):
                    vs = {"c": "terminal", "k": len(rows), "n": sub}
                    e["terminals"] = True
                elif re.search(r"io-link port", sub, re.I):
                    ios.append(({"n": 0, "c": "terminal", "k": 4}, [(sub, rows)], sec, "master" if e["t"] == "master" else "io"))
                    e["terminals"] = True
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
        n = 0; fn = ""; cls = {}; coding = ""; spp = 0; groups = []
        ai_part = num(a, "Number of analog inputs") > 0
        for p, subs, sec, how in ios:
            for sub, rows in subs or [("", [])]:
                c = 0
                if rows and re.match(r"\s*1\s*-\s*(\d+)\s*I/O", " ".join(rows)):
                    c = int(re.match(r"\s*1\s*-\s*(\d+)\s*I/O", " ".join(rows)).group(1))     # "1-16 I/O": 16 terminals (X1.16 and X1.17 are the supply)
                    rows = []
                    groups.append({"n": c, "p": {"1": ["DI", "DO"]}, "f": "B"})
                if not c:
                    c = rng(sub) or (rng(rows[0]) if rows else 0)
                if not c:
                    c = p["n"] if len(subs) <= 1 else 1
                n += c
                cls.update(classes(sub))
                m1 = re.match(r"Port X(\d+)$", sub.strip())
                if m1:
                    pp0 = pins_of(rows)
                    cls[int(m1.group(1))] = "B" if any("UA" in t for t in pp0.values()) else "A"
                pp = pins_of(rows)
                if pp:
                    kp = group_pins(pp, ai_part, e["t"])
                    fb = fn_of(sec, sub) if how == "io" else "B"
                    groups.append({"n": c, "p": kp, "f": fn_from(kp, fb)})
                elif not (rows == [] and groups and groups[-1].get("n") == c and groups[-1]["p"] == {"1": ["DI", "DO"]}):
                    groups.append({"n": c, "p": {}, "f": fn_of(sec, sub) if how == "io" else "B"})
            coding = coding or p["c"]
        if e.get("terminals") and e["t"] == "hub":
            # terminal modules are drawn and counted pin by pin: every terminal is one signal pin
            for g in groups:
                if len(g["p"]) > 1:
                    g["n"] *= len(g["p"])
                    g["p"] = {"1": sorted({x for v in g["p"].values() for x in v})}
            n = sum(g["n"] for g in groups)
        fn = "".join(g["f"] * g["n"] for g in groups)
        spp = max([len(g["p"]) for g in groups] or [0])
        io = {"n": n, "c": coding or "?", "spp": spp, "g": groups}
        if e["t"] != "master": io["fn"] = fn
        ai_pin = [pin for g in groups for pin, v in g["p"].items() if "AI" in v]
        if ai_pin: io["ai"] = ai_pin[0]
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
    tp = HERE / "third_party_ports.json"
    if tp.exists():
        table.update(json.loads(tp.read_text(encoding="utf-8")))
    ep = HERE / "extra_ifm_ports.json"
    if ep.exists():
        table.update(json.loads(ep.read_text(encoding="utf-8")))
    (REPO / "ports-table.json").write_text(json.dumps({"asof": m["asof"], "p": table}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    warned = [p for p, v in table.items() if v.get("warn")]
    print(len(table), "parts,", len(warned), "with something to review by hand")
    for p in warned:
        print(" ", p, table[p]["warn"])


if __name__ == "__main__":
    main()
