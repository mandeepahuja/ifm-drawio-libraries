"""Purpose: Verify the Parts Table modal (#btnPartsTable / #ptModal: default Diagram PNG + no-price technical table, Include diagram toggle, Show US List Prices toggle, Copy Diagram + Table, Copy Image, Copy Markdown, and third-party link guard).
Tested: desk
On: Windows, Microsoft Edge via Playwright against live embed.diagrams.net, Python 3.11, 2026-12-31
Tests: tools/scenarios/check_parts_table.py
Source: own work (quote-editor-beta.html / quote-editor.html #ptModal)
Limits: requires internet access for embed.diagrams.net iframe
"""
import os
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
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    pg = ctx.new_page()

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == "media.ifm.com":
            return route.abort()
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace(
                "if (evt.origin !== editorOrigin) return;",
                "if (evt.origin !== editorOrigin) return; "
                "try { var __m = JSON.parse(evt.data); "
                "if (__m.event === 'load') window.__loads = (window.__loads || 0) + 1; } catch (e) {}",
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
    pg.wait_for_timeout(600)

    # 1. Build the exact DN4217 + AL1590 @ - | EVC094 + E12672 + CONTROLLOGIX diagram
    prev_l = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX")
    pg.fill("#qbPsu", "DN4217")
    pg.fill("#qbMaster", "AL1590 @ - | EVC094 + E12672")
    pg.fill("#qbSensors", "")
    pg.wait_for_timeout(500)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=60000)
    pg.wait_for_timeout(800)

    # 2. Click Parts Table (#btnPartsTable): verify Diagram PNG + 4 ifm items appear, CONTROLLOGIX excluded, default mode omits prices
    pg.click("#btnPartsTable")
    pg.wait_for_selector("#ptBackdrop[style*='flex']", timeout=15000)
    pg.wait_for_selector("#ptPreviewCard .ptDiagWrap img[src^='data:image/png;base64,']", timeout=15000)
    if os.environ.get("PT_SNAP"):
        pg.locator("#ptModal").screenshot(path=os.environ["PT_SNAP"])
    summary = pg.inner_text("#ptSummary")
    headers_default = pg.evaluate("() => Array.from(document.querySelectorAll('#ptPreviewCard th')).map(h => h.textContent.trim())")
    links_default = pg.evaluate("() => Array.from(document.querySelectorAll('#ptPreviewCard a')).map(a => a.href)")
    card_txt = pg.inner_text("#ptPreviewCard")
    check("Parts Table opens with Diagram PNG preview + 4 ifm line items (AL1590, DN4217, E12672, EVC094) and excludes CONTROLLOGIX",
          pg.is_checked("#ptShowDiagram") and "4 line items" in summary
          and all(k in card_txt for k in ["AL1590", "DN4217", "E12672", "EVC094"]) and "CONTROLLOGIX" not in card_txt,
          (summary, card_txt[:300]))
    check("Default view omits List Price / Total columns for clean technical emails",
          headers_default == ["Part #", "Qty", "Description", "Product Page"] and "$616.10" not in card_txt,
          headers_default)
    check("All 4 ifm SKUs get clickable ifm.com/us/en/product/<SKU> links",
          len(links_default) == 4 and all(any(k in u for u in links_default) for k in ["AL1590", "DN4217", "E12672", "EVC094"]),
          links_default)

    # 3. Toggle 'Show US List Prices' ON -> verify List Price, Total, and $1,248.30 grand total
    pg.check("#ptShowPrices")
    pg.wait_for_timeout(150)
    headers_priced = pg.evaluate("() => Array.from(document.querySelectorAll('#ptPreviewCard th')).map(h => h.textContent.trim())")
    priced_txt = pg.inner_text("#ptPreviewCard")
    check("Checking 'Show US List Prices' adds List Price & Total columns and $1,248.30 grand total",
          "List Price" in headers_priced and "Total" in headers_priced and "$616.10" in priced_txt and "$1,248.30" in priced_txt,
          (headers_priced, priced_txt[-200:]))

    # 4. Uncheck prices and test Copy Diagram + Table (rich HTML with <img> + <table>), Copy Table Only, Copy Image, and Copy Markdown
    pg.uncheck("#ptShowPrices")
    pg.evaluate(
        """() => {
            window.__copiedItems = null;
            window.__copiedPngSize = 0;
            if (navigator.clipboard && window.ClipboardItem) {
                const origWrite = navigator.clipboard.write.bind(navigator.clipboard);
                navigator.clipboard.write = async (items) => {
                    const types = items[0].types;
                    if (types.includes('image/png')) {
                        const pngBlob = await items[0].getType('image/png');
                        window.__copiedPngSize = pngBlob.size;
                    } else {
                        const htmlBlob = await items[0].getType('text/html');
                        const txtBlob = await items[0].getType('text/plain');
                        window.__copiedItems = { html: await htmlBlob.text(), plain: await txtBlob.text() };
                    }
                    return origWrite(items).catch(() => {});
                };
            }
        }"""
    )
    pg.click("#ptCopyHtmlBtn")
    pg.wait_for_timeout(400)
    copied = pg.evaluate("() => window.__copiedItems")
    check("Copy Diagram + Table writes <img src='data:image/png;base64,...' width= height=> + inline-styled <table> in one paste",
          bool(copied) and "<img src=\"data:image/png;base64," in copied["html"] and ' width="' in copied["html"]
          and "<table" in copied["html"] and "border-collapse:collapse" in copied["html"]
          and "https://www.ifm.com/us/en/product/DN4217" in copied["html"] and "DN4217\t1\t" in copied["plain"],
          str(copied)[:320])

    pg.click("#ptCopyImgBtn")
    pg.wait_for_timeout(400)
    png_sz = pg.evaluate("() => window.__copiedPngSize")
    check("Copy Image writes cropped 2x PNG blob (image/png) onto clipboard", png_sz > 2000, png_sz)

    pg.uncheck("#ptShowDiagram")
    pg.wait_for_timeout(150)
    btn_lbl = pg.inner_text("#ptCopyHtmlBtn").strip()
    pg.click("#ptCopyHtmlBtn")
    pg.wait_for_timeout(350)
    copied_tbl_only = pg.evaluate("() => window.__copiedItems")
    check("Unchecking 'Include diagram' switches button to 'Copy Table Only' and omits <img> from clipboard HTML",
          btn_lbl == "Copy Table Only" and bool(copied_tbl_only)
          and "<img" not in copied_tbl_only["html"] and "<table" in copied_tbl_only["html"],
          (btn_lbl, str(copied_tbl_only)[:200]))
    pg.check("#ptShowDiagram")

    pg.evaluate(
        """() => {
            window.__copiedMd = '';
            const origWT = navigator.clipboard.writeText.bind(navigator.clipboard);
            navigator.clipboard.writeText = async (s) => { window.__copiedMd = s; return origWT(s).catch(() => {}); };
        }"""
    )
    pg.click("#ptCopyMdBtn")
    pg.wait_for_timeout(300)
    md = pg.evaluate("() => window.__copiedMd")
    check("Copy Markdown copies valid Markdown table with [ifm.com/SKU](url) links",
          "| **DN4217** | 1 |" in md and "[ifm.com/AL1590](https://www.ifm.com/us/en/product/AL1590)" in md,
          md[:300])
    pg.click("#ptClose")
    check("Closing Parts Table hides modal cleanly", not pg.is_visible("#ptBackdrop"))

    # 5. Add a 6-char third-party part (RUT240) and verify it appears with description but NO fake ifm.com link
    prev_l = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "RUT240")
    pg.wait_for_timeout(400)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % prev_l, timeout=60000)
    pg.wait_for_timeout(600)
    pg.click("#btnPartsTable")
    pg.wait_for_selector("#ptBackdrop[style*='flex']", timeout=15000)
    rut_txt = pg.inner_text("#ptPreviewCard")
    rut_links = pg.evaluate("() => Array.from(document.querySelectorAll('#ptPreviewCard a')).map(a => a.href)")
    check("6-char third-party part (RUT240) shows description without generating a dead ifm.com link",
          "RUT240" in rut_txt and not any("RUT240" in u for u in rut_links),
          (rut_txt[:250], rut_links))
    pg.click("#ptClose")

    br.close()

print(f"\n{'ALL PASSED' if not bad else f'{bad} FAILED'}")
sys.exit(1 if bad else 0)
