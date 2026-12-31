import { useEffect, useRef, useState } from 'react';
import NameInput from './NameInput.jsx';
import { MonthOptions } from './AddForm.jsx';
import { inr } from '../format.js';
import { newId, todayStr } from '../entries.js';

// V91: the IMPORT TRANSACTIONS page. Three steps, all on this one page:
//   1. pick the statement (CSV, Excel, JSON or PDF; a PDF may ask for its password). The server reads it in memory, keeps nothing,
//      and answers with PROPOSED rows (/api/import/analyse): SIPs with their pauses and stop date, top-ups, lumpsums, redemptions, switches.
//   2. REVIEW: every proposed row is shown with the notes that say what was concluded and what to check. Everything can be changed here:
//      fund name, start, day, amount, ongoing / stopped, each pause, top-up and redemption; a row can be left out with its tick box.
//   3. CONFIRM: only the button at the bottom puts the rows into the list (added to it, or in place of it). Nothing is saved by this page.
// Like Find fund name it takes over the whole page; 'hidden' keeps it (and everything typed) while the Find fund name page is open.
const ACCEPT = '.csv,.tsv,.txt,.xlsx,.xlsm,.xls,.json,.pdf';
const FIELDS = [['date', 'Date'], ['scheme', 'Fund / scheme name'], ['type', 'Transaction type'], ['amount', 'Amount'], ['nav', 'NAV (price)'], ['units', 'Units']];
const pad = (n) => String(n).padStart(2, '0');
const dateOf = (r) => `${r.start_year}-${pad(r.start_month)}-${pad(r.day_of_month)}`;

