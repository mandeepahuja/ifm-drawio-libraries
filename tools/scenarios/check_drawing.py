"""Check Drawing: looks for problems on the open page without moving anything.

  - a clean drawing made by Quick Build: no problems (the 9 team scenarios), only a note about cables without a part number
  - a drawing with mistakes made on purpose: each is found, in plain words, and pointing at the device:
    family label (PNxxxx), a label that is no part number, a cable with a loose end, a cable not plugged into a socket, two 24 V cables in one M12
    socket of a supply, a device without a cable, a master without Ethernet / without 24 V, a hub not on a master, a supply whose coding does not fit
  - clicking a finding asks the editor to show that place (viewbox around the device)
  - nothing on the drawing is changed
The page runs without the editor (a check reads the drawing it is given), so no internet is needed apart from the Excel library.
usage: python check_drawing.py [page.html]      default quote-editor.html
exit 1 when a case does not give what it should.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
SHAPES = json.load(open(REPO / "tools" / "layout-preview" / "shapes.json", encoding="utf-8"))
COL = {"eth": "#5FB98E", "pwr": "#FF0000", "io": "#2E2E2E", "sio": "#1F6FD1"}
bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (("   " + str(info)[:300]) if info and not ok else ""))


def dev(i, label, shape, x, y):
    s = SHAPES[shape]
    pts = "points=[" + ",".join("[%.3f,%.3f,0]" % tuple(p) for p in s["points"]) + "];"
    return '<mxCell id="%s" value="%s" style="shape=image;image=data:image/png,iVBORw0KGgo=;%s" vertex="1" parent="1"><mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry"/></mxCell>' % (i, label, pts, x, y, s["w"], s["h"])


def cab(i, kind, s, t, sp=None, tp=None):
    st = "strokeColor=%s;" % COL[kind]
    if sp:
        st += "exitX=%.3f;exitY=%.3f;" % sp
    if tp:
        st += "entryX=%.3f;entryY=%.3f;" % tp
    return '<mxCell id="%s" value="" style="%s" edge="1" parent="1"%s%s><mxGeometry relative="1" as="geometry"/></mxCell>' % (i, st, ' source="%s"' % s if s else "", ' target="%s"' % t if t else "")


def page(cells):
    return '<mxfile><diagram id="d" name="Page-1"><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>%s</root></mxGraphModel></diagram></mxfile>' % "".join(cells)


P = lambda shape, i: tuple(SHAPES[shape]["points"][i])
# mistakes on purpose
BAD = page([
    dev("plc", "CONTROLLOGIX", "CONTROLLOGIX", 40, 120),
    dev("psu", "DN4218", "DN4218", 40, 400),
    dev("m1", "AL1422", "AL1422", 400, 200),      # L-coded 24 V input on an A-coded supply; no Ethernet
    dev("m2", "AL1322", "AL1322", 700, 200),      # no 24 V
    dev("s1", "PNxxxx", "PN2094", 300, 600),       # family label
    dev("s2", "ZZ9999", "PN2094", 380, 600),       # no part number
    dev("s3", "O6D100", "O6D100", 900, 600),       # no cable
    dev("h1", "AL2301", "AL2301", 1100, 300),      # hub not on a master
    dev("s4", "IF6123", "IF6123", 1100, 650),
    cab("c1", "pwr", "psu", "m1", P("DN4218", 2), P("AL1422", 2)),
    cab("c2", "pwr", "psu", "m2", P("DN4218", 2), None),           # same supply socket, and not in a socket of m2
    cab("c3", "eth", "plc", "m2", None, P("AL1322", 0)),
    cab("c4", "io", "m1", "s1", P("AL1422", 4), P("PN2094", 0)),
    cab("c5", "io", "m1", "s2", P("AL1422", 5), P("PN2094", 0)),
    cab("c6", "sio", "h1", "s4", P("AL2301", 1), P("IF6123", 0)),
    cab("c7", "io", "m2", None, P("AL1322", 4), None),             # loose end
])

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge")
    pg = br.new_page(viewport={"width": 1400, "height": 1000})

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == "media.ifm.com":
            return route.abort()
        if n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("loadDiagramIntoEditor(xmlDoc, isAppend", "window.__xml = xmlDoc; window.__built = true; loadDiagramIntoEditor(xmlDoc, isAppend")
            b = b.replace("  function showRegion(b) {", "  window.__check = function (x) { return Promise.all([fetchCatalogIndex(), fetchPartsIndex(), fetchCablesIndex()]).then(function () { checkDrawing(x); }); };\n  function showRegion(b) {", 1)
            b = b.replace("  function post(msg) {", "  function post(msg) { (window.__posts = window.__posts || []).push(msg);", 1)
            return route.fulfill(body=b, content_type="text/html")
        if n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        if u.netloc == "cdn.jsdelivr.net":
            return route.continue_()
        route.abort()

    pg.route("**/*", local)
    pg.on("dialog", lambda d: d.accept())
    pg.goto("http://localhost/" + PAGE)
    pg.wait_for_timeout(800)

    pg.evaluate("(x) => window.__check(x)", BAD)
    pg.wait_for_timeout(2500)
    pg.click("#btnNotif")
    items = pg.evaluate("Array.from(document.querySelectorAll('#notifPanel .nItem:first-child li')).map(l => l.innerText)")
    title = pg.evaluate("document.querySelector('#notifPanel .nItem:first-child').children[1].innerText")
    txt = "\n".join(items)
    check("a drawing with mistakes: the title counts them", re.match(r"Check Drawing: \d+ things to look at", title), title)
    for name, pat in [("family label", r"PNxxxx is a family label"), ("no part number", r"ZZ9999 is not an ifm part number"),
                      ("loose cable end", r"A cable has a loose end \(only AL1322"), ("not in a socket", r"A cable to AL1322 is not plugged into one of its sockets"),
                      ("two 24 V cables in one M12 socket", r"Two cables are plugged into the same socket of DN4218"), ("no cable", r"O6D100 is not connected"),
                      ("master without Ethernet", r"AL1422 has no Ethernet cable"), ("hub not on a master", r"AL2301 is not connected to an IO-Link master"),
                      ("coding (Auto-Wire rules)", r"AL1422 has an L-coded 24 V input, but DN4218 has A-coded outputs")]:
        check("finds: " + name, re.search(pat, txt), txt[:600])
    check("no false alarm: AL1322 has its 24 V cable (into the wrong spot, reported as such)", "AL1322 has no 24 V cable" not in txt)
    check("no Auto-Wire decisions in the list (... instead)", " instead" not in txt, [x for x in items if " instead" in x])
    links = pg.evaluate("document.querySelectorAll('#notifPanel .nItem:first-child li.tLink').length")
    check("the findings point at devices", links >= 8, links)
    pg.evaluate("window.__posts = []")
    pg.click("#notifPanel .nItem:first-child li.tLink >> text=O6D100 is not connected")
    vb = [m for m in pg.evaluate("window.__posts") if m.get("action") == "viewbox"]
    check("clicking a finding shows that device (viewbox round O6D100)", len(vb) == 1 and vb[0]["viewbox"]["x"] <= 900 <= vb[0]["viewbox"]["x"] + vb[0]["viewbox"]["width"] and vb[0]["viewbox"]["y"] <= 600, vb)
    check("nothing on the drawing is changed (no load or merge)", not [m for m in pg.evaluate("window.__posts") if m.get("action") in ("load", "merge")])
    pg.click("#notifClear"); pg.click("#notifClose")

    # clean drawings: the team scenarios
    sc = json.load(open(REPO / "scenarios.json", encoding="utf-8"))
    sc = sc if isinstance(sc, list) else sc["scenarios"]
    clean = []
    for i, s in enumerate(sc):
        pg.click("#btnQuickBuild")
        pg.fill("#qbPlc", s["plc"]); pg.fill("#qbPsu", s["psu"]); pg.fill("#qbMaster", s["master"]); pg.fill("#qbSensors", s["sensors"])
        pg.wait_for_selector("#qbPreview table"); pg.wait_for_timeout(1000)
        pg.evaluate("window.__built = false"); pg.click("#qbBuild"); pg.wait_for_function("window.__built", timeout=60000)
        pg.evaluate("document.getElementById('toast').style.display = 'none'")
        pg.evaluate("window.__check(window.__xml)")
        pg.wait_for_timeout(2000)
        t = pg.inner_text("#toast")
        if not t.startswith("Check Drawing: no problems found"):
            clean.append("%d: %s" % (i, t[:200].replace("\n", " | ")))
    check("clean drawings: no problems on any of the %d team scenarios" % len(sc), not clean, clean)

    # regression: Check Drawing must recognize cables wrapped in <UserObject label="..." tooltip="...">
    WRAPPED = page([
        dev("plc", "CONTROLLOGIX", "CONTROLLOGIX", 40, 120),
        dev("psu", "DN4237", "DN4237", 40, 320),
        dev("m1", "AL1422", "AL1422", 340, 160),
        dev("s1", "PN2094", "PN2094", 580, 260),
        '<UserObject id="e1" label="EVC930" tooltip="test"><mxCell style="strokeColor=#5FB98E;entryX=%.3f;entryY=%.3f;" edge="1" parent="1" source="plc" target="m1"><mxGeometry relative="1" as="geometry"/></mxCell></UserObject>' % P("AL1422", 0),
        '<UserObject id="e2" label="EVCA42" tooltip="test"><mxCell style="strokeColor=#FF0000;exitX=%.3f;exitY=%.3f;entryX=%.3f;entryY=%.3f;" edge="1" parent="1" source="psu" target="m1"><mxGeometry relative="1" as="geometry"/></mxCell></UserObject>' % (P("DN4237", 2) + P("AL1422", 2)),
        '<UserObject id="e3" label="EVC013" tooltip="test"><mxCell style="strokeColor=#2E2E2E;exitX=%.3f;exitY=%.3f;entryX=%.3f;entryY=%.3f;" edge="1" parent="1" source="m1" target="s1"><mxGeometry relative="1" as="geometry"/></mxCell></UserObject>' % (P("AL1422", 5) + P("PN2094", 0)),
    ])
    pg.evaluate("document.getElementById('toast').style.display = 'none'")
    pg.evaluate("(x) => window.__check(x)", WRAPPED)
    pg.wait_for_timeout(2000)
    wt = pg.inner_text("#toast")
    check("UserObject-wrapped labelled cables are recognized (not flagged unlabelled)", "no part number" not in wt and "no problems found" in wt, wt[:300])

    # regression: A-coded E70450 plugged directly into L-coded DN4237 (even when CR1204 has no port table)
    E70450_BAD = page([
        dev("psu", "DN4237", "DN4237", 40, 200),
        dev("cr", "CR1204", "AE2400", 300, 200),
        '<UserObject id="ep1" label="E70450" tooltip="test"><mxCell style="strokeColor=#FF0000;exitX=%.3f;exitY=%.3f;entryX=%.3f;entryY=%.3f;" edge="1" parent="1" source="psu" target="cr"><mxGeometry relative="1" as="geometry"/></mxCell></UserObject>' % (P("DN4237", 2) + P("AE2400", 0)),
    ])
    pg.evaluate("document.getElementById('toast').style.display = 'none'")
    pg.evaluate("(x) => window.__check(x)", E70450_BAD)
    pg.wait_for_timeout(2000)
    et = pg.inner_text("#toast")
    check("finds: A-coded E70450 plugged into L-coded DN4237", "E70450 has A-coded connectors" in et and "DN4237 are L-coded" in et, et[:400])
    br.close()

print("\n%d problems" % bad)
sys.exit(1 if bad else 0)
