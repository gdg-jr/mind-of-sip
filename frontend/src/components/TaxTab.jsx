import { useEffect, useRef, useState } from 'react';
import { inr, sgn, cls, fmtDay } from '../format.js';

// The TAX tab: an ESTIMATE of capital-gains tax on your funds. All the arithmetic is on the server (app/tax.py, POST /api/tax); this file only
// asks for it, shows it, and keeps the four settings (slab rate, cess, and a tax-class override per fund) in the browser under 'sip-tax'.
// It asks only while the tab is showing, and again when the results refresh or a setting changes (typing waits 500 ms).
const KEY = 'sip-tax';
const loadSettings = () => { try { const s = JSON.parse(localStorage.getItem(KEY) || 'null'); if (s && typeof s === 'object') return { slab: +s.slab >= 0 ? +s.slab : 30, cess: s.cess !== false, overrides: s.overrides || {} }; } catch (e) {} return { slab: 30, cess: true, overrides: {} }; };

const BUCKET_NAMES = { eq_st: 'Equity short-term', eq_lt: 'Equity long-term', slab_st: 'Taxed at your slab', oth_lt: 'Other long-term' };

export default function TaxTab({ entries, data, active }) {
  const [set, setSet] = useState(loadSettings);
  const [res, setRes] = useState(null);            // the server's answer
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState({});            // financial years whose sale list is open
  const seq = useRef(0), timer = useRef(null);
  const save = (s) => { setSet(s); try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {} };

  // ask the server: when the tab is showing, and whenever the results refresh (data.as_of) or a setting changes (after a short pause)
  useEffect(() => {
    if (!active || !data) return undefined;
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      const my = ++seq.current; setBusy(true); setErr('');
      try {
        const r = await fetch('/api/tax', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ entries, slab: set.slab, cess: set.cess, overrides: set.overrides }) });
        if (my !== seq.current) return;                               // a newer request is on its way
        if (r.status === 401) { window.location.href = '/login'; return; }
        if (!r.ok) throw new Error((await r.text()).slice(0, 200));
        setRes(await r.json());
      } catch (e) { if (my === seq.current) setErr('The tax estimate could not be worked out: ' + e.message); }
      finally { if (my === seq.current) setBusy(false); }
    }, 500);
    return () => clearTimeout(timer.current);
  }, [active, data && data.as_of, set]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!data) return null;
  const setClass = (code, c, auto) => {
    const o = { ...set.overrides }; if (c === auto) delete o[code]; else o[code] = c; save({ ...set, overrides: o });
  };
  const t = res && res.today;

  return (
    <div className="card">
      <div className="bar" style={{ justifyContent: 'space-between', marginTop: 0 }}>
        <h2 style={{ margin: 0 }}>Tax estimate</h2>
        <span className="muted" style={{ fontSize: 12 }}>{busy ? 'Working it out…' : ''}</span>
      </div>
      <p className="muted" style={{ margin: '4px 0 10px' }}>An estimate for a resident individual, from the dates, NAVs and units in your list. Units are sold oldest-first (FIFO). Not tax advice: check it with a tax professional or your fund statements before you file.</p>

      {/* the settings */}
      <div className="row" style={{ alignItems: 'flex-end' }}>
        <label>Your income-tax slab (%)<input id="tx_slab" type="number" min="0" max="100" step="1" value={set.slab} style={{ width: 90 }} onChange={(e) => save({ ...set, slab: e.target.value === '' ? 0 : +e.target.value })} title="Used for gains that are taxed at your slab rate (debt funds bought on or after 1 April 2023, and non-equity funds held up to 24 months)" /></label>
        <label style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 8 }}><input id="tx_cess" type="checkbox" checked={set.cess} onChange={(e) => save({ ...set, cess: e.target.checked })} style={{ display: 'inline', margin: 0 }} /> Add 4% cess</label>
      </div>
      {err && <p className="neg" id="tx_err">{err}</p>}
      {!res && !err && <p className="muted" id="tx_wait">Working it out…</p>}

      {res && <>
        {/* IF SOLD TODAY */}
        <h3 style={{ marginBottom: 4 }}>If you sold everything today <span className="muted" style={{ fontWeight: 'normal', fontSize: 13 }}>(financial year {t.fy})</span></h3>
        {t.funds.length === 0 ? <p className="muted">You hold no units right now.</p> : <>
          <div className="stats">
            <div className="stat"><div className="v">{inr(t.value)}</div><div className="k">Value today</div></div>
            <div className="stat"><div className="v">{inr(t.cost)}</div><div className="k">Cost (after the 31 Jan 2018 rule, where it applies)</div></div>
            <div className="stat"><div className={'v ' + cls(t.gain)} id="tx_gain">{sgn(t.gain)}</div><div className="k">Gain</div></div>
            <div className="stat"><div className="v" id="tx_extra">{inr(t.extra_tax)}</div><div className="k">Extra tax if you sold it all now</div></div>
          </div>
          <p className="muted" style={{ margin: '0 0 6px', fontSize: 13 }}>The equity long-term exemption is {inr(t.exemption_limit)} a year across all your funds together. Left this year before selling: <strong style={{ color: 'var(--text)' }}>{inr(t.exemption_left_now)}</strong>; after selling everything: <strong style={{ color: 'var(--text)' }}>{inr(t.exemption_left_after)}</strong>.</p>
          <div className="tw"><table className="res" id="tx_today">
            <thead><tr><th>Fund</th><th>Units</th><th>Cost</th><th>Value</th><th>Gain</th><th>Short-term gain</th><th>Long-term gain</th><th>Next turns long-term</th></tr></thead>
            <tbody>{t.funds.map((f) => {
              const st = f.buckets.eq_st + f.buckets.slab_st, lt = f.buckets.eq_lt + f.buckets.oth_lt;
              return <tr key={f.scheme_code}><td>{f.fund}</td><td>{f.units}</td><td>{inr(f.cost)}</td><td>{inr(f.value)}</td>
                <td className={cls(f.gain)}>{sgn(f.gain)}</td><td className={cls(st)}>{sgn(st)}</td><td className={cls(lt)}>{sgn(lt)}</td><td>{f.next_long_term ? fmtDay(f.next_long_term) : '–'}</td></tr>;
            })}</tbody></table></div>
          <p className="muted" style={{ fontSize: 12, margin: '4px 0 0' }}>"Short-term gain" includes gains taxed at your slab rate. "Next turns long-term" is the first day a unit you hold now passes the long-term mark (12 months for equity funds, 24 for others).</p>
        </>}

        {/* REALISED, per financial year */}
        <h3 style={{ marginBottom: 4 }}>Gains you have already realised, by financial year</h3>
        {res.years.length === 0 ? <p className="muted" id="tx_none">No sale or switch-out has happened yet, so nothing has been realised. Gains appear here once you Redeem or Switch units out.</p> :
          <div className="tw"><table className="res" id="tx_years">
            <thead><tr><th>Year</th><th>Equity short-term</th><th>Equity long-term</th><th>Slab-rate gains</th><th>Other long-term</th><th>Losses used</th><th>Exemption used</th><th>Taxable</th><th>Estimated tax</th><th></th></tr></thead>
            <tbody>{res.years.map((y) => {
              const taxable = Object.values(y.taxable).reduce((a, b) => a + b, 0);
              return [
                <tr key={y.fy}><td><strong>{y.fy}</strong></td>
                  <td className={cls(y.gross.eq_st)}>{sgn(y.gross.eq_st)}</td><td className={cls(y.gross.eq_lt)}>{sgn(y.gross.eq_lt)}</td>
                  <td className={cls(y.gross.slab_st)}>{sgn(y.gross.slab_st)}</td><td className={cls(y.gross.oth_lt)}>{sgn(y.gross.oth_lt)}</td>
                  <td>{inr(y.loss_used_st + y.loss_used_lt)}{y.carry_st + y.carry_lt > 0 && <div className="muted" style={{ fontSize: 11 }}>{inr(y.carry_st + y.carry_lt)} carried on</div>}</td>
                  <td>{inr(y.exemption_used)}</td><td>{inr(taxable)}</td>
                  <td><strong>{inr(y.total_tax)}</strong>{y.cess > 0 && <div className="muted" style={{ fontSize: 11 }}>incl. {inr(y.cess)} cess</div>}</td>
                  <td><button className="tx_sales" onClick={() => setOpen({ ...open, [y.fy]: !open[y.fy] })}>{open[y.fy] ? 'Hide sales' : `Sales (${y.sales.length})`}</button></td></tr>,
                open[y.fy] && <tr key={y.fy + 's'} className="panel"><td colSpan={10}>
                  <div className="tw"><table className="res"><thead><tr><th>Fund</th><th>Bought</th><th>Sold</th><th>Units</th><th>Cost</th><th>Sale value</th><th>Gain</th><th>Treated as</th></tr></thead>
                    <tbody>{y.sales.map((s, i) => <tr key={i}><td>{s.fund}</td><td>{fmtDay(s.buy_date)}</td><td>{fmtDay(s.sale_date)}</td><td>{s.units}</td>
                      <td>{inr(s.cost)}{s.grandfathered && <div className="muted" style={{ fontSize: 11 }}>raised to the 31 Jan 2018 value</div>}</td><td>{inr(s.proceeds)}</td>
                      <td className={cls(s.gain)}>{sgn(s.gain)}</td><td>{BUCKET_NAMES[s.bucket]}</td></tr>)}</tbody></table></div></td></tr>];
            })}</tbody></table></div>}

        {/* tax class of each fund */}
        <h3 style={{ marginBottom: 4 }}>How each fund is taxed</h3>
        <div className="tw"><table className="res" id="tx_funds">
          <thead><tr><th>Fund</th><th>Category from the fund data</th><th>Tax class</th></tr></thead>
          <tbody>{res.funds.map((f) => <tr key={f.scheme_code}><td>{f.fund}</td><td>{f.category || <span className="muted">not available</span>}</td>
            <td><select className="tx_class" data-code={f.scheme_code} value={f.class} onChange={(e) => setClass(String(f.scheme_code), e.target.value, f.auto_class)}>
              {res.classes.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}</select>{f.overridden && <span className="muted" style={{ fontSize: 11 }}> changed by you</span>}</td></tr>)}</tbody></table></div>
        <p className="muted" style={{ fontSize: 12, margin: '4px 0 0' }}>The class is worked out from the fund's category. Hybrid, gold, overseas and index funds can be taxed differently depending on what they hold, so check the ones you are unsure of and change the class here.</p>

        {/* how it is worked out */}
        <details style={{ marginTop: 12 }}><summary style={{ cursor: 'pointer', fontWeight: 600 }}>How this is worked out, and what it leaves out</summary>
          <ul style={{ fontSize: 13, lineHeight: 1.5 }}>
            <li><b>Matching:</b> every sale (and every switch-out, which counts as a sale) uses your oldest units first, fund by fund. One sale can be part short-term, part long-term.</li>
            <li><b>Equity-oriented funds:</b> held 12 months or less is short-term (20%; 15% for sales before 23 Jul 2024). Held longer is long-term: 12.5% on the total above {inr(125000)} a year, across all funds together (10% above {inr(100000)} before FY 2024-25). Units bought on or before 31 Jan 2018 use the higher of what you paid and the 31 Jan 2018 value, never above the sale value.</li>
            <li><b>Debt funds</b> bought on or after 1 April 2023 are taxed at your slab rate whatever the holding time. <b>Other</b> non-equity funds (and debt funds bought earlier): your slab rate up to 24 months, 12.5% after that.</li>
            <li><b>Losses:</b> a short-term loss can reduce any gain; a long-term loss only long-term gains. What is left carries to the next year (here: within the years in your list; it only counts if the return was filed on time).</li>
            <li><b>Left out:</b> surcharge, exit load, IDCW payouts, STT and stamp duty, sales before 23 Jul 2024 of old debt-fund units (the old indexation rules), and income and losses from anything not in this list. The exemption is used on the earlier gains first.</li>
            <li>Rates are those of the Income-tax Act 2025 (from 1 April 2026), which keeps the earlier capital-gains rates. If the law changes, this tab needs updating.</li>
          </ul></details>
      </>}
    </div>
  );
}
