import { useEffect, useState } from 'react';
import Modal from './Modal.jsx';

// V82: OFFICIAL MF SITES window (button beside Projection in the Add SIPs grid). It lists every fund house in app/amc_sites.json (the same file that
// gives the small 'official site' links since V80) with its address and an Open button; the box on top narrows the list as you type.
// Links open in a new tab with noopener, so the SIP page itself stays as it is.
export default function SitesWindow({ onClose }) {
  const [rows, setRows] = useState(null);
  const [failed, setFailed] = useState(false);
  const [q, setQ] = useState('');
  useEffect(() => {
    const ctl = new AbortController();
    fetch('/api/amc-sites', { signal: ctl.signal })
      .then((r) => { if (!r.ok) throw new Error('bad answer'); return r.json(); })
      .then((j) => setRows(j.list || []))
      .catch((e) => { if (e.name !== 'AbortError') { console.error(e); setFailed(true); } });
    return () => ctl.abort();
  }, []);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = (rows || []).filter((r) => words.every((w) => (r.name + ' ' + r.url).toLowerCase().includes(w)));
  return (
    <Modal id="sitesmodal" label="Official MF sites" title="Official MF sites" maxWidth={640} maxHeight="90vh" onClose={onClose}>
      <p className="muted" style={{ marginTop: 6 }}>Websites of the fund houses (asset management companies). Each opens in a new tab.</p>
      <input id="sites_q" type="search" placeholder="Type to narrow the list…" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: '100%', boxSizing: 'border-box' }} autoFocus />
      {failed && <p role="alert">Could not load the list. Please try again.</p>}
      {!rows && !failed && <p className="muted">Loading…</p>}
      {rows && <p className="muted" id="sites_count">{shown.length} of {rows.length} fund houses</p>}
      <div id="sites_list">
        {shown.map((r) => (
          <div className="site-row" key={r.name}>
            <span><b>{r.name}</b><br /><span className="site-url">{r.url.replace(/^https:\/\//, '')}</span></span>
            <a href={r.url} target="_blank" rel="noopener noreferrer" className="site-open" title={`Open ${r.name} website in a new tab`}>Open ↗</a>
          </div>
        ))}
        {rows && shown.length === 0 && <p className="muted">No fund house matches.</p>}
      </div>
    </Modal>
  );
}
