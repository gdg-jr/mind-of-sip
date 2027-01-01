import subprocess, time, os, sys, shutil, json, stat, httpx
BASE = "http://127.0.0.1:8765"; DATA = "/tmp/sipdata_test"; OLD = "oldpassword123"; NEW = "brand-new-pass-77"
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
def start(extra=None, with_pw=True):
    env = dict(os.environ, SIP_SECRET="s3cret" * 8, SIP_DATA_DIR=DATA, SIP_CACHE_MINUTES="30")
    if with_pw: env["SIP_PASSWORD"] = OLD
    env.update(extra or {})
    p = subprocess.Popen([sys.executable, "serve_mock.py"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for _ in range(40):
        try: httpx.get(BASE + "/api/health", timeout=1); break
        except Exception: time.sleep(0.25)
    return p
def stop(p): p.terminate(); p.wait()
def client(): return httpx.Client(base_url=BASE, follow_redirects=False)
def login(c, pw): return c.post("/login", data={"password": pw})
def change(c, cur, new, conf=None): return c.post("/change-password", data={"current": cur, "new": new, "confirm": new if conf is None else conf})

shutil.rmtree(DATA, ignore_errors=True)
srv = start()
try:
    c1 = client(); r = login(c1, OLD)
    ok(r.status_code == 303 and "sip_session" in c1.cookies, "sign in with the original password")
    ok(c1.get("/api/config").status_code == 200, "that session works")
    ok(client().get("/change-password").status_code == 200 and "Change password" in client().get("/change-password").text, "change-password page opens without being signed in")
    ok("Change password" in client().get("/login").text, "login page has the Change password link")
    c = client()
    for label, r, expect in [("wrong current", change(c, "nope-nope-nope", NEW), "current password is wrong"),
                              ("too short", change(c, OLD, "short1"), "at least 12"),
                              ("mismatch", change(c, OLD, NEW, "something-else-12345"), "do not match"),
                              ("same as old", change(c, OLD, OLD), "different from the current")]:
        ok(r.status_code == 200 and expect in r.text, f"{label}: '{expect}'")
    ok(not os.path.exists(DATA + "/password.json"), "nothing saved after those refusals")
    r = change(c, OLD, NEW)
    ok(r.status_code == 303 and r.headers["location"] == "/login?changed=1", "valid change redirects to the sign-in page")
    raw = open(DATA + "/password.json").read()
    ok(NEW not in raw and OLD not in raw, "password.json holds no plain text")
    ok(stat.S_IMODE(os.stat(DATA + "/password.json").st_mode) == 0o600, "password.json is private (600)")
    ok("Password changed" in client().get("/login?changed=1").text, "sign-in page confirms the change")
    ok("Wrong password" in login(client(), OLD).text, "old password no longer works")
    c2 = client(); r = login(c2, NEW)
    ok(r.status_code == 303 and c2.get("/api/config").status_code == 200, "new password works")
    ok(c1.get("/api/config").status_code == 401, "the session from before the change is signed out")
    stop(srv)
    # survives a restart
    srv = start()
    c3 = client()
    ok(login(c3, NEW).status_code == 303, "after a restart the new password still works")
    ok("Wrong password" in login(client(), OLD).text, "after a restart the old one still does not")
    stop(srv)
    # SSH recovery path: change-password.sh deletes the stored hash, so SIP_PASSWORD rules again
    os.remove(DATA + "/password.json"); srv = start({"SIP_PASSWORD": "from-the-env-file-99"})
    ok(login(client(), "from-the-env-file-99").status_code == 303 and "Wrong password" in login(client(), NEW).text, "with the stored hash removed, the server's own password works again")
    stop(srv)
    # lockout through the change page
    shutil.rmtree(DATA, ignore_errors=True); srv = start(); c = client()
    for _ in range(5): change(c, "bad-bad-bad-bad", NEW)
    r = change(c, OLD, NEW)
    ok("Too many wrong attempts" in r.text and not os.path.exists(DATA + "/password.json"), "5 wrong current passwords lock the page, even for the right one")
    stop(srv)
    # unwritable folder
    srv = start({"SIP_DATA_DIR": "/proc/sipx/data"}); c = client()
    r = change(c, OLD, NEW)
    ok("could not be saved" in r.text and login(client(), OLD).status_code == 303, "if the server cannot save it, the old password stays")
    stop(srv)
    # hosted vs not hosted
    srv = start(with_pw=False)
    cfg = httpx.get(BASE + "/api/config").json()
    ok(cfg["hosted"] is False and cfg["version"] == "V97" and httpx.get(BASE + "/change-password").status_code == 404, "without a password set (your PC) there is no login or change page")
    stop(srv)

    # real browser: click through the pages
    from playwright.sync_api import sync_playwright
    shutil.rmtree(DATA, ignore_errors=True); srv = start()
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 900, "height": 700}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/"); pg.click("text=Change password"); pg.wait_for_url("**/change-password")
        pg.screenshot(path="/tmp/change_page.png")
        pg.fill("input[name=current]", OLD); pg.fill("input[name=new]", NEW); pg.fill("input[name=confirm]", NEW); pg.click("button")
        pg.wait_for_url("**/login?changed=1"); ok("Password changed" in pg.locator("form").inner_text(), "browser: success message on the sign-in page")
        pg.screenshot(path="/tmp/login_changed.png")
        pg.fill("input[name=password]", NEW); pg.click("button"); pg.wait_for_selector("h1")
        ok(pg.locator("#logoutBtn").is_visible() and not pg.locator("#noLogin").is_visible(), "browser: signed in, Log out shown, '(standalone, no login)' hidden")
        ok(pg.locator("#verLabel").inner_text() == "V97", "browser: header shows V97")
        ok(not errs, f"no page errors {errs}")
        b.close()
finally:
    try: stop(srv)
    except Exception: pass
