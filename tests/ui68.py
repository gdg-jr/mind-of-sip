# V93: accounts mode in the browser: sign-in screen, create account, import the old browser list, list saved on the server,
# two browsers (conflict), change password, log out, delete account.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui")
env = dict(os.environ, SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="s" * 40, SIP_SIGNUP="open", SIP_DATA_DIR=d, ANYFUND="1")
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); time.sleep(3.5)
B = "http://127.0.0.1:8765/"
PW, PW2 = "73a1", "82b2"      # V98: 4 characters, the shortest allowed, all the way through the screens
def entry(id, name, y, m, d_, amt):
    return {"id": id, "kind": "sip", "fund_name": name, "start_year": y, "start_month": m, "day_of_month": d_, "amount": amt, "end_date": None, "redemptions": [], "pauses": [], "switched_from": None}
LEG = [entry("l1", "HDFC Flexi Cap Fund Direct Growth", 2022, 1, 5, 5000), entry("l2", "SBI Bluechip Fund Direct Growth", 2022, 3, 10, 2000)]
def api_list(pg): return pg.evaluate("fetch('/api/list').then(r => r.json())")
def ids(pg): return [e["id"] for e in api_list(pg)["entries"]]
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); errs = []
        c1 = b.new_context(viewport={"width": 1400, "height": 1000}); pg = c1.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B); pg.evaluate("l => localStorage.setItem('sip-entries', JSON.stringify(l))", LEG); pg.goto(B)
        pg.wait_for_selector("#au_email")
        ok(pg.locator("#au_title").inner_text() == "Sign in" and pg.locator("#f_name").count() == 0, "signed out: the sign-in screen, not the app")
        ok(pg.locator("#au_toggle").count() == 1, "create-account link shown (sign-up is open)")
        # wrong sign-in
        pg.fill("#au_email", "g@example.com"); pg.fill("#au_pw", "not-a-real-password"); pg.click("#au_go"); pg.wait_for_selector("#au_err")
        ok("Wrong username, email or password" in pg.inner_text("#au_err"), "wrong sign-in: " + pg.inner_text("#au_err"))
        # create account: checks
        pg.click("#au_toggle"); ok(pg.locator("#au_pw2").count() == 1 and pg.locator("#au_title").inner_text() == "Create your account", "switches to create account")
        pg.fill("#au_first", "Gee"); pg.fill("#au_last", "Dee"); pg.fill("#au_user", "gdg"); pg.fill("#au_email", "g@example.com"); pg.fill("#au_pw", "abc"); pg.fill("#au_pw2", "abc"); pg.click("#au_go")
        ok("at least 4" in pg.inner_text("#au_err"), "short password refused: " + pg.inner_text("#au_err"))
        pg.fill("#au_pw", PW); pg.fill("#au_pw2", PW + "x"); pg.click("#au_go")
        ok("do not match" in pg.inner_text("#au_err"), "mismatch refused")
        pg.fill("#au_pw2", PW); pg.click("#au_go"); pg.wait_for_selector("#au_note", timeout=15000)
        ok(pg.locator("#f_name").count() == 0 and pg.locator("#au_title").inner_text() == "Sign in" and "Please sign in" in pg.inner_text("#au_note") and pg.input_value("#au_email") == "gdg",
           "V93: after sign-up the sign-in screen comes back (nobody is signed in), with the username filled in")
        pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name", timeout=15000)
        ok(pg.locator("#au_email").count() == 0 and pg.locator("#settingsBtn").count() == 1 and pg.locator("#accountBtn").count() == 0 and pg.locator("#logoutBtn").count() == 0, "V93: account created: the app opens with one settings button (Account and Log out are inside it)")
        ok(pg.locator("#noLogin").count() == 0, "no 'standalone, no login' label")
        # the old browser list is offered
        pg.wait_for_selector("#legacyBox"); ok("2 SIP line(s)" in pg.inner_text("#legacyBox"), "offers the 2 lines this browser kept: " + pg.inner_text("#legacyBox")[:60])
        pg.click("#legacyLater"); ok(pg.locator("#legacyBox").count() == 0 and ids(pg) == [], "Not now hides it and imports nothing")
        pg.reload(); pg.wait_for_selector("#legacyBox")
        ok(True, "after a reload it is offered again (the browser copy is untouched)")
        pg.click("#legacyImport"); time.sleep(1.5)
        ok(sorted(ids(pg)) == ["l1", "l2"], "import saved both lines on the server: " + str(ids(pg)))
        ok(pg.evaluate("localStorage.getItem('sip-entries')") is None, "the browser copy is removed after importing")
        ok(pg.inner_text("#saveState") == "Hi, Gee", "header says Hi, Gee (first name)")
        pg.reload(); pg.wait_for_selector("#f_name"); time.sleep(.5)
        ok(pg.locator("#legacyBox").count() == 0 and "HDFC Flexi" in pg.inner_text("body") and "SBI Bluechip" in pg.inner_text("body"), "after a reload the list comes from the server")
        ok(pg.evaluate("localStorage.getItem('sip-entries')") is None, "accounts mode never writes the list to the browser")
        # add a line: saved by itself
        pg.fill("#f_name", "Parag Parikh Flexi Cap Fund Direct Growth"); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); time.sleep(1.8)
        ok(len(ids(pg)) == 2, "V93: a new line is NOT saved by itself")
        pg.click("#updateDb"); pg.wait_for_selector("#savedmodal"); pg.click("#saved_ok"); time.sleep(.3)
        ok(len(ids(pg)) == 3 and pg.inner_text("#saveState") == "Hi, Gee", "V93: the Update button saves the new line")
        # calculate works with the login
        pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card", timeout=20000)
        ok(True, "Calculate works while signed in")
        pg.screenshot(path="/tmp/acc_app.png")
        # second browser
        c2 = b.new_context(viewport={"width": 1400, "height": 900}); p2 = c2.new_page(); p2.on("pageerror", lambda e: errs.append(str(e)))
        p2.goto(B); p2.wait_for_selector("#au_email"); p2.fill("#au_email", "G@Example.com"); p2.fill("#au_pw", PW); p2.click("#au_go"); p2.wait_for_selector("#f_name")
        time.sleep(.5); ok(sorted(ids(p2)) == sorted(ids(pg)) and "Parag Parikh" in p2.inner_text("body"), "second browser signs in and sees the same 3 lines")
        # conflict: browser 2 saves first, then browser 1 (stale) tries to save
        p2.fill("#f_name", "HDFC Small Cap Fund Direct Growth"); p2.fill("#f_amt", "5000"); p2.get_by_role("button", name="Add SIP", exact=True).click(); p2.click("#updateDb"); p2.wait_for_selector("#savedmodal"); p2.click("#saved_ok")
        ok(len(ids(p2)) == 4, "browser 2 saved a 4th line")
        pg.fill("#f_name", "Axis Bluechip Fund Direct Growth"); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); pg.click("#updateDb"); pg.wait_for_selector("#savedmodal"); pg.click("#saved_ok"); time.sleep(.5)
        ok("changed in another window" not in pg.inner_text("body") and len(ids(pg)) == 4 and "Axis Bluechip" in " ".join(e["fund_name"] for e in api_list(pg)["entries"]) and "HDFC Small Cap" not in " ".join(e["fund_name"] for e in api_list(pg)["entries"]),
           "V93: browser 1 (stale) OVERWRITES the other browser's list")
        # change password
        pg.click("#settingsBtn"); pg.click("#accountBtn"); pg.wait_for_selector("#ac_email"); ok(pg.inner_text("#ac_email") == "g@example.com", "Account window shows the email")
        pg.click("#acctmodal summary:has-text('Change password')"); pg.fill("#ac_cur", "wrong wrong wrong"); pg.fill("#ac_new", PW2); pg.fill("#ac_new2", PW2); pg.click("#ac_pwgo"); pg.wait_for_selector("#ac_msg")
        ok("current password is wrong" in pg.inner_text("#ac_msg"), "wrong current password refused")
        pg.fill("#ac_cur", PW); pg.click("#ac_pwgo"); time.sleep(1); ok("Password changed" in pg.inner_text("#ac_msg"), "password changed: " + pg.inner_text("#ac_msg"))
        ok(pg.evaluate("fetch('/api/auth/me').then(r => r.status)") == 200, "this browser stays signed in")
        pg.keyboard.press("Escape")
        p2.get_by_role("button", name="Calculate", exact=True).click(); p2.wait_for_selector("#au_email", timeout=15000)
        ok(True, "the other browser is signed out and shows the sign-in screen")
        # log out and back in
        pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#au_email", timeout=15000)
        ok(pg.evaluate("localStorage.getItem('sip-calc')") is None, "log out: back to the sign-in screen, result flags cleared")
        pg.fill("#au_email", "g@example.com"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#au_err")
        ok("Wrong username, email or password" in pg.inner_text("#au_err"), "old password no longer works")
        pg.fill("#au_pw", PW2); pg.click("#au_go"); pg.wait_for_selector("#f_name"); time.sleep(.5)
        ok(len(ids(pg)) == 4 and "Parag Parikh" in pg.inner_text("body"), "new password works and the list is back")
        # no self-service delete any more (V93)
        pg.click("#settingsBtn"); pg.click("#accountBtn"); pg.wait_for_selector("#ac_email")
        ok(pg.locator("summary:has-text('Delete my account')").count() == 0 and pg.locator("#ac_delgo").count() == 0, "V93: no 'Delete my account' in the Account window")
        ok(not errs, "no page errors " + str(errs[:2]))
        b.close()
finally: srv.terminate()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
