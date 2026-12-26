import { useState } from 'react';

// V76: the sign-in / create-account screen, shown instead of the app when accounts are on and nobody is signed in.
// 'cfg.signup' says whether new accounts may be created (the site owner can switch that off on the server). After a successful sign-in or sign-up
// 'onDone()' is called and the page loads the account's saved list. The server replies with a plain message on a problem; it is shown as it comes.
const MIN_LEN = 12;     // same minimum as the server (app/accounts.py)

export default function AuthScreen({ cfg, onDone }) {
  const [mode, setMode] = useState('in');            // 'in' = sign in, 'up' = create account
  const [email, setEmail] = useState('');
  const [pw, setPw] = useState('');
  const [pw2, setPw2] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const up = mode === 'up';

  const submit = async (ev) => {
    ev.preventDefault();
    setErr('');
    if (up && pw.length < MIN_LEN) { setErr(`The password needs at least ${MIN_LEN} characters.`); return; }
    if (up && pw !== pw2) { setErr('The two passwords do not match.'); return; }
    setBusy(true);
    try {
      const r = await fetch(up ? '/api/auth/signup' : '/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password: pw }) });
      if (r.ok) { onDone(); return; }
      let d = {}; try { d = await r.json(); } catch (e) { /* not JSON */ }
      setErr(d.detail || 'Something went wrong (' + r.status + '). Please try again.');
    } catch (e) {
      setErr('Could not reach the server. Check your connection and try again.');
    }
    setBusy(false);
  };

  return (
    <div style={{ maxWidth: 380, margin: '6vh auto 0', padding: '0 14px', display: 'flex', flexDirection: 'column', gap: 16, alignItems: 'stretch' }}>
      <img className="brand" src="/static/logo.png" alt="Mind of SIP by gdg" style={{ width: '100%', height: 'auto', borderRadius: 16 }} />
      <form className="card" onSubmit={submit} style={{ margin: 0 }}>
        <h2 style={{ margin: '0 0 4px' }} id="au_title">{up ? 'Create your account' : 'Sign in'}</h2>
        <span className="muted">{cfg.version}</span>
        {err && <p id="au_err" className="neg" role="alert" style={{ margin: '10px 0 0' }}>{err}</p>}
        <label style={{ display: 'block', margin: '12px 0 0' }}>Email
          <input id="au_email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus autoComplete="username" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
        <label style={{ display: 'block', margin: '12px 0 0' }}>Password{up ? ` (at least ${MIN_LEN} characters)` : ''}
          <input id="au_pw" type="password" value={pw} onChange={(e) => setPw(e.target.value)} required autoComplete={up ? 'new-password' : 'current-password'} style={{ width: '100%', boxSizing: 'border-box' }} /></label>
        {up && <label style={{ display: 'block', margin: '12px 0 0' }}>Password again
          <input id="au_pw2" type="password" value={pw2} onChange={(e) => setPw2(e.target.value)} required autoComplete="new-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>}
        <button id="au_go" className="primary" disabled={busy} style={{ width: '100%', marginTop: 16 }}>{busy ? 'Please wait…' : up ? 'Create account' : 'Sign in'}</button>
        {up && <p className="muted" style={{ margin: '12px 0 0', lineHeight: 1.5 }}>Use a password you do not use anywhere else. The email is not checked and there is no reset email yet, so if you forget the password the site owner has to reset it for you.</p>}
        {cfg.signup && <p style={{ textAlign: 'center', margin: '14px 0 0', fontSize: 14 }}>
          <a id="au_toggle" href="#" onClick={(e) => { e.preventDefault(); setErr(''); setMode(up ? 'in' : 'up'); }}>{up ? 'I already have an account' : 'Create a new account'}</a></p>}
      </form>
      <p id="disclaimer" className="neg" style={{ fontSize: 12, lineHeight: 1.5, textAlign: 'center', margin: '4px 4px 20px' }}>'Mind of SIP by gdg' is for information and tracking only and is not investment advice. Figures are estimates worked out from public NAV data (MFApi.in), without tax, exit load or stamp duty, and can differ from your fund statements.</p>
    </div>
  );
}
