import { useEffect, useRef, useState } from 'react';

// V95: how long the opened control waits after the last use before it goes back to the small size
const IDLE_MS = 3000;

// The brightness control in the header. 'level' is 0 (Bright) to 100 (Dark); the parent applies and saves it.
// V95: it rests as a small button (a symbol and a tiny bar showing the present level) so the header stays calm. Selecting it opens the full
// Bright / slider / Dark control, which folds itself up again: after Bright or Dark is pressed, on a click elsewhere, on Esc, or when it is not used for 3 seconds.
export default function BrightnessControl({ level, onChange }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null), slider = useRef(null), small = useRef(null), timer = useRef(0);
  const giveBack = useRef(false);   // the keyboard focus was inside when it folded: hand it to the small button, so Tab carries on from the same place

  const hold = () => clearTimeout(timer.current);                 // finger or mouse button down on the slider: never fold in the middle of a drag
  const close = () => { hold(); giveBack.current = !!box.current && box.current.contains(document.activeElement); setOpen(false); };
  const wait = () => { hold(); timer.current = setTimeout(close, IDLE_MS); };

  useEffect(() => {
    if (!open) { if (giveBack.current) { giveBack.current = false; small.current.focus(); } return; }
    slider.current.focus(); wait();
    const outside = (e) => { if (!box.current.contains(e.target)) { close(); giveBack.current = false; } };   // the click decides where the focus goes
    document.addEventListener('pointerdown', outside);
    // a drag may end outside the control, so the release is listened for on the whole page
    document.addEventListener('pointerup', wait); document.addEventListener('pointercancel', wait);
    return () => { hold(); document.removeEventListener('pointerdown', outside); document.removeEventListener('pointerup', wait); document.removeEventListener('pointercancel', wait); };
  }, [open]);

  if (!open) return (
    <button id="th_open" ref={small} className="brsmall" aria-expanded="false" aria-label="Brightness" title="Brightness: select to change" onClick={() => setOpen(true)}>
      <span aria-hidden="true">{level < 50 ? '☀' : '☾'}</span>
      <span className="brbar" aria-hidden="true"><span style={{ width: level + '%' }} /></span>
    </button>
  );
  return (
    <span className="seg" role="group" aria-label="Brightness" ref={box} onPointerDown={hold} onKeyDown={(e) => { if (e.key === 'Escape') close(); else wait(); }}
      onBlur={(e) => { if (e.relatedTarget && !box.current.contains(e.relatedTarget)) { close(); giveBack.current = false; } }}>
      <button id="th_light" aria-pressed={level === 0} onClick={() => { onChange(0); close(); }}>☀ Bright</button>
      <input id="th_level" ref={slider} type="range" min="0" max="100" step="1" value={level} title="Brightness: Bright to Dark, any shade of grey in between"
        aria-label="Brightness" onChange={(e) => onChange(+e.target.value)} />
      <button id="th_dark" aria-pressed={level === 100} onClick={() => { onChange(100); close(); }}>☾ Dark</button>
    </span>
  );
}
