"""The editor's Save button: the file is saved where and under the name the user chooses.

  - with the system "Save as" dialog (showSaveFilePicker, Edge / Chrome): it is offered the diagram title as the name, the file gets the diagram, the page says
    where it went, and the next save opens in the same folder (startIn = the last file)
  - cancelling the dialog saves nothing and says nothing
  - without that dialog (other browsers): the name is asked, ".drawio" is added, and the file is downloaded under that name
The editor's save message is played to the page (the dialog is a stub), so no editor and no internet are needed.
usage: python check_save.py [page.html]      default quote-editor.html
exit 1 when a case does not give what it should.
"""
import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
XML = '<mxfile><diagram id="a" name="Page-1"><mxGraphModel><root><mxCell id="0"/></root></mxGraphModel></diagram></mxfile>'
bad = 0

STUB = """
window.__saves = []; window.__pickerOpts = []; window.__cancel = false;
window.showSaveFilePicker = function (opts) {
  window.__pickerOpts.push({ suggestedName: opts.suggestedName, startIn: opts.startIn ? opts.startIn.name : null, ext: JSON.stringify(opts.types) });
  if (window.__cancel) { var e = new Error('cancelled'); e.name = 'AbortError'; return Promise.reject(e); }
  var name = window.__nextName || opts.suggestedName;
  var h = { name: name, createWritable: function () { var buf = []; return Promise.resolve({ write: function (b) { return (typeof b === 'string' ? Promise.resolve(b) : b.text()).then(function (t) { buf.push({ t: t, size: typeof b === 'string' ? b.length : b.size, type: b.type || '' }); }); },
    close: function () { window.__saves.push({ name: name, text: buf.map(function (x) { return x.t; }).join(''), size: buf.reduce(function (s, x) { return s + x.size; }, 0), type: buf.length ? buf[0].type : '' }); return Promise.resolve(); } }); } };
  return Promise.resolve(h);
};
"""


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (("   " + str(info)[:300]) if info and not ok else ""))


