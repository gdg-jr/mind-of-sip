# SIP Calculator (standalone, step 1)

Simple app: add SIPs through a form or an Excel upload, and it calculates
invested amount, current value, gain/loss and XIRR using NAVs from MFApi.in.
No database, no login, no validation (by design, for now).

## Easiest way (Windows)

Extract the zip, then double-click **run.bat**. The first run sets everything up
(about a minute, needs internet), then opens the app in your browser.
Close the black window to stop the app. Later runs start in a few seconds.
If Python 3.9+ is missing, run.bat offers to install it for you (winget, or the installer from
python.org; for your user only, no admin needed). You can also install it yourself from
python.org and tick "Add python.exe to PATH".

## Run manually (PowerShell)

```powershell
cd sip-standalone
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run_server.py
```

Open http://SIP_Standalone_gdgJr.localhost:8080 (http://127.0.0.1:8080 also works)

## Excel format
One row per SIP, header in row 1:

| Fund Name | Start Year | Start Month | Day Of Month | Amount | End Date |
|---|---|---|---|---|---|

End Date is optional. Leave it blank for a SIP that is still running; fill it
(for example 2023-12-31) for a SIP that was stopped. A stopped SIP keeps its
units, so it is still valued at today's NAV.

The "Export list to Excel" button writes the same layout, so an exported file
can be uploaded again later.

A template can be downloaded from the app page.

## Redeem and Switch

In "2. SIPs to calculate", every row has **Redeem** and **Switch** buttons.

- **Redeem**: pick a date and either the entire holding on that day or a precise
  amount. The money leaves as cash at that day's NAV. If you ask for more than
  you hold, everything you hold is used. Dates in the future are ignored.
- **Switch**: same choices, plus the fund to switch to. A new "Switch-in" row for
  the target fund is added automatically, starting on that date with the amount
  that came out of the source. You can redeem from or switch out of that new row too.
- Removing a switch (the x under the row) removes the row it created.

Combined numbers count only new money in and cash out, so a switch between your
own funds never looks like a profit or loss. Per-fund rows show the switch
amounts in their note. The institution charts use "allocated" money (invested
minus what was switched out).

Excel: the SIPs sheet gets two extra columns, **Type** (SIP or Switch-in) and
**Switched From Row** (row number of the source). A second sheet, **Redemptions**,
has Row, Fund Name, Date, Amount (blank = entire holding), Switched To Row
(blank = plain redemption). Download the template for an example.

## Results view, Active SIP and exports

- The **View** dropdown lists each distinct fund once (all rows of that fund together,
  with its own transactions). "Combined" shows the whole portfolio plus every SIP row.
- Every SIP row has an **Active SIP** column (Yes = installments still running).
- A line under the combined numbers shows how many SIPs are active and the total that goes out every month (also per fund, and in both exports).
- Drag the SIP rows to arrange them; the exports follow your order. PDF and Excel amounts use Indian grouping (thousands, lakhs, crores).
- **Export to Excel** saves every table including transactions. **Export PDF (summary)** has the totals, charts and
  tables without transactions; **Export PDF (with transactions)** adds the full transaction list.
- Excel import/export: both sheets use a `#` number for each row, the Redemptions sheet has an
  Action column (Redeem / Switch), and a Switch can name just the target fund, in which case the
  Switch-in row is created for you. A "Read me" sheet inside the file explains the layout.

## Brightness (Bright to Dark)

The small ☀ button at the top right (V95) opens the control, which has a **Bright** button, a **Dark** button and a slider between them. The slider gives any shade of grey in between; the text color shifts gradually from near-black to near-white with the background (and always keeps enough contrast to read). The app always starts Bright; once you move the slider (or pick Dark) the app remembers the setting in this browser. Charts re-colour as you let go of the slider and keep your selections.

## Your list survives a refresh

The SIP list (and the row order) is saved in your browser, so refreshing the page or closing the tab does not lose it. If results were showing, they are calculated again when the page reopens. Only importing an Excel file replaces the list. The list is kept per browser and per web address, so another browser, another computer, or the other address of the same app starts empty; **Export list to Excel** is the way to move or back it up.

## Hosting it online

See `deploy/DEPLOY.md`: a step-by-step guide for a small AWS Lightsail server with a password page and HTTPS. The scripts in `deploy/` do the setup, updates and password resets. When it is online, the sign-in page has a **Change password** link (current password, then the new one twice, at least 12 characters). Nothing changes for the Windows copy.

## Closing the app

Click **Close app** at the top of the page. The app stops cleanly and the black window closes by itself; there is
nothing to close in cmd. (The button appears when the app was started with run.bat or `python run_server.py`.)

## Order of rows

Everywhere there is a table (SIPs to calculate, every results table, and the Excel/PDF exports) rows are ordered the same way:
active SIPs first, then by fund name. The list in "SIPs to calculate" re-sorts itself when you add a row, and the results start in
this order every time you press Calculate; you can still drag results rows to rearrange them afterwards.
PDF amounts use the ₹ sign (a small font is bundled in app/fonts for it).

## Which fund a redemption or switch used

Every row in "Every SIP row" lists its redemptions and switches underneath, naming the fund on the other side and its row number,
e.g. "Switched out ₹2,95,275 on 2026-01-15 to HDFC Small Cap … (#3)". The same text is in the Excel "SIP rows" sheet and the PDF,
and the transactions lists have a "From / to fund" column.

## Performance

(If you cannot see the button, you are on an old copy: the page title shows a version, currently V78. Close the app, run the newest `run.bat` from the newly unzipped folder, and press Ctrl+F5 in the browser.)

The **Performance** button in the Results header opens a small sub-view (click **Back to results** to return). For all funds combined and for each fund it shows how the value of your holding went up or down over the **last 24 hours, 1 week, 1 month and 1 year**, in rupees and in %, counted back from the latest NAV. Each fund also shows the plain NAV change for the period underneath.

Money you added or took out during a period is not counted as a gain or loss. NAVs are published once a day, so "last 24 hours" is the latest NAV compared with the one before it. A fund you bought into recently only shows what happened since you held it.

## Refreshing NAVs

Next to Calculate (in "SIPs to calculate") there is a **Refresh NAVs** button and an **Auto refresh** dropdown (Off by default; every
1, 5, 10 or 30 minutes). A refresh fetches the NAVs again and updates every number, keeping the view, institution and fund you had
selected. The Charts header shows when the numbers were last updated (IST), the date of the newest NAV, and a link to the source
(MFApi.in). Note that mutual-fund NAVs are normally published once a day, so numbers usually change only after the new day's NAV appears.


## Stop, Pause and Resume

Each SIP row has **Stop**, **Pause** and **Resume** buttons next to Redeem and Switch.

- **Stop** asks for the last day of the SIP. No installments are made after it and your units stay invested. The row shows a
  "Stopped" line with an x to undo it. (This is the same as filling in the End date.)
- **Pause** asks for the date the pause starts and how long: **Manual** (default) or 1 to 24 months. With a number of
  months the SIP restarts by itself after that time. With Manual the row shows a **Resume** button instead.
