"""The top bar fits without scrolling, and the file tools sit in the editor's toolbar row next to draw.io's Save button, against the real draw.io editor.

Purpose: at common window widths (1024 to 1920 px):
  - the top bar does not scroll and the bell (Messages) is fully on screen
  - Open .drawio, Bring Cables to Front and Export Diagram (.png) sit left of draw.io's Save button, level with it, and never over
    one of draw.io's own toolbar tools (their extent is measured inside the editor frame)
  - where there is no room for every label, the short labels or a More menu are used; the menu opens, and closes again
  - Open .drawio still opens the file picker
Tested: python check_toolbar.py [page.html] [folder]   (default quote-editor.html; a folder saves a picture of the toolbar row per width)
On: Windows, Microsoft Edge through Playwright, a visible window (embed.diagrams.net answers a hidden browser with 403).
Tests: this file is the test; exit 1 when a case does not give what it should.
Source: draw.io's Save button and toolbar are read from the editor frame (classes gePrimaryBtn, geToolbar).
Limits: draw.io's own layout may change with its releases; the widths of its toolbar are in DRAWIO_TOOLS of the page, measured 2026-12.
"""
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PAGE = sys.argv[1] if len(sys.argv) > 1 else "quote-editor.html"
SHOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None
HOST = "mandeepahuja.github.io"
bad = 0


def check(name, ok, info=""):
    global bad
    bad += not ok
    print(("OK   " if ok else "FAIL ") + name + (("   " + str(info)[:300]) if info and not ok else ""))


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=False)
    for w in (1024, 1100, 1280, 1366, 1536, 1920):
        pg = br.new_page(viewport={"width": w, "height": 860})

        def local(route):
            u = urlparse(route.request.url)
            n = Path(unquote(u.path)).name
            if u.netloc == HOST and n and (REPO / n).is_file():
                return route.fulfill(path=REPO / n, headers={"access-control-allow-origin": "*"})
            route.continue_()

        pg.route("**/*", local)
        pg.add_init_script("try { localStorage.setItem('ifm_whatsnew_seen', 'x'); } catch (e) {}")
        pg.goto("https://" + HOST + "/ifm-drawio-libraries/" + PAGE)
        fr = None
        for _ in range(90):
            pg.wait_for_timeout(1000)
            fr = next((f for f in pg.frames if "diagrams.net" in f.url), None)
            try:
                if fr and fr.evaluate("Array.from(document.querySelectorAll('.gePrimaryBtn')).some(e => e.getBoundingClientRect().width > 0 && e.innerText.trim() === 'Save') && !!document.querySelector('.geToolbar')"):
                    break
            except Exception:
                pass
        pg.wait_for_timeout(1500)
        if pg.is_visible("#qbTip"):
            pg.click("#qbTipLater")
        top = pg.evaluate("(() => { const t = document.getElementById('topbar'); const b = document.getElementById('btnNotif').getBoundingClientRect(); return [t.scrollWidth, t.clientWidth, b.right, window.innerWidth, t.offsetHeight]; })()")
        check("%d px: the top bar stays single-row and does not scroll" % w, top[0] <= top[1] and top[4] <= 54, top)
        check("%d px: the bell is fully on screen" % w, top[2] <= top[3], top)
        rq = pg.evaluate("(() => { const r = document.getElementById('btnRequestPart').getBoundingClientRect(); const pb = document.getElementById('btnPasteBom').getBoundingClientRect(); return [r.width > 0 && r.right <= window.innerWidth && r.top < 52, !!document.getElementById('btnRequestPart').closest('#topbar'), pb.width > 0 && pb.right <= window.innerWidth && pb.top < 52, !!document.getElementById('btnPasteBom').closest('#topbar')]; })()")
        check("%d px: Paste BOM and Request Missing Part are in the single-row top bar, on screen" % w, all(rq), rq)
        off = pg.evaluate("(() => { const r = document.getElementById('editorFrame').getBoundingClientRect(); return [r.left, r.top]; })()")
        ed = fr.evaluate("""(() => {
          const sb = Array.from(document.querySelectorAll('.gePrimaryBtn')).filter(e => e.getBoundingClientRect().width > 0 && e.innerText.trim() === 'Save')[0];
          const s = sb.getBoundingClientRect(); let right = 0;
          document.querySelectorAll('.geToolbar *').forEach(e => { const r = e.getBoundingClientRect(); if (r.width > 0 && r.height > 0 && r.right < s.left) right = Math.max(right, r.right); });
          return { save: [s.left, s.top, s.height], tools: right };
        })()""")
        bar = pg.evaluate("(() => { const r = document.getElementById('editorBar').getBoundingClientRect(); return [r.left, r.right, r.top, r.height, document.getElementById('editorBar').classList.contains('menu'), document.getElementById('btnExportPng').textContent]; })()")
        save_l, save_t = off[0] + ed["save"][0], off[1] + ed["save"][1]
        tools_r = off[0] + ed["tools"]
        mode = "menu" if bar[4] else ("short" if bar[5] == "PNG" else "full")
        print("     %d px: %s labels, room %d px" % (w, mode, save_l - tools_r))
        check("%d px: the file tools end left of Save" % w, bar[1] <= save_l - 2, (bar, save_l))
        check("%d px: the file tools do not cover a draw.io tool" % w, bar[0] >= tools_r + 2, (bar, tools_r))
        check("%d px: the file tools are level with Save" % w, abs(bar[2] - save_t) <= 1 and abs(bar[3] - ed["save"][2]) <= 1, (bar, save_t, ed["save"]))
        btm = pg.evaluate("(() => { const d = document.getElementById('bottomTools'); const r = d.getBoundingClientRect(); return [r.left >= 0, r.right <= window.innerWidth, !!document.getElementById('btnCablesFront').closest('#bottomTools'), d.querySelectorAll('button').length]; })()")
        check("%d px: unified bottom dock holds all 5 canvas/cable tools on screen" % w, btm == [True, True, True, 5], btm)
        if SHOTS:
            SHOTS.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(SHOTS / ("toolbar_%d.png" % w)))
        if bar[4]:
            pg.click("#btnEditorMore")
            vis = pg.is_visible("#btnExportPng")
            if SHOTS:
                pg.screenshot(path=str(SHOTS / ("toolbar_%d_menu.png" % w)), clip={"x": 0, "y": 0, "width": w, "height": 220})
            pg.mouse.click(w // 2, 500)
            pg.wait_for_timeout(300)
            check("%d px: the More menu opens and closes again" % w, vis and not pg.is_visible("#btnExportPng"), vis)
        if w == 1366:
            with pg.expect_file_chooser(timeout=5000) as fc:
                pg.click("#btnOpen")
            check("Open .drawio opens the file picker", fc.value is not None)
        pg.close()
    br.close()

print("\n%d problems" % bad)
sys.exit(1 if bad else 0)
