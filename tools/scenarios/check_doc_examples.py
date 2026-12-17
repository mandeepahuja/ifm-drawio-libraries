"""Runs every Quick Build example written in the documentation through the real page, so a document can never show an example that does not work.

It reads the inline code spans of QUICK-BUILD-GUIDE.md and QUICK-BUILD-CHEATSHEET.md and the <code> examples of the in-app help, keeps the ones that
look like Quick Build input (they have brackets, @, or a quantity), types each into the right box and reports
  - parts that are Not found,
  - cable warnings (cordset, wirable connector on one end, coding),
  - port warnings (a port cannot carry a signal),
unless the example is one the text marks as a warning ("(warns)" in the help, or a known negative example).
usage: python check_doc_examples.py [page.html]
exit 1 when a positive example gives a problem or a negative example gives none.
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"

# examples the documentation shows as warnings on purpose
NEGATIVE = [r"@ EVC004", r"EVC810 \+ E11686 12 m$", r"PN2094\+E10014", r"AL1921 \(PN2094 @ EVC013\)"]
# warnings every partial example gets because the system is not complete
IGNORE = re.compile(r"No 24 V DC power supply|No PLC or switch|has no IO-Link master yet|No IO-Link master yet")
PART = re.compile(r"^(\d+x\s*)?(AL1\d{3}|AL2\d{3}|AL5\d{3}|PN\d|DP\d|O6D|IF\d|IFS|SM\d|VVB|TW\d|TSM|JN\d|SR\d|SN\d|PA\d|E1\d{4}|AE\d|CR1)")


def spans():
    out = {}
    for f in ("QUICK-BUILD-GUIDE.md", "QUICK-BUILD-CHEATSHEET.md"):
        for m in re.finditer(r"`([^`\n]+)`", (REPO / f).read_text("utf-8")):
            out.setdefault(m.group(1).replace("\\|", "|").strip(), f)
    html = (REPO / "quote-editor-beta.html").read_text("utf-8")
    for m in re.finditer(r"<code>([^<]+)</code>", html):
        t = m.group(1).replace("&amp;", "&").strip()
        out.setdefault(t, "help")
    keep = {}
    for t, f in out.items():
        if t.startswith("DN") or "E12788" in t and "(" not in t:      # power supply box examples
            continue
        if not PART.match(t) or not re.search(r"[(@+]|^\d+x", t):
            continue
        if len(t) > 140 or "..." in t or "ZZ" in t:
            continue
        keep[t] = f
    return keep


def main():
    ex = spans()
    bad = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        pg = br.new_page(viewport={"width": 1400, "height": 1000})

        def local(route):
            u = urlparse(route.request.url)
            if u.netloc == "media.ifm.com":
                return route.abort()
            n = Path(unquote(u.path)).name
            if n and (REPO / n).is_file():
                return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
            route.abort()

        pg.route("**/*", local)
        pg.goto("http://localhost/" + PAGE)
        pg.click("#btnQuickBuild")
        for t, f in sorted(ex.items()):
            master_box = bool(re.match(r"^(\d+x\s*)?AL1\d{3}", t))
            pg.fill("#qbPlc", "CONTROLLOGIX"); pg.fill("#qbPsu", "DN4012")
            pg.fill("#qbMaster", t if master_box else "AL1422"); pg.fill("#qbSensors", "" if master_box else t)
            pg.wait_for_selector("#qbPreview table"); pg.wait_for_timeout(450)
            warns = [w for w in pg.evaluate("Array.from(document.querySelectorAll('#qbPreview .qbWarn')).map(w => w.innerText.trim().replace(/\\s+/g,' '))") if not IGNORE.search(w)]
            nf = pg.evaluate("Array.from(document.querySelectorAll('#qbPreview tr')).filter(r => r.cells && r.cells[3] && /Not found/.test((r.cells[3].querySelector(':scope > .qbBadge')||{innerText:''}).innerText)).map(r => r.cells[1].innerText.trim())")
            neg = any(re.search(p, t) for p in NEGATIVE)
            problem = bool(warns or nf)
            ok = problem if neg else not problem
            bad += not ok
            print(("OK   " if ok else "FAIL ") + ("[neg] " if neg else "      ") + t[:78].ljust(80) + f.ljust(24) + ("" if ok or not problem else " | " + "; ".join(nf + warns)[:150]))
        br.close()
    print(f"\n{len(ex)} examples, {bad} problem{'s' if bad != 1 else ''}")
    sys.exit(1 if bad else 0)


main()
