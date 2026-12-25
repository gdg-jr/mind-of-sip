// Entry point of the React page: apply the saved brightness before the first paint (no flash of the wrong colours), then draw <App/>.
import React from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';
import App from './App.jsx';
import { applyLevel, savedLevel } from './theme.js';

applyLevel(savedLevel());

// Just signed in (the login page sends you here with ?fresh): start with an empty list, exactly like the old classic page (retired in V69).
// This must run BEFORE <App/> reads the saved list, so it sits here and not inside the component.
if (new URLSearchParams(location.search).has('fresh')) {
  try { ['sip-entries', 'sip-order', 'sip-calc'].forEach((k) => localStorage.removeItem(k)); } catch (e) {}
  history.replaceState(null, '', location.pathname);   // so a later refresh does not clear the list again
}

// A session that has run out answers 401 to any call: send the person back to the sign-in page (same as the old classic page (retired in V69)).
const realFetch = window.fetch;
window.fetch = async (...a) => { const r = await realFetch(...a); if (r.status === 401) location.href = '/login'; return r; };

createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>);
