import { useEffect, useState } from 'react';
import Modal from './Modal.jsx';
import { inr, sgn, cls } from '../format.js';

// The "Recalc" window of the Transactions table: what your date changes did to the numbers.
// It calculates the list twice, right now with the same NAVs: once as it is (with your moved instalments) and once with the moves taken
// off, then shows each moved instalment before / after and the totals of the funds they belong to. Only moved SIP instalments can be
// compared this way: the date of a Lumpsum, a redemption or a switch is part of the line itself, so there is no "without" version of it.

const post = async (list) => {
  const r = await fetch('/api/calculate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(list) });
  if (!r.ok) throw new Error('server said ' + r.status);
  return r.json();
};
// a transaction is found again in the other run by its line and the day the schedule gave (the key the move is stored under)
const keyOf = (r) => r.entry_id + '|' + (r.scheduled || r.date);

// One "Without changes / With changes / Difference" table for a fund (or the whole list)
function Totals({ before, now }) {
  const num = (v, f) => (v === null || v === undefined ? '–' : f(v));
  const money = (a, b) => [inr(a), inr(b), a === b ? '–' : sgn(b - a)];
  const rows = [
    ['Invested', ...money(before.invested, now.invested)],
    ['Units', before.units, now.units, before.units === now.units ? '–' : (now.units - before.units > 0 ? '+' : '−') + Math.abs(now.units - before.units).toFixed(4)],
    ['Current value', ...money(before.current_value, now.current_value)],
    ['Gain / loss', sgn(before.gain), sgn(now.gain), before.gain === now.gain ? '–' : sgn(now.gain - before.gain), cls(now.gain - before.gain)],
    ['XIRR', num(before.xirr_pct, (v) => v + '%'), num(now.xirr_pct, (v) => v + '%'),
      before.xirr_pct === null || now.xirr_pct === null || before.xirr_pct === now.xirr_pct ? '–'
        : (now.xirr_pct > before.xirr_pct ? '+' : '−') + Math.abs(now.xirr_pct - before.xirr_pct).toFixed(2) + ' pts', cls(now.xirr_pct - before.xirr_pct)],
  ];
  return <div className="tw"><table><thead><tr><th style={{ textAlign: 'left' }}></th><th>Without your changes</th><th>With your changes</th><th>Difference</th></tr></thead><tbody>
    {rows.map(([label, a, b, d, c]) => <tr key={label}><td style={{ textAlign: 'left' }}>{label}</td><td>{a}</td><td>{b}</td><td className={c || ''}>{d}</td></tr>)}
  </tbody></table></div>;
}

export default function DateChangesWindow({ entries, onClose }) {
  const [state, setState] = useState({ busy: true });
  // how many instalments have a changed date (the compare needs at least one)
  const nMoved = entries.reduce((n, e) => n + Object.keys(e.moves || {}).length, 0);

  useEffect(() => {
    if (!nMoved) { setState({ none: true }); return; }
    let alive = true;
    // 'without' = the same list with every moves note removed
    const without = entries.map((e) => { const c = { ...e }; delete c.moves; return c; });
    Promise.all([post(entries), post(without)])
      .then(([now, base]) => alive && setState({ now, base }))
      .catch((e) => alive && setState({ error: e.message }));
    return () => { alive = false; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps  (runs once when the window opens: a fresh calculation each time)

  let body;
  if (state.busy) body = <p className="muted" id="rc_busy">Recalculating with and without your date changes…</p>;
  else if (state.error) body = <p className="neg" id="rc_err">Could not recalculate: {state.error}.</p>;
  else if (state.none) body = <p id="rc_none">No instalment dates have been changed yet. Use <strong>Edit date</strong> on a SIP instalment in the table, then press Recalc to see what it changed.</p>;
  else {
    const { now, base } = state;
    const funds = now.funds.filter((f) => f.records.some((r) => r.moved));
    const before = new Map(base.funds.flatMap((f) => f.records.map((r) => [keyOf(r), r])));
    body = <>
      <p className="muted">Recalculated just now, with and without your date changes, using the same NAVs. Each moved instalment keeps its rupee amount; the NAV, and so the units, are those of its new day.</p>
      {funds.map((f) => {
        const bf = base.funds.find((x) => x.scheme_code === f.scheme_code);
        return <div key={f.scheme_code}>
          <h3>{f.fund}</h3>
          <div className="tw"><table><thead><tr><th>Scheduled day</th><th>Bought on</th><th>Amount</th><th>NAV before → after</th><th>Units before → after</th></tr></thead><tbody>
            {f.records.filter((r) => r.moved).map((r) => {
              const b = before.get(keyOf(r));
              return <tr key={keyOf(r)}><td>{r.scheduled}</td>
                <td>{b && b.date !== r.date ? <>{b.date} → <strong>{r.date}</strong></> : r.date}</td>
                <td>{inr(r.amount)}</td><td>{b ? b.nav : '–'} → <strong>{r.nav}</strong></td><td>{b ? b.units : '–'} → <strong>{r.units}</strong></td></tr>;
            })}
          </tbody></table></div>
          {bf && <><p className="muted" style={{ marginBottom: 2 }}>Totals of this fund</p><Totals before={bf} now={f} /></>}
        </div>;
      })}
      {funds.length > 1 && base.combined && now.combined && <><h3>All your funds together</h3><Totals before={base.combined} now={now.combined} /></>}
      {!funds.length && <p>Your date changes did not match any current transaction, so there is nothing to compare.</p>}
    </>;
  }
  return <Modal id="recalcmodal" label="Effect of your date changes" title="What your date changes did" titleId="rc_title" maxWidth={920} maxHeight="88vh" onClose={onClose}>{body}</Modal>;
}
