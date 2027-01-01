import { useEffect, useRef, useState } from 'react';
import NameInput from './NameInput.jsx';
import { todayStr } from '../entries.js';
import { addSip, addLump } from '../entries.js';

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export const MonthOptions = () => MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>);

// Names already confirmed as real funds (kept while the page is open, so picking the same fund again needs no new check)
const knownFunds = new Set();

// Card 1, "Add SIPs": the form and the Add SIP / Add Lumpsum buttons. The fields are kept as text, as typed.
// Same defaults as the old classic page (retired in V69). 'entries' is the list, 'setEntries' replaces it, 'say' shows a message under the list.
// The Fund name box has the suggestions drop-down (NameInput); 'Find fund name' opens the full finder page and fills the box with the chosen fund.
export default function AddForm({ entries, setEntries, say, openFinder, children }) {
  // V95: the amount starts blank (it used to start at 5000), so a made-up amount can never be added by mistake.
  // The start date is today's date (your computer's date when the page opens), so it is always the day you are logging in on.
  const [f, setF] = useState(() => { const [y, m, d] = todayStr().split('-').map(Number); return { name: '', year: String(y), month: String(m), day: String(d), amount: '', end: '' }; });
  // Is the typed name exactly a fund in the list? Add SIP / Add Lumpsum stay off until it is, so the list can never hold an invented name.
  // 'chk' remembers the answer for one name; it only counts while the box still holds that same name.
  const [chk, setChk] = useState({ name: '', ok: false });
  useEffect(() => {
    const n = f.name.trim();
    if (!n) { setChk({ name: '', ok: false }); return; }
    if (knownFunds.has(n.toLowerCase())) { setChk({ name: n, ok: true }); return; }
    const t = setTimeout(async () => {          // wait for a pause in typing, then ask the server
      try {
        const j = await (await fetch('/api/fundcheck?name=' + encodeURIComponent(n))).json();
        if (j.ok) knownFunds.add(n.toLowerCase());
        setChk({ name: n, ok: !!j.ok });
      } catch (e) { setChk({ name: n, ok: false }); }
    }, 250);
    return () => clearTimeout(t);
  }, [f.name]);
  const nameOk = chk.ok && chk.name === f.name.trim();
  // V95: both buttons also wait for an amount above 0. The hint (shown when pointing at a greyed-out button) names the thing still missing.
  const valid = nameOk && Number(f.amount) > 0;
  const hint = valid ? '' : nameOk ? 'Type the amount first.' : 'Pick a fund from the suggestions, or with Find fund name. The name must match a fund in the list.';
  const asked = f.name.trim() && chk.name === f.name.trim() && !chk.ok;   // the check finished and found nothing
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const nameRef = useRef(null);

  const onAddSip = () => { setEntries(addSip(entries, f).list); setF({ ...f, name: '', amount: '', end: '' }); nameRef.current.hide(); };   // hide: the box was cleared by code, not typing
  const onAddLump = () => {
    const r = addLump(entries, f);
    if (r.error) { say(r.error); return; }
    setEntries(r.list);
    // an End date typed for a lumpsum is not used; say so instead of ignoring it silently
    say('Lumpsum added' + (f.end ? ' (the End date box is not used for a lumpsum)' : '') + '. Click Calculate to see the results.');
    setF({ ...f, name: '', amount: '', end: '' }); nameRef.current.hide();
  };

  return (
    // addrow: the fields along the top, Find fund name under the Fund name box, and all the buttons in one group (see .addrow in styles.css)
    <div className="row addrow">
      <div className="namecol">
      <label>Fund name<NameInput id="f_name" ref={nameRef} placeholder="e.g. HDFC Flexi Cap Direct Growth" value={f.name} onValue={(n) => setF((cur) => ({ ...cur, name: n }))} /></label>
      <button className="b-blue" onClick={() => openFinder((n) => setF((cur) => ({ ...cur, name: n })), 'f_name')} title="Browse every fund in the source, by institution, and pick one">Find fund name</button>
      {asked && <span className="muted neg" id="f_hint" style={{ maxWidth: 330 }}>No fund has exactly this name. Pick one from the suggestions or use Find fund name.</span>}
      </div>
      <label>Start year<input id="f_year" type="number" style={{ width: 80 }} value={f.year} onChange={set('year')} /></label>
      <label>Start month<select id="f_month" style={{ width: 120 }} value={f.month} onChange={set('month')}><MonthOptions /></select></label>
      <label>Day of month<input id="f_day" type="number" min="1" max="31" style={{ width: 70 }} value={f.day} onChange={set('day')} /></label>
      <label>Amount (₹)<input id="f_amt" type="number" min="0" style={{ width: 90 }} value={f.amount} onChange={set('amount')} /></label>
      <label>End date <span className="muted">(blank = ongoing)</span><input id="f_end" type="date" value={f.end} onChange={set('end')} /></label>
      <div className="btns"><span className="lbl-gap" aria-hidden="true">&nbsp;</span><div className="btnrow">
      <button className="b-purple" disabled={!valid} title={hint} onClick={onAddSip}>Add SIP</button>
      <button className="b-purple" disabled={!valid} onClick={onAddLump} title={valid ? 'Record ONE investment made on the date given (start year, month and day). It does not repeat every month. The End date box is not used.' : hint}>Add Lumpsum</button>
      {children}
      </div></div>
    </div>
  );
}
