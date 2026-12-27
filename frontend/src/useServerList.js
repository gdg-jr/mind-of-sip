import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { diffLists } from './entries.js';

// V83: the SIP list saved in the signed-in account on the server, but ONLY WHEN THE PERSON SAYS SO (before V83 every edit was sent after half a second).
// - 'saved' is the list the server holds, as this page last saw it. 'changed' (ids of lines that are new or different on screen) and 'removed' (saved lines no
//   longer on screen) say what is not in the database; the row numbers of 'changed' lines blink green and the Update button shows the count.
// - save() sends the WHOLE list (PUT /api/list) with the version this page started from. If another device saved in between, the server answers 409 with the
//   current version and this page sends again with it, i.e. OVERWRITES the other device's list (the chosen rule). It runs at the Update button and at Log out.
// - Leaving the page (close / reload) with unsaved changes makes the browser ask first.
// Returns {state: 'idle' | 'saving' | 'error', changes, changed, saved, save}. Without an account (own PC, shared-password guest) nothing is tracked: changes is 0.
export default function useServerList(account, entries, say) {
  const ver = useRef(account ? account.version : 0);
  const [saved, setSaved] = useState(() => (account ? account.entries : []));
  const latest = useRef(entries); latest.current = entries;
  const busy = useRef(false);
  const [state, setState] = useState('idle');

  const { changed, removed } = useMemo(() => (account ? diffLists(entries, saved) : { changed: new Set(), removed: 0 }), [account, entries, saved]);
  const changes = changed.size + removed;

  // Returns 'ok', 'auth' (signed out: the page-wide handler in main.jsx shows the sign-in screen), 'busy' or 'error' (a message was said).
  const save = useCallback(async (listArg) => {
    if (!account) return 'ok';
    if (busy.current) return 'busy';
    busy.current = true; setState('saving');
    const list = listArg || latest.current;       // listArg: a list that was only just set (state has not re-rendered yet)
    try {
      let r = null, v = ver.current;
      for (let tries = 0; tries < 3; tries++) {       // a 409 gives the server's current version: send again with it (overwrite, by choice)
        r = await fetch('/api/list', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ version: v, entries: list }) });
        if (r.status !== 409) break;
        let d = {}; try { d = await r.json(); } catch (e) { /* not JSON */ }
        if (typeof d.version !== 'number') break;
        v = d.version;
      }
      if (r.ok) { ver.current = (await r.json()).version; setSaved(list); setState('idle'); return 'ok'; }
      if (r.status === 401) { setState('error'); return 'auth'; }
      let d = {}; try { d = await r.json(); } catch (e) { /* not JSON */ }
      setState('error'); say('Could not save your list: ' + (d.detail || 'server said ' + r.status) + ' Your changes are not saved yet.');
      return 'error';
    } catch (e) {
      setState('error'); say('Could not reach the server to save your list. Your changes are not saved yet; try again.');
      return 'error';
    } finally { busy.current = false; }
  }, [account, say]);

  // closing the tab with unsaved changes: the browser asks first
  const changesRef = useRef(0); changesRef.current = changes;
  useEffect(() => {
    if (!account) return undefined;
    const warn = (e) => { if (changesRef.current > 0) { e.preventDefault(); e.returnValue = ''; } };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [account]);

  return { state, changes, changed, saved, save };
}
