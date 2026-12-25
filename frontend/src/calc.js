// Pure helpers for the calculation results (no React): the View rules, row order, the wording of statuses and the Heads-up alerts.
// They follow the old classic page (retired in V69) (app/static/index.html) line by line so both pages say the same thing.
import { inr, fmtDay } from './format.js';
import { todayStr } from './entries.js';

// ---------- the View (All institutions / one institution / one fund) ----------
export const fundsIn = (data, inst) => data.funds.filter((f) => f.institution === inst);
// After a refresh the old choice may no longer exist; this returns a View that does. A single-fund institution selects its fund by itself.
export function fixView(v, data) {
  let { inst, fund } = v;
  if (inst !== 'all' && !data.institutions.some((i) => i.institution === inst)) { inst = 'all'; fund = ''; }
  if (inst === 'all') return { inst, fund: '' };
  const fs = fundsIn(data, inst);
  if (fs.length === 1) fund = String(fs[0].scheme_code);
  else if (fund && !fs.some((f) => String(f.scheme_code) === fund)) fund = '';
  return { inst, fund };
}
// The row numbers ('row') that the chosen View shows; null means all rows
export function viewRows(data, v) {
  if (v.inst === 'all') return null;
  return (v.fund ? data.funds.filter((f) => String(f.scheme_code) === v.fund) : fundsIn(data, v.inst)).flatMap((f) => f.rows);
}

// ---------- row order ----------
// The saved order of row ids, made complete: ids that no longer exist drop out, new ids go to the end. Done on ALL rows, even when only
// some are shown, so choosing a smaller View and going back never loses the order you arranged.
export const fullOrder = (order, data) => {
  const all = data.sips.map((r) => r.id);
  return order.filter((id) => all.includes(id)).concat(all.filter((id) => !order.includes(id)));
};
export const inOrder = (rows, order) => [...rows].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));

// ---------- wording ----------
// Status text for a results row: one-time rows read 'Switch-in' or 'Lumpsum' (is_switch_in comes from calc.py), then Paused / Active SIP / Stopped.
export const stat = (x) => (x.kind === 'lumpsum' ? (x.is_switch_in ? 'Switch-in' : 'Lumpsum') + ' (one-time)'
  : (x.paused ? 'Paused' + (x.pause_to ? ' until ' + x.pause_to : ' (until resumed)') : x.active_sip ? 'Active SIP' : 'Stopped')) +
  (x.status === 'Fully redeemed' ? ' · fully redeemed' : '');
export const typeLabel = { buy: 'Buy', switch_in: 'Switch in', redeem: 'Redeem', switch_out: 'Switch out' };
export const PERF_COLS = [['d1', 'Last 24 hours'], ['w1', '1 week'], ['m1', '1 month'], ['m6', '6 months'], ['y1', '1 year']];

// ---------- the Heads-up strip ----------
const addDaysISO = (iso, n) => { const d = new Date(iso + 'T00:00:00'); d.setDate(d.getDate() + n); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const daysTo = (a, b) => Math.round((new Date(b + 'T00:00:00') - new Date(a + 'T00:00:00')) / 864e5);
const whenTxt = (t, d) => { const n = daysTo(t, d); return n === 0 ? 'today' : n === 1 ? 'tomorrow' : n === -1 ? 'yesterday' : n < 0 ? (-n) + ' days ago' : 'in ' + n + ' days'; };
// The alerts for today's date t, most urgent kind first (k: 0 SIP due, 1 pause ends, 2 SIP ends, 3 stale NAV).
// Each is {k, d, bold, rest}: the bold lead-in and the rest of the line.
export function alertList(data, t = todayStr()) {
  const out = [], nm = (s) => s.matched_fund || s.fund_input;
  for (const s of data.sips || []) {
    if (s.error) continue;
    if (s.active_sip && s.next_sip_date && s.next_sip_date >= addDaysISO(t, -5) && s.next_sip_date <= addDaysISO(t, 7))
      out.push({ k: 0, d: s.next_sip_date, bold: `SIP due ${whenTxt(t, s.next_sip_date)}`, rest: ` (${fmtDay(s.next_sip_date)}): ${nm(s)}, ${inr(s.sip_amount)}` });
    if (s.paused && s.pause_to && s.pause_to >= t && s.pause_to <= addDaysISO(t, 7))
      out.push({ k: 1, d: s.pause_to, bold: `Pause ends ${whenTxt(t, s.pause_to)}`, rest: ` (${fmtDay(s.pause_to)}): ${nm(s)} starts again` });
    if (s.active_sip && s.end_date && s.end_date >= t && s.end_date <= addDaysISO(t, 30))
      out.push({ k: 2, d: s.end_date, bold: `SIP ends ${whenTxt(t, s.end_date)}`, rest: ` (${fmtDay(s.end_date)}): ${nm(s)}` });
    if (s.units > 0 && s.latest_nav_date && s.latest_nav_date < addDaysISO(t, -7))
      out.push({ k: 3, d: s.latest_nav_date, bold: `NAV not updated since ${fmtDay(s.latest_nav_date)}`, rest: `: ${nm(s)}. The fund may be merged or closed; its value uses that old NAV` });
  }
  return out.sort((a, b) => a.k - b.k || a.d.localeCompare(b.d));
}
