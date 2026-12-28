import { useState } from 'react';
import { MonthOptions } from './AddForm.jsx';
import NameInput from './NameInput.jsx';
import { isLump, isSwitchIn, lumpDate, nameOf, byId, openPause, todayStr, applyEdit, applyStop, applyPause, applyResume, applyRedeem, applyTopup } from '../entries.js';

// The panel that opens under a row: Edit, Stop, Pause, Resume, Redeem or Switch. Each keeps its own fields as text and, on its button,
// calls the matching rule in entries.js; an {error} is shown under the list, a {list} replaces the list and closes the panel.
// 'done(result)' is given by the list: it shows the error or stores the new list.
export default function RowPanel({ e, mode, entries, done, close, openFinder }) {
  const t0 = todayStr();
  const pad = (n) => String(n).padStart(2, '0');
  const Note = ({ children }) => <p className="muted" style={{ margin: '6px 0 0' }}>{children}</p>;
  const Cancel = () => <button onClick={close}>Cancel</button>;

  if (mode === 'edit') return <EditPanel e={e} entries={entries} done={done} close={close} pad={pad} Note={Note} Cancel={Cancel} openFinder={openFinder} />;
  if (mode === 'stop') return <StopPanel e={e} t0={t0} done={done} entries={entries} Note={Note} Cancel={Cancel} />;
  if (mode === 'pause') return <PausePanel e={e} t0={t0} done={done} entries={entries} Note={Note} Cancel={Cancel} />;
  if (mode === 'resume') return <ResumePanel e={e} t0={t0} done={done} entries={entries} Note={Note} Cancel={Cancel} />;
  if (mode === 'topup') return <TopupPanel e={e} t0={t0} done={done} entries={entries} Note={Note} Cancel={Cancel} />;
  return <RedeemPanel e={e} mode={mode} t0={t0} done={done} entries={entries} Note={Note} Cancel={Cancel} openFinder={openFinder} />;
}

const Panel = ({ children }) => <tr className="panel"><td colSpan={7}>{children}</td></tr>;

