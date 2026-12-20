import { inr, sgn, cls } from '../format.js';
import { stat, typeLabel, PERF_COLS, inOrder } from '../calc.js';

// Small table pieces shared by the Results tab. Wide tables scroll sideways inside their own box (.tw), never the whole page.
export const Tw = ({ children }) => <div className="tw">{children}</div>;
export const HEAD = <><th>Invested</th><th>Redeemed</th><th>Current value</th><th>Gain / loss</th><th>XIRR</th></>;

// The five money cells of a row: Invested, Redeemed, Current value, Gain / loss, XIRR. 's' is a result row, fund, institution or the combined total.
export function NumCells({ s }) {
  return <>
    <td>{inr(s.invested)}</td><td>{s.redeemed ? inr(s.redeemed) : '–'}</td><td>{inr(s.current_value)}</td>
    <td className={cls(s.gain)}>{sgn(s.gain)}</td><td>{s.xirr_pct === null ? '–' : s.xirr_pct + '%'}</td>
  </>;
}

// A big one-row summary table (Combined / institution / fund)
export function Head({ label, x, note }) {
  return <Tw><table className="big"><thead><tr><th></th>{HEAD}</tr></thead><tbody>
    <tr><td>{label}{note && <><br /><span className="muted">{note}</span></>}</td><NumCells s={x} /></tr></tbody></table></Tw>;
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
            <td>{s.matched_fund}<br /><span className="muted">{s.institution} · {s.installments} installments{s.end_date ? ' · ends ' + s.end_date : ''}</span><Moves s={s} /></td>
            <td style={{ textAlign: 'right' }}>{stat(s)}</td>
            <td className={s.active_sip ? 'live' : 'muted'}>{s.active_sip ? '● Yes' : 'No'}</td><NumCells s={s} /></>}
        </tr>))}
    </tbody></table></Tw>
  </>;
}

// A table of transactions (buys, redemptions, switches)
export function TxTable({ recs }) {
  return <Tw><table><thead><tr><th>Date</th><th>#</th><th>Fund</th><th>Type</th><th>From / to fund</th><th>NAV date used</th><th>Amount</th><th>NAV</th><th>Units</th></tr></thead><tbody>
    {recs.map((r, i) => <tr key={i}>
      <td>{r.date}{r.scheduled && <> <span className="muted" title="Due on a weekend or holiday, so it happened on the next working day">(due {r.scheduled})</span></>}</td>
      <td>{r.row}</td><td style={{ textAlign: 'left' }}>{r.fund}</td><td>{r.lump && r.type === 'buy' ? 'Lumpsum' : (typeLabel[r.type] || r.type)}</td>
      <td style={{ textAlign: 'left' }}>{r.peer_fund ? r.peer_fund + ' (#' + r.peer_row + ')' : ''}</td>
      <td>{r.nav_date}</td><td>{inr(r.amount)}</td><td>{r.nav}</td><td>{r.units}</td></tr>)}
  </tbody></table></Tw>;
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
