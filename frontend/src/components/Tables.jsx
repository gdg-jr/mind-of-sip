import { useState } from 'react';
import InstLink from './InstLink.jsx';
import { inr, sgn, cls } from '../format.js';
import { todayStr } from '../entries.js';
import { stat, typeLabel, PERF_COLS, inOrder } from '../calc.js';

// Small table pieces shared by the Results tab. Wide tables scroll sideways inside their own box (.tw), never the whole page.
export const Tw = ({ children }) => <div className="tw">{children}</div>;
// V89: the money columns were Invested | Redeemed | Current value | Gain | XIRR. "Redeemed" (everything taken out) is split into three, the same
// words as the By-institution table of the Charts tab: Withdrawn (cash out), Switch in and Switch out (money moved between your own funds).
export const HEAD = <><th>Invested</th><th>Withdrawn</th><th>Switch in</th><th>Switch out</th><th>Current value</th><th>Gain / loss</th><th>XIRR</th></>;
// V93: the Combined line (all institutions) has ONE "Switch" column. Over the whole portfolio every switch out of one fund is the switch into another,
// so the two amounts are the same. For one institution, one fund or one row they are NOT the same (money can leave this fund for another fund house),
// so those tables keep both columns (HEAD above).
const HEAD_ONE_SWITCH = <><th>Invested</th><th>Withdrawn</th><th>Switch</th><th>Current value</th><th>Gain / loss</th><th>XIRR</th></>;

// Cash withdrawn. A combined / institution result carries it as cash_redeemed; a fund or a SIP row only has "redeemed", which is cash PLUS
// money switched out, so the switch-out part is taken off.
export const withdrawn = (s) => (s.cash_redeemed !== undefined ? s.cash_redeemed : (s.redeemed || 0) - (s.switched_out || 0));
const money = (v) => (v ? inr(v) : '–');
// V93: the single Switch amount. If the two sides ever differ by a rupee or more (for example the receiving fund had no NAV yet on the switch date, so
// nothing was bought), both are shown rather than hiding the difference. Paise differences come from rounding and are ignored.
const oneSwitchCell = (s) => (Math.abs((s.switched_in || 0) - (s.switched_out || 0)) < 1 ? money(s.switched_out)
  : <>{inr(s.switched_in || 0)} in<br />{inr(s.switched_out || 0)} out</>);

// The seven money cells of a row: Invested, Withdrawn, Switch in, Switch out, Current value, Gain / loss, XIRR. 's' is a result row, fund, institution or the combined total.
// oneSwitch (V93) = the Combined line: one Switch cell instead of two; use it together with HEAD_ONE_SWITCH.
export function NumCells({ s, oneSwitch }) {
  return <>
    <td>{inr(s.invested)}</td><td>{money(withdrawn(s))}</td>{oneSwitch ? <td>{oneSwitchCell(s)}</td> : <><td>{money(s.switched_in)}</td><td>{money(s.switched_out)}</td></>}<td>{inr(s.current_value)}</td>
    <td className={cls(s.gain)}>{sgn(s.gain)}</td><td>{s.xirr_pct === null ? '–' : s.xirr_pct + '%'}</td>
  </>;
}

// A big one-row summary table (Combined / institution / fund). Only the Combined one passes oneSwitch.
export function Head({ label, x, note, oneSwitch }) {
  return <Tw><table className="big"><thead><tr><th></th>{oneSwitch ? HEAD_ONE_SWITCH : HEAD}</tr></thead><tbody>
    <tr><td>{label}{note && <><br /><span className="muted">{note}</span></>}</td><NumCells s={x} oneSwitch={oneSwitch} /></tr></tbody></table></Tw>;
}

// "Active SIPs: N   ₹X goes out every month"
export const ActiveBar = ({ x }) => <Tw><table className="big"><tbody><tr><td><strong>Active SIPs: {x.active_sips}</strong></td>
  <td style={{ textAlign: 'right' }}><strong>{inr(x.monthly_total)}</strong> <span className="muted">goes out every month</span></td></tr></tbody></table></Tw>;

