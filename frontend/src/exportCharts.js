// Download the visible charts as one picture (PNG) or a PDF, exactly as selected on screen: a title, the headline numbers, then each chart.
// It draws everything onto one big canvas (at the screen's pixel density) and either saves that or sends it to /api/charts-pdf.
import { css } from './charts.js';
import { ist, download } from './format.js';

// root = the Charts tab element; lineChart = the Chart.js time chart (its legend is drawn by hand because the on-screen legend is HTML);
// scope = the heading text ("All institutions combined" ...); tag = the file-name suffix for the chosen View; asOf = the results' time
export async function exportCharts(kind, { root, lineChart, scope, tag, asOf }) {
  if (!root || !lineChart) return;
  // only the graphs on screen (the default line + bars, or the one chosen graph); each has its title (and note) just above it
  const boxes = [...root.querySelectorAll('.chartbox')].filter((bx) => bx.offsetParent !== null);
  const titles = boxes.map((bx) => (bx.previousElementSibling && bx.previousElementSibling.tagName === 'P' ? bx.previousElementSibling.previousElementSibling : bx.previousElementSibling));
  if (!boxes.length) return;
  // pixel density measured on a graph that is on screen (a hidden one reports no width)
  const c0 = boxes[0].querySelector('canvas'), dpr = (c0.clientWidth > 0 && c0.width / c0.clientWidth) || window.devicePixelRatio || 1, pad = 20 * dpr;
  const stats = [...root.querySelectorAll('#tl_stats .stat')].map((x) => x.querySelector('.v').textContent + '  ' + x.querySelector('.k').textContent).join('     ');
  const W = Math.max(...boxes.map((bx) => bx.querySelector('canvas').width)) + 2 * pad;
  const fs = 14 * dpr;
  let H = pad + 26 * dpr + 20 * dpr + 24 * dpr + 6 * dpr;
  boxes.forEach((bx, k) => { H += 30 * dpr + (k === 0 ? 22 * dpr : 0) + bx.querySelector('canvas').height + 10 * dpr; });
  const cv = document.createElement('canvas'); cv.width = Math.ceil(W); cv.height = Math.ceil(H + pad);
  if (!(cv.width > 0 && cv.height > 0 && cv.width * cv.height < 120e6)) { alert('The charts are too large to export at this browser zoom. Zoom out a little and try again.'); return; }
  const x = cv.getContext('2d'); x.fillStyle = css('--surface'); x.fillRect(0, 0, cv.width, cv.height);
  x.textBaseline = 'top'; x.fillStyle = css('--text'); x.font = `600 ${20 * dpr}px system-ui, sans-serif`; x.fillText('SIP charts: ' + scope, pad, pad);
  let y = pad + 28 * dpr;
  x.font = `${12 * dpr}px system-ui, sans-serif`; x.fillStyle = css('--text-2');
  x.fillText('Last updated ' + ist(asOf), pad, y); y += 20 * dpr;
  x.fillStyle = css('--text'); x.font = `${fs}px system-ui, sans-serif`; x.fillText(stats, pad, y); y += 30 * dpr;
  boxes.forEach((bx, k) => {
    x.fillStyle = css('--text'); x.font = `600 ${fs}px system-ui, sans-serif`; x.fillText(titles[k].textContent, pad, y); y += 24 * dpr;
    if (bx.querySelector('canvas') === lineChart.canvas) {   // legend of the line chart (the other graphs carry their own)
      let lx = pad;
      lineChart.data.datasets.forEach((d) => { x.fillStyle = d.borderColor; x.fillRect(lx, y + 2 * dpr, 12 * dpr, 12 * dpr); x.fillStyle = css('--text-2'); x.font = `${12 * dpr}px system-ui, sans-serif`;
        x.fillText(d.label, lx + 18 * dpr, y); lx += 30 * dpr + x.measureText(d.label).width + 16 * dpr; });
      y += 22 * dpr;
    }
    const c = bx.querySelector('canvas'); x.drawImage(c, pad, y); y += c.height + 16 * dpr;
  });
  let blob;
  if (kind === 'png') blob = await new Promise((res) => cv.toBlob(res, 'image/png'));
  else {
    const r = await fetch('/api/charts-pdf', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ image: cv.toDataURL('image/png'), width: cv.width, height: cv.height }) });
    if (!r.ok) { alert('Export failed: ' + (await r.text())); return; }
    blob = await r.blob();
  }
  download(blob, 'sip_charts' + tag + '.' + kind);
}
