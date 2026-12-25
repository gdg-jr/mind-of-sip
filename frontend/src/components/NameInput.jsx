import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { createPortal } from 'react-dom';

// A fund-name text box with the suggestions drop-down. After 3 or more characters it asks /api/funds (250 ms after the last key) and lists the
// matching fund names under the box; click one, or use ↑ ↓ and Enter, to fill the box. Escape / Tab / a click elsewhere / a resize close it.
// Port of sugAsk / sugShow / sugPick of the old classic page (retired in V69). An older request is cancelled when a newer key is typed, so a late answer never
// overwrites a newer one. The list is drawn into <body> (like the old classic page (retired in V69)'s single #sug) so a table or card never clips it.
// ref: .focus() and .hide() are available to the parent (hide is used after a row is added, because the box was cleared by code, not typing).
const NameInput = forwardRef(function NameInput({ id, value, onValue, placeholder }, ref) {
  const [box, setBox] = useState(null);          // {left, top, width, items: [name] | null, msg} while the list is showing
  const [idx, setIdx] = useState(-1);            // the highlighted item
  const inp = useRef(null), timer = useRef(null), ctl = useRef(null), seq = useRef(0);

  const hide = () => { setBox(null); setIdx(-1); clearTimeout(timer.current); if (ctl.current) ctl.current.abort(); seq.current++; };
  useImperativeHandle(ref, () => ({ focus: (o) => inp.current && inp.current.focus(o), hide }));
  useEffect(() => () => { clearTimeout(timer.current); if (ctl.current) ctl.current.abort(); }, []);   // leaving the page: stop any request

  // while the list is open: a click elsewhere or a resize closes it
  useEffect(() => {
    if (!box) return undefined;
    const away = (e) => { if (!e.target.closest('#sug') && e.target !== inp.current) hide(); };
    document.addEventListener('click', away); window.addEventListener('resize', hide);
    return () => { document.removeEventListener('click', away); window.removeEventListener('resize', hide); };
  }, [!!box]); // eslint-disable-line react-hooks/exhaustive-deps

  // put the list under the box: at least 340 px wide, kept inside the page
  const show = (extra) => {
    const el = inp.current, r = el.getBoundingClientRect(), cw = document.documentElement.clientWidth, w = Math.min(Math.max(r.width, 340), cw - 16);
    setBox({ width: w, left: Math.max(8, Math.min(r.left + scrollX, scrollX + cw - w - 8)), top: r.bottom + scrollY + 2, ...extra });
  };
  const pick = (name) => { onValue(name); hide(); inp.current.focus(); };

  const ask = (text) => {
    clearTimeout(timer.current); setIdx(-1);
    const q = text.trim();
    if (q.length < 3) { hide(); return; }
    const my = ++seq.current;
    timer.current = setTimeout(async () => {
      if (ctl.current) ctl.current.abort(); ctl.current = new AbortController();
      try {
        const r = await fetch('/api/funds?q=' + encodeURIComponent(q), { signal: ctl.current.signal });
        if (my !== seq.current || document.activeElement !== inp.current) return;   // typed on, or left the box
        if (!r.ok) { show({ items: [], msg: 'Suggestions are not available right now. You can still type the full name.' }); return; }
        const res = (await r.json()).results;
        show(res.length ? { items: res.map((s) => s.schemeName) } : { items: [], msg: 'No fund found for that. Try fewer words, for example “hdfc flexi”.' });
      } catch (e) { /* a newer keystroke cancelled this one */ }
    }, 250);
  };

  const onKeyDown = (e) => {
    if (!box) return;
    const items = box.items || [];
    if (!items.length) { if (e.key === 'Escape') hide(); return; }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setIdx((idx + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length); }
    else if (e.key === 'Enter' && idx >= 0) { e.preventDefault(); pick(items[idx]); }
    else if (e.key === 'Escape' || e.key === 'Tab') hide();
  };

  return (
    <>
      <input id={id} className="name" ref={inp} autoComplete="off" placeholder={placeholder} value={value}
        onChange={(e) => { onValue(e.target.value); ask(e.target.value); }} onKeyDown={onKeyDown} />
      {box && createPortal(
        <div id="sug" role="listbox" style={{ display: 'block', width: box.width, left: box.left, top: box.top }}>
          {box.items.map((n, i) => <div key={n + i} role="option" data-name={n} className={i === idx ? 'on' : undefined}
            onMouseDown={(e) => e.preventDefault()} onClick={() => pick(n)}>{n}</div>)}
          {box.msg && <div className="none">{box.msg}</div>}
        </div>, document.body)}
    </>
  );
});
export default NameInput;
