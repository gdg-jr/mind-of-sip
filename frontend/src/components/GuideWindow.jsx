import Modal from './Modal.jsx';

// GUIDE window: the same help text as the old classic page (retired in V69), as plain JSX. Edit the wording here when a feature changes

export default function GuideWindow({ onClose }) {
  return (
    <Modal id="guidemodal" label="Guide" maxWidth={820} maxHeight="90vh" title="Guide: how to use Mind of SIP" onClose={onClose}>
    <p className="muted" style={{margin: "4px 0 10px"}}>Follow the steps first. Open any section below for what a particular button does.</p>
    <h3 style={{margin: "8px 0 4px"}}>Quick start</h3>
    <ol className="guide">
      <li><b>Add your SIPs.</b> In <i>1. Add SIPs</i>, start typing the <b>Fund name</b> and pick from the suggestions (or use <b>Find fund name</b>). Enter the <b>Start year</b>, <b>Start month</b>, <b>Day</b> of the month the SIP is debited, and the <b>Amount</b>. Leave <b>End date</b> blank if the SIP is still running. Click <b>Add SIP</b>. Repeat for each fund.<br />
        <span className="muted">Have many? Upload an Excel file instead, or fill in the template (link under the form).</span></li>
      <li><b>Check the list</b> under <i>2. SIPs to calculate</i>. Use the <b>⚙ gear</b> in the Actions column of a row to change anything (edit, redeem, switch, stop, pause, resume or remove).</li>
      <li>Click <b>Calculate</b>. You land on the <b>Results</b> tab.</li>
      <li>Look around: <b>Results</b> (numbers), <b>Charts</b> (pictures) and <b>SIP Info</b> (first / last / next SIP dates and instalment counts). Use <b>Show</b> and <b>Fund</b> to look at one institution or one fund.</li>
      <li><b>Export</b> what you see to Excel or PDF, or download the charts as a picture.</li>
      <li><b>Keep it fresh.</b> Click <b>Refresh NAVs</b> for the latest prices, or set <b>Auto refresh</b>. Changes you make to the list update the results by themselves.</li>
    </ol>
    <h3 style={{margin: "14px 0 4px"}}>What each button does</h3>
    <details><summary>1. Add SIPs</summary><ul className="guide">
      <li><b>Fund name</b>: type a few words; suggestions come from the live fund list. Pick the <i>Direct Growth</i> plan unless you hold another one.</li>
      <li><b>Add SIP</b>: puts the line in your list. Add SIP and Add Lumpsum stay grey until the fund name is a real fund and you have typed an amount. Nothing is calculated until you click Calculate.</li>
      <li><b>Add Lumpsum</b>: records ONE investment made on the date given by Start year, Start month and Day. It does not repeat every month, and the End date box is not used. The line carries a blue <i>Lumpsum</i> tag, and its End date column shows the investment date. Like a SIP buy, it uses that day's NAV, or the next working day's if the market was closed. A lumpsum can be edited, redeemed from, switched or removed, but it cannot be stopped or paused. It cannot be dated in the future.</li>
      <li><b>Find fund name</b>: opens a full page with every fund. Pick an institution (type in the small box to shorten that list), type search words, tick or untick <i>Direct plans, Growth option only</i>, page through (20 per page) and press <b>Select</b>. The name is filled in for you and you return to the main page. <b>Return to main page</b> goes back without choosing.</li>
      <li><b>Market Holidays</b>: shows the days the market is closed this year. A SIP due on one of them is bought on the next trading day.</li>
      <li><b>Upload Excel / Download template</b>: the template explains the layout (a SIPs sheet, plus an optional Redemptions sheet). Uploading replaces the current list after asking you.</li>
      <li><b>Import transactions</b> (V91): choose a statement or transaction history (CSV, Excel, JSON or PDF; a PDF may ask for its password). The program works out each SIP's start, day, amount, pauses and stop date, plus lumpsums, top-ups, redemptions and switches, and shows them on a page for you to check. Notes say what was concluded and what to check. Change anything, untick rows you do not want, then press <b>Confirm</b> to add them to your list (or replace it). The file is not stored; folio numbers, PAN and names are ignored. If a PDF table cannot be recognised, the page shows its lines and you choose which column is the date, fund, amount and so on.</li>
    </ul></details>
    <details><summary>2. SIPs to calculate: saving your list (accounts)</summary><ul className="guide">
      <li><b>Nothing is saved by itself.</b> A row number that blinks green means that line is new or changed and is not yet in your account (an imported file blinks too, until saved).</li>
      <li><b>Update my saved list</b> (top right of the section) saves the list to your account. A message then reminds you to use <b>Export list to Excel</b> to keep a copy of the updated list. If the list was changed on another device meanwhile, this save replaces it.</li>
      <li><b>Log out</b> asks whether to update your saved list when something is not saved: Yes saves it (and offers the Excel export before you leave), No logs out and drops the changes.</li>
      <li><b>Upload Excel</b> with a file that differs from your saved list asks "Are you sure?"; the import itself never saves.</li>
    </ul></details>
    <details><summary>2. SIPs to calculate: the gear (Actions) menu on each row</summary><ul className="guide">
      <li><b>Edit</b>: change the fund, start month and year, day or amount. The end date is changed with Stop or Pause instead. The results update by themselves.</li>
      <li><b>Top-up</b> (ongoing SIPs): add a one-time extra investment on a date you choose. It stays in this row, counts as money invested, is not an installment, and shows as <b>Top-up</b> in Transactions (Edit date works on it). Remove it with the ✕ under the row.</li>
      <li><b>Redeem</b>: take money out on a date, either the entire holding or a precise amount.</li>
      <li><b>Switch</b>: move money from this fund into another on a date. A <i>Switch-in</i> line for the new fund appears automatically; use <b>Find fund name</b> inside the panel to pick it.</li>
      <li><b>Stop</b>: the SIP ended on a date. It keeps its units, which are still valued at today's NAV. The row shows as Stopped. Use the ✕ under the row if you stopped it by mistake.</li>
      <li><b>Pause</b>: skip instalments for a while. Choose the date the pause starts and either a number of months (1 to 24, the SIP restarts by itself after that) or <i>Manual</i>. Units already bought are kept. While paused the End date column shows a blinking orange <b>Paused</b> (the colour of the Pause button). Hover over it to see whether the SIP restarts by itself on a date or needs a manual Resume.</li>
      <li><b>Resume</b>: replaces Pause on a paused SIP. Give the date instalments start again; it must be after the pause date.</li>
      <li>The little ✕ on a line under a row removes that stop, pause or redeem, and the SIP goes back to how it was.</li>
      <li><b>Remove</b>: deletes the line (asks first). A switch-in line fed by it goes too.</li>
      <li>Drag a row (or use ▲▼ on a phone) to change the order. The order is kept in the results.</li>
    </ul></details>
    <details><summary>Below the list: Calculate, Refresh, Export, Remove</summary><ul className="guide">
      <li><b>Calculate</b>: works out everything and opens the Results tab.</li>
      <li><b>Refresh NAVs</b>: fetches the latest prices and updates every number, keeping the tab and selections you are on. <b>Auto refresh</b> does this on a timer (1, 5, 10 or 30 minutes).</li>
      <li><b>Export list to Excel</b>: saves your list in the same layout the upload accepts, so you can load it again later.</li>
      <li><b>Remove all</b> / <b>Remove all active</b> (ongoing SIPs) / <b>Remove all dormant</b> (SIPs with an end date, lumpsums and one-time switch-ins): ask first, and clear the results. A button is greyed out when there is nothing of that kind.</li>
    </ul></details>
    <details><summary>Results tab</summary><ul className="guide">
      <li><b>Show</b> and <b>Fund</b>: look at everything combined, one institution, or one fund. Charts, SIP Info and the exports follow your choice. Funds with a running SIP are green and blink.</li>
      <li>The top lines are the <b>Combined</b> (or institution / fund) total and the <b>Active SIPs</b> count. Each row then shows invested, withdrawn (cash taken out), switch in and switch out (money moved between your own funds; the Combined line shows them as one <b>Switch</b> amount, because over all your funds they are the same), current value, gain and XIRR (the yearly return that accounts for when each rupee went in).</li>
      <li><b>Performance</b>: how the selection moved over 1 day, 1 week, 1 month, 6 months and 1 year. <b>← Back to results</b> returns.</li>
      <li><b>Export to Excel</b>, <b>Export PDF (summary)</b> and <b>Export PDF (with transactions)</b>: file names carry the fund or institution you selected.</li>
    </ul></details>
    <details><summary>Charts tab</summary><ul className="guide">
      <li><b>Show / Fund</b> pick what is drawn. For All institutions or Compare institutions a <b>Graph</b> choice appears: Default (line + bars), Doughnut, Pie, Stacked area, Columns or Lines. The one you pick replaces the default graphs.</li>
      <li><b>Download charts (PNG)</b> and <b>(PDF)</b>: one picture of exactly what is on screen.</li>
    </ul></details>
    <details><summary>SIP Info tab</summary><ul className="guide">
      <li>One line per row: status, SIP amount, <b>First SIP date</b>, <b>Last SIP date</b>, <b>Next SIP date</b> and <b>Total SIPs</b>. A stopped or paused SIP keeps its first and last dates; only running SIPs have a next date (a * means the due date was a weekend or holiday). A one-time or switch-in line shows “-”.</li>
      <li><b>Export to Excel</b> / <b>Export PDF</b> follow the Show and Fund choice.</li>
    </ul></details>
        <details><summary>Official MF sites: websites of the fund houses</summary><ul className="guide">
      <li>Click <b>Official MF sites</b> beside Projection in the Add SIPs grid. A window lists every fund house with its website; type in the box to narrow the list, then click <b>Open</b> to visit the site in a new tab.</li>
    </ul></details>
<details><summary>Projection: what could a SIP grow to?</summary><ul className="guide">
      <li>Click <b>Projection</b> in the Add SIPs grid. Choose <b>Projected value</b> (give a monthly SIP, the years and a return you assume) or <b>SIP needed for a goal</b> (give the amount you want and the years; it works out the monthly SIP).</li>
      <li><b>Yearly step-up</b> raises the SIP by that percentage every year. <b>Already invested</b> is money that keeps growing at the same return. <b>Inflation</b> is optional and also shows the result in today's money.</li>
      <li><b>Use my current SIPs</b> (shown once you have results) fills in the monthly total of your running SIPs and what they are worth now.</li>
      <li>It is an illustration with the same return every year. Real markets move up and down, so treat it as a what-if, not a forecast.</li>
    </ul></details>
    <details><summary>Heads up strip</summary><ul className="guide">
      <li>After you calculate, a <b>Heads up</b> box appears above the tabs when something needs attention: a SIP due in the next 7 days, a pause ending within 7 days, a SIP ending within 30 days, or a fund whose NAV has not updated for over a week.</li>
      <li>The ✕ hides it until something changes. It only looks at what is on this page; it does not send emails or messages.</li>
    </ul></details>
    <details><summary>How the numbers are worked out</summary><ul className="guide">
      <li>Units bought = amount ÷ NAV, to 4 decimals. A SIP or one-time buy uses that day's NAV, or the next day the fund published one if the date is a weekend or market holiday.</li>
      <li>Redeems and switches use the NAV of that day, or the previous working day if there is none. Today's value uses the latest NAV available.</li>
      <li><b>XIRR</b> is the yearly return worked out from the exact dates and amounts of every instalment, redemption and the current value.</li>
      <li>Not included: tax, exit load, stamp duty, and anything your broker or platform charges. The NAV already has the fund's running costs taken out.</li>
      <li>NAVs come from MFApi.in, a free public source. When it is some days behind, the missing days come from AMFI, the official source. Your fund statement is the final word if a number differs.</li>
    </ul></details>
    <details><summary>Top of the page</summary><ul className="guide">
      <li><b>Brightness</b> (the small ☀ button at the top): select it to open the Bright / Dark slider, any shade in between; it goes back to the small size by itself. <b>Log out</b> (hosted site; the admin also has an <b>Admin</b> button there to lock, reset the password of, or delete accounts) or <b>Close app</b> (local copy). On a site with accounts, the <b>⚙ settings</b> button (the same gear symbol) holds <b>Account</b> and <b>Log out</b>; <b>Account</b> opens your account window (your name and username, change password), and the <b>Hi, your name</b> greeting shows that you are signed in (it changes to <b>N unsaved</b>, <b>Saving…</b> or <b>Not saved</b> when that is the case). Your list is kept in your account only when you ask: see <b>Update my saved list</b> in the SIPs to calculate section. The version number next to the title tells you which release you are on.</li>
      <li>Your list is remembered in this browser, but signing in again starts with an empty list.</li>
    </ul></details>
    <details><summary>Good to know</summary><ul className="guide">
      <li>Prices (NAVs) come from MFApi.in, and the newest days from AMFI when MFApi.in is behind. “Last updated” shows when they were fetched and the latest NAV date.</li>
      <li>A SIP buys at that day's NAV, or the next day's if there is none (weekend or holiday).</li>
      <li>Blinking green means a SIP is still running. This tool is for tracking only; it is not investment advice.</li>
    </ul></details>
    </Modal>
  );
}
