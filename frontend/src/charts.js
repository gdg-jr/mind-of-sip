// Helpers for the Charts tab (Chart.js). No React here. They follow drawCharts() of the old classic page (retired in V69) (app/static/index.html).
import Chart from 'chart.js/auto';
import { inr, sgn, short } from './format.js';

// Reads a colour from the CSS variables that the brightness slider sets (so the charts follow Bright / Dark)
export const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
// Shorten long fund names for chart labels
export const trunc = (s, n) => (s.length > n ? s.slice(0, n - 1) + '…' : s);
export const phone = () => innerWidth < 700;            // narrow screens get smaller labels and extra room for the value text

// Chart.js defaults (font and text colour) are global, so they are set again before every chart is built, with the current colours
export function initDefaults() {
  Chart.defaults.font.family = 'system-ui, sans-serif'; Chart.defaults.color = css('--text-2');
}

// Plugin 1: the value text at the end of each bar (e.g. "₹3,00,000 · 41%"). A loss bar has its text on the other side.
export const valueLabels = {
  id: 'valueLabels',
  afterDatasetsDraw(chart, args, opts) {
    const { ctx } = chart; ctx.save();
    ctx.font = '12px system-ui, sans-serif'; ctx.fillStyle = css('--text'); ctx.textBaseline = 'middle';
    chart.getDatasetMeta(0).data.forEach((bar, i) => {
      const v = chart.data.datasets[0].data[i];
      const text = opts.format(v, i);
      if (v < 0 && phone()) { ctx.textAlign = 'left'; ctx.fillText(text, bar.base + 6, bar.y); }   // phones: no room left of a long loss bar
      else if (v < 0) { ctx.textAlign = 'right'; ctx.fillText(text, bar.x - 6, bar.y); }
      else { ctx.textAlign = 'left'; ctx.fillText(text, bar.x + 6, bar.y); }
    });
    ctx.restore();
  },
};
// Plugin 2: a dashed vertical guide line under the cursor on the line chart
export const crosshair = {
  id: 'crosshair',
  afterDatasetsDraw(chart) {
    const a = chart.getActiveElements(); if (!a.length) return;
    const x = a[0].element.x, { top, bottom } = chart.chartArea, { ctx } = chart;
    ctx.save(); ctx.strokeStyle = css('--text-2'); ctx.lineWidth = 1; ctx.setLineDash([3, 3]);
    ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, bottom); ctx.stroke(); ctx.restore();
  },
};

// one line of the time chart
const lineDs = (label, data, color) => ({ label, data, borderColor: color, backgroundColor: color, borderWidth: 2, pointRadius: 0,
  pointHoverRadius: 5, pointHoverBorderColor: css('--surface'), pointHoverBorderWidth: 2 });

// The "invested vs value over time" line chart. series = [{label, data, colorVar}]; 'two' = it shows value and invested, so the tooltip also
// gives the gap between them (not wanted when comparing institutions).
export function makeLineChart(canvas, labels, series, two) {
  initDefaults();
  return new Chart(canvas, {
    type: 'line',
    data: { labels, datasets: series.map((s) => lineDs(s.label, s.data, css(s.colorVar))) },
    options: { responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
      plugins: { legend: { display: false }, tooltip: { callbacks: {
        label: (x) => `${x.dataset.label}: ${inr(x.parsed.y)}`,
        footer: (items) => (two && items.length === 2 ? 'Gain / loss: ' + sgn(items[0].parsed.y - items[1].parsed.y) : '') } } },
      scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 8 } },
        y: { grid: { color: css('--grid') }, border: { display: false }, ticks: { callback: short }, beginAtZero: true } } },
    plugins: [crosshair],
  });
}

// The two horizontal bar charts (money allocated, profit / loss). rows = [{name, alloc, gain, share}]
const barOpts = (fmt, tipFmt) => ({
  indexAxis: 'y', responsive: true, maintainAspectRatio: false, layout: { padding: { right: phone() ? 120 : 8 } },   // room for the value label on a phone
  plugins: { legend: { display: false }, valueLabels: { format: fmt }, tooltip: { callbacks: { label: tipFmt } } },
  scales: { x: { grid: { color: css('--grid') }, border: { display: false }, ticks: { callback: short }, grace: phone() ? '60%' : '30%' },
    y: { grid: { display: false }, ticks: { autoSkip: false, callback(v) { return trunc(this.getLabelForValue(v), phone() ? 15 : 28); } } } },
});
export function makeBarCharts(canvasB, canvasG, rows) {
  initDefaults();
  const bs = [...rows].sort((x, y) => y.alloc - x.alloc), gs = [...rows].sort((x, y) => y.gain - x.gain);
  const cb = new Chart(canvasB, {
    type: 'bar',
    data: { labels: bs.map((i) => i.name), datasets: [{ data: bs.map((i) => i.alloc), backgroundColor: css('--series-1'), borderRadius: 4, borderSkipped: 'start', barPercentage: 0.6 }] },
    options: barOpts((v, k) => `${inr(v)} · ${bs[k].share}%`, (x) => `Allocated: ${inr(x.parsed.x)} (${bs[x.dataIndex].share}%)`),
    plugins: [valueLabels],
  });
  const cg = new Chart(canvasG, {   // the sign decides the colour
    type: 'bar',
    data: { labels: gs.map((i) => i.name), datasets: [{ data: gs.map((i) => i.gain), backgroundColor: gs.map((i) => (i.gain >= 0 ? css('--gain') : css('--loss'))), borderRadius: 4, borderSkipped: 'start', barPercentage: 0.6 }] },
    options: barOpts((v) => sgn(v), (x) => `Gain / loss: ${sgn(x.parsed.x)}`),
    plugins: [valueLabels],
  });
  return [cb, cg];
}

