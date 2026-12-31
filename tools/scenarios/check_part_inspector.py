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

    # 7. Click a cable label ("EVC013") on the canvas while inspector is open -> switches into Cable Mode!
    fr.click('.geDiagramContainer :text-is("EVC013") >> nth=0')
    pg.wait_for_function("document.getElementById('inspCabBody').style.display === 'flex'", timeout=10000)
    cab_hdr = pg.inner_text("#inspPn")
    cab_title = pg.inner_text("#inspCabTitle")
    cab_doc = pg.get_attribute("#inspDoc", "href") or ""
    check("Clicking a cable on canvas switches inspector card into Cable Mode with endpoint spec & datasheet",
          "\u2194" in cab_hdr and "A-coded" in cab_title and cab_doc.endswith("/EVC013"),
          (cab_hdr, cab_title, cab_doc))

    # 8. Click 10 m inside Cable Mode -> updates ONLY that cable on canvas to 10 m (EVC108)
    prev_l6 = pg.evaluate("window.__loads")
    pg.click("#inspCabLens .iLenBtn[data-ilen='10']")
    pg.wait_for_function("window.__loads > %d" % prev_l6, timeout=30000)
    pg.wait_for_timeout(600)
    xml_cab10 = export_xml()
    check("Clicking 10 m in Cable Inspector updates selected wire to EVC108 while keeping other EVC013",
          'label="EVC108"' in xml_cab10 and 'label="EVC013"' in xml_cab10,
          xml_cab10[:400])

    # 8b. Switching #inspCabEnv (Washdown -> Welding -> Industrial) immediately updates the selected 10 m cable on canvas with clear feedback!
    prev_lw = pg.evaluate("window.__loads")
    pg.select_option("#inspCabEnv", "w")
    pg.wait_for_function("window.__loads > %d" % prev_lw, timeout=30000)
    pg.wait_for_timeout(500)
    wd_cab = pg.input_value("#inspCabInput")
    wd_hint = pg.inner_text("#inspCabHint")
    check("Selecting 'Washdown' in Cable Inspector immediately applies a 10 m washdown cable on canvas",
          wd_cab != "EVC108" and "Washdown" in wd_hint and "10 m" in wd_hint, (wd_cab, wd_hint))

    prev_le = pg.evaluate("window.__loads")
    pg.select_option("#inspCabEnv", "e")
    pg.wait_for_function("window.__loads > %d" % prev_le, timeout=30000)
    pg.wait_for_timeout(500)
    weld_cab = pg.input_value("#inspCabInput")
    weld_hint = pg.inner_text("#inspCabHint")
    check("Selecting 'Welding' in Cable Inspector immediately applies a 10 m welding cable on canvas",
          weld_cab != wd_cab and "Welding" in weld_hint and "10 m" in weld_hint, (weld_cab, weld_hint))

    prev_li = pg.evaluate("window.__loads")
    pg.select_option("#inspCabEnv", "i")
    pg.wait_for_function("window.__loads > %d" % prev_li, timeout=30000)
    pg.wait_for_timeout(500)
    ind_cab = pg.input_value("#inspCabInput")
    check("Selecting 'Industrial' in Cable Inspector switches back to 10 m industrial EVC108",
          ind_cab == "EVC108", ind_cab)

    # 9. Expand inline Combo builder inside Cable Mode, then click PN2094 to confirm seamless switch back to Part Mode
    pg.click("#inspCabComboBtn")
    check("Inline Combo builder expands inside corner Cable Inspector", pg.is_visible("#inspCabComboBox"))
    fr.click('.geDiagramContainer :text-is("PN2094")')
    pg.wait_for_function("document.getElementById('inspPartBody').style.display === 'flex' && document.getElementById('inspPn').textContent === 'PN2094'", timeout=10000)
    check("Clicking a part switches corner Inspector seamlessly back from Cable Mode to Part Mode", pg.inner_text("#inspPn") == "PN2094")

    # 9b. Drag #inspCard by its header across the draw.io iframe, verify clamping + localStorage persistence + double-click reset
    r0 = pg.evaluate("document.getElementById('inspCard').getBoundingClientRect().toJSON()")
    hx, hy = r0["left"] + 45, r0["top"] + 14
    pg.mouse.move(hx, hy)
    pg.mouse.down()
    pg.mouse.move(hx + 420, hy - 260, steps=8)
    pg.mouse.up()
    r_drag = pg.evaluate("document.getElementById('inspCard').getBoundingClientRect().toJSON()")
    saved_ls = pg.evaluate("localStorage.getItem('ifm_insp_pos')")
    check("Dragging Inspect header moves card smoothly over iframe and saves to localStorage",
          abs(r_drag["left"] - (r0["left"] + 420)) < 15 and r_drag["top"] >= 50 and bool(saved_ls),
          (r0, r_drag, saved_ls))
    # Close and reopen -> remembers dragged position
    pg.click("#inspClose")
    pg.click("#btnInspectPart")
    pg.wait_for_function("document.getElementById('inspCard').style.display === 'block'", timeout=15000)
    r_reopen = pg.evaluate("document.getElementById('inspCard').getBoundingClientRect().toJSON()")
    check("Reopening Inspect card restores saved dragged position", abs(r_reopen["left"] - r_drag["left"]) < 5, (r_reopen, r_drag))
    # Double-click header -> resets back to default bottom-left corner (left=224)
    pg.dblclick("#inspCard .iHead", position={"x": 45, "y": 14})
    r_reset = pg.evaluate("document.getElementById('inspCard').getBoundingClientRect().toJSON()")
    check("Double-clicking Inspect header resets card to default bottom-left corner",
          abs(r_reset["left"] - 224) < 5 and not pg.evaluate("localStorage.getItem('ifm_insp_pos')"),
          r_reset)

    # 10. Close inspector, select EVC108 cable on canvas, and open Pick Cables -> auto-opens Selected (1) tab!
    pg.click("#inspClose")
    check("Closing inspector hides card cleanly", not pg.is_visible("#inspCard"))
    fr.click('.geDiagramContainer :text-is("EVC108")')
    pg.wait_for_timeout(300)
    pg.click("#btnPickCables")
    pg.wait_for_function("document.getElementById('pcBackdrop').style.display === 'flex'", timeout=15000)
    sel_tab_on = pg.evaluate("document.getElementById('pcTabSel').classList.contains('on') && document.getElementById('pcTabSel').style.display !== 'none'")
    sel_rows = pg.evaluate("document.querySelectorAll('#pcList .pcRow').length")
    sel_val = pg.input_value("#pcList .pcRow >> nth=0 >> input[type='text']") if sel_rows else ""
    check("Pick Cables auto-focuses 'Selected (1)' tab when a cable is selected on canvas",
          sel_tab_on and sel_rows == 1 and sel_val == "EVC108",
          (sel_tab_on, sel_rows, sel_val))
    pg.click("#pcTabAll")
    all_rows = pg.evaluate("document.querySelectorAll('#pcList .pcRow').length")
    check("Switching to 'All cables' from 'Selected (1)' shows every cable on the page", all_rows >= 4, all_rows)
    pg.click("#pcCancel")

    # 11. DN4217 <-> AL1423 (washdown) 5 m combo (EVT344 + E12672): EVT344 appears on End 1 AND pre-selects in both Pick Cables Combo & Inspect Combo!
    prev_l7 = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "")
    pg.fill("#qbPsu", "DN4217")
    pg.fill("#qbMaster", "AL1423 @ - | EVT344 + E12672")
    pg.fill("#qbSensors", "SMF320 @ EVF043")
    pg.wait_for_timeout(700)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_l7, timeout=60000)
    pg.wait_for_timeout(800)

    fr = next(f for f in pg.frames if "diagrams.net" in f.url)
    fr.click('.geDiagramContainer :text("EVT344")')
    pg.wait_for_timeout(300)
    pg.click("#btnInspectPart")
    pg.wait_for_function("document.getElementById('inspCard').style.display === 'block' && document.getElementById('inspCabBody').style.display === 'flex'", timeout=15000)
    pg.click("#inspCabComboBtn")
    insp_e1_opts = pg.evaluate("Array.from(document.querySelectorAll('#inspCabComboBox select')[0].options).map(o => o.value)")
    insp_e1_sel = pg.evaluate("document.querySelectorAll('#inspCabComboBox select')[0].value")
    insp_e2_sel = pg.evaluate("document.querySelectorAll('#inspCabComboBox select')[2].value")
    check("Inspect Combo on DN4217 <-> AL1423 includes EVT344 on End 1 (near top) and pre-selects EVT344 + E12672",
          "EVT344" in insp_e1_opts and insp_e1_opts.index("EVT344") < 25 and insp_e1_sel == "EVT344" and insp_e2_sel == "E12672",
          (insp_e1_opts[:12], insp_e1_sel, insp_e2_sel))
    pg.click("#inspClose")

    pg.click("#btnPickCables")
    pg.wait_for_function("document.getElementById('pcBackdrop').style.display === 'flex'", timeout=15000)
    pg.click("#pcList .pcRow >> nth=0 >> .pcComboBtn")
    pg.wait_for_selector("#pcList .pcCombo")
    pc_e1_opts = pg.evaluate("Array.from(document.querySelectorAll('#pcList .pcCombo select')[0].options).map(o => o.value)")
    pc_e1_sel = pg.evaluate("document.querySelectorAll('#pcList .pcCombo select')[0].value")
    pc_e2_sel = pg.evaluate("document.querySelectorAll('#pcList .pcCombo select')[2].value")
    check("Pick Cables Combo on DN4217 <-> AL1423 includes all 100+ End 1 options (incl. EVT344) and pre-selects EVT344 + E12672",
          len(pc_e1_opts) >= 100 and "EVT344" in pc_e1_opts and pc_e1_sel == "EVT344" and pc_e2_sel == "E12672",
          (len(pc_e1_opts), pc_e1_sel, pc_e2_sel))
    pg.click("#pcCancel")

    # 12. Regression: accessories attached to non-sensor devices (switch AL3150 + E78000 + E12839 via Inspect, and master/hub brackets AL1422(E78002))
    # must stay below their parent on Auto-Wire and NEVER get wired into an IO-Link master port!
    prev_l8 = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX, AL3150")
    pg.fill("#qbPsu", "DN4012, E12788")
    pg.fill("#qbMaster", "AL1422(E78002)")
    pg.fill("#qbSensors", "AL2301(E12839, 2x IF6123), PN2094")
    pg.wait_for_timeout(700)
    qb_prev_warns = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbWarn')).map(w => w.innerText.trim())")
    check("Quick Build AL1422(E78002) and AL2301(E12839, 2x IF6123) produce 0 warnings", len(qb_prev_warns) == 0, qb_prev_warns)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_l8, timeout=60000)
    pg.wait_for_timeout(800)

    fr = next(f for f in pg.frames if "diagrams.net" in f.url)
    fr.click('.geDiagramContainer :text-is("AL3150")')
    pg.wait_for_timeout(300)
    pg.click("#btnInspectPart")
    pg.wait_for_function("document.getElementById('inspCard').style.display === 'block' && document.getElementById('inspPn').textContent.trim() === 'AL3150'", timeout=15000)

    # Attach 2 accessories (e.g. E78000 + E12839) onto AL3150 via Inspect
    acc_btns = pg.evaluate("Array.from(document.querySelectorAll('#inspAccChips .iChip:not(.more)')).slice(0, 2).map(b => b.textContent)")
    for _ in range(min(2, len(acc_btns))):
        prev_la = pg.evaluate("window.__loads")
        pg.click("#inspAccChips .iChip:not(.attached):not(.more) >> nth=0")
        pg.wait_for_function("window.__loads > %d" % prev_la, timeout=30000)
        pg.wait_for_timeout(450)
    attached_chips = pg.evaluate("Array.from(document.querySelectorAll('#inspAccChips .iChip.attached')).map(b => b.textContent)")
    check("Inspect attaches 2 accessories onto switch AL3150", len(attached_chips) == 2, attached_chips)
    pg.click("#inspClose")

    # Now click Auto-Wire and verify ZERO cables connect to any accessory (E78000, E78002, E12839, etc.) and they remain below AL3150/AL1422/AL2301!
    prev_law = pg.evaluate("window.__loads")
    pg.click("#btnAutoWire")
    pg.wait_for_function("window.__loads > %d" % prev_law, timeout=45000)
    pg.wait_for_timeout(800)
    aw_toast = pg.inner_text("#toast")
    aw_xml = export_xml()
    wired_acc = pg.evaluate(
        """(xml) => {
            const doc = new DOMParser().parseFromString(xml, 'text/xml');
            const byId = {};
            doc.querySelectorAll("mxCell[vertex='1']").forEach(c => {
                byId[c.getAttribute('id')] = { val: (c.getAttribute('value') || '').trim(), st: c.getAttribute('style') || '',
                    x: parseFloat((c.querySelector('mxGeometry') || {}).getAttribute?.('x') || '0'),
                    y: parseFloat((c.querySelector('mxGeometry') || {}).getAttribute?.('y') || '0') };
            });
            const accWired = [];
            doc.querySelectorAll("mxCell[edge='1']").forEach(e => {
                const s = byId[e.getAttribute('source')], t = byId[e.getAttribute('target')];
                [s, t].forEach(d => {
                    if (d && /^E(780|128|304|100)/.test(d.val)) accWired.push(d.val);
                });
            });
            const sw = Object.values(byId).find(v => v.val === 'AL3150');
            const swAccs = Object.values(byId).filter(v => /qbvia=/.test(v.st) && sw && v.y > sw.y);
            return { accWired, swAccCount: swAccs.length };
        }""",
        aw_xml,
    )
    check("Auto-Wire keeps AL3150/AL1422/AL2301 accessories unwired (0 port cables) and below parent with 0 warnings",
          len(wired_acc["accWired"]) == 0 and wired_acc["swAccCount"] >= 2 and "specified behind" not in aw_toast,
          (wired_acc, aw_toast))

    # 13. Verify DP* converters STILL get wired in both Quick Build (DP2200(PA3509)) AND when added from AL1422's Inspect card (+ DP1213) -> Auto-Wire!
    prev_ldp = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbMaster", "AL1422(E78002)")
    pg.fill("#qbSensors", "DP2200(PA3509), PN2094")
    pg.wait_for_timeout(500)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_ldp, timeout=60000)
    pg.wait_for_timeout(800)

    fr = next(f for f in pg.frames if "diagrams.net" in f.url)
    fr.click('.geDiagramContainer :text-is("AL1422")')
    pg.wait_for_timeout(300)
    pg.click("#btnInspectPart")
    pg.wait_for_function("document.getElementById('inspCard').style.display === 'block' && document.getElementById('inspPn').textContent.trim() === 'AL1422'", timeout=15000)
    prev_ldp2 = pg.evaluate("window.__loads")
    pg.click("#inspAccChips .iChip:has-text('DP1213')")
    pg.wait_for_function("window.__loads > %d" % prev_ldp2, timeout=30000)
    pg.wait_for_timeout(450)
    pg.click("#inspClose")

    prev_ldp3 = pg.evaluate("window.__loads")
    pg.click("#btnAutoWire")
    pg.wait_for_function("window.__loads > %d" % prev_ldp3, timeout=45000)
    pg.wait_for_timeout(800)
    dp_xml = export_xml()
    dp_check = pg.evaluate(
        """(xml) => {
            const doc = new DOMParser().parseFromString(xml, 'text/xml');
            const byId = {};
            doc.querySelectorAll("mxCell[vertex='1']").forEach(c => { byId[c.getAttribute('id')] = (c.getAttribute('value') || '').trim(); });
            const links = [];
            doc.querySelectorAll("mxCell[edge='1']").forEach(e => {
                const s = byId[e.getAttribute('source')], t = byId[e.getAttribute('target')];
                if (s && t) links.push(s + '->' + t);
            });
            return links;
        }""",
        dp_xml,
    )
    check("DP2200(PA3509) and Inspect-added DP1213 are wired to AL1422 ports while E78002 stays unwired",
          "AL1422->DP2200" in dp_check and "DP2200->PA3509" in dp_check and "AL1422->DP1213" in dp_check
          and not any("E78002" in lk for lk in dp_check),
          dp_check)

    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
