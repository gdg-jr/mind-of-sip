import { useState } from 'react';
import Modal from './Modal.jsx';
import { MIN_LEN } from '../passwordRule.js';

// V76: the Account window: who you are signed in as, (V77) your first name, last name and username, change the password.
// Changing the password signs every OTHER browser out; this one stays signed in. (V78: there is no 'Delete my account' here any more: only the admin can delete or lock accounts.)
export default function AccountWindow({ email, profile, onProfile, onClose }) {
  const [cur, setCur] = useState(''), [nw, setNw] = useState(''), [nw2, setNw2] = useState('');
  const [msg, setMsg] = useState(null);                       // {text, good}
  const [busy, setBusy] = useState(false);
  // V77: profile (accounts made before V77 have no names or username yet; they fill them in here)
  const [pf, setPf] = useState({ first_name: profile.first_name, last_name: profile.last_name, username: profile.username });
  const [pfMsg, setPfMsg] = useState(null);
  const missing = !profile.first_name || !profile.last_name || !profile.username;

  // one place for the calls: returns {ok, detail}
  const post = async (url, body) => {
    try {
      const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      let d = {}; try { d = await r.json(); } catch (e) { /* not JSON */ }
      return { ok: r.ok, detail: d.detail || (r.ok ? '' : 'Something went wrong (' + r.status + ').') };
    } catch (e) { return { ok: false, detail: 'Could not reach the server.' }; }
  };

  const saveProfile = async (ev) => {
    ev.preventDefault(); setPfMsg(null); setBusy(true);
    const r = await post('/api/auth/profile', pf);
    setBusy(false);
    if (r.ok) { const c = { first_name: pf.first_name.trim(), last_name: pf.last_name.trim(), username: pf.username.trim().toLowerCase() }; setPf(c); onProfile(c); setPfMsg({ text: 'Saved.', good: true }); }
    else setPfMsg({ text: r.detail });
  };

  const changePw = async (ev) => {
    ev.preventDefault(); setMsg(null);
    if (nw !== nw2) { setMsg({ text: 'The two new passwords do not match.' }); return; }
    setBusy(true);
    const r = await post('/api/auth/password', { current: cur, new: nw });
    setBusy(false);
    if (r.ok) { setMsg({ text: 'Password changed. Your other browsers were signed out.', good: true }); setCur(''); setNw(''); setNw2(''); }
    else setMsg({ text: r.detail });
  };

  return (
    <Modal id="acctmodal" label="Your account" title="Your account" titleId="ac_title" maxWidth={460} onClose={onClose}>
      <p>Signed in as <b id="ac_email">{email}</b></p>
      {/* V95: both sections start folded. The reminder for old accounts without a name stands above them, otherwise nobody would see it. */}
      {missing && <p className="muted" id="ac_missing" style={{ lineHeight: 1.5 }}>Please add your name and a username (open “Your name and username”). You can then sign in with the username or the email.</p>}
      <details><summary><b>Your name and username</b></summary>
        <form onSubmit={saveProfile}>
          <label style={{ display: 'block', margin: '8px 0 0' }}>First name<input id="ac_first" value={pf.first_name} onChange={(e) => setPf({ ...pf, first_name: e.target.value })} required maxLength={100} style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '8px 0 0' }}>Last name<input id="ac_last" value={pf.last_name} onChange={(e) => setPf({ ...pf, last_name: e.target.value })} required maxLength={100} style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '8px 0 0' }}>Username<input id="ac_user" value={pf.username} onChange={(e) => setPf({ ...pf, username: e.target.value })} required maxLength={30} autoCapitalize="none" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          {pfMsg && <p id="ac_pfmsg" className={pfMsg.good ? 'pos' : 'neg'} role="alert" style={{ margin: '8px 0 0' }}>{pfMsg.text}</p>}
          <button id="ac_pfgo" className="primary" disabled={busy} style={{ marginTop: 10 }}>Save</button>
        </form></details>
      <details style={{ marginTop: 16 }}><summary><b>Change password</b></summary>
        <form onSubmit={changePw}>
          <label style={{ display: 'block', margin: '8px 0 0' }}>Current password<input id="ac_cur" type="password" value={cur} onChange={(e) => setCur(e.target.value)} required autoComplete="current-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '8px 0 0' }}>New password (at least {MIN_LEN} characters)<input id="ac_new" type="password" value={nw} onChange={(e) => setNw(e.target.value)} required autoComplete="new-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '8px 0 0' }}>New password again<input id="ac_new2" type="password" value={nw2} onChange={(e) => setNw2(e.target.value)} required autoComplete="new-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          {msg && <p id="ac_msg" className={msg.good ? 'pos' : 'neg'} role="alert" style={{ margin: '8px 0 0' }}>{msg.text}</p>}
          <button id="ac_pwgo" className="primary" disabled={busy} style={{ marginTop: 10 }}>Change password</button>
        </form></details>
    </Modal>
  );
}