// The extra graph types (doughnut, pie, stacked area, columns, lines by institution), offered for the whole portfolio.
// Ib = institutions biggest-first, I = as the server sent them, T = the month timeline.
export const GT_TITLE = { donut: 'Share of money allocated, by institution (doughnut)', pie: 'Share of current value, by institution (pie)',
  area: 'Money allocated over time, stacked by institution (area)', column: 'Money put in vs current value, by institution (columns)',
  line: 'Current value over time, by institution (lines)' };
export function makeMoreChart(canvas, t, data, Ib) {
  initDefaults();
  const I = data.institutions, T = data.timeline, text = css('--text-2'), grid = css('--grid');
  const col = (k) => css('--series-' + (k % 8 + 1));
  const top = Ib.slice(0, 8), byM = (n) => Object.fromEntries(data.institution_timelines[n].map((p) => [p.month, p]));
  const base = { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: true, position: 'bottom', labels: { boxWidth: 12, color: text } } } };
  let cfg;
  if (t === 'donut' || t === 'pie') {
    let rows = t === 'donut' ? Ib.map((i) => [i.institution, i.net_invested]) : [...I].sort((x, y) => y.current_value - x.current_value).map((i) => [i.institution, i.current_value]);
    if (rows.length > 8) { const rest = rows.slice(7).reduce((a2, r) => a2 + r[1], 0); rows = [...rows.slice(0, 7), ['Other', rest]]; }   // more than 8 slices: the small ones join as 'Other'
    const tot = rows.reduce((a2, r) => a2 + r[1], 0) || 1;
    cfg = { type: t === 'donut' ? 'doughnut' : 'pie', data: { labels: rows.map((r) => r[0]), datasets: [{ data: rows.map((r) => r[1]), backgroundColor: rows.map((r, k) => col(k)), borderColor: css('--surface'), borderWidth: 2 }] },
      options: { ...base, plugins: { ...base.plugins, tooltip: { callbacks: { label: (x) => `${x.label}: ${inr(x.parsed)} (${(x.parsed / tot * 100).toFixed(1)}%)` } } } } };
  } else if (t === 'column') {
    cfg = { type: 'bar', data: { labels: Ib.map((i) => i.institution), datasets: [
      { label: 'Money put in', data: Ib.map((i) => i.invested), backgroundColor: css('--series-2'), borderRadius: 4 },
      { label: 'Current value', data: Ib.map((i) => i.current_value), backgroundColor: css('--series-1'), borderRadius: 4 }] },
    options: { ...base, plugins: { ...base.plugins, tooltip: { callbacks: { label: (x) => `${x.dataset.label}: ${inr(x.parsed.y)}` } } },
      scales: { x: { grid: { display: false }, ticks: { callback(v2) { return trunc(this.getLabelForValue(v2), phone() ? 10 : 18); } } }, y: { grid: { color: grid }, border: { display: false }, ticks: { callback: short }, beginAtZero: true } } } };
  } else {   // area (stacked, allocated money) or line (value) over time, one series per institution
    const area = t === 'area', field = area ? 'allocated' : 'value';
    cfg = { type: 'line', data: { labels: T.map((p) => p.month), datasets: top.map((i, k) => { const m = byM(i.institution);
      return { label: i.institution, data: T.map((p) => (m[p.month] ? m[p.month][field] : 0)), borderColor: col(k), backgroundColor: col(k), fill: area, borderWidth: area ? 1 : 2, pointRadius: 0, pointHoverRadius: 4 }; }) },
    options: { ...base, interaction: { mode: 'index', intersect: false },
      plugins: { ...base.plugins, tooltip: { callbacks: { label: (x) => `${x.dataset.label}: ${inr(x.parsed.y)}` } } },
      scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 8 } }, y: { stacked: area, grid: { color: grid }, border: { display: false }, ticks: { callback: short }, beginAtZero: true } } } };
  }
  return new Chart(canvas, cfg);
}
