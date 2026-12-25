// Brightness: 0 = Bright ... 100 = Dark, any shade of grey in between. A port of applyLevel() from the head of the old classic page (retired in V69).
// The level is stored under the same key ('sip-level') as the old classic page (retired in V69), so both pages always show the same brightness.
// Colours are applied as CSS variables (--surface, --text, ...) on the page root; styles.css uses those variables.
const LIGHT = { surface: '#ffffff', text: '#191919', 'text-2': '#666666', border: '#dddddd', grid: '#e6e6e6', btn: '#f5f5f5',
  'series-1': '#257de0', 'series-2': '#f47230', 'series-3': '#00b894', 'series-4': '#f2a600', 'series-5': '#ee7fac', 'series-6': '#008a17', 'series-7': '#6a4ce2', 'series-8': '#ec4647',
  loss: '#ec4647', gain: '#257de0', 'neg-text': '#c0272a', 'pos-text': '#1757ac' };
const DARK = { surface: '#191919', text: '#efefef', 'text-2': '#9c9c9c', border: '#3a3a3a', grid: '#333333', btn: '#2a2a2a',
  'series-1': '#338ced', 'series-2': '#e76624', 'series-3': '#00a888', 'series-4': '#d28e05', 'series-5': '#e24d8b', 'series-6': '#0aac23', 'series-7': '#9887ef', 'series-8': '#eb6263',
  loss: '#eb6263', gain: '#338ced', 'neg-text': '#f08587', 'pos-text': '#6aabf1' };

// hex colour helpers: to [r,g,b], blend two colours, luminance and contrast ratio (used to keep text readable)
const rgb = (c) => [1, 3, 5].map((k) => parseInt(c.slice(k, k + 2), 16));
const mix = (a, b, t) => '#' + rgb(a).map((x, k) => Math.round(x + (rgb(b)[k] - x) * t).toString(16).padStart(2, '0')).join('');
const lum = (c) => {
  const [r, g, b] = rgb(c).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };

export function applyLevel(level) {
  const t = level / 100, root = document.documentElement, v = {};
  v.surface = mix(LIGHT.surface, DARK.surface, t);
  const set = contrast(v.surface, LIGHT.text) >= contrast(v.surface, DARK.text) ? LIGHT : DARK;   // the set that reads better here
  // text follows the background: near-black on bright, near-white on dark, a grey in between (never below 4.5:1 contrast)
  let tx = mix(LIGHT.text, DARK.text, t);
  for (let i = 0; i < 40 && contrast(v.surface, tx) < 4.5; i++) tx = mix(tx, set.text, 0.1);
  v.text = tx;
  if (level <= 0 || level >= 100) {
    for (const k of ['border', 'grid', 'btn', 'text-2']) v[k] = set[k];
    v.text = set.text;
  } else {   // greys drawn between the background and the text colour, boosted mid-way so lines and muted text stay readable
    const mid = 1 - Math.abs(2 * t - 1);
    v.border = mix(v.surface, v.text, 0.16 + 0.12 * mid);
    v.grid = mix(v.surface, v.text, 0.12 + 0.06 * mid);
    v.btn = mix(v.surface, v.text, 0.06 + 0.04 * mid);
    v['text-2'] = mix(v.surface, v.text, 0.64 + 0.26 * mid);
  }
  for (const k in LIGHT) if (!(k in v)) v[k] = set[k];   // series and status colours
  for (const k in v) root.style.setProperty('--' + k, v[k]);
  root.dataset.theme = set === DARK ? 'dark' : 'light';
}

export function savedLevel() {
  try {
    const s = localStorage.getItem('sip-level');
    if (s !== null && s !== '') return Math.min(100, Math.max(0, +s || 0));
  } catch (e) { /* storage blocked: use Bright */ }
  return 0;
}

export function saveLevel(level) {
  try { localStorage.setItem('sip-level', String(level)); } catch (e) { /* ignore */ }
}