// which fund each redemption / switch of a row went to or came from
function Moves({ s }) {
  const m = s.records.filter((r) => r.type !== 'buy');
  const label = { redeem: '↗ Redeemed', switch_out: '↗ Switched out', switch_in: '↘ Switched in' };
  if (!m.length) return null;
  return <div className="muted" style={{ marginTop: 3, lineHeight: 1.5 }}>{m.map((r, i) => <span key={i}>{i > 0 && <br />}
    {label[r.type]} {inr(r.amount)} on {r.date}{r.peer_fund && <> {r.type === 'switch_in' ? 'from' : 'to'} <b>{r.peer_fund}</b> (#{r.peer_row})</>}</span>)}</div>;
}

// The "Every SIP row" table. Rows can be moved with ▲ ▼ (works on a touch screen) or dragged; the exports follow this order.
// 'order' = ids in the order wanted (all rows); 'setOrder' saves a new one.
export function RowTable({ rows, order, setOrder, dragRef }) {
  const shown = inOrder(rows, order), ids = shown.map((r) => r.id);
  // moving a row next to a visible neighbour changes the full order: take the row out, put it before / after that neighbour
  const move = (id, dir) => {
    const i = ids.indexOf(id), nb = ids[i + dir]; if (i < 0 || !nb) return;
    const o = order.filter((x) => x !== id); o.splice(o.indexOf(nb) + (dir > 0 ? 1 : 0), 0, id); setOrder(o);
  };
  // dropping a dragged row on another puts it in that row's place
  const drop = (target) => {
    const id = dragRef.current; dragRef.current = null;
    if (!id || id === target) return;
    const o = order.filter((x) => x !== id); o.splice(o.indexOf(target), 0, id); setOrder(o);
  };
  return <>
    <p className="muted" style={{ margin: '4px 0' }}>Use ▲ ▼ (or drag a row) to put it where you want it; the exports follow this order.</p>
    <Tw><table className="rows res"><thead><tr><th>#</th><th>Fund</th><th>Type / status</th><th>Active SIP</th>{HEAD}</tr></thead><tbody>
      {shown.map((s) => (
        <tr key={s.id} data-id={s.id} draggable="true" style={{ cursor: 'grab' }}
          onDragStart={() => { dragRef.current = s.id; }}
          onDragOver={(e) => { e.preventDefault(); e.currentTarget.style.outline = '2px solid var(--series-1)'; }}
          onDragLeave={(e) => { e.currentTarget.style.outline = ''; }}
          onDrop={(e) => { e.currentTarget.style.outline = ''; drop(s.id); }}>
          <td><div className="ctl">{s.row}<br />
            <button className="mv" onClick={() => move(s.id, -1)} title="Move up" aria-label="Move up">▲</button>
            <button className="mv" onClick={() => move(s.id, 1)} title="Move down" aria-label="Move down">▼</button></div></td>
          {s.error ? <><td>{s.fund_input}</td><td colSpan={8} className="neg">{s.error}</td></> : <>
            <td>{s.matched_fund}<br /><span className="muted"><InstLink name={s.institution} /> · {s.installments} installments{s.end_date ? ' · ends ' + s.end_date : ''}</span><Moves s={s} /></td>
            <td style={{ textAlign: 'right' }}>{stat(s)}</td>
            <td className={s.active_sip ? 'live' : 'muted'}>{s.active_sip ? '● Yes' : 'No'}</td><NumCells s={s} /></>}
        </tr>))}
    </tbody></table></Tw>
  </>;
}

// ---- The Transactions table: buys, redemptions and switches, 15 / 30 / 50 rows per page, with an Edit date button on every row ----
const PAGE_SIZES = [15, 30, 50];
const SIZE_KEY = 'sip-txsize';                      // the rows-per-page choice is remembered in this browser
const savedSize = () => { try { const n = +localStorage.getItem(SIZE_KEY); return PAGE_SIZES.includes(n) ? n : 15; } catch (e) { return 15; } };
// the same transaction, found again after the results are recalculated, tells which row is being edited
const recKey = (r) => [r.entry_id, r.type, r.date, r.scheduled || '', r.units].join('|');
const TX_NOTE = {
  buy: 'Only this one instalment is bought on the new day. Your SIP line itself does not change.',
  lump: 'This is the date of the lumpsum investment.',
  topup: 'This is the date of the top-up (a one-time extra investment into this SIP). The monthly instalments do not change.',
  switch: 'A switch has two sides: the redemption and the switch-in both move to the new date.',
  redeem: 'This is the date of the redemption.',
};

// 'Recalc' sits at the right end of the bar, above the Edit date column: it opens the window that shows what the date changes did
const RecalcButton = ({ onClick }) => <button id="txrecalc" className="b-blue" style={{ marginLeft: 'auto' }} onClick={onClick}
  title="Recalculate with and without your date changes and show the difference">Recalc</button>;

// Rows per page + Previous / Next, shown above and below the table (only when there is more than the smallest page)
function PageBar({ n, size, setSize, page, setPage, pages, id, onRecalc }) {
  const from = n ? (page - 1) * size + 1 : 0, to = Math.min(n, page * size);
  return <div className="bar" style={{ margin: '4px 0', gap: 8 }} id={id}>
    <span className="muted">Rows per page</span>
    <select id={id + '_size'} value={size} onChange={(e) => { const v = +e.target.value; setSize(v); setPage(1); try { localStorage.setItem(SIZE_KEY, String(v)); } catch (x) {} }}>
      {PAGE_SIZES.map((v) => <option key={v} value={v}>{v}</option>)}
    </select>
    <span className="muted" id={id + '_info'}>Showing {from}–{to} of {n}</span>
    <button id={id + '_prev'} disabled={page <= 1} onClick={() => setPage(page - 1)}>‹ Previous</button>
    <span className="muted">Page {page} of {pages}</span>
    <button id={id + '_next'} disabled={page >= pages} onClick={() => setPage(page + 1)}>Next ›</button>
    {onRecalc && <RecalcButton onClick={onRecalc} />}
  </div>;
}

// 'onDate(rec, newDate)' changes the date and returns an error text, or null when it worked
export function TxTable({ recs, onDate, onRecalc }) {
  const [size, setSize] = useState(savedSize), [page, setPage] = useState(1), [editing, setEditing] = useState(null), [val, setVal] = useState(''), [err, setErr] = useState('');
  const pages = Math.max(1, Math.ceil(recs.length / size)), cur = Math.min(page, pages);   // stay on a page that exists after the list shrinks
  const shown = recs.slice((cur - 1) * size, cur * size);
  const bar = recs.length > PAGE_SIZES[0];
  const open = (r) => { setEditing(recKey(r)); setVal(r.date); setErr(''); };
  const save = (r) => { const e = onDate(r, val); if (e) setErr(e); else setEditing(null); };
  const kind = (r) => (r.type === 'buy' && r.topup ? 'topup' : r.type === 'buy' && !r.lump ? 'buy' : r.type === 'buy' ? 'lump' : r.type === 'redeem' ? 'redeem' : 'switch');
  return <>
    {bar ? <PageBar id="txbar" n={recs.length} size={size} setSize={setSize} page={cur} setPage={setPage} pages={pages} onRecalc={onRecalc} />
      : onRecalc && <div className="bar" style={{ margin: '4px 0' }}><RecalcButton onClick={onRecalc} /></div>}   {/* short list: just the Recalc button, on the right */}
    <Tw><table id="txtable"><thead><tr><th>Date</th><th>#</th><th>Fund</th><th>Type</th><th>From / to fund</th><th>NAV date used</th><th>Amount</th><th>NAV</th><th>Units</th><th></th></tr></thead><tbody>
      {shown.flatMap((r) => {
        const k = recKey(r), isEd = editing === k;
        const row = <tr key={k + (r.row || '')}>
          <td>{r.date}{r.scheduled && (r.moved
            ? <> <span className="muted" title="You changed this instalment's date. Edit date puts it back.">(moved from {r.scheduled})</span></>
            : <> <span className="muted" title="Due on a weekend or holiday, so it happened on the next working day">(due {r.scheduled})</span></>)}</td>
          <td>{r.row}</td><td style={{ textAlign: 'left' }}>{r.fund}</td><td>{r.topup && r.type === 'buy' ? 'Top-up' : r.lump && r.type === 'buy' ? 'Lumpsum' : (typeLabel[r.type] || r.type)}</td>
          <td style={{ textAlign: 'left' }}>{r.peer_fund ? r.peer_fund + ' (#' + r.peer_row + ')' : ''}</td>
          <td>{r.nav_date}</td><td>{inr(r.amount)}</td><td>{r.nav}</td><td>{r.units}</td>
          <td><button className="txedit" onClick={() => (isEd ? setEditing(null) : open(r))} title="Change the date of this transaction">Edit date</button></td></tr>;
        if (!isEd) return [row];
        return [row, <tr key={k + 'ed'} className="panel"><td colSpan={10}>
          <div className="row">
            <label>New date<input id="tx_date" type="date" max={todayStr()} value={val} onChange={(e) => setVal(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') save(r); if (e.key === 'Escape') setEditing(null); }} /></label>
            <button className="b-blue" id="tx_save" onClick={() => save(r)}>Save date</button>
            {r.moved && <button id="tx_reset" onClick={() => { const e = onDate(r, r.scheduled); if (e) setErr(e); else setEditing(null); }}
              title="Buy on the day the schedule gives">Back to scheduled date ({r.scheduled})</button>}
            <button id="tx_cancel" onClick={() => setEditing(null)}>Cancel</button>
          </div>
          <p className="muted" style={{ margin: '6px 0 0' }}>{TX_NOTE[kind(r)]}{err && <> <span className="neg" id="tx_err">{err}</span></>}</p>
        </td></tr>];
      })}
    </tbody></table></Tw>
    {bar && pages > 1 && <PageBar id="txbar2" n={recs.length} size={size} setSize={setSize} page={cur} setPage={setPage} pages={pages} />}
  </>;
}

// One Performance cell: gain and % for a period (1 day ... 1 year); 'nav' also shows the fund's own NAV move
function PerfCell({ p, nav }) {
  if (!p) return <td className="muted" style={{ textAlign: 'right' }}>–</td>;
  const g = p.gain, c = Math.abs(g) < 0.5 ? '' : (g > 0 ? 'pos' : 'neg');
  return <td style={{ textAlign: 'right' }} title={'From ' + p.start_date}><span className={c}><strong>{sgn(g)}</strong>
    {p.pct === null ? '' : ' (' + (p.pct >= 0 ? '+' : '−') + Math.abs(p.pct).toFixed(2) + '%)'}</span>
    {nav && p.nav_pct !== null && <><br /><span className="muted">NAV {p.nav_pct >= 0 ? '+' : '−'}{Math.abs(p.nav_pct).toFixed(2)}%</span></>}</td>;
}

// The Performance block for the chosen View
export function PerfView({ data, view }) {
  const { inst, fund } = view;
  const row = (key, name, sub, perf, nav) => <tr key={key}><td>{name}{sub && <><br /><span className="muted">{sub}</span></>}</td>
    {PERF_COLS.map(([k]) => <PerfCell key={k} p={perf && perf[k]} nav={nav} />)}</tr>;
  const instRow = inst === 'all' ? null : data.institutions.find((i) => i.institution === inst);
  const funds = inst === 'all' ? data.funds : data.funds.filter((f) => f.institution === inst).filter((f) => !fund || String(f.scheme_code) === fund);
  const top = inst === 'all' ? (data.performance ? row('top', <strong>All funds combined</strong>, '', data.performance, false) : null)
    : (!fund && funds.length > 1 && instRow ? row('top', <strong>All funds of {inst}</strong>, '', instRow.performance, false) : null);
  return <>
    <h3 style={{ marginTop: 6 }}>Performance</h3>
    <p className="muted" style={{ margin: '4px 0' }}>How much the value of what you hold has gone up or down over each period, counted back from the latest NAV ({data.latest_nav_date || '–'}). Money you added or took out in the period is not counted as a gain or loss.
      NAVs are published once a day, so “last 24 hours” is the latest NAV against the one before it.</p>
    <Tw><table className="res"><thead><tr><th>Fund</th>{PERF_COLS.map(([, l]) => <th key={l} style={{ textAlign: 'right' }}>{l}</th>)}</tr></thead><tbody>
      {top}{funds.map((f) => row(f.scheme_code, f.fund, `${f.institution} · ${f.rows.length} row(s)`, f.performance, true))}
    </tbody></table></Tw>
  </>;
}