- **Resume** asks for the date installments start again (it must be after the pause date).
- While paused, no installments are made, the row is not counted as an active SIP, and its amount is left out of the monthly total.
- A row can have several pauses. In Excel they are on the **Pauses** sheet (SIP #, Fund Name, Paused From, Resume On, Months);
  a blank Resume On means "until resumed".

Once a pause has ended (its resume date has been reached, either automatically or because you clicked Resume), its "Paused" line drops off the list. The skipped installments still stay out of the results.

## Charts

The page uses the full width of the browser. The institution table splits what was taken out into three columns:
Redeemed (cash), Switched in and Switched out.

The "Invested vs current value over time" chart has a **Show** dropdown: all institutions combined, one institution at a time, or
"Compare institutions" (one line per institution showing the money allocated to it). Switches between two funds of the
same institution are ignored there; switches to or from another institution count as money moving in or out.
When you pick an institution, a second **Fund** dropdown appears (for an institution with one fund it lists just that fund, so you can see which it is; with several it also has "All funds") so you can look at a single
fund of that institution (for one fund, every switch counts as money moving in or out).
The four headline numbers at the top of the Charts section (profit / loss, invested, taken out, current value) change with this selection too.

- Overall profit/loss, and invested vs current value over time
- Amount invested by institution (fund house)
- Profit/loss by institution, plus a table with the same numbers

Charts use a copy of Chart.js bundled in app/static/vendor, so no extra download is needed.

## Weekends and holidays

If a SIP installment (or a one-time buy) falls on a weekend or a market holiday, it happens on the **next working day**, at that day's NAV. A working day means a day the fund published a NAV, so holidays are handled without a holiday list. The transactions table shows the actual date, with the due date next to it. An installment whose next working day has not arrived yet is not counted until it does. Redeems and switches still use the previous working day's NAV, as before.

## How it calculates
- Fund name is searched on MFApi.in; the closest name match is used.
- One investment per month from the start month up to today (or the end date), on the chosen day
  (clamped to month end). If no NAV exists on that day, the previous business
  day's NAV is used.
- Units = amount / NAV. Current value = total units x latest NAV.
- XIRR is computed on the dated cash flows.

## Layout
- app/calc.py: NAV lookup, backfill, XIRR
- app/main.py: FastAPI routes (/, /api/calculate, /api/upload, /api/template)
- frontend/ (React + Vite source; built files in app/static/react): the single page UI
- app/static/vendor/: bundled Chart.js

## Results View and exports (V32)

The **View** in the Results grid works like the Charts selects: **Show** picks all institutions combined or one institution, and then **Fund** picks all funds of that institution or one fund. Performance follows the same choice. **Export to Excel**, **Export PDF (summary)** and **Export PDF (with transactions)** export exactly what you have selected, and the file contains only that institution or fund. With "All institutions combined" selected, the exports contain everything, as before.

## V34: fresh start on sign-in, bulk remove, file names

- Signing in (or signing in again) always opens an empty **SIPs to calculate** list; nothing from an earlier visit is kept. A plain browser refresh still keeps your list.
- Under the list: **Remove all**, **Remove all active** (ongoing SIPs, no end date) and **Remove all dormant** (SIPs with an end date, and one-time switch-ins). Each asks to confirm and then clears the Results and Charts, so you click Calculate again.
- Exports put the selected fund (or institution) in the file name, e.g. `sip_results_HDFC_Flexi_Cap_Fund_Direct_Growth.xlsx`.

## V35

The three remove buttons sit on the right of the Calculate line and grey out when the list has nothing of that kind. The "Mind of SIP by gdg" logo (`app/static/logo.png`) shows on the sign-in pages and to the right of **1. Add SIPs**; replace that file to change it.

## V36

- **Edit** button on every row of "SIPs to calculate": fund name, start year and month, day of month and amount. The end date is changed only with Stop / Pause. For a Switch-in row you can edit the fund, the switch date and the amount (blank = entire holding); the date and amount are the switch out of the source fund, so they are updated there too. After saving, click Calculate to update the results.
- After a calculation, **Results** and **Charts** are two tabs, so there is less scrolling. The tab you were on is remembered.

## V37: phones and small screens

On a narrow screen (under 700 px) the SIPs list becomes one card per SIP, the buttons and inputs are bigger to tap, the Results and Charts tables scroll sideways inside their own box instead of widening the page, and the tabs stretch across the width. **▲ ▼** buttons next to each row number in the results move a row up or down (drag-and-drop still works with a mouse, but not on a touch screen). The same buttons are there on a computer too.

## V38: fund-name suggestions

Start typing in a fund name box (Add SIP, Edit, or "Switch to fund") and after 3 letters a list of matching funds from MFApi.in appears. Every word you type has to be in the name, and Direct Growth plans come first. Use the arrow keys and Enter, or tap an item. If the list can't load you can still type the full name as before.

## V39

- The "Last updated … latest NAV dated … Source: MFApi.in" line now shows on both the **Results** and the **Charts** tab.
- **Find fund name** button next to Add SIP opens a full-page list of every fund in the source (MFApi.in), 20 per page, with an Institution choice, a search box and a "Direct plans, Growth option only" tick box (on by default; untick it to see every plan). **Select** returns to the main page and fills the Fund name box once; **← Return to main page** goes back without changing anything. The institution is worked out from how the fund name starts, because the source's list has names only.

## V40

- Each row of "SIPs to calculate" has one **Actions ▾** button; its menu holds Edit, Redeem, Switch, Stop, Pause / Resume and Remove. That leaves more room for the columns.
- A third tab, **SIP Info**, next to Results and Charts: for every row the status, SIP amount, **Previous SIP date**, **Next SIP date** and **Total SIPs**. Dates are filled in for running SIPs only (paused, stopped, finished and one-time rows show "-"). The next date moves a weekend due date to Monday (marked *); market holidays can move it a little further. Total SIPs is the number of installments made so far, "of N" when the SIP has a fixed end date, and "-" for switch-in and one-time rows.

## V41

- **SIP Info** has its own **Export to Excel** and **Export PDF** buttons, and the same **Show / Fund** choice as the Results tab (the two tabs share it).
- "Ongoing" in the SIPs list, "Yes" in the Results rows and "Active" in SIP Info blink green (they stay a steady green if your device is set to reduce motion).

## V42

- **Market holidays:** `app/holidays.json` holds the NSE equity trading holidays (2021 to 2027 official, 2028 tentative). "Next SIP date" now skips weekends and these holidays, with the reason in the tooltip and the exports. Add a new year to the file when NSE publishes it (December); a missing year counts as weekends only.
- **Market Holidays** button in the Add SIPs grid shows one year's list, read only (`/api/holidays?year=`), with a Year drop-down for every year in the file (2021 to 2028). NSE publishes only the coming year; 2028 is marked tentative until its circular is out (then replace it in `holidays.json` and set `"official": true`).

## V43

- Fund dropdowns (Results, SIP Info, Charts): funds with a running SIP are green and bold with a "●", and a blinking "Active" tag appears beside the Fund label when the chosen entry is active.
- Only the **Calculate** button jumps to the Results tab; Refresh NAVs, Auto refresh and a page reload keep your current tab.
- The two bar charts follow the Charts selection (institutions, the funds of one institution, or a single fund).
- **Download charts (PNG / PDF):** one picture of the three charts for whatever is selected (`/api/charts-pdf` wraps the picture in a PDF).

## V44

- The Combined / institution / fund summary line and the "Active SIPs" line under it are larger than the table rows (16 px).
- Fund selects (Results, SIP Info, Charts) use a styled picker: running funds are green, bold and blink, in the list and on the button; hovering only changes the background. The real `<select>` stays (hidden) and holds the value.
- Charts: when All institutions or Compare institutions is selected, a "More graph types" chart offers Doughnut, Pie, Stacked area, Columns and Lines. The chart-picture export includes it and the file name carries the type (`sip_charts_pie.png`).

## V45

- The sign-in and change-password pages show the version number at the bottom left, so you can see what is deployed without logging in.

## V46

- Charts: the other graph types are no longer shown by default. A **Graph** select sits in the Show row and appears only for All institutions / Compare institutions; choosing a type (Doughnut, Pie, Stacked area, Columns, Lines) replaces the default line + bars, and "Default" brings them back. Exports follow what is shown.

## V47

- Fix: Download charts (PNG / PDF) failed when a graph type other than the default was chosen, because the picture was sized from the hidden default chart. It is now sized from a graph that is on screen. `pillow` is listed in requirements.txt (the PDF needs it).

## V48

- The sign-in and change-password pages use the Mind of SIP logo as a very light, translucent full-page background (7 % opacity) instead of plain grey.

## V49

- Fix: after Stop, Undo stop, Pause, Resume, Edit, Redeem/Switch or Remove, the Results, Charts and SIP Info are refreshed automatically (the same refresh as Refresh NAVs: your tab and selections stay), so a stopped or paused SIP no longer keeps its green blink until you click Calculate. With nothing calculated yet, nothing is fetched.

## V50

- SIP Info: "Previous SIP date" is now **Last SIP date**, and a **First SIP date** column is added. Both are filled for running and dormant (stopped / paused) SIPs and stay forever; one-time and switch-in rows show "-". Next SIP date is still only for running SIPs. Excel and PDF exports have the same columns.
- Find fund name: a text box above the Institution list shortens it as you type.
- Edit, Switch and Edit switch-in panels in the Actions menu have their own **Find fund name** button; the chosen fund fills that panel's box (not the Add SIPs box).
- Editing a SIP already recalculates the results on screen (since V49).

## V51

- A **Guide** button under the Mind of SIP logo in the Add SIPs grid opens a window with the quick-start steps and a section for what every button does (Add SIPs, the Actions menu, Calculate / Refresh / Export / Remove, Results, Charts, SIP Info, page top, good to know). Esc, Close or a click outside closes it.


## V52

- Guide: Pause and Resume now have their own entries (Stop is separate).
- Market Holidays window has a **Year** drop-down: 2021 to 2025 and 2026 official from NSE circulars (plus the special closures of 22 Jan and 20 May 2024), 2027 tentative with a notice. The list shows one year at a time.

## V53

- **Disclaimer:** a short "information only, not investment advice" note at the bottom of the page and on the login page; the Guide has a new "How the numbers are worked out" section.
- **Projection** button (Add SIPs grid): projected value of a SIP (return, years, yearly step-up, amount already invested, optional inflation) or the monthly SIP needed for a goal. Client side only (`projCalc`, `projNeeded`); "Use my current SIPs" fills it from the results.
- **Heads up strip** above the tabs: SIP due within 7 days, pause ending within 7 days, SIP ending within 30 days, NAV not updated for over a week (`alertList`). In-page only; no emails or messages (that needs accounts).

## V54

- The disclaimer at the bottom of the page and on the login page is now red and names the application in quotes: 'Mind of SIP by gdg'.

## V55

- Comments only: every source file now explains what each part does, so a developer can pick the project up and keep working on it. This covers the Python files in `app/`, `run_server.py`, `run.bat` (`rem` lines), the three `deploy/*.sh` scripts, `requirements.txt`, `.gitignore`, and `app/static/index.html` (CSS, markup and every script section).
- No behaviour change. Before and after were compared mechanically: the Python syntax trees (docstrings ignored), the page scripts with comments removed, the CSS and the markup are identical, and the non-comment lines of the scripts and `run.bat` are unchanged. The full test run passes as before.
- Where to start reading: `app/main.py` (the URLs), `app/calc.py` (the maths), `app/report.py` (Excel / PDF), `app/auth.py` (login), `app/static/index.html` (the page; the script sections are headed by `/* ---------- ... ---------- */` lines).

## V56

- A paused SIP no longer says Ongoing in the End date column. It shows **Paused**, blinking in the orange of the Pause button. Hovering over it says either "Instalments start again on <date> (automatic)" or "Manual resume required: use Actions, then Resume", and mentions the end date if the SIP has one. The text is also shown when the word is focused with the keyboard (`endCell` in `index.html`).
- A stopped SIP still shows its end date; a running one still shows a blinking green Ongoing.

## V57

- New **Add Lumpsum** button next to Add SIP: records one investment on the date given by Start year / Start month / Day of month, with the amount. It does not repeat. The End date box is not used for it.
- A lumpsum row carries a blue **Lumpsum** tag (the orange tag stays for Switch-in). Its End date column shows the investment date, because a lumpsum ends the day it starts. It can be edited, redeemed from, switched or removed; Stop and Pause are not offered. A date in the future is refused.
- A one-time row is `kind: "lumpsum"`; it is a Switch-in when `switched_from` is set and a plain Lumpsum otherwise (`isSwitchIn` / `isLump` in `index.html`). The calculation already handled one-time buys, so the only change in `calc.py` is that day 31 in a shorter month means the last day, and results now carry `is_switch_in`.
- Excel: Type may now be `Lumpsum` (Amount required, End Date blank), on upload, export and in the template (a sample row was added at the end). Results show "Lumpsum (one-time)" in the Type / status column and in the Excel / PDF exports.

## V58: React preview (slice 1)

The page is being ported to React piece by piece. The classic page at `/` is unchanged and remains the real app.
The React version (a preview at `/next` until V63; the main page since V64) (locally http://127.0.0.1:8080/next). It has only the self-contained windows so far:
**Projection**, **Market Holidays** and **Guide**, plus the brightness slider. The SIP list, results and charts come in later slices.

* Source is in `frontend/src` (Vite + React 18 + Chart.js). Built files are committed in `app/static/react`, so **you do not need Node.js** to run or deploy.
* To change the React code: install Node LTS, then `cd frontend && npm install && npm run build` (or `npm run dev` for live reload on http://localhost:5173, proxying `/api` to port 8080).
* `frontend/src/styles.css` is a copy of the classic page's CSS, so both look identical. If you change one, change the other until the classic page is retired.
* Brightness uses the same browser key (`sip-level`), so the setting carries across both pages.
* `projection.js` is the same maths as the classic page's `projCalc`/`projNeeded`. Test `ui52.py` checks both pages give identical output.
* `node_modules/` and `frontend/.vite/` are git-ignored.

## V59: React preview, slice 2 (Add form and SIP list)

The preview at `/next` now has the **Add SIPs** form (Add SIP, Add Lumpsum) and the **SIPs to calculate** list: the Switch-in / Lumpsum tags,
Paused / Stopped / Redemption lines, the Actions menu (Edit, Redeem, Switch, Stop, Pause, Resume, Remove) with all its panels, and the three
Remove all buttons. It behaves exactly like the classic page, with the same messages and confirmations.

* The list is saved in the browser under the same key (`sip-entries`) as the classic page, so a list made on one page shows on the other.
* The rules (dates, pausing, the changes to the list) are plain functions in `frontend/src/entries.js`; the screens are in `frontend/src/components/`
  (`AddForm.jsx`, `SipList.jsx`, `RowPanel.jsx`).
* Not in the preview yet: Find fund name and the fund-name suggestions, the Excel upload and export, Calculate, Results, Charts and SIP Info.
* Test `ui53.py` runs the same steps on both pages and compares the list, messages, menus, confirmations and saved data.

## V60: React preview, slice 3 (Calculate and the Results / SIP Info tabs)

The preview at `/next` can now calculate. **Calculate**, **Refresh NAVs**, **Auto refresh**, **Export list to Excel**, the **Heads up** strip,
and the **Results** and **SIP Info** tabs (View selects with the blinking fund picker, Performance, row order with ▲ ▼ or drag, transactions,
the Excel and PDF exports) work exactly as on the classic page. Changing the list (edit, stop, pause, redeem, switch, remove) refreshes the results.

* The Charts tab shows a note for now; the charts are the next slice. Find fund name and the Excel upload are still on the classic page.
* Same browser keys as the classic page (`sip-entries`, `sip-calc`, `sip-order`, `sip-tab`), so both pages show the same list and results.
* The list is kept sorted (active SIPs first, then fund name) before it is sent to the server, because the server numbers the rows (#1, #2 ...)
  by their place in the list. Both pages must send the same order to show the same row numbers.
* Code: `frontend/src/useCalculation.js` (the calculation state and timers), `calc.js` (View, order, alert rules), `components/Results.jsx`,
  `SipInfo.jsx`, `Tables.jsx`, `ViewSelects.jsx`, `FundPicker.jsx`, `Alerts.jsx`.
* Fix on the classic page too: after **Remove all** the Heads-up strip used to stay on screen; it now goes with the results.
* Test `ui54.py` runs the same steps on both pages and compares everything on screen, the saved keys and the downloaded file names / cells.

## Rule for every new version
Important code gets explanatory comments (what it is for, why it is done that way, anything not obvious), so it can be understood later.

## V61: React preview, slice 4 (the Charts tab)

The **Charts** tab of the preview at `/next` now works like the classic one: the headline numbers, the invested-vs-value line chart, the
"where the money went" and "profit / loss" bar charts, the Show / Fund / Graph choices (doughnut, pie, stacked area, columns, lines),
Compare institutions, the by-institution table and the PNG / PDF downloads. The charts redraw in the right colours when the brightness slider moves,
and your choices stay put when you refresh the NAVs or switch tabs.

* Code: `frontend/src/components/ChartsTab.jsx` (the screen and its choices), `charts.js` (the Chart.js settings, plugins and graph types),
  `exportCharts.js` (draws the visible charts onto one picture for PNG / PDF).
* Each chart is built in its own effect and destroyed when its inputs change, so nothing leaks and the colours are re-read from the CSS variables.
* The brightness colours are now applied in a layout effect (before the charts read them); this also keeps the Projection chart in step.
* Test `ui55.py` compares the text, the selects and the **pixels** of every chart on both pages (a few anti-aliasing shades of difference on the
  line chart are allowed, because the classic page updates that chart in place while React redraws it), then the downloads.
* Still on the classic page only: Find fund name, the fund-name suggestions and the Excel upload.

## V62: React preview, slice 5 (Find fund name, suggestions, Excel upload)

The React page at `/next` now has the fund-name suggestions (`NameInput.jsx`, used by the Add form, the Edit panels and the Switch panel),
the Find fund name page (`FundFinder.jsx`: search words, institution list, Direct-Growth tick, pager, Select) and the Excel upload with
the template link. The main page stays mounted (only hidden) while the finder is open, so a half-filled panel keeps its text.
The finder's debounced search reads the newest state through a ref, so a tick changed during the 300 ms wait is not undone.
Test: `ui56.py` runs the same steps on the classic page and `/next` and compares text, keys, confirm messages and status lines.

## V63: React preview, slice 6 (page furniture) and the "Lumpsum" label

- React page now has the logo with the Guide button beside it, "(standalone, no login)", Close app (local copy), Log out (hosted copy) and the disclaimer line, laid out like the classic page.
- `main.jsx` handles `?fresh` (just signed in: the saved list is cleared before the page reads it) and sends any 401 answer to `/login`.
- A Lumpsum line's one-time purchase now reads **Lumpsum** instead of Buy in the Transactions tables (both pages), the Excel exports and the PDFs. The server marks it with `"lump": true` on the record (`app/calc.py`); SIP instalments still read Buy.
- Test: `ui57.py` compares the whole page text for the local, no-shutdown and hosted modes, logo/Guide position, Log out, Close app, `?fresh`, the 401 redirect and the Lumpsum label.

## V64: the React page becomes the main page

- `/` now serves the React build (`app/static/react`). The old plain-HTML page is kept at **`/classic`** as a safety net: same features, same list in the browser, same `/api/...` calls. If the React build is ever missing, `/` falls back to the classic page.
- `/next` (the old preview address) redirects to `/`, so old bookmarks keep working. The sign-in page sends you to `/?fresh=1`, which the React page handles.
- The "React preview" tag is gone; the header link now reads "Classic page" and opens `/classic`.
- Differences between the two pages that were noticed while testing the live site are to be fixed later (the classic page is the reference until then).
- Tests: `ui58.py` covers the routes; the older tests now open `/classic` for the classic page and `/` for the React page.

## V65: small fixes after trying the main page on the live site

- **Scroll jump (React):** opening the Actions menu focused its first item before the menu was moved under its button, so the browser scrolled to the top of the page. The focus now uses `preventScroll` (`SipList.jsx`), so Pause / Resume (and every other action) keep you on the row you were working on.
- **Link back to the new page:** the classic page's header has a "New page" link to `/` (the React page has "Classic page" to `/classic`).
- **Add SIPs layout (both pages):** "Find fund name" sits under the Fund name box; Add SIP, Add Lumpsum, Market Holidays and Projection are one group beside the End date, lined up with the input boxes. On narrower screens the End date and the group wrap together to a second line.
- **Disclaimer:** centred at the bottom of both pages.
- Tests: `ui59.py` (scroll position after Pause / Resume, using real mouse clicks), `ui60.py` (layout at three widths, centred disclaimer, the links).

## V66: paginated Transactions table and Edit date

- **Pages (React page):** the Transactions table in the Results tab shows 15, 30 or 50 rows per page (Rows per page box; Previous / Next above and below; the choice is remembered in the browser as `sip-txsize`). The bar appears when there are more than 15 transactions.
- **Edit date (React page):** every transaction row has an Edit date button. What it changes depends on the row:
  - a SIP instalment: only that one instalment is bought on the new day; the SIP line is unchanged. It is stored on the line as `moves` (`{scheduled date: new date}`), the row shows "(moved from ...)" and the box offers "Back to scheduled date";
  - a Lumpsum: the date of the investment; a Redeem: the date of that redemption; a Switch (either side): the redemption and the switch-in move together.
  Dates in the future are refused. Editing a SIP's start year / month / day clears its `moves`, because they were keyed to the old schedule.
- **Server:** `app/calc.py` applies `moves` when it lists a SIP's purchases (a move to a day that has not come yet means "not bought yet"); records now carry `entry_id`, `moved`, and keep `peer_id`. `Entry` has a `moves` field.
- **Excel:** "Export list to Excel" writes an optional **Date changes** sheet (SIP #, Fund Name, Scheduled Date, New Date) and Upload reads it back, so the changes survive an export / import.
- The classic page (`/classic`) has no pagination or Edit date; it ignores `moves` (it is the safety net, not the place for new features).
- Tests: `ui61.py` (paging, Edit date for each kind of row, refusal of a future date, Excel round trip). `ui54/55/57` compare the pages above the Transactions table only.

## V67: Recalc window for date changes

- A **Recalc** button sits at the right end of the Transactions bar, above the Edit date column (also on a short table with no paging bar).
- It opens "What your date changes did": the list is calculated twice at the same moment, as it is and with every moved-instalment note taken off (`DateChangesWindow.jsx`). For each fund with a moved instalment it shows the scheduled day, the day bought, the amount (unchanged), the NAV and the units before -> after, and a totals table for the fund (Invested, Units, Current value, Gain / loss, XIRR; without / with / difference). With more than one fund affected, a table for all funds together follows.
- Only moved SIP instalments can be compared. A Lumpsum, redemption or switch date is part of the line itself, so there is no "without" version; the window says what it compares.
- Opening the window does not change your list or the results on the page.
- Test: `ui62.py`.

## V68: plan ticks, today's date, checked fund names, purple Add buttons

- **Find fund name** has a second tick, **Regular plans, Growth option only**, next to the Direct tick. Direct only (the default) = Direct Growth; Regular only = Regular Growth; both = Direct + Regular Growth; neither = every plan. Server: `calc.fund_page(..., regular)` and `_is_regular_growth`; `/api/fundlist?regular=`.
- **Start date** in Add SIPs now opens as today's date (your computer's date), not 2022 / January / 5.
- **Add SIP and Add Lumpsum stay off** until the Fund name is exactly a fund in the list (capital letters and extra spaces do not matter). New endpoint `/api/fundcheck?name=` (`calc.fund_exists`); the page waits 250 ms after typing, remembers confirmed names, and shows a short note when a name matches nothing. Lines already saved in the browser keep working.
- **Add SIP / Add Lumpsum** are dark purple (`.b-purple`).
- Tests: `ui63.py` (both pages). The test server has a test-only `ANYFUND=1` switch so older tests can type made-up names; ui63 runs without it. ui48/51/53 were adjusted for the new defaults.

## V69: the classic page is gone

- There is now ONE front end: the React page (source in `frontend/`, built files in `app/static/react`, committed so no Node.js is needed to run the app).
- Removed: `app/static/index.html` (the classic plain-HTML page), `app/static/vendor/` (its copy of Chart.js; the React build bundles its own), the "Classic page" link in the header, and the "falls back to the classic page" rule. If `app/static/react` is missing, `/` now says so (HTTP 503) instead of showing another page.
- `/classic` and `/next` still exist only as redirects to `/`, so old bookmarks keep working.
- Earlier README sections that talk about "the classic page" describe how the project got here; the React page is now the reference.
- Rule for new features from now on: change `frontend/src`, run `cd frontend && npx vite build`, and commit the rebuilt `app/static/react`.

## V70: pop-up windows and the Projection table on a phone

- **Windows behind the browser bars:** Edge on Android floats its address bar and bottom bar OVER the page (Chrome shrinks the page instead), so the title / Close button of the Projection, Guide, Market holidays and Recalc windows ended up behind the top bar and their end behind the bottom bar. On a phone (width up to 700 px) the windows now keep a gap (`--bar-gap`, 76 px) above and below, and their height limit is the smaller of their own limit and the room between the gaps (`.modalcard` in `styles.css`, set up in `Modal.jsx`). On a computer the gap is 0, so nothing changes there.
- **Projection year table:** it keeps its own 240 px scroll box (as before) but now shrinks to the screen width (`.pjtab`), because the general "tables are at least 620 px wide" rule pushed the Value and Gain columns off the right edge on a phone.
- Tests: `ui64.py` (table fits at 360 / 390 px and desktop), `ui65.py` (windows stay between the bars).

## V71: Find fund name note

- The "N of 47 institutions match" note under the Institution drop-down is shown only while you are narrowing the list. Once an institution is picked it is hidden (it stayed on screen and read like a result). Test: `ui66.py`.

## V72: one Institution box in Find fund name

- The institution filter box and the drop-down under it are now ONE box (`#fd_inst` in `FundFinder.jsx`). Blank = all institutions. Click or type in it to see the institutions (with their fund counts), narrowed by what you type; click a line, or use the arrow keys and Enter, to pick one. Escape closes the list.
- After a pick the box shows the institution's name and the fund list is filtered to it. Editing the text lets go of the pick (all institutions) until you pick again; clearing the box also means all institutions.
- Test: `ui66.py`. Old comparison tests that opened `/classic` (ui53, ui54, ui56, ui57) were retired, since `/classic` now just redirects to the main page and they would only compare the page with itself.

## V73: Tax tab (capital-gains estimate)

A new **Tax** tab next to Results / Charts / SIP Info. It is an ESTIMATE for a resident individual, not tax advice. It covers all funds together (the yearly exemption is per person, not per fund) and has two views: gains already **realised** per financial year, and **"If you sold everything today"**.

- **Code:** `app/tax.py` (all the arithmetic), `POST /api/tax` in `app/main.py` (runs the normal calculation, then `tax.compute`), `frontend/src/components/TaxTab.jsx` (screen and settings). `calc._load_navs` now also keeps each fund's MFApi `scheme_category` in `calc.CATEGORY`.
- **Method:** (1) each fund's purchases and sales (a switch-out is a sale) are matched first-in-first-out into "pieces"; (2) each piece gets a class (equity / specified debt / other) and a term, so a bucket: `eq_st`, `eq_lt`, `slab_st`, `oth_lt`; (3) per financial year (April to March) losses are set off, losses carried from earlier years are used, the equity long-term exemption is applied once across all funds, and the tax is added up; (4) units still held are treated as sold today for the second view, stacked on this year's realised gains, so "extra tax" is a real difference.
- **Rules used (FY 2026-27, unchanged by Budget 2026 and the Income-tax Act 2025):** equity funds: up to 12 months 20% (15% for sales before 23 Jul 2024), longer 12.5% above Rs 1.25 lakh a year (10% above Rs 1 lakh before FY 2024-25); units bought on or before 31 Jan 2018 use the higher of cost and the 31 Jan 2018 NAV, capped at the sale value. Debt funds bought on or after 1 Apr 2023: slab rate always. Other non-equity (and older debt units): slab up to 24 months, 12.5% after. Short-term losses offset any gain, long-term losses only long-term gains; leftovers carry to the next year within the data.
- **Fund class** comes from the MFApi category (`tax.classify`): equity schemes, arbitrage, equity savings, aggressive hybrid, balanced advantage and index funds count as equity; debt schemes and conservative hybrid as specified debt; anything else (gold, overseas, unknown) as other. Every fund has a drop-down on the tab to change its class; the choice, the slab % and the cess tick are kept in the browser (`sip-tax`).
- **Left out:** surcharge, exit load, IDCW payouts, STT/stamp duty, the old indexation rules for debt units sold before 23 Jul 2024, ELSS lock-in, income from outside the list. The exemption is used on the earlier gains first. These are listed on the tab under "How this is worked out".
- **Tests:** `test_tax.py` (the engine against hand-worked cases) and `ui67.py` (the tab). Rule changes: edit the constants at the top of `app/tax.py` and the text on the tab.

## V74: move to your own domain

- New `deploy/change-domain.sh` (and a section in `deploy/DEPLOY.md`): `sudo bash deploy/change-domain.sh new-domain.com`. It waits until the new name points at the server, writes a Caddyfile where the new address serves the app and `www.` plus the old address forward to it, validates it, reloads Caddy, and puts the old file back if anything fails. No app code changed.
- Reminder: the list lives in the browser (per web address), so export it to Excel before switching and upload it on the new address.

## V75: keep www. in the address bar
- `deploy/change-domain.sh` gets a `--www` option: `www.your-domain.com` serves the app and the bare name (plus the old address) forwards to it. Without the option nothing changes. No app code changed. Documented in `deploy/DEPLOY.md`.

## V76: accounts and a database
Everything below is **off unless `SIP_ACCOUNTS=1` is set**, so the app on your own PC and the old shared-password site work exactly as before.
With it on, people sign in with an **email and password** (open sign-up, which the owner can switch off) and each account's **SIP list is saved on the server** in a database
(MySQL on the server; SQLite is used for the automatic tests) instead of in the browser.

- **Backend:** `app/db.py` (tables `users` and `sip_rows`, SQLAlchemy; `save_list` refuses to overwrite a list another browser saved in between: it uses a version number per account), `app/accounts.py` (sign-up, sign-in, sign-out, change password, delete account, `GET/PUT /api/list`, a gate that makes every other `/api/` call need a login, rate limits, size limits), `app/useradmin.py` (list accounts, reset a password, delete). Passwords are salted scrypt hashes. The login is a JWT (HS256) in an HttpOnly, SameSite=Lax cookie; it carries the account's password counter, so changing the password signs every other browser out.
- **Front end:** `AuthScreen.jsx` (sign in / create account), `AccountWindow.jsx` (change password, delete account), `useServerList.js` (saves each change half a second after the last edit; a stale browser reloads instead of overwriting), `main.jsx` (decides which screen to show first). The list that an earlier version kept in the browser is offered once for import into the new account. Other settings (brightness, tab, tax choices) stay in the browser.
- **Server:** `deploy/setup-db.sh` (installs MySQL tuned for a 1 GB machine, creates the database and a user whose random password goes only into `/etc/sip.env`, turns accounts on, schedules the nightly backup), `deploy/backup-db.sh`, `deploy/user-admin.sh`. Settings: `SIP_ACCOUNTS`, `SIP_DB_URL`, `SIP_SIGNUP`, `SIP_MAX_USERS` (default 50), `SIP_MAX_ENTRIES` (default 300).
- **On your PC:** `run-local-accounts.bat` starts the app in accounts mode against your own local MySQL (see `deploy/DEPLOY.md`, "Accounts and the database").
- **Shared password kept as the default sign-in (V76 follow-up):** when `SIP_PASSWORD` is also set (it is on the hosted site) the sign-in screen opens on the old password-only form, with links "Sign in with an email" and "Create a new account". A shared-password sign-in is a **guest session**: it belongs to no account, the list stays in that browser (like before accounts), nothing is saved on the server, and the list is cleared on sign-in and on Log out. `/api/list`, change-password and delete-account answer 403 to a guest. Changing the shared password (`deploy/change-password.sh`) ends all guest sessions. The sign-in screen has the faded logo background of the old login page (`.authbg` in `styles.css`). Code: `/api/auth/shared` and the guest token (`"g": 1`, id 0) in `app/accounts.py`, `cfg.shared` in `/api/config`.
- The email is not verified and there is no reset email yet; a forgotten password is reset by the owner with `deploy/user-admin.sh`.
- Automatic tests (kept outside the zip): `test_accounts.py` (backend: sessions, limits, conflicts), `test_shared.py` (shared-password guest session) and `ui68.py` / `ui69.py` (browser: sign-in, import, saved list, two browsers, password change, delete; shared-password default screen); all pass.


## V77: sign-up with names and a username, sign-in by username or email, tables for later
- **Sign-up** now asks **first name, last name, username, email and password**; all are required. The username is 3 to 30 characters (letters, digits, `.` `_` `-`, starting with a letter or digit, no `@`) and is stored in lower case, so `Gdg` and `gdg` are the same name. Code: `check_profile` in `app/accounts.py`, `AuthScreen.jsx`.
- **Sign-in** has ONE field, "Username or email", plus the password: an `@` in it means an email, anything else is a username. The wrong-password limits count per typed name and per address, as before. The server also still accepts the older `email` field name.
- **Header:** after signing in, **"Hi, <first name>"** replaces the old "Saved" note. While a save is running it says "Saving…" and when a save fails "Not saved", so a problem is never hidden. Accounts without a name show "Hi, there".
- **Account window** has a new section "Your name and username" (`POST /api/auth/profile`): accounts made before V77 fill it in there; it opens by itself while something is missing. A username already used by another account is refused.
- **Database:** `users` gets the columns `username` (unique when set), `first_name`, `last_name`. The upgrade of an existing database is automatic and safe to repeat (`db._upgrade`): it adds only what is missing, and no data is changed or dropped. `deploy/user-admin.sh list` now shows username and name.
- **New empty tables for later** (from the "SIP Dashboard - Database Design v1" document, plus the parts of a SIP line): `funds`, `fund_name_history`, `sip_entries`, `sip_pauses`, `sip_redemptions`, `sip_moves`, `monthly_investment_records`. They are created automatically at the first start after the update and **no code reads or writes them yet**: lists are still saved in `sip_rows` as in V76. They are there so the structure can be viewed in MySQL Workbench and the logic built on it in a later version (column comments in `app/db.py`).
- `setup-db.sh` is NOT run again; the update is the usual `scp` + `update.sh`.
- Automatic tests (kept outside the zip): `test_v77.py` (upgrade of a V76-shaped database keeps accounts and lists; new tables empty), `test_v77_api.py` (sign-up rules, sign-in by username or email, profile changes, accounts from before V77), `ui70.py` (the same in the browser, incl. the header greeting). The table definitions were also compiled for the MySQL dialect to check the SQL.


## V78: admin, locking, red cross, new sign-in flow
- **Sign-in screen** opens on **Sign in** (username or email + password). Under it: **Create a new account** and **Login as admin** (the old shared password; shown only while `SIP_PASSWORD` is set on the server). Creating an account no longer signs you in: the screen goes back to **Sign in** with a note and your username filled in.
- **Login as admin** = the shared password. The admin has no account (a list made as admin stays in that browser only) and gets an **Admin** button beside **Log out**. Changing the shared password (`deploy/change-password.sh`) ends every admin session. The admin password now has real power, so keep it long and private.
- **Admin window** lists the accounts (username, name, email, dates, number of list lines; never passwords or list contents) with two buttons each: **Lock account** (or **Unlock account**) and **Delete account** (asks first; removes the account and its list for good). A locked account cannot sign in and an already open browser of it is signed out at its next call; nothing is deleted, unlocking brings it back. Code: `/api/admin/users`, `/api/admin/users/{id}/lock`, `DELETE /api/admin/users/{id}` in `app/accounts.py` (accepted only for an admin session; normal accounts get 403), `AdminWindow.jsx`.
- **No more "Delete my account"** in the Account window, and the old self-service `/api/auth/delete-account` call is removed. (The owner can still delete from the server: `deploy/user-admin.sh delete EMAIL`.)
- **Red cross:** every pop-up window (Guide, Account, Admin, Market Holidays, Projection, Date changes) closes with a red cross (X) instead of the word "Close" (`Modal.jsx`, `button.xclose` in `styles.css`; screen readers still hear "Close"). The header's **Close app** button (stops the local copy) is a different thing and keeps its name.
- **Database:** new column `users.is_locked` (default 0). Added automatically at the first start (safe to repeat; nothing is changed or dropped). Update steps are unchanged: `scp` + `update.sh`; do not run `setup-db.sh` again.
- Automatic tests (kept outside the zip): `test_admin.py` (admin login, who may use `/api/admin`, lock / unlock / delete, sessions ended), `test_accounts.py`, `test_v77.py`, `test_v77_api.py`, and the browser tests `ui68.py`, `ui69.py` (sign-in default, Login as admin, Admin window, red cross), `ui70.py`; all pass.

## V79: Find fund name – old rows cleared, words highlighted, typed institution picked

- **Old rows are cleared** the moment a new search starts (the page shows "Loading…" and no rows), so a slow answer can never leave the previous search's rows standing under new words or a new institution. A second check after the answer is read drops an answer if a newer search has started meanwhile (`go()` in `FundFinder.jsx`).
- **Typed words are highlighted** (yellow `mark.fd-hl`) in every fund name, and in the institution list while you type in the Institution box (`Hl` helper in `FundFinder.jsx`).
- **A complete institution name typed or pasted into the Institution box counts as picked.** Before, the box looked filled in but nothing was filtered until a line was clicked (or Enter pressed), so the full list stayed on screen.
- Test: `ui71.py`.

## V80: official website of each fund house

- **"official site ↗" link** after an institution name in Find fund name (every row), the SIP list (under the fund name) and SIP Info. It opens the fund house's own website in a new tab (`InstLink.jsx`, shared by those three places).
- **Where the addresses live:** `app/amc_sites.json` (institution name -> `url`, optional `aliases`). Only addresses confirmed from the fund house's own site or its own SEBI documents are listed (20 fund houses at 26 Dec 2026); a fund house that is not in the file simply shows its plain name. To add or fix one, edit the file and redeploy; no code change is needed.
- **Matching the names:** the app has two name systems (the institution worked out from a fund name, and MFApi's own "fund house" text of a SIP row, e.g. `PPFAS Mutual Fund` vs `Parag Parikh Mutual Fund`). Both are reduced to a plain key (lower case, without "mutual fund", letters and digits only; `calc._site_key` on the server, the same reduction in `InstLink.jsx`), and `aliases` in the file cover the odd ones (PPFAS, Kotak Mahindra, IDFC -> Bandhan, Reliance -> Nippon, Birla Sun Life, DSP BlackRock).
- **Server:** `GET /api/amc-sites` returns `{sites: {key: url}}`; the page fetches it once and shares it.
- Tests: `test_sites.py` (file and matching), `ui72.py` (links in Find fund name, no link for unknown houses).

## V81: official sites for all 48 fund houses

- **`app/amc_sites.json` now covers every fund house the app recognises** (48 entries; 20 were there in V80, 28 added). No code change: the V80 matching and the `official site ↗` link do the rest.
- **Rule kept:** an address is only listed when it was seen on the fund house's own website or in its own SEBI documents (SID / SAI / factsheet). The file is still the one place to fix an address.
- **Renamed fund houses** are covered by `aliases` so old and new MFApi names reach the same site: Zerodha CASE (Zerodha), Groww (Indiabulls), PGIM India (Principal, DHFL Pramerica), Bank of India (BOI AXA), WhiteOak Capital (YES), Navi (Essel), 360 ONE (IIFL), Bajaj Finserv, JioBlackRock.
- **Two to re-check by hand:** Zerodha (its own SID gives `www.zerodhacasefunds.com`; its documents are hosted on `zerodhafundhouse.com`) and 360 ONE (the address is the one its SID gives, a page under `www.360.one`). If either opens the wrong page, edit that line.
- Test: `test_sites.py` now expects all 48 houses to have a link.

## V82: "Official MF sites" window

- **New button "Official MF sites"** in the Add SIPs grid, beside **Projection**. It opens its own window (same frame as Projection: dark layer, red cross, Esc or a click outside closes it) that lists every fund house with its website and an **Open ↗** button (new tab, `noopener`). A box on top narrows the list as you type and a line shows "N of 48 fund houses". Code: `SitesWindow.jsx`, opened from `App.jsx`; styles `#sitesmodal` in `styles.css`.
- **Same data as V80/V81:** `app/amc_sites.json`. `/api/amc-sites` now also returns `list` (one `{name, url}` per fund house, sorted by name; aliases left out) next to the `sites` key table the small links use (`calc.AMC_LIST`).
- The Guide has a new "Official MF sites" entry. No database change.
- **Also in this zip: V81** (all 48 fund houses). V81's PR (#27) was merged into the old `v80` branch after #26 had already gone to `main`, so `main` still had only 20 addresses; V82 carries them to `main`.
- Test: `ui73.py`.

## V83: the list is saved only when you ask (accounts)

- **No autosave any more.** The list in your account changes only through the **Update my saved list** button (top right of "2. SIPs to calculate") or by answering **Yes** when you log out with unsaved changes.
- A row number that **blinks green** (same style as "Ongoing") is a line that is not in the database: new, edited in any way, or from an unsaved import. The header note shows "N unsaved" and the button shows the count. Removed lines cannot blink but are counted.
- After a save a pop-up says the data is updated and points to **Export list to Excel**. At log out the same pop-up has an Export button inside it, so the file can be taken before the screen clears.
- **Two devices:** a save overwrites what another device saved meanwhile (the page re-sends with the server's current version on a 409).
- **Import:** a file that differs from the saved list asks "are you sure"; an identical file keeps the saved lines (nothing blinks); a first-time account is not asked. Importing never saves. "Import them into my account" (old browser list) saves at once because the browser copy is removed.
- Close/reload with unsaved changes: the browser warns. Local copy and shared-password guests have no database, so nothing changes there.
- **Delete account** (admin) removes the user's list rows first, then the account (checked by `ui74.py`); **lock/unlock** leaves the list alone.
- Code: `frontend/src/useServerList.js` (manual save, diff against the saved list, overwrite on 409), `entries.js` (`signature`, `diffLists`), `components/SaveWindows.jsx` (the three pop-ups). No database change.

## V83.1: browser tab title

- Signed in: **<first name>'s portfolio** (falls back to the username, then "My portfolio"; follows a name change in the Account window at once). Admin: **mindOfSIP admin**. Sign-in screen, own PC and shared-password guest: **Mind of SIP** (was "SIP Calculator (React preview)"). Set in `App.jsx` (an effect on `document.title`) and `frontend/index.html`. No other change, no database change.

## V84: Find fund name no longer lists a fund twice

- **Cause:** MFApi's answer can contain the same fund (same scheme code) twice inside one page. The loader in `calc._fetch_all_schemes` checked its "already seen" list only before adding a page, so repeats within a page got through and showed up as two identical rows in Find fund name, with or without a keyword.
- **Fix:** the list is de-duplicated row by row, by scheme code compared as text. The "out of N in the source" figure drops a little accordingly. Test: `test_dedupe.py`.
- The move to normalised tables, planned earlier as V84, is now **V85** (not started).

## V85: settings gear, gear for Actions, admin Reset password

- **Header:** a signed-in user sees ONE gear button (`#settingsBtn`, `SettingsMenu.jsx`); clicking it opens a small menu with **Account** and **Log out** (closes on click elsewhere / Escape / after a choice). Admin and shared-password sessions keep their buttons unchanged.
- **Actions** button in "SIPs to calculate" is the same gear symbol (`GearIcon.jsx`, an inline SVG, not a text character, so it is never turned into a coloured emoji). Its aria-label is still "Actions".
- **Admin window:** new **Reset password** beside Lock / Delete. The admin types the new password twice inside the account's row; `POST /api/admin/users/{id}/password` (admin only) checks the length (12+), stores a new hash and raises `pw_version`, so that user is signed out on every browser and signs in with the new password. The list, the lock state and the account are untouched. Type the password only into that window, never into a chat or a screenshot.
- Tests: `ui76.py`, reset cases in `test_admin.py`. The move to normalised tables is now **V86** (not started).

## V86: phone (portrait) layout

- **The row number `#` is back on the phone cards** (it was hidden below 700px). It is a small badge at the card's top left, and it blinks green there too, so you can see which lines are not saved yet.
- The **gear (Actions)** button moved to the card's top right (shorter cards, less scrolling); the fund name leaves room for it.
- Header: the brightness slider is shorter and the group wraps, so the settings gear never leaves the screen; "N unsaved" stays on one line. The logo and the Guide button now share the card's full width.
- Checked at 360, 390 and 430 px wide (no sideways scroll). Test: `ui77.py`. CSS only plus two class names (`hdrright`, `brandcol`); no database change.
- The move to normalised tables is now **V87** (not started).

## V87: browser tab icon

- The green "bars" tile of the logo is now the tab icon (and the icon when the page is added to a phone's home screen). Files in `app/static/`: `favicon.png` (64 px, rounded transparent corners), `favicon.ico` (16/32/48/64), `apple-touch-icon.png` (180 px, solid background for iOS). `/favicon.ico` has its own route in `app/main.py`; the three files are open without signing in (the sign-in screen shows the icon too), also in the older shared-password page (`app/auth.py`). Linked from `frontend/index.html`. Test: `test_favicon.py`. No database change.
- The move to normalised tables is now **V88** (not started).

## V88: version label on the login screen

- The version (e.g. V88) now sits **fixed at the bottom left** of the login screen in every case: Sign in, Create your account and Admin login, as on the old login page. Before, it was inside the form under the title and missing on the admin login. `AuthScreen.jsx` (`#au_ver`) and `styles.css` (`.authver`). Test: `ui78.py`. No database change.
- The move to normalised tables is now **V89** (not started).

## V89: Withdrawn / Switch in / Switch out

- **Charts tab:** the By-institution table says **Withdrawn**, **Switch in**, **Switch out** (was Redeemed / Switched in / Switched out); "Redeemed as cash" in the figures is now "Withdrawn as cash".
- **Results tab:** the single "Redeemed" column (cash PLUS money switched out) is replaced by the same three columns in every table that has the money group: the Combined / institution / fund summary line, the Funds table and the SIP-row tables. Withdrawn = cash only (`cash_redeemed`, or `redeemed - switched_out` for a fund or a row); `combine()` in `calc.py` now also returns `cash_redeemed`, `switched_in`, `switched_out`. `Tables.jsx` (`HEAD`, `NumCells`, `withdrawn`).
- Not changed: the Excel / PDF report downloads (`report.py`) and the transaction labels ("Redeemed", "Switched out" on each transaction) keep their words. Test: `ui79.py`. No database change.
- The move to normalised tables is now **V91** (not started).


## V90: Top-up

- **Actions → Top-up** (only for ongoing SIPs): a one-time extra investment on a date you choose, kept **in the same SIP row** (field `topups[]` of the row, each `{date, amount}`; stored inside the row's JSON, so no database change). Works like a Lumpsum: bought at the NAV of that day (the next working day's NAV if it is not one), and added to Invested, gain and XIRR.
- It is **not an instalment**: it is not counted in the number of SIPs, first / last / next SIP, and pauses, stops and moved instalments do not touch it. A future date waits until it arrives. A date before the SIP starts is refused.
- Shown as a line under the row (`↳ Top-up on <date> — ₹amount`, ✕ removes it) and as type **Top-up** in Transactions, where **Edit date** moves it (`calc.py`: `topup` flag on the buy event; `entries.js`: `applyTopup`, `removeTopup`, `setTxDate`).
- Excel: optional sheet **Top-ups** (SIP #, Fund Name, Date, Amount) in the export, template and upload; the Excel/PDF report shows the type "Top-up". Test: `ui80.py`.
- The move to normalised tables is now **V92** (not started; it will also need a table for top-ups).

## V91: Import transactions

A new **Import transactions** button (card 1, under the Excel upload) opens a full page in three steps: **pick the statement → review what was concluded → Confirm**. Nothing is added to the list until Confirm.

- **Any file type** (`app/imp_read.py`): CSV / TSV / TXT (separator found by itself), Excel `.xlsx` `.xlsm` (the sheet that looks like transactions is chosen; cover sheets are skipped) and old `.xls` (needs `xlrd`), JSON (a list of objects), PDF (text statements such as a CAMS / KFintech CAS; a password-protected PDF asks for its password, used only to open that one file; needs `pypdf`). The type is decided by the first bytes, not only the file name.
- **Different wording per fund house / broker**: columns are found by header synonyms (Date / Transaction Date / NAV Date …, Scheme / Fund Name …, Type / Description / Narration …, Amount (INR) …, NAV / Price, Units). If they cannot be found the page offers a column chooser; the same chooser (and a date-order choice, day-first / month-first) is under "How the file was read" with a **Read again** button. Transaction wording is mapped by keywords: SIP / Systematic Investment, Purchase / Additional / Lumpsum, Redemption / Withdrawal / SWP, Switch In / Switch Out, and ignored lines (dividend payout, stamp duty, TDS …) are listed on the page. Types that are not understood are shown, never silently dropped. Folio, PAN, name and e-mail columns are never read or returned; the file is not stored or logged.
- **Inference** (`app/imp_infer.py`, the rules are listed at the top of the file with the reason for each): stamp duty is taken back out (999.95 → 1,000; 34,998.25 → 35,000); SIP vs Lumpsum vs Top-up; several SIPs in one fund (identical rows on one date are two SIPs, never duplicates); the SIP day as the earliest frequent day, a month-end cluster as day 30; each instalment matched to the nearest scheduled date (so a 30th that fell on a weekend is not a gap); missed months → pauses; the same month missed in several funds is pointed out; ongoing vs stopped; a one-off odd amount (975 for 4 months) imported at the usual amount with a note, a lasting step-up as two rows; redemptions on the oldest started row of the fund; a switch-out and switch-in on the same day joined as a switch + Switch-in row.
- **Review page** (`ImportPage.jsx`): per row: tick box, fund name (suggestions + Find fund name; a name that is not in the fund list blocks Confirm), start / day / amount, Ongoing or Stopped with the last day, every pause, top-up and redemption editable or removable, notes ("Check: …" for conclusions worth confirming), and a table of the units the file implies per fund to compare with the statement. Confirm adds the rows to the list or replaces it; rows that look like ones already in the list are flagged.
- Endpoint: `POST /api/import/analyse` (file, password, date_order, mapping). Tests: `test_import.py` (made-up data only; CSV, Excel, JSON, TSV, PDF plain and encrypted, month-first dates, no type column, step-ups, two SIPs) and `ui81.py`.
- Limits: PDFs are read as text lines (a date, a description and 3–4 numbers); layouts I have not seen may need the CSV / Excel download instead. A SIP's own start / day can differ from the statement by a few days because statements show the allotment date. A redemption is kept on one row of the fund. No database change.
- The move to normalised tables is now **V92** (not started; it will also need a table for top-ups).

## V91.1: statements in the HDFC layout (and other AMC account statements)

Found with a real HDFC Mutual Fund "Account Statement" PDF (V91 said it found no transaction lines):
- **Scheme header** is recognised by its ISIN code even without the word "ISIN" (`4008 / HDFC Large Cap Fund - Regular Plan - Growth* - INF179K01BE2 UCC : ...`); the fund-house code in front and the `*` are removed. When a statement has ISIN lines, ONLY those name a fund, so page headers and footers ("MFD* is Mutual Fund Distributor", "THANK YOU FOR INVESTING WITH ... MUTUAL FUND") can never be taken for one.
- **Number columns**: HDFC prints Amount, NAV, Price, Units, Balance (5); CAMS prints Amount, Units, Price, Balance (4). The layout whose units x NAV matches the amount is used (`_layout`).
- **Gross amount**: the line under a charged instalment ("Gross Amount: Rs.1000/-; Transaction Charges Levied 25.00") gives the real instalment: 975 + 25 charges = 1,000. This is also why some statements show 975 for a 1,000 SIP.
- **First instalment**: taken on the registration day, often far from the SIP day that follows (11 Jun, then 22 Jul, 20 Aug ...). A lone instalment of the same amount 3 to 7 weeks before a series is now joined to it, with a note.
- Transactions whose numbers wrapped onto the next line are joined; a PDF that prints every cell on its own line is tried as a second method.
- When a PDF still cannot be read, the page now shows the lines that start with a date, so the layout can be seen and the reader adjusted.
- Tests: an HDFC-style statement in `test_import.py` (made up), and the unreadable-PDF message in `ui81.py`.

## V91.2: PDFs stored column by column

Some statement PDFs (the real HDFC one) store a table column by column, so reading the text in file order gives scrambled lines: the units and NAV of a row come first, "SIP Purchase" and the amount last, and neighbouring cells touch ("1.942SIP Purchase"). `imp_read._positional_lines` now places every piece of text by its x / y position on the page (via pypdf's `visitor_text`), groups pieces with nearly the same y into one row, and reads each row left to right. Rotated text is left out. If a page gives no positions, the old plain-text order is used. The rest of the reader (ISIN headers, layouts, gross-amount lines) is unchanged. Test: a made-up PDF stored column by column in `test_import.py`.

## V91.3: the save / log-out notices are real pop-ups

The "Updated", "Unsaved changes" and "Import differs" notices (`SaveWindows.jsx`) were missing from the CSS rule that makes a window a fixed overlay (`styles.css`), so they were drawn as plain blocks at the very bottom of the page. They are now fixed over the whole screen, centred, with the rest of the page dimmed (z-index 70, above any other open window). `Modal` has a new `lockBackdrop` prop: a click on the dark layer no longer closes these three, so they must be answered with a button.

## V91.4: Axis-style statements (description first, date after it)

Statement PDFs print the same facts in different layouts, so the PDF reader works the layout out from the page instead of assuming one (`imp_read.py`):
- **Date anywhere in the row.** `_tx_after` reads rows that start with the description and carry the date after it ("Net Systematic Investment-Mobile App 15/12/2020 40.55 15/12/2020 999.95 ..."). The text after the first date must be only numbers and further dates (the NAV date), at least three of them, so the Gross and Stamp Duty lines of an Axis instalment and the SIP registration table are not taken for transactions. Only used inside a fund's section (a statement with ISIN headers).
- **Number columns found by arithmetic.** `_layout` tries every known order (HDFC: amount, NAV, price, units, balance; Axis: NAV, amount, price, units, balance; CAMS: amount, units, price, balance) and keeps the one where units x NAV matches the amount.
- **Fund header codes.** "Axis Large Cap Fund - Direct Growth( EF-DG) (Non - Demat)" and "... (EFDGG) - :" lose the fund house's own short code in brackets.
- **Fix:** the type word "mobile" made `TYPE_RULES` ignore "Systematic Investment-Mobile App"; it now only ignores "mobile no / number".
- The stamp duty (999.95 of 1,000) is taken back out by `imp_infer.whole()` as before.
Test: a made-up Axis-layout PDF stored column by column in `test_import.py`. The move to normalised tables, earlier called V92, is still not started.

## V92: the tests are part of the repo

The test suite used to live outside the repo, in the working folder of whoever was building the app, so a new work session had to rebuild it. It is now in `tests/` (about 35 files: browser tests with Playwright against a mock server, plus API and unit tests; see `tests/README.md`). Run it all with `bash tests/run_all.sh`.
- Paths are no longer hardcoded: each file finds the app from its own location (`_HERE`, `_ROOT` at the top of the file).
- Everything uses made-up data (`mockdata.py` replaces the MFApi calls; the importer tests build their own CSV / Excel / PDF statements). No real statement data belongs in `tests/`.
- Left out on purpose: old debugging scripts, tests of the retired classic page, and `test_app.py` (an early test that no longer passes and is not part of the suite).
- No change to the app itself: only the version label moved to V92. The deploy zip does not need the `tests/` folder.

## V93: one Switch column on the Combined line

Results tab, "All institutions combined": the Combined line now has one **Switch** column in place of Switch in and Switch out. Over the whole portfolio every switch out of one fund is the switch into another, so both columns always held the same number.
- The "Every SIP row" table is unchanged and keeps all its columns.
- With one institution or one fund selected, both columns stay: there the two amounts can differ (for example money switched to another fund house).
- If the two totals ever differ by a rupee or more (for example the receiving fund had no NAV yet on the switch date), the Switch cell shows both, marked "in" and "out".
- Screen change only: calculations, the Charts tab and the Excel / PDF exports are the same. No new packages, no database change. Test: `ui79.py`.

## V94: PDF statements of any fund house

Each new fund house used to need a new version (HDFC in V91.1, Axis in V91.4), because the reader knew printed layouts. An ICICI statement failed again: it prints the date and the unit balance a few points lower than the rest of the row, so a line held only "date + balance". The new reader, `app/imp_pdf.py`, knows no fund house. It uses what is the same in every statement:
- **Position.** Every character is placed by its exact box on the page (new package `pypdfium2`, Chrome's PDF engine). The order of storage, fonts, sideways pages and text printed twice no longer matter.
- **Arithmetic.** Of all numbers near a date, the three with units x NAV = amount are the units, NAV and amount, in whatever order they are printed. The running unit balance and the column headings settle which factor is the units.
- **Row bands.** The parts of one transaction may be printed at different heights. The numbers are gathered around each date in four ways (same line, nearest, below, above) and the way that satisfies the arithmetic most often is used.
- **Fund name** from an ISIN line (name before or after the code), a "Scheme:" label, a heading that reads like a fund name, or a column of the table (also wrapped). "(erstwhile ...)" and "(formerly ...)" are ignored when the name is looked up in the fund list.
- **Not transactions:** holdings summaries, SIP registration tables, notices, stamp-duty and charge lines. A bounced instalment removes the purchase it reverses.
- **Warnings on the review page:** the running balance jumps (a line may be missing), the statement starts with units already held, lines that could not be checked, no fund name found, an unknown transaction type.
- **Fallback: pick the columns.** When a table is not recognised, the page shows its dated lines and asks which column is the date, fund, type, amount, NAV and units (`imp_pdf.raw_table`, problem code `pick_columns`). "Pick the columns myself" under "How the file was read" does the same when the automatic reading is wrong. A sketch of the layout with all digits as 9 and names as x can be sent for improving the reader.
- The earlier reader stays: it is used when it finds more checked rows, or when `pypdfium2` is not installed. `run.bat` now installs again when `requirements.txt` has changed.
- **Not covered:** scanned statements (pictures). Two tables side by side on a page are not tested.
- Tests: `test_pdf.py` (a made-up statement in the ICICI manner, 100 random layouts from `pdf_layouts.py`, warnings, fallback) and `ui83.py` (the fallback page). On 400 further random layouts not used while building, 398 were read without any error and the other 2 gave a warning or asked for the columns; V93 read none of 200 such layouts fully right.
- One new package, no database change.

## V95: a tidier top section

- **Brightness** rests as a small button (a symbol and a tiny bar showing the level). Selecting it opens the Bright / slider / Dark control. It goes back to the small size after Bright or Dark is pressed, on a click elsewhere, on Esc, or 3 seconds after the last use (never in the middle of a drag).
- **"Hi, name"** in the header is big and bold. The working notes in the same place ("N unsaved", "Saving…", "Not saved") stay small.
- **Account window:** both sections, "Your name and username" and "Change password", start folded. Accounts that have no name or username yet see the reminder above the sections.
- **Amount** starts blank instead of 5000 and is cleared after each line is added. Add SIP and Add Lumpsum stay off until the fund name is a real fund and the amount is above 0.
- **Import transactions** has the same look as "Choose File" next to it (one shared style in `styles.css`).
- Screen change only: no new packages, no database change. Test: `ui84.py`.

## V96: missing recent NAVs come from AMFI

MFApi.in copies its NAVs from AMFI and sometimes falls behind (in the last week of December 2026 it stopped at 24 Dec while AMFI had every day up to the 31st). The app then valued everything at the old NAV and could not buy later instalments.
- **MFApi.in stays the main source.** Only when a working day after its newest NAV is missing, the app asks AMFI for that fund's missing days and adds them. Today counts as missing from 9 pm Indian time. When MFApi.in has caught up, its own NAVs are used again and AMFI is not asked.
- **Safety check:** AMFI is also asked for MFApi's newest day. If the two NAVs of that day do not agree, AMFI's answer is not used.
- **AMFI slow or down:** a calculation waits at most 8 seconds for it, all funds together; a later answer is used the next time. After a failure AMFI is left alone for 5 minutes. The result is then the same as before V96. An answer is reused for 15 minutes.
- **On screen:** the "Last updated" line says "Source: MFApi.in, newest days from AMFI" when days were filled in; the Excel and PDF reports say the same. The Tax tab uses the same NAVs.
- **Not covered:** AMFI does not replace MFApi.in. Fund search and the older history still need it. Weekend NAVs of liquid funds are not taken from AMFI. AMFI's address (`www.amfiindia.com/api/nav-history`, the one its own NAV history page uses) is not a documented service, so it may change; the app then goes on with MFApi.in alone.
- `SIP_AMFI=0` in the environment (`/etc/sip.env` on the server) turns this off.
- Code: `load_navs_many` and the block above it in `app/calc.py`. Tests: `test_amfi.py`, `ui85.py`. No new packages, no database change.

## V97: official 2027 market holidays, tentative 2028

- **2027 is official.** NSE published its trading holiday circular for 2027 (NSE/CMTR/78111) on 22 Dec 2026. All 19 dates already in the app match it, so no SIP date changes; the red "Tentative" line and the * marks are gone for 2027 and the source line names the circular.
- **2028 is added as tentative,** with the red notice. It has the same holidays as the 2027 list (14 on weekdays, 4 on a weekend; Good Friday and Ambedkar Jayanti fall on the same day, 14 Apr). The dates come from published 2028 calendars for India and were checked by calculating the moon's phase for Mumbai. "Next SIP date" uses them when it reaches 2028.
- **Least certain (marked \*):** Id-Ul-Fitr 27 Feb, Bakri Id 6 May and Muharram 4 Jun depend on sighting the moon (for Bakri Id the calendars are split between Friday 5 and Saturday 6 May). Ram Navami is 3 Apr in most calendars and 4 Apr in one. Diwali-Balipratipada, 18 Oct, was worked out from the moon's phase only.
- **When NSE publishes 2028** (expected late December 2027): replace the dates in `app/holidays.json`, remove the * marks, set `"official": true` and name the circular. Use the trading holidays circular, not the settlement one.
- Tests: `test_holidays.py`, `ui86.py`. No new packages, no database change.

## V98: account passwords can be 4 characters

- **The shortest account password is now 4 characters** (it was 12). This holds everywhere an account password is set: Create account, Account > Change password, Admin > Reset password, and `deploy/user-admin.sh reset-password`. Longer passwords are still fine (up to 200), and existing passwords keep working; nobody has to change anything.
- **The admin password is not changed by this.** It is set on the server with `deploy/change-password.sh`. Keep it long: it can reset or delete every account. The change-password page of the older one-password mode still asks for 12.
- **A short password is easier to guess.** What holds guessing back is the wrong-password limit: 5 wrong tries per sign-in name and 20 per internet address in 10 minutes, then a wait. Avoid 1234, 0000 and birth years, and prefer letters with digits.
- Code: `MIN_LEN` in `app/accounts.py` (the rule) and `frontend/src/passwordRule.js` (what the screens show). Tests: `test_accounts.py`, `test_admin.py`, `ui68.py`, `ui76.py`. No new packages, no database change.
