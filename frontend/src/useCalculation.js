import { useCallback, useEffect, useRef, useState } from 'react';
import { fixView, fullOrder } from './calc.js';

// Everything about the calculation on the page: the answer from the server ('data'), the Calculate / Refresh / Auto refresh logic,
// which tab and View are showing, and the row order. It mirrors calculate(), clearResults(), setAuto() and showTab() of the old classic page (retired in V69).
// 'entriesRef' always points at the newest SIP list, so a timer or a queued refresh never uses an old list.
// The same browser keys as the old classic page (retired in V69): 'sip-calc' (results were on screen), 'sip-order' (row order), 'sip-tab' (the tab).
const store = {
  get: (k, d) => { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* not kept */ } },
  del: (k) => { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } },
};

export default function useCalculation(entriesRef, say) {
  const [data, setData] = useState(null);                         // the server's answer, or null when nothing is calculated
  const [view, setView] = useState({ inst: 'all', fund: '' });    // the Results View: institution, then fund
  const [perfOpen, setPerfOpen] = useState(false);                // the Performance block instead of the tables
  const [order, setOrderState] = useState(() => { try { const o = JSON.parse(store.get('sip-order', '[]')); return Array.isArray(o) ? o.filter((x) => typeof x === 'string') : []; } catch (e) { return []; } });
  const [tab, setTabState] = useState(() => { const t = store.get('sip-tab', 'results'); return t === 'charts' || t === 'info' || t === 'tax' ? t : 'results'; });
  const [auto, setAutoState] = useState('0');                     // minutes between automatic refreshes, '0' = off
  const [nextAt, setNextAt] = useState(null);                     // when the next automatic refresh is due
  const [runs, setRuns] = useState(0);                            // counts finished calculations; the timer restarts after each one
  const busy = useRef(false), again = useRef(false);

  const setOrder = (o) => { setOrderState(o); store.set('sip-order', JSON.stringify(o)); };
  const setTab = (t) => { setTabState(t); store.set('sip-tab', t); };

  // Send the list to /api/calculate and keep the answer. keep = true is a refresh (button or timer): the tab and View stay as they are.
  // 'list' is used when the list has just changed and React has not yet handed over the new one.
  const calculate = useCallback(async (keep, list) => {
    keep = keep === true;
    const items = list || entriesRef.current;
    if (busy.current) { if (keep) again.current = true; return; }   // one run at a time; a refresh asked for meanwhile runs right after
    if (!items.length) { say(keep ? 'Add some SIPs first.' : 'Nothing to calculate yet.'); return; }
    busy.current = true;
    say(keep ? 'Refreshing NAVs…' : 'Fetching NAVs…');
    try {
      const r = await fetch('/api/calculate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(items) });
      if (!r.ok) throw new Error('server said ' + r.status);
      const d = await r.json();
      say('');
      if (!keep) setOrder(d.sips.map((s) => s.id));              // start from active-first, then fund order
      else setOrder(fullOrder(order, d));                         // a refresh keeps the arranged order; new rows go to the end
      store.set('sip-calc', '1');
      setData(d);
      setView((v) => fixView(v, d));                              // the old choice may no longer exist
      if (!keep) setTab('results');                               // only the Calculate button jumps to Results; refreshes keep your tab
    } catch (e) {
      say('Could not refresh: ' + e.message + '. Showing the earlier numbers.');
    } finally {
      busy.current = false; setRuns((n) => n + 1);
      if (again.current) { again.current = false; setTimeout(() => calculate(true), 0); }
    }
  }, [entriesRef, say, order]);

  // Nothing from an earlier calculation stays on screen
  const clearResults = useCallback(() => {
    setData(null); setPerfOpen(false); setOrderState([]);
    store.del('sip-calc'); store.del('sip-order'); setNextAt(null);
  }, []);

  // The Auto refresh timer: restarted after every finished calculation, so the next one counts from then. No refresh until there are results.
  const calcRef = useRef(); calcRef.current = calculate;
  useEffect(() => {
    const mins = +auto;
    if (!mins || !data) { setNextAt(null); return undefined; }
    setNextAt(new Date(Date.now() + mins * 60000));
    const t = setInterval(() => calcRef.current(true), mins * 60000);
    return () => clearInterval(t);
  }, [auto, runs, !!data]); // eslint-disable-line react-hooks/exhaustive-deps

  // the View as it should be shown: a choice that no longer exists falls back, and an institution with one fund selects that fund by itself
  const shownView = data ? fixView(view, data) : view;

  return { data, view: shownView, setView, perfOpen, setPerfOpen, order, setOrder, tab, setTab, auto, setAuto: setAutoState, nextAt, calculate, clearResults, busy };
}
