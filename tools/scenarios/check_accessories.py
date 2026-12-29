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

    def fill_search(q):
        if pg.is_visible("#topSearch") and (not pg.is_visible("#partPanel") or pg.evaluate("document.getElementById('partPanel').classList.contains('pTop')")):
            pg.click("#topSearch")
            pg.fill("#topSearch", q)
        else:
            if not pg.is_visible("#partPanel"):
                pg.click("#btnAddPart")
            pg.fill("#partQuery", q)

    def close_search():
        if pg.is_visible("#partTopClose"):
            pg.click("#partTopClose")
        elif pg.is_visible("#partClose"):
            pg.click("#partClose")

    fill_search("PN2094")
    pg.click("#partTabAcc")
    pg.wait_for_timeout(800)
    fill_search("PN2094")
    pg.wait_for_timeout(900)
    grps = pg.evaluate("Array.from(document.querySelectorAll('#partList .pGrp')).map(e => e.textContent)")
    pns = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pPn')).map(e => e.textContent)")
    chips = pg.evaluate("Array.from(document.querySelectorAll('#partList .pChips button')).map(e => e.textContent)")
    check("PN2094 hides certificates by default & shows hardware chips",
          any("Mounting adapters" in g for g in grps) and any("Protective caps" in g for g in grps)
          and not any("Calibration" in g or "Test reports" in g for g in grps)
          and any("All hardware" in c for c in chips) and "E30000" in pns,
          (grps[:5], chips[:5], pns[:6]))
    # Toggle a single category chip (Angle brackets)
    pg.click("#partList .pChips button:has-text('Angle brackets')")
    pg.wait_for_timeout(300)
    ang = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pPn')).map(e => e.textContent)")
    check("category chip 'Angle brackets' narrows PN2094 to E30421", ang == ["E30421"], ang)
    # Reset to All hardware and enable Certificates checkbox
    pg.click("#partList .pChips button:has-text('All hardware')")
    pg.click("#partList .pChips label input[type='checkbox']")
    pg.wait_for_timeout(300)
    grps_all = pg.evaluate("Array.from(document.querySelectorAll('#partList .pGrp')).map(e => e.textContent)")
    check("Certificates checkbox reveals Calibration certificates & Test reports",
          any("Calibration" in g for g in grps_all) and any("Test reports" in g for g in grps_all), grps_all)
    # Verify backfilled metadata on E12598 (Protective cap)
    cap_desc = pg.evaluate("(() => { const r = Array.from(document.querySelectorAll('#partList .pRow')).find(e => e.querySelector('.pPn').textContent === 'E12598'); return r ? r.innerText : ''; })()")
    check("backfilled E12598 shows description and US list price", "Protective cap" in cap_desc and "$" in cap_desc, cap_desc)

    fill_search("mounting clamp")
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

    close_search()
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

    # 5. Smart PN2094(|) bracket autocomplete in Quick Build + Preview +Acc link & unused port cap chip
    pg.click("#partClose")
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "PN2094()")
    pg.focus("#qbSensors")
    pg.evaluate("var e = document.getElementById('qbSensors'); e.setSelectionRange(7, 7); e.dispatchEvent(new Event('input', { bubbles: true }));")
    pg.wait_for_timeout(900)
    sug_hdr = pg.evaluate("(document.querySelector('#qbSuggest .sHdr') || {}).textContent || ''")
    sug_pns = pg.evaluate("Array.from(document.querySelectorAll('#qbSuggest div[data-i] .sp')).map(e => e.textContent)")
    check("Quick Build PN2094(|) auto-suggests compatible hardware accessories",
          "PN2094 compatible accessories" in sug_hdr and "E30000" in sug_pns, (sug_hdr, sug_pns))
    pg.press("#qbSensors", "Escape")
    pg.wait_for_timeout(800)
    cap_chip = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbChip')).map(e => e.textContent).join(' | ')")
    check("Quick Build preview shows unused port cap hint (E12839)", "cap E12839" in cap_chip, cap_chip)
    acc_btn = pg.query_selector("#qbPreview .qbAccLink[data-accfor='PN2094']")
    check("Quick Build preview shows + Acc link for PN2094", bool(acc_btn))
    if acc_btn:
        acc_btn.click()
        pg.wait_for_timeout(600)
        check("+ Acc link opens Accessories tab pre-filled with PN2094", pg.is_visible("#partPanel") and pg.input_value("#partQuery") == "PN2094" and pg.evaluate("document.getElementById('partTabAcc').classList.contains('on')"))

    # 6. Non-400 IO-Link accessories (245_030_020_010 & 245_030_020_015) and EIO404
    pg.click("#partList .pChips button:has-text('IO-Link accessories')")
    pg.wait_for_timeout(300)
    iol_pns = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pPn')).map(e => e.textContent)")
    check("PN2094 'IO-Link accessories' chip shows E30398, E30444, E30446, E43406, E43410, ZZ1060",
          all(x in iol_pns for x in ["E30398", "E30444", "E30446", "E43406", "E43410", "ZZ1060"]), iol_pns)

    pg.fill("#partQuery", "AL1422")
    pg.wait_for_timeout(700)
    al_grps = pg.evaluate("Array.from(document.querySelectorAll('#partList .pGrp')).map(e => e.textContent)")
    al_pns = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pPn')).map(e => e.textContent)")
    check("AL1422 shows Mounting accessories (E78002), IO-Link - Displays (E30443), and converters (DP1213)",
          any("Mounting accessories" in g for g in al_grps) and "E78002" in al_pns and "E30443" in al_pns and "DP1213" in al_pns,
          (al_grps, al_pns))

    pg.fill("#partQuery", "EIO404")
    pg.wait_for_timeout(500)
    eio_pns = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pPn')).map(e => e.textContent)")
    check("Accessories search finds EIO404 (Bluetooth mesh base station)", "EIO404" in eio_pns, eio_pns)

    pg.click("#partClose")
    pg.fill("#qbMaster", "AL1422()")
    pg.focus("#qbMaster")
    pg.evaluate("var e = document.getElementById('qbMaster'); e.setSelectionRange(7, 7); e.dispatchEvent(new Event('input', { bubbles: true }));")
    pg.wait_for_timeout(700)
    msug_pns = pg.evaluate("Array.from(document.querySelectorAll('#qbSuggest div[data-i] .sp')).map(e => e.textContent)")
    check("Quick Build AL1422(|) auto-suggests E78002 and E12839",
          "E78002" in msug_pns and "E12839" in msug_pns, msug_pns)

    # 7. OMH laser distance sensor category (200_010_020_010_270: OMH550-OMH555): Search Parts, Accessories, and IO-Link wiring
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "OMH551()")
    pg.focus("#qbSensors")
    pg.evaluate("var e = document.getElementById('qbSensors'); e.setSelectionRange(7, 7); e.dispatchEvent(new Event('input', { bubbles: true }));")
    pg.wait_for_timeout(700)
    omh_acc = pg.evaluate("Array.from(document.querySelectorAll('#qbSuggest div[data-i] .sp')).map(e => e.textContent)")
    check("Quick Build OMH551(|) auto-suggests E21336 angle bracket and E2D119 mounting set",
          "E21336" in omh_acc and "E2D119" in omh_acc, omh_acc)
    pg.press("#qbSensors", "Escape")
    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbSensors", "OMH550, OMH551(E21336), OMH552, OMH553, OMH554, OMH555")
    pg.wait_for_timeout(900)
    prev_txt = pg.inner_text("#qbPreview")
    check("All 6 OMH550-OMH555 SKUs recognized as IO-Link laser distance sensors in Quick Build",
          all(k in prev_txt for k in ["OMH550", "OMH551", "OMH552", "OMH553", "OMH554", "OMH555"]) and "not recognized" not in prev_txt.lower(),
          prev_txt[:400])
    pg.click("#qbClose")
    fill_search("OMH55")
    pg.click("#partTabParts")
    pg.wait_for_timeout(600)
    omh_parts = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow')).map(r => [r.querySelector('.pPn').textContent, r.innerText])")
    omh_found = [x[0] for x in omh_parts]
    check("Search Parts finds all OMH550-OMH555 with US list prices ($643.20 / $666.60)",
          all(k in omh_found for k in ["OMH550", "OMH551", "OMH552", "OMH553", "OMH554", "OMH555"])
          and any("$666.60" in x[1] for x in omh_parts if x[0] == "OMH551"),
          omh_parts)
    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
