// Entry point of the React page: apply the saved brightness before the first paint (no flash of the wrong colours), then draw the page.
import React, { useCallback, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';
import App from './App.jsx';
import AuthScreen from './components/AuthScreen.jsx';
import { applyLevel, savedLevel } from './theme.js';

applyLevel(savedLevel());

// Just signed in (the old shared-password login page sends you here with ?fresh): start with an empty list, exactly like the old classic page (retired in V69).
// This must run BEFORE <App/> reads the saved list, so it sits here and not inside the component.
if (new URLSearchParams(location.search).has('fresh')) {
  try { ['sip-entries', 'sip-order', 'sip-calc'].forEach((k) => localStorage.removeItem(k)); } catch (e) {}
  history.replaceState(null, '', location.pathname);   // so a later refresh does not clear the list again
}

// A session that has run out answers 401 to any call. Shared-password site: back to its sign-in page (same as the old classic page (retired in V69)).
// Accounts mode (V76): reload, which shows the sign-in screen. The sign-in calls themselves (/api/auth/...) answer 401 for a wrong password, so they are left alone.
let accountsMode = false;
const realFetch = window.fetch;
window.fetch = async (...a) => {
  const r = await realFetch(...a);
  if (r.status === 401 && !(typeof a[0] === 'string' && a[0].startsWith('/api/auth/'))) { if (accountsMode) location.reload(); else location.href = '/login'; }
  return r;
};

// V76: what to show first. Without accounts (your own PC, the shared-password site) the app opens straight away, as always. With accounts the page asks
// who is signed in: nobody -> the sign-in screen; somebody -> their saved list is loaded from the server and the app opens with it.
function Root() {
  const [st, setSt] = useState({ phase: 'loading' });    // loading | local | signin | ready | error
  const load = useCallback(async () => {
    try {
      const cfg = await (await realFetch('/api/config')).json();
      if (!cfg.accounts) { setSt({ phase: 'local' }); return; }
      accountsMode = true;
      const me = await realFetch('/api/auth/me');
      if (me.status === 401) { setSt({ phase: 'signin', cfg }); return; }
      if (!me.ok) throw new Error('server said ' + me.status);
      const { email, admin, first_name, last_name, username } = await me.json();
      if (admin) { setSt({ phase: 'local', admin: true }); return; }     // 'Login as admin' (the shared password): no account, the list stays in this browser
      const l = await realFetch('/api/list');
      if (!l.ok) throw new Error('server said ' + l.status);
      const { version, entries } = await l.json();
      setSt({ phase: 'ready', account: { email, version, entries, first_name, last_name, username } });
    } catch (e) { setSt({ phase: 'error', msg: String(e.message || e) }); }
  }, []);
  useEffect(() => { load(); }, [load]);

  if (st.phase === 'loading') return <p className="muted" style={{ textAlign: 'center', marginTop: '20vh' }}>Loading…</p>;
  if (st.phase === 'error') return <div style={{ textAlign: 'center', marginTop: '18vh' }}><p>Could not reach the server ({st.msg}).</p><button className="primary" onClick={() => { setSt({ phase: 'loading' }); load(); }}>Try again</button></div>;
  if (st.phase === 'signin') return <AuthScreen cfg={st.cfg} onDone={() => { setSt({ phase: 'loading' }); load(); }} />;
  return <App account={st.phase === 'ready' ? st.account : null} admin={!!st.admin} />;
}

createRoot(document.getElementById('root')).render(<React.StrictMode><Root /></React.StrictMode>);
