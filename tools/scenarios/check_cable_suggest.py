"""Quick Build @ cable type-ahead filtering by link type and socket coding.

Purpose: verify that typing @ (or | for a master's 24 V cable) in Quick Build filters
  suggestions using ports-table.json and cables-index.json:
  - AL1422 Ethernet -> D-coded patchcords
  - AL1422 24 V (after |) -> L-coded power cables
  - AL1921 Ethernet -> RJ45 cables
  - PN2094 @ 2m -> 2 m A-coded patchcords
  - DN4218 PSU -> A-coded power cables
  - ArrowDown + Enter skips the filter header row
Tested: python check_cable_suggest.py [page.html]   (default quote-editor-beta.html)
On: Windows, Microsoft Edge through Playwright (visible window).
Tests: this file is the test; exit 1 on any failure.
Source: uses live ports-table.json and cables-index.json from the repo.
Limits: tests type-ahead suggestions only, not final quote generation.
"""
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor-beta.html"
HOST = "mandeepahuja.github.io"
bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (f"   {info}" if info and not ok else ""))


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=False)
    pg = br.new_page(viewport={"width": 1400, "height": 900})

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == HOST and n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        route.continue_()

    pg.route("**/*", local)
    pg.add_init_script("try { localStorage.setItem('ifm_whatsnew_seen', 'x'); } catch (e) {}")
    pg.goto(f"https://{HOST}/ifm-drawio-libraries/{PAGE}")
    pg.wait_for_timeout(2000)
    pg.click("#btnQuickBuild")
    pg.wait_for_timeout(500)

    def probe(sel, val):
        pg.fill(sel, val)
        pg.focus(sel)
        pg.evaluate(f"document.querySelector('{sel}').setSelectionRange({len(val)}, {len(val)})")
        pg.click(sel)
        pg.wait_for_timeout(900)
        hdr = pg.evaluate("(document.querySelector('#qbSuggest .sHdr') || {}).textContent || ''")
        rows = pg.evaluate("Array.from(document.querySelectorAll('#qbSuggest div[data-i]')).map(d => [d.querySelector('.sp').textContent, d.querySelector('.sd').textContent])")
        return hdr, rows

    hdr, rows = probe("#qbMaster", "AL1422 @ ")
    check("AL1422 Ethernet: filtered D-coded", "D-coded" in hdr and len(rows) > 0 and all("D)" in r[1] or "D," in r[1] or " D " in r[1] for r in rows), (hdr, rows[:3]))

    hdr, rows = probe("#qbMaster", "AL1422 @ E12283 | ")
    check("AL1422 24V: filtered L-coded", "L-coded" in hdr and len(rows) > 0 and all("L)" in r[1] or "L," in r[1] for r in rows), (hdr, rows[:3]))

    hdr, rows = probe("#qbMaster", "AL1921 @ ")
    check("AL1921 Ethernet: filtered RJ45", "RJ45" in hdr and len(rows) > 0 and all("rj45" in r[1].lower() for r in rows), (hdr, rows[:3]))

    hdr, rows = probe("#qbSensors", "PN2094 @ 2m ")
    check("PN2094 @ 2m: filtered A-coded patchcord", "A-coded patchcord" in hdr and len(rows) > 0 and all("2 m" in r[1].lower() and "A)" in r[1] for r in rows), (hdr, rows[:3]))

    want = rows[1][0]
    pg.press("#qbSensors", "ArrowDown")
    pg.press("#qbSensors", "Enter")
    check("ArrowDown + Enter skips filter header", want in pg.input_value("#qbSensors"), (want, pg.input_value("#qbSensors")))

    hdr, rows = probe("#qbPsu", "DN4218 @ ")
    check("DN4218 PSU: filtered A-coded", "A-coded" in hdr and len(rows) > 0, (hdr, rows[:3]))

    # exact user scenario: DN4237 (IP67 M12 L-coded PSU) + AL1422 @EVC930|E -> L-coded patchcords (NOT cordsets!)
    pg.fill("#qbPsu", "DN4237")
    hdr, rows = probe("#qbMaster", "AL1422 @EVC930|E")
    check("DN4237 + AL1422 @EVC930|E: L-coded patchcords", "L-coded patchcord" in hdr and len(rows) > 0 and all("plug 5p L" in r[1] and "socket 5p L" in r[1] for r in rows), (hdr, rows[:3]))
    print("  DN4237 + AL1422 24V top 3:", [r[0] + " (" + r[1].split(";")[0] + ")" for r in rows[:3]])

    # DN4012 (screw-terminal PSU) + AL1422 @EVC930|E -> L-coded cordsets (flying leads for terminals)
    pg.fill("#qbPsu", "DN4012")
    hdr, rows = probe("#qbMaster", "AL1422 @EVC930|E")
    check("DN4012 + AL1422 @EVC930|E: L-coded cordsets", "L-coded cordset" in hdr and len(rows) > 0 and all("cordset" in r[1].lower() and "L)" in r[1] for r in rows), (hdr, rows[:3]))

    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
