// The Bright / slider / Dark control in the header. 'level' is 0 (Bright) to 100 (Dark); the parent applies and saves it.
export default function BrightnessControl({ level, onChange }) {
  return (
    <span className="seg" role="group" aria-label="Brightness">
      <button id="th_light" aria-pressed={level === 0} onClick={() => onChange(0)}>☀ Bright</button>
      <input id="th_level" type="range" min="0" max="100" step="1" value={level} title="Brightness: Bright to Dark, any shade of grey in between"
        aria-label="Brightness" onChange={(e) => onChange(+e.target.value)} />
      <button id="th_dark" aria-pressed={level === 100} onClick={() => onChange(100)}>☾ Dark</button>
    </span>
  );
}
