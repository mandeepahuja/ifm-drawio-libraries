"""Search Parts: find a part by part number or words and put it on the open page with its exact part number, against the real draw.io editor.

  - search: an exact part number comes first; words find parts by description (pressure 10 bar, IO-Link master EtherNet/IP); controllers by name (M580);
    library shapes without a part number (laptop); no family label (PNxxxx, AL14x2) is offered
  - Enter adds the highlighted part: the drawing gets the part with its library picture, its connection points and its exact part number as label
  - on page 2 of a two-page drawing: the part goes on page 2, page 1 stays, the editor stays on page 2
usage: python check_add_part.py [page.html]      default quote-editor.html   (needs internet; opens a visible browser window, see check_messages_pages.py)
exit 1 when a case does not give what it should.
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
TWO = ('<mxfile><diagram id="p1" name="One"><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
       '<mxCell id="n1" value="page one" style="rounded=1;fillColor=#eeeeee;" vertex="1" parent="1"><mxGeometry x="40" y="200" width="100" height="40" as="geometry"/></mxCell></root></mxGraphModel></diagram>'
       '<diagram id="p2" name="Two"><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
       '<mxCell id="n2" value="page two" style="rounded=1;fillColor=#eeeeee;" vertex="1" parent="1"><mxGeometry x="40" y="200" width="100" height="40" as="geometry"/></mxCell></root></mxGraphModel></diagram></mxfile>')


def cell_with(xml, label):
    """the opening tag of the cell labelled label (draw.io writes the attributes in its own order)"""
    for t in re.findall(r"<mxCell\b[^>]*>", xml):
        if attr(t, "value") == label:
            return t
    return None


def attr(tag, name):
    m = re.search(r"\b%s=\"([^\"]*)\"" % name, tag or "")
    return m.group(1) if m else ""


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (("   " + str(info)[:300]) if info and not ok else ""))


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=False)
    pg = br.new_page(viewport={"width": 1500, "height": 950})

    def local(route):
        u = urlparse(route.request.url)
        n = Path(unquote(u.path)).name
        if u.netloc == HOST and n == PAGE:
            b = (REPO / n).read_text("utf-8")
            b = b.replace("  function hideToast()", "  window.__post = function (m) { post(m); };\n  window.__load = function (x) { loadDiagramIntoEditor(x, 'test'); };\n  function hideToast()", 1)
            b = b.replace("if (evt.origin !== editorOrigin) return;", "if (evt.origin !== editorOrigin) return; "
                          "try { var __m = JSON.parse(evt.data); (window.__evs = window.__evs || []).push(__m.event); "
                          "if (window.__probe && __m.event === 'export') { window.__exp = { page: __m.currentPage, xml: __m.xml }; return; } } catch (e) {}", 1)
            return route.fulfill(body=b, content_type="text/html")
        if u.netloc == HOST and n and (REPO / n).is_file():
            return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
        if u.netloc == HOST:
            return route.abort()
        route.continue_()

    pg.route("**/*", local)
    pg.goto("https://%s/ifm-drawio-libraries/%s" % (HOST, PAGE))
    pg.wait_for_function("(window.__evs || []).indexOf('load') >= 0", timeout=90000)
    pg.evaluate("localStorage.setItem('ifm_whatsnew_seen', 'x')")

    def active_search_sel():
        if pg.is_visible("#topSearch") and (not pg.is_visible("#partPanel") or pg.evaluate("document.getElementById('partPanel').classList.contains('pTop')")):
            return "#topSearch"
        return "#partQuery"

    def close_part_panel():
        if pg.is_visible("#partTopClose"):
            pg.click("#partTopClose")
        elif pg.is_visible("#partClose"):
            pg.click("#partClose")

    def search(q):
        sel = active_search_sel()
        if sel == "#topSearch":
            pg.click("#topSearch")
            pg.fill("#topSearch", q)
        else:
            if not pg.is_visible("#partPanel"):
                pg.click("#btnAddPart")
            pg.fill("#partQuery", q)
        pg.wait_for_timeout(700)
        return pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pPn')).map(e => e.innerText)")

    def export():
        pg.evaluate("window.__probe = true; window.__exp = null; window.__post({ action: 'export', format: 'xml' })")
        pg.wait_for_function("window.__exp", timeout=30000)
        ex = pg.evaluate("window.__exp")
        pg.evaluate("window.__probe = false")
        return ex

    if pg.is_visible("#topSearch"):
        pg.click("#topSearch")
    else:
        pg.click("#btnAddPart")
    pg.wait_for_timeout(1500)
    r = search("PN2094")
    check("search: the exact part number comes first", r[:1] == ["PN2094"], r[:5])
    r = search("pressure 10 bar")
    descs = pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pDesc')).map(e => e.innerText.toLowerCase())")
    check("search: words find parts by description, the words together first", len(r) >= 5 and all(re.search(r"(^|[^0-9])10 bar", d) for d in descs[:5]) and all("pressure" in d for d in descs), descs[:5])
    r = search("PN 10 bar")
    check("search: a family prefix and words (PN 10 bar finds PN2094)", "PN2094" in r and all(x.startswith("PN") for x in r[:10]), r[:10])
    r = search("IO-Link master EtherNet/IP")
    check("search: an IO-Link master by its fieldbus", "AL1422" in r, r[:8])
    r = search("ethernet/ip master")
    need = ["AL1120", "AL1324", "AL1325", "AL1326", "AL1327", "AL1422", "AL1921"]
    check("search: every EtherNet/IP master, DataLine and StandardLine too (their datasheet names)", all(x in r for x in need), [x for x in need if x not in r])
    r = search("M580")
    check("search: a controller by name", any("M580" in x for x in r), r[:5])
    r = search("laptop")
    check("search: library shapes without a part number", any("Laptop" in x for x in r), r[:5])
    r = search("pressure")
    check("search: no family label is offered", not any(re.search(r"xx|x\d\b|x{2,}", x) for x in r), [x for x in r if "x" in x][:5])
    pics = pg.evaluate("document.querySelectorAll('#partList .pPic img').length")
    check("search: the list shows the pictures", pics > 0, pics)

    # add on a fresh page
    search("PN2094")
    pg.press(active_search_sel(), "Enter")
    pg.wait_for_timeout(2500)
    ex = export()
    m = cell_with(ex["xml"], "PN2094")
    check("Enter adds PN2094 with its exact part number as label", bool(m), ex["xml"][:300])
    check("the added part has its library picture and connection points", bool(m) and "image=data:image" in attr(m, "style") and "points=[[" in attr(m, "style"))
    # Check Drawing through the real editor: the new part has no cable yet
    close_part_panel()
    pg.evaluate("document.getElementById('toast').style.display = 'none'")
    pg.click("#btnCheck")
    pg.wait_for_function("document.getElementById('toast').style.display === 'block' && /Check Drawing/.test(document.getElementById('toast').innerText)", timeout=30000)
    check("Check Drawing (real editor): the added part is reported as not connected", "PN2094 is not connected" in pg.inner_text("#toast"), pg.inner_text("#toast")[:300])

    # two pages, page 2 open
    pg.evaluate("(x) => window.__load(x)", TWO)
    pg.wait_for_timeout(2500)
    pg.evaluate("window.__post({ action: 'invokeAction', actionName: 'nextPage' })")
    pg.wait_for_timeout(1500)
    search("AL1422")
    pg.press(active_search_sel(), "Enter")
    pg.wait_for_timeout(2500)
    ex = export()
    pages = re.findall(r"<diagram\b[^>]*>(.*?)</diagram>", ex["xml"], re.S)
    check("page 2: both pages are still there", len(pages) == 2, len(pages))
    check("page 2: the part is on page 2, page 1 unchanged", len(pages) == 2 and 'value="AL1422"' in pages[1] and 'value="AL1422"' not in pages[0] and "page one" in pages[0])
    check("page 2: the editor stays on page 2", ex["page"] == 1, ex["page"])
    g = re.search(r'<mxCell\b[^>]*value="AL1422"[^>]*>\s*<mxGeometry\b[^>]*\bx="(\d+)"', pages[1]) if len(pages) == 2 else None
    check("page 2: the part goes to the right of what is there", bool(g) and int(g.group(1)) >= 140 + 60, g.groups() if g else None)

    # the Quick Build draft shows the accessories' pictures (they come from ifm.com, as in the build), not placeholder boxes
    close_part_panel()
    pg.click("#btnQuickBuild")
    pg.fill("#qbPlc", "CONTROLLOGIX"); pg.fill("#qbPsu", "DN4012"); pg.fill("#qbMaster", "AL1422")
    pg.fill("#qbSensors", "PN2094(E10014), O6D100(E10015), 2x PN2515(E20717)")
    pg.wait_for_function("document.querySelectorAll('#qbDraft g.qbN').length >= 8 && !/updating/.test(document.getElementById('qbDraftNote').textContent)", timeout=30000)
    pg.wait_for_timeout(1500)
    boxes = pg.evaluate("Array.from(document.querySelectorAll('#qbDraft g.qbN')).filter(g => g.querySelector('rect')).map(g => g.querySelector('text').textContent)")
    check("Quick Build draft: the accessories show their pictures, no boxes", not boxes, boxes)

    # Search Parts inside Quick Build: a part is typed into the box it belongs in
    pg.fill("#qbPlc", ""); pg.fill("#qbPsu", "DN4012"); pg.fill("#qbMaster", "AL1422"); pg.fill("#qbSensors", "")
    pg.click("#qbSearchBtn")
    pg.wait_for_timeout(800)
    box = pg.evaluate("(() => { const r = document.getElementById('partPanel').getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + 20); return !!e && !!e.closest('#partPanel'); })()")
    check("Quick Build: Search Parts opens above the Quick Build window", pg.is_visible("#partPanel") and box)

    def labels():
        return pg.evaluate("Array.from(document.querySelectorAll('#partList .pRow .pAdd')).map(e => e.innerText)")
    r = search("laptop")
    check("Quick Build: library shapes without a part number are not offered", not any("Laptop" in x for x in r), r[:5])
    search("PN2094")
    check("Quick Build: a sensor is offered for the Sensors box", labels()[:1] == ["Add to Sensors"], labels()[:3])
    pg.press("#partQuery", "Enter")
    search("SM6020")
    pg.press("#partQuery", "Enter")
    check("Quick Build: two sensors typed into the Sensors box as a list", pg.input_value("#qbSensors") == "PN2094, SM6020", pg.input_value("#qbSensors"))
    search("DN4218")
    lab = labels()[:1]
    pg.press("#partQuery", "Enter")
    check("Quick Build: a supply goes into the Power supply box", lab == ["Add to Power supply"] and pg.input_value("#qbPsu") == "DN4012, DN4218", (lab, pg.input_value("#qbPsu")))
    search("AL1340")
    pg.press("#partQuery", "Enter")
    check("Quick Build: a master goes into the Masters box", pg.input_value("#qbMaster") == "AL1422, AL1340", pg.input_value("#qbMaster"))
    search("M580")
    pg.press("#partQuery", "Enter")
    check("Quick Build: a controller goes into the Controller box", "M580" in pg.input_value("#qbPlc").upper(), pg.input_value("#qbPlc"))
    # the cursor inside the brackets of a hub: the sensor is typed there
    pg.fill("#qbSensors", "AL2301()")
    pg.focus("#qbSensors")
    pg.evaluate("document.getElementById('qbSensors').setSelectionRange(7, 7)")
    search("IF6123")
    pg.press("#partQuery", "Enter")
    check("Quick Build: typed at the cursor, inside the hub's brackets", pg.input_value("#qbSensors") == "AL2301(IF6123)", pg.input_value("#qbSensors"))
    # Port by port: the port the cursor was in, and a master as a new card
    pg.fill("#qbSensors", "")
    pg.click("#qbModePorts")
    pg.wait_for_timeout(500)
    pg.focus("#qbp0_2p")
    search("O6D100")
    lab = labels()[:1]
    pg.press("#partQuery", "Enter")
    pg.wait_for_timeout(300)
    check("Port by port: a sensor goes on the port the cursor was in (X3)", lab == ["Add to port X3"] and pg.input_value("#qbp0_2p") == "O6D100" and "O6D100" in pg.input_value("#qbMaster"),
          (lab, pg.input_value("#qbp0_2p") if pg.query_selector("#qbp0_2p") else None, pg.input_value("#qbMaster")))
    n0 = pg.evaluate("document.querySelectorAll('#qbCards .qbCard').length")
    search("AL1422")
    pg.press("#partQuery", "Enter")
    pg.wait_for_timeout(300)
    heads = pg.evaluate("Array.from(document.querySelectorAll('#qbCards .qbCardHead input:first-child')).map(e => e.value)")
    check("Port by port: a master gets a new card", len(heads) == n0 + 1 and heads[-1] == "AL1422", heads)
    pg.click("#qbModeType")
    pg.click("#qbClose")
    pg.wait_for_timeout(300)
    check("Quick Build: closing the window closes its search panel", not pg.is_visible("#partPanel"))
    br.close()

print("\n%d problems" % bad)
sys.exit(1 if bad else 0)
