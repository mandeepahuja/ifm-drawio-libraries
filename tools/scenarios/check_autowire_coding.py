"""Auto-Wire checks the cables that carry a part number against the sockets they plug into, with the same rules Quick Build uses.

Each case builds a system with Quick Build (the cable part numbers typed there become the labels on the drawing), hands that drawing to Auto-Wire and reads the
message Auto-Wire shows: the cable problems must be in it (or, for the clean cases, no cable problem at all).
usage: python check_autowire_coding.py [page.html]      default quote-editor.html
exit 1 when a case does not give what it should.
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"

# name, plc, psu, master, sensors, texts the message must contain, texts it must not contain
CASES = [
    ("clean: L-coded cable on an L-coded master", "CONTROLLOGIX", "DN4237", "AL1422 @ E12283 | EVCA21", "PN2094 @ EVC013, SM6020 @ EVC013", [], ["coded", "connector on both ends", "RJ45", "terminal"]),
    ("A-coded 24 V cable on an L-coded master", "CONTROLLOGIX", "DN4237", "AL1422 @ E12283 | EVC354", "PN2094", ["EVC354 has A-coded connectors, but the 24 V input of AL1422 is L-coded"], []),
    ("A-coded supply on an L-coded master, no cable labels", "CONTROLLOGIX", "DN4217", "AL1422", "PN2094", ["has an L-coded 24 V input"], []),
    ("A-coded cable on a D-coded Ethernet socket", "CONTROLLOGIX", "DN4237", "AL1422 @ EVC013 | EVCA21", "PN2094 @ EVC013", ["EVC013 has A-coded connectors"], []),
    ("cordset used as a port cable on an M12 master", "CONTROLLOGIX", "DN4237", "AL1422 @ E12283 | EVCA21", "PN2094 @ EVC004", ["EVC004 is a cordset"], []),
    ("patchcord on a terminal port (AL1921)", "CONTROLLOGIX", "DN4012", "AL1921 @ E12283", "PN2094 @ EVC013", ["push-in terminals of AL1921"], []),
    ("cordset on a terminal port (AL1921)", "CONTROLLOGIX", "DN4012", "AL1921 @ E12283", "PN2094 @ EVC001", [], ["push-in terminals", "RJ45"]),
    ("M12 D-coded cable on the RJ45 of an AL1921", "CONTROLLOGIX", "DN4012", "AL1921 @ EVC905", "PN2094 @ EVC001", ["no RJ45 connector"], []),
    ("clean: A-to-L mixed 24 V combo (cordset + wirable) on DN4217 <-> AL1590", "CONTROLLOGIX", "DN4217", "AL1590 @ EVC932 | EVC094 + E12672", "PN2094 @ EVC013", [], ["coded", "wirable", "connector on both ends"]),
    ("clean: A-to-L mixed 24 V 3-part combo (wirable + bulk + wirable) on DN4217 <-> AL1590", "CONTROLLOGIX", "DN4217", "AL1590 @ EVC932 | EVC816 + E11686 10 m + E12672", "PN2094 @ EVC013", [], ["coded", "wirable", "connector on both ends"]),
    ("RJ45-only EC2080 on M12 D-coded Ethernet of AL1422", "CONTROLLOGIX", "DN4237", "AL1422 @ EC2080 | EVCA42", "PN2094 @ EVC013", ["EC2080 has RJ45 connectors on both ends (no M12 connector)"], []),
    ("M8-only EVC268 on M12 A-coded sensor/master link", "CONTROLLOGIX", "DN4237", "AL1422 @ EVC932 | EVCA42", "PN2094 @ EVC268", ["M8"], []),
]


def main():
    bad = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        for name, plc, psu, master, sensors, need, forbid in CASES:
            pg = br.new_page(viewport={"width": 1400, "height": 1000})

            def local(route):
                u = urlparse(route.request.url)
                if u.netloc == "media.ifm.com":
                    return route.abort()
                n = Path(unquote(u.path)).name
                if n == PAGE:
                    b = (REPO / n).read_text("utf-8")
                    # test hooks: run Auto-Wire on an XML string, and keep the XML Quick Build made
                    b = b.replace("function autoWireDiagramXml(", "window.previewAW = function (x) { Promise.all([fetchCatalogIndex(), fetchCablesIndex()]).then(function () { autoWireDiagramXml(x); }); }; function autoWireDiagramXml(", 1)
                    b = b.replace("loadDiagramIntoEditor(xmlDoc, isAppend", "window.__xml = xmlDoc; window.__built = true; loadDiagramIntoEditor(xmlDoc, isAppend")
                    b = b.replace("function loadDiagramIntoEditor(xml, title) {", "function loadDiagramIntoEditor(xml, title) { window.__loaded = xml;")
                    return route.fulfill(body=b, content_type="text/html")
                if n and (REPO / n).is_file():
                    return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
                route.abort()

            pg.route("**/*", local)
            pg.on("dialog", lambda d: d.accept())
            pg.goto("http://localhost/" + PAGE)
            pg.click("#btnQuickBuild")
            pg.fill("#qbPlc", plc); pg.fill("#qbPsu", psu); pg.fill("#qbMaster", master); pg.fill("#qbSensors", sensors)
            pg.wait_for_selector("#qbPreview table"); pg.wait_for_timeout(1200)
            pg.evaluate("window.__built = false"); pg.click("#qbBuild"); pg.wait_for_function("window.__built", timeout=60000)
            xml = pg.evaluate("window.__xml")
            pg.evaluate("window.__loaded = null")
            pg.evaluate("x => previewAW(x)", xml)
            pg.wait_for_function("window.__loaded", timeout=30000)
            pg.wait_for_timeout(300)
            toast = pg.locator("#toast").inner_text().replace("\n", " | ")
            out = pg.evaluate("window.__loaded")
            legend = all(('id="lg%d"' % i) in out for i in range(4))      # the colour samples of the legend survive Auto-Wire
            ok = all(t in toast for t in need) and not any(f in toast for f in forbid) and legend
            bad += not ok
            print(("OK   " if ok else "FAIL ") + name)
            if not ok:
                print("      legend kept:", legend, "|", toast[:400])
            if name == CASES[0][0]:
                # a diagram that already lost its legend lines (made before this was fixed) gets them back
                damaged = re.sub(r'<mxCell id="lg\d"[^>]*>.*?</mxCell>', "", xml, flags=re.S)
                assert 'id="lg0"' not in damaged
                pg.evaluate("window.__loaded = null")
                pg.evaluate("x => previewAW(x)", damaged)
                pg.wait_for_function("window.__loaded", timeout=30000)
                back = all(('id="lg%d"' % i) in pg.evaluate("window.__loaded") for i in range(4))
                bad += not back
                print(("OK   " if back else "FAIL ") + "a diagram without its legend lines gets them back")
            pg.close()
        br.close()
    print("\n%d cases, %d problems" % (len(CASES), bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
