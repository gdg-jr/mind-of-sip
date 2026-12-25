import { useEffect, useMemo, useRef, useState } from 'react';
import Chart from 'chart.js/auto';
import Modal from './Modal.jsx';
import { projCalc, projNeeded } from '../projection.js';
import { inr } from '../format.js';

// PROJECTION window: what could a SIP grow to (mode 1), or what monthly SIP reaches a goal (mode 2).
// 'current' = {monthly, value} of the user's running SIPs for the 'Use my current SIPs' button, or null when there are no results yet.
// 'level' is the brightness: the chart reads its colours from CSS variables, so it is redrawn when the level changes.
export default function ProjectionWindow({ onClose, current, level }) {
  const [mode, setMode] = useState(1);
  // the form is kept as text so that an empty box stays empty while typing; it is turned into numbers below
  const [f, setF] = useState({ sip: '10000', goal: '10000000', years: '15', ret: '12', step: '0', start: '0', infl: '0' });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  // Read the form, check it and run the numbers. Returns {error} or the figures to show.
  const result = useMemo(() => {
    const n = (v) => (v.trim() === '' ? 0 : +v);
    const p = { sip: n(f.sip), goal: n(f.goal), years: n(f.years), ret: n(f.ret), step: n(f.step), start: n(f.start), infl: n(f.infl) };
    if (!Number.isInteger(p.years) || p.years < 1 || p.years > 50) return { error: 'Years must be a whole number from 1 to 50.' };
    if (!(p.ret >= 0 && p.ret <= 40)) return { error: 'Return must be between 0 and 40 % a year.' };
    if (!(p.step >= 0 && p.step <= 50) || !(p.infl >= 0 && p.infl <= 20)) return { error: 'Step-up must be 0 to 50 % and inflation 0 to 20 %.' };
    if (!(p.sip >= 0) || !(p.start >= 0)) return { error: 'Amounts cannot be negative.' };
    let needed = null, sipUsed = p.sip;
    if (mode === 2) {
      if (!(p.goal > 0)) return { error: 'Enter the goal amount.' };
      needed = projNeeded(p);
      sipUsed = needed.sip;
    }
    const rows = projCalc({ ...p, sip: sipUsed });
    const end = rows[rows.length - 1];
    const infl = p.infl > 0 ? Math.pow(1 + p.infl / 100, p.years) : 1;
    return { p, needed, rows, end, infl };
  }, [f, mode]);

  // the chart: created from the rows, and destroyed whenever they (or the brightness) change
  const canvas = useRef(null);
  useEffect(() => {
    if (result.error || !canvas.current) return undefined;
    const cs = getComputedStyle(document.documentElement);
    const col = (v) => cs.getPropertyValue(v).trim();
    const { rows } = result;
    const chart = new Chart(canvas.current, {
      type: 'line',
      data: {
        labels: rows.map((r) => r.year),
        datasets: [
          { label: 'Projected value', data: rows.map((r) => Math.round(r.value)), borderColor: col('--series-1'), backgroundColor: col('--series-1'), pointRadius: 0, borderWidth: 2, tension: 0.2 },
          { label: 'Money put in', data: rows.map((r) => Math.round(r.invested)), borderColor: col('--series-2'), backgroundColor: col('--series-2'), pointRadius: 0, borderWidth: 2, tension: 0.2 },
        ],
      },
      options: {
        responsive: true, maintainAspectRatio: false, animation: false, interaction: { mode: 'index', intersect: false },
        plugins: { legend: { labels: { color: col('--text-2') } }, tooltip: { callbacks: { title: (i) => 'Year ' + i[0].label, label: (c) => c.dataset.label + ': ' + inr(c.parsed.y) } } },
        scales: {
          x: { title: { display: true, text: 'Years', color: col('--text-2') }, ticks: { color: col('--text-2') }, grid: { color: col('--grid') } },
          y: { ticks: { color: col('--text-2'), callback: (v) => (v >= 1e7 ? v / 1e7 + ' Cr' : v >= 1e5 ? v / 1e5 + ' L' : v) }, grid: { color: col('--grid') } },
        },
      },
    });
    return () => chart.destroy();
  }, [result, level]);

  // 'Use my current SIPs': fill in the monthly total of running SIPs and what they are worth now
  const useCurrent = () => setF({ ...f, sip: String(Math.round(current.monthly || 0)), start: String(Math.round(current.value || 0)) });

  const tile = (t, v, cls) => (
    <div style={{ flex: '1 1 150px', border: '1px solid var(--border)', borderRadius: 8, padding: '8px 12px' }}>
      <div className="muted" style={{ fontSize: 12 }}>{t}</div>
      <div style={{ fontSize: 20, fontWeight: 600 }} className={cls}>{v}</div>
    </div>
  );

  let out;
  if (result.error) {
    out = <p className="neg">{result.error}</p>;
  } else {
    const { p, needed, rows, end, infl } = result;
    out = (
      <>
        {needed && (needed.sip === 0
          ? <p>Your amount already invested would grow to {inr(needed.base)} in {p.years} years, so no new SIP is needed for this goal.</p>
          : <p style={{ fontSize: 18, margin: '8px 0' }}>To reach <b>{inr(p.goal)}</b> in <b>{p.years} years</b> you need a SIP of about <b>{inr(needed.sip)} a month</b>{p.step ? ` (rising ${p.step}% every year)` : ''}.</p>)}
        <div className="bar" style={{ margin: '8px 0' }}>
          {tile('Money you put in', inr(end.invested))}
          {tile('Projected value', inr(end.value))}
          {tile('Projected gain', inr(end.value - end.invested), end.value >= end.invested ? 'pos' : 'neg')}
          {p.infl > 0 && tile("Value in today's money", inr(end.value / infl))}
        </div>
        <div style={{ position: 'relative', height: 240 }}><canvas id="pj_chart" ref={canvas} /></div>
        {/* The year table keeps its own scroll box (240 px high). 'pjtab' (styles.css) lets it shrink to the screen width, so
            Put in / Value / Gain are all visible on a phone without sideways scrolling. */}
        <div className="tw" style={{ maxHeight: 240, overflow: 'auto', marginTop: 8 }}>
          <table className="res pjtab">
            <thead><tr><th>Year</th><th>Put in</th><th>Value</th><th>Gain</th></tr></thead>
            <tbody>{rows.slice(1).map((r) => (
              <tr key={r.year}><td>{r.year}</td><td>{inr(r.invested)}</td><td>{inr(r.value)}</td><td>{inr(r.value - r.invested)}</td></tr>
            ))}</tbody>
          </table>
        </div>
        <p className="muted" style={{ margin: '8px 0 0', fontSize: 12 }}>Assumes the same return every year, the SIP paid at the start of each month, no tax, exit load or fees beyond what is already in the NAV. Real markets move up and down, so actual results will differ.</p>
      </>
    );
  }

  return (
    <Modal id="projmodal" label="Projection" title="Projection: what could a SIP grow to?" maxWidth={760} maxHeight="90vh" onClose={onClose}>
      <p className="muted" style={{ margin: '4px 0 8px' }}>An illustration with a return you choose. Nothing here is a forecast or a promise.</p>
      <div className="bar" style={{ margin: '6px 0' }}>
        <span className="seg" role="group" aria-label="Mode">
          <button id="pj_m1" aria-pressed={mode === 1} onClick={() => setMode(1)}>Projected value</button>
          <button id="pj_m2" aria-pressed={mode === 2} onClick={() => setMode(2)}>SIP needed for a goal</button>
        </span>
        {current && current.monthly > 0 && (
          <button id="pj_use" className="b-blue" onClick={useCurrent} title="Fill in the monthly total of your running SIPs and what they are worth now">Use my current SIPs</button>
        )}
      </div>
      <div className="row">
        {mode === 1 && <label id="pj_l_sip">Monthly SIP (₹)<input id="pj_sip" type="number" min="0" value={f.sip} style={{ width: 110 }} onChange={set('sip')} /></label>}
        {mode === 2 && <label id="pj_l_goal">Goal amount (₹)<input id="pj_goal" type="number" min="1" value={f.goal} style={{ width: 130 }} onChange={set('goal')} /></label>}
        <label>Years<input id="pj_years" type="number" min="1" max="50" value={f.years} style={{ width: 70 }} onChange={set('years')} /></label>
        <label>Return % a year<input id="pj_ret" type="number" min="0" max="40" step="0.5" value={f.ret} style={{ width: 80 }} onChange={set('ret')} /></label>
        <label>Yearly step-up %<input id="pj_step" type="number" min="0" max="50" step="1" value={f.step} style={{ width: 80 }} onChange={set('step')} title="The SIP amount rises by this much every year" /></label>
        <label>Already invested (₹)<input id="pj_start" type="number" min="0" value={f.start} style={{ width: 120 }} onChange={set('start')} title="Money already invested that keeps growing at the same return" /></label>
        <label>Inflation % a year<input id="pj_infl" type="number" min="0" max="20" step="0.5" value={f.infl} style={{ width: 80 }} onChange={set('infl')} title="Leave 0 to skip; otherwise the result is also shown in today's money" /></label>
      </div>
      <div id="pj_out">{out}</div>
    </Modal>
  );
}
