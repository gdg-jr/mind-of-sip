import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import BrightnessControl from './components/BrightnessControl.jsx';
import ProjectionWindow from './components/ProjectionWindow.jsx';
import HolidaysWindow from './components/HolidaysWindow.jsx';
import GuideWindow from './components/GuideWindow.jsx';
import AddForm from './components/AddForm.jsx';
import SipList from './components/SipList.jsx';
import Alerts from './components/Alerts.jsx';
import Results from './components/Results.jsx';
import SipInfo from './components/SipInfo.jsx';
import ChartsTab from './components/ChartsTab.jsx';
import useCalculation from './useCalculation.js';
import { download } from './format.js';
import * as store from './entries.js';
import { applyLevel, savedLevel, saveLevel } from './theme.js';

// The React version of the page, built slice by slice. So far: the header, the brightness control, the three windows (Projection,
// Market Holidays, Guide), the Add SIP / Add Lumpsum form, the SIP list with its Actions menu, Calculate / Refresh NAVs / Auto refresh,
// the Heads-up strip and the Results, Charts and SIP Info tabs. Find fund name and the Excel upload are still on the classic page at '/'.
export default function App() {
  const [level, setLevel] = useState(savedLevel);       // brightness 0..100, remembered in this browser
  const [open, setOpen] = useState(null);                // which window is open: 'proj' | 'hol' | 'guide' | null
  const [config, setConfig] = useState({ version: '' });
  // the SIP list, kept in this browser (same key as the classic page); 'status' is the message line under the list; 'panel' is the row panel open
  // The list is always kept sorted (active SIPs first, then by fund name), like the classic page: the server numbers the rows by their place
  // in the list it receives, so both pages must send the same order to get the same row numbers (#1, #2 ...).
  const [entries, setEntriesRaw] = useState(() => store.sorted(store.load()));
  const setEntries = (list) => setEntriesRaw(store.sorted(list));
  // after a reload the classic page says how many lines it brought back (unless it is about to bring the results back too); so does this one
  const hadResults = (() => { try { return localStorage.getItem('sip-calc') === '1'; } catch (e) { return false; } })();
  const [status, setStatus] = useState(() => (entries.length && !hadResults ? `Restored your ${entries.length} SIP line(s) saved in this browser. Click Calculate to see results.` : ''));
  const [panel, setPanel] = useState(null);                // {id, mode: 'edit'|'stop'|'pause'|'resume'|'redeem'|'switch'} or null
  useEffect(() => { store.save(entries); }, [entries]);

  // the newest list, for the calculation (a timer must never use an old one)
  const entriesRef = useRef(entries); entriesRef.current = entries;
  const calc = useCalculation(entriesRef, setStatus);
  // a change to the list refreshes the results if there are any (nothing left to calculate clears them): the classic page's afterChange()
  const change = (list) => {
    list = store.sorted(list); setEntries(list); entriesRef.current = list;
    if (!calc.data) return;
    if (list.length) calc.calculate(true, list); else calc.clearResults();
  };
  // Remove all...: the list changes and the results and charts are cleared too
  const clear = (list) => { list = store.sorted(list); setEntries(list); entriesRef.current = list; calc.clearResults(); };
  // on load: if results were on screen before the reload, bring them back
  useEffect(() => { if (hadResults && entries.length) calc.calculate(true); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Export list to Excel: the list as typed, in the template's layout
  const exportList = async () => {
    if (!entries.length) { setStatus('Nothing to export yet.'); return; }
    const r = await fetch('/api/export', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(entries) });
    download(await r.blob(), 'my_sips.xlsx'); setStatus('Exported ' + entries.length + ' rows.');
  };

  // useLayoutEffect, not useEffect: the colours must be in place BEFORE the charts below read them in their own effects
  useLayoutEffect(() => { applyLevel(level); saveLevel(level); }, [level]);

  // version and mode from the server (the same call the classic page makes)
  useEffect(() => { fetch('/api/config').then((r) => r.json()).then(setConfig).catch(() => {}); }, []);

  const close = () => setOpen(null);
  // 'Use my current SIPs' in Projection: the monthly total of running SIPs and what they are worth now, from the combined result
  const c = calc.data && calc.data.combined;
  const current = c && c.monthly_total ? { monthly: c.monthly_total, value: c.current_value } : null;
  const nextNote = calc.nextAt ? 'Next refresh around ' + calc.nextAt.toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', hour12: true }) + ' IST' : '';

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
        <p className="muted">Still on the classic page: Find fund name and the Excel upload. A list made here shows there too (same browser).</p>
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>2. SIPs to calculate</h2>
        <SipList entries={entries} change={change} clear={clear} status={status} say={setStatus} panel={panel} setPanel={setPanel}
          hasResults={!!calc.data} next={nextNote} controls={<>
            <button className="primary" onClick={() => calc.calculate()}>Calculate</button>
            <button onClick={() => calc.calculate(true)} title="Fetch the latest NAVs again and update every number">Refresh NAVs</button>
            <label style={{ display: 'inline-flex', gap: 6, alignItems: 'center', margin: '0 6px' }}>Auto refresh
              <select id="auto" value={calc.auto} onChange={(e) => calc.setAuto(e.target.value)}><option value="0">Off</option><option value="1">Every 1 min</option>
                <option value="5">Every 5 min</option><option value="10">Every 10 min</option><option value="30">Every 30 min</option></select></label>
            <button onClick={exportList}>Export list to Excel</button></>} />
      </div>

      {/* the Heads-up strip, the tab buttons and the three tab areas (all three stay in the page; only the chosen one shows) */}
      <Alerts data={calc.data} />
      <div id="tabs" className="tabs" style={{ display: calc.data ? '' : 'none' }} role="tablist">
        {[['results', 'Results'], ['charts', 'Charts'], ['info', 'SIP Info']].map(([k, label]) =>
          <button key={k} id={'tab_' + k} role="tab" className={calc.tab === k ? 'primary' : ''} aria-selected={calc.tab === k} onClick={() => calc.setTab(k)}>{label}</button>)}
      </div>
      <div id="results" style={{ display: calc.data && calc.tab === 'results' ? '' : 'none' }}>
        {calc.data && <Results data={calc.data} view={calc.view} setView={calc.setView} perfOpen={calc.perfOpen} setPerfOpen={calc.setPerfOpen} order={calc.order} setOrder={calc.setOrder} />}</div>
      <div id="charts" style={{ display: calc.data && calc.tab === 'charts' ? '' : 'none' }}>
        {calc.data && <ChartsTab data={calc.data} level={level} active={calc.tab === 'charts'} />}</div>
      <div id="sipinfo" style={{ display: calc.data && calc.tab === 'info' ? '' : 'none' }}>
        {calc.data && <SipInfo data={calc.data} view={calc.view} setView={calc.setView} order={calc.order} />}</div>

      {open === 'proj' && <ProjectionWindow onClose={close} current={current} level={level} />}
      {open === 'hol' && <HolidaysWindow onClose={close} />}
      {open === 'guide' && <GuideWindow onClose={close} />}
    </>
  );
}
