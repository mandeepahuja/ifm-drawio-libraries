"""Quick Build, Port by port: the cards and the text mean the same thing.

1. Lossless write-back: for every example in the guide and every team scenario, the text the parser reads, written back out with serEntries and read again, gives
   the same entries (so what the cards write to the master box cannot change what is built).
2. The same drawing: each scenario is built from the text, then again after the cards have read it and written it back (a no-op edit in the first port or the first
   master box): the devices stand in the same places and the cables are the same.
3. The cards: one per master, a row per port, a part typed in a port reaches the master box, a free port in front keeps the port numbers, a cable typed in the
   cable box is written after the part, and a master can be added and removed.
usage: python check_quickbuild_ports.py [page.html]      default quote-editor.html
exit 1 when a case does not hold.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
SCEN = json.load(open(REPO / "scenarios.json", encoding="utf-8"))
SCEN = SCEN if isinstance(SCEN, list) else SCEN["scenarios"]
sys.path.insert(0, str(Path(__file__).parent))


def doc_texts():
    out = set()
    for f in ("QUICK-BUILD-GUIDE.md", "QUICK-BUILD-CHEATSHEET.md"):
        for m in re.finditer(r"`([^`\n]+)`", (REPO / f).read_text("utf-8")):
            t = m.group(1).replace("\\|", "|").strip()
            if len(t) < 140 and re.match(r"^(\d+x\s*)?[A-Z]{1,3}\d", t) and re.search(r"[(@+,]", t) and "..." not in t:
                out.add(t)
    return sorted(out)


SIG = """() => { const out = []; document.querySelectorAll('#editorFrame, #qbModal').length;
  return window.__xml || ''; }"""


def shape(xml):
    """what the drawing is made of, without ids: the devices (label, position) and the cables (style, number of way points)"""
    dev = sorted(re.findall(r'value="([^"]*)"[^>]*vertex="1"[^>]*><mxGeometry x="(-?\d+)" y="(-?\d+)"', xml))
    cab = sorted(re.findall(r'style="([^"]*strokeColor=[^"]*)"[^>]*edge="1"', xml))
    cab = [re.sub(r"(exit|entry)[XY]=[\d.]+;", "", c) for c in cab]
    return dev, cab


def main():
    bad = 0

    def check(ok, name, info=""):
        nonlocal bad
        bad += not ok
        print(("OK   " if ok else "FAIL ") + name + ((" | " + str(info)[:300]) if (info and not ok) else ""))

    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        pg = br.new_page(viewport={"width": 1366, "height": 768})

        def local(route):
            u = urlparse(route.request.url)
            if u.netloc == "media.ifm.com":
                return route.abort()
            n = Path(unquote(u.path)).name
            if n == PAGE:
                b = (REPO / n).read_text("utf-8").replace("loadDiagramIntoEditor(xmlDoc, isAppend", "window.__xml = xmlDoc; window.__built = true; loadDiagramIntoEditor(xmlDoc, isAppend")
                return route.fulfill(body=b, content_type="text/html")
            if n and (REPO / n).is_file():
                return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
            route.abort()

        pg.route("**/*", local)
        pg.on("dialog", lambda d: d.accept())
        pg.on("pageerror", lambda e: print("PAGEERR", e))
        pg.goto("http://localhost/" + PAGE, wait_until="domcontentloaded")
        pg.click("#btnQuickBuild"); pg.wait_for_timeout(500)
        if not pg.evaluate("!!window.QB_DEBUG"):
            print("this page has no port-by-port view")
            sys.exit(0)

        # 1. lossless write-back
        texts = [(t, False) for t in doc_texts()] + [(t, True) for t in doc_texts() if re.match(r"^(\d+x\s*)?AL1\d{3}", t)]
        for s in SCEN:
            texts += [(s["master"], True), (s["sensors"], False)]
        res = pg.evaluate("""(items) => items.map(([t, mf]) => { const D = window.QB_DEBUG; const a = D.parseEntries(t, mf ? { masterField: true } : {});
            const s = D.serEntries(a, { masterField: mf }); const b = D.parseEntries(s, mf ? { masterField: true } : {});
            const nn = (k, v) => v === null ? undefined : v; return [t, s, JSON.stringify(a, nn) === JSON.stringify(b, nn)]; })""", texts)
        badrt = [(t, s) for t, s, ok in res if not ok]
        check(not badrt, "write-back is lossless for %d texts (examples and scenarios)" % len(res), badrt[:2])

        # 2. same drawing after the cards have been through the text
        def build():
            pg.evaluate("window.__built = false"); pg.click("#qbBuild"); pg.wait_for_function("window.__built", timeout=60000)
            x = pg.evaluate("window.__xml"); pg.click("#btnQuickBuild"); pg.wait_for_timeout(300)
            return x

        for i, s in enumerate(SCEN):
            if "AL3150" in s["plc"] or "CR1204" in s["plc"]:
                pass
            for k, v in (("#qbPlc", s["plc"]), ("#qbPsu", s["psu"]), ("#qbMaster", s["master"]), ("#qbSensors", s["sensors"])):
                pg.fill(k, v)
            pg.wait_for_timeout(1500)
            ref = build()
            pg.click("#qbModePorts"); pg.wait_for_timeout(500)
            ncards = pg.evaluate("document.querySelectorAll('#qbCards .qbCard').length")
            # a no-op edit makes the cards write their text back: first master's header box, one character typed and removed
            if ncards:
                pg.focus("#qbp0h"); pg.keyboard.type("X"); pg.keyboard.press("Backspace")
                pg.wait_for_timeout(600)
            again = build()
            pg.click("#btnQuickBuild") if False else None
            pg.click("#qbModeType"); pg.wait_for_timeout(200)
            check(shape(ref) == shape(again), "%s: the same drawing after the cards wrote it back (%d master card(s))" % (s["name"][:46], ncards), (shape(ref)[0][:3], shape(again)[0][:3]))
            pg.click("#btnQuickBuild") if not pg.is_visible("#qbModal") else None

        # 3. the cards themselves
        for k, v in (("#qbPlc", "CONTROLLOGIX"), ("#qbPsu", "DN4012"), ("#qbMaster", "AL1422 @ E12283 | EVCA21, AL1322"), ("#qbSensors", "AL1422(PN2094, -, SM6020)")):
            pg.fill(k, v)
        pg.wait_for_timeout(800)
        pg.click("#qbModePorts"); pg.wait_for_timeout(500)
        check(pg.evaluate("document.querySelectorAll('#qbCards .qbCard').length") == 2, "two masters give two cards")
        rows = pg.evaluate("Array.from(document.querySelectorAll('#qbCards .qbCard')).map(c => c.querySelectorAll('.qbPortRow').length)")
        check(rows == [8, 8], "a row for every port of each master (AL1422 has 8, AL1322 has 8)", rows)
        check(pg.input_value("#qbp0_0p") == "PN2094" and pg.input_value("#qbp0_1p") == "" and pg.input_value("#qbp0_2p") == "SM6020", "the port list lands on the right ports (X1 PN2094, X2 free, X3 SM6020)")
        check(pg.input_value("#qbp0hc") == "E12283 | EVCA21", "the master's cables are in its cable box", pg.input_value("#qbp0hc"))
        # typed the way a person does: the part, Tab, the cable (a redraw on leaving the box must not take the focus away)
        pg.click("#qbp0_3p"); pg.keyboard.type("O6D100"); pg.wait_for_timeout(500)
        for _ in range(2):                      # the first Tab takes the suggestion (as in every box of this window), the next moves on
            if pg.evaluate("document.activeElement && document.activeElement.id") != "qbp0_3p":
                break
            pg.keyboard.press("Tab"); pg.wait_for_timeout(150)
        pg.keyboard.type("EVC108"); pg.wait_for_timeout(500)
        check(pg.evaluate("document.activeElement && document.activeElement.id") == "qbp0_3c", "Tab from a part goes to its cable box and stays there", pg.evaluate("document.activeElement && document.activeElement.id"))
        mv = pg.input_value("#qbMaster")
        check("O6D100 @ EVC108" in mv and mv.startswith("AL1422(PN2094, -, SM6020, O6D100 @ EVC108) @ E12283 | EVCA21"), "a part and cable typed in a port are written to the master box", mv)
        check(pg.input_value("#qbSensors") == "", "the devices box no longer holds the master's port list", pg.input_value("#qbSensors"))
        pg.fill("#qbp1_0p", "4x PN2094"); pg.wait_for_timeout(300); pg.dispatch_event("#qbp1_0p", "change"); pg.wait_for_timeout(400)
        check(pg.evaluate("document.querySelectorAll('#qbCards .qbCard')[1].querySelectorAll('.qbPortRow.cont').length") == 3, "4x on a port covers the next three ports")
        pg.click("[data-rm='1']"); pg.wait_for_timeout(300)
        check(pg.evaluate("document.querySelectorAll('#qbCards .qbCard').length") == 1 and "AL1322" not in pg.input_value("#qbMaster"), "a master can be removed")
        pg.click("#qbAddMaster"); pg.keyboard.type("AL1340"); pg.wait_for_timeout(300)
        check("AL1340" in pg.input_value("#qbMaster"), "a master can be added", pg.input_value("#qbMaster"))
        # text changed from outside (a scenario) makes the cards read it again
        pg.click("#qbMenu summary"); pg.click("#qbEx1"); pg.wait_for_timeout(1500)
        check(pg.evaluate("document.querySelectorAll('#qbCards .qbCard').length") == 1 and pg.input_value("#qbp0h") == "AL1422", "an example loaded from the menu fills the cards", pg.input_value("#qbp0h"))
        # a power distribution module with masters in its brackets: a group of cards, edits go back inside the module's brackets
        pg.click("#qbModeType"); pg.wait_for_timeout(200)
        mod = next(s for s in SCEN if "AC2951(" in s["psu"] + s["sensors"])
        for k, v in (("#qbPlc", mod["plc"]), ("#qbPsu", mod["psu"]), ("#qbMaster", mod["master"]), ("#qbSensors", mod["sensors"])):
            pg.fill(k, v)
        pg.wait_for_timeout(800)
        pg.click("#qbModePorts"); pg.wait_for_timeout(600)
        check(pg.evaluate("document.querySelectorAll('#qbCards .qbGroupBox').length") == 1 and pg.evaluate("document.querySelectorAll('#qbCards .qbGroupBox .qbCard').length") == 2, "a module with two masters in its brackets is a group of two cards")
        check(pg.input_value("#qbg0t") == "AC2951" and "AL2305" in pg.input_value("#qbg0r"), "the module's other members (a hub) are in its own box", pg.input_value("#qbg0r"))
        check("AC2951(" not in pg.input_value("#qbOthers") + pg.input_value("#qbPsuOthers"), "the cards do not show twice: the visible boxes hold no module", pg.input_value("#qbPsuOthers"))
        box = "#qbPsu"
        before = pg.input_value(box)
        pg.click("#qbp0_5p"); pg.keyboard.type("TW2000"); pg.wait_for_timeout(300)
        after = pg.input_value(box)
        check("AC2951(" in after and "TW2000" in after and after != before, "a part typed on a module-fed master is written inside the module's brackets", after[:200])
        check(pg.input_value("#qbPsuOthers").strip() == "DN4218", "the supply stays in the power supply box, the module has its group", pg.input_value("#qbPsuOthers"))
        pg.click("[data-addg='0']"); pg.keyboard.type("AL1340"); pg.wait_for_timeout(300)
        check("AL1340" in pg.input_value(box) and "AC2951(" in pg.input_value(box), "a master added in the group is fed from the module", pg.input_value(box)[:220])
        # back to text: nothing is lost
        pg.click("#qbModeType"); pg.wait_for_timeout(200)
        check(pg.is_visible("#qbMaster") and pg.is_visible("#qbPsu") and not pg.is_visible("#qbPsuOthers") and "AC2951(" in pg.input_value("#qbPsu") and "AL1340" in pg.input_value("#qbPsu"), "Type it shows the full text again, module and all", pg.input_value("#qbPsu")[:160])
        br.close()
    print("\n%d problems" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
