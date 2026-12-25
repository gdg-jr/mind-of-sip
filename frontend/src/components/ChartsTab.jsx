import { useEffect, useMemo, useRef, useState } from 'react';
import FundPicker from './FundPicker.jsx';
import { UpdatedLine } from './Results.jsx';
import { Tw } from './Tables.jsx';
import { inr, sgn, cls } from '../format.js';
import { fundsIn } from '../calc.js';
import { trunc, makeLineChart, makeBarCharts, makeMoreChart, GT_TITLE } from '../charts.js';
import { exportCharts } from '../exportCharts.js';

// The CHARTS tab: the headline numbers, the time line chart, the two bar charts (or one chosen extra graph) and the by-institution table.
// Port of drawCharts() in the old classic page (retired in V69). What it shows depends on three choices, kept here: Show (view), Fund and Graph.
// The Chart.js charts are drawn imperatively: each effect below builds a chart when its inputs change and destroys it on cleanup.
// 'level' (brightness) is a dependency of every chart effect, so the colours are re-read when the slider moves; 'active' = this tab is showing.
const Sw = ({ v }) => <span className="sw" style={{ background: `var(${v})` }}></span>;   // the little colour square in a legend note
const NB = '\u00a0';

export default function ChartsTab({ data, level, active }) {
  const [v, setV] = useState('all');            // 'all' | an institution | '__cmp' (compare institutions)
  const [fundSel, setFundSel] = useState('');   // the chosen fund of an institution ('' = all its funds)
  const [gt, setGt] = useState('default');      // the Graph choice (only for the whole-portfolio views)
  const root = useRef(null), cA = useRef(null), cB = useRef(null), cG = useRef(null), cM = useRef(null);
  const chartA = useRef(null), chartB = useRef(null), chartG = useRef(null), chartM = useRef(null);

  const c = data.combined, T = data.timeline, I = data.institutions;
  const Ib = useMemo(() => [...I].sort((x, y) => y.net_invested - x.net_invested), [I]);   // the allocation bars stay biggest-first
  // after a refresh the old choices may no longer exist: fall back
  const view = v === 'all' || (v === '__cmp' && I.length > 1) || I.some((i) => i.institution === v) ? v : 'all';
  const isInst = view !== 'all' && view !== '__cmp';
  const fs = isInst ? fundsIn(data, view) : [];
  const fund = isInst ? (fs.length === 1 ? fs[0].fund : fs.some((f) => f.fund === fundSel) ? fundSel : '') : '';   // a single-fund institution selects its fund
  const allish = !isInst;
  const gtOn = allish && gt !== 'default';

  // ---- the time chart: what it plots, its legend note and the headline numbers, for the chosen view ----
  const spec = useMemo(() => {
    const byMonth = (rows) => Object.fromEntries(rows.map((p) => [p.month, p]));
    const allStats = { scope: 'Overall', gain: c.gain, invested: c.invested, taken: c.redeemed, value: c.current_value, invLabel: 'Invested (new money)', takenLabel: 'Redeemed as cash' };
    if (view === 'all') return {
      two: true, stats: allStats,
      series: [{ label: 'Current value', data: T.map((p) => p.value), colorVar: '--series-1' }, { label: 'Amount invested', data: T.map((p) => p.invested), colorVar: '--series-2' }],
      note: <><Sw v="--series-1" />Current value {inr(c.current_value)} {NB} <Sw v="--series-2" />Amount invested {inr(c.invested)}. The gap between the lines is your profit or loss{c.redeemed ? '; cash you redeemed stays counted in the value line' : ''}.</>,
    };
    if (view === '__cmp') {
      const names = I.map((i) => i.institution).slice(0, 8);
      return { two: false, stats: allStats,
        series: names.map((n, k) => { const m = byMonth(data.institution_timelines[n]); return { label: n, data: T.map((p) => (m[p.month] ? m[p.month].allocated : 0)), colorVar: '--series-' + (k + 1) }; }),
        note: <>{names.map((n, k) => <span key={n}>{k > 0 && <>{' '}{NB}{' '}</>}<Sw v={'--series-' + (k + 1)} />{n}</span>)}. Money allocated to each institution over time (invested minus what was switched out).</> };
    }
    const rows = fund ? data.fund_timelines[fund] : data.institution_timelines[view], m = byMonth(rows), last = rows[rows.length - 1];
    const series = [{ label: 'Current value', data: T.map((p) => (m[p.month] ? m[p.month].value : 0)), colorVar: '--series-1' },
      { label: 'Money put in', data: T.map((p) => (m[p.month] ? m[p.month].invested : 0)), colorVar: '--series-2' }];
    if (fund) {
      const F = data.funds.find((f) => f.fund === fund);
      return { two: true, series, stats: { scope: trunc(fund, 40), gain: F.gain, invested: F.invested, taken: F.redeemed, value: F.current_value, invLabel: 'Money put in', takenLabel: 'Taken out' },
        note: <><Sw v="--series-1" />{fund}: worth {inr(last.value)} {NB} <Sw v="--series-2" />Money put in {inr(last.invested)} (for a single fund, switches in and out count as money moving). The gap is this fund's profit or loss.</> };
    }
    const I1 = I.find((i) => i.institution === view);
    return { two: true, series, stats: { scope: view, gain: last.value - last.invested, invested: last.invested, taken: last.value - I1.current_value, value: I1.current_value, invLabel: 'Money put in', takenLabel: 'Taken out' },
      note: <><Sw v="--series-1" />{view}: worth {inr(last.value)} {NB} <Sw v="--series-2" />Money put in {inr(last.invested)} (a switch from another institution counts as money in; value includes cash and switches out). The gap is this institution's profit or loss.</> };
  }, [data, view, fund]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---- the bar charts: institutions, or the funds of the chosen institution / the one chosen fund ----
  const bars = useMemo(() => {
    let rows;
    if (!isInst) rows = Ib.map((i) => ({ name: i.institution, alloc: i.net_invested, gain: i.gain, share: i.share_pct }));
    else {
      let f2 = fundsIn(data, view); if (fund) f2 = f2.filter((f) => f.fund === fund);
      const al = f2.map((f) => Math.max(0, f.invested - f.switched_out)), tot = al.reduce((x, y) => x + y, 0) || 1;
      rows = f2.map((f, k) => ({ name: f.fund, alloc: al[k], gain: f.gain, share: Math.round(al[k] / tot * 1000) / 10 }));
    }
    const what = !isInst ? 'institution' : 'fund', where = !isInst ? '' : fund ? ': ' + trunc(fund, 40) : ' (' + view + ')';
    return { rows, h: 60 + 38 * rows.length, titleB: 'Where the money went: invested by ' + what + where, titleG: 'Profit / loss by ' + what + where };
  }, [data, view, fund, isInst, Ib]);

  // ---- build / rebuild the charts. Each effect destroys its chart when its inputs change or the tab goes away ----
  useEffect(() => { chartA.current = makeLineChart(cA.current, T.map((p) => p.month), spec.series, spec.two); return () => { chartA.current.destroy(); chartA.current = null; }; }, [spec, level]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { [chartB.current, chartG.current] = makeBarCharts(cB.current, cG.current, bars.rows); return () => { chartB.current.destroy(); chartG.current.destroy(); chartB.current = chartG.current = null; }; }, [bars, level]);
  useEffect(() => {
    if (!gtOn) return undefined;
    chartM.current = makeMoreChart(cM.current, gt, data, Ib);
    return () => { chartM.current.destroy(); chartM.current = null; };
  }, [gtOn, gt, data, level, Ib]);
  // while a tab (or the default set of graphs) was hidden its charts had no size: measure again when it comes back
  useEffect(() => { [chartA, chartB, chartG, chartM].forEach((r) => { if (r.current) try { r.current.resize(); } catch (e) { /* ignore */ } }); }, [active, gtOn]);

  const st = spec.stats, p = st.invested ? st.gain / st.invested * 100 : 0;
  const scope = view === 'all' ? 'All institutions combined' : view === '__cmp' ? 'Compare institutions' : fund ? fund : 'All funds of ' + view;
  const tag = allish ? (gt === 'default' ? '' : '_' + gt) : '_' + (fund || view).replace(/[^A-Za-z0-9 _-]/g, '').trim().replace(/\s+/g, '_').slice(0, 60);
  const exp = (kind) => exportCharts(kind, { root: root.current, lineChart: chartA.current, scope, tag, asOf: data.as_of });
  const anyLive = fs.some((f) => f.active_sips > 0);
  const fundOptions = [...(fs.length > 1 ? [{ value: '', text: 'All funds of ' + view, live: anyLive }] : []), ...fs.map((f) => ({ value: f.fund, text: f.fund, live: f.active_sips > 0 }))];

  return (
    <div className="card" ref={root}>
      <div className="bar" style={{ justifyContent: 'space-between', alignItems: 'baseline', marginTop: 0 }}><h2 style={{ margin: 0 }}>Charts</h2><UpdatedLine data={data} /></div>
      <div className="stats" id="tl_stats">
        <div className="stat"><div className={'v ' + cls(st.gain)}>{sgn(st.gain)}</div><div className="k">{st.scope} profit / loss ({p >= 0 ? '+' : '−'}{Math.abs(p).toFixed(1)}%)</div></div>
        <div className="stat"><div className="v">{inr(st.invested)}</div><div className="k">{st.invLabel}</div></div>
        {st.taken ? <div className="stat"><div className="v">{inr(st.taken)}</div><div className="k">{st.takenLabel}</div></div> : null}
        <div className="stat"><div className="v">{inr(st.value)}</div><div className="k">Current value</div></div>
      </div>
      <div className="bar">
        <label>Show <select id="tl_view" value={view} onChange={(e) => { setV(e.target.value); setFundSel(''); }}>
          <option value="all">All institutions combined</option>
          {I.map((i) => <option key={i.institution} value={i.institution}>{i.institution}</option>)}
          {I.length > 1 && <option value="__cmp">Compare institutions (money allocated)</option>}</select></label>
        {isInst && <label id="tl_fund_wrap">Fund<FundPicker id="tl_fund" options={fundOptions} value={fund} onChange={setFundSel} /></label>}
        {allish && <label id="gt_wrap">Graph
          <select id="gt" value={gt} onChange={(e) => setGt(e.target.value)}><option value="default">Default: line + bars</option><option value="donut">Doughnut: share of money allocated</option><option value="pie">Pie: share of current value</option><option value="area">Stacked area: allocated money over time</option><option value="column">Columns: money put in vs current value</option><option value="line">Lines: current value over time, by institution</option></select></label>}
        <span style={{ flex: 1 }}></span>
        <button onClick={() => exp('png')} title="One picture of the three charts, for what is selected">Download charts (PNG)</button><button onClick={() => exp('pdf')}>Download charts (PDF)</button></div>
      {/* the default set (line + two bar charts); hidden, not removed, while one extra graph is chosen */}
      <div id="std" style={{ display: gtOn ? 'none' : '' }}>
        <h3>Invested vs current value over time</h3><p className="legend-note">{spec.note}</p>
        <div className="chartbox" style={{ height: 300 }}><canvas ref={cA}></canvas></div>
        <h3>{bars.titleB}</h3><p className="legend-note">Bar length is the amount currently allocated (invested minus what was switched out); the percentage is the share of the total.</p>
        <div className="chartbox" style={{ height: bars.h }}><canvas ref={cB}></canvas></div>
        <h3>{bars.titleG}</h3><p className="legend-note"><Sw v="--gain" />Profit {NB} <Sw v="--loss" />Loss</p>
        <div className="chartbox" style={{ height: bars.h }}><canvas ref={cG}></canvas></div>
      </div>
      <div id="more" style={{ display: gtOn ? '' : 'none' }}>
        <h3>{GT_TITLE[gt]}</h3>
        <div className="chartbox" style={{ height: 380 }}><canvas ref={cM}></canvas></div>
      </div>
      <h3>By institution (table)</h3>
      <Tw><table><thead><tr><th>Institution</th><th>SIPs</th><th>Allocated</th><th>Share</th><th>Redeemed</th><th>Switched in</th><th>Switched out</th><th>Current value</th><th>Gain / loss</th><th>XIRR</th></tr></thead><tbody>
        {I.map((i) => <tr key={i.institution}><td>{i.institution}</td><td>{i.sips}</td><td>{inr(i.net_invested)}</td><td>{i.share_pct}%</td>
          <td>{i.cash_redeemed ? inr(i.cash_redeemed) : '–'}</td><td>{i.switched_in ? inr(i.switched_in) : '–'}</td><td>{i.switched_out ? inr(i.switched_out) : '–'}</td>
          <td>{inr(i.current_value)}</td><td className={cls(i.gain)}>{sgn(i.gain)}</td><td>{i.xirr_pct === null ? '–' : i.xirr_pct + '%'}</td></tr>)}
      </tbody></table></Tw>
    </div>
  );
}
