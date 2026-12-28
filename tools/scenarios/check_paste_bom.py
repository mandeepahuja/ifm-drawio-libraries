"""Paste BOM / Upload .xlsx -> auto-pair mounts & cables -> wired diagram check.

Purpose: verify that Paste BOM handles real-world Excel TSV, headerless line-numbered
  tables, messy email bullet lists, and .xlsx workbooks (Quote + IO List sheets):
  - pairs compatible accessories (welding adapters, gaskets, clamps, plates, mag mounts)
    onto the right sensors round-robin
  - pairs Ethernet, 24 V L-code, 5-pin Class B (EVF062 -> MVQ301), and 4-pin sensor cables
  - nests standard sensors (IFS213) into IO-Link hubs (AL2301)
  - detects sequential line numbers (1, 2, 3, 4) so row #4 never becomes 4x quantity
  - auto-adds S7-1500 for PROFINET masters (AL1402) and CONTROLLOGIX for EtherNet/IP
  - builds a clean, zero-problem wired diagram in draw.io in 1 click
Tested: python check_paste_bom.py [page.html] [shots_dir]
On: Windows, Microsoft Edge via Playwright (visible window; embed.diagrams.net returns 403 to headless).
Tests: this file is the test; exit 1 on any failure.
Source: quote-editor-beta.html (initPasteBom, parseRawBom, pairBomToSpec).
Limits: uses in-page XLSX to generate a temporary .xlsx upload fixture.
"""
import base64
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor-beta.html"
SHOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None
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
            b = b.replace(
                "  function hideToast()",
                "  window.__post = m => post(m);\n"
                "  window.__check = x => checkDrawing(x);\n"
                "  window.__parseQuote = x => parseDiagramXml(x);\n"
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
    pg.add_init_script("try { localStorage.setItem('ifm_whatsnew_seen', 'beta v90'); } catch (e) {}")
    pg.goto(f"https://{HOST}/ifm-drawio-libraries/{PAGE}")
    pg.wait_for_function("window.__loads >= 1", timeout=90000)
    if pg.is_visible("#qbTip"):
        pg.click("#qbTipLater")

    # 1. Open Paste BOM from bottom-right pill & load Sample BOM
    pg.click("#btnPasteBom")
    pg.wait_for_timeout(400)
    check("Paste BOM modal opens from #btnPasteBom", pg.is_visible("#bomBackdrop"))
    pg.click("#bomSampleBtn")
    pg.wait_for_timeout(1200)
    prev_txt = pg.text_content("#bomPreview") or ""
    check("Sample BOM pairs Customer 'Horizon Dairy' & 15% discount", "Horizon Dairy" in prev_txt and "15% discount" in prev_txt, prev_txt[:220])
    check("Sample BOM auto-adds CONTROLLOGIX & pairs AL1423 @ EVF552 | EVF631",
          "Auto-added: CONTROLLOGIX" in prev_txt and "AL1423 @ EVF552 | EVF631" in prev_txt, prev_txt[:300])
    check("Sample BOM pairs 5-pin EVF062 & E12569 plate onto MVQ301",
          'MVQ301 "XV-101 Divert Valve"(E12569) @ EVF062' in prev_txt, prev_txt)
    check("Sample BOM pairs E40472 + E40234 + EVF043 onto SMF320",
          "E40472, E40234" in prev_txt and "EVF043" in prev_txt, prev_txt)
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        pg.screenshot(path=str(SHOTS / "paste_bom_modal.png"))

    # 2. 1-Click Build Wired Diagram -> verify draw.io diagram + Check Drawing = 0 problems
    loads_before = pg.evaluate("window.__loads || 0")
    pg.click("#bomBuild")
    pg.wait_for_function(f"(window.__loads || 0) > {loads_before}", timeout=90000)
    pg.wait_for_timeout(3500)
    if SHOTS:
        pg.screenshot(path=str(SHOTS / "paste_bom_built.png"))

    pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
    pg.wait_for_function("window.__exp", timeout=30000)
    xml = pg.evaluate("window.__exp")
    pg.evaluate("window.__probe = false")
    pg.evaluate("(x) => window.__check(x)", xml)
    pg.wait_for_timeout(900)
    toast = (pg.text_content("#toast") or "").replace("\n", " | ")
    check("Built diagram from Sample BOM passes Check Drawing with 0 problems", "no problems found" in toast.lower(), toast[:260])

    q = pg.evaluate("(x) => window.__parseQuote(x)", xml)
    qmap = {l["partNumber"]: l["qty"] for l in q["lines"]}
    check("Built diagram quote preserves exact BOM quantities (2x SMF320, 2x E40472, 1x MVQ301, 4x EVF043)",
          qmap.get("SMF320") == 2 and qmap.get("E40472") == 2 and qmap.get("MVQ301") == 1 and qmap.get("EVF043") == 4,
          qmap)

    # 3. Headerless table with sequential line numbers (1..4) + PROFINET master AL1402 -> S7-1500, qty=1 (NOT 4x!)
    pg.click("#btnPasteBom")
    pg.fill("#bomInput", "1\tPN2094\n2\tSM6020\n3\tO6D100\n4\tAL1402")
    pg.wait_for_timeout(700)
    p2 = pg.text_content("#bomPreview") or ""
    check("Sequential row numbers (1..4) are not mistaken for Qty & PROFINET AL1402 gets S7-1500",
          "S7-1500" in p2 and "4x AL1402" not in p2 and "3x O6D100" not in p2, p2)

    # 4. Messy email list: standard sensors nest in AL2301 hub + VVB306 gets compatible E30468 mag mounts + auto-infra
    pg.fill("#bomInput", "- 4x IFS213\n- 1 ea AL2301\n- VVB306 (2 pcs)\n- E30468 x 2\n- 3x EVC013")
    pg.wait_for_timeout(700)
    p3 = pg.text_content("#bomPreview") or ""
    check("Email list nests 4x IFS213 inside AL2301 & pairs E30468 onto 2x VVB306",
          "AL2301(4x IFS213)" in p3 and "VVB306(E30468)" in p3 and "Auto-added:" in p3, p3)

    # 5. Real .xlsx upload round-trip (Quote + IO List sheets -> recovers P&ID tags & DO signal -> Edit in Quick Build)
    b64 = pg.evaluate("""() => {
      const wb = XLSX.utils.book_new();
      const wsQ = XLSX.utils.aoa_to_sheet([
        ["Customer:", "", "Apex Beverage"],
        [],
        ["#", "Part Number", "Description", "Qty", "List Price", "Discount %"],
        [1, "DN4012", "Power supply", 1, 210, "12%"],
        [2, "AL1422", "IO-Link master", 1, 619, "12%"],
        [3, "PN2094", "Pressure sensor", 2, 527.5, "12%"],
        [4, "E10017", "Mounting clamp", 2, 18.5, "12%"],
        [5, "EVC013", "Patchcord 2m", 2, 22.0, "12%"]
      ]);
      const wsIo = XLSX.utils.aoa_to_sheet([
        ["Page", "Upstream", "Port", "Class", "Part / Signal", "Tag / Label", "Cable"],
        ["Page 1", "AL1422", "X1", "B", "PN2094", "PT-201 Inlet", "EVC013"],
        ["Page 1", "AL1422", "X2", "B", "PN2094", "PT-202 Outlet", "EVC013"],
        ["Page 1", "AL1422", "X3", "B", "DO", "Booster Pump On", ""]
      ]);
      XLSX.utils.book_append_sheet(wb, wsQ, "Quote");
      XLSX.utils.book_append_sheet(wb, wsIo, "IO List");
      return XLSX.write(wb, { bookType: "xlsx", type: "base64" });
    }""")
    with tempfile.TemporaryDirectory() as td:
        xf = Path(td) / "test-quote.xlsx"
        xf.write_bytes(base64.b64decode(b64))
        pg.set_input_files("#bomFileInput", str(xf))
        pg.wait_for_timeout(900)
        p4 = pg.text_content("#bomPreview") or ""
        check(".xlsx upload recovers Customer, Discount, P&ID tags (PT-201/202), E10017 mounts, and DO 'Booster Pump On'",
              all(k in p4 for k in ("Apex Beverage", "12% discount", "PT-201 Inlet", "PT-202 Outlet", "E10017", 'DO "Booster Pump On"')),
              p4)
        pg.click("#bomToQb")
        pg.wait_for_timeout(500)
        check("'Edit in Quick Build' populates Quick Build fields and opens modal",
              pg.is_visible("#qbBackdrop") and "PT-201 Inlet" in pg.input_value("#qbSensors") and pg.input_value("#qbCustomer") == "Apex Beverage")

    # 6. Entire raw conversational Outlook email (From/Sent/Subject, "do" verb, multi-SKU sentence, spelled-out counts, units 24V/8-port/5-pin/2m, PO# & zip in signature)
    pg.click("#qbClose")
    pg.click("#btnPasteBom")
    raw_email = """From: Mark Reynolds <m.reynolds@horizondairy.com>
Sent: Monday, December 28, 2026 1:55 PM
To: Mandeep Ahuja <mandeep.ahuja@ifm.com>
Subject: Quote & architecture for Pasteurizer Skid #2 (PO7421)

Hi Mandeep,

Hope you had a great weekend! Can you do a quick architecture drawing and quote for our Pasteurizer Skid #2?
Our controls team uses a Siemens S7-1500 PLC and wants everything IP69K washdown.

We need two SMF320 mag flow meters with E40472 welding adapters and E40234 grounding clamps, 4 PN2094 pressure sensors with E10017 clamps, one LDL200 conductivity sensor with an E33221 clamp adapter, and 1 MVQ301 "XV-201 Divert" valve sensor with E12569 mounting plate.
Please include a 24V DN4237 power supply, 8-port AL1403 master, 1 EVF552 ethernet cable, 1 EVF631 power cable, 1 5-pin EVF062 cable, and 7x EVF043 2m sensor cables.

Thanks!
Mark Reynolds | Horizon Dairy
1400 Industrial Pkwy, Suite B200, Exton PA19341 | Cell: 610-555-0199"""
    pg.fill("#bomInput", raw_email)
    pg.wait_for_timeout(900)
    pe = pg.text_content("#bomPreview") or ""
    check("Whole raw email: extracts S7-1500, 1x DN4237 (not 24x), 1x AL1403 (not 8x), and ignores 'do' verb & PO7421/PA19341",
          "S7-1500" in pe and "DN4237" in pe and "24x DN4237" not in pe
          and "AL1403 @ EVF552 | EVF631" in pe and "8x AL1403" not in pe
          and "unrecognized" not in pe.lower() and "\nDO" not in pe,
          pe)
    check("Whole raw email: pairs 2x SMF320(E40472, E40234), 4x PN2094(E10017), LDL200(E33221), and MVQ301(E12569) @ EVF062",
          '2x SMF320(E40472, E40234) @ EVF043' in pe
          and '4x PN2094(E10017) @ EVF043' in pe
          and 'LDL200(E33221) @ EVF043' in pe
          and 'MVQ301 "XV-201 Divert"(E12569) @ EVF062' in pe,
          pe)

    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
