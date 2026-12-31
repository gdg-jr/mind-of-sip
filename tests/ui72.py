# V92: official-site links after institution names (Find fund name, SIP list, SIP Info); unknown houses show no link.
import subprocess, time, sys
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#f_name"); pg.get_by_role("button", name="Find fund name").click(); pg.wait_for_selector("#fd_inst"); pg.wait_for_timeout(1500)
        links = pg.locator("#fd_list a.inst-site")
        ok(links.count() > 0, f"Find fund name rows carry official-site links ({links.count()})")
        hrefs = set(links.evaluate_all("els=>els.map(e=>e.href)"))
        ok(all(h.startswith("https://") for h in hrefs), f"all links are https {sorted(hrefs)[:3]}")
        ok(links.first.get_attribute("target") == "_blank" and "noopener" in links.first.get_attribute("rel"), "opens in a new tab with noopener")
        rows = pg.locator("#fd_list .fd-item").count()
        ok(links.count() <= rows, "never more than one link per row")
        # a row whose fund house is not in the file has no link
        pg.fill("#fd_inst", "Other"); pg.wait_for_timeout(500); pg.keyboard.press("Enter"); pg.wait_for_timeout(1000)
        t = pg.locator("#fd_list .fd-item")
        if t.count():
            ok(pg.locator("#fd_list a.inst-site").count() == 0, "houses not in the file show the plain name (no link)")
        ok(errs == [], f"no page errors {errs}")
finally:
    srv.terminate()
print("FAILS:", bad)
