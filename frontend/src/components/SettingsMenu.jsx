import { useEffect, useRef, useState } from 'react';
import GearIcon from './GearIcon.jsx';

// V85: one settings button (the gear) that opens a small menu with the Account and Log out buttons, in place of the two separate header buttons.
// 'items' = [{id, label, title, onClick}]. The menu closes on a click elsewhere, on Escape, and after an item is chosen.
export default function SettingsMenu({ items, title }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const onDown = (ev) => { if (box.current && !box.current.contains(ev.target)) setOpen(false); };
    const onKey = (ev) => { if (ev.key === 'Escape') setOpen(false); };
    document.addEventListener('click', onDown); document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('click', onDown); document.removeEventListener('keydown', onKey); };
  }, [open]);
  return (
    <span ref={box} style={{ position: 'relative', display: 'inline-block' }}>
      <button id="settingsBtn" onClick={() => setOpen(!open)} aria-haspopup="menu" aria-expanded={open} aria-label="Settings" title={title || 'Settings'}><GearIcon /></button>
      {open && <div id="setmenu" role="menu" className="popmenu">
        {items.map((it) => <button key={it.id} id={it.id} role="menuitem" title={it.title} onClick={() => { setOpen(false); it.onClick(); }}>{it.label}</button>)}
      </div>}
    </span>
  );
}
