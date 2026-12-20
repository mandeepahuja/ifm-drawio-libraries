"""Power distribution modules (AC2950, AC2951, AC5050, AC5051: A-coded; EBF017, EBC171: L-coded) in Quick Build and Auto-Wire.

  - automatic: the supply feeds the module, the module feeds the devices that need 24 V (one per output)
  - listed: devices written in brackets after the module are the ones it feeds: DN4218, AC2951(AL1322(PN2094), AL2305(PN2094))
  - Auto-Wire gives the same wiring back, and a cable drawn by hand between the module and a device assigns that device to it
  - coding is checked on both sides (supply into the module, module into each device) and too many devices for the outputs is said
usage: python check_power_modules.py [page.html]      default quote-editor.html
exit 1 when a case does not give what it should.
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (("   " + str(info)[:260]) if info and not ok else ""))


def parts(xml):
    return {m.group(1): m.group(2) for m in re.finditer(r'<mxCell id="([^"]+)" value="([^"]*)"[^>]*vertex="1"', xml)}


def feeds(xml):
    """{source label: sorted [target labels]} of the 24 V (red) cables of a drawing"""
    lab = parts(xml)
    out = {}
    for m in re.finditer(r"<mxCell [^>]*>", xml):
        c = m.group(0)
        if "strokeColor=#FF0000" not in c or 'edge="1"' not in c:
            continue
        s, t = re.search(r'source="([^"]+)"', c), re.search(r'target="([^"]+)"', c)
        if s and t:
            out.setdefault(lab.get(s.group(1), s.group(1)), []).append(lab.get(t.group(1), t.group(1)))
    return {k: sorted(v) for k, v in out.items()}


def build(pg, plc, psu, master, sensors):
    if not pg.is_visible("#qbPlc"):
        pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", plc); pg.fill("#qbPsu", psu); pg.fill("#qbMaster", master); pg.fill("#qbSensors", sensors)
    pg.wait_for_selector("#qbPreview table"); pg.wait_for_timeout(1300)
    rows = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbTable tr')).slice(1).map(r => r.cells[1].innerText.replace(/\\s+/g,' '))")
    warns = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbWarn')).map(w => w.innerText.trim())")
    pg.evaluate("window.__built = false"); pg.click("#qbBuild"); pg.wait_for_function("window.__built", timeout=60000)
    return pg.evaluate("window.__xml"), rows, warns


def preview(pg, plc, psu, master, sensors):
    if not pg.is_visible("#qbPlc"):
        pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", plc); pg.fill("#qbPsu", psu); pg.fill("#qbMaster", master); pg.fill("#qbSensors", sensors)
    pg.wait_for_selector("#qbPreview table"); pg.wait_for_timeout(1300)
    return pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbWarn')).map(w => w.innerText.trim())")


def autowire(pg, xml):
    pg.evaluate("window.__loaded = null"); pg.evaluate("x => previewAW(x)", xml); pg.wait_for_function("window.__loaded", timeout=30000)
    return pg.evaluate("window.__loaded")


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

    # automatic fill
    x1, rows, warns = build(pg, "CONTROLLOGIX", "DN4218, AC2951", "AL1322", "AL2305(PN2094, SM6020), O6D100")
    f = feeds(x1)
    check("AC2951 automatic: the supply feeds the module", f.get("DN4218") == ["AC2951"], f)
    check("AC2951 automatic: the module feeds the master and the hub AUX", f.get("AC2951") == ["AL1322", "AL2305"], f)
    check("AC2951 automatic: no coding warning", not any("coded" in w for w in warns), warns)
    # devices listed in brackets
    x2, rows, warns = build(pg, "CONTROLLOGIX", "DN4218, AC2951(AL1322(PN2094, SM6020), AL2305(PN2094))", "", "")
    f = feeds(x2)
    check("AC2951 listed: the module feeds the listed devices", f.get("AC2951") == ["AL1322", "AL2305"] and f.get("DN4218") == ["AC2951"], f)
    check("AC2951 listed: the preview says where the 24 V comes from", any("(24 V from AC2951)" in r for r in rows), rows)
    # L-coded: EBF017
    x3, rows, warns = build(pg, "CONTROLLOGIX", "DN4237, EBF017", "2x AL1422", "AL2605(PN2094), SM6020, O6D100")
    f = feeds(x3)
    check("EBF017: the L-coded supply feeds it, it feeds the master and the hub", f.get("DN4237") == ["EBF017"] and "AL1422" in f.get("EBF017", []) and "AL2605" in f.get("EBF017", []), f)
    check("EBF017: no coding warning", not any("coded" in w for w in warns), warns)
    # coding on both sides, too many devices
    w = preview(pg, "CONTROLLOGIX", "DN4237, AC2951", "AL1422", "PN2094")
    check("AC2951 on an L-coded supply and master: both sides are warned",
          any("DN4237 has L-coded outputs, but the power input of AC2951 is A-coded" in t for t in w) and any("AC2951 has A-coded outputs, but the 24 V input of AL1422 is L-coded" in t for t in w), w)
    w = preview(pg, "CONTROLLOGIX", "DN4218, AC2950(AL1322, AL1322, AL1322, AL1322, AL1322)", "", "")
    check("AC2950: five devices on four outputs are warned", any("AC2950 has 4 outputs, but 5 devices are listed under it" in t for t in w), w)

    # Banner L-to-A splitters (third-party library): an L-coded supply, A-coded drops, the L-coded device on the pass-through
    x5, rows5, warns = build(pg, "CONTROLLOGIX", "DN4237, 818182(AL1322(PN2094), AL1322, AL2605(PN2094))", "", "")
    f = feeds(x5)
    check("818182: DN4237 feeds it, it feeds both masters and the hub AUX", f.get("DN4237") == ["818182"] and f.get("818182") == ["AL1322", "AL1322", "AL2605"], f)
    check("818182: no coding warning", not any("coded" in w for w in warns), warns)
    check("818182: drawn with its library picture", bool(re.search(r'value="818182" style="[^"]*image=data:image/png', x5)))
    match = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbTable tr')).filter(r => r.cells[1] && r.cells[1].innerText.trim() === '818182').map(r => r.cells[3].innerText)")
    check("818182: the preview matches it to the Banner library entry", any("Banner R95" in m for m in match), match)
    x6, rows, warns = build(pg, "CONTROLLOGIX", "DN4237, 818405(AL1322, AL1422)", "", "PN2094")
    f = feeds(x6)
    check("818405: feeds the A-coded and the L-coded master, no coding warning", f.get("818405") == ["AL1322", "AL1422"] and not any("coded" in w for w in warns), (f, warns))

    # Auto-Wire gives the same wiring back
    for name, x in (("automatic", x1), ("listed", x2), ("EBF017", x3), ("818182", x5), ("818405", x6)):
        out = autowire(pg, x)
        check("Auto-Wire keeps the 24 V wiring (%s)" % name, feeds(out) == feeds(x), (feeds(x), feeds(out)))

    # a cable drawn by hand between the module and one of two masters: only that master is fed from the module
    x4, rows, warns = build(pg, "CONTROLLOGIX", "DN4218, AC2951", "2x AL1322", "PN2094")
    lab = parts(x4)
    ids = {l: [i for i, v in lab.items() if v == l] for l in set(lab.values())}
    ac, m1, m2 = ids["AC2951"][0], ids["AL1322"][0], ids["AL1322"][1]
    # drop the tool's own cables, draw one by hand from the module to the second master
    x4 = re.sub(r'<mxCell id="[^"]*"[^>]*edge="1"[^>]*>.*?</mxCell>', lambda m: m.group(0) if 'id="lg' in m.group(0) else "", x4, flags=re.S)
    hand = '<mxCell id="hand1" value="" style="endArrow=none;strokeColor=#FF0000;strokeWidth=4;" edge="1" parent="1" source="%s" target="%s"><mxGeometry relative="1" as="geometry"/></mxCell>' % (ac, m2)
    x4 = x4.replace("</root>", hand + "</root>")
    out = autowire(pg, x4)
    lab = parts(out)
    to = {}
    for mm in re.finditer(r"<mxCell [^>]*>", out):
        c = mm.group(0)
        if "strokeColor=#FF0000" in c and 'edge="1"' in c and "source=" in c:
            s, t = re.search(r'source="([^"]+)"', c).group(1), re.search(r'target="([^"]+)"', c).group(1)
            to.setdefault(s, []).append(t)
    check("Auto-Wire: a cable drawn to a master assigns it to the module", to.get(ac) == [m2], to)
    check("Auto-Wire: the other master is fed straight from the supply", any(m1 in v for k, v in to.items() if lab.get(k) == "DN4218"), to)
    br.close()

print("\n%d problems" % bad)
sys.exit(1 if bad else 0)
