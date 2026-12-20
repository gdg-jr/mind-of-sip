import { useState } from 'react';
import { alertList } from '../calc.js';

// The "Heads up" strip under the header: SIPs due soon, pauses ending, SIPs ending, and funds whose NAV stopped updating.
// Built from the last calculation. The ✕ hides the current set; it comes back only when the alerts change (the 'signature' differs).
export default function Alerts({ data }) {
  const [gone, setGone] = useState('');
  const list = data ? alertList(data) : [];
  const sig = list.map((a) => a.bold + a.rest).join('|');
  // nothing to say, or the user already hid exactly this set: keep the (empty, hidden) container so the page layout does not jump
  if (!list.length || sig === gone) return <div id="alerts" style={{ display: 'none' }}></div>;
  const shown = list.slice(0, 6);
  return (
    <div id="alerts" data-sig={sig}>
      <div className="card" style={{ borderLeft: '4px solid var(--series-4)', paddingTop: 8, paddingBottom: 8 }}>
        <div className="bar" style={{ justifyContent: 'space-between', alignItems: 'baseline', margin: 0 }}><strong>Heads up</strong>
          <button className="xbtn" onClick={() => setGone(sig)} title="Hide until something changes">✕</button></div>
        <ul style={{ margin: '4px 0 0', paddingLeft: 20 }}>{shown.map((a, i) => <li key={i}><b>{a.bold}</b>{a.rest}</li>)}</ul>
        {list.length > shown.length && <p className="muted" style={{ margin: '4px 0 0' }}>and {list.length - shown.length} more. The SIP Info tab shows every date.</p>}
      </div>
    </div>
  );
}