def save(pg, title):
    pg.evaluate("""(a) => window.dispatchEvent(new MessageEvent('message', { origin: 'https://embed.diagrams.net', data: JSON.stringify({ event: 'save', xml: a[0], title: a[1] }) }))""", [XML, title])
    pg.wait_for_timeout(500)


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge")

    def page(stub):
        pg = br.new_page(accept_downloads=True)

        def local(route):
            u = urlparse(route.request.url)
            n = Path(unquote(u.path)).name
            if u.netloc == "localhost" and n and (REPO / n).is_file():
                if n == PAGE:
                    b = (REPO / n).read_text("utf-8")
                    if stub:
                        b = b.replace("<script>", "<script>" + STUB + "</script><script>", 1)
                    else:
                        b = b.replace("<script>", "<script>delete window.showSaveFilePicker; window.showSaveFilePicker = undefined;</script><script>", 1)
                    return route.fulfill(body=b, content_type="text/html")
                return route.fulfill(path=REPO / n)
            if u.netloc == "cdn.jsdelivr.net":      # the Excel library of the quote
                return route.continue_()
            route.abort()

        pg.route("**/*", local)
        pg.goto("http://localhost/" + PAGE)
        pg.wait_for_timeout(800)
        return pg

    pg = page(True)
    save(pg, "Line 4 conveyor")
    o, s = pg.evaluate("window.__pickerOpts"), pg.evaluate("window.__saves")
    check("Save as dialog: offered the diagram title as the name", len(o) == 1 and o[0]["suggestedName"] == "Line 4 conveyor.drawio", o)
    check("Save as dialog: only .drawio files", len(o) == 1 and ".drawio" in o[0]["ext"], o)
    check("Save as dialog: the file gets the diagram", len(s) == 1 and s[0]["text"] == XML, s)
    check("Save as dialog: the page says where it went", "Saved Line 4 conveyor.drawio" in pg.inner_text("#toast"), pg.inner_text("#toast"))
    pg.evaluate("window.__nextName = 'Customer A - rev 2.drawio'")
    save(pg, "Line 4 conveyor")
    o = pg.evaluate("window.__pickerOpts")
    check("Save as dialog: the next save opens in the same folder", len(o) == 2 and o[1]["startIn"] == "Line 4 conveyor.drawio", o)
    save(pg, "Line 4 conveyor")
    o = pg.evaluate("window.__pickerOpts")
    check("Save as dialog: the next name offered is the one chosen last", len(o) == 3 and o[2]["suggestedName"] == "Customer A - rev 2.drawio", o)
    pg.evaluate("window.__cancel = true; document.getElementById('toast').style.display = 'none'")
    n0 = len(pg.evaluate("window.__saves"))
    save(pg, "Line 4 conveyor")
    check("Save as dialog: cancel saves nothing and says nothing", len(pg.evaluate("window.__saves")) == n0 and not pg.is_visible("#toast"))

    # the PNG image and the quote get the same dialog, in the folder of the last file saved
    pg.evaluate("window.__cancel = false; window.__nextName = null")
    png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    pg.evaluate("""(d) => window.dispatchEvent(new MessageEvent('message', { origin: 'https://embed.diagrams.net', data: JSON.stringify({ event: 'export', format: 'png', data: d }) }))""", png)
    pg.wait_for_timeout(600)
    o, s = pg.evaluate("window.__pickerOpts"), pg.evaluate("window.__saves")
    check("PNG export: the Save as dialog, PNG only, in the last folder", o[-1]["suggestedName"].endswith(".png") and "image/png" in o[-1]["ext"] and o[-1]["startIn"] is not None, o[-1])
    check("PNG export: the file gets the image", s[-1]["name"].endswith(".png") and s[-1]["size"] > 60 and s[-1]["type"] == "image/png", {k: s[-1][k] for k in ("name", "size", "type")})
    check("PNG export: the page says where it went", "Diagram image saved as" in pg.inner_text("#toast"), pg.inner_text("#toast"))
    pg.wait_for_function("typeof XLSX !== 'undefined'", timeout=30000)
    qx = ('<mxfile><diagram id="a" name="Page-1"><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
          '<mxCell id="c" value="Customer: Acme" style="text;" vertex="1" parent="1"><mxGeometry x="0" y="0" width="100" height="20" as="geometry"/></mxCell>'
          '<mxCell id="m" value="AL1422" style="shape=image;" vertex="1" parent="1"><mxGeometry x="100" y="100" width="70" height="240" as="geometry"/></mxCell>'
          '</root></mxGraphModel></diagram></mxfile>')
    pg.evaluate("""(x) => window.dispatchEvent(new MessageEvent('message', { origin: 'https://embed.diagrams.net', data: JSON.stringify({ event: 'export', format: 'xml', xml: x }) }))""", qx)
    pg.wait_for_function("window.__saves.length && /\\.xlsx$/.test(window.__saves[window.__saves.length - 1].name)", timeout=30000)
    o, s = pg.evaluate("window.__pickerOpts"), pg.evaluate("window.__saves")
    check("Quote: the Save as dialog, Excel only, named after the customer", o[-1]["suggestedName"].startswith("ifm-Quote-Acme-") and o[-1]["suggestedName"].endswith(".xlsx") and "spreadsheetml" in o[-1]["ext"], o[-1])
    check("Quote: the file is an Excel workbook", s[-1]["size"] > 2000 and s[-1]["text"].startswith("PK"), {k: s[-1][k] for k in ("name", "size")})
    check("Quote: the page says where it went", "Quote saved as ifm-Quote-Acme-" in pg.inner_text("#toast"), pg.inner_text("#toast"))
    pg.close()

    pg = page(False)
    pg.once("dialog", lambda d: d.accept("Pump skid quote"))
    with pg.expect_download() as dl:
        save(pg, "Line 4 conveyor")
    check("no Save as dialog: the name is asked, .drawio added, the file downloaded under it", dl.value.suggested_filename == "Pump skid quote.drawio", dl.value.suggested_filename)
    pg.once("dialog", lambda d: d.dismiss())
    save(pg, "Line 4 conveyor")
    check("no Save as dialog: cancelling the name saves nothing", "Saved" not in (pg.inner_text("#toast") if pg.is_visible("#toast") else "") or "Pump skid" in pg.inner_text("#toast"))
    br.close()

print("\n%d problems" % bad)
sys.exit(1 if bad else 0)
