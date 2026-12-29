"""Checks every scenario in scenarios.json the way a sales engineer would use it.

For each scenario it loads it through the Quick Build window of the page, reads the Preview, builds the diagram and reports
  - parts that were not found in the catalog (placeholder boxes),
  - the warnings Quick Build shows,
  - cables through devices, overlapping devices, cables that loop (wander far outside the box between their two ends) and more than 3 crossings. A crossing is
    drawn as a hop (jumpStyle=arc), so a few are fine; a loop is not.
Run it after you add or change a scenario. Exit code 1 when a scenario has a part that is not found or a layout problem.

usage:  python check_scenarios.py [page.html]          default: quote-editor.html (the live page)
        python check_scenarios.py quote-editor-beta.html
needs:  playwright (Edge channel). Accessory pictures need an internet connection; the check does not depend on them.
"""
import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"


def main():
    scenarios = json.loads((REPO / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]
    bad = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        for idx, s in enumerate(scenarios):
            pg = br.new_page(viewport={"width": 1400, "height": 1000})
            pg.on("dialog", lambda d: d.accept())

            def local(route):
                u = urlparse(route.request.url)
                if u.netloc == "media.ifm.com":
                    return route.continue_()
                n = Path(unquote(u.path)).name
                if n == PAGE:
                    b = (REPO / n).read_text("utf-8")
                    # the page plans with or without flipping bottom-connector sensors (choice.plan); older pages call Engine.plan directly
                    b = b.replace("var plan = Engine.plan(nodes, { sequential: true });", "var plan = Engine.plan(nodes, { sequential: true }); window.__plan = {s: plan.score, w: plan.warnings};")
                    b = b.replace("var choice = planWithFlipChoice(nodes, eligible, {}, { sequential: true, orient: orient });\n        var plan = choice.plan, flipped = choice.flipped;", "var choice = planWithFlipChoice(nodes, eligible, {}, { sequential: true, orient: orient });\n        var plan = choice.plan, flipped = choice.flipped; window.__plan = {s: plan.score, w: plan.warnings};")
                    b = b.replace("loadDiagramIntoEditor(xmlDoc, isAppend", "window.__built = true; loadDiagramIntoEditor(xmlDoc, isAppend")
                    return route.fulfill(body=b, content_type="text/html")
                if n and (REPO / n).is_file():
                    return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
                route.abort()

            pg.route("**/*", local)
            pg.goto("http://localhost/" + PAGE)
            pg.click("#btnQuickBuild")
            pg.wait_for_function("document.querySelectorAll('[data-scen]').length > 0 || document.querySelectorAll('#qbScenario option').length > 1")
            if pg.locator("#qbMenu").count():           # the scenario list sits in the "Start from" menu
                pg.click("#qbMenu summary")
            if pg.locator("[data-scen='%d']" % idx).count():
                pg.click("[data-scen='%d']" % idx)
            else:
                pg.select_option("#qbScenario", str(idx))
                pg.click("#qbScenarioLoad")
            pg.wait_for_selector("#qbPreview table")
            pg.wait_for_timeout(700)
            # a row whose Match badge says Not found (cable rows have their own badge inside .qbCable and are not counted here)
            not_found = pg.evaluate("""() => Array.from(document.querySelectorAll('#qbPreview tr')).filter(r => {
                const b = r.cells && r.cells[3] && r.cells[3].querySelector(':scope > .qbBadge'); return b && /Not found/.test(b.innerText); })
                .map(r => r.cells[1].innerText.trim())""")
            warns = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbWarn')).map(w => w.innerText.trim())")
            pg.evaluate("window.__built = false")
            pg.click("#qbBuild")
            pg.wait_for_function("window.__built", timeout=60000)
            sc = pg.evaluate("window.__plan.s")
            ok = not not_found and not (sc["crossings"] > 3 or sc["through"] or sc["overlaps"] or sc.get("loops", 0) > 150)
            bad += not ok
            print(f"{'OK  ' if ok else 'FAIL'} {s['name'][:56]:56s} hops={sc['crossings']} loops={sc.get('loops', 0)} through={sc['through']} overlaps={sc['overlaps']}"
                  + (f" NOT FOUND: {', '.join(not_found)}" if not_found else ""))
            for w in warns:
                print("       warning:", w[:140])
            pg.close()
        br.close()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
