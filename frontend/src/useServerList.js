import { useCallback, useEffect, useRef, useState } from 'react';

// V76: keeps the SIP list saved in the signed-in account on the server (instead of in this browser).
// Every change is sent as the WHOLE list half a second after the last edit (PUT /api/list). The server numbers each saved version; this page says
// which number it started from. If another window or device saved in between, the server answers 409 and this page reloads rather than overwrite
// their work. Only one save runs at a time; an edit made during a save is sent right after it. Leaving the page with an unsaved change asks first.
// Returns 'saved' | 'saving' | 'error' for the little status text in the header.
export default function useServerList(account, entries, say) {
  const ver = useRef(account ? account.version : 0);
  const saved = useRef(JSON.stringify(entries));          // what the server holds (as this page last saw it); equal to the first list shown
  const latest = useRef(entries); latest.current = entries;
  const busy = useRef(false), again = useRef(false), timer = useRef(null);
  const [state, setState] = useState('saved');

  const flush = useCallback(async () => {
    if (!account) return;
    if (busy.current) { again.current = true; return; }
    const body = JSON.stringify(latest.current);
    if (body === saved.current) { setState('saved'); return; }
    busy.current = true; setState('saving');
    try {
      const r = await fetch('/api/list', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ version: ver.current, entries: latest.current }) });
      if (r.ok) {
        ver.current = (await r.json()).version; saved.current = body; setState('saved');
      } else if (r.status === 409) {
        say('This list was changed in another window or device. Loading the newest version…');
        setTimeout(() => location.reload(), 1500);
      } else if (r.status === 401) {
        setState('error');                                  // the page-wide handler (main.jsx) shows the sign-in screen
      } else {
        let d = {}; try { d = await r.json(); } catch (e) { /* not JSON */ }
        setState('error'); say('Could not save your list: ' + (d.detail || 'server said ' + r.status) + ' Your latest change is not saved yet.');
      }
    } catch (e) {
      setState('error'); say('Could not reach the server to save your list. It will try again on your next change.');
      clearTimeout(timer.current); timer.current = setTimeout(flush, 8000);
    } finally {
      busy.current = false;
      if (again.current) { again.current = false; flush(); }
    }
  }, [account, say]);

  // a change to the list: save soon (the delay lets a burst of edits go out as one save)
  useEffect(() => {
    if (!account) return undefined;
    if (JSON.stringify(entries) === saved.current) return undefined;
    clearTimeout(timer.current); timer.current = setTimeout(flush, 500);
    return () => clearTimeout(timer.current);
  }, [entries, account, flush]);

  // closing the tab with an unsaved change: the browser asks first
  useEffect(() => {
    if (!account) return undefined;
    const warn = (e) => { if (JSON.stringify(latest.current) !== saved.current) { e.preventDefault(); e.returnValue = ''; } };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [account]);

  return state;
}
