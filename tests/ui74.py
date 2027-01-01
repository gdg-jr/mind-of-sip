# V93: the account list is saved only on request: blinking row numbers, Update my saved list button, saved pop-up, Log out question, import question, delete account.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui")
env = dict(os.environ, SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="s" * 40, SIP_SIGNUP="open", SIP_DATA_DIR=d, SIP_PASSWORD="admin-long-password-1", ANYFUND="1")
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); time.sleep(3.5)
B = "http://127.0.0.1:8765/"; PW = "first long password!"
def api_list(pg): return pg.evaluate("fetch('/api/list').then(r => r.json())")
def n_saved(pg): return len(api_list(pg)["entries"])
def blink(pg): return pg.locator("#sipbody td.num .live, td.num .live").count()
def add(pg, name): pg.fill("#f_name", name); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); time.sleep(.3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); errs = []
        pg = b.new_context(viewport={"width": 1400, "height": 1000}).new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("dialog", lambda dl: dl.accept())
        pg.goto(B); pg.wait_for_selector("#au_email"); pg.click("#au_toggle")
        pg.fill("#au_first", "Gee"); pg.fill("#au_last", "Dee"); pg.fill("#au_user", "gdg"); pg.fill("#au_email", "g@example.com"); pg.fill("#au_pw", PW); pg.fill("#au_pw2", PW); pg.click("#au_go")
        pg.wait_for_selector("#au_note"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name")
        ok(pg.locator("#updateDb").count() == 1 and pg.locator("#updateDb").is_disabled(), "Update button exists top right and is greyed out with nothing to save")
        add(pg, "HDFC Flexi Cap Fund Direct Growth"); time.sleep(1.2)
        ok(n_saved(pg) == 0, "no autosave: nothing on the server after a new line")
        ok(blink(pg) == 1, "the new row's number blinks green")
        ok("1 unsaved" in pg.inner_text("#saveState") and "(1)" in pg.inner_text("#updateDb") and not pg.locator("#updateDb").is_disabled(), "header + button show 1 change")
        pg.click("#updateDb"); pg.wait_for_selector("#savedmodal")
        ok("The data is updated for your portfolio" in pg.inner_text("#saved_msg") and "Export list to Excel" in pg.inner_text("#saved_msg"), "saved pop-up text")
        pg.click("#saved_ok"); time.sleep(.3)
        ok(n_saved(pg) == 1 and blink(pg) == 0 and pg.locator("#updateDb").is_disabled(), "saved: blinking stops, button greyed")
        ok(pg.inner_text("#saveState") == "Hi, Gee", "header back to Hi, Gee")
        add(pg, "SBI Bluechip Fund Direct Growth"); ok(blink(pg) == 1, "only the new row blinks (1 of 2)")
        pg.click("#updateDb"); pg.wait_for_selector("#savedmodal"); pg.click("#saved_ok"); time.sleep(.3)
        # Remove one line: counts as a change, nothing to blink
        pg.reload(); pg.wait_for_selector("#f_name"); time.sleep(.5); ok(blink(pg) == 0, "after a reload nothing blinks")
        # Log out with unsaved change: Cancel, No, Yes
        add(pg, "Axis Bluechip Fund Direct Growth")
        pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#logoutmodal"); ok("not saved yet" in pg.inner_text("#logout_msg"), "Log out asks about unsaved change")
        pg.click("#logout_cancel"); time.sleep(.2); ok(pg.locator("#logoutmodal").count() == 0 and pg.locator("#f_name").count() == 1, "Cancel stays on the page")
        pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#logoutmodal"); pg.click("#logout_no"); pg.wait_for_selector("#au_email", timeout=15000)
        pg.fill("#au_email", "gdg"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name"); time.sleep(.5)
        ok(n_saved(pg) == 2, "No at logout: the change was thrown away (2 lines)")
        add(pg, "Axis Bluechip Fund Direct Growth")
        pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#logoutmodal"); pg.click("#logout_yes"); pg.wait_for_selector("#savedmodal")
        ok(pg.locator("#saved_export").count() == 1 and pg.locator("#saved_logout").count() == 1, "Yes: saved pop-up offers Export list to Excel and Log out")
        with pg.expect_download() as dl: pg.click("#saved_export")
        ok(dl.value.suggested_filename.endswith(".xlsx"), "Export downloads the xlsx")
        pg.click("#saved_logout"); pg.wait_for_selector("#au_email", timeout=15000)
        pg.fill("#au_email", "gdg"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name"); time.sleep(.5)
        ok(n_saved(pg) == 3, "Yes at logout: 3 lines saved")
        pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#au_email", timeout=15000); ok(True, "no change: Log out goes straight through")
        pg.fill("#au_email", "gdg"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name"); time.sleep(.5)
        # edit a saved line (remove one) -> counted
        pg.click("#removeAll") if pg.locator("#removeAll").count() else None
        # Import: export first to get a real file, then import it back (same list -> no question)
        with pg.expect_download() as dl: pg.get_by_role("button", name="Export list to Excel").click()
        path = d + "/mine.xlsx"; dl.value.save_as(path)
        pg.set_input_files("input[type=file]", path); time.sleep(1.5)
        ok(pg.locator("#importmodal").count() == 0, "importing the same list: no question")
        ok(blink(pg) == 0, "same list: nothing blinks")
        # a different file: add a line and save, then import the OLDER file (3 lines vs 4 saved)
        add(pg, "Kotak Flexicap Fund Direct Growth"); pg.click("#updateDb"); pg.wait_for_selector("#savedmodal"); pg.click("#saved_ok"); time.sleep(.3)
        pg.set_input_files("input[type=file]", path); pg.wait_for_selector("#importmodal")
        ok("not the same" in pg.inner_text("#import_msg") and "Are you sure" in pg.inner_text("#import_msg"), "different file: are-you-sure pop-up")
        pg.click("#import_no"); time.sleep(.3); ok(pg.locator("#entries tbody tr").count() == 4 and blink(pg) == 0, "No: the list on screen is unchanged")
        pg.set_input_files("input[type=file]", path); pg.wait_for_selector("#importmodal"); pg.click("#import_yes"); time.sleep(.5)
        ok(pg.locator("#entries tbody tr").count() == 3 and blink(pg) == 3 and n_saved(pg) == 4, "Yes: 3 imported lines blink, nothing saved by the import itself")
        ok("(7)" in pg.inner_text("#updateDb"), "button counts 3 changed + 4 replaced saved lines: " + pg.inner_text("#updateDb"))
        pg.reload(); time.sleep(.3)
        ok(n_saved(pg) == 4, "reload (beforeunload accepted) keeps the saved 4")
        ok(not errs, "no page errors " + str(errs[:2]))
        b.close()
    # ---- delete account removes the user's list rows; lock changes nothing ----
    import sqlite3
    con = sqlite3.connect(d + "/t.db"); uid = con.execute("select id from users where username='gdg'").fetchone()[0]
    rows = lambda: con.execute("select count(*) from sip_rows where user_id=?", (uid,)).fetchone()[0]
    import urllib.request, json
    def call(method, path, body=None, cookie=None):
        rq = urllib.request.Request(B.rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json", **({"Cookie": cookie} if cookie else {})})
        try: return urllib.request.urlopen(rq).status
        except urllib.error.HTTPError as e: return e.code
    import http.cookiejar
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def adm(method, path, body=None):
        rq = urllib.request.Request(B.rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
        try: return op.open(rq).status
        except urllib.error.HTTPError as e: return e.code
    adm_login = adm("POST", "/api/auth/shared", {"password": "admin-long-password-1"})
    before = rows()
    lock = adm("POST", f"/api/admin/users/{uid}/lock", {"locked": True}); unl = adm("POST", f"/api/admin/users/{uid}/lock", {"locked": False})
    ok(before == 4 and rows() == 4, f"admin lock/unlock leaves the list alone ({before} rows, login {adm_login}, lock {lock}/{unl})")
    ok(adm("DELETE", f"/api/admin/users/{uid}") == 200 and rows() == 0 and con.execute("select count(*) from users where id=?", (uid,)).fetchone()[0] == 0, "delete account removes every list row and the account")
finally: srv.terminate()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
