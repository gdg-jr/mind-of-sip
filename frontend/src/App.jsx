import { useEffect, useState } from 'react';
import BrightnessControl from './components/BrightnessControl.jsx';
import ProjectionWindow from './components/ProjectionWindow.jsx';
import HolidaysWindow from './components/HolidaysWindow.jsx';
import GuideWindow from './components/GuideWindow.jsx';
import { applyLevel, savedLevel, saveLevel } from './theme.js';

// The React version of the page, built slice by slice. This first slice has the header, the brightness control and the three windows
// (Projection, Market Holidays, Guide). The SIP list, results and charts are still on the classic page at '/'.
export default function App() {
  const [level, setLevel] = useState(savedLevel);       // brightness 0..100, remembered in this browser
  const [open, setOpen] = useState(null);                // which window is open: 'proj' | 'hol' | 'guide' | null
  const [config, setConfig] = useState({ version: '' });

  useEffect(() => { applyLevel(level); saveLevel(level); }, [level]);

  // version and mode from the server (the same call the classic page makes)
  useEffect(() => { fetch('/api/config').then((r) => r.json()).then(setConfig).catch(() => {}); }, []);

  const close = () => setOpen(null);
  // 'Use my current SIPs' in Projection needs the calculation results (monthly total and current value). They live in the list and
  // results slices that are not ported yet, so for now there are none and that button stays hidden.
  const current = null;

  return (
    <>
      <div className="bar" style={{ justifyContent: 'space-between' }}>
        <h1 style={{ margin: 0 }}>SIP Calculator{' '}
          <span id="verLabel" className="muted" style={{ fontSize: 11, fontWeight: 'normal' }} title="If this is not the newest number you were given, you are looking at an old copy">{config.version}</span>{' '}
          <span id="previewTag" className="tag preview">React preview</span>
        </h1>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <BrightnessControl level={level} onChange={setLevel} />
          <a id="classicLink" href="/">← Classic page</a>
        </div>
      </div>

      <div className="card">
        <p style={{ marginTop: 0 }}>This is the first slice of the React version. The windows below are the finished ones; the SIP list, Results and Charts are still on the classic page.</p>
        <div className="bar">
          <button className="b-blue" onClick={() => setOpen('proj')} title="What could a SIP grow to? Or what SIP reaches a goal?">Projection</button>
          <button onClick={() => setOpen('hol')} title="Days the market is closed, year by year">Market Holidays</button>
          <button className="b-blue" onClick={() => setOpen('guide')} title="Step-by-step help, and what every button does">Guide</button>
        </div>
      </div>

      {open === 'proj' && <ProjectionWindow onClose={close} current={current} level={level} />}
      {open === 'hol' && <HolidaysWindow onClose={close} />}
      {open === 'guide' && <GuideWindow onClose={close} />}
    </>
  );
}
