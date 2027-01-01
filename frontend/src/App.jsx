import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import BrightnessControl from './components/BrightnessControl.jsx';
import ProjectionWindow from './components/ProjectionWindow.jsx';
import SitesWindow from './components/SitesWindow.jsx';
import HolidaysWindow from './components/HolidaysWindow.jsx';
import GuideWindow from './components/GuideWindow.jsx';
import AddForm from './components/AddForm.jsx';
import SipList from './components/SipList.jsx';
import Alerts from './components/Alerts.jsx';
import Results from './components/Results.jsx';
import TaxTab from './components/TaxTab.jsx';
import SipInfo from './components/SipInfo.jsx';
import ChartsTab from './components/ChartsTab.jsx';
import DateChangesWindow from './components/DateChangesWindow.jsx';
import FundFinder from './components/FundFinder.jsx';
import ImportPage from './components/ImportPage.jsx';
import AccountWindow from './components/AccountWindow.jsx';
import AdminWindow from './components/AdminWindow.jsx';
import useCalculation from './useCalculation.js';
import useServerList from './useServerList.js';
import SettingsMenu from './components/SettingsMenu.jsx';
import { SavedNotice, LogoutAsk, ImportAsk } from './components/SaveWindows.jsx';
import { download } from './format.js';
import * as store from './entries.js';
import { applyLevel, savedLevel, saveLevel } from './theme.js';