function EditPanel({ e, entries, done, pad, Note, Cancel, openFinder }) {
  const lump = isLump(e), sw = isSwitchIn(e), src = sw ? byId(entries, e.switched_from) : null, red = src ? src.redemptions.find((r) => r.switch_to === e.id) : null;
  // the starting values of the fields, as the old classic page (retired in V69) shows them
  const [v, setV] = useState({
    name: e.fund_name, year: String(e.start_year), month: String(e.start_month), day: String(e.day_of_month),
    date: lump ? lumpDate(e) : `${e.start_year}-${pad(e.start_month)}-${pad(e.day_of_month)}`,
    amount: lump ? String(e.amount) : sw ? (red && red.amount != null ? String(red.amount) : '') : String(e.amount),
  });
  const set = (k) => (ev) => setV({ ...v, [k]: ev.target.value });
  // the name box (with suggestions) and the button that opens the finder page and brings the chosen fund back into this panel
  const nameBox = <NameInput id="e_name" value={v.name} onValue={(n) => setV((cur) => ({ ...cur, name: n }))} />;
  const find = <button type="button" className="b-blue" onClick={() => openFinder((n) => setV((cur) => ({ ...cur, name: n })), 'e_name')} title="Browse every fund and pick one">Find fund name</button>;
  const save = () => done(applyEdit(entries, e.id, v), 'saved');   // 'saved' lets the list say 'Updating the results…' when results are on screen
  if (lump) return (
    <Panel><div className="row"><strong>Edit lumpsum</strong>
      <label>Fund name{nameBox}</label>{find}
      <label>Date invested<input id="e_date" type="date" value={v.date} onChange={set('date')} /></label>
      <label>Amount (₹)<input id="e_amt" type="number" min="1" style={{ width: 110 }} value={v.amount} onChange={set('amount')} /></label>
      <button className="primary" onClick={save}>Save</button><Cancel /></div>
      <Note>A lumpsum is one investment on one date. If that day has no NAV (weekend or holiday) the next working day's NAV is used.</Note></Panel>);
  if (sw) return (
    <Panel><div className="row"><strong>Edit switch-in</strong>
      <label>Fund switched to{nameBox}</label>{find}
      <label>Switch date<input id="e_date" type="date" value={v.date} onChange={set('date')} /></label>
      <label>Amount (₹) <span className="muted">(blank = entire holding)</span><input id="e_amt" type="number" min="1" style={{ width: 110 }} value={v.amount} onChange={set('amount')} /></label>
      <button className="primary" onClick={save}>Save</button><Cancel /></div>
      <Note>The date and amount are the switch out of <b>{e.switched_from ? nameOf(entries, e.switched_from) : ''}</b>, so they are changed there as well.</Note></Panel>);
  return (
    <Panel><div className="row"><strong>Edit SIP</strong>
      <label>Fund name{nameBox}</label>{find}
      <label>Start year<input id="e_year" type="number" style={{ width: 80 }} value={v.year} onChange={set('year')} /></label>
      <label>Start month<select id="e_month" style={{ width: 120 }} value={v.month} onChange={set('month')}><MonthOptions /></select></label>
      <label>Day of month<input id="e_day" type="number" min="1" max="31" style={{ width: 70 }} value={v.day} onChange={set('day')} /></label>
      <label>Amount (₹)<input id="e_amt" type="number" min="1" style={{ width: 100 }} value={v.amount} onChange={set('amount')} /></label>
      <button className="primary" onClick={save}>Save</button><Cancel /></div>
      <Note>The end date is changed with the Stop and Pause buttons{e.end_date ? ` (currently ${e.end_date})` : ''}. Redemptions and switches under the row keep their own dates.</Note></Panel>);
}

function StopPanel({ e, t0, entries, done, Note, Cancel }) {
  const [d, setD] = useState(t0);
  return (
    <Panel><div className="row"><strong>Stop SIP: {e.fund_name}</strong>
      <label>Last day of the SIP<input id="p_date" type="date" value={d} onChange={(x) => setD(x.target.value)} /></label>
      <button className="primary" onClick={() => done(applyStop(entries, e.id, d))}>Stop SIP</button><Cancel /></div>
      <Note>No installments are made after this date. Your units stay invested. Click the ✕ under the row to undo.</Note></Panel>);
}

function PausePanel({ e, t0, entries, done, Note, Cancel }) {
  const [d, setD] = useState(t0), [mo, setMo] = useState('');
  return (
    <Panel><div className="row"><strong>Pause SIP: {e.fund_name}</strong>
      <label>Paused from<input id="p_date" type="date" value={d} onChange={(x) => setD(x.target.value)} /></label>
      <label>For how long<select id="p_months" value={mo} onChange={(x) => setMo(x.target.value)}><option value="">Manual (I will click Resume)</option>
        {Array.from({ length: 24 }, (_, i) => <option key={i} value={i + 1}>{i + 1} month{i ? 's' : ''}</option>)}</select></label>
      <button className="primary" onClick={() => done(applyPause(entries, e.id, d, mo))}>Pause SIP</button><Cancel /></div>
      <Note>No installments from the pause date. With a number of months the SIP restarts by itself after that time; with Manual it stays paused until you click Resume and give a date.</Note></Panel>);
}

function ResumePanel({ e, t0, entries, done, Note, Cancel }) {
  const p = openPause(e);
  const [d, setD] = useState(t0 > p.paused_from ? t0 : p.paused_from);
  return (
    <Panel><div className="row"><strong>Resume SIP: {e.fund_name}</strong>
      <label>Resume from<input id="p_date" type="date" value={d} onChange={(x) => setD(x.target.value)} /></label>
      <button className="primary" onClick={() => done(applyResume(entries, e.id, d))}>Resume SIP</button><Cancel /></div>
      <Note>Installments start again from this date (paused since {p.paused_from}{p.resume_on ? `; it was set to resume on ${p.resume_on}` : ''}).</Note></Panel>);
}

function RedeemPanel({ e, mode, t0, entries, done, Note, Cancel, openFinder }) {
  const sw = mode === 'switch';
  const [v, setV] = useState({ date: t0, how: 'all', amount: '', to: '' });
  const set = (k) => (x) => setV({ ...v, [k]: x.target.value });
  return (
    <Panel><div className="row">
      <strong>{sw ? 'Switch out of' : 'Redeem from'} {e.fund_name}</strong>
      <label>On date<input id="p_date" type="date" value={v.date} onChange={set('date')} /></label>
      <label>How much<select id="p_mode" value={v.how} onChange={set('how')}>
        <option value="all">Entire holding that day</option><option value="amt">Precise amount</option></select></label>
      <label>Amount (₹)<input id="p_amt" type="number" min="1" style={{ width: 100 }} disabled={v.how === 'all'} value={v.amount} onChange={set('amount')} /></label>
      {sw && <><label>Switch to fund<NameInput id="p_to" placeholder="e.g. HDFC Small Cap Direct Growth" value={v.to} onValue={(n) => setV((cur) => ({ ...cur, to: n }))} /></label>
        <button type="button" className="b-blue" onClick={() => openFinder((n) => setV((cur) => ({ ...cur, to: n })), 'p_to')} title="Browse every fund and pick one">Find fund name</button></>}
      <button className="primary" onClick={() => done(applyRedeem(entries, e.id, mode, v))}>{sw ? 'Switch' : 'Redeem'}</button>
      <Cancel /></div>
      <Note>{sw ? 'A new row for the target fund is added automatically, starting on that date with the switched amount.' : 'The money leaves the portfolio as cash.'} If the amount is more than you hold that day, everything you hold is used.</Note></Panel>);
}

// V90: Top-up: a one-time extra investment into this SIP's fund (not an instalment; the monthly SIP carries on as before).
function TopupPanel({ e, t0, entries, done, Note, Cancel }) {
  const [v, setV] = useState({ date: t0, amount: '' });
  const set = (k) => (x) => setV({ ...v, [k]: x.target.value });
  return (
    <Panel><div className="row">
      <strong>Top-up for {e.fund_name}</strong>
      <label>On date<input id="p_date" type="date" value={v.date} onChange={set('date')} /></label>
      <label>Amount (₹)<input id="p_amt" type="number" min="1" style={{ width: 110 }} value={v.amount} onChange={set('amount')} /></label>
      <button className="primary" onClick={() => done(applyTopup(entries, e.id, v))}>Add top-up</button>
      <Cancel /></div>
      <Note>A one-time extra investment in this fund, like a Lumpsum but kept in this row. It counts as money invested, it is not an installment, and the SIP carries on as before. A date that is not a working day uses the next working day's NAV.</Note></Panel>);
}
