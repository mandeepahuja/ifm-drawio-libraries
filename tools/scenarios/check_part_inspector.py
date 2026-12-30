"""Purpose: Verify the compact floating Part Inspector card (#inspCard: Alt+E / Inspect Part, live canvas click-to-switch, P&ID tag save, 1-click mount attach/remove, variant swap in place, and datasheet link).
Tested: desk
On: Windows, Microsoft Edge via Playwright against live embed.diagrams.net, Python 3.11, 2026-12-30
Tests: tools/scenarios/check_part_inspector.py
Source: own work (quote-editor-beta.html / quote-editor.html #inspCard)
Limits: requires internet access for embed.diagrams.net iframe
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
HOST = "mandeepahuja.github.io"
bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (f"   {info}" if info and not ok else ""))


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=False)
    pg = br.new_page(viewport={"width": 1440, "height": 900})

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == "media.ifm.com":
            return route.abort()
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("  function hideToast()",
                          "  window.__post = function (m) { post(m); };\n  function hideToast()", 1)
            b = b.replace("if (evt.origin !== editorOrigin) return;",
                          "if (evt.origin !== editorOrigin) return; "
                          "try { var __m = JSON.parse(evt.data); "
                          "if (__m.event === 'load') window.__loads = (window.__loads || 0) + 1; "
                          "if (window.__probe && __m.event === 'export' && __m.format === 'xml') { window.__exp = __m.xml; return; } } catch (e) {}", 1)
            return route.fulfill(body=b, content_type="text/html")
        if u.netloc == HOST and n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        route.continue_()

    pg.route("**/*", local)
    pg.add_init_script("try { localStorage.setItem('ifm_whatsnew_seen', 'x'); } catch (e) {}")
    pg.goto(f"https://{HOST}/ifm-drawio-libraries/{PAGE}")
    pg.wait_for_function("window.__loads >= 1", timeout=90000)
    pg.wait_for_timeout(600)

    def export_xml():
        pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
        pg.wait_for_function("window.__exp", timeout=20000)
        x = pg.evaluate("window.__exp")
        pg.evaluate("window.__probe = false")
        return x

    # Build a wired diagram with OMH551, PN2094, and DO
    prev_l = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "OMH551 @ EVC013, PN2094 @ EVC013, DO")
    pg.wait_for_timeout(800)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=60000)
    pg.wait_for_timeout(900)

    fr = next(f for f in pg.frames if "diagrams.net" in f.url)

    # 1. Click OMH551 on the draw.io canvas and press Alt+E to open the compact corner card
    fr.click("text=OMH551")
    pg.wait_for_timeout(300)
    fr.press("body", "Alt+e")
    pg.wait_for_function("document.getElementById('inspCard').style.display === 'block'", timeout=15000)

    insp_pn = pg.inner_text("#inspPn")
    insp_pr = pg.inner_text("#inspPrice")
    insp_doc = pg.get_attribute("#inspDoc", "href") or ""
    insp_spec = pg.inner_text("#inspSpec")
    chips = pg.evaluate("Array.from(document.querySelectorAll('#inspAccChips .iChip')).map(e => e.textContent)")
    sibs = pg.evaluate("Array.from(document.querySelectorAll('#inspSwapSel option')).map(o => o.value)")
    card_rect = pg.evaluate("document.getElementById('inspCard').getBoundingClientRect().toJSON()")

    check("Alt+E opens compact corner card on selected OMH551 with price, spec & datasheet",
          insp_pn == "OMH551" and insp_pr == "$666.60" and insp_doc.endswith("/OMH551")
          and "IP67" in insp_spec and card_rect["width"] <= 370,
          (insp_pn, insp_pr, insp_doc, insp_spec, card_rect))
    check("OMH551 inspector offers 1-click E21336 / E2D119 mounts and OMH550-OMH555 variants",
          any("E21336" in c for c in chips) and any("E2D119" in c for c in chips)
          and all(k in sibs for k in ["OMH550", "OMH551", "OMH552", "OMH553", "OMH554", "OMH555"]),
          (chips, sibs))

    # 2. Save a P&ID tag via Enter -> updates label in place and keeps wire
    prev_l2 = pg.evaluate("window.__loads")
    pg.fill("#inspTag", "DT-201 Laser Height")
    pg.press("#inspTag", "Enter")
    pg.wait_for_function("window.__loads > %d" % prev_l2, timeout=30000)
    pg.wait_for_timeout(600)
    xml_tag = export_xml()
    check("Saving P&ID tag writes 2-line label onto OMH551 and preserves wire",
          "DT-201 Laser Height" in xml_tag and "OMH551" in xml_tag and 'source="' in xml_tag,
          xml_tag[:400])

    # 3. 1-click attach E21336 mount -> adds qbvia= accessory below OMH551 and marks chip attached; click again removes it
    prev_l3 = pg.evaluate("window.__loads")
    pg.click("#inspAccChips .iChip:has-text('E21336')")
    pg.wait_for_function("window.__loads > %d" % prev_l3, timeout=30000)
    pg.wait_for_timeout(600)
    xml_acc = export_xml()
    att_chips = pg.evaluate("Array.from(document.querySelectorAll('#inspAccChips .iChip.attached')).map(e => e.textContent)")
    check("Clicking + E21336 mounts accessory below OMH551 with qbvia= and shows ✓ E21336",
          'value="E21336"' in xml_acc and "qbvia=" in xml_acc and any("E21336" in c for c in att_chips),
          (att_chips, len(xml_acc)))

    prev_l3b = pg.evaluate("window.__loads")
    pg.click("#inspAccChips .iChip.attached:has-text('E21336')")
    pg.wait_for_function("window.__loads > %d" % prev_l3b, timeout=30000)
    pg.wait_for_timeout(500)
    xml_rem = export_xml()
    check("Clicking ✓ E21336 removes the mounted accessory cleanly", 'value="E21336"' not in xml_rem)

    # Re-attach E21336 before variant swap to verify mounted accessories survive swap
    prev_l3c = pg.evaluate("window.__loads")
    pg.click("#inspAccChips .iChip:has-text('E21336')")
    pg.wait_for_function("window.__loads > %d" % prev_l3c, timeout=30000)
    pg.wait_for_timeout(500)

    # 4. Swap variant OMH551 -> OMH554 in place -> keeps P&ID tag, wire, and mounted E21336
    prev_l4 = pg.evaluate("window.__loads")
    pg.select_option("#inspSwapSel", "OMH554")
    pg.click("#inspSwapBtn")
    pg.wait_for_function("window.__loads > %d" % prev_l4, timeout=30000)
    pg.wait_for_timeout(700)
    xml_swap = export_xml()
    check("Swapping OMH551 -> OMH554 updates SKU/price in place while keeping P&ID tag, wire & E21336 mount",
          pg.inner_text("#inspPn") == "OMH554" and pg.inner_text("#inspPrice") == "$643.20"
          and "OMH554" in xml_swap and "OMH551" not in xml_swap
          and "DT-201 Laser Height" in xml_swap and 'value="E21336"' in xml_swap,
          (pg.inner_text("#inspPn"), pg.inner_text("#inspPrice")))

    # 5. Live click-to-switch while inspector card is open: click PN2094 on canvas -> card switches automatically!
    fr.click("text=PN2094")
    pg.wait_for_function("document.getElementById('inspPn').textContent === 'PN2094'", timeout=10000)
    pn_chips = pg.evaluate("Array.from(document.querySelectorAll('#inspAccChips .iChip')).map(e => e.textContent)")
    check("Clicking PN2094 on canvas automatically switches open inspector card to PN2094",
          pg.inner_text("#inspPn") == "PN2094" and any("E30000" in c or "E30421" in c for c in pn_chips),
          pn_chips[:5])

    # 6. Click DO on canvas -> save signal label 'Pump On' -> widens DO box cleanly
    fr.click('.geDiagramContainer :text-is("DO")')
    pg.wait_for_function("document.getElementById('inspPn').textContent === 'DO'", timeout=10000)
    prev_l5 = pg.evaluate("window.__loads")
    pg.fill("#inspTag", "Pump On · High Speed")
    pg.click("#inspTagSave")
    pg.wait_for_function("window.__loads > %d" % prev_l5, timeout=30000)
    pg.wait_for_timeout(600)
    xml_do = export_xml()
    m_do = re.search(r'<mxCell[^>]*value="[^"]*Pump On[^"]*"[^>]*>\s*<mxGeometry[^>]*width="(\d+)"', xml_do)
    check("Tagging DO box via inspector auto-widens signal box and saves 2-line label",
          bool(m_do) and int(m_do.group(1)) > 90, m_do.group(0) if m_do else xml_do[:300])

    # 7. Close inspector button hides card
    pg.click("#inspClose")
    check("Closing inspector hides card cleanly", not pg.is_visible("#inspCard"))

    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
