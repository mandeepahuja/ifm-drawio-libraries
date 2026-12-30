"""Live Helper card (powered by draw.io autosave) against the real draw.io editor.

Purpose: verify that as a drawing changes:
  - an unlabelled 24 V cable between DN4237 and AL1422 pops up L-coded patchcords
  - clicking a suggested cable writes its part number onto the cable in draw.io
  - an unlabelled cable between AL1422 and PN2094 pops up A-coded patchcords
  - a family shape (AL14x2) pops up a button that opens Search Parts pre-filled with AL14
  - Live tips toggle hides and re-enables suggestions
Tested: python check_helper.py [page.html]   (default quote-editor-beta.html)
On: Windows, Microsoft Edge through Playwright (visible window).
Tests: this file is the test; exit 1 on any failure.
Source: real embed.diagrams.net editor with local repo JSON files.
Limits: tests the beta Live Helper card; does not alter live files.
"""
import re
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


def dev(i, label, x, y, w, h):
    return (f'<mxCell id="{i}" value="{label}" style="shape=image;html=1;aspect=fixed;image=data:image/png,iVBORw0KGgo=;" '
            f'vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')


def edge(i, s, t, color):
    return (f'<mxCell id="{i}" value="" style="edgeStyle=orthogonalEdgeStyle;html=1;endArrow=none;strokeColor={color};strokeWidth=4;" '
            f'edge="1" parent="1" source="{s}" target="{t}"><mxGeometry relative="1" as="geometry"/></mxCell>')