export default function ImportPage({ existing, openFinder, onClose, onConfirm, hidden }) {
  const [stage, setStage] = useState('pick');             // 'pick' | 'review'
  const [file, setFile] = useState(null);
  const [password, setPassword] = useState('');
  const [needPw, setNeedPw] = useState(false);
  const [order, setOrder] = useState('auto');             // date order: auto | dmy | mdy
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [sampleLines, setSampleLines] = useState([]);              // lines of a PDF that start with a date, shown when no transactions were found
  const [cols, setCols] = useState(null);                 // {columns, header_row} when the columns could not be found by themselves
  const [map, setMap] = useState({});                     // the user's own column choice {field: index}
  const [data, setData] = useState(null);                 // the server's answer
  const [rows, setRows] = useState([]);                   // the proposed rows, editable (each has include: true/false)
  const [mode, setMode] = useState('add');                // 'add' to the current list, or 'replace' it
  const [problems, setProblems] = useState([]);
  const drop = useRef(null), timers = useRef({});

  useEffect(() => { window.scrollTo(0, 0); }, [stage]);
  useEffect(() => () => Object.values(timers.current).forEach(clearTimeout), []);

  // ---- step 1 -> 2: send the file, show the answer
  const analyse = async (over = {}) => {
    if (!file) { setErr('Choose a statement file first.'); return; }
    setBusy(true); setErr(''); setSampleLines([]);
    const fd = new FormData();
    fd.append('file', file);
    fd.append('password', over.password !== undefined ? over.password : password);
    fd.append('date_order', over.order || order);
    const mp = over.map !== undefined ? over.map : (cols ? { ...map, _header: cols.header_row, ...(cols.raw ? { _table: 'raw' } : {}) } : null);
    if (mp && Object.keys(mp).length > 1) fd.append('mapping', JSON.stringify(mp));
    try {
      const r = await fetch('/api/import/analyse', { method: 'POST', body: fd });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) {
        const d = j.detail && typeof j.detail === 'object' ? j.detail : { message: typeof j.detail === 'string' ? j.detail : 'The file could not be read.' };
        setNeedPw(d.code === 'password_required' || d.code === 'password_wrong');
        // V94: a PDF table the reader could not work out: show it, with the columns it guessed already chosen
        if (d.code === 'pick_columns') { setCols({ columns: d.columns, header_row: 0, raw: true, preview: d.preview || [], count: d.row_count }); setMap(cols && cols.raw && !over.map ? map : (d.guess || {})); setStage('pick'); }
        if (d.code === 'need_mapping') { setCols({ columns: d.columns || [], header_row: d.header_row || 0 }); setMap({}); }
        setErr(d.message); setSampleLines(d.sample_lines || []);
        return;
      }
      setNeedPw(false); setCols(null); setData(j);
      setRows(j.rows.map((x) => ({ ...x, include: true })));
      setProblems([]); setStage('review');
    } catch (e) { setErr('The server could not be reached. Please try again.'); }
    finally { setBusy(false); }
  };
  const pick = (f) => { setFile(f || null); setErr(''); setNeedPw(false); setCols(null); setPassword(''); };

  // ---- the editable rows
  const upd = (id, patch) => setRows((rs) => rs.map((r) => (r.id === id ? { ...r, ...(typeof patch === 'function' ? patch(r) : patch) } : r)));
  // typing a fund name: ask the server (after a short pause) whether a fund with exactly that name exists
  const setName = (id, name) => {
    upd(id, { fund_name: name, name_ok: null });
    clearTimeout(timers.current[id]);
    if (!name.trim()) return;
    timers.current[id] = setTimeout(async () => {
      try { const j = await (await fetch('/api/fundcheck?name=' + encodeURIComponent(name.trim()))).json(); upd(id, (r) => (r.fund_name === name ? { name_ok: !!j.ok } : {})); }
      catch (e) { /* unknown: leave it unchecked */ }
    }, 400);
  };
  const setDate = (id, v) => { const [y, m, d] = v.split('-').map(Number); if (y && m && d) upd(id, { start_year: y, start_month: m, day_of_month: d }); };
  const patchList = (id, key, k, patch) => upd(id, (r) => ({ [key]: r[key].map((x, i) => (i === k ? { ...x, ...patch } : x)) }));
  const dropFrom = (id, key, k) => setRows((rs) => {
    const gone = (rs.find((r) => r.id === id) || { [key]: [] })[key][k];
    return rs.map((r) => {
      if (r.id === id) return { ...r, [key]: r[key].filter((_, i) => i !== k) };
      // taking out a switch also leaves out the row it feeds
      if (key === 'redemptions' && gone && gone.switch_to && r.id === gone.switch_to) return { ...r, include: false };
      return r;
    });
  });
  const byId = (id) => rows.find((r) => r.id === id);
  const followsSource = (r) => !!r.switched_from && byId(r.switched_from) && !byId(r.switched_from).include;   // a switch-in cannot stay without its source

  // ---- step 3: check, then hand the rows over
  const confirm = () => {
    const sel = rows.filter((r) => r.include && !followsSource(r));
    const bad = [];
    const label = (r) => (r.fund_name || '(no name)') + (r.kind === 'lumpsum' ? ' (' + (r.switched_from ? 'switch-in' : 'lumpsum') + ')' : ' (SIP)');
    sel.forEach((r) => {
      const sw = !!r.switched_from, start = dateOf(r);
      if (!r.fund_name.trim()) bad.push(label(r) + ': enter a fund name.');
      else if (r.name_ok === false) bad.push(label(r) + ': this name is not in the fund list. Use Find fund name.');
      if (!(r.start_year >= 1990 && r.start_year <= 2100)) bad.push(label(r) + ': the year must be between 1990 and 2100.');
      if (!(r.day_of_month >= 1 && r.day_of_month <= 31)) bad.push(label(r) + ': the day must be between 1 and 31.');
      if (!sw && !(+r.amount > 0)) bad.push(label(r) + ': enter an amount above zero.');
      if (r.kind === 'sip' && r.end_date && r.end_date < start.slice(0, 8) + '01') bad.push(label(r) + ': the end date is before the start.');
      (r.pauses || []).forEach((p) => { if (!p.paused_from || (p.resume_on && p.resume_on <= p.paused_from)) bad.push(label(r) + ': a pause needs a start date and a later resume date.'); });
      (r.topups || []).forEach((t) => { if (!t.date || t.date < start || !(+t.amount > 0)) bad.push(label(r) + ': a top-up needs a date on or after the start and an amount above zero.'); });
      (r.redemptions || []).forEach((x) => { if (!x.date || (x.amount != null && x.amount !== '' && !(+x.amount > 0))) bad.push(label(r) + ': a redemption needs a date and an amount above zero (or blank for the entire holding).'); });
    });
    if (!sel.length) bad.push('Nothing is ticked: tick at least one row, or use Cancel.');
    setProblems(bad);
    if (bad.length) { setTimeout(() => { const el = document.getElementById('imp_problems'); if (el) el.scrollIntoView({ block: 'center' }); }, 0); return; }
    // new ids, so a second import never clashes with what is in the list; links between a switch and its switch-in follow
    const ids = {}; sel.forEach((r) => { ids[r.id] = newId(); });
    const out = sel.map((r) => ({
      id: ids[r.id], kind: r.kind, fund_name: r.fund_name.trim(), start_year: +r.start_year, start_month: +r.start_month, day_of_month: +r.day_of_month,
      amount: r.switched_from ? null : +r.amount, end_date: r.kind === 'sip' && r.end_date ? r.end_date : null,
      redemptions: (r.redemptions || []).map((x) => ({ date: x.date, amount: x.amount === '' || x.amount == null ? null : +x.amount, switch_to: x.switch_to && ids[x.switch_to] ? ids[x.switch_to] : null })),
      pauses: (r.pauses || []).map((p) => ({ paused_from: p.paused_from, resume_on: p.resume_on || null, months: p.months || null })),
      topups: (r.topups || []).map((t) => ({ date: t.date, amount: +t.amount })),
      switched_from: r.switched_from && ids[r.switched_from] ? ids[r.switched_from] : null, moves: {},
    }));
    onConfirm(out, mode);
  };

  // ---------------------------------------------------------------- render
  const wrap = (children) => <div id="importpage" className="imppage" style={{ display: hidden ? 'none' : undefined }}>{children}</div>;

  if (stage === 'pick') return wrap(<>
    <div className="bar" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
      <h1 style={{ margin: 0 }}>Import transactions</h1>
      <button id="imp_back" onClick={onClose}>Return to main page</button>
    </div>
    <div className="card">
      <p style={{ marginTop: 0 }}>Choose the statement or transaction history from your fund house, broker or app. The file can be <b>CSV, Excel, JSON or PDF</b>.
        The program works out each SIP's start, day, amount, pauses and stop date, and your lumpsums, top-ups, redemptions and switches. You check and change
        everything on the next page before anything is added to your list.</p>
      <p className="muted">The file is read once and forgotten: it is not stored. Only fund names, dates and amounts are used; folio numbers, PAN, names and e-mail addresses are ignored.
        A PDF opened with a password uses the password only to open that file.</p>
      <div ref={drop} id="imp_drop" className="impdrop" onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); if (e.dataTransfer.files[0]) pick(e.dataTransfer.files[0]); }}>
        <input id="imp_file" type="file" accept={ACCEPT} onChange={(e) => pick(e.target.files[0])} />
        <div className="muted">{file ? file.name : 'or drop the file here'}</div>
      </div>
      {needPw && <div className="row" style={{ marginTop: 10 }}>
        <label>PDF password<input id="imp_pw" type="password" autoComplete="off" value={password} onChange={(e) => setPassword(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') analyse(); }} /></label></div>}
      {cols && <div id="imp_map" style={{ marginTop: 10 }}>
        <p className="muted" style={{ margin: '4px 0' }}>Tell me which column holds what (date, fund and amount are needed):</p>
        <div className="row">{FIELDS.map(([f, name]) => <label key={f}>{name}
          <select id={'imp_map_' + f} value={map[f] === undefined ? '' : map[f]} onChange={(e) => setMap({ ...map, [f]: e.target.value === '' ? undefined : +e.target.value })}>
            <option value="">{f === 'date' || f === 'scheme' || f === 'amount' ? '(choose)' : '(none)'}</option>
            {cols.columns.map((c, i) => <option key={i} value={i}>{c}</option>)}</select></label>)}</div>
        {cols.raw && <div className="tablewrap" style={{ overflowX: 'auto', marginTop: 8 }}>
          <table className="rows" id="imp_preview"><thead><tr>{cols.columns.map((c, i) => <th key={i} style={{ textAlign: 'left' }}>{i === 0 ? 'Fund (heading)' : 'Column ' + i}
            <div className="muted" style={{ fontWeight: 400 }}>{(FIELDS.find(([f]) => map[f] === i) || [0, ''])[1]}</div></th>)}</tr></thead>
            <tbody>{cols.preview.map((r, k) => <tr key={k}>{r.map((v, i) => <td key={i} style={{ textAlign: 'left' }}>{v}</td>)}</tr>)}</tbody></table>
          <p className="muted" style={{ margin: '4px 0 0' }}>{cols.count} line{cols.count === 1 ? '' : 's'} with a date found; {cols.preview.length} shown.</p></div>}</div>}
      <div className="row" style={{ marginTop: 12 }}>
        <label>Dates in the file are<select id="imp_order" value={order} onChange={(e) => setOrder(e.target.value)}>
          <option value="auto">Found automatically</option><option value="dmy">Day first (31/12/2026)</option><option value="mdy">Month first (12/31/2026)</option></select></label>
        <button id="imp_read" className="primary" disabled={busy || !file} onClick={() => analyse()}>{busy ? 'Reading…' : 'Read the file'}</button>
      </div>
      {err && <p id="imp_err" className="neg" role="alert" style={{ marginBottom: 0 }}>{err}</p>}
      {sampleLines.length > 0 && <div id="imp_sample" className="muted" style={{ marginTop: 8 }}>The shape of the table in this PDF, with every digit as 9 and names as x. It holds no personal data, so you can send it to have the reader improved:
        <pre style={{ whiteSpace: 'pre-wrap', margin: '4px 0 0', fontSize: 12 }}>{sampleLines.join('\n')}</pre></div>}
    </div>
  </>);

  // ---- review
  const rep = data.report, incl = rows.filter((r) => r.include && !followsSource(r));
  const sameAsList = incl.filter((r) => existing.some((e) => e.fund_name === r.fund_name && e.kind === r.kind && e.start_year === r.start_year && e.start_month === r.start_month)).length;
  const unknown = Object.entries(rep.unknown_types || {});
  const ignored = Object.entries(rep.ignored || {});
  const sample = new Date(2026, 11, 31);
  const Note = ({ n }) => <li className={n.level === 'check' ? 'impcheck' : 'impinfo'}>{n.level === 'check' ? <b>Check: </b> : null}{n.text}</li>;

  return wrap(<>
    <div className="bar" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
      <h1 style={{ margin: 0 }}>Import transactions: check what was found</h1>
      <button id="imp_back" onClick={onClose}>Cancel and return</button>
    </div>
    <div className="card" id="imp_summary">
      <p style={{ margin: 0 }}><b>{data.summary.transactions}</b> transactions read from <b>{file && file.name}</b>, in <b>{data.summary.funds}</b> fund{data.summary.funds === 1 ? '' : 's'}.
        They give <b>{data.summary.rows}</b> row{data.summary.rows === 1 ? '' : 's'} for your list. Nothing has been added yet.</p>
      {data.warnings.map((w, i) => <p key={i} className="neg" style={{ margin: '8px 0 0' }}>{w}</p>)}
      {unknown.length > 0 && <p className="neg" id="imp_unknown" style={{ margin: '8px 0 0' }}>Not understood and skipped: {unknown.map(([t, n]) => `“${t || '(blank)'}” × ${n}`).join(', ')}.
        If these are real purchases or redemptions, tell me the right column in “How the file was read”.</p>}
      {ignored.length > 0 && <p className="muted" style={{ margin: '8px 0 0' }}>Ignored because they do not change your holding: {ignored.map(([t, n]) => `${t} × ${n}`).join(', ')}.</p>}
      {rep.bad_dates > 0 && <p className="neg" style={{ margin: '8px 0 0' }}>{rep.bad_dates} line(s) had a date I could not read and were skipped.</p>}
      {rep.date_ambiguous && <p className="neg" id="imp_ambig" style={{ margin: '8px 0 0' }}>Every date in the file could be read day-first or month-first. I used day first ({sample.toLocaleDateString('en-GB')}).
        If your file is month first, change it below.</p>}
    </div>

    <details className="card" id="imp_how">
      <summary><b>How the file was read</b> <span className="muted">(columns, date order, units per fund)</span></summary>
      <p className="muted">Columns used: {Object.entries(rep.columns).map(([f, c]) => `${(FIELDS.find((x) => x[0] === f) || [f, f])[1]} = “${c}”`).join(' · ')}.</p>
      <div className="row">
        <label>Dates are<select id="imp_order2" value={order} onChange={(e) => setOrder(e.target.value)}>
          <option value="auto">Found automatically ({rep.date_order === 'mdy' ? 'month first' : 'day first'})</option><option value="dmy">Day first</option><option value="mdy">Month first</option></select></label>
        {rep.all_columns && FIELDS.map(([f, name]) => <label key={f}>{name}
          <select value={map[f] !== undefined ? map[f] : (rep.column_index[f] !== undefined ? rep.column_index[f] : '')}
            onChange={(e) => setMap({ ...map, [f]: e.target.value === '' ? -1 : +e.target.value })}>
            <option value="">(none)</option>{rep.all_columns.map((c, i) => <option key={i} value={i}>{c}</option>)}</select></label>)}
        <button id="imp_reread" disabled={busy} onClick={() => analyse({ order, map: { ...rep.column_index, ...map, _header: rep.header_row, ...(rep.table ? { _table: rep.table } : {}) } })}>{busy ? 'Reading…' : 'Read again'}</button>
        {rep.from_pdf && <button id="imp_pickcols" disabled={busy} onClick={() => { setMap({}); analyse({ order, map: { _table: 'raw', _header: 0 } }); }}>Pick the columns myself</button>}
      </div>
      <p className="muted" style={{ marginBottom: 4 }}>Units this file implies per fund (compare with the closing units on your statement):</p>
      <table className="rows" id="imp_units"><thead><tr><th>Fund</th><th>Transactions</th><th>First</th><th>Last</th><th>Money in</th><th>Money out</th><th>Units</th></tr></thead>
        <tbody>{data.schemes.map((s) => <tr key={s.name}><td style={{ textAlign: 'left' }}>{s.name}</td><td>{s.transactions}</td><td>{s.first}</td><td>{s.last}</td>
          <td>{inr(s.money_in)}</td><td>{s.money_out ? inr(s.money_out) : ''}</td><td>{s.units == null ? '' : s.units.toLocaleString('en-IN', { maximumFractionDigits: 3 })}</td></tr>)}</tbody></table>
    </details>

    <h2 style={{ marginBottom: 6 }}>Proposed rows</h2>
    <p className="muted" style={{ marginTop: 0 }}>Untick a row to leave it out. Change anything that looks wrong: fund name, start, day, amount, stop date, pauses, top-ups and redemptions.</p>
    {rows.map((r) => {
      const sw = !!r.switched_from, src = sw ? byId(r.switched_from) : null, off = !r.include || followsSource(r);
      const kindName = sw ? 'Switch-in' : r.kind === 'lumpsum' ? 'Lumpsum' : 'SIP';
      return (
        <div key={r.id} className={'card improw' + (off ? ' impoff' : '')} data-id={r.id}>
          <div className="row" style={{ alignItems: 'center' }}>
            <label className="impinc"><input type="checkbox" className="imp_inc" checked={r.include && !followsSource(r)} disabled={followsSource(r)}
              onChange={(e) => upd(r.id, { include: e.target.checked })} /> <span className={'tag' + (r.kind === 'lumpsum' ? ' lump' : '')}>{kindName}</span></label>
            <label style={{ flex: '1 1 320px' }}>Fund name
              <NameInput id={'imp_name_' + r.id} value={r.fund_name} onValue={(n) => setName(r.id, n)} /></label>
            <button type="button" className="b-blue" onClick={() => openFinder((n) => { clearTimeout(timers.current[r.id]); upd(r.id, { fund_name: n, name_ok: true }); }, 'imp_name_' + r.id)}>Find fund name</button>
            {r.name_ok === false && <span className="neg imp_badname">Not in the fund list: use Find fund name</span>}
          </div>
          {r.kind === 'sip' && <div className="row" style={{ marginTop: 8 }}>
            <label>Start month<select className="imp_month" style={{ width: 120 }} value={r.start_month} onChange={(e) => upd(r.id, { start_month: +e.target.value })}><MonthOptions /></select></label>
            <label>Year<input className="imp_year" type="number" style={{ width: 80 }} value={r.start_year} onChange={(e) => upd(r.id, { start_year: +e.target.value })} /></label>
            <label>Day of month<input className="imp_day" type="number" min="1" max="31" style={{ width: 70 }} value={r.day_of_month} onChange={(e) => upd(r.id, { day_of_month: +e.target.value })} /></label>
            <label>Amount (₹)<input className="imp_amt" type="number" min="1" style={{ width: 100 }} value={r.amount == null ? '' : r.amount} onChange={(e) => upd(r.id, { amount: e.target.value })} /></label>
            <label>Status<select className="imp_status" value={r.end_date ? 'stopped' : 'ongoing'}
              onChange={(e) => upd(r.id, { end_date: e.target.value === 'stopped' ? (r.last_date || todayStr()) : null })}>
              <option value="ongoing">Ongoing</option><option value="stopped">Stopped</option></select></label>
            {r.end_date && <label>Last day<input className="imp_end" type="date" value={r.end_date} onChange={(e) => upd(r.id, { end_date: e.target.value })} /></label>}
          </div>}
          {r.kind === 'lumpsum' && <div className="row" style={{ marginTop: 8 }}>
            <label>{sw ? 'Switch date' : 'Date invested'}<input className="imp_date" type="date" value={dateOf(r)} onChange={(e) => setDate(r.id, e.target.value)} /></label>
            {sw ? <span className="muted">Amount: the switched amount{src ? ' from ' + src.fund_name : ''}</span>
              : <label>Amount (₹)<input className="imp_amt" type="number" min="1" style={{ width: 110 }} value={r.amount == null ? '' : r.amount} onChange={(e) => upd(r.id, { amount: e.target.value })} /></label>}
          </div>}
          {(r.pauses || []).map((p, k) => <div key={'p' + k} className="row impsub">
            <span>⏸ Paused from</span><input type="date" className="imp_pf" value={p.paused_from} onChange={(e) => patchList(r.id, 'pauses', k, { paused_from: e.target.value, months: null })} />
            <span>resumes on</span><input type="date" className="imp_pr" value={p.resume_on || ''} onChange={(e) => patchList(r.id, 'pauses', k, { resume_on: e.target.value || null, months: null })} />
            <button className="xbtn" title="Remove this pause" onClick={() => dropFrom(r.id, 'pauses', k)}>✕</button></div>)}
          {(r.topups || []).map((t, k) => <div key={'t' + k} className="row impsub">
            <span>Top-up on</span><input type="date" className="imp_td" value={t.date} onChange={(e) => patchList(r.id, 'topups', k, { date: e.target.value })} />
            <span>₹</span><input type="number" className="imp_ta" style={{ width: 100 }} value={t.amount} onChange={(e) => patchList(r.id, 'topups', k, { amount: e.target.value })} />
            <button className="xbtn" title="Remove this top-up" onClick={() => dropFrom(r.id, 'topups', k)}>✕</button></div>)}
          {(r.redemptions || []).map((x, k) => <div key={'r' + k} className="row impsub">
            <span>{x.switch_to ? 'Switch to ' + ((byId(x.switch_to) || {}).fund_name || '?') : 'Redeem'} on</span>
            <input type="date" className="imp_rd" value={x.date} onChange={(e) => patchList(r.id, 'redemptions', k, { date: e.target.value })} />
            <span>₹</span><input type="number" className="imp_ra" style={{ width: 100 }} placeholder="entire" value={x.amount == null ? '' : x.amount}
              onChange={(e) => patchList(r.id, 'redemptions', k, { amount: e.target.value === '' ? null : e.target.value })} />
            <button className="xbtn" title="Remove this line" onClick={() => dropFrom(r.id, 'redemptions', k)}>✕</button></div>)}
          {r.notes && r.notes.length > 0 && <ul className="impnotes">{r.notes.map((n, i) => <Note key={i} n={n} />)}</ul>}
          <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>From {r.tx_count} transaction{r.tx_count === 1 ? '' : 's'} · statement name: {r.scheme_label}</div>
        </div>);
    })}

    <div className="card" id="imp_confirm">
      {problems.length > 0 && <div id="imp_problems" className="neg" role="alert"><b>Please fix these first:</b><ul>{problems.slice(0, 12).map((p, i) => <li key={i}>{p}</li>)}{problems.length > 12 && <li>… and {problems.length - 12} more</li>}</ul></div>}
      {sameAsList > 0 && <p className="neg" id="imp_dupe">{sameAsList} of the ticked rows look the same as rows already in your list. Choose “Replace my list”, or untick them, so they are not counted twice.</p>}
      <div className="row" style={{ alignItems: 'center' }}>
        <label className="impradio"><input type="radio" name="impmode" checked={mode === 'add'} onChange={() => setMode('add')} /> Add to my list{existing.length ? ` (${existing.length} row${existing.length === 1 ? '' : 's'} now)` : ''}</label>
        <label className="impradio"><input type="radio" name="impmode" checked={mode === 'replace'} onChange={() => setMode('replace')} /> Replace my list</label>
        <button id="imp_confirm_btn" className="primary" onClick={confirm}>Confirm: add {incl.length} row{incl.length === 1 ? '' : 's'}</button>
        <button id="imp_cancel" onClick={onClose}>Cancel</button>
      </div>
      <p className="muted" style={{ marginBottom: 0 }}>After this the rows are in your list like any other: use Calculate to see the results. In an account the new rows blink until you use Update my saved list.</p>
    </div>
  </>);
}
