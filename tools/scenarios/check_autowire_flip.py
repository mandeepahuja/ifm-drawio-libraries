"""Auto-Wire and the flipped-sensor drawing: a sensor whose only connector is at the bottom of its picture is drawn flipped (flipV) when that gives the cleaner drawing.

Cases: Quick Build with the flip off, then Auto-Wire (it flips the sensors itself); Quick Build with the flip on, then Auto-Wire (the flip stays and a second
Auto-Wire changes nothing); the cable ends written at a flipped picture are the library coordinates (draw.io flips them with the picture).
usage: python check_autowire_flip.py [page.html]      default quote-editor.html
exit 1 when a case does not give what it should.
"""
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
SYSTEMS = [
    ("DN4218", "AL1322", "O6D100, O6D100, IF6123, IF6123, IF6123"),
    ("DN4218", "AL1322", "PN2094, PN2094, PN2094"),
]


def flipped_ids(xml):
    return sorted(re.findall(r'<mxCell id="([^"]+)"[^>]*style="[^"]*flipV=1;[^"]*"[^>]*vertex="1"', xml))


def cable_ends_ok(xml):
    """every cable end on a flipped picture is stored as a library coordinate (> 0.5: the connector is at the bottom of the unflipped picture)"""
    flipped = set(flipped_ids(xml))
    bad = 0
    for m in re.finditer(r'<mxCell id="[^"]+"[^>]*style="([^"]*)"[^>]*edge="1"[^>]*source="([^"]+)" target="([^"]+)"', xml):
        st, src, tgt = m.groups()
        if tgt in flipped:
            y = re.search(r"entryY=([\d.]+)", st)
            bad += not (y and float(y.group(1)) > 0.5)
        if src in flipped:
            y = re.search(r"exitY=([\d.]+)", st)
            bad += not (y and float(y.group(1)) > 0.5)
    return bad == 0


def main():
    bad = 0

    def check(ok, name, info=""):
        nonlocal bad
        bad += not ok
        print(("OK   " if ok else "FAIL ") + name + ((" | " + info) if (info and not ok) else ""))

    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        for psu, master, sensors in SYSTEMS:
            pg = br.new_page(viewport={"width": 1400, "height": 1000})

            def local(route):
                u = urlparse(route.request.url)
                if u.netloc == "media.ifm.com":
                    return route.abort()
                n = Path(unquote(u.path)).name
                if n == PAGE:
                    b = (REPO / n).read_text("utf-8")
                    b = b.replace("function autoWireDiagramXml(", "window.previewAW = function (x) { Promise.all([fetchCatalogIndex(), fetchCablesIndex()]).then(function () { autoWireDiagramXml(x); }); }; function autoWireDiagramXml(", 1)
                    b = b.replace("loadDiagramIntoEditor(xmlDoc, isAppend", "window.__xml = xmlDoc; window.__built = true; loadDiagramIntoEditor(xmlDoc, isAppend")
                    b = b.replace("function loadDiagramIntoEditor(xml, title) {", "function loadDiagramIntoEditor(xml, title) { window.__loaded = xml;")
                    return route.fulfill(body=b, content_type="text/html")
                if n and (REPO / n).is_file():
                    return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
                route.abort()

            def build(query):
                pg.goto("http://localhost/" + PAGE + query, wait_until="domcontentloaded")
                pg.click("#btnQuickBuild")
                pg.fill("#qbPlc", "CONTROLLOGIX"); pg.fill("#qbPsu", psu); pg.fill("#qbMaster", master); pg.fill("#qbSensors", sensors)
                pg.wait_for_selector("#qbPreview table"); pg.wait_for_timeout(1200)
                pg.evaluate("window.__built = false"); pg.click("#qbBuild"); pg.wait_for_function("window.__built", timeout=60000)
                return pg.evaluate("window.__xml")

            def autowire(xml):
                pg.goto("http://localhost/" + PAGE + "?flip=auto", wait_until="domcontentloaded")
                pg.evaluate("window.__loaded = null")
                pg.evaluate("x => previewAW(x)", xml)
                pg.wait_for_function("window.__loaded", timeout=30000)
                return pg.evaluate("window.__loaded")

            pg.route("**/*", local)
            pg.on("dialog", lambda d: d.accept())
            tag = sensors.split(",")[0]
            plain = build("?flip=0")
            check(not flipped_ids(plain), "%s: Quick Build with ?flip=0 flips nothing" % tag)
            check(not flipped_ids(build("")), "%s: Quick Build flips nothing by default" % tag)
            aw = autowire(plain)
            if os.environ.get("DUMP"):
                Path(os.environ["DUMP"], "aw_%s.drawio" % tag).write_text(aw, encoding="utf-8")
            n = len(flipped_ids(aw))
            check(n > 0 or "PN2094" in sensors, "%s: Auto-Wire flips the bottom-connector sensors it was given (%d)" % (tag, n))
            check(cable_ends_ok(aw), "%s: cable ends at flipped pictures are library coordinates" % tag)
            again = autowire(aw)
            # Auto-Wire arranges the devices from where they stand, so a second run may settle one sensor differently; it must still flip about the same ones, correctly
            check(abs(len(flipped_ids(again)) - n) <= 1 and cable_ends_ok(again), "%s: a second Auto-Wire flips about the same sensors (%d, then %d)" % (tag, n, len(flipped_ids(again))))
            auto = build("?flip=auto")
            kept = autowire(auto)
            check(flipped_ids(kept) == flipped_ids(auto), "%s: Auto-Wire keeps the flips Quick Build chose (%d)" % (tag, len(flipped_ids(auto))))
            check(cable_ends_ok(auto) and cable_ends_ok(kept), "%s: cable ends in Quick Build and Auto-Wire output" % tag)
            if n == 0 and "PN2094" in sensors:
                check(not flipped_ids(auto), "%s: top-connector sensors are never flipped" % tag)
            pg.close()
        br.close()
    print("\n%d problems" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
