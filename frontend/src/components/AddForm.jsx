import { useRef, useState } from 'react';
import NameInput from './NameInput.jsx';
import { addSip, addLump } from '../entries.js';

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
export const MonthOptions = () => MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>);

// Card 1, "Add SIPs": the form and the Add SIP / Add Lumpsum buttons. The fields are kept as text, as typed.
// Same defaults as the classic page. 'entries' is the list, 'setEntries' replaces it, 'say' shows a message under the list.
// The Fund name box has the suggestions drop-down (NameInput); 'Find fund name' opens the full finder page and fills the box with the chosen fund.
export default function AddForm({ entries, setEntries, say, openFinder, children }) {
  const [f, setF] = useState({ name: '', year: '2022', month: '1', day: '5', amount: '5000', end: '' });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const nameRef = useRef(null);

  const onAddSip = () => { setEntries(addSip(entries, f).list); setF({ ...f, name: '', end: '' }); nameRef.current.hide(); };   // hide: the box was cleared by code, not typing
  const onAddLump = () => {
    const r = addLump(entries, f);
    if (r.error) { say(r.error); return; }
    setEntries(r.list);
    // an End date typed for a lumpsum is not used; say so instead of ignoring it silently
    say('Lumpsum added' + (f.end ? ' (the End date box is not used for a lumpsum)' : '') + '. Click Calculate to see the results.');
    setF({ ...f, name: '', end: '' }); nameRef.current.hide();
  };

  return (
    // addrow: the fields along the top, Find fund name under the Fund name box, and all the buttons in one group (see .addrow in styles.css)
    <div className="row addrow">
      <div className="namecol">
      <label>Fund name<NameInput id="f_name" ref={nameRef} placeholder="e.g. HDFC Flexi Cap Direct Growth" value={f.name} onValue={(n) => setF((cur) => ({ ...cur, name: n }))} /></label>
      <button className="b-blue" onClick={() => openFinder((n) => setF((cur) => ({ ...cur, name: n })), 'f_name')} title="Browse every fund in the source, by institution, and pick one">Find fund name</button>
      </div>
      <label>Start year<input id="f_year" type="number" style={{ width: 80 }} value={f.year} onChange={set('year')} /></label>
      <label>Start month<select id="f_month" style={{ width: 120 }} value={f.month} onChange={set('month')}><MonthOptions /></select></label>
      <label>Day of month<input id="f_day" type="number" min="1" max="31" style={{ width: 70 }} value={f.day} onChange={set('day')} /></label>
      <label>Amount (₹)<input id="f_amt" type="number" style={{ width: 90 }} value={f.amount} onChange={set('amount')} /></label>
      <label>End date <span className="muted">(blank = ongoing)</span><input id="f_end" type="date" value={f.end} onChange={set('end')} /></label>
      <div className="btns"><span className="lbl-gap" aria-hidden="true">&nbsp;</span><div className="btnrow">
      <button onClick={onAddSip}>Add SIP</button>
      <button onClick={onAddLump} title="Record ONE investment made on the date given (start year, month and day). It does not repeat every month. The End date box is not used.">Add Lumpsum</button>
      {children}
      </div></div>
    </div>
  );
}
