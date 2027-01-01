import { useRef } from 'react';
import ViewSelects from './ViewSelects.jsx';
import { Head, ActiveBar, RowTable, TxTable, PerfView, Tw, HEAD, NumCells } from './Tables.jsx';
import { fundsIn, fullOrder, inOrder, viewRows } from '../calc.js';
import { ist, download } from '../format.js';

// "Last updated ... · latest NAV dated ... · Source: ..." line shown at the top of the Results and SIP Info cards
export const UpdatedLine = ({ data }) => <span className="muted">Last updated: <strong style={{ color: 'var(--text)' }}>{ist(data.as_of)}</strong>
  {data.latest_nav_date ? ` · latest NAV dated ${data.latest_nav_date}` : ''}
  {' '}· Source: <a href={data.source.url} target="_blank" rel="noopener" style={{ color: 'var(--series-1)' }}>MFApi.in</a>
  {data.source.amfi_funds ? <>{', newest days from '}<a href="https://www.amfiindia.com/net-asset-value/nav-history" target="_blank" rel="noopener" style={{ color: 'var(--series-1)' }}>AMFI</a></> : null}</span>;

// Every export follows the View that is selected (institution / fund) and the row order you arranged. The server builds the file from the
// results we already have, so what you download is exactly what is on screen.
export async function downloadExport(data, view, order, path, base, ext, extra) {
  const q = [...(extra || [])];
  if (view.inst !== 'all') q.push(view.fund ? 'fund=' + encodeURIComponent(view.fund) : 'institution=' + encodeURIComponent(view.inst));
  const scope = view.inst === 'all' ? '' : view.fund ? data.funds.find((f) => String(f.scheme_code) === view.fund).fund : view.inst;
  const tag = scope ? '_' + scope.replace(/[^A-Za-z0-9 _-]/g, '').trim().replace(/\s+/g, '_').slice(0, 60) : '';
  const r = await fetch(path + (q.length ? '?' + q.join('&') : ''), { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...data, sips: inOrder(data.sips, fullOrder(order, data)) }) });   // rows in the order you arranged
  if (!r.ok) { alert('Export failed: ' + (await r.text())); return; }
  download(await r.blob(), base + tag + (extra && extra.length ? '_with_transactions' : '') + '.' + ext);
}

// The Results tab for the chosen View: totals, By fund, Every SIP row, By institution (or the Performance block).
// onTxDate(record, newDate) changes the date of one transaction and returns an error text (or null) - it lives in App, which owns the list
export default function Results({ data, view, setView, perfOpen, setPerfOpen, order, setOrder, onTxDate, onRecalc }) {
  const dragRef = useRef(null);                    // id of the row being dragged
  const { inst, fund } = view;
  // 'full' is the order of ALL rows; the tables show only the rows of the chosen View, in this order
  const full = fullOrder(order, data);
  const exp = (kind, withTx) => downloadExport(data, view, order, kind === 'pdf' ? '/api/export-results-pdf' : '/api/export-results', 'sip_results',
    kind === 'pdf' ? 'pdf' : 'xlsx', kind === 'pdf' && withTx ? ['transactions=true'] : []);

  // what goes under the buttons depends on the View: all institutions, one institution (its funds, rows and transactions) or one fund
  let content;
  if (perfOpen) content = <PerfView data={data} view={view} />;
  else if (inst === 'all') {
    const c = data.combined;
    content = <>
      {c && <Head label="Combined" x={c} oneSwitch note="new money in vs cash out; switches between your funds are not counted" />}
      {c && <ActiveBar x={c} />}
      <h3>Every SIP row</h3><RowTable rows={data.sips} order={full} setOrder={setOrder} dragRef={dragRef} />
    </>;
  } else if (!fund) {
    const i = data.institutions.find((x) => x.institution === inst), fs = fundsIn(data, inst), rows = fs.flatMap((f) => f.rows);
    content = <>
      <Head label={inst} x={i} note={`${fs.length} fund(s) · ${rows.length} row(s) · switches count as money in/out here`} />
      <ActiveBar x={i} />
      <h3>Funds</h3>
      <Tw><table><thead><tr><th>Fund</th>{HEAD}</tr></thead><tbody>
        {fs.map((f) => <tr key={f.scheme_code}><td>{f.fund}<br /><span className="muted">{f.rows.length} row(s) · latest NAV {f.latest_nav}</span></td><NumCells s={f} /></tr>)}
      </tbody></table></Tw>
      <h3>Rows of this institution</h3><RowTable rows={data.sips.filter((s) => rows.includes(s.row))} order={full} setOrder={setOrder} dragRef={dragRef} />
      <h3>Transactions</h3>
      <TxTable key={'i' + inst} onDate={onTxDate} onRecalc={onRecalc} recs={fs.flatMap((f) => f.records.map((r) => ({ ...r, fund: f.fund }))).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : a.row - b.row))} />
    </>;
  } else {
    const f = data.funds.find((x) => String(x.scheme_code) === fund);
    content = <>
      <Head label={f.fund} x={f} />
      <ActiveBar x={f} />
      <p className="muted">{f.institution} · {f.rows.length} row(s) · Units {f.units} · latest NAV {f.latest_nav} ({f.latest_nav_date}). Switches count as money in/out here.</p>
      <h3>Rows of this fund</h3><RowTable rows={data.sips.filter((s) => f.rows.includes(s.row))} order={full} setOrder={setOrder} dragRef={dragRef} />
      <h3>Transactions</h3><TxTable key={'f' + fund} onDate={onTxDate} onRecalc={onRecalc} recs={f.records.map((r) => ({ ...r, fund: f.fund }))} />
    </>;
  }

  return (
    <div className="card">
      <div className="bar" style={{ justifyContent: 'space-between', alignItems: 'baseline', marginTop: 0 }}><h2 style={{ margin: 0 }}>Results</h2><UpdatedLine data={data} /></div>
      <div className="bar"><ViewSelects data={data} view={view} setView={setView} />
        <span style={{ flex: 1 }}></span>
        <button className="b-blue" onClick={() => setPerfOpen(!perfOpen)}>{perfOpen ? '← Back to results' : 'Performance'}</button>
        <button onClick={() => exp('xlsx')}>Export to Excel</button>
        <button onClick={() => exp('pdf')}>Export PDF (summary)</button>
        <button onClick={() => exp('pdf', true)}>Export PDF (with transactions)</button></div>
      {content}
    </div>
  );
}
