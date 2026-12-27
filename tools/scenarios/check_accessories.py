"""Accessories tab inside Search Parts (image-only from ifm.com, not kept in libraries).

Purpose: verify that Search Parts -> Accessories:
  - shows official grouped compatible accessories when searching a device (e.g. PN2094)
  - searches all accessories by words (e.g. "mounting clamp" -> E10014)
  - adds an accessory to the canvas without putting it in any .xml shape library
  - inserts an accessory inside a sensor's brackets in Quick Build (PN2094(E30421))
Tested: python check_accessories.py [page.html]   (default quote-editor-beta.html)
On: Windows, Microsoft Edge via Playwright (visible window; embed.diagrams.net returns 403 to headless).
Tests: this file is the test; exit 1 on any failure.
Source: compat-accessories.json and accessories-index.json from the repo; images from media.ifm.com.
Limits: falls back to an orange placeholder box if media.ifm.com is unreachable.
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
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("  function hideToast()", "  window.__post = m => post(m);\n  function hideToast()", 1)
            b = b.replace("if (evt.origin !== editorOrigin) return;",
                          "if (evt.origin !== editorOrigin) return; try { var __m = JSON.parse(evt.data); "
                          "if (__m.event === 'load') window.__loads = (window.__loads || 0) + 1; "
                          "if (window.__probe && __m.event === 'export') { window.__exp = __m.xml; return; } } catch (e) {}", 1)
            return route.fulfill(body=b, content_type="text/html")
        if u.netloc == HOST and n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        route.continue_()

    pg.route("**/*", local)
    pg.add_init_script("try { localStorage.setItem('ifm_whatsnew_seen', 'x'); } catch (e) {}")
    pg.goto(f"https://{HOST}/ifm-drawio-libraries/{PAGE}")
    pg.wait_for_function("window.__loads >= 1", timeout=90000)
    if pg.is_visible("#qbTipLater"):
        pg.click("#qbTipLater")

    pg.click("#btnAddPart")
    pg.click("#partTabAcc")
    pg.wait_for_timeout(800)
    pg.fill("#partQuery", "PN2094")
    pg.wait_for_timeout(900)
    grps = pg.evaluate("Array.from(document.querySelectorAll('#partList .pGrp')).map(e => e.textContent)")
    pns = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pPn')).map(e => e.textContent)")
    check("PN2094 shows grouped official compatible accessories",
          any("Mounting adapters" in g for g in grps) and any("Protective caps" in g for g in grps) and "E30000" in pns,
          (grps[:4], pns[:6]))

    pg.fill("#partQuery", "mounting clamp")
    pg.wait_for_timeout(700)
    pns2 = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pPn')).map(e => e.textContent)")
    check("word search 'mounting clamp' finds E10014+", "E10014" in pns2 and len(pns2) >= 5, pns2[:6])

    pg.click("#partList .pRow:has(.pPn:text-is('E10014'))")
    pg.wait_for_timeout(3000)
    pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
    pg.wait_for_function("window.__exp", timeout=30000)
    xml = pg.evaluate("window.__exp")
    pg.evaluate("window.__probe = false")
    check("E10014 added to canvas as image or placeholder", 'value="E10014"' in xml, xml[:300])

    pg.click("#partClose")
    pg.click("#btnQuickBuild")
    pg.fill("#qbSensors", "PN2094()")
    pg.focus("#qbSensors")
    pg.evaluate("document.getElementById('qbSensors').setSelectionRange(7, 7)")
    pg.click("#qbSearchBtn")
    pg.click("#partTabAcc")
    pg.fill("#partQuery", "PN2094")
    pg.wait_for_timeout(900)
    pg.click("#partList .pRow:has(.pPn:text-is('E30421'))")
    pg.wait_for_timeout(300)
    val = pg.input_value("#qbSensors")
    check("Quick Build Accessories tab inserts E30421 inside PN2094()", val == "PN2094(E30421)", val)
    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
