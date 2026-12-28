"""P&ID / signal labels + Excel IO List tab end-to-end check.

Purpose: verify that device tags and signal labels (e.g. SMF320 "FT-101 Supply Flow",
  DO "Pump On", AO "Control Valve A %") work cleanly across Quick Build, draw.io
  rendering, Check Drawing, Live Helper (incl. Class B 5-pin), Pick Cables, and
  the Excel IO List tab — with zero false warnings or fake quote SKUs.
Tested: python check_pid_labels.py [page.html]   (default quote-editor-beta.html)
On: Windows, Microsoft Edge via Playwright (visible window; embed.diagrams.net returns 403 to headless).
Tests: this file is the test; exit 1 on any failure.
Source: diagram-engine-v2.js (splitDevLabel) and quote-editor-beta.html (formatDevLabel, buildIoListRows).
Limits: does not download the .xlsx file directly; verifies buildIoListRows() and parseDiagramXml().
"""
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor-beta.html"
HOST = "mandeepahuja.github.io"
SHOT = Path(sys.argv[2]) if len(sys.argv) > 2 else None
bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (f"   {info}" if info and not ok else ""))


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=False)
    pg = br.new_page(viewport={"width": 1440, "height": 920})

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace(
                "  function hideToast()",
                "  window.__post = m => post(m);\n"
                "  window.__check = x => checkDrawing(x);\n"
                "  window.__runHelper = x => runHelper(x);\n"
                "  window.__ioRows = x => buildIoListRows(x);\n"
                "  window.__parseQuote = x => parseDiagramXml(x);\n"
                "  window.__collectCables = (x, all) => fetchCablesIndex().then(c => collectPageCables(x, c, all));\n"
                "  function hideToast()",
                1,
            )
            b = b.replace(
                "if (evt.origin !== editorOrigin) return;",
                "if (evt.origin !== editorOrigin) return; try { var __m = JSON.parse(evt.data); "
                "if (__m.event === 'load') window.__loads = (window.__loads || 0) + 1; "
                "if (window.__probe && __m.event === 'export') { window.__exp = __m.xml; return; } } catch (e) {}",
                1,
            )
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

    # 1. Build tagged CIP skid from Quick Build (incl. DO "Pump On" on an extra hub or standalone)
    pg.click("#btnQuickBuild")
    pg.wait_for_timeout(600)
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4237")
    pg.fill("#qbMaster", "AL1423 @ EVF552 | EVF631")
    pg.fill(
        "#qbSensors",
        'MVQ301 "XV-101 Divert Valve" (E12569) @ EVF062, '
        'SMF320 "FT-101 Supply Flow" (E40472, E40234) @ EVF043, '
        'LDL200 "CT-102 Return Conc." (E33221) @ EVF044, '
        'LDL100 "CT-103 Rinse Check" (E33401) @ EVF044, '
        'PI1704 "PT-104 Supply Press." (E30131, E30124) @ EVF043, '
        'TA2115 "TT-105 Supply Temp" (E30107, E30145) @ EVF043, '
        'DO "Pump On", '
        'AO "Control Valve A %"',
    )
    pg.wait_for_timeout(1200)
    chips = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbChip')).map(e => e.textContent)")
    check("Quick Build matches tagged parts & DO/AO labels cleanly", any("matched" in c for c in chips) and any("8/8" in c for c in chips), chips)

    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads >= 2", timeout=90000)
    pg.wait_for_timeout(3500)
    if SHOT:
        pg.screenshot(path=str(SHOT))

    # Export generated XML
    pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
    pg.wait_for_function("window.__exp", timeout=30000)
    xml = pg.evaluate("window.__exp")
    pg.evaluate("window.__probe = false")

    check("XML stores 2-line HTML tag for FT-101 Supply Flow", "SMF320" in xml and "FT-101 Supply Flow" in xml)
    check("XML stores 2-line HTML tag for DO Pump On & AO Control Valve A %", "Pump On" in xml and "Control Valve A %" in xml)

    # 2. Check Drawing has NO false errors on tagged devices/DO/AO
    pg.evaluate("(x) => window.__check(x)", xml)
    pg.wait_for_timeout(1000)
    toast = (pg.text_content("#toast") or "").replace("\n", " | ")
    check("Check Drawing flags no false unknown-part errors on tagged devices",
          "no problems found" in toast.lower() or "not an ifm part number" not in toast.lower(), toast[:260])

    # 3. IO List rows
    io_rows = pg.evaluate("(x) => window.__ioRows(x)", xml)
    print("  IO List rows:")
    for r in io_rows:
        print("   ", r)
    check("IO List has 8 connected rows with master, port, class, tag & cable",
          len(io_rows) == 8
          and any(r[4] == "MVQ301" and r[5] == "XV-101 Divert Valve" and r[2] == "X1" and r[3] == "B" for r in io_rows)
          and any(r[4] == "SMF320" and r[5] == "FT-101 Supply Flow" and r[6] == "EVF043" for r in io_rows)
          and any(r[4] == "DO" and r[5] == "Pump On" for r in io_rows)
          and any(r[4] == "AO" and r[5] == "Control Valve A %" for r in io_rows),
          io_rows)

    # 4. Quote parser ignores tag text as fake SKUs and still counts real parts
    q = pg.evaluate("(x) => window.__parseQuote(x)", xml)
    pns = [l["partNumber"] for l in q["lines"]]
    check("Excel Quote keeps real parts and skips tag text (no FT-101 / Pump On SKUs)",
          "SMF320" in pns and "MVQ301" in pns and not any(x in pns for x in ("FT-101", "XV-101", "PUMP", "CONTROL")), pns)

    # 5. Live Helper still recognizes MVQ301<br>XV-101 as Class B 5-pin washdown
    mini = '''<mxfile host="embed.diagrams.net"><diagram id="p1" name="Page-1"><mxGraphModel><root>
      <mxCell id="0"/><mxCell id="1" parent="0"/>
      <mxCell id="m1" value="AL1423" style="shape=image;html=1;" vertex="1" parent="1"><mxGeometry x="200" y="100" width="70" height="240" as="geometry"/></mxCell>
      <mxCell id="s1" value="&lt;b&gt;MVQ301&lt;/b&gt;&lt;br&gt;XV-101 Divert Valve" style="shape=image;html=1;" vertex="1" parent="1"><mxGeometry x="420" y="180" width="40" height="100" as="geometry"/></mxCell>
      <mxCell id="e1" value="" style="strokeColor=#2E2E2E;" edge="1" parent="1" source="m1" target="s1"><mxGeometry relative="1" as="geometry"/></mxCell>
    </root></mxGraphModel></diagram></mxfile>'''
    pg.evaluate("(x) => window.__runHelper(x)", mini)
    pg.wait_for_timeout(1200)
    htitle = pg.text_content("#helperTitle") or ""
    check("Live Helper on tagged MVQ301 still detects Class B 5-pin Washdown", "5-pin Class B" in htitle and "Washdown" in htitle, htitle)

    # 6. Pick Cables shows tag beside part number
    crows = pg.evaluate("(x) => window.__collectCables(x, true)", mini)
    check("Pick Cables shows tag next to part number", len(crows) == 1 and "MVQ301 (XV-101 Divert Valve)" in crows[0]["to"], crows)

    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
