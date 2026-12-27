import { useState } from 'react';

// V76: the sign-in / create-account screen, shown instead of the app when accounts are on and nobody is signed in.
// 'cfg.signup' says whether new accounts may be created (the site owner can switch that off on the server). After a successful sign-in or sign-up
// 'onDone()' is called and the page loads the account's saved list. The server replies with a plain message on a problem; it is shown as it comes.
// V78: the screen opens on 'Sign in' (username or email + password). When the site still has its shared password ('cfg.shared') a 'Login as admin' link
// switches to the password-only form; the admin has no account (the list stays in this browser) and gets the Admin button in the page header.
// After a successful SIGN-UP the person is NOT signed in: the screen returns to 'Sign in' with a note and the new username filled in.
// The faded logo behind the screen is the background of the old login page (class 'authbg' in styles.css).
const MIN_LEN = 12;     // same minimum as the server (app/accounts.py)

export default function AuthScreen({ cfg, onDone }) {
  const [mode, setMode] = useState('in');   // 'in' = sign in (username or email), 'shared' = admin login (password only), 'up' = create account
  const [email, setEmail] = useState('');         // sign-up: the email.  sign-in: the one field that takes the username OR the email
  const [first, setFirst] = useState('');
  const [last, setLast] = useState('');
  const [uname, setUname] = useState('');
  const [pw, setPw] = useState('');
  const [pw2, setPw2] = useState('');
  const [err, setErr] = useState('');
  const [note, setNote] = useState('');          // a good-news line (account created)
  const [busy, setBusy] = useState(false);
  const up = mode === 'up';
  const shared = mode === 'shared';
  const go = (m) => { setErr(''); setNote(''); setPw(''); setPw2(''); setMode(m); };   // the typed names stay when you switch views

  const submit = async (ev) => {
    ev.preventDefault();
    setErr(''); setNote('');
    if (up && (!first.trim() || !last.trim() || !uname.trim())) { setErr('Please fill in your first name, last name and username.'); return; }
    if (up && !/^[A-Za-z0-9][A-Za-z0-9._-]{2,29}$/.test(uname.trim())) { setErr('The username needs 3 to 30 characters: letters, digits, dot, underscore or hyphen, starting with a letter or digit.'); return; }
    if (up && pw.length < MIN_LEN) { setErr(`The password needs at least ${MIN_LEN} characters.`); return; }
    if (up && pw !== pw2) { setErr('The two passwords do not match.'); return; }
    setBusy(true);
    try {
      const r = await fetch(shared ? '/api/auth/shared' : up ? '/api/auth/signup' : '/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(shared ? { password: pw } : up ? { first_name: first, last_name: last, username: uname, email, password: pw } : { login: email, password: pw }) });
      if (r.ok) {
        if (up) {      // account created: back to the sign-in screen (nobody is signed in yet), with the new username ready in the field
          setMode('in'); setEmail(uname.trim().toLowerCase()); setPw(''); setPw2(''); setNote('Your account was created. Please sign in.'); setBusy(false); return;
        }
        // Admin login = a fresh session: start with an empty list, as the old login page did (nobody sees the list the last person left in this browser).
        if (shared) { try { ['sip-entries', 'sip-order', 'sip-calc'].forEach((k) => localStorage.removeItem(k)); } catch (e) { /* storage blocked */ } }
        onDone(); return;
      }
      let d = {}; try { d = await r.json(); } catch (e) { /* not JSON */ }
      setErr(d.detail || 'Something went wrong (' + r.status + '). Please try again.');
    } catch (e) {
      setErr('Could not reach the server. Check your connection and try again.');
    }
    setBusy(false);
  };

  return (
    <>
    <div className="authbg" />
    {/* V88: the version sits fixed at the bottom left of the screen in every case (sign in, create account, admin login), as on the old login page; it used to be inside the form and missing on the admin login */}
    <div id="au_ver" className="authver">{cfg.version}</div>
    <div style={{ maxWidth: 380, margin: '6vh auto 0', padding: '0 14px', display: 'flex', flexDirection: 'column', gap: 16, alignItems: 'stretch' }}>
      <img className="brand" src="/static/logo.png" alt="Mind of SIP by gdg" style={{ width: '100%', height: 'auto', borderRadius: 16 }} />
      <form className="card" onSubmit={submit} style={{ margin: 0 }}>
        <h2 style={{ margin: '0 0 4px' }} id="au_title">{up ? 'Create your account' : shared ? 'Admin login' : 'Sign in'}</h2>
        {shared && <span className="muted">Please enter the admin password</span>}
        {note && <p id="au_note" className="pos" role="status" style={{ margin: '10px 0 0' }}>{note}</p>}
        {err && <p id="au_err" className="neg" role="alert" style={{ margin: '10px 0 0' }}>{err}</p>}
        {up && <>
          <label style={{ display: 'block', margin: '12px 0 0' }}>First name
            <input id="au_first" value={first} onChange={(e) => setFirst(e.target.value)} required autoFocus maxLength={100} autoComplete="given-name" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '12px 0 0' }}>Last name
            <input id="au_last" value={last} onChange={(e) => setLast(e.target.value)} required maxLength={100} autoComplete="family-name" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
          <label style={{ display: 'block', margin: '12px 0 0' }}>Username (3 to 30 characters: letters, digits, . _ -)
            <input id="au_user" value={uname} onChange={(e) => setUname(e.target.value)} required maxLength={30} autoCapitalize="none" autoComplete="username" style={{ width: '100%', boxSizing: 'border-box' }} /></label>
        </>}
        {!shared && <label style={{ display: 'block', margin: '12px 0 0' }}>{up ? 'Email' : 'Username or email'}
          <input id="au_email" type={up ? 'email' : 'text'} value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus={!up} autoCapitalize="none" autoComplete={up ? 'email' : 'username'} style={{ width: '100%', boxSizing: 'border-box' }} /></label>}
        <label style={{ display: 'block', margin: '12px 0 0' }}>Password{up ? ` (at least ${MIN_LEN} characters)` : ''}
          <input id="au_pw" type="password" value={pw} onChange={(e) => setPw(e.target.value)} required autoFocus={shared} autoComplete={up ? 'new-password' : 'current-password'} style={{ width: '100%', boxSizing: 'border-box' }} /></label>
        {up && <label style={{ display: 'block', margin: '12px 0 0' }}>Password again
          <input id="au_pw2" type="password" value={pw2} onChange={(e) => setPw2(e.target.value)} required autoComplete="new-password" style={{ width: '100%', boxSizing: 'border-box' }} /></label>}
        <button id="au_go" className="primary" disabled={busy} style={{ width: '100%', marginTop: 16 }}>{busy ? 'Please wait…' : up ? 'Create account' : shared ? 'Login as admin' : 'Sign in'}</button>
        {shared && <p className="muted" style={{ margin: '12px 0 0', lineHeight: 1.5 }}>Admin: you can lock or delete accounts from the Admin button. The admin has no account of its own, so a list made here stays in this browser only.</p>}
        {up && <p className="muted" style={{ margin: '12px 0 0', lineHeight: 1.5 }}>Use a password you do not use anywhere else. The email is not checked and there is no reset email yet, so if you forget the password the site owner has to reset it for you.</p>}
        <p style={{ textAlign: 'center', margin: '14px 0 0', fontSize: 14, lineHeight: 1.9 }}>
          {mode !== 'in' && <><a id="au_signin" href="#" onClick={(e) => { e.preventDefault(); go('in'); }}>{up ? 'I already have an account' : 'Sign in with a username or email'}</a><br /></>}
          {mode !== 'up' && cfg.signup && <><a id="au_toggle" href="#" onClick={(e) => { e.preventDefault(); go('up'); }}>Create a new account</a><br /></>}
          {mode !== 'shared' && cfg.shared && <a id="au_shared" href="#" onClick={(e) => { e.preventDefault(); go('shared'); }}>Login as admin</a>}
        </p>
      </form>
      <p id="disclaimer" className="neg" style={{ fontSize: 12, lineHeight: 1.5, textAlign: 'center', margin: '4px 4px 20px' }}>'Mind of SIP by gdg' is for information and tracking only and is not investment advice. Figures are estimates worked out from public NAV data (MFApi.in), without tax, exit load or stamp duty, and can differ from your fund statements.</p>
    </div>
    </>
  );
}
