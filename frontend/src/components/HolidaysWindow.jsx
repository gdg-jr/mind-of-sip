import { useEffect, useState } from 'react';
import Modal from './Modal.jsx';
import { fmtDay } from '../format.js';

// MARKET HOLIDAYS window. The list comes from /api/holidays (app/holidays.json on the server); the Year drop-down asks for another year.
export default function HolidaysWindow({ onClose }) {
  const [year, setYear] = useState(null);      // null = the server picks the current year
  const [d, setD] = useState(null);            // the server's answer for that year
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const ctl = new AbortController();         // a slow answer for an old choice must never overwrite a newer one
    setD(null); setFailed(false);
    fetch('/api/holidays' + (year ? '?year=' + year : ''), { signal: ctl.signal })
      .then((r) => { if (!r.ok) throw new Error('bad answer'); return r.json(); })
      .then(setD)
      .catch((e) => { if (e.name !== 'AbortError') { console.error(e); setFailed(true); } });
    return () => ctl.abort();
  }, [year]);

  // the Year drop-down sits in the window title, as on the old classic page (retired in V69)
  let title = 'Market holidays';
  if (d) {
    const years = d.years.includes(d.year) ? d.years : [...d.years, d.year].sort();
    title = (
      <>Market holidays{' '}
        <label style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>Year{' '}
          <select id="hol_year" value={d.year} onChange={(e) => setYear(e.target.value)}>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
      </>
    );
  }

  let body;
  if (failed) body = <p className="neg">Could not load the holiday list.</p>;
  else if (!d) body = <p className="muted">Loading…</p>;
  else if (!d.published) {
    body = <p>The exchanges have not published the {d.year} holiday list yet, so only Saturdays and Sundays are treated as closed days for now. This list is filled in as soon as NSE releases its circular, normally in December.</p>;
  } else {
    body = (
      <>
        {/* V97: shown for any year whose "official" flag in holidays.json is false (now 2028), so next year only the file has to change */}
        {!d.official && (
          <p className="neg" style={{ margin: '6px 0' }}><b>Tentative.</b> NSE has not published its {d.year} list yet. Dates marked * are the least certain and can move by a day. This is replaced by the official list when it is out, normally in late December {d.year - 1}.</p>
        )}
        <p className="muted" style={{ margin: '6px 0' }}>
          {d.weekday_count} weekday closures{d.weekend_count ? ` and ${d.weekend_count} holidays that fall on a weekend` : ''}. Past dates are greyed. Saturdays and Sundays are always closed.
        </p>
        <div className="tw">
          <table className="res">
            <thead><tr><th>Date</th><th>Day</th><th style={{ textAlign: 'left' }}>Holiday</th></tr></thead>
            <tbody>{d.holidays.map((h) => (
              <tr key={h.date} className={h.date < d.today ? 'muted' : ''}>
                <td style={{ whiteSpace: 'nowrap' }}>{fmtDay(h.date)}</td>
                <td>{h.day}</td>
                <td style={{ textAlign: 'left' }}>{h.name}{h.weekend && <> <span className="muted">(falls on a weekend)</span></>}{h.date === d.today && <> <b>(today)</b></>}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <p className="muted" style={{ margin: '8px 0 0' }}>Source: {d.source || 'NSE'}. Equity segment, which is what mutual fund purchases follow. A SIP due on one of these days is bought on the next trading day.</p>
      </>
    );
  }

  return (
    <Modal id="holmodal" label="Market holidays" title={title} titleId="hol_title" maxWidth={640} maxHeight="86vh" onClose={onClose}>
      <div id="hol_body">{body}</div>
    </Modal>
  );
}
