import { useEffect, useState } from 'react';
import Modal from './Modal.jsx';
import { MIN_LEN } from '../passwordRule.js';

// V78: the Admin window (only reachable after 'Login as admin'). It lists every account and has two buttons for each:
//   'Lock account' / 'Unlock account'  a locked account cannot sign in and is signed out at its next call; its list is kept untouched
//   'Reset password'                   (V85) the admin types a new password for the account; its other sessions are signed out
//   'Delete account'                   removes the account and its saved list for good (asks first)
// The admin sees who the accounts are (username, name, email, dates, number of list lines) but never a password and never the list contents.
// The server (app/accounts.py, /api/admin/...) accepts these calls only from an admin session, whatever this page does.
export default function AdminWindow({ onClose }) {
  const [users, setUsers] = useState(null);       // null = loading
  const [msg, setMsg] = useState(null);           // {text, good}
  const [busy, setBusy] = useState(false);

  const load = async () => {
    try {
      const r = await fetch('/api/admin/users');
      if (!r.ok) throw new Error('server said ' + r.status);
      setUsers((await r.json()).users);
    } catch (e) { setUsers([]); setMsg({ text: 'Could not load the accounts (' + (e.message || e) + ').' }); }
  };
  useEffect(() => { load(); }, []);

  const who = (u) => u.username || u.email;
  const lock = async (u) => {
    setMsg(null); setBusy(true);
    try {
      const r = await fetch(`/api/admin/users/${u.id}/lock`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ locked: !u.is_locked }) });
      if (!r.ok) throw new Error('server said ' + r.status);
      setMsg({ text: `${who(u)} is now ${u.is_locked ? 'unlocked' : 'locked'}.`, good: true });
    } catch (e) { setMsg({ text: 'That did not work (' + (e.message || e) + ').' }); }
    setBusy(false); load();
  };
  // V85: Reset password. A small form opens inside the account's row (the password is typed twice, never shown in a message); on success the
  // account's other sessions are signed out by the server. 'reset' = {id, a, b} of the row being filled in.
  const [reset, setReset] = useState(null);
  const doReset = async (u) => {
    if (!reset || reset.a !== reset.b) { setMsg({ text: 'The two passwords do not match.' }); return; }
    setMsg(null); setBusy(true);
    try {
      const r = await fetch(`/api/admin/users/${u.id}/password`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ new: reset.a }) });
      if (!r.ok) { let d = {}; try { d = await r.json(); } catch (e) { /* not JSON */ } throw new Error(d.detail || 'server said ' + r.status); }
      setMsg({ text: `The password of ${who(u)} was reset. ${who(u)} is signed out everywhere and signs in with the new one.`, good: true }); setReset(null);
    } catch (e) { setMsg({ text: 'That did not work (' + (e.message || e) + ').' }); }
    setBusy(false);
  };
  const del = async (u) => {
    if (!window.confirm(`Delete the account ${who(u)} (${u.email}) and its saved SIP list for good? This cannot be undone.`)) return;
    setMsg(null); setBusy(true);
    try {
      const r = await fetch(`/api/admin/users/${u.id}`, { method: 'DELETE' });
      if (!r.ok) throw new Error('server said ' + r.status);
      setMsg({ text: `${who(u)} was deleted.`, good: true });
    } catch (e) { setMsg({ text: 'That did not work (' + (e.message || e) + ').' }); }
    setBusy(false); load();
  };

  return (
    <Modal id="adminmodal" label="Admin" title="Admin: accounts" titleId="ad_title" maxWidth={760} onClose={onClose}>
      <p className="muted" style={{ lineHeight: 1.5 }}>Lock an account to stop it signing in (nothing is deleted, unlock brings it back). Reset password sets a new password for the account (the person is signed out everywhere). Delete removes the account and its list for good.</p>
      {msg && <p id="ad_msg" className={msg.good ? 'pos' : 'neg'} role="alert">{msg.text}</p>}
      {users === null && <p className="muted">Loading…</p>}
      {users && !users.length && <p className="muted">There are no accounts yet.</p>}
      {users && users.map((u) => (
        <div key={u.id} className="card adm-row" data-user={u.username || u.email} style={{ margin: '8px 0', padding: '10px 12px' }}>
          <div style={{ lineHeight: 1.5 }}>
            <b>{u.username || '(no username)'}</b> {u.is_locked && <span className="neg" style={{ fontWeight: 600 }}>· LOCKED</span>}<br />
            <span>{[u.first_name, u.last_name].filter(Boolean).join(' ') || '(no name)'} · {u.email}</span><br />
            <span className="muted" style={{ fontSize: 12 }}>Created {u.created_at || '?'} · last sign-in {u.last_login || 'never'} · {u.lines} list line(s)</span>
          </div>
          <div className="bar" style={{ marginTop: 8 }}>
            <button className="ad-lock" disabled={busy} onClick={() => lock(u)}>{u.is_locked ? 'Unlock account' : 'Lock account'}</button>
            <button className="ad-reset" disabled={busy} onClick={() => setReset(reset && reset.id === u.id ? null : { id: u.id, a: '', b: '' })}>Reset password</button>
            <button className="b-red ad-del" disabled={busy} onClick={() => del(u)}>Delete account</button>
          </div>
          {reset && reset.id === u.id && <div className="bar ad-resetbox" style={{ marginTop: 8 }}>
            <input type="password" className="ad-new" placeholder={`New password (${MIN_LEN}+ characters)`} autoComplete="new-password" value={reset.a} onChange={(e) => setReset({ ...reset, a: e.target.value })} />
            <input type="password" className="ad-new2" placeholder="Type it again" autoComplete="new-password" value={reset.b} onChange={(e) => setReset({ ...reset, b: e.target.value })} />
            <button className="primary ad-resetgo" disabled={busy || !reset.a} onClick={() => doReset(u)}>Set new password</button>
            <button disabled={busy} onClick={() => setReset(null)}>Cancel</button>
          </div>}
        </div>))}
    </Modal>
  );
}
