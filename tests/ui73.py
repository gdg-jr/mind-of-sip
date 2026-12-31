# V93: Official MF sites button (beside Projection) opens its own window listing the fund houses; search narrows; links https/new tab.
import subprocess, time, sys
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#f_name")
        btn = pg.get_by_role("button", name="Official MF sites"); ok(btn.count() == 1, "button exists")
        names = pg.locator("#f_name").locator("xpath=ancestor::div[contains(@class,'card')][1]").locator("button").all_inner_texts()
        i = names.index("Projection") if "Projection" in names else -1
        ok(i >= 0 and names[i + 1] == "Official MF sites", f"sits right after Projection {names[-4:]}")
        btn.click(); pg.wait_for_selector("#sitesmodal #sites_list .site-row")
        n = pg.locator("#sites_list .site-row").count(); ok(n == 48, f"48 fund houses listed ({n})")
        hrefs = pg.locator("#sites_list a.site-open").evaluate_all("els=>els.map(e=>e.href)")
        ok(all(h.startswith("https://") for h in hrefs) and len(set(hrefs)) >= 45, "all https, distinct")
        a = pg.locator("#sites_list a.site-open").first
        ok(a.get_attribute("target") == "_blank" and "noopener" in a.get_attribute("rel"), "new tab + noopener")
        pg.fill("#sites_q", "hdfc"); pg.wait_for_timeout(200)
        ok(pg.locator("#sites_list .site-row").count() == 1 and "HDFC" in pg.locator("#sites_list").inner_text(), "search narrows to HDFC")
        ok("1 of 48" in pg.locator("#sites_count").inner_text(), "count line")
        pg.fill("#sites_q", "zzzz"); pg.wait_for_timeout(200)
        ok(pg.locator("#sites_list .site-row").count() == 0 and "No fund house" in pg.locator("#sites_list").inner_text(), "no match message")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(200); ok(pg.locator("#sitesmodal").count() == 0, "Esc closes")
        btn.click(); pg.wait_for_selector("#sitesmodal"); pg.locator("#sitesmodal .xclose").click(); pg.wait_for_timeout(200); ok(pg.locator("#sitesmodal").count() == 0, "red cross closes")
        pg.get_by_role("button", name="Projection").click(); pg.wait_for_selector("#projmodal"); ok(pg.locator("#sitesmodal").count() == 0, "Projection still opens its own window")
        ok(errs == [], f"no page errors {errs}")
finally:
    srv.terminate()
print("FAILS:", bad)
