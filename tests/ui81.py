# V93: Import transactions page: pick a statement, review the proposed rows, change some, confirm. Made-up data only.
import subprocess, time, sys, io, csv, os, tempfile, datetime as dt
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
tmp = tempfile.mkdtemp()
H, S, Z = "HDFC Flexi Cap Fund - Direct Plan - Growth", "SBI Bluechip Fund - Direct Plan - Growth", "Zeta Unknown Fund - Direct Plan - Growth"
def mk(path, rows, head=("Date", "Scheme Name", "Type", "NAV", "Amount")):
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(head); [w.writerow(r) for r in rows]
rows = []
# HDFC SIP 5,000 (money after stamp duty: 4999.75) on the 10th for the last 14 months up to today; two months in the middle missed
T = dt.date.today(); base = T.year * 12 + T.month - 1
months = [base - 13 + i for i in range(14)]
gap = (months[4], months[5])
gy = lambda t: (t // 12, t % 12 + 1)
for i, t in enumerate(months):
    y, m = gy(t)
    if t in gap or dt.date(y, m, 10) > T: continue
    rows.append((f"{y}-{m:02d}-10", H, "SIP", 100 + i, 4999.75))
n_sip = len(rows)
rows += [("2025-02-03", S, "Purchase", 120, 29998.5), ("2025-09-15", S, "Redemption", 125, 10000), ("2025-03-05", Z, "Purchase", 10, 5000)]
f1 = os.path.join(tmp, "stmt.csv"); mk(f1, sorted(rows))
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 1000}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); B = "http://127.0.0.1:8765/"
        pg.goto(B); pg.evaluate("() => { localStorage.setItem('sip-entries', '[]'); localStorage.removeItem('sip-calc'); }"); pg.goto(B); pg.wait_for_selector("#f_name")
        pg.click("#impBtn"); pg.wait_for_selector("#importpage")
        ok(pg.locator("#mainpage").is_hidden() and pg.locator("#imp_file").count() == 1, "the Import page takes over; the main page is hidden")
        ok(pg.locator("#imp_read").is_disabled(), "Read the file is off until a file is chosen")
        pg.set_input_files("#imp_file", f1); pg.click("#imp_read"); pg.wait_for_selector("#imp_summary")
        t = pg.inner_text("#imp_summary")
        ok(f"{n_sip + 3} transactions" in t and "3 funds" in t, "summary: transactions and funds read: " + t[:80].replace("\n", " "))
        cards = pg.locator(".improw"); ok(cards.count() == 3, "three proposed rows (HDFC SIP, SBI lumpsum, Zeta lumpsum) got " + str(cards.count()))
        hd = pg.locator(".improw", has_text="HDFC Flexi").first
        ok(hd.locator(".imp_amt").input_value() == "5000" and hd.locator(".imp_day").input_value() == "10" and hd.locator(".imp_status").input_value() == "ongoing", "HDFC: 5000 on day 10, ongoing (stamp duty put back)")
        ok(hd.locator(".imp_pf").count() == 1 and hd.locator(".imp_pf").input_value() == "%04d-%02d-10" % gy(gap[0]) and hd.locator(".imp_pr").input_value() == "%04d-%02d-10" % gy(gap[1] + 1), "HDFC: the two missed months are one pause")
        ok("Check:" in hd.inner_text() and "pause" in hd.inner_text().lower(), "HDFC: a note tells what to check")
        sb = pg.locator(".improw", has_text="SBI Bluechip").first
        ok(sb.locator(".imp_amt").input_value() == "30000" and sb.locator(".imp_ra").input_value() == "10000", "SBI: lumpsum 30,000 and a redemption of 10,000")
        z = pg.locator(".improw", has_text="Zeta").first
        ok(z.locator(".imp_badname").count() == 1, "an unknown fund name is marked")
        # confirm is refused while an unknown fund is ticked
        pg.click("#imp_confirm_btn"); pg.wait_for_selector("#imp_problems")
        ok("not in the fund list" in pg.inner_text("#imp_problems"), "Confirm is refused until the name is fixed or the row is unticked")
        z.locator(".imp_inc").uncheck()
        hd.locator(".imp_amt").fill("6000")                   # the user changes the amount
        hd.locator(".imp_pr").fill("%04d-%02d-10" % gy(gap[1] + 2))              # ... and the resume date
        pg.click("#imp_confirm_btn"); pg.wait_for_selector("#mainpage", state="visible"); time.sleep(.4)
        saved = pg.evaluate("JSON.parse(localStorage.getItem('sip-entries'))")
        ok(len(saved) == 2 and pg.locator("#importpage").count() == 0, "two rows added; the page is closed: " + str([e["fund_name"][:12] for e in saved]))
        h = [e for e in saved if e["fund_name"].startswith("HDFC")][0]
        ok(h["amount"] == 6000 and h["pauses"][0]["resume_on"] == "%04d-%02d-10" % gy(gap[1] + 2) and h["end_date"] is None and h["kind"] == "sip", "the changes made on the review page came through: " + str((h["amount"], h["pauses"])))
        s = [e for e in saved if e["fund_name"].startswith("SBI")][0]
        ok(s["kind"] == "lumpsum" and s["amount"] == 30000 and s["redemptions"] and s["redemptions"][0]["amount"] == 10000, "lumpsum with its redemption")
        ok(all(e["id"].startswith("n") and len(e["id"]) > 6 for e in saved), "rows carry fresh ids")
        pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card"); time.sleep(.6)
        ok("Invested" in pg.inner_text("#results") or pg.locator("#results table").count() > 0, "the imported rows calculate")
        # a second import of the same file: the duplicate warning, and Replace
        pg.click("#impBtn"); pg.wait_for_selector("#importpage"); pg.set_input_files("#imp_file", f1); pg.click("#imp_read"); pg.wait_for_selector("#imp_summary")
        pg.locator(".improw", has_text="Zeta").first.locator(".imp_inc").uncheck()
        ok(pg.locator("#imp_dupe").count() == 1, "importing the same rows again warns that they are already in the list")
        pg.check("input[name=impmode] >> nth=1"); pg.click("#imp_confirm_btn"); pg.wait_for_selector("#mainpage", state="visible"); time.sleep(.3)
        ok(len(pg.evaluate("JSON.parse(localStorage.getItem('sip-entries'))")) == 2, "Replace my list: still two rows, not four")
        # Cancel leaves the list alone
        pg.click("#impBtn"); pg.wait_for_selector("#importpage"); pg.click("#imp_back"); pg.wait_for_selector("#mainpage", state="visible")
        ok(len(pg.evaluate("JSON.parse(localStorage.getItem('sip-entries'))")) == 2, "Return to main page changes nothing")
        # a file whose headers are unknown: choose the columns
        f2 = os.path.join(tmp, "odd.csv"); mk(f2, [(f"2025-0{i}-05", H, "SIP", 1000) for i in range(1, 6)], head=("A", "B", "C", "D"))
        pg.click("#impBtn"); pg.wait_for_selector("#importpage"); pg.set_input_files("#imp_file", f2); pg.click("#imp_read"); pg.wait_for_selector("#imp_map")
        ok("could not tell" in pg.inner_text("#imp_err"), "unknown headers: the page asks which column is which")
        pg.select_option("#imp_map_date", index=1); pg.select_option("#imp_map_scheme", index=2); pg.select_option("#imp_map_type", index=3); pg.select_option("#imp_map_amount", index=4)
        pg.click("#imp_read"); pg.wait_for_selector("#imp_summary")
        ok("5 transactions" in pg.inner_text("#imp_summary"), "after choosing the columns the file is read")
        pg.click("#imp_back")
        # encrypted PDF: asks for the password
        from reportlab.pdfgen import canvas; from reportlab.lib import pdfencrypt; from reportlab.lib.pagesizes import A4
        pdf = os.path.join(tmp, "cas.pdf"); cv = canvas.Canvas(pdf, pagesize=A4, encrypt=pdfencrypt.StandardEncryption("pw123", canPrint=1)); y = 800
        for ln in ["Statement", "HDFC Flexi Cap Fund - Direct Plan - Growth - ISIN: INF000000009(Advisor: DIRECT)"] + [f"{d} Systematic Investment Purchase 1,000.00 {10 + i:.3f} 100.0000 {i}.000" for i, d in enumerate(["05-Jan-2026", "05-Feb-2026", "05-Mar-2026", "05-Apr-2026"])]:
            cv.setFont("Helvetica", 8); cv.drawString(20, y, ln); y -= 12
        cv.save()
        pg.click("#impBtn"); pg.wait_for_selector("#importpage"); pg.set_input_files("#imp_file", pdf); pg.click("#imp_read"); pg.wait_for_selector("#imp_pw")
        ok("password" in pg.inner_text("#imp_err").lower(), "an encrypted PDF asks for its password")
        pg.fill("#imp_pw", "wrong"); pg.click("#imp_read"); time.sleep(.8)
        ok("did not open" in pg.inner_text("#imp_err"), "a wrong password is said plainly")
        pg.fill("#imp_pw", "pw123"); pg.click("#imp_read"); pg.wait_for_selector("#imp_summary")
        ok("4 transactions" in pg.inner_text("#imp_summary"), "the right password reads the PDF")
        # a PDF with dated lines but no fund header: the page shows what it could see
        pdf2 = os.path.join(tmp, "odd.pdf"); cv = canvas.Canvas(pdf2, pagesize=A4); y = 800
        for ln in ["Some statement", "05-Jan-2026 Something happened", "05-Feb-2026 Something else", "Nothing else here"]:
            cv.setFont("Helvetica", 8); cv.drawString(20, y, ln); y -= 12
        cv.save()
        pg.click("#imp_back"); pg.click("#impBtn"); pg.wait_for_selector("#importpage"); pg.set_input_files("#imp_file", pdf2); pg.click("#imp_read"); pg.wait_for_selector("#imp_sample")
        ok("99-Jan-9999" in pg.inner_text("#imp_sample") and "happened" not in pg.inner_text("#imp_sample") and "could not find transaction lines" in pg.inner_text("#imp_err"), "an unreadable PDF shows the shape of its lines, without its words or digits (V94)")
        pg.set_input_files("#imp_file", pdf); pg.click("#imp_read"); pg.wait_for_selector("#imp_pw")
        pg.fill("#imp_pw", "pw123"); pg.click("#imp_read"); pg.wait_for_selector("#imp_summary")
        ok(pg.locator("#imp_how").count() == 1, "the 'How the file was read' box is there")
        ok(not errs, "no page errors " + str(errs[:2]))
        b.close()
finally: srv.terminate()
print("FAILS:", bad); sys.exit(1 if bad else 0)
