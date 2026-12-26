import { useState } from 'react';
import Modal from './Modal.jsx';

// V76: the Account window: who you are signed in as, (V77) your first name, last name and username, change the password, delete the account (and the list saved with it).
// Changing the password signs every OTHER browser out; this one stays signed in. Deleting needs the password again and cannot be undone.
export default function AccountWindow({ email, profile, onProfile, onClose, onDeleted }) {
  const [cur, setCur] = useState(''), [nw, setNw] = useState(''), [nw2, setNw2] = useState('');
  const [msg, setMsg] = useState(null);                       // {text, good}
  const [delPw, setDelPw] = useState(''), [delMsg, setDelMsg] = useState('');
  const [busy, setBusy] = useState(false);
  // V77: profile (accounts made before V77 have no names or username yet; they fill them in here)
  const [pf, setPf] = useState({ first_name: profile.first_name, last_name: profile.last_name, username: profile.username });
  const [pfMsg, setPfMsg] = useState(null);
  const missing = !profile.first_name || !profile.last_name || !profile.username;
  const [startMissing] = useState(missing);     // which section starts open is decided once, so it does not fold itself shut after saving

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

  const del = async (ev) => {
    ev.preventDefault(); setDelMsg('');
    if (!window.confirm('Delete your account and the SIP list saved in it? This cannot be undone. (Export your list to Excel first if you want a copy.)')) return;
    setBusy(true);
    const r = await post('/api/auth/delete-account', { password: delPw });
    setBusy(false);
    if (r.ok) onDeleted(); else setDelMsg(r.detail);
  };

  return (
    <Modal id="acctmodal" label="Your account" title="Your account" titleId="ac_title" maxWidth={460} onClose={onClose}>
      <p>Signed in as <b id="ac_email">{email}</b></p>
      <details open={startMissing}><summary><b>Your name and username</b></summary>
        {missing && <p className="muted" style={{ lineHeight: 1.5 }}>Please add your name and a username. You can then sign in with the username or the email.</p>}
        <form onSubmit={saveProfile}>
          <label style={{ display: 'block', margin: '8px 0 0' }}>First name<input id="ac_first" value={pf.first_name} onChange={(e) => setPf({ ...pf, first_name: e.target.value })} required maxLength={100} style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '8px 0 0' }}>Last name<input id="ac_last" value={pf.last_name} onChange={(e) => setPf({ ...pf, last_name: e.target.value })} required maxLength={100} style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '8px 0 0' }}>Username<input id="ac_user" value={pf.username} onChange={(e) => setPf({ ...pf, username: e.target.value })} required maxLength={30} autoCapitalize="none" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          {pfMsg && <p id="ac_pfmsg" className={pfMsg.good ? 'pos' : 'neg'} role="alert" style={{ margin: '8px 0 0' }}>{pfMsg.text}</p>}
          <button id="ac_pfgo" className="primary" disabled={busy} style={{ marginTop: 10 }}>Save</button>
        </form></details>
      <details open={!startMissing} style={{ marginTop: 16 }}><summary><b>Change password</b></summary>
        <form onSubmit={changePw}>
          <label style={{ display: 'block', margin: '8px 0 0' }}>Current password<input id="ac_cur" type="password" value={cur} onChange={(e) => setCur(e.target.value)} required autoComplete="current-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '8px 0 0' }}>New password (at least 12 characters)<input id="ac_new" type="password" value={nw} onChange={(e) => setNw(e.target.value)} required autoComplete="new-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '8px 0 0' }}>New password again<input id="ac_new2" type="password" value={nw2} onChange={(e) => setNw2(e.target.value)} required autoComplete="new-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          {msg && <p id="ac_msg" className={msg.good ? 'pos' : 'neg'} role="alert" style={{ margin: '8px 0 0' }}>{msg.text}</p>}
          <button id="ac_pwgo" className="primary" disabled={busy} style={{ marginTop: 10 }}>Change password</button>
        </form></details>
      <details style={{ marginTop: 16 }}><summary><b>Delete my account</b></summary>
        <form onSubmit={del}>
          <p className="muted" style={{ lineHeight: 1.5 }}>This removes your account and your saved SIP list from the server for good.</p>
          <label style={{ display: 'block' }}>Your password<input id="ac_delpw" type="password" value={delPw} onChange={(e) => setDelPw(e.target.value)} required autoComplete="current-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          {delMsg && <p id="ac_delmsg" className="neg" role="alert" style={{ margin: '8px 0 0' }}>{delMsg}</p>}
          <button id="ac_delgo" className="b-red" disabled={busy} style={{ marginTop: 10 }}>Delete my account</button>
        </form></details>
    </Modal>
  );
}
