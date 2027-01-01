"""Wire in Place against the real draw.io editor (embed.diagrams.net is loaded; needs internet).

Purpose: a hand-made page (two masters stacked in a column, sensors on both sides and below, a hub with its standard sensors under it) is wired with
  Wire in Place, and the result is checked:
  - no device moves, and no picture is turned round
  - the controller feeds the masters (Ethernet), the supply powers both masters, every sensor is wired
  - each sensor goes on the master it is drawn beside, and on the side of the master it sits on (no cable sent round the master)
  - the standard sensors drawn under the hub go on the hub
  - a sensor remembered on master A (a tag from an earlier build) but now drawn next to master B is wired to B
  - a cable the engineer drew by hand into port X7 stays on X7
  - the message says nothing was moved; Auto-Wire on the same page still rearranges it (the two buttons differ)
Tested: python check_wire_in_place.py [page.html]   (default quote-editor.html; run on quote-editor-beta.html while the feature is in beta)
On: Windows, Microsoft Edge through Playwright, a visible window (embed.diagrams.net answers a hidden browser with 403).
Tests: this file is the test; exit 1 when a case does not give what it should.
Source: the snap points are the library's (tools/layout-preview/shapes.json); the pictures are blank PNGs.
Limits: the cable routes are not judged here (tools/layout-preview/keep_report.js measures them); only which ports are used.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
bad = 0
HOST = "mandeepahuja.github.io"


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (("   " + str(info)[:400]) if info and not ok else ""))


def dev(i, label, x, y, w, h, pts, extra=""):
    p = ("points=[" + ",".join("[%.3f,%.3f,0]" % q for q in pts) + "];") if pts else ""
    return ('<mxCell id="%s" value="%s" style="shape=image;html=1;aspect=fixed;image=data:image/png,iVBORw0KGgo=;%s%s" vertex="1" parent="1">'
            '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry"/></mxCell>') % (i, label, p, extra, x, y, w, h)


AL1422 = [(0.255, 0.188), (0.745, 0.188), (0.255, 0.342), (0.745, 0.342), (0.255, 0.48), (0.745, 0.48), (0.255, 0.612), (0.745, 0.612), (0.255, 0.742), (0.745, 0.742), (0.255, 0.874), (0.745, 0.874)]
AL2301 = [(0.255, 0.192), (0.255, 0.48), (0.745, 0.48), (0.255, 0.612), (0.745, 0.612), (0.255, 0.742), (0.745, 0.742), (0.255, 0.874), (0.745, 0.874)]
DN4218 = [(0.235, 0.98), (0.515, 0.98), (0.655, 0.98), (0.79, 0.98)]
PN, SM, O6, TS = [(0.48, 0.48)], [(0.5, 0.04)], [(0.55, 0.98)], [(0.373, 0.015)]
DEVS = [
    ("plc", "CONTROLLOGIX", 60, 60, 120, 79, [], ""),
    ("psu", "DN4218", 60, 300, 93, 110, DN4218, ""),
    ("mA", "AL1422", 420, 80, 70, 240, AL1422, ""),
    ("mB", "AL1422", 420, 560, 70, 240, AL1422, ""),
    ("a1", "PN2094", 600, 120, 37, 100, PN, ""),            # right of master A
    ("a2", "SM6020", 590, 300, 100, 44, SM, ""),             # right of master A, lower
    ("a3", "O6D100", 290, 380, 50, 100, O6, ""),             # below left of master A
    ("b1", "PN2094", 600, 600, 37, 100, PN, ""),             # right of master B: cabled by hand into X7 (a west port)
    ("b2", "PN2094", 280, 860, 37, 100, PN, ""),             # below left of master B
    ("b3", "PN2094", 290, 620, 37, 100, PN, "qbmaster=mA;"),  # remembered on master A, drawn beside master B
    ("hub", "AL2301", 860, 520, 70, 240, AL2301, ""),
    ("t1", "TSM201", 780, 860, 90, 100, TS, ""),
    ("t2", "TSM201", 930, 860, 90, 100, TS, ""),
]
HAND = ('<mxCell id="hand1" style="edgeStyle=orthogonalEdgeStyle;html=1;endArrow=none;entryX=0.255;entryY=0.874;entryDx=0;entryDy=0;" edge="1" parent="1" source="b1" target="mB">'
        '<mxGeometry relative="1" as="geometry"/></mxCell>')
FILE = ('<mxfile host="app.diagrams.net"><diagram id="pg1" name="Page-1"><mxGraphModel dx="800" dy="600" grid="1" gridSize="10" page="1" pageWidth="1280" pageHeight="1100">'
        '<root><mxCell id="0"/><mxCell id="1" parent="0"/>%s%s</root></mxGraphModel></diagram></mxfile>') % ("".join(dev(*d) for d in DEVS), HAND)


def page_cells(xml):
    root = ET.fromstring(xml).find(".//root")
    verts, edges = {}, []
    for c in root.iter("mxCell"):
        g = c.find("mxGeometry")
        if c.get("vertex") == "1" and g is not None:
            verts[c.get("id")] = (float(g.get("x", 0)), float(g.get("y", 0)), c.get("style") or "")
        if c.get("edge") == "1" and c.get("source") and c.get("target"):
            edges.append((c.get("source"), c.get("target"), c.get("style") or ""))
    return verts, edges


def ends(style):
    f = lambda k: float((re.search(k + r"=([\d.]+)", style) or [0, "nan"])[1])
    return (f("exitX"), f("exitY")), (f("entryX"), f("entryY"))


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=False)
    pg = br.new_page(viewport={"width": 1500, "height": 950})

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("  function hideToast()", "  window.__post = function (m) { post(m); };\n"
                          "  window.__load = function (x) { loadDiagramIntoEditor(x, 'test'); };\n  function hideToast()", 1)
            b = b.replace("if (evt.origin !== editorOrigin) return;", "if (evt.origin !== editorOrigin) return; "
                          "try { var __m = JSON.parse(evt.data); if (__m.event === 'load') window.__loads = (window.__loads || 0) + 1; "
                          "if (window.__probe && __m.event === 'export') { window.__exp = { page: __m.currentPage, xml: __m.xml }; return; } } catch (e) {}", 1)
            return route.fulfill(body=b, content_type="text/html")
        if u.netloc == HOST and n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        if u.netloc == "localhost":
            return route.abort()
        route.continue_()

    pg.route("**/*", local)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("dialog", lambda d: d.accept())
    pg.goto("https://" + HOST + "/ifm-drawio-libraries/" + PAGE)
    pg.wait_for_function("window.__loads >= 1", timeout=90000)

    def export():
        pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
        pg.wait_for_function("window.__exp", timeout=30000)
        x = pg.evaluate("window.__exp.xml")
        pg.evaluate("window.__probe = false")
        return x

    def press(button):
        loads = pg.evaluate("window.__loads")
        if button == "#btnWireInPlace" and pg.locator(button).count() == 0:
            pg.evaluate("window.ifmWireInPlace()")
        else:
            pg.click(button)
        try:
            pg.wait_for_function("window.__loads > %d" % loads, timeout=60000)
        except Exception:
            print("no result; message:", pg.inner_text("#toast") if pg.is_visible("#toast") else "(none)", "| page errors:", errs)
            raise
        pg.wait_for_timeout(2500)

    pg.evaluate("window.__load(%r)" % FILE)
    pg.wait_for_function("window.__loads >= 2", timeout=60000)
    pg.wait_for_timeout(1500)
    before, _ = page_cells(export())
    press("#btnWireInPlace")
    msg = pg.inner_text("#toast") if pg.is_visible("#toast") else ""
    if len(sys.argv) > 2:
        # a second argument: a picture of the wired page is saved there (to look at the cables)
        pg.evaluate("window.__post({ action: 'viewbox', viewbox: { x: 0, y: 0, width: 1100, height: 1000, border: 10 } })")
        pg.wait_for_timeout(1500)
        pg.screenshot(path=sys.argv[2])
    after, edges = page_cells(export())

    moved = [i for i in before if i in after and (abs(before[i][0] - after[i][0]) > 0.01 or abs(before[i][1] - after[i][1]) > 0.01)]
    check("no device moved", not moved and all(d[0] in after for d in DEVS), moved)
    def flips(st):
        return ("flipH=1" in st, "flipV=1" in st)
    turned = [i for i in before if i in after and flips(after[i][2]) != flips(before[i][2])]
    check("no picture turned round", not turned, turned)
    check("the message says nothing was moved", "no device was moved" in msg, msg)

    def link(a, b):
        return [e for e in edges if {e[0], e[1]} == {a, b}]
    col = lambda e: (re.search(r"strokeColor=(#[0-9A-Fa-f]{6})", e[2]) or [0, ""])[1].upper()
    check("Ethernet: controller to the first master, chained to the second", link("plc", "mA") and link("mA", "mB"), [(e[0], e[1]) for e in edges if col(e) == "#5FB98E"])
    check("24 V: both masters powered", any(col(e) == "#FF0000" for e in link("psu", "mA")) and (any(col(e) == "#FF0000" for e in link("psu", "mB")) or any(col(e) == "#FF0000" for e in link("mA", "mB"))),
          [(e[0], e[1]) for e in edges if col(e) == "#FF0000"])
    for s, m in (("a1", "mA"), ("a2", "mA"), ("a3", "mA"), ("b1", "mB"), ("b2", "mB")):
        check("%s is wired to the master it is drawn beside (%s)" % (s, m), link(s, m), [(e[0], e[1]) for e in edges if s in e[:2]])
    check("the sensor remembered on master A but drawn beside B is wired to B", link("b3", "mB") and not link("b3", "mA"), [(e[0], e[1]) for e in edges if "b3" in e[:2]])
    check("the standard sensors drawn under the hub go on the hub", link("t1", "hub") and link("t2", "hub"), [(e[0], e[1]) for e in edges if e[0] in ("t1", "t2") or e[1] in ("t1", "t2")])
    check("the hub is on a master", link("hub", "mA") or link("hub", "mB"))
    # the port each sensor cable leaves the master from: the side has to face the sensor (x 0.255 = west, 0.745 = east)
    side = {}
    for s in ("a1", "a2", "a3", "b2", "b3"):
        e = [e for e in edges if s in e[:2] and e[0] in ("mA", "mB") or s in e[:2] and e[1] in ("mA", "mB")]
        if e:
            ex, en = ends(e[0][2])
            side[s] = ex[0] if e[0][0] in ("mA", "mB") else en[0]
    check("sensors right of a master use its east ports", side.get("a1") == 0.745 and side.get("a2") == 0.745, side)
    check("sensors left of a master use its west ports", side.get("a3") == 0.255 and side.get("b2") == 0.255 and side.get("b3") == 0.255, side)
    hb = [e for e in edges if "b1" in e[:2] and "mB" in e[:2]]
    port = None
    if hb:
        ex, en = ends(hb[0][2])
        port = ex if hb[0][0] == "mB" else en
    check("the cable drawn by hand into X7 stays on X7", port == (0.255, 0.874), port)
    check("no page errors", not errs, errs)

    # Auto-Wire on the same page rearranges it
    press("#btnAutoWire")
    again, _ = page_cells(export())
    check("Auto-Wire (the other button) still rearranges the page", any(abs(again[i][0] - after[i][0]) > 1 or abs(again[i][1] - after[i][1]) > 1 for i in after if i in again))
    br.close()

print("\n%d problems" % bad)
sys.exit(1 if bad else 0)
