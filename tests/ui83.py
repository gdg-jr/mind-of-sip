# V94: a PDF table the reader does not recognise: the page shows it, the person picks the columns, the rows are proposed. Made-up data only.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
from reportlab.pdfgen import canvas
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
tmp = tempfile.mkdtemp(); f1, f2 = os.path.join(tmp, "puzzle.pdf"), os.path.join(tmp, "normal.pdf")
def pdf(path, units):
    c = canvas.Canvas(path); c.setFont("Helvetica", 9); c.drawString(30, 800, "HDFC Flexi Cap Fund - Direct Plan - Growth"); y = 780; bal = 0
    for i in range(6):
        nav = 50 + i; u = round(1000 / nav, 3); bal += u
        c.drawString(30, y, f"05/0{i + 1}/2024"); c.drawString(120, y, "SIP"); c.drawRightString(300, y, "1,000.00")
        if units: c.drawRightString(380, y, f"{nav:.4f}"); c.drawRightString(450, y, f"{u:.3f}"); c.drawRightString(520, y, f"{bal:.3f}")
        else: c.drawRightString(400, y, f"{7000 + 13 * i}.10")
        y -= 14
    c.save()
pdf(f1, False); pdf(f2, True)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 1000}, device_scale_factor=2 if os.environ.get("SHOT") else 1); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); B = "http://127.0.0.1:8765/"
        pg.goto(B); pg.evaluate("() => { localStorage.setItem('sip-entries', '[]'); localStorage.removeItem('sip-calc'); }"); pg.goto(B); pg.wait_for_selector("#f_name")
        pg.click("#impBtn"); pg.wait_for_selector("#importpage"); pg.set_input_files("#imp_file", f1); pg.click("#imp_read"); pg.wait_for_selector("#imp_preview")
        ok(pg.locator("#imp_preview tbody tr").count() == 6 and "7013.10" in pg.inner_text("#imp_preview"), "the unknown table is shown, 6 lines")
        ok(pg.input_value("#imp_map_date") == "1" and pg.input_value("#imp_map_scheme") == "0", "date and fund are already chosen")
        ok("Tell me which column" in pg.inner_text("#imp_err") and not any(ch in "12345678" for ch in pg.inner_text("#imp_sample pre")), "the message explains; the layout sketch has no real digits")
        pg.click("#imp_read"); pg.wait_for_function("document.querySelector('#imp_err') && document.querySelector('#imp_err').innerText.includes('are needed')")
        ok(pg.locator("#imp_preview").count() == 1 and pg.input_value("#imp_map_date") == "1", "without an amount it asks again and keeps the choices")
        pg.select_option("#imp_map_type", "2"); pg.select_option("#imp_map_amount", "3")
        if os.environ.get("SHOT"): pg.screenshot(path=os.environ["SHOT"])
        pg.click("#imp_read"); pg.wait_for_selector("#imp_summary")
        ok("6 transactions" in pg.inner_text("#imp_summary") and pg.locator(".improw").count() == 1 and pg.locator(".imp_amt").input_value() == "1000" and pg.locator(".imp_day").input_value() == "5", "with the columns picked: one SIP of 1,000 on day 5")
        pg.click("#imp_how summary"); pg.click("#imp_reread"); time.sleep(1)
        ok("6 transactions" in pg.inner_text("#imp_summary"), "Read again keeps the picked columns")
        pg.click("#imp_back"); pg.wait_for_selector("#mainpage", state="visible")
        # a PDF that reads by itself: the picker can still be opened by hand
        pg.click("#impBtn"); pg.wait_for_selector("#importpage"); pg.set_input_files("#imp_file", f2); pg.click("#imp_read"); pg.wait_for_selector("#imp_summary")
        ok("6 transactions" in pg.inner_text("#imp_summary"), "a normal table needs no help")
        pg.click("#imp_how summary"); pg.click("#imp_pickcols"); pg.wait_for_selector("#imp_preview")
        ok(pg.locator("#imp_preview tbody tr").count() == 6, "Pick the columns myself opens the table")
        ok(not errs, "no page errors " + str(errs[:1])); b.close()
finally: srv.terminate()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
