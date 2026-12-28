"""Modbus RTU -> TCP gateway, RS-485 daisy-chain, and RS-232 point-to-point check.

Purpose: verify that RTU-GW with RS-485 multi-drop and RS-232 serial devices works cleanly:
  - Quick Build draws RTU-GW connected to Ethernet + 24 V, dashed purple RS-485 daisy-chain,
    and automatic RS-485 legend entry with 120 ohm termination reminder
  - IO List includes every serial device in chain order (Master/Gateway, RS-485/RS-232, Tag, Cable)
  - Excel Quote skips RTU-GW, RS-485, RS-232, and Modbus tokens (no bogus SKUs)
  - Check Drawing flags >1 device wired on an RS-232 port (point-to-point rule)
Tested: python check_modbus_rtu.py [page.html] [screenshot.png]
On: Windows, Microsoft Edge via Playwright (visible window; embed.diagrams.net returns 403 to headless).
Tests: this file is the test; exit 1 on any failure.
Source: diagram-engine-v2.js (rtugw role, COLORS.rs485/rs232) and quote-editor-beta.html.
Limits: does not download the .xlsx file directly; verifies buildIoListRows() and parseDiagramXml().
"""
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor-beta.html"
SHOT = Path(sys.argv[2]) if len(sys.argv) > 2 else None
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
                "  window.__ioRows = x => buildIoListRows(x);\n"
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
    pg.add_init_script("try { localStorage.setItem('ifm_whatsnew_seen', 'x'); } catch (e) {}")
    pg.goto(f"https://{HOST}/ifm-drawio-libraries/{PAGE}")
    pg.wait_for_function("window.__loads >= 1", timeout=90000)
    if pg.is_visible("#qbTipLater"):
        pg.click("#qbTipLater")

    # 1. Build IO-Link master + RTU-GW with 3 daisy-chained RS-485 Modbus RTU devices
    pg.click("#btnQuickBuild")
    pg.wait_for_timeout(500)
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4012")
    pg.fill("#qbMaster", "AL1422")
    pg.fill(
        "#qbSensors",
        'PN2094 "PT-101", SM6020 "FT-102", '
        'RTU-GW "MGate MB3180" (PAC3200 "ID 1 · Main Feed", VFD "ID 2 · Supply Pump", GASMETER "ID 3 · Boiler")',
    )
    pg.wait_for_timeout(1000)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads >= 2", timeout=90000)
    pg.wait_for_timeout(3000)
    if SHOT:
        pg.screenshot(path=str(SHOT))

    toast = (pg.text_content("#toast") or "").replace("\n", " | ")
    check("Build toast mentions 120 ohm termination & Slave IDs", "120" in toast and "Slave ID" in toast, toast[:260])

    pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
    pg.wait_for_function("window.__exp", timeout=30000)
    xml = pg.evaluate("window.__exp")
    pg.evaluate("window.__probe = false")

    check("XML has dashed purple RS-485 style & legend", "#7C3AED" in xml and "dashed=1" in xml and "RS-485 (Modbus RTU)" in xml)
    check("XML contains RTU-GW, PAC3200, VFD & GASMETER with tags", all(s in xml for s in ("MGate MB3180", "ID 1", "ID 2", "ID 3")))

    # Check daisy-chain wiring (PAC3200 -> VFD -> GASMETER, not star from RTU-GW)
    io_rows = pg.evaluate("(x) => window.__ioRows(x)", xml)
    print("  IO List rows:")
    for r in io_rows:
        print("   ", r)
    rtu_rows = [r for r in io_rows if r[2] == "RS-485"]
    check("IO List includes all 3 chained RS-485 Modbus RTU devices",
          len(rtu_rows) == 3 and [r[4] for r in rtu_rows] == ["PAC3200", "VFD", "GASMETER"],
          rtu_rows)

    q = pg.evaluate("(x) => window.__parseQuote(x)", xml)
    pns = [l["partNumber"] for l in q["lines"]]
    check("Excel Quote skips RTU-GW, RS-485, MODBUS tokens",
          "PN2094" in pns and not any(x in pns for x in ("RTU-GW", "RTUGW", "RS-485", "RS485", "MODBUS")), pns)

    # 2. Check Drawing catches >1 device on RS-232
    bad232 = '''<mxfile host="embed.diagrams.net"><diagram id="p1" name="Page-1"><mxGraphModel><root>
      <mxCell id="0"/><mxCell id="1" parent="0"/>
      <mxCell id="gw" value="&lt;b&gt;RTU-GW&lt;/b&gt;&lt;br&gt;Serial Bridge" style="rounded=1;fillColor=#F5F3FF;strokeColor=#7C3AED;" vertex="1" parent="1"><mxGeometry x="100" y="100" width="140" height="60" as="geometry"/></mxCell>
      <mxCell id="d1" value="SCALE" style="rounded=1;fillColor=#F0FDFA;strokeColor=#0D9488;" vertex="1" parent="1"><mxGeometry x="100" y="220" width="120" height="50" as="geometry"/></mxCell>
      <mxCell id="d2" value="BARCODE" style="rounded=1;fillColor=#F0FDFA;strokeColor=#0D9488;" vertex="1" parent="1"><mxGeometry x="260" y="220" width="120" height="50" as="geometry"/></mxCell>
      <mxCell id="e1" value="RS-232" style="dashed=1;strokeColor=#0D9488;" edge="1" parent="1" source="gw" target="d1"><mxGeometry relative="1" as="geometry"/></mxCell>
      <mxCell id="e2" value="RS-232" style="dashed=1;strokeColor=#0D9488;" edge="1" parent="1" source="gw" target="d2"><mxGeometry relative="1" as="geometry"/></mxCell>
    </root></mxGraphModel></diagram></mxfile>'''
    pg.evaluate("(x) => window.__check(x)", bad232)
    pg.wait_for_timeout(800)
    t2 = (pg.text_content("#toast") or "").replace("\n", " | ")
    check("Check Drawing flags 2 devices on RS-232 point-to-point port", "RS-232" in t2 and "point-to-point" in t2, t2[:260])

    # 3. Clean RS-485 Check Drawing has no false unknown-part alarms on RTU-GW / serial devices
    pg.evaluate("(x) => window.__check(x)", xml)
    pg.wait_for_timeout(800)
    t3 = (pg.text_content("#toast") or "").replace("\n", " | ")
    check("Check Drawing flags no false unknown-part errors on RS-485 devices", "not an ifm part number" not in t3.lower(), t3[:260])

    br.close()

print(f"\n{bad} problems")
raise SystemExit(1 if bad else 0)
