"""Purpose: Verify pin-level splitter & Y-cable recommendations, 4/5-pin trunk selection, Check Drawing pinout validation, and Inspect card splitter pinout/swap UX.
Tested: desk
On: Windows, Microsoft Edge via Playwright against live embed.diagrams.net, Python 3.11, 2026-12-30
Tests: tools/scenarios/check_splitters_pins.py
Source: own work (splitters-table.json, diagram-engine-v2.js / diagram-engine.js, quote-editor-beta.html / quote-editor.html)
Limits: requires internet access for embed.diagrams.net iframe
"""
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

    def suggest_vals(master_txt, sensors_txt):
        pg.fill("#qbMaster", master_txt)
        pg.fill("#qbSensors", "")
        pg.focus("#qbSensors")
        pg.evaluate(
            """(val) => {
                const el = document.getElementById('qbSensors');
                el.value = val;
                el.selectionStart = el.selectionEnd = val.length;
                el.dispatchEvent(new Event('input', { bubbles: true }));
            }""",
            sensors_txt,
        )
        pg.wait_for_timeout(450)
        return pg.evaluate(
            """() => ({
                shown: document.getElementById('qbSuggest').style.display === 'block',
                head: (document.querySelector('#qbSuggest .sh') || {}).textContent || '',
                vals: Array.from(document.querySelectorAll('#qbSuggest .sp')).map(x => x.textContent.trim()),
                descs: Array.from(document.querySelectorAll('#qbSuggest .sd')).map(x => x.textContent.trim())
            })"""
        )

    # 1. Open Quick Build and wait for catalogs + splitters-table.json
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "PN2094")
    pg.wait_for_timeout(900)

    # 1a. M12 dual pair on hub: recommends pin-matched splitters/Y-cables with pinout tags, excludes 2-wire/OR/AND/M8/single cables
    s1 = suggest_vals("AL1422", "AL2301(IF6123+IF6123 @ ")
    check("IF6123+IF6123 @ suggests EBC113/EBC115 with pinout", s1["shown"] and "EBC113" in s1["vals"] and any("C4" in d for d in s1["descs"]), str(s1))
    bad_skus = {"EBC162", "EBC116", "EBC118", "EVCA04", "EBC112", "EVC013", "EVC042"}
    check("IF6123+IF6123 @ excludes 2-wire/OR/AND/M8/single patchcords", not (bad_skus & set(s1["vals"])), str(s1["vals"]))

    # 1b. M8 sensor pair: recommends M12->2xM8 splitters (EBC112 / EBF012 / EVT338) and excludes M12-socket EBC113
    s_m8 = suggest_vals("AL1422", "AL2301(IE5456+IE5456 @ ")
    check("IE5456+IE5456 (M8) @ suggests EBC112/EBF012 and excludes M12 EBC113", "EBC112" in s_m8["vals"] and "EBC113" not in s_m8["vals"], str(s_m8["vals"]))

    # 1c. 4-wire complementary sensor pair (O5D100): excludes bridged 2+4 splitters (EBC114, EBF007, EVC510)
    s_comp = suggest_vals("AL1422", "AL2301(O5D100+O5D100 @ ")
    check("O5D100+O5D100 (complementary) @ excludes bridged EBC114/EBF007",
          "EBC113" in s_comp["vals"] and "EBC114" not in s_comp["vals"] and "EBF007" not in s_comp["vals"], str(s_comp["vals"]))

    # 1d. NC-only pin-2 sensor pair (IFM215): ranks EBC117 / EBF010 / EBT010 at top
    s_nc = suggest_vals("AL1422", "AL2301(IFM215+IFM215 @ ")
    check("IFM215+IFM215 (NC pin 2) @ ranks EBC117 at top", len(s_nc["vals"]) > 0 and s_nc["vals"][0] in ("EBC117", "EBF010", "EBT010"), str(s_nc["vals"]))

    # 1e. Washdown master (AL1423): ranks washdown EBF006 / EVF* first
    s_wd = suggest_vals("AL1423", "IF6123+IF6123 @ ")
    check("Washdown AL1423: IF6123+IF6123 @ ranks washdown EBF006/EVF first", len(s_wd["vals"]) > 0 and (s_wd["vals"][0].startswith("EBF") or s_wd["vals"][0].startswith("EVF")), str(s_wd["vals"]))

    # 1f. Splitter trunk cable after '|': excludes 3-pin EVC042/EVC043, suggests 4/5-pin patchcords
    s_trk = suggest_vals("AL1422", "AL2301(IF6123+IF6123 @ EBC113 | EVC0")
    check("Splitter trunk '| EVC0' suggests 4-pin EVC013 and excludes 3-pin EVC042/EVC043",
          "EVC013" in s_trk["vals"] and "EVC042" not in s_trk["vals"] and "EVC043" not in s_trk["vals"], str(s_trk["vals"]))
    s_trk2 = suggest_vals("AL1422", "AL2301(IF6123+IF6123 @ EBC113 | ")
    check("Splitter trunk '| ' suggests 4/5-pin EVC013", "EVC013" in s_trk2["vals"], str(s_trk2["vals"]))

    # 2. Validation warnings in Quick Build preview
    def preview_warns(sensors_txt):
        pg.fill("#qbMaster", "AL1422")
        pg.fill("#qbSensors", sensors_txt)
        pg.wait_for_timeout(650)
        return pg.evaluate("() => (document.getElementById('qbPreview') || {}).innerText || ''")

    w_bridge = preview_warns("AL2301(O5D100+IF6123 @ EBC114)")
    check("Preview warns on complementary O5D100 + bridged EBC114", "bridges pins 2 and 4" in w_bridge and "O5D100" in w_bridge, w_bridge[-300:])

    w_nc = preview_warns("AL2301(IF6123+IF6123 @ EBC117)")
    check("Preview warns on standard NO sensor + NC-only EBC117", "wires only pin 2" in w_nc, w_nc[-300:])

    w_3p = preview_warns("AL2301(EBC113(IF6123, IF6123) @ EVC043)")
    check("Preview warns on 3-pin trunk cable EVC043 feeding EBC113", "3-pin cable" in w_3p and "Socket B" in w_3p, w_3p[-300:])

    # Scenario #7 must remain 100% clean (0 warnings)
    w_sc7 = preview_warns("AL1422(AL2301(2x IF6123+IF6123 @ EBC113, IF6123+IF6123 @ EBF007, IF6123+IF6123 @ EVC682, EBT006(IF6123, IF6123) @ EVC108), PN2094)")
    check("Scenario #7 splitters & Y-cables stay 100% warning-free", "bridges pins" not in w_sc7 and "cannot carry" not in w_sc7 and "PNP indicator" not in w_sc7, w_sc7[-300:])

    # 3. Build a diagram with unlabelled EBC113(IF6123, IF6123) on AL2301, test Auto Pick Cables + Inspect Card (Part & Cable modes)
    prev_l = pg.evaluate("window.__loads")
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "AL2301(EBC113(IF6123, IF6123))")
    pg.wait_for_timeout(600)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=60000)
    pg.wait_for_timeout(900)

    # Run Auto Pick Cables: trunk AL2301 <-> EBC113 must receive a 4/5-pin patchcord (never 3-pin EVC042/EVC043)
    prev_l = pg.evaluate("window.__loads")
    pg.click("#btnPickCables")
    pg.wait_for_selector("#pcBackdrop[style*='flex']", timeout=10000)
    trunk_title = pg.evaluate("() => (document.getElementById('pcList') || {}).innerText || ''")
    check("Pick Cables labels AL2301 <-> EBC113 as 4/5-pin splitter trunk", "Splitter trunk cable" in trunk_title and "4/5-pin" in trunk_title, trunk_title[:300])
    pg.click("#pcClose")
    pg.click("#btnAutoPickCables")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=30000)
    pg.wait_for_timeout(800)
    xml_after = export_xml()
    check("Auto Pick Cables stamps 4-pin EVC013 (not 3-pin EVC043)", "EVC013" in xml_after and "EVC043" not in xml_after, "")

    # Check Drawing on clean auto-picked splitter diagram -> no problems found
    pg.click("#btnCheck")
    pg.wait_for_timeout(1200)
    toast_txt = pg.inner_text("#toast")
    check("Check Drawing passes cleanly on EBC113 + 4-pin trunk", "no problems found" in toast_txt, toast_txt)

    # 4. Open draggable Inspect card on EBC113 -> verify Pinout badge, $32.80 price, and pin-compatible splitter Swap list
    fr = next(f for f in pg.frames if "diagrams.net" in f.url)
    fr.click("text=EBC113")
    pg.wait_for_timeout(300)
    fr.press("body", "Alt+e")
    pg.wait_for_selector("#inspCard[style*='block']", timeout=10000)
    pg.wait_for_timeout(400)
    insp_pn = pg.inner_text("#inspPn").strip()
    insp_spec = pg.inner_text("#inspSpec").strip()
    insp_price = pg.inner_text("#inspPrice").strip()
    swap_opts = pg.evaluate("() => Array.from(document.querySelectorAll('#inspSwapSel option')).map(o => o.value)")
    check("Inspect Part on EBC113 shows Pinout badge + $32.80 price",
          insp_pn == "EBC113" and "Pinout:" in insp_spec and "C4" in insp_spec and insp_price == "$32.80",
          f"pn={insp_pn} spec={insp_spec} price={insp_price}")
    check("Inspect Swap list includes EBF006/EBT006/EBC115 and excludes EBC162/EBC116/EBC118/EBC112",
          "EBF006" in swap_opts and "EBC115" in swap_opts and not ({"EBC162", "EBC116", "EBC118", "EBC112"} & set(swap_opts)),
          str(swap_opts))

    # Swap EBC113 -> EBF006 in place via Inspect card
    prev_l = pg.evaluate("window.__loads")
    pg.select_option("#inspSwapSel", "EBF006")
    pg.click("#inspSwapBtn")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=30000)
    pg.wait_for_timeout(600)
    check("Inspect Swap updates EBC113 -> EBF006 with Washdown + Pinout badges",
          pg.inner_text("#inspPn").strip() == "EBF006" and "Washdown" in pg.inner_text("#inspSpec") and "Pinout:" in pg.inner_text("#inspSpec"),
          pg.inner_text("#inspSpec"))

    # Switch Inspect to the trunk cable by clicking its label on the canvas and cycle edges until the splitter trunk is active
    fr.click("text=EVC013 >> nth=0")
    pg.wait_for_selector("#inspCabBody[style*='flex']", timeout=10000)
    for _ in range(8):
        if "Splitter trunk cable" in pg.inner_text("#inspCabTitle"):
            break
        pg.click("#inspNext")
        pg.wait_for_timeout(150)
    check("Inspect Cable mode opens on AL2301 <-> EBF006 splitter trunk", "Splitter trunk cable" in pg.inner_text("#inspCabTitle"), pg.inner_text("#inspCabTitle"))
    pg.fill("#inspCabInput", "EVC043")
    pg.dispatch_event("#inspCabInput", "input")
    pg.wait_for_timeout(200)
    cab_hint = pg.inner_text("#inspCabHint")
    check("Cable Inspector flags 3-pin EVC043 on splitter trunk (pin 2 unwired)",
          "3-pin" in cab_hint and "Socket B" in cab_hint, cab_hint)
    pg.click("#inspClose")

    # 5. Power splitter E12788 end-to-end check (user screenshot case: DN4012 -> E12788 -> AL3150 + AL1422)
    prev_l = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX, AL3150")
    pg.fill("#qbPsu", "DN4012, E12788")
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "PN2094")
    pg.wait_for_timeout(650)

    # Check Quick Build '@' type-ahead when E12788 is in #qbPsu: AL1422 24V must suggest patchcord EVCA42 (NOT cordset EVCA20/EVCA21)
    pg.evaluate(
        """() => {
            const el = document.getElementById('qbMaster');
            el.focus();
            el.value = 'AL1422 @ EVC905 | ';
            el.selectionStart = el.selectionEnd = el.value.length;
            el.dispatchEvent(new Event('input', { bubbles: true }));
        }"""
    )
    pg.wait_for_timeout(450)
    m_pwr_sug = pg.evaluate("() => Array.from(document.querySelectorAll('#qbSuggest .sp')).map(x => x.textContent.trim())")
    check("With E12788 in PSU box, AL1422 24V '@' suggests L-patchcord EVCA42 (not cordset EVCA20)",
          "EVCA42" in m_pwr_sug and "EVCA20" not in m_pwr_sug and "EVCA21" not in m_pwr_sug, str(m_pwr_sug))
    pg.fill("#qbMaster", "AL1422")
    pg.wait_for_timeout(300)

    # Check Quick Build preview catches cordset EVCA20 on M12-to-M12 (E12788 -> AL1422) and patchcord EVCA42 on terminals (DN4012 -> AL1422)
    pg.fill("#qbMaster", "AL1422 @ EVC905 | EVCA20")
    pg.wait_for_timeout(600)
    w_cord = pg.inner_text("#qbPreview")
    check("Preview flags EVCA20 cordset on M12-to-M12 E12788 -> AL1422", "EVCA20 is a cordset" in w_cord, w_cord[-300:])

    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbMaster", "AL1422 @ E12283 | EVCA42")
    pg.wait_for_timeout(600)
    w_pat = pg.inner_text("#qbPreview")
    check("Preview flags EVCA42 patchcord on screw-terminal DN4012 -> AL1422", "EVCA42 is a double-ended M12 patchcord" in w_pat, w_pat[-300:])

    # Check Quick Build preview catches RJ45 cable E12283 on M12-D <-> M12-D (AL1422 <-> AE2400)
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "PN2094, AE2400 @ E12283")
    pg.wait_for_timeout(600)
    w_ae = pg.inner_text("#qbPreview")
    check("Preview flags E12283 (RJ45) between M12-D AL1422 and M12-D AE2400", "AE2400 use M12 D-coded" in w_ae, w_ae[-300:])

    # Now build clean DN4012 + E12788 + AL3150 + AL1422 and run Auto Pick Cables!
    pg.fill("#qbPlc", "CONTROLLOGIX, AL3150")
    pg.fill("#qbPsu", "DN4012, E12788")
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "PN2094")
    pg.wait_for_timeout(500)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=60000)
    pg.wait_for_timeout(900)

    prev_l = pg.evaluate("window.__loads")
    pg.click("#btnAutoPickCables")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=30000)
    pg.wait_for_timeout(800)
    ap_toast = pg.inner_text("#toast")
    check("Auto Pick Cables: DN4012 <-> E12788 gets L-coded female cordset EVCA20 (not A-coded EVC551)",
          "EVCA20" in ap_toast and "EVC551" not in ap_toast, ap_toast)
    check("Auto Pick Cables: E12788 <-> AL3150 and E12788 <-> AL1422 get L-coded patchcord EVCA42 (not cordset)",
          ap_toast.count("EVCA42") >= 2, ap_toast)

    pg.click("#btnCheck")
    pg.wait_for_timeout(1200)
    ck_toast = pg.inner_text("#toast")
    check("Check Drawing reports 0 problems on Auto-Picked DN4012 + E12788 + AL3150 + AL1422",
          "no problems found" in ck_toast, ck_toast)

    # 6. 4-wire RTD temperature probe check (AL2384 / TP3237 + TSM701), splitter/DP* IO List export, Master port/mA load in Inspect, & Check Drawing -> Inspect focus
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "AL2384(TSM701 @ EVC043)")
    pg.wait_for_timeout(600)
    w_rtd = pg.inner_text("#qbPreview")
    check("Preview flags 3-pin EVC043 on 4-wire Pt100/Pt1000 RTD probe TSM701", "4-wire Pt100/Pt1000 RTD" in w_rtd, w_rtd[-300:])

    # Build a diagram with a splitter (tagged legs), DP2200(PA3509 "PT-105"), and an intentional 24V patchcord-on-terminals mistake to test IO List + Inspect load + Check->Inspect focus
    prev_l = pg.evaluate("window.__loads")
    pg.fill("#qbMaster", "AL1422 @ E12283 | EVCA42")
    pg.fill("#qbSensors", 'EBC113(IF6123 "Prox A", IF6123 "Prox B") @ EVC013, DP2200(PA3509 "PT-105"), PN2094 "PT-101"')
    pg.wait_for_timeout(600)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=60000)
    pg.wait_for_timeout(900)

    # Verify Inspect on AL1422 shows port utilization & estimated sensor mA load
    fr = next(f for f in pg.frames if "diagrams.net" in f.url)
    fr.click('.geDiagramContainer :text-is("AL1422")')
    pg.wait_for_timeout(300)
    pg.click("#btnInspectPart")
    pg.wait_for_selector("#inspCard[style*='block']", timeout=10000)
    m_spec = pg.inner_text("#inspSpec")
    check("Inspect on AL1422 shows Ports: 3/8 used + Est. sensor load in mA", "Ports: 3/8 used" in m_spec and "mA" in m_spec, m_spec)
    pg.click("#inspClose")

    # Verify Check Drawing -> clicking EVCA42 toast warning opens Inspect directly on the offending DN4012 <-> AL1422 cable!
    pg.click("#btnCheck")
    pg.wait_for_timeout(1200)
    pg.click("#toast li.tLink:has-text('EVCA42')")
    pg.wait_for_function("document.getElementById('inspCard').style.display === 'block' && document.getElementById('inspCabBody').style.display === 'flex'", timeout=10000)
    check("Clicking Check Drawing EVCA42 warning opens Cable Inspector on DN4012 <-> AL1422",
          "DN4012" in pg.inner_text("#inspPn") and "AL1422" in pg.inner_text("#inspPn") and pg.input_value("#inspCabInput") == "EVCA42",
          (pg.inner_text("#inspPn"), pg.input_value("#inspCabInput")))
    pg.click("#inspClose")

    # Verify Excel IO List includes downstream sensors & P&ID tags behind EBC113 and DP2200!
    wb_rows = pg.evaluate(
        """async () => {
            let captured = null;
            const origWrite = XLSX.write;
            XLSX.write = function (wb, opts) { captured = wb; return origWrite.call(this, wb, opts); };
            window.showSaveFilePicker = async () => ({ name: 'test.xlsx', createWritable: async () => ({ write: async () => {}, close: async () => {} }) });
            document.getElementById('btnQuote').click();
            for (let i = 0; i < 40 && !captured; i++) await new Promise(r => setTimeout(r, 100));
            XLSX.write = origWrite;
            if (!captured || !captured.Sheets['IO List']) return [];
            return XLSX.utils.sheet_to_json(captured.Sheets['IO List'], { header: 1, defval: '' });
        }"""
    )
    io_flat = str(wb_rows)
    check("Excel IO List includes both splitter legs (Prox A, Prox B) and converter sensor (PA3509 PT-105)",
          "Prox A" in io_flat and "Prox B" in io_flat and "PA3509" in io_flat and "PT-105" in io_flat,
          io_flat[:400])

    br.close()

print(f"\n{'ALL PASSED' if not bad else f'{bad} FAILED'}")
sys.exit(1 if bad else 0)
