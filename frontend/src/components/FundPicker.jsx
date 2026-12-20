import { useEffect, useRef, useState } from 'react';

// The Fund drop-down of the View. The real <select> stays (hidden by the shared CSS) because it holds the value; what you see and click is the
// styled list under it, so funds with a running SIP can be shown in blinking green and stay that way on hover (a native list cannot do that).
// options = [{value, label, live}]; 'live' options get the green dot and class.
export default function FundPicker({ id, options, value, onChange }) {
  const [open, setOpen] = useState(false);
  const [cur, setCur] = useState(-1);          // the item highlighted with the arrow keys
  const box = useRef(null);
  const sel = Math.max(0, options.findIndex((o) => o.value === value));

  // a click anywhere else closes the list
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener('click', away, true);
    return () => document.removeEventListener('click', away, true);
  }, [open]);
  useEffect(() => { if (open && box.current) { const c = box.current.querySelector('.sel'); if (c && c.scrollIntoView) c.scrollIntoView({ block: 'nearest' }); } }, [open]);

  const pick = (k) => { setOpen(false); if (options[k].value !== value) onChange(options[k].value); };
  const onKey = (e) => {
    if (e.key === 'Escape') { setOpen(false); return; }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (!open) { setOpen(true); return; }
      setCur(Math.max(0, Math.min(options.length - 1, (cur < 0 ? sel : cur) + (e.key === 'ArrowDown' ? 1 : -1))));
    }
    if (e.key === 'Enter' && open && cur >= 0) { e.preventDefault(); pick(cur); }
  };
  const label = (o) => (o.live ? '● ' : '') + o.text;

  return (
    <>
      <select id={id} data-act="1" value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((o) => <option key={o.value} value={o.value} className={o.live ? 'act' : undefined} data-act={o.live ? '1' : undefined}>{label(o)}</option>)}
      </select>
      <span className={'fp' + (open ? ' open' : '')} ref={box}>
        <button type="button" className="fp-btn" aria-haspopup="listbox" onClick={() => { setCur(-1); setOpen(!open); }} onKeyDown={onKey}>
          <span className="fp-txt"><span className={options[sel] && options[sel].live ? 'live' : ''}>{options[sel] ? label(options[sel]) : ''}</span></span><span aria-hidden="true">▾</span>
        </button>
        <div className="fp-list" role="listbox">
          {options.map((o, k) => <div key={o.value} className={'fp-item' + (o.live ? ' live' : '') + (k === sel ? ' sel' : '') + (k === cur ? ' cur' : '')}
            role="option" aria-selected={k === sel} onClick={() => pick(k)}>{label(o)}</div>)}
        </div>
      </span>
    </>
  );
}
