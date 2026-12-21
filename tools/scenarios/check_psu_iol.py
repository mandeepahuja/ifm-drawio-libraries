"""The IO-Link port (Com socket) of the DN4217 / DN4218 / DN4237 supplies, wired to an IO-Link master: opt-in, in Quick Build and Auto-Wire.

  - Quick Build, Options off: no IO-Link cable from the supply
  - Options on: one IO-Link cable from the supply's Com socket to X1 of the master, the supply tagged qbiol=1, the capacity chip counts the port
  - Auto-Wire on that drawing keeps it, on the same port
  - Auto-Wire: an IO-Link cable drawn by hand from the supply's Com socket to X3 wires it to X3; a 24 V cable drawn by hand to the master's power input
    is not read as one
usage: python check_psu_iol.py [page.html]      default quote-editor.html
exit 1 when a case does not give what it should.
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
IO = "#2E2E2E"
bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (("   " + str(info)[:260]) if info and not ok else ""))


def cells(xml):
    lab = {m.group(1): m.group(2) for m in re.finditer(r'<mxCell id="([^"]+)" value="([^"]*)"[^>]*vertex="1"', xml)}
    edges = []
    for m in re.finditer(r"<mxCell [^>]*edge=\"1\"[^>]*>", xml):
        c = m.group(0)
        s, t = re.search(r'source="([^"]+)"', c), re.search(r'target="([^"]+)"', c)
        if not (s and t):
            continue
        en = re.search(r"entryX=([\d.]+);entryY=([\d.]+)", c)
        ex = re.search(r"exitX=([\d.]+);exitY=([\d.]+)", c)
        edges.append({"s": s.group(1), "t": t.group(1), "io": "strokeColor=" + IO in c, "pwr": "strokeColor=#FF0000" in c,
                      "en": tuple(map(float, en.groups())) if en else None, "ex": tuple(map(float, ex.groups())) if ex else None})
    return lab, edges


def psu_io(xml):
    lab, edges = cells(xml)
    return [e for e in edges if e["io"] and lab.get(e["s"], "").startswith("DN42") and lab.get(e["t"], "").startswith("AL14")]


def build(pg, iol, sensors="PN2094, SM6020, O6D100"):
    if not pg.is_visible("#qbPlc"):
        pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX"); pg.fill("#qbPsu", "DN4218"); pg.fill("#qbMaster", "AL1422"); pg.fill("#qbSensors", sensors)
    if pg.is_checked("#qbPsuIol") != iol:
        pg.click("#qbOpts summary"); pg.click("#qbPsuIol"); pg.click("#qbOpts summary")
    pg.wait_for_selector("#qbPreview table"); pg.wait_for_timeout(1300)
    chips = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbCap')).map(c => c.innerText.trim())")
    pg.evaluate("window.__built = false"); pg.click("#qbBuild"); pg.wait_for_function("window.__built", timeout=60000)
    return pg.evaluate("window.__xml"), chips


def autowire(pg, xml):
    pg.evaluate("window.__loaded = null"); pg.evaluate("x => previewAW(x)", xml); pg.wait_for_function("window.__loaded", timeout=30000)
    return pg.evaluate("window.__loaded")


def strip_tool_edges(xml):
    return re.sub(r'<mxCell id="[^"]*"[^>]*edge="1"[^>]*>.*?</mxCell>', lambda m: m.group(0) if 'id="lg' in m.group(0) else "", xml, flags=re.S)


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge")
    pg = br.new_page(viewport={"width": 1400, "height": 1000})

    def local(route):
        u = urlparse(route.request.url)
        if u.netloc == "media.ifm.com":
            return route.abort()
        n = Path(unquote(u.path)).name
        if n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("loadDiagramIntoEditor(xmlDoc, isAppend", "window.__xml = xmlDoc; window.__built = true; loadDiagramIntoEditor(xmlDoc, isAppend")
            b = b.replace("function autoWireDiagramXml(", "window.previewAW = function (x) { Promise.all([fetchCatalogIndex(), fetchCablesIndex()]).then(function () { autoWireDiagramXml(x); }); }; function autoWireDiagramXml(", 1)
            b = b.replace("function loadDiagramIntoEditor(xml, title) {", "function loadDiagramIntoEditor(xml, title) { window.__loaded = xml;")
            return route.fulfill(body=b, content_type="text/html")
        if n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        route.abort()

    pg.route("**/*", local)
    pg.on("dialog", lambda d: d.accept())
    pg.goto("http://localhost/" + PAGE)
    pg.click("#btnQuickBuild")

    x0, chips0 = build(pg, False)
    check("Options off: no IO-Link cable from the supply", not psu_io(x0), psu_io(x0))
    x1, chips1 = build(pg, True)
    io = psu_io(x1)
    check("Options on: one IO-Link cable from the DN4218 Com socket", len(io) == 1 and io[0]["ex"] == (0.515, 0.98), io)
    check("Options on: it goes to X1 of the AL1422", len(io) == 1 and io[0]["en"] is not None and abs(io[0]["en"][1] - 0.48) < 0.02 and io[0]["en"][0] < 0.5, io)
    check("Options on: the supply is tagged for Auto-Wire", bool(re.search(r'value="DN4218" style="[^"]*qbiol=1', x1)))
    check("Options on: the capacity chip counts the port", any("4/8" in c for c in chips1) and any("3/8" in c for c in chips0), (chips0, chips1))
    out = autowire(pg, x1)
    io2 = psu_io(out)
    check("Auto-Wire keeps the supply's IO-Link cable on X1", len(io2) == 1 and io2[0]["en"] == io[0]["en"], io2)

    # by hand: Quick Build without the option, the tool's cables removed, one IO-Link cable drawn from the Com socket to X3 (and the 24 V cable drawn too)
    lab, _ = cells(x0)
    psu = [i for i, v in lab.items() if v == "DN4218"][0]
    m = [i for i, v in lab.items() if v == "AL1422"][0]
    hand = strip_tool_edges(x0)
    e1 = ('<mxCell id="hand1" value="" style="endArrow=none;strokeColor=#2E2E2E;strokeWidth=4;exitX=0.515;exitY=0.98;exitDx=0;exitDy=0;entryX=0.255;entryY=0.612;entryDx=0;entryDy=0;" '
          'edge="1" parent="1" source="%s" target="%s"><mxGeometry relative="1" as="geometry"/></mxCell>') % (psu, m)
    e2 = ('<mxCell id="hand2" value="" style="endArrow=none;strokeColor=#FF0000;strokeWidth=4;exitX=0.79;exitY=0.98;exitDx=0;exitDy=0;entryX=0.255;entryY=0.342;entryDx=0;entryDy=0;" '
          'edge="1" parent="1" source="%s" target="%s"><mxGeometry relative="1" as="geometry"/></mxCell>') % (psu, m)
    out = autowire(pg, hand.replace("</root>", e1 + "</root>"))
    io3 = psu_io(out)
    check("Auto-Wire: an IO-Link cable drawn by hand to X3 is wired to X3", len(io3) == 1 and io3[0]["en"] is not None and abs(io3[0]["en"][1] - 0.612) < 0.02 and io3[0]["en"][0] < 0.5, io3)
    out = autowire(pg, hand.replace("</root>", e2 + "</root>"))
    check("Auto-Wire: a 24 V cable drawn by hand is not read as the IO-Link cable", not psu_io(out), psu_io(out))
    br.close()

print("\n%d problems" % bad)
sys.exit(1 if bad else 0)
