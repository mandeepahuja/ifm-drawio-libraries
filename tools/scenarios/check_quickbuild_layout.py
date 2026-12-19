"""The Quick Build window fits a laptop screen and keeps what matters in view.

At 1366x768 and 1100x700, with a real scenario loaded:
- the first input, the devices box and the Build button are inside the window, without scrolling the page or the window;
- the window does not change size when the preview fills in (no jumping);
- the syntax help is closed until asked for, opens as a panel and closes again;
- the "Start from" menu lists the scenarios and examples, an example fills the boxes and closes the menu;
- the preview shows totals first, the details under a part only when asked;
- the diagram details (title, customer, discount) open by themselves when a scenario brings a title or customer.
usage: python check_quickbuild_layout.py [page.html]      default quote-editor.html
exit 1 when a case does not hold.
"""
import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
SCEN = json.load(open(REPO / "scenarios.json", encoding="utf-8"))
SCEN = SCEN if isinstance(SCEN, list) else SCEN["scenarios"]

GEOM = """() => { const q = id => document.getElementById(id), r = e => { const b = e.getBoundingClientRect(); return [b.top, b.bottom, b.left, b.right]; };
  const vis = Array.from(q('qbModal').querySelectorAll('button, input, select, textarea, summary')).filter(e => e.checkVisibility && e.checkVisibility() && (() => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0; })()).length;
  return { vh: innerHeight, vw: innerWidth, modal: r(q('qbModal')), plc: r(q('qbPlc')), devices: r(q('qbSensors')), build: r(q('qbBuild')),
           helpShown: getComputedStyle(q('qbHelp')).display !== 'none', visible: vis, pageScroll: document.documentElement.scrollHeight > innerHeight + 1 } }"""


def main():
    bad = 0

    def check(ok, name, info=""):
        nonlocal bad
        bad += not ok
        print(("OK   " if ok else "FAIL ") + name + ((" | " + str(info)) if (info and not ok) else ""))

    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        for (w, h) in ((1366, 768), (1100, 700)):
            pg = br.new_page(viewport={"width": w, "height": h})

            def local(route):
                u = urlparse(route.request.url)
                if u.netloc == "media.ifm.com":
                    return route.abort()
                n = Path(unquote(u.path)).name
                if n == PAGE:
                    return route.fulfill(body=(REPO / n).read_text("utf-8"), content_type="text/html")
                if n and (REPO / n).is_file():
                    return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
                route.abort()

            pg.route("**/*", local)
            pg.on("dialog", lambda d: d.accept())
            pg.goto("http://localhost/" + PAGE, wait_until="domcontentloaded")
            pg.click("#btnQuickBuild"); pg.wait_for_timeout(500)
            tag = "%dx%d" % (w, h)
            g0 = pg.evaluate(GEOM)
            inside = lambda g, k: g[k][0] >= 0 and g[k][1] <= g["vh"] and g[k][2] >= 0 and g[k][3] <= g["vw"]
            check(inside(g0, "modal"), "%s: the window fits the screen" % tag, g0["modal"])
            check(inside(g0, "plc") and inside(g0, "devices") and inside(g0, "build"), "%s: first input, devices box and Build are in view when it opens" % tag, (g0["plc"], g0["devices"], g0["build"]))
            check(not g0["helpShown"], "%s: the syntax help is closed until asked for" % tag)
            check(g0["visible"] <= 30, "%s: at most 30 controls in view at the start (%d)" % (tag, g0["visible"]), g0["visible"])
            # a scenario with a title of its own: the preview fills in, the window keeps its size, the details open
            idx = next(i for i, s in enumerate(SCEN) if s.get("title"))
            pg.click("#qbMenu summary")
            pg.select_option("#qbScenario", str(idx))
            pg.click("#qbScenarioLoad")
            pg.wait_for_selector("#qbPreview table"); pg.wait_for_timeout(1200)
            g1 = pg.evaluate(GEOM)
            check(g1["modal"] == g0["modal"], "%s: the window does not change size when the preview fills in" % tag, (g0["modal"], g1["modal"]))
            check(inside(g1, "build"), "%s: Build stays in view with a system loaded" % tag, g1["build"])
            check(pg.evaluate("!document.querySelector('#qbMenu').open"), "%s: loading a scenario closes the menu" % tag)
            check(pg.evaluate("document.getElementById('qbDetails').open"), "%s: the diagram details open when the scenario brings a title of its own" % tag)
            # totals first, details on demand
            check(pg.evaluate("document.querySelectorAll('#qbPreview .qbChips .qbChip').length >= 3"), "%s: the preview starts with the totals" % tag)
            moreHidden = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbMore2')).every(e => getComputedStyle(e).display === 'none')")
            check(moreHidden, "%s: datasheet and cable details are hidden until asked for" % tag)
            if pg.evaluate("document.querySelectorAll('#qbPreview .qbMore2').length > 0"):
                pg.check("#qbShowAll")
                check(pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbMore2')).every(e => getComputedStyle(e).display !== 'none')"), "%s: Show details opens them all" % tag)
                pg.uncheck("#qbShowAll")
            # help panel
            pg.click("#qbHelpBtn")
            check(pg.evaluate("getComputedStyle(document.getElementById('qbHelp')).display !== 'none'"), "%s: Syntax help opens as a panel" % tag)
            g2 = pg.evaluate(GEOM)
            check(g2["modal"] == g0["modal"] and inside(g2, "build"), "%s: the help panel does not resize the window" % tag)
            pg.click("#qbHelpClose")
            check(pg.evaluate("getComputedStyle(document.getElementById('qbHelp')).display === 'none'"), "%s: the help closes" % tag)
            # example from the menu fills the boxes and closes the menu
            pg.click("#qbMenu summary"); pg.click("#qbEx1"); pg.wait_for_timeout(300)
            check(pg.evaluate("document.getElementById('qbPlc').value.trim() !== '' && !document.querySelector('#qbMenu').open"), "%s: an example fills the boxes and closes the menu" % tag)
            # Options holds the two choices, one menu open at a time
            pg.click("#qbOpts summary")
            check(pg.is_visible("#qbAppend") and pg.is_visible("#qbGuess"), "%s: Options shows the two choices" % tag)
            pg.click("#qbMenu summary")
            check(pg.evaluate("!document.querySelector('#qbOpts').open && document.querySelector('#qbMenu').open"), "%s: only one menu is open at a time" % tag)
            pg.close()
        br.close()
    print("\n%d problems" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
