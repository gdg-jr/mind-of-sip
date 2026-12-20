import { useEffect, useState } from 'react';
import BrightnessControl from './components/BrightnessControl.jsx';
import ProjectionWindow from './components/ProjectionWindow.jsx';
import HolidaysWindow from './components/HolidaysWindow.jsx';
import GuideWindow from './components/GuideWindow.jsx';
import AddForm from './components/AddForm.jsx';
import SipList from './components/SipList.jsx';
import * as store from './entries.js';
import { applyLevel, savedLevel, saveLevel } from './theme.js';

// The React version of the page, built slice by slice. So far: the header, the brightness control, the three windows (Projection,
// Market Holidays, Guide), the Add SIP / Add Lumpsum form and the SIP list with its Actions menu. Calculate, Results, Charts, SIP Info,
// Find fund name and the Excel upload / export are still on the classic page at '/'.
export default function App() {
  const [level, setLevel] = useState(savedLevel);       // brightness 0..100, remembered in this browser
  const [open, setOpen] = useState(null);                // which window is open: 'proj' | 'hol' | 'guide' | null
  const [config, setConfig] = useState({ version: '' });
  // the SIP list, kept in this browser (same key as the classic page); 'status' is the message line under the list; 'panel' is the row panel open
  const [entries, setEntries] = useState(store.load);
  // after a reload the classic page says how many lines it brought back; so does this one
  const [status, setStatus] = useState(() => (entries.length ? `Restored your ${entries.length} SIP line(s) saved in this browser. Click Calculate to see results.` : ''));
  const [panel, setPanel] = useState(null);                // {id, mode: 'edit'|'stop'|'pause'|'resume'|'redeem'|'switch'} or null
  useEffect(() => { store.save(entries); }, [entries]);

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
        <h2 style={{ marginTop: 0 }}>1. Add SIPs</h2>
        <AddForm entries={entries} setEntries={setEntries} say={setStatus}>
          <button onClick={() => setOpen('hol')} title="Days the market is closed, year by year">Market Holidays</button>
          <button className="b-blue" onClick={() => setOpen('proj')} title="What could a SIP grow to? Or what SIP reaches a goal?">Projection</button>
          <button className="b-blue" onClick={() => setOpen('guide')} title="Step-by-step help, and what every button does">Guide</button>
        </AddForm>
        <p className="muted">Still on the classic page: Find fund name, the Excel upload, Calculate, Results and Charts. A list made here shows there too (same browser).</p>
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>2. SIPs to calculate</h2>
        <SipList entries={entries} setEntries={setEntries} status={status} say={setStatus} panel={panel} setPanel={setPanel} />
      </div>

      {open === 'proj' && <ProjectionWindow onClose={close} current={current} level={level} />}
      {open === 'hol' && <HolidaysWindow onClose={close} />}
      {open === 'guide' && <GuideWindow onClose={close} />}
    </>
  );
}
