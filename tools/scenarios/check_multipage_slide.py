"""Purpose: Verify that Page 1 and every subsequently added page (+ Insert page, Page 3+, Quick Build on Page 2, and + on imported files) open with 16:9 PowerPoint slide setup (1280x720) fitted to the viewport.
Tested: desk
On: Windows, Microsoft Edge via Playwright against live embed.diagrams.net, Python 3.11, 2026-12-29
Tests: tools/scenarios/check_multipage_slide.py
Source: own work (quote-editor-beta.html / quote-editor.html buildEditorConfig pageFormat + handleNewlyInsertedPages)
Limits: requires internet access to load embed.diagrams.net iframe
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
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("  function hideToast()",
                          "  window.__post = function (m) { post(m); };\n"
                          "  window.__load = function (x) { loadDiagramIntoEditor(x, 'test'); };\n"
                          "  function hideToast()", 1)
            b = b.replace("if (evt.origin !== editorOrigin) return;",
                          "if (evt.origin !== editorOrigin) return; "
                          "try { var __m = JSON.parse(evt.data); "
                          "if (__m.event === 'load') window.__loads = (window.__loads || 0) + 1; "
                          "if (window.__probe && __m.event === 'export') { window.__exp = __m; return; } } catch (e) {}", 1)
            return route.fulfill(body=b, content_type="text/html")
        if u.netloc == HOST and n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        route.continue_()

    pg.route("**/*", local)
    pg.add_init_script("try { localStorage.setItem('ifm_whatsnew_seen', 'x'); } catch (e) {}")
    pg.goto(f"https://{HOST}/ifm-drawio-libraries/{PAGE}")
    pg.wait_for_function("window.__loads >= 1", timeout=90000)
    pg.wait_for_timeout(900)

    fr = next(f for f in pg.frames if "diagrams.net" in f.url)

    def export_xml():
        pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
        pg.wait_for_function("window.__exp", timeout=20000)
        res = pg.evaluate("window.__exp")
        pg.evaluate("window.__probe = false")
        return res

    def page_models(xml):
        out = []
        for d in re.findall(r"<diagram[^>]*>.*?</diagram>", xml, re.S):
            gm = re.search(r"<mxGraphModel([^>]*)>", d)
            attrs = gm.group(1) if gm else ""
            pw_m = re.search(r'pageWidth="(\d+(?:\.\d+)?)"', attrs)
            ph_m = re.search(r'pageHeight="(\d+(?:\.\d+)?)"', attrs)
            pv_m = re.search(r'page="(\d+)"', attrs)
            out.append((
                float(pw_m.group(1)) if pw_m else 0,
                float(ph_m.group(1)) if ph_m else 0,
                pv_m.group(1) if pv_m else ""
            ))
        return out

    def slide_fits_viewport():
        return fr.evaluate("""() => {
          const bg = document.querySelector('.geBackgroundPage');
          const ct = document.querySelector('.geDiagramContainer');
          if (!bg || !ct) return { ok: false };
          const br = bg.getBoundingClientRect(), cr = ct.getBoundingClientRect();
          const ratio = br.width / (br.height || 1);
          const fits = br.left >= cr.left - 4 && br.right <= cr.right + 4 && br.top >= cr.top - 4 && br.bottom <= cr.bottom + 4;
          return { ok: fits && Math.abs(ratio - 16 / 9) < 0.03, br, cr, ratio };
        }""")

    # 1. Page 1 initial load
    fit1 = slide_fits_viewport()
    e1 = export_xml()
    m1 = page_models(e1["xml"])
    check("Page 1 loads as 1280x720 (16:9 PowerPoint slide) with page view on", m1 == [(1280.0, 720.0, "1")], m1)
    check("Page 1 slide fits cleanly inside the editor viewport", fit1["ok"], fit1)

    # 2. Click "+" (Insert page) -> Page 2, then search "omh551" and click Add ONCE (must add on 1st click with 0 weird zoom/jump!)
    fr.click('[title="Insert page"]')
    pg.wait_for_timeout(900)
    fit2 = slide_fits_viewport()
    e2 = export_xml()
    m2 = page_models(e2["xml"])
    check("Inserted Page 2 is 1280x720 (16:9 PowerPoint slide) with page view on",
          e2.get("currentPage") == 1 and len(m2) == 2 and m2[1] == (1280.0, 720.0, "1"), (e2.get("currentPage"), m2))
    check("Inserted Page 2 auto-fits cleanly inside the editor viewport", fit2["ok"], fit2)
    bg_before_add = fit2["br"]
    pg.click("#topSearch")
    pg.fill("#topSearch", "omh551")
    pg.wait_for_selector("#partList .pRow .pAdd")
    pg.click("#partList .pRow .pAdd >> nth=0")
    pg.wait_for_timeout(1200)
    fit2_after = slide_fits_viewport()
    bg_after_add = fit2_after["br"]
    vis2_after = fr.evaluate("Array.from(document.querySelectorAll('.geDiagramContainer foreignObject, .geDiagramContainer text')).map(e => e.textContent.trim()).filter(Boolean)")
    e2_after = export_xml()
    p2_diagrams = re.findall(r"<diagram[^>]*>.*?</diagram>", e2_after["xml"], re.S)
    steady = all(abs(bg_after_add[k] - bg_before_add[k]) < 2.0 for k in ("x", "y", "width", "height"))
    check("First Add of OMH551 on newly inserted Page 2 succeeds immediately (Page 1 untouched)",
          "OMH551" in vis2_after and len(p2_diagrams) == 2 and "OMH551" in p2_diagrams[1] and "OMH551" not in p2_diagrams[0],
          (vis2_after, [len(px) for px in p2_diagrams]))
    check("Adding OMH551 on Page 2 keeps 16:9 slide completely steady (no zoom/pan jump)",
          steady and fit2_after["ok"], (bg_before_add, bg_after_add))
    if pg.is_visible("#partTopClose"):
        pg.click("#partTopClose")

    # 3. Click "+" again -> Page 3
    fr.click('[title="Insert page"]')
    pg.wait_for_timeout(900)
    fit3 = slide_fits_viewport()
    e3 = export_xml()
    m3 = page_models(e3["xml"])
    check("Inserted Page 3 is 1280x720 (16:9 PowerPoint slide) and fits viewport",
          e3.get("currentPage") == 2 and len(m3) == 3 and m3[2] == (1280.0, 720.0, "1") and fit3["ok"], (e3.get("currentPage"), m3, fit3))

    # 4. Build an OMH551 diagram directly onto Page 2 -> stays 16:9, reopens Page 2, keeps Pages 1 & 3
    fr.click('.gePageTab >> nth=1')
    pg.wait_for_timeout(400)
    prev_loads = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "OMH551(E21336) @ EVC013, OMH550 @ EVC013")
    pg.wait_for_timeout(800)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_loads, timeout=60000)
    pg.wait_for_timeout(900)
    fit_qb = slide_fits_viewport()
    e_qb = export_xml()
    m_qb = page_models(e_qb["xml"])
    check("Quick Build on Page 2 keeps all 3 pages at 16:9, reopens Page 2, and wires OMH551",
          e_qb.get("currentPage") == 1 and len(m_qb) == 3
          and all(abs(w / h - 16 / 9) < 0.02 and pv == "1" for w, h, pv in m_qb)
          and "OMH551" in e_qb["xml"] and "E21336" in e_qb["xml"] and fit_qb["ok"],
          (e_qb.get("currentPage"), m_qb, fit_qb))

    # 5. Fallback: load a legacy portrait 850x1100 file, click "+" Insert page -> new Page 2 still becomes 1280x720 16:9 fitted!
    legacy = ('<mxfile host="app.diagrams.net"><diagram id="old1" name="OldPortrait">'
              '<mxGraphModel dx="800" dy="600" page="1" pageWidth="850" pageHeight="1100">'
              '<root><mxCell id="0"/><mxCell id="1" parent="0"/>'
              '<mxCell id="v1" value="PN2094" style="rounded=1;" vertex="1" parent="1"><mxGeometry x="100" y="100" width="60" height="60" as="geometry"/></mxCell>'
              '</root></mxGraphModel></diagram></mxfile>')
    prev_l2 = pg.evaluate("window.__loads")
    pg.evaluate("x => window.__load(x)", legacy)
    pg.wait_for_function("window.__loads > %d" % prev_l2, timeout=60000)
    pg.wait_for_timeout(800)
    fr.click('[title="Insert page"]')
    pg.wait_for_timeout(1200)
    fit_leg = slide_fits_viewport()
    e_leg = export_xml()
    m_leg = page_models(e_leg["xml"])
    check("Inserting a page onto a legacy 850x1100 file still makes Page 2 1280x720 (16:9) & fitted",
          len(m_leg) == 2 and m_leg[1] == (1280.0, 720.0, "1") and fit_leg["ok"], (m_leg, fit_leg))

    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
