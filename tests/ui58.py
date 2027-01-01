# V93: the React build is the only page at "/"; the retired "/classic" and "/next" addresses go to it; no link to a classic page any more.
import subprocess, time, sys, httpx
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    B = "http://127.0.0.1:8765"
    r = httpx.get(B + "/"); c = httpx.get(B + "/classic", follow_redirects=False); c2 = httpx.get(B + "/classic", follow_redirects=True); n = httpx.get(B + "/next", follow_redirects=False); n2 = httpx.get(B + "/next", follow_redirects=True)
    ok("/static/react/assets" in r.text, "/ serves the React build")
    ok(c.status_code == 307 and c.headers["location"] == "/" and c2.text == r.text, "/classic goes to the main page")
    ok(httpx.get(B + "/static/index.html").status_code == 404, "the old classic file is gone")
    ok(n.status_code == 307 and n.headers["location"] == "/" and n2.text == r.text, "/next goes to the main page")
    ok(r.headers.get("cache-control") == "no-store", "the page is not cached")
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B + "/"); pg.wait_for_selector("#f_name"); time.sleep(.5)
        ok(pg.locator("#verLabel").inner_text() == "V96", "main page shows V96")
        ok(pg.locator("#previewTag").count() == 0 and "React preview" not in pg.inner_text("body"), "no 'React preview' tag")
        ok(pg.locator("#classicLink").count() == 0 and "Classic page" not in pg.inner_text("body"), "no link to a classic page")
        pg.goto(B + "/classic"); pg.wait_for_selector("#f_name"); ok(pg.url.rstrip("/") == B, "typing /classic lands on the main page")
        ok(errs == [], f"no page errors {errs}"); b.close()
finally:
    srv.terminate()
print("FAILS:", bad)
