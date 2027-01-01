import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V95: the top section: small brightness button that opens and folds itself, big 'Hi, name', Account window with both sections folded,
# 'Import transactions' looking like 'Choose File'. (The blank amount is tested in ui63.) Computer and phone width.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui"); url = "sqlite:///" + d + "/t.db"; PW = "first long password!"
os.environ.update(SIP_ACCOUNTS="1", SIP_DB_URL=url, SIP_SECRET="s" * 40, SIP_DATA_DIR=d)
sys.path.insert(0, _ROOT)
from app import db, accounts
db.init(url); db.create_user("old@example.com", accounts.hash_password(PW))          # an account without a name yet
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, ANYFUND="1")); time.sleep(3.5)
SHOTS = os.environ.get("SHOTS")                # a folder: keep pictures there to look at
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); errs = []
        for w, h in ((1400, 900), (390, 844)):
            pg = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if SHOTS else 1).new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
            shot = lambda n: SHOTS and pg.screenshot(path=f"{SHOTS}/{w}-{n}.png")
            pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#au_email"); pg.fill("#au_email", "old@example.com"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name")
            fits = lambda: pg.evaluate("document.documentElement.scrollWidth <= innerWidth")
            small = lambda: pg.locator("#th_open").count() == 1 and pg.locator("#th_level").count() == 0
            # brightness
            ok(small(), f"{w}px: brightness starts small"); sw = pg.locator("#th_open").bounding_box()["width"]; shot("small")
            pg.click("#th_open"); big = pg.locator(".hdrright .seg").bounding_box(); shot("open")
            ok(big["width"] > 2 * sw and fits(), f"{w}px: it opens when selected ({sw:.0f} -> {big['width']:.0f}px) and the page still fits")
            pg.mouse.click(300 if w > 700 else 20, h - 20); ok(small(), f"{w}px: a click elsewhere folds it")
            pg.click("#th_open"); pg.keyboard.press("ArrowRight"); time.sleep(.2)
            ok(pg.input_value("#th_level") == "1", f"{w}px: the slider has the focus, arrow keys work")
            pg.keyboard.press("Escape"); ok(small() and pg.evaluate("document.activeElement.id") == "th_open", f"{w}px: Esc folds it and the focus stays there")
            pg.click("#th_open"); s = pg.locator("#th_level").bounding_box(); y = s["y"] + s["height"] / 2
            pg.mouse.move(s["x"] + 10, y); pg.mouse.down(); pg.mouse.move(s["x"] + s["width"] / 2, y); time.sleep(3.5)
            ok(not small(), f"{w}px: it does not fold in the middle of a drag")
            pg.mouse.up(); time.sleep(3.5); ok(small(), f"{w}px: it folds by itself 3 seconds after the last use")
            lv = int(pg.evaluate("localStorage.getItem('sip-level')")); ok(30 < lv < 70, f"{w}px: the chosen level is kept ({lv})")
            pg.click("#th_open"); pg.click("#th_dark"); ok(small(), f"{w}px: pressing Dark folds it"); shot("dark")
            pg.click("#th_open"); pg.click("#th_light")
            # greeting
            st = pg.evaluate("(() => { const c = getComputedStyle(document.querySelector('#saveState')); return [parseFloat(c.fontSize), +c.fontWeight]; })()")
            ok(pg.inner_text("#saveState").startswith("Hi, ") and st[0] >= 17 and st[1] >= 700, f"{w}px: the greeting is big and bold {st}")
            # the two file buttons
            look = "(a) => { const c = getComputedStyle(document.querySelector(a[0]), a[1]); return ['backgroundColor','color','fontSize','fontFamily','borderTopColor','borderTopWidth','borderRadius','paddingLeft'].map((k) => c[k]); }"
            x, y = pg.evaluate(look, ["#xl", "::file-selector-button"]), pg.evaluate(look, ["#impBtn", None]); ok(x == y, f"{w}px: Import transactions looks like Choose File {x[:3]}")
            # account window
            pg.click("#settingsBtn"); pg.click("#accountBtn"); pg.wait_for_selector("#ac_email"); shot("account")
            ok(pg.locator("#acctmodal details").count() == 2 and pg.locator("#acctmodal details[open]").count() == 0, f"{w}px: both account sections start folded")
            ok(w < 700 or pg.locator("#ac_missing").is_visible(), f"{w}px: the reminder to add a name is still seen")
            pg.click("#acctmodal summary:has-text('Change password')"); ok(pg.locator("#ac_cur").is_visible() and not pg.locator("#ac_first").is_visible(), f"{w}px: a section opens when selected")
            pg.click("#acctmodal summary:has-text('Your name')"); pg.fill("#ac_first", "A" * 90); pg.fill("#ac_last", "B"); pg.fill("#ac_user", "oldtimer"); pg.click("#ac_pfgo"); pg.wait_for_selector("#ac_pfmsg"); pg.keyboard.press("Escape")
            ok(fits(), f"{w}px: a very long name does not push the page wider")
        ok(not errs, "no page errors " + str(errs[:2]))
finally:
    srv.terminate()
print("FAILS:", bad)