def wrap(body):
    return (f'<mxfile host="app.diagrams.net"><diagram id="pg1" name="Page-1">'
            f'<mxGraphModel dx="800" dy="600" page="1" pageWidth="1280" pageHeight="720">'
            f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}</root></mxGraphModel></diagram></mxfile>')


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=False)
    pg = br.new_page(viewport={"width": 1400, "height": 900})

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("  function hideToast()",
                          "  window.__post = function (m) { post(m); };\n"
                          "  window.__load = function (x) { loadDiagramIntoEditor(x, 'test'); };\n"
                          "  window.__helper = function (x) { helperXml = x; runHelper(x); };\n"
                          "  window.__probeLink = function (a, b, col, h) { return Promise.all([fetchCatalogIndex(), fetchCablesIndex()]).then(function () { var sp = helperCableSpec(a, b, col), pk = helperPickCables(cablesCache, sp, h == null ? '2m' : h, 1)[0]; return { title: sp.title, skipAuto: !!sp.skipAuto, pick: pk ? pk[0] : '', desc: pk ? pk[1] : '' }; }); };\n"
                          "  function hideToast()", 1)
            b = b.replace("if (evt.origin !== editorOrigin) return;",
                          "if (evt.origin !== editorOrigin) return; "
                          "try { var __m = JSON.parse(evt.data); if (__m.event === 'load') window.__loads = (window.__loads || 0) + 1; "
                          "if (window.__probe && __m.event === 'export') { window.__exp = __m.xml; return; } } catch (e) {}", 1)
            return route.fulfill(body=b, content_type="text/html")
        if u.netloc == HOST and n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        route.continue_()

    pg.route("**/*", local)
    pg.add_init_script("try { localStorage.setItem('ifm_whatsnew_seen', 'x'); localStorage.removeItem('ifm_live_tips'); } catch (e) {}")
    pg.goto(f"https://{HOST}/ifm-drawio-libraries/{PAGE}")
    pg.wait_for_function("window.__loads >= 1", timeout=90000)
    if pg.is_visible("#qbTipLater"):
        pg.click("#qbTipLater")

    def export():
        pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
        pg.wait_for_function("window.__exp", timeout=30000)
        x = pg.evaluate("window.__exp")
        pg.evaluate("window.__probe = false")
        return x

    # 1. DN4237 + AL1422 unlabelled 24 V edge -> L-coded patchcords
    xml1 = wrap(dev("p1", "DN4237", 80, 260, 94, 110) + dev("m1", "AL1422", 320, 140, 70, 240) + edge("e1", "p1", "m1", "#FF0000"))
    pg.evaluate("x => window.__load(x)", xml1)
    pg.wait_for_function("window.__loads >= 2", timeout=60000)
    pg.wait_for_timeout(1200)
    pg.evaluate("x => window.__helper(x)", xml1)
    pg.wait_for_function("document.getElementById('helperCard').style.display === 'block'", timeout=15000)
    title = pg.inner_text("#helperTitle")
    pns = pg.evaluate("Array.from(document.querySelectorAll('#helperBtns .hPn')).map(e => e.textContent)")
    metas = pg.evaluate("Array.from(document.querySelectorAll('#helperBtns .hMeta')).map(e => e.textContent)")
    check("DN4237 <-> AL1422: suggests L-coded patchcord (2m/5m/10m)", "L-coded patchcord" in title and len(pns) == 3 and all(any(k in m for k in ("2 m", "5 m", "10 m")) for m in metas), (title, pns, metas))
    check("Live Helper shows custom cable input box", pg.is_visible("#helperInput") and pg.is_visible("#helperApply"))
    print("  suggested:", list(zip(pns, metas)))

    # 2. Clicking the first suggestion writes its part number onto edge e1 in draw.io
    chosen = pns[0]
    pg.click("#helperBtns .hOpt >> nth=0")
    pg.wait_for_timeout(1500)
    out = export()
    m = re.search(r'<(?:UserObject|mxCell)\b[^>]*\b(?:value|label)="' + re.escape(chosen) + r'"[^>]*>', out)
    check(f"clicking {chosen} labels edge e1 in draw.io", bool(m) and 'id="e1"' in m.group(0), out[:400])

    # 3. AL1422 + PN2094 cable with hint "5m" -> suggests 5 m A-coded patchcords and replaces the hint visibly
    xml2 = wrap(dev("m1", "AL1422", 320, 140, 70, 240) + dev("s1", "PN2094", 540, 260, 40, 100) +
                '<mxCell id="e2" value="5m" style="edgeStyle=orthogonalEdgeStyle;html=1;endArrow=none;strokeColor=#2E2E2E;strokeWidth=4;" edge="1" parent="1" source="m1" target="s1"><mxGeometry relative="1" as="geometry"/></mxCell>')
    pg.evaluate("x => window.__load(x)", xml2)
    pg.wait_for_function("window.__loads >= 3", timeout=60000)
    pg.wait_for_timeout(1200)
    pg.evaluate("x => window.__helper(x)", xml2)
    pg.wait_for_timeout(1000)
    title2 = pg.inner_text("#helperTitle")
    pns2 = pg.evaluate("Array.from(document.querySelectorAll('#helperBtns .hPn')).map(e => e.textContent)")
    metas2 = pg.evaluate("Array.from(document.querySelectorAll('#helperBtns .hMeta')).map(e => e.textContent)")
    check("AL1422 <-> PN2094 hint '5m': suggests 5 m A-coded patchcords", "A-coded" in title2 and "5m" in title2 and len(pns2) >= 1 and all("5 m" in m and "5 m 5 m" not in m for m in metas2), (title2, pns2, metas2))
    print("  hint 5m suggested:", pns2)
    # Test typing a custom cable directly inside the Live Helper popup and clicking Apply
    pg.fill("#helperInput", "EVC108")
    pg.click("#helperApply")
    pg.wait_for_timeout(1800)
    fr_h = next(f for f in pg.frames if "diagrams.net" in f.url)
    vis_h = fr_h.evaluate("Array.from(document.querySelectorAll('.geDiagramContainer foreignObject, .geDiagramContainer text')).map(e => e.textContent.trim()).filter(Boolean)")
    check("Live Helper custom input applies EVC108 visibly in draw.io", "EVC108" in vis_h, vis_h)

    # 4. Family shape AL14x2 -> Search AL14 button opens Search Parts in Replace mode; clicking replaces f1 in place
    xml3 = wrap(dev("f1", "AL14x2", 300, 200, 70, 240))
    pg.evaluate("x => window.__load(x)", xml3)
    pg.wait_for_function("window.__loads >= 4", timeout=60000)
    pg.wait_for_timeout(1200)
    pg.evaluate("x => window.__helper(x)", xml3)
    pg.wait_for_timeout(1000)
    title3 = pg.inner_text("#helperTitle")
    check("family shape AL14x2 detected", "AL14x2" in title3, title3)
    pg.click("#helperBtns .hOpt >> nth=0")
    pg.wait_for_timeout(1000)
    btn_txt = pg.evaluate("(document.querySelector('#partList .pRow .pAdd') || {}).textContent || ''")
    check("Search Parts opens pre-filled with AL14 in Replace mode", pg.is_visible("#partPanel") and pg.input_value("#partQuery") == "AL14" and btn_txt == "Replace", (pg.input_value("#partQuery"), btn_txt))
    chosen_pn = pg.evaluate("(document.querySelector('#partList .pRow .pPn') || {}).textContent || ''")
    pg.click("#partList .pRow >> nth=0")
    pg.wait_for_timeout(2000)
    rep_xml = export()
    verts = [t for t in re.findall(r'<mxCell\b[^>]*>', rep_xml) if 'vertex="1"' in t]
    fr = next(f for f in pg.frames if "diagrams.net" in f.url)
    vis = fr.evaluate("Array.from(document.querySelectorAll('.geDiagramContainer foreignObject, .geDiagramContainer text')).map(e => e.textContent.trim()).filter(Boolean)")
    check(f"replacing AL14x2 with {chosen_pn} keeps 1 cell in place", len(verts) == 1 and f'value="{chosen_pn}"' in verts[0] and 'AL14x2' not in rep_xml and chosen_pn in vis, (len(verts), verts, vis))

    # 5. Pick Cables modal: searchable text inputs, preset length, custom typed cable, skips valid wirable combo
    wirable_edge = '<mxCell id="ew" value="EVC810&lt;br&gt;E11686 (12 m)&lt;br&gt;EVC812" style="edgeStyle=orthogonalEdgeStyle;html=1;endArrow=none;strokeColor=#2E2E2E;strokeWidth=4;" edge="1" parent="1" source="m1" target="s2"><mxGeometry relative="1" as="geometry"/></mxCell>'
    xml4 = wrap(dev("p1", "DN4237", 80, 260, 94, 110) + dev("m1", "AL1422", 320, 140, 70, 240) + dev("s1", "PN2094", 540, 260, 40, 100) + dev("s2", "O6D100", 540, 420, 50, 100) +
                edge("e1", "p1", "m1", "#FF0000") + edge("e2", "m1", "s1", "#2E2E2E") + wirable_edge)
    pg.evaluate("x => window.__load(x)", xml4)
    pg.wait_for_function("window.__loads >= 6", timeout=60000)
    pg.wait_for_timeout(1200)
    pg.click("#btnPickCables")
    pg.wait_for_function("document.getElementById('pcBackdrop').style.display === 'flex'", timeout=15000)
    row_count = pg.evaluate("document.querySelectorAll('#pcList .pcRow').length")
    check("Pick Cables lists 2 unlabelled cables and skips valid wirable combo", row_count == 2, row_count)
    pg.click("#pcModal .pcDef button[data-len='2']")
    chosen_vals = pg.evaluate("Array.from(document.querySelectorAll('#pcList input[type=\"text\"]')).map(i => i.value)")
    check("Pick Cables '2 m' preset fills 2 m cables", all(bool(v) for v in chosen_vals), chosen_vals)
    # Per-row length controls: set row 1 to 10 m using its own button (row 0 stays 2 m)
    pg.click("#pcList .pcRow >> nth=1 >> .pcLenCol button[data-rlen='10']")
    pg.wait_for_timeout(300)
    r0_len_on = pg.evaluate("document.querySelectorAll('#pcList .pcRow')[0].querySelector('button[data-rlen=\"2\"]').classList.contains('on')")
    r1_len_on = pg.evaluate("document.querySelectorAll('#pcList .pcRow')[1].querySelector('button[data-rlen=\"10\"]').classList.contains('on')")
    r1_hint = pg.inner_text("#pcList .pcRow >> nth=1 >> .pcHint")
    check("Pick Cables per-row 10 m sets only row 1 (row 0 stays 2 m)", r0_len_on and r1_len_on and "10 m" in r1_hint, (r0_len_on, r1_len_on, r1_hint))
    # Per-row More dropdown: pick 15 m for row 1
    pg.select_option("#pcList .pcRow >> nth=1 >> .pcLenCol select", "15")
    pg.wait_for_timeout(300)
    r1_hint_15 = pg.inner_text("#pcList .pcRow >> nth=1 >> .pcHint")
    check("Pick Cables per-row More dropdown picks 15 m for row 1", "15 m" in r1_hint_15, r1_hint_15)
    # Type a custom cable part number directly in row 2
    pg.fill("#pcList .pcRow >> nth=1 >> input[type='text']", "EVC014")
    chosen_vals = pg.evaluate("Array.from(document.querySelectorAll('#pcList input[type=\"text\"]')).map(i => i.value)")
    check("Pick Cables accepts custom typed cable EVC014", chosen_vals[1] == "EVC014", chosen_vals)
    pg.click("#pcApply")
    pg.wait_for_timeout(2000)
    fr2 = next(f for f in pg.frames if "diagrams.net" in f.url)
    vis2 = fr2.evaluate("Array.from(document.querySelectorAll('.geDiagramContainer foreignObject, .geDiagramContainer text')).map(e => e.textContent.trim()).filter(Boolean)")
    check("Pick Cables applies both labels visibly in draw.io", all(v in vis2 for v in chosen_vals), (chosen_vals, vis2))
    print("  Pick Cables applied:", chosen_vals)

    # 6. Pick Cables when EVERY cable is already labelled: auto-opens "All cables" tab, filters by Environment/Jacket/device, edits existing cable
    pg.click("#btnPickCables")
    pg.wait_for_function("document.getElementById('pcBackdrop').style.display === 'flex'", timeout=15000)
    all_tab_on = pg.evaluate("document.getElementById('pcTabAll').classList.contains('on')")
    all_count = pg.evaluate("document.querySelectorAll('#pcList .pcRow').length")
    check("Pick Cables auto-opens 'All cables' when everything is labelled", all_tab_on and all_count == 3, (all_tab_on, all_count))
    # Filter by device name "PN2094" -> narrows to 1 row
    pg.fill("#pcSearch", "PN2094")
    pn_rows = pg.evaluate("document.querySelectorAll('#pcList .pcRow').length")
    check("Pick Cables search narrows to PN2094 cable", pn_rows == 1, pn_rows)
    # Apply Washdown / 316L + 5 m filter -> updates PN2094 cable to a washdown 5 m cable
    pg.select_option("#pcEnv", "w")
    pg.click("#pcModal .pcDef button[data-len='5']")
    pg.wait_for_timeout(400)
    wd_val = pg.input_value("#pcList .pcRow >> nth=0 >> input[type='text']")
    wd_hint = pg.inner_text("#pcList .pcRow >> nth=0 >> .pcHint")
    check("Pick Cables Washdown/316L + 5 m picks a washdown 5 m cable", bool(wd_val) and "Washdown" in wd_hint and "5 m" in wd_hint, (wd_val, wd_hint))
    pg.click("#pcApply")
    pg.wait_for_timeout(2000)
    fr_ed = next(f for f in pg.frames if "diagrams.net" in f.url)
    vis_ed = fr_ed.evaluate("Array.from(document.querySelectorAll('.geDiagramContainer foreignObject, .geDiagramContainer text')).map(e => e.textContent.trim()).filter(Boolean)")
    check("Pick Cables swaps existing PN2094 cable visibly in draw.io", wd_val in vis_ed and "EVC014" not in vis_ed, (wd_val, vis_ed))
    # Reset filters so subsequent checks start fresh
    pg.evaluate("document.getElementById('pcEnv').value='auto'; document.getElementById('pcJacket').value=''; document.getElementById('pcDrag').checked=false; document.getElementById('pcShield').checked=false; document.getElementById('pcSiFree').checked=false; document.getElementById('pcSearch').value='';")

    # 7. Auto Pick Cables button: separate from Auto-Wire, picks matching cables and keeps valid wirable combo
    prev_l = pg.evaluate("window.__loads")
    pg.evaluate("x => window.__load(x)", xml4)
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=60000)
    pg.wait_for_timeout(1200)
    pg.click("#btnAutoPickCables")
    pg.wait_for_timeout(2000)
    fr3 = next(f for f in pg.frames if "diagrams.net" in f.url)
    vis3 = fr3.evaluate("Array.from(document.querySelectorAll('.geDiagramContainer foreignObject, .geDiagramContainer text')).map(e => e.textContent.trim()).filter(Boolean)")
    tmsg = pg.inner_text("#toast") if pg.is_visible("#toast") else ""
    check("Auto Pick Cables labels both unlabelled cables visibly & keeps wirable combo",
          "EVCA42" in vis3 and "EVC013" in vis3 and any("EVC810" in t for t in vis3) and "Auto-picked 2 cables" in tmsg,
          (vis3, tmsg))
    print("  Auto Pick toast:", tmsg.replace("\n", " | ").replace("\u2194", "<->").replace("\u2192", "->").replace("\u00b7", "-"))
    # Verify native draw.io hover tooltip (<UserObject tooltip="...">) was written on labelled cables
    tip_xml = export()
    check("labelled cable EVC013 has native draw.io tooltip with description, specs & price",
          "<UserObject" in tip_xml and 'label="EVC013"' in tip_xml and "tooltip=" in tip_xml and "2 m PUR-Cable" in tip_xml and "US list:" in tip_xml,
          tip_xml[:500])

    # 8. Combo cable in Pick Cables & Live Helper: inline Combo builder + "+" saved as "<br>" (one part per line for quote/Check Drawing/Auto-Wire)
    prev_l2 = pg.evaluate("window.__loads")
    pg.evaluate("x => window.__load(x)", xml4)
    pg.wait_for_function("window.__loads > %d" % prev_l2, timeout=60000)
    pg.wait_for_timeout(1000)
    pg.click("#btnPickCables")
    pg.wait_for_function("document.getElementById('pcBackdrop').style.display === 'flex'", timeout=15000)
    pg.click("#pcList .pcRow >> nth=1 >> .pcComboBtn")
    pg.wait_for_selector("#pcList .pcCombo")
    pg.select_option("#pcList .pcCombo select >> nth=1", "E11686")
    pg.fill("#pcList .pcCombo input[type='number']", "12")
    pg.click("#pcList .pcCombo button:has-text('Use combo')")
    combo_val = pg.input_value("#pcList .pcRow >> nth=1 >> input[type='text']")
    check("Pick Cables Combo builder populates + combo with bulk length", " + E11686 12 m" in combo_val, combo_val)
    # Explicitly type EVC810 + E11686 12 m + EVC812 and apply
    pg.fill("#pcList .pcRow >> nth=1 >> input[type='text']", "EVC810 + E11686 12 m + EVC812")
    pg.click("#pcApply")
    pg.wait_for_timeout(2000)
    combo_xml = export()
    check("Pick Cables saves + combo as multi-line <br> (EVC810 / E11686 (12 m) / EVC812) with tooltip",
          "EVC810&lt;br&gt;E11686 (12 m)&lt;br&gt;EVC812" in combo_xml and "E11686" in combo_xml and "EVC812" in combo_xml,
          combo_xml[:600])

    # 9. Holistic endpoint-to-endpoint cable rules across the catalog
    holistic = pg.evaluate("""async () => {
      var top = window.__probeLink;
      return {
        a_to_l: await top("DN4217", "AL1590", "#FF0000", "2m"),
        a_to_l_1m: await top("DN4217", "AL1590", "#FF0000", "1m"),
        l_to_a: await top("DN4237", "AL1340", "#FF0000", "2m"),
        a_to_t: await top("DN4217", "AL1020", "#FF0000", "2m"),
        l_to_term: await top("DN4237", "AL1921", "#FF0000", "5m"),
        term_to_a: await top("DN4012", "AL1122", "#FF0000", "2m"),
        term_to_term: await top("DN4012", "AL1921", "#FF0000", "5m"),
        eth_d_rj: await top("CONTROLLOGIX", "AL1422", "#5FB98E", "2m"),
        eth_rj_rj: await top("CONTROLLOGIX", "AL1921", "#5FB98E", "2m"),
        eth_d_d: await top("AL3050", "AL1422", "#5FB98E", "2m"),
        psu_iol: await top("AL1422", "DN4237", "#2E2E2E", "2m"),
        cr_amp_m12: await top("DN4218", "CR1204", "#FF0000", ""),
        cr_amp_term: await top("DN4012", "CR1204", "#FF0000", ""),
        m8_hub: await top("AL2410", "IF6123", "#1F6FD1", "2m"),
        rs485: await top("RTU-GW", "PAC3200", "#7C3AED", "")
      };
    }""")
    check("DN4217 (A) <-> AL1590 (L) 2 m picks A-plug cordset + E12672 (L-socket wirable)",
          "A-coded male plug on DN4217" in holistic["a_to_l"]["title"] and "+ E12672" in holistic["a_to_l"]["pick"] and "EVCA42" not in holistic["a_to_l"]["pick"],
          holistic["a_to_l"])
    check("DN4217 (A) <-> AL1590 (L) 1 m picks 1 m A-plug cordset + E12672",
          "+ E12672" in holistic["a_to_l_1m"]["pick"], holistic["a_to_l_1m"])
    check("DN4237 (L) <-> AL1340 (A) picks E12673 (L-plug wirable) + A-socket cordset",
          holistic["l_to_a"]["pick"].startswith("E12673 + "), holistic["l_to_a"])
    check("DN4217 (A) <-> AL1020 (T) picks A-plug cordset + T-socket wirable",
          any(w in holistic["a_to_t"]["pick"] for w in ("E18520", "E12499")), holistic["a_to_t"])
    check("DN4237 (L) <-> AL1921 (terminals) builds E12673 + bulk 5 m",
          "E12673 + " in holistic["l_to_term"]["pick"] and "5 m" in holistic["l_to_term"]["pick"], holistic["l_to_term"])
    check("DN4012 (terminals) <-> AL1122 (A) picks female M12 socket cordset (never male plug/M8)",
          "socket" in holistic["term_to_a"]["desc"].lower() and "M12" in holistic["term_to_a"]["desc"], holistic["term_to_a"])
    check("DN4012 (terminals) <-> AL1921 (terminals) picks bulk wire",
          "5 m" in holistic["term_to_term"]["pick"], holistic["term_to_term"])
    check("CONTROLLOGIX <-> AL1422 picks M12 D-to-RJ45 (never RJ45-only EC2080)",
          holistic["eth_d_rj"]["pick"] != "EC2080" and "M12 / RJ45" in holistic["eth_d_rj"]["desc"] and "4p D" in holistic["eth_d_rj"]["desc"],
          holistic["eth_d_rj"])
    check("CONTROLLOGIX <-> AL1921 (both RJ45) picks RJ45-to-RJ45 EC2080",
          holistic["eth_rj_rj"]["pick"] == "EC2080", holistic["eth_rj_rj"])
    check("AL3050 <-> AL1422 (both M12 D) excludes M12/RJ45 cables",
          "RJ45" not in holistic["eth_d_d"]["desc"] and "4p D" in holistic["eth_d_d"]["desc"], holistic["eth_d_d"])
    check("AL1422 <-> DN4237 black IO-Link Com wire picks A-coded IO-Link patchcord",
          "A-coded" in holistic["psu_iol"]["title"] and "4p A" in holistic["psu_iol"]["desc"], holistic["psu_iol"])
    check("CR1204 display AMP power picks E70450 on M12 A-PSU and E70451 on terminal PSU",
          holistic["cr_amp_m12"]["pick"] == "E70450" and holistic["cr_amp_term"]["pick"] == "E70451",
          (holistic["cr_amp_m12"], holistic["cr_amp_term"]))
    check("AL2410 M8 hub picks M8 patchcord & RS-485 skips Auto Pick Cables",
          "M8" in holistic["m8_hub"]["desc"] and holistic["rs485"]["skipAuto"],
          (holistic["m8_hub"], holistic["rs485"]))

    # 10. UI check on DN4217 <-> AL1590 with wrong EVCA42: Pick Cables warns, Combo separates End 1 (A male plug) vs End 2 (L female socket) with no EC0456
    bad_al_edge = '<mxCell id="ep" value="EVCA42" style="edgeStyle=orthogonalEdgeStyle;html=1;endArrow=none;strokeColor=#FF0000;strokeWidth=4;" edge="1" parent="1" source="p1" target="m1"><mxGeometry relative="1" as="geometry"/></mxCell>'
    xml_mix = wrap(dev("p1", "DN4217", 80, 260, 94, 110) + dev("m1", "AL1590", 320, 140, 70, 240) + bad_al_edge)
    prev_l3 = pg.evaluate("window.__loads")
    pg.evaluate("x => window.__load(x)", xml_mix)
    pg.wait_for_function("window.__loads > %d" % prev_l3, timeout=60000)
    pg.wait_for_timeout(1000)
    pg.click("#btnPickCables")
    pg.wait_for_function("document.getElementById('pcBackdrop').style.display === 'flex'", timeout=15000)
    mix_kind = pg.inner_text("#pcList .pcRow >> nth=0 >> .pcKind")
    mix_warn = pg.inner_text("#pcList .pcRow >> nth=0 >> .pcHint")
    check("Pick Cables flags EVCA42 mismatch on DN4217 <-> AL1590",
          "A-coded male plug on DN4217" in mix_kind and "L-coded female socket on AL1590" in mix_kind and "Mismatch" in mix_warn,
          (mix_kind, mix_warn))
    pg.click("#pcList .pcRow >> nth=0 >> .pcComboBtn")
    pg.wait_for_selector("#pcList .pcCombo")
    combo_meta = pg.evaluate("""() => {
      var lbls = Array.from(document.querySelectorAll('#pcList .pcCombo label')).map(l => l.textContent);
      var s0 = Array.from(document.querySelectorAll('#pcList .pcCombo select')[0].options).map(o => o.value);
      var s1 = document.querySelectorAll('#pcList .pcCombo select')[1].value;
      var s2 = Array.from(document.querySelectorAll('#pcList .pcCombo select')[2].options).map(o => o.value);
      return { lbls: lbls, s0: s0, s1: s1, s2: s2 };
    }""")
    check("Combo on DN4217 <-> AL1590 separates End 1 (DN4217 A-male) & End 2 (AL1590 L-female) without EC0456",
          "DN4217 (A-coded male plug" in combo_meta["lbls"][0] and "AL1590 (L-coded female socket)" in combo_meta["lbls"][3]
          and "EVC816" in combo_meta["s0"] and "EC0456" not in combo_meta["s0"]
          and "E12672" in combo_meta["s2"] and "EC0456" not in combo_meta["s2"]
          and combo_meta["s1"] == "E11686",
          combo_meta)
    pg.click("#pcList .pcRow >> nth=0 >> .pcLenCol button[data-rlen='2']")
    pg.wait_for_timeout(300)
    fixed_val = pg.input_value("#pcList .pcRow >> nth=0 >> input[type='text']")
    fixed_hint = pg.inner_text("#pcList .pcRow >> nth=0 >> .pcHint")
    check("Clicking 2 m on DN4217 <-> AL1590 fills valid A+L combo and clears mismatch warning",
          "+ E12672" in fixed_val and "Mismatch" not in fixed_hint and "Combo (2/2 matched)" in fixed_hint,
          (fixed_val, fixed_hint))
    pg.click("#pcApply")
    pg.wait_for_timeout(1500)
    # Reopen Pick Cables on the saved <br> combo: must reload with " + " separator, "Combo (2/2 matched)" hint, and UserObject tooltip
    saved_mix_xml = export()
    check("Saved multi-part <br> combo carries UserObject hover tooltip for both parts",
          "<UserObject" in saved_mix_xml and "E12672" in saved_mix_xml and "tooltip=" in saved_mix_xml, saved_mix_xml[:500])
    pg.click("#btnPickCables")
    pg.wait_for_function("document.getElementById('pcBackdrop').style.display === 'flex'", timeout=15000)
    reloaded_val = pg.input_value("#pcList .pcRow >> nth=0 >> input[type='text']")
    reloaded_hint = pg.inner_text("#pcList .pcRow >> nth=0 >> .pcHint")
    check("Reopening Pick Cables on saved <br> combo formats input as 'A + B' with Combo (2/2 matched)",
          " + E12672" in reloaded_val and "Combo (2/2 matched)" in reloaded_hint,
          (reloaded_val, reloaded_hint))
    pg.click("#pcCancel")

    # 11. Live tips toggle off/on
    pg.click("#helperToggle")
    check("Live tips toggle turns off", "Off" in pg.inner_text("#helperToggle") and not pg.is_visible("#helperCard"))
    pg.click("#helperToggle")
    check("Live tips toggle turns back on", "On" in pg.inner_text("#helperToggle"))

    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