// The main page (since V64; before that a preview at /next). It was built slice by slice. So far: the header, the brightness control, the three windows (Projection,
// Market Holidays, Guide), the Add SIP / Add Lumpsum form, the SIP list with its Actions menu, Calculate / Refresh NAVs / Auto refresh,
// the Heads-up strip and the Results, Charts and SIP Info tabs, Find fund name with the suggestions, and the Excel upload. Page furniture: logo, Log out / Close app, disclaimer, ?fresh and the 401 redirect (the last two live in main.jsx).
// 'account' (V76): null on your own PC and on the shared-password site, where the list lives in this browser. In accounts mode it is
// {email, version, entries}: the signed-in person and the list loaded from the server, which is where the list is saved instead.
export default function App({ account = null, admin = false }) {
  const [level, setLevel] = useState(savedLevel);       // brightness 0..100, remembered in this browser
  const [open, setOpen] = useState(null);                // which window is open: 'proj' | 'hol' | 'guide' | 'recalc' | null
  const [config, setConfig] = useState({ version: '' });
  // the SIP list, kept in this browser (same key as the old classic page (retired in V69)); 'status' is the message line under the list; 'panel' is the row panel open
  // The list is always kept sorted (active SIPs first, then by fund name), like the old classic page (retired in V69): the server numbers the rows by their place
  // in the list it receives, so both pages must send the same order to get the same row numbers (#1, #2 ...).
  const [entries, setEntriesRaw] = useState(() => store.sorted(account ? account.entries : store.load()));
  const setEntries = (list) => setEntriesRaw(store.sorted(list));
  // after a reload the old classic page (retired in V69) says how many lines it brought back (unless it is about to bring the results back too); so does this one
  const hadResults = (() => { try { return localStorage.getItem('sip-calc') === '1'; } catch (e) { return false; } })();
  const [status, setStatus] = useState(() => (entries.length && !hadResults ? `Restored your ${entries.length} SIP line(s) saved ${account ? 'in your account' : 'in this browser'}. Click Calculate to see results.` : ''));
  const [panel, setPanel] = useState(null);                // {id, mode: 'edit'|'stop'|'pause'|'resume'|'redeem'|'switch'} or null
  // Where the list is kept: in this browser (no account) or on the server (accounts mode: useServerList sends every change after a short pause).
  useEffect(() => { if (!account) store.save(entries); }, [entries]); // eslint-disable-line react-hooks/exhaustive-deps
  // V83: the account's list is saved only when asked (Update my saved list button, or Yes at Log out). 'sl' tells what is not saved yet.
  const sl = useServerList(account, entries, setStatus);
  const saveState = sl.state === 'saving' ? 'saving' : sl.state === 'error' ? 'error' : 'saved';
  const [notice, setNotice] = useState(null);         // null | 'saved' (the pop-up after a save)
  const [logoutAsk, setLogoutAsk] = useState(false);   // the Log out question while there are unsaved changes
  const [logoutSaved, setLogoutSaved] = useState(false); // after Yes at Log out: the saved pop-up with Export + Log out
  const [importAsk, setImportAsk] = useState(null);    // an imported list waiting for Yes / No: the file differs from the saved list
  // V77: the name shown in the header ('Hi, <first name>'); changed from the Account window without a reload.
  const [profile, setProfile] = useState(() => (account ? { first_name: account.first_name || '', last_name: account.last_name || '', username: account.username || '' } : null));
  // Accounts mode, first time: the list this browser kept from before accounts existed is offered once, if the account's own list is still empty.
  // V83.1: the browser tab title. Signed in: "<first name>'s portfolio" (follows a name change at once); admin: "mindOfSIP admin";
  // everything else (sign-in screen, own PC, shared-password guest) keeps the page's own title "Mind of SIP" from index.html.
  useEffect(() => {
    const name = profile && (profile.first_name || profile.username);
    document.title = admin ? 'mindOfSIP admin' : account ? (name ? name + "'s portfolio" : 'My portfolio') : 'Mind of SIP';
  }, [admin, account, profile]);
  const [legacy, setLegacy] = useState(() => (account && !account.entries.length ? store.load() : []));

  // the newest list, for the calculation (a timer must never use an old one)
  const entriesRef = useRef(entries); entriesRef.current = entries;
  const calc = useCalculation(entriesRef, setStatus);
  // a change to the list refreshes the results if there are any (nothing left to calculate clears them): the old classic page (retired in V69)'s afterChange()
  const change = (list) => {
    list = store.sorted(list); setEntries(list); entriesRef.current = list;
    if (!calc.data) return;
    if (list.length) calc.calculate(true, list); else calc.clearResults();
  };
  // Edit date on one transaction (Results tab): the list changes, the results refresh. Returns an error text, or null when it worked.
  const txDate = (rec, date) => {
    const r = store.setTxDate(entriesRef.current, rec, date);
    if (r.error) return r.error;
    change(r.list); setStatus('Date changed. Updating the results…');
    return null;
  };
  // Remove all...: the list changes and the results and charts are cleared too
  const clear = (list) => { list = store.sorted(list); setEntries(list); entriesRef.current = list; calc.clearResults(); };
  // on load: if results were on screen before the reload, bring them back
  useEffect(() => { if (hadResults && entries.length) calc.calculate(true); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // ---- the Find fund name page: it takes over the whole page; the chosen fund is handed to whichever box asked for it ----
  const [finding, setFinding] = useState(false);
  const [importing, setImporting] = useState(false);   // V91: the Import transactions page (it takes over the page like Find fund name)
  const pickRef = useRef(null), focusRef = useRef(null), scrollRef = useRef(0);
  // onPick(name) puts the fund into the asking box; focusId is that box's id (focused again when you come back)
  const openFinder = (onPick, focusId) => { pickRef.current = onPick; focusRef.current = focusId; scrollRef.current = scrollY; setFinding(true); };
  const closeFinder = (name) => {
    setFinding(false);
    if (typeof name === 'string' && pickRef.current) pickRef.current(name);   // one-time fill of the box that asked
    setTimeout(() => {   // after the main page is visible again: back to where you were, and into the box
      window.scrollTo(0, scrollRef.current || 0);
      const box = typeof name === 'string' && document.getElementById(focusRef.current); if (box) box.focus({ preventScroll: true });
    }, 0);
  };

  // Import: send the chosen Excel file to /api/upload and load the rows it returns (replacing the list).
  // V83: the file is read first, then asked about. In an account whose saved list is not empty and not the same as the file, a pop-up asks 'are you sure';
  // elsewhere (or when the file equals what is on screen) the old 'Importing replaces ...' question stays. An import never saves: the lines blink until saved.
  const applyImport = (imported) => {
    clear(imported);   // new list, and the earlier results are cleared
    setStatus('Imported ' + imported.length + ' SIP line(s). The earlier list and results were cleared; click Calculate.' + (account ? ' Use Update my saved list to keep it in your account.' : ''));
  };
  // V91: Confirm on the Import transactions page. The reviewed rows are added to the list (or replace it). Nothing is saved by this itself: in an account
  // the new lines blink until Update my saved list; the earlier results are cleared, so click Calculate.
  const applyImported = (list, mode) => {
    const merged = mode === 'replace' ? list : [...entriesRef.current, ...list];
    clear(merged); setImporting(false);
    setStatus((mode === 'replace' ? 'Your list was replaced by ' : 'Added ') + list.length + ' row(s) from your statement. Click Calculate.' + (account ? ' Use Update my saved list to keep them in your account.' : ''));
    setTimeout(() => window.scrollTo(0, 0), 0);
  };
  const upload = async (ev) => {
    const input = ev.target, file = input.files[0];
    if (!file) return;
    const fd = new FormData(); fd.append('file', file);
    let imported;
    try {
      const r = await fetch('/api/upload', { method: 'POST', body: fd });
      if (!r.ok) throw new Error('server said ' + r.status);
      imported = await r.json();
    } catch (e) {
      setStatus('Could not read that file (' + e.message + '). Your list was not changed.');
      input.value = ''; return;
    }
    input.value = '';
    // the file is the same list the account already holds: keep the saved lines (same ids), so nothing blinks and nothing is asked
    if (account && sl.saved.length && store.signature(imported) === store.signature(sl.saved)) { applyImport(sl.saved); return; }
    if (account && sl.saved.length && store.signature(imported) !== store.signature(sl.saved)) { setImportAsk(imported); return; }
    if (entries.length && store.signature(imported) !== store.signature(entries)
        && !window.confirm('Importing replaces the ' + entries.length + ' SIP line(s) in your list with what is in the file. Continue?')) return;
    applyImport(imported);
  };

  // Export list to Excel: the list as typed, in the template's layout
  const exportList = async () => {
    if (!entries.length) { setStatus('Nothing to export yet.'); return; }
    const r = await fetch('/api/export', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(entries) });
    download(await r.blob(), 'my_sips.xlsx'); setStatus('Exported ' + entries.length + ' rows.');
  };

  // useLayoutEffect, not useEffect: the colours must be in place BEFORE the charts below read them in their own effects
  useLayoutEffect(() => { applyLevel(level); saveLevel(level); }, [level]);

  // version and mode from the server (the same call the old classic page (retired in V69) makes)
  useEffect(() => { fetch('/api/config').then((r) => r.json()).then(setConfig).catch(() => {}); }, []);

  // Log out (hosted copy): end the session, then go to the sign-in page. Close app (local copy): stop the local server and show a goodbye page.
  const [closed, setClosed] = useState(false);
  // Accounts mode: end the session, forget the flags about results on screen (so the next person here starts clean) and reload: the sign-in screen appears.
  const logout = async () => {
    if (account || config.accounts) {      // an account, or a shared-password guest on a site with accounts
      try { await fetch('/api/auth/logout', { method: 'POST' }); } catch (e) {}
      // a guest's list lives in this browser: drop it too, so the next person here starts clean
      (account ? ['sip-calc', 'sip-order'] : ['sip-entries', 'sip-calc', 'sip-order']).forEach((k) => { try { localStorage.removeItem(k); } catch (e) {} });
      location.reload(); return;
    }
    try { await fetch('/logout', { method: 'POST' }); } catch (e) {} location.href = '/login';
  };
  // V83: Log out asks first when the account has unsaved changes: Yes saves them (then the saved pop-up with Export + Log out), No logs out without saving.
  const requestLogout = () => { if (account && sl.changes > 0) setLogoutAsk(true); else logout(); };
  const logoutYes = async () => {
    const r = await sl.save();
    if (r === 'ok') { setLogoutAsk(false); setLogoutSaved(true); }
    else if (r === 'auth') logout();               // the session is gone anyway: nothing more to ask
  };
  // Import the browser's old list into the account. This one IS saved at once: the browser copy is removed right after, so waiting for the
  // Update button would risk losing the lines. If the save fails the browser copy is kept and the box stays.
  const importLegacy = async () => {
    const list = store.sorted(legacy);
    const r = await sl.save(list);
    if (r !== 'ok') return;
    setEntries(list); entriesRef.current = list; calc.clearResults();
    try { localStorage.removeItem(store.KEY); } catch (e) {}
    setLegacy([]); setStatus(`Imported ${list.length} SIP line(s) from this browser into your account and saved them.`);
  };
  const closeApp = async () => {
    if (!window.confirm('Close the app? Your list stays saved in this browser. Export it to Excel if you want a backup copy.')) return;
    try { await fetch('/api/shutdown', { method: 'POST', headers: { 'X-SIP-Action': 'close' } }); } catch (e) {}
    setClosed(true);
    window.close();   // works only if the browser allows it; the message covers the rest
  };

  // V83: the Update my saved list button: save, then the pop-up that points to Export list to Excel
  const updateDb = async () => { if ((await sl.save()) === 'ok') setNotice('saved'); };
  const close = () => setOpen(null);
  // 'Use my current SIPs' in Projection: the monthly total of running SIPs and what they are worth now, from the combined result
  const c = calc.data && calc.data.combined;
  const current = c && c.monthly_total ? { monthly: c.monthly_total, value: c.current_value } : null;
  const nextNote = calc.nextAt ? 'Next refresh around ' + calc.nextAt.toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', hour12: true }) + ' IST' : '';

  const greeting = saveState !== 'saving' && saveState !== 'error' && !sl.changes;   // nothing to report: the header greets

  // after Close app the page is replaced by a short goodbye (same words as the old classic page (retired in V69))
  if (closed) return (
    <div style={{ maxWidth: 520, margin: '15vh auto', font: '16px system-ui,sans-serif', textAlign: 'center' }}>
      <h2>SIP Calculator has closed</h2><p>The app stopped cleanly and the black window closes by itself. You can close this tab now.</p></div>);

  // the main page stays mounted (so half-filled panels keep their text) but is hidden while the Find fund name page is open
  return (
    <>
      <div id="mainpage" style={{ display: finding || importing ? 'none' : undefined }}>
      <div className="bar" style={{ justifyContent: 'space-between' }}>
        <h1 style={{ margin: 0 }}>SIP Calculator{' '}
          {/* the local copy has no login; the hosted copy does (and shows Log out instead) */}
          {!config.hosted && <><span id="noLogin" className="muted">(standalone, no login)</span>{' '}</>}
          <span id="verLabel" className="muted" style={{ fontSize: 11, fontWeight: 'normal' }} title="If this is not the newest number you were given, you are looking at an old copy">{config.version}</span>{' '}
        </h1>
        <div className="hdrright" style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <BrightnessControl level={level} onChange={setLevel} />
          {config.can_shutdown && <button id="closeBtn" onClick={closeApp}>Close app</button>}
          {/* V77: 'Hi, <first name>' takes the place of the old 'Saved' note; while saving, and when a save fails, the header still says so */}
          {/* V95: the greeting is big and bold; the working notes (Saving…, N unsaved) stay small so the two are not confused */}
          {account && <span id="saveState" className={greeting ? 'hello' : 'muted'} aria-live="polite" title="Your list is saved on the server">{saveState === 'saving' ? 'Saving…' : saveState === 'error' ? 'Not saved' : sl.changes ? sl.changes + ' unsaved' : 'Hi, ' + (profile.first_name || 'there')}</span>}
          {/* V85: signed-in users get ONE settings (gear) button; Account and Log out are inside it. Admin and guests keep their buttons as before. */}
          {account && <SettingsMenu title={'Settings (signed in as ' + account.email + ')'} items={[
            { id: 'accountBtn', label: 'Account', title: 'Your name, username and password', onClick: () => setOpen('account') },
            { id: 'logoutBtn', label: 'Log out', title: 'Sign out of this browser', onClick: requestLogout }]} />}
          {/* V78: after 'Login as admin' the Admin button (lock / delete accounts) sits beside Log out */}
          {admin && <><button id="adminBtn" onClick={() => setOpen('admin')}>Admin</button>{' '}</>}
          {config.hosted && !account && <button id="logoutBtn" onClick={requestLogout}>Log out</button>}
        </div>
      </div>

      {/* top card: the form on the left; on the right the logo with the Guide button under it (same layout as the old classic page (retired in V69)) */}
      <div className="card" style={{ display: 'flex', gap: 18, alignItems: 'center', flexWrap: 'wrap' }}>
        <div style={{ flex: '1 1 640px', minWidth: 0 }}>
          <h2 style={{ marginTop: 0 }}>1. Add SIPs</h2>
          <AddForm entries={entries} setEntries={setEntries} say={setStatus} openFinder={openFinder}>
            <button onClick={() => setOpen('hol')} title="Days the market is closed, year by year">Market Holidays</button>
            <button className="b-blue" onClick={() => setOpen('proj')} title="What could a SIP grow to? Or what SIP reaches a goal?">Projection</button>
            {/* V82: list of every fund house's official website, in its own window */}
            <button onClick={() => setOpen('sites')} title="Official websites of the fund houses">Official MF sites</button>
          </AddForm>
          <p className="muted">Or upload an Excel file (SIPs sheet, plus an optional Redemptions sheet; the template explains it):{' '}
            <input type="file" id="xl" accept=".xlsx" onChange={upload} />{' '}
            <a href="/api/template">Download template</a></p>
          {/* V91: read a statement (CSV, Excel, JSON, PDF) and let the program work out the SIPs */}
          <p className="muted" style={{ marginTop: 6 }}>Or import your transactions from a statement (CSV, Excel, JSON or PDF) and let the program work out the SIPs:{' '}
            <button id="impBtn" className="b-file" onClick={() => { window.scrollTo(0, 0); setImporting(true); }} title="Read a transaction statement and propose the rows for you to check">Import transactions</button></p>
        </div>
        <div className="brandcol" style={{ flex: '0 1 250px', width: 250, maxWidth: '100%', marginLeft: 'auto', display: 'flex', flexDirection: 'column', gap: 8 }}>
          <img className="brand" src="/static/logo.png" alt="Mind of SIP by gdg" style={{ width: '100%', height: 'auto', borderRadius: 14 }} />
          <button id="guideBtn" className="b-blue" onClick={() => setOpen('guide')} title="Step-by-step help, and what every button does" style={{ width: '100%' }}>Guide</button>
        </div>
      </div>

      {legacy.length > 0 && <div className="card" id="legacyBox" role="status">
        <b>This browser still has {legacy.length} SIP line(s) saved from before accounts.</b>
        <p style={{ margin: '6px 0 10px' }}>Import them into your account so they are kept on the server and you can open them on any device.</p>
        <div className="bar"><button id="legacyImport" onClick={importLegacy}>Import them into my account</button>
          <button id="legacyLater" onClick={() => setLegacy([])}>Not now</button></div></div>}

      <div className="card">
        {/* V83: the title, and at the very top right the button that saves the list into the account (accounts only; greyed out while nothing differs) */}
        <div className="bar" style={{ justifyContent: 'space-between', alignItems: 'center', marginTop: 0 }}>
          <h2 style={{ margin: 0 }}>2. SIPs to calculate</h2>
          {account && <button id="updateDb" disabled={!sl.changes || sl.state === 'saving'} onClick={updateDb}
            title={sl.changes ? 'Save these changes in your account (the database)' : 'Everything on screen is already saved in your account'}>{sl.state === 'saving' ? 'Saving…' : 'Update my saved list' + (sl.changes ? ' (' + sl.changes + ')' : '')}</button>}
        </div>
        <SipList unsaved={sl.changed} entries={entries} change={change} clear={clear} status={status} say={setStatus} panel={panel} setPanel={setPanel}
          hasResults={!!calc.data} next={nextNote} openFinder={openFinder} controls={<>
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
        {[['results', 'Results'], ['charts', 'Charts'], ['info', 'SIP Info'], ['tax', 'Tax']].map(([k, label]) =>
          <button key={k} id={'tab_' + k} role="tab" className={calc.tab === k ? 'primary' : ''} aria-selected={calc.tab === k} onClick={() => calc.setTab(k)}>{label}</button>)}
      </div>
      <div id="results" style={{ display: calc.data && calc.tab === 'results' ? '' : 'none' }}>
        {calc.data && <Results data={calc.data} view={calc.view} setView={calc.setView} perfOpen={calc.perfOpen} setPerfOpen={calc.setPerfOpen} order={calc.order} setOrder={calc.setOrder} onTxDate={txDate} onRecalc={() => setOpen('recalc')} />}</div>
      <div id="charts" style={{ display: calc.data && calc.tab === 'charts' ? '' : 'none' }}>
        {calc.data && <ChartsTab data={calc.data} level={level} active={calc.tab === 'charts'} />}</div>
      <div id="sipinfo" style={{ display: calc.data && calc.tab === 'info' ? '' : 'none' }}>
        {calc.data && <SipInfo data={calc.data} view={calc.view} setView={calc.setView} order={calc.order} />}</div>
      {/* V73: the Tax tab. It asks the server for its own numbers only while it is showing. */}
      <div id="taxtab" style={{ display: calc.data && calc.tab === 'tax' ? '' : 'none' }}>
        {calc.data && <TaxTab entries={entriesRef.current} data={calc.data} active={calc.tab === 'tax'} />}</div>

      {open === 'recalc' && <DateChangesWindow entries={entriesRef.current} onClose={close} />}
      {open === 'proj' && <ProjectionWindow onClose={close} current={current} level={level} />}
      {notice === 'saved' && <SavedNotice onClose={() => setNotice(null)} />}
      {logoutAsk && <LogoutAsk changes={sl.changes} busy={sl.state === 'saving'} onYes={logoutYes} onNo={logout} onCancel={() => setLogoutAsk(false)} />}
      {logoutSaved && <SavedNotice onClose={logout} onExport={exportList} onLogout={logout} />}
      {importAsk && <ImportAsk onYes={() => { const l = importAsk; setImportAsk(null); applyImport(l); }} onNo={() => setImportAsk(null)} />}
      {open === 'sites' && <SitesWindow onClose={close} />}
      {open === 'hol' && <HolidaysWindow onClose={close} />}
      {open === 'guide' && <GuideWindow onClose={close} />}
      {open === 'account' && account && <AccountWindow email={account.email} profile={profile} onProfile={setProfile} onClose={close} />}
      {open === 'admin' && admin && <AdminWindow onClose={close} />}

      {/* the disclaimer line, word for word as on the old classic page (retired in V69) */}
      <p id="disclaimer" className="neg" style={{ fontSize: 12, margin: '22px 4px 14px', lineHeight: 1.5, textAlign: 'center' }}>'Mind of SIP by gdg' is for information and tracking only and is not investment advice. Figures are estimates worked out from public NAV data (MFApi.in), without tax, exit load or stamp duty, and can differ from your fund statements. Past performance does not guarantee future returns.</p>
      </div>
      {importing && <ImportPage existing={entries} openFinder={openFinder} hidden={finding} onClose={() => { setImporting(false); setTimeout(() => window.scrollTo(0, 0), 0); }} onConfirm={applyImported} />}
      <FundFinder open={finding} onClose={closeFinder} />
    </>
  );
}
