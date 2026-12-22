"""Messages (toast and the bell panel) and multi-page drawings, against the real draw.io editor (embed.diagrams.net is loaded; needs internet).

  - a message with warnings is shown as a title and a list (at most 6 in the toast, the rest counted), and kept in the Messages panel behind the bell
  - the bell shows how many unread results with warnings there are; the panel lists every message, newest first; Clear empties it
  - Auto-Wire on page 2 of a two-page drawing wires page 2, leaves page 1 as it was, and the editor shows page 2 again afterwards
usage: python check_messages_pages.py [page.html]      default quote-editor.html
exit 1 when a case does not give what it should.
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
bad = 0
# the editor (embed.diagrams.net) only talks to the site in the cors parameter of its frame: the local files are served under that address
HOST = "mandeepahuja.github.io"


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (("   " + str(info)[:300]) if info and not ok else ""))


def dev(i, label, x, y, w, h, pts):
    p = "points=[" + ",".join("[%.3f,%.3f,0]" % q for q in pts) + "];"
    return '<mxCell id="%s" value="%s" style="shape=image;html=1;aspect=fixed;image=data:image/png,iVBORw0KGgo=;%s" vertex="1" parent="1"><mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry"/></mxCell>' % (i, label, p, x, y, w, h)


AL1422 = [(0.255, 0.188), (0.745, 0.188), (0.255, 0.342), (0.745, 0.342), (0.255, 0.48), (0.745, 0.48), (0.255, 0.612), (0.745, 0.612), (0.255, 0.742), (0.745, 0.742), (0.255, 0.874), (0.745, 0.874)]
DN4218 = [(0.235, 0.98), (0.515, 0.98), (0.655, 0.98), (0.79, 0.98)]
PAGE1 = '<mxCell id="t1" value="Page one note" style="text;html=1;" vertex="1" parent="1"><mxGeometry x="40" y="40" width="160" height="40" as="geometry"/></mxCell>'
PAGE2 = dev("p2psu", "DN4218", 60, 300, 93, 110, DN4218) + dev("p2m", "AL1422", 400, 100, 70, 240, AL1422) + dev("p2s", "PN2094", 600, 420, 40, 90, [(0.5, 0.0)])
FILE = ('<mxfile host="app.diagrams.net"><diagram id="pg1" name="Page-1"><mxGraphModel dx="800" dy="600" grid="1" gridSize="10" page="1" pageWidth="1280" pageHeight="720">'
        '<root><mxCell id="0"/><mxCell id="1" parent="0"/>%s</root></mxGraphModel></diagram>'
        '<diagram id="pg2" name="Page-2"><mxGraphModel dx="800" dy="600" grid="1" gridSize="10" page="1" pageWidth="1280" pageHeight="720">'
        '<root><mxCell id="0"/><mxCell id="1" parent="0"/>%s</root></mxGraphModel></diagram></mxfile>') % (PAGE1, PAGE2)

with sync_playwright() as pw:
    # embed.diagrams.net answers a hidden (headless) browser with 403: a visible window opens while the check runs
    br = pw.chromium.launch(channel="msedge", headless=False)
    pg = br.new_page(viewport={"width": 1500, "height": 950})

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("  function hideToast()", "  window.__toast = function (a, b, c) { toast(a, b, c); };\n  window.__post = function (m) { post(m); };\n"
                          "  window.__load = function (x) { loadDiagramIntoEditor(x, 'test'); };\n  function hideToast()", 1)
            b = b.replace("if (evt.origin !== editorOrigin) return;", "if (evt.origin !== editorOrigin) return; "
                          "try { var __m = JSON.parse(evt.data); (window.__evs = window.__evs || []).push(__m.event + ':' + (__m.format || '')); if (__m.event === 'load') window.__loads = (window.__loads || 0) + 1; "
                          "if (window.__probe && __m.event === 'export') { window.__exp = { page: __m.currentPage, xml: __m.xml }; return; } } catch (e) {}", 1)
            return route.fulfill(body=b, content_type="text/html")
        if u.netloc == HOST and n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        if u.netloc == "localhost":
            return route.abort()
        route.continue_()

    pg.route("**/*", local)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
    pg.on("dialog", lambda d: d.accept())
    pg.goto("https://" + HOST + "/ifm-drawio-libraries/" + PAGE)

    # messages
    pg.evaluate("window.__toast('Auto-arranged. Wired 3 cable(s).\\nfirst warning\\nsecond warning', 'warn', 6000)")
    items = pg.evaluate("Array.from(document.querySelectorAll('#toast li')).map(l => l.innerText)")
    title = pg.evaluate("(document.querySelector('#toast .tTitle') || {}).innerText")
    check("toast: a title and a list of warnings", title == "Auto-arranged. Wired 3 cable(s)." and items == ["first warning", "second warning"], (title, items))
    check("toast: the bell counts it", pg.inner_text("#notifBadge").strip() == "1" and pg.is_visible("#notifBadge"))
    many = "Diagram built.\\n" + "\\n".join("warning %d" % i for i in range(1, 10))
    pg.evaluate("window.__toast('%s', 'warn', 6000)" % many)
    check("toast: at most 6 warnings, the rest counted", len(pg.query_selector_all("#toast li")) == 6 and "+ 3 more" in pg.inner_text("#toast"), pg.inner_text("#toast"))
    pg.evaluate("window.__toast('Working...', '', 2000)")
    pg.click("#btnNotif")
    titles = pg.evaluate("Array.from(document.querySelectorAll('#notifPanel .nItem')).map(d => d.children[1].innerText)")
    check("panel: every result with warnings, newest first, no progress notes", titles == ["Diagram built.", "Auto-arranged. Wired 3 cable(s)."], titles)
    check("panel: all 9 warnings of the long message", len(pg.query_selector_all("#notifPanel .nItem:first-child li")) == 9)
    check("panel: opening it clears the count", not pg.is_visible("#notifBadge"))
    pg.click("#notifClear")
    check("panel: Clear empties it", pg.query_selector("#notifPanel .nItem") is None)
    pg.click("#notifClose")

    # pages: wait for the editor, load a two-page file, go to page 2, Auto-Wire
    pg.wait_for_function("window.__loads >= 1", timeout=90000)
    pg.evaluate("window.__load(%r)" % FILE)
    pg.wait_for_function("window.__loads >= 2", timeout=60000)
    pg.wait_for_timeout(1500)
    pg.evaluate("window.__post({ action: 'invokeAction', actionName: 'nextPage' })")
    pg.wait_for_timeout(1500)
    pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
    pg.wait_for_function("window.__exp", timeout=30000)
    check("editor: on page 2 before Auto-Wire", pg.evaluate("window.__exp.page") == 1, pg.evaluate("window.__exp.page"))
    pg.evaluate("window.__probe = false")
    loads = pg.evaluate("window.__loads")
    pg.click("#btnAutoWire")
    try:
        pg.wait_for_function("window.__loads > %d" % loads, timeout=60000)
    except Exception:
        print("Auto-Wire did not load a result; message:", pg.inner_text("#toast") if pg.is_visible("#toast") else "(none)", "| page errors:", errs, "| events:", pg.evaluate("(window.__evs || []).slice(-8)"), "| panel:", (pg.click("#btnNotif") or pg.inner_text("#notifList")))
        raise
    pg.wait_for_timeout(2500)
    pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
    pg.wait_for_function("window.__exp", timeout=30000)
    ex = pg.evaluate("window.__exp")
    pages = re.findall(r"<diagram\b[^>]*>(.*?)</diagram>", ex["xml"], re.S)
    edges = [len(re.findall(r'edge="1"', p)) for p in pages]
    check("Auto-Wire: page 2 is wired (24 V and the sensor's IO-Link cable)", len(pages) == 2 and edges[1] == 2, edges)
    check("Auto-Wire: page 1 is left as it was", len(pages) == 2 and edges[0] == 0 and "Page one note" in pages[0], edges)
    check("Auto-Wire: the editor shows page 2 again", ex["page"] == 1, ex["page"])

    # Quick Build on page 2 of the same file: page 1 stays, page 2 gets the new diagram, the editor stays on page 2
    pg.evaluate("window.__probe = false")
    loads = pg.evaluate("window.__loads")
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX"); pg.fill("#qbPsu", "DN4218"); pg.fill("#qbMaster", "AL1422"); pg.fill("#qbSensors", "PN2094, SM6020")
    pg.wait_for_timeout(800)
    pg.click("#qbBuild")
    pg.wait_for_function("window.__loads > %d" % loads, timeout=90000)
    pg.wait_for_timeout(2500)
    pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
    pg.wait_for_function("window.__exp", timeout=30000)
    ex = pg.evaluate("window.__exp")
    pages = re.findall(r"<diagram\b[^>]*>(.*?)</diagram>", ex["xml"], re.S)
    check("Quick Build: both pages are still there", len(pages) == 2, len(pages))
    check("Quick Build: page 1 is left as it was", len(pages) == 2 and "Page one note" in pages[0] and 'edge="1"' not in pages[0])
    check("Quick Build: page 2 has the new diagram", len(pages) == 2 and 'value="CONTROLLOGIX"' in pages[1] and 'value="SM6020"' in pages[1] and 'value="DN4218"' in pages[1])
    check("Quick Build: the editor shows page 2 again", ex["page"] == 1, ex["page"])
    br.close()

print("\n%d problems" % bad)
sys.exit(1 if bad else 0)
