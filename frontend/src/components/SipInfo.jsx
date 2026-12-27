import ViewSelects from './ViewSelects.jsx';
import InstLink from './InstLink.jsx';
import { UpdatedLine, downloadExport } from './Results.jsx';
import { Tw } from './Tables.jsx';
import { inr, fmtDay } from '../format.js';
import { fullOrder, inOrder, viewRows } from '../calc.js';

// The SIP Info tab: first / last / next SIP date and instalment counts per row. It follows the same View as the Results tab.
export default function SipInfo({ data, view, setView, order }) {
  const dash = <span className="muted">-</span>;
  // rows in the order arranged on the Results tab (the exports and this tab follow it)
  let list = inOrder(data.sips, fullOrder(order, data));
  // when a View is chosen, only the rows of that institution / fund are listed; null means all rows
  const keep = viewRows(data, view);
  if (keep) list = list.filter((r) => keep.includes(r.row));
  // the export buttons send the same results to the server, which builds the Info workbook / PDF for the chosen View
  const exp = (kind) => downloadExport(data, view, order, kind === 'pdf' ? '/api/export-info-pdf' : '/api/export-info', 'sip_info', kind === 'pdf' ? 'pdf' : 'xlsx', []);
  return (
    <div className="card"><div className="bar" style={{ justifyContent: 'space-between', alignItems: 'baseline', marginTop: 0 }}><h2 style={{ margin: 0 }}>SIP Info</h2><UpdatedLine data={data} /></div>
      <div className="bar"><ViewSelects data={data} view={view} setView={setView} pre="i_" /><span style={{ flex: 1 }}></span>
        <button onClick={() => exp('xlsx')}>Export to Excel</button><button onClick={() => exp('pdf')}>Export PDF</button></div>
      <p className="muted" style={{ margin: '6px 0' }}>First and Last SIP dates are the first and the latest instalment made (a stopped or paused SIP keeps its last date). Next SIP date is shown for running SIPs only. A one-time or switch-in row shows “-”.
        Total SIPs is the number of installments made so far (“of N” when the SIP has a fixed end date). * = the due date fell on a weekend or a market holiday, so it moves to the next trading day (see Market Holidays on the main page).</p>
      <Tw><table className="res"><thead><tr><th>#</th><th>Fund</th><th>Institution</th><th>Status</th><th style={{ textAlign: 'right' }}>SIP amount</th><th>First SIP date</th><th>Last SIP date</th><th>Next SIP date</th><th style={{ textAlign: 'right' }}>Total SIPs</th></tr></thead><tbody>
        {list.map((r) => {
          if (r.error) return <tr key={r.id}><td>{r.row}</td><td>{r.fund_input}</td><td>–</td><td>Error</td><td>{dash}</td><td>{dash}</td><td>{dash}</td><td>{dash}</td><td>{dash}</td></tr>;
          // the next date has a * when the due date moved (weekend or holiday), with a hover note saying why
          const nxt = r.next_sip_date ? (r.next_sip_due && r.next_sip_due !== r.next_sip_date
            ? <span title={`Due ${fmtDay(r.next_sip_due)}${r.next_sip_why ? ' (' + r.next_sip_why + ')' : ''}, so the next trading day.`}>{fmtDay(r.next_sip_date)}*</span> : fmtDay(r.next_sip_date)) : dash;
          const tot = r.total_sips == null ? dash : <>{r.total_sips}{r.planned_sips != null && <> <span className="muted">of {r.planned_sips}</span></>}</>;
          return <tr key={r.id}><td>{r.row}</td><td>{r.matched_fund}</td><td><InstLink name={r.institution} /></td><td>{r.status === 'Active' ? <span className="live">Active</span> : r.status}</td>
            <td>{r.sip_amount == null ? dash : inr(r.sip_amount)}</td><td>{r.first_sip_date ? fmtDay(r.first_sip_date) : dash}</td><td>{r.last_sip_date ? fmtDay(r.last_sip_date) : dash}</td><td>{nxt}</td><td>{tot}</td></tr>;
        })}
      </tbody></table></Tw>
    </div>
  );
}
