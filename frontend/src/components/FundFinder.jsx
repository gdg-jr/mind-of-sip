import { useEffect, useRef, useState } from 'react';

// The FIND FUND NAME page: browse the whole fund list by words and institution, 20 per page, and pick one to fill a fund-name box.
// Port of openFinder / fdGo / fdInstFill of the old classic page (retired in V69). It takes over the whole page while 'open' (the main page stays mounted but hidden,
// so a half-filled Edit or Switch panel is still there when you come back). Its own choices (words, institution, page) are kept between visits.
// onClose(name): name is given when a fund was chosen with Select, and undefined for "Return to main page".
export default function FundFinder({ open, onClose }) {
  const [q, setQ] = useState('');                   // words in the name
  const [inst, setInst] = useState('');             // chosen institution ('' = all)
  const [instq, setInstq] = useState('');           // words that shorten the institution list
  const [direct, setDirect] = useState(true);       // Direct plans, Growth option only
  const [regular, setRegular] = useState(false);     // Regular plans, Growth option only (both ticked = both kinds; none ticked = every plan)
  const [page, setPage] = useState(1);
  const [d, setD] = useState(null);                 // the server's answer for this page
  const [msg, setMsg] = useState('Loading…');       // the line above the list (count, or a problem)
  const seq = useRef(0), timer = useRef(null);
  // 'now' always holds the newest inst/q/direct. The debounced search (300 ms timer) would otherwise run with the values
  // from the render in which the key was pressed, and undo a tick or drop-down change made during that wait.
  const now = useRef({}); now.current = { inst, q, direct, regular };

  // Ask /api/fundlist for one page. 'seq' makes sure only the newest request may draw (a slow old answer is dropped).
  const go = async (p, over = {}) => {
    const cur = now.current, my = ++seq.current, i2 = over.inst !== undefined ? over.inst : cur.inst, q2 = over.q !== undefined ? over.q : cur.q, dir2 = over.direct !== undefined ? over.direct : cur.direct, reg2 = over.regular !== undefined ? over.regular : cur.regular;
    setPage(p); setMsg('Loading…');
    try {
      const r = await fetch('/api/fundlist?' + new URLSearchParams({ q: q2.trim(), institution: i2, direct: dir2, regular: reg2, page: p }));
      if (my !== seq.current) return;
      if (!r.ok) { setMsg('The fund list could not be loaded right now. Please try again in a moment.'); setD(null); return; }
      const j = await r.json();
      setPage(j.page); setD(j);
      // the institution choices change with the words typed (the counts differ); a choice that no longer exists goes back to 'All'
      if (!j.institutions.some((x) => x.name === i2)) setInst('');
      setMsg(j.total ? `${j.total.toLocaleString('en-IN')} fund${j.total === 1 ? '' : 's'} · page ${j.page} of ${j.pages.toLocaleString('en-IN')}` + (dir2 || reg2 ? ` · out of ${j.all_total.toLocaleString('en-IN')} in the source (untick the boxes to see every plan)` : '')
        : 'No funds match. Try fewer words, another institution, or untick the plan boxes.');
    } catch (e) { if (my === seq.current) setMsg('The fund list could not be loaded: ' + e.message); }
  };
  // every time the page is opened: load the page you were on
  useEffect(() => { if (open) { window.scrollTo(0, 0); go(page || 1); } }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => clearTimeout(timer.current), []);

  // typing in the search box waits 300 ms after the last key, so not every key press calls the server
  const typed = (v) => { setQ(v); clearTimeout(timer.current); timer.current = setTimeout(() => go(1, { q: v }), 300); };

  // the institution drop-down, shortened by what is typed above it (the chosen one always stays)
  const all = d ? d.institutions : [], qq = instq.trim().toLowerCase();
  const shown = all.filter((i) => !qq || i.name.toLowerCase().includes(qq) || i.name === inst);
  const instValue = shown.some((i) => i.name === inst) ? inst : '';

  const pager = () => {
    if (!d || d.pages <= 1) return null;
    const b = (label, p, dis, title) => <button disabled={dis} onClick={() => go(p)} title={title}>{label}</button>;
    return <>
      {b('« First', 1, d.page === 1, 'First page')}{b('‹ Prev', d.page - 1, d.page === 1, 'Previous page')}
      <label style={{ margin: '0 6px', display: 'inline-flex', gap: 6, alignItems: 'center' }}>Page{' '}
        <input id="fd_goto" type="number" min="1" max={d.pages} defaultValue={d.page} key={d.page} style={{ width: 70, margin: 0, display: 'inline' }}
          onKeyDown={(e) => { if (e.key === 'Enter') go(Math.min(d.pages, Math.max(1, +e.target.value || 1))); }} /> of {d.pages.toLocaleString('en-IN')}</label>
      {b('Next ›', d.page + 1, d.page === d.pages, 'Next page')}{b('Last »', d.pages, d.page === d.pages, 'Last page')}
    </>;
  };

  return (
    <div id="finder" style={{ display: open ? 'block' : 'none' }}>
      <div className="bar" style={{ justifyContent: 'space-between', marginTop: 0 }}>
        <h1 style={{ margin: 0 }}>Find fund name</h1>
        <button className="primary" onClick={() => onClose()}>← Return to main page</button></div>
      <p className="muted" style={{ margin: '4px 0 10px' }}>Every fund in the source (MFApi.in), 20 per page. Pick one with <b>Select</b> and it is filled into the Fund name box on the main page.
        The institution is worked out from how each fund name starts.</p>
      <div className="card">
        <div className="row">
          <label>Institution<input id="fd_instq" placeholder="Type to shorten the list" autoComplete="off" style={{ marginBottom: 4 }} value={instq} onChange={(e) => setInstq(e.target.value)} />
            <select id="fd_inst" value={instValue} onChange={(e) => { setInst(e.target.value); go(1, { inst: e.target.value }); }}>
              <option value="">All institutions</option>
              {shown.map((i) => <option key={i.name} value={i.name}>{i.name} ({i.count})</option>)}</select>
            <span className="muted" id="fd_instn" style={{ fontSize: 11 }}>{/* V71: this note is about narrowing the list, so it goes away once an institution has been picked */}{qq && !instValue ? `${shown.length} of ${all.length} institutions match` : ''}</span></label>
          <label style={{ flex: '1 1 220px' }}>Search words in the name<input id="fd_q" placeholder="e.g. flexi cap" style={{ width: '100%', boxSizing: 'border-box' }} value={q} onChange={(e) => typed(e.target.value)} /></label>
          <label style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 8 }}>
            <input id="fd_direct" type="checkbox" checked={direct} onChange={(e) => { setDirect(e.target.checked); go(1, { direct: e.target.checked }); }} style={{ display: 'inline', margin: 0 }} /> Direct plans, Growth option only</label>
          <label style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 8 }}>
            <input id="fd_regular" type="checkbox" checked={regular} onChange={(e) => { setRegular(e.target.checked); go(1, { regular: e.target.checked }); }} style={{ display: 'inline', margin: 0 }} /> Regular plans, Growth option only</label>
        </div>
        <p className="muted" id="fd_count" style={{ margin: '8px 0' }}>{msg}</p>
        <div id="fd_list">{d && d.items.map((f) => (
          <div className="fd-item" key={f.schemeCode}><div><div className="fd-name">{f.schemeName}</div><div className="muted">{f.institution} · code {f.schemeCode}</div></div>
            <button className="b-green" onClick={() => onClose(f.schemeName)}>Select</button></div>))}</div>
        <div className="bar" id="fd_pager" style={{ justifyContent: 'center', marginTop: 12 }}>{pager()}</div>
      </div>
    </div>
  );
}
