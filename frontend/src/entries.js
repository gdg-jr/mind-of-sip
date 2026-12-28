// The SIP list ("entries") and the rules about it, ported from the old classic page (retired in V69) (app/static/index.html). Plain functions, no React here,
// so the same rules can be tested on their own. The list is saved in this browser under the SAME keys as the old classic page (retired in V69)
// ('sip-entries'), so a list made on one page shows on the other.
//
// An entry: {id, kind: 'sip' | 'lumpsum', fund_name, start_year, start_month, day_of_month, amount, end_date,
//            redemptions: [{date, amount, switch_to}], pauses: [{paused_from, resume_on, months}], switched_from}
// kind 'lumpsum' WITH switched_from = a Switch-in; WITHOUT it = a plain Lumpsum (one investment on one date).

export const KEY = 'sip-entries';

// ---------- dates ----------
const pad2 = (n) => String(n).padStart(2, '0');
export const todayStr = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10); // your local date
// iso date + n months; the day is clamped to the end of a shorter month (31 Jan + 1 month = 28/29 Feb)
export function addMonthsISO(iso, n) {
  const [y, m, d] = iso.split('-').map(Number), t = m - 1 + n, ny = y + Math.floor(t / 12), nm = t % 12;
  const last = new Date(ny, nm + 1, 0).getDate();
  return `${ny}-${pad2(nm + 1)}-${pad2(Math.min(d, last))}`;
}

// ---------- what kind / state an entry is in ----------
export const isSwitchIn = (e) => e.kind === 'lumpsum' && !!e.switched_from;
export const isLump = (e) => e.kind === 'lumpsum' && !e.switched_from;
export const lumpDate = (e) => `${e.start_year}-${pad2(e.start_month)}-${pad2(e.day_of_month)}`; // the day the lumpsum was invested
export const pausedNow = (e) => (e.pauses || []).some((p) => p.paused_from <= todayStr() && (!p.resume_on || todayStr() < p.resume_on));
export const isStopped = (e) => !!e.end_date && e.end_date < todayStr();
export const isActive = (e) => e.kind === 'sip' && !isStopped(e) && !pausedNow(e);
// the pause that is open now (or still to come without a resume date): the one Resume works on
export const openPause = (e) => [...(e.pauses || [])].reverse().find((p) => !p.resume_on || (p.paused_from <= todayStr() && todayStr() < p.resume_on));
// the pause that is running today, if any (what the End date column shows as 'Paused')
export const livePause = (e) => (e.pauses || []).find((x) => x.paused_from <= todayStr() && (!x.resume_on || todayStr() < x.resume_on));
export const pausedTip = (e, p) =>
  (p.resume_on ? `Paused from ${p.paused_from}. Instalments start again on ${p.resume_on} (automatic, no action needed).`
               : `Paused from ${p.paused_from}. Manual resume required: use Actions, then Resume.`) + (e.end_date ? ' The SIP ends on ' + e.end_date + '.' : '');

// Which entries each 'Remove all ...' button removes
export const groupPick = {
  all: () => true,
  active: (e) => e.kind === 'sip' && !e.end_date,
  dormant: (e) => e.kind === 'lumpsum' || !!e.end_date,
};

let seq = 0;
export const newId = () => 'n' + Date.now().toString(36) + (++seq) + Math.random().toString(36).slice(2, 5);
export const byId = (list, id) => list.find((e) => e.id === id);
export const nameOf = (list, id) => { const e = byId(list, id); return e ? e.fund_name : '?'; };

// active SIPs first, then by fund name, then by start date (sorts a copy)
export function sorted(list) {
  return [...list].sort((a, b) => (isActive(b) - isActive(a)) || a.fund_name.toLowerCase().localeCompare(b.fund_name.toLowerCase()) ||
    (a.start_year * 100 + a.start_month) - (b.start_year * 100 + b.start_month));
}

// ---------- saving / loading in this browser ----------
export function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || 'null');
    if (Array.isArray(s) && s.every((e) => e && typeof e.id === 'string' && typeof e.fund_name === 'string')) return s;
  } catch (e) { /* unreadable: start with an empty list */ }
  return [];
}
export function save(list) { try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) { /* private mode: the list just is not kept */ } }

// ---------- the changes. Each takes the current list and returns {list} (changed copy) or {error: 'text'} ----------
// They work on a deep copy, so React always sees a new list and the old one is never touched.
const copy = (list) => JSON.parse(JSON.stringify(list));

// Add SIP: the old classic page (retired in V69) adds the row as typed (the server checks it when you Calculate)
export function addSip(list, f) {
  const l = copy(list);
  l.push({ id: newId(), kind: 'sip', redemptions: [], pauses: [], switched_from: null,
    fund_name: f.name, start_year: +f.year, start_month: +f.month, day_of_month: +f.day, amount: +f.amount, end_date: f.end || null });
  return { list: l };
}

// Add Lumpsum: one investment on the date given; checks the form first so a bad date never reaches the calculation
export function addLump(list, f) {
  const name = f.name.trim(), y = +f.year, m = +f.month, d = +f.day, a = +f.amount;
  if (!name) return { error: 'Enter the fund name.' };
  if (!(y >= 1990 && y <= 2100)) return { error: 'Enter a start year between 1990 and 2100.' };
  // JavaScript rolls an impossible day over into the next month (31 Feb becomes 3 Mar), so a different month means the day does not exist
  const dt = new Date(y, m - 1, d);
  if (!(d >= 1) || dt.getMonth() !== m - 1) return { error: 'That day does not exist in that month. Check the day of the month.' };
  if (!(a > 0)) return { error: 'Enter an amount above zero.' };
  if (`${y}-${pad2(m)}-${pad2(d)}` > todayStr()) return { error: 'That date is in the future. A lumpsum must already have been invested.' };
  const l = copy(list);
  l.push({ id: newId(), kind: 'lumpsum', redemptions: [], pauses: [], switched_from: null,
    fund_name: name, start_year: y, start_month: m, day_of_month: d, amount: a, end_date: null });
  return { list: l };
}

// Edit panel 'Save'. v = the panel's fields as text.
export function applyEdit(list, id, v) {
  const l = copy(list), e = byId(l, id), name = (v.name || '').trim();
  if (!name) return { error: 'Enter the fund name.' };
  if (isLump(e)) {
    const a = +v.amount; if (!v.date) return { error: 'Pick the date of the investment.' };
    if (!(a > 0)) return { error: 'Enter an amount above zero.' };
    if (v.date > todayStr()) return { error: 'That date is in the future. A lumpsum must already have been invested.' };
    const [y, m, dd] = v.date.split('-').map(Number);
    Object.assign(e, { fund_name: name, start_year: y, start_month: m, day_of_month: dd, amount: a });
  } else if (isSwitchIn(e)) {
    if (!v.date) return { error: 'Pick the switch date.' };
    const a = (v.amount || '').trim(); if (a !== '' && !(+a > 0)) return { error: 'Enter an amount above zero, or leave it blank for the entire holding.' };
    const [y, m, dd] = v.date.split('-').map(Number), src = byId(l, e.switched_from), red = src && src.redemptions.find((r) => r.switch_to === e.id);
    Object.assign(e, { fund_name: name, start_year: y, start_month: m, day_of_month: dd });
    // the date and amount belong to the switch OUT of the source fund, so they change there as well
    if (red) { red.date = v.date; red.amount = a === '' ? null : +a; src.redemptions.sort((p, q) => p.date.localeCompare(q.date)); }
  } else {
    const y = +v.year, m = +v.month, d = +v.day, a = +v.amount;
    if (!(y >= 1990 && y <= 2100)) return { error: 'Enter a start year between 1990 and 2100.' };
    if (!(d >= 1 && d <= 31)) return { error: 'The day of the month must be between 1 and 31.' };
    if (!(a > 0)) return { error: 'Enter an amount above zero.' };
    if (e.end_date && e.end_date < `${y}-${pad2(m)}-01`) return { error: `The new start is after this SIP's end date (${e.end_date}). Remove the stop first with the ✕ under the row.` };
    // one-off instalment date changes are keyed by the dates the OLD schedule gave: they no longer match a new start or day, so they go
    if (e.moves && (y !== +e.start_year || m !== +e.start_month || d !== +e.day_of_month)) delete e.moves;
    Object.assign(e, { fund_name: name, start_year: y, start_month: m, day_of_month: d, amount: a });
  }
  return { list: l };
}

export function applyStop(list, id, date) {
  if (!date) return { error: 'Pick the last day of the SIP.' };
  const l = copy(list); byId(l, id).end_date = date; return { list: l };
}
export function undoStop(list, id) { const l = copy(list); byId(l, id).end_date = null; return { list: l }; }

export function applyPause(list, id, date, months) {
  if (!date) return { error: 'Pick the date the pause starts.' };
  const l = copy(list), e = byId(l, id), mo = months ? +months : null;
  e.pauses = e.pauses || [];
  e.pauses.push({ paused_from: date, resume_on: mo ? addMonthsISO(date, mo) : null, months: mo });
  e.pauses.sort((a, b) => a.paused_from.localeCompare(b.paused_from));
  return { list: l };
}
export function applyResume(list, id, date) {
  const l = copy(list), e = byId(l, id), p = openPause(e);
  if (!date) return { error: 'Pick the date the SIP resumes.' };
  if (date <= p.paused_from) return { error: `The resume date must be after the pause date (${p.paused_from}).` };
  p.resume_on = date; p.months = null; // resumed by hand on this date
  return { list: l };
}
export function removePause(list, id, k) { const l = copy(list); byId(l, id).pauses.splice(k, 1); return { list: l }; }

// Redeem (mode 'redeem') or Switch (mode 'switch', which also adds the target fund as a Switch-in row right after the source)
export function applyRedeem(list, id, mode, v) {
  if (!v.date) return { error: 'Pick a date first.' };
  const amt = v.how === 'amt' ? +v.amount : null;
  if (v.how === 'amt' && !(amt > 0)) return { error: 'Enter an amount.' };
  const l = copy(list), e = byId(l, id), red = { date: v.date, amount: amt, switch_to: null };
  if (mode === 'switch') {
    const [y, m, d] = v.date.split('-').map(Number), to = (v.to || '').trim();
    if (!to) return { error: 'Enter the fund to switch to.' };
    const t = { id: newId(), kind: 'lumpsum', fund_name: to, start_year: y, start_month: m, day_of_month: d,
      amount: null, end_date: null, redemptions: [], switched_from: e.id };
    l.splice(l.indexOf(e) + 1, 0, t);
    red.switch_to = t.id;
  }
  e.redemptions.push(red);
  e.redemptions.sort((a, b) => a.date.localeCompare(b.date));
  return { list: l };
}

// V90: Top-up = a one-time extra investment into a running SIP, kept in the row's own 'topups' list ({date, amount}), oldest first.
// A date before the SIP's start is refused (there is no fund holding yet); a future date is allowed and simply waits until it arrives.
export function applyTopup(list, id, v) {
  if (!v.date) return { error: 'Pick the date of the top-up.' };
  const amt = +v.amount;
  if (!(amt > 0)) return { error: 'Enter the top-up amount (above zero).' };
  const l = copy(list), e = byId(l, id), start = `${e.start_year}-${pad2(e.start_month)}-${pad2(Math.min(+e.day_of_month, 28))}`;
  if (v.date < start) return { error: `The top-up cannot be before this SIP starts (${e.start_month}/${e.start_year}).` };
  if (e.end_date && v.date > e.end_date) return { error: `The SIP ended on ${e.end_date}; a top-up must be on or before that day.` };
  e.topups = e.topups || [];
  e.topups.push({ date: v.date, amount: amt });
  e.topups.sort((a, b) => a.date.localeCompare(b.date));
  return { list: l };
}
export function removeTopup(list, id, k) { const l = copy(list); byId(l, id).topups.splice(k, 1); return { list: l }; }

// Removing one entry also removes the rows it fed (switch-ins) and the switch line on the fund it came from
function dropEntry(l, id) {
  const e = byId(l, id); if (!e) return l;
  let out = l.filter((x) => x.id !== id);
  e.redemptions.forEach((r) => { if (r.switch_to) out = dropEntry(out, r.switch_to); });
  if (e.switched_from) { const s = byId(out, e.switched_from); if (s) s.redemptions = s.redemptions.filter((r) => r.switch_to !== id); }
  return out;
}
export function removeEntry(list, id) { return { list: dropEntry(copy(list), id) }; }
export function removeRedemption(list, id, k) {
  let l = copy(list); const e = byId(l, id), r = e.redemptions[k];
  e.redemptions.splice(k, 1);
  if (r.switch_to) l = dropEntry(l, r.switch_to); // the row it created goes too
  return { list: l };
}
export function removeGroup(list, which) {
  let l = copy(list);
  list.filter(groupPick[which]).forEach((e) => { l = dropEntry(l, e.id); });
  return { list: l };
}

// ---- Change the date of ONE transaction (the Edit date button in the Transactions table) ----
// 'rec' is a transaction record from the results: { type, lump, date, scheduled, entry_id, peer_id }. What the date change means depends on the type:
//   SIP instalment ... only that instalment is bought on another day; the SIP line itself is unchanged (stored in entry.moves, keyed by the
//                      date the schedule gave, i.e. rec.scheduled when the date was shifted for a weekend / holiday, else rec.date)
//   Lumpsum ........... the date of the investment (the line's start date)
//   Switch (in / out) . the date of the switch: the redemption in the source fund and the switch-in row move together
//   Redeem ............ the date of that redemption
export function setTxDate(list, rec, date) {
  if (!date) return { error: 'Pick a date.' };
  if (date < '1990-01-01') return { error: 'Enter a date after 1990.' };
  if (date > todayStr()) return { error: 'That date is in the future. A transaction must already have happened.' };
  const l = copy(list), e = byId(l, rec.entry_id);
  if (!e) return { error: 'That SIP line is no longer in your list.' };
  const sortReds = (x) => x.redemptions.sort((p, q) => p.date.localeCompare(q.date));
  if (rec.type === 'buy' && rec.topup) {                                                       // V90: a top-up: its own date changes
    const key = rec.scheduled || rec.date, t = (e.topups || []).find((x) => x.date === key);   // (scheduled = the day chosen, when it was shifted to a working day)
    if (!t) return { error: 'Could not find that top-up.' };
    t.date = date; e.topups.sort((p, q) => p.date.localeCompare(q.date));
    return { list: l };
  }
  if (rec.type === 'buy' && !rec.lump) {
    const key = rec.scheduled || rec.date;
    e.moves = e.moves || {};
    if (date === key) delete e.moves[key]; else e.moves[key] = date;      // back on the scheduled day = no change at all
    return { list: l };
  }
  const setStart = (x) => { const [y, m, d] = date.split('-').map(Number); Object.assign(x, { start_year: y, start_month: m, day_of_month: d }); };
  if (rec.type === 'buy') { setStart(e); return { list: l }; }                               // a plain Lumpsum
  if (rec.type === 'switch_in' || rec.type === 'switch_out') {
    const target = rec.type === 'switch_in' ? e : byId(l, rec.peer_id), src = target && byId(l, target.switched_from);
    const red = src && src.redemptions.find((r) => r.switch_to === target.id);
    if (!red) return { error: 'Could not find the other side of this switch.' };
    setStart(target); red.date = date; sortReds(src);
    return { list: l };
  }
  const red = e.redemptions.find((r) => r.date === rec.date && !r.switch_to);                 // a plain redemption
  if (!red) return { error: 'Could not find that redemption.' };
  red.date = date; sortReds(e);
  return { list: l };
}

// ---------- V83: comparing lists (saved in the account vs on screen vs imported) ----------
// Two entries are "the same" when everything the person typed is the same. Ids are ignored (an import makes new ones) and so are empty values
// (null, '', [], {}), because the server may leave an empty field out where the page writes it as null. A switch link (switched_from / switch_to) points at
// another line's id, so it is turned into that line's PLACE in the sorted list, which stays the same however the ids were made.
const keys = (x) => Object.keys(x).sort();
const strip = (v) => {
  if (Array.isArray(v)) return v.map(strip);
  if (v && typeof v === 'object') {
    const o = {};
    keys(v).forEach((k) => { const w = strip(v[k]); if (w !== null && w !== undefined && w !== '' && !(Array.isArray(w) && !w.length) && !(typeof w === 'object' && !Array.isArray(w) && !Object.keys(w).length)) o[k] = w; });
    return o;
  }
  return v;
};
// one entry as plain text; 'place' maps ids to places (see above)
export const entrySig = (e, place) => {
  const { id, ...rest } = e; // eslint-disable-line no-unused-vars
  const at = (x) => (x && place.has(x) ? 'line' + place.get(x) : x);
  return JSON.stringify(strip({ ...rest, switched_from: at(e.switched_from), redemptions: (e.redemptions || []).map((r) => ({ ...r, switch_to: at(r.switch_to) })) }));
};
// a whole list as plain text: equal text = the same list
export const signature = (list) => { const s = sorted(list), place = new Map(s.map((e, i) => [e.id, i])); return JSON.stringify(s.map((e) => entrySig(e, place))); };
// which entries of 'list' differ from 'saved' (matched by id), and how many saved lines are no longer in 'list'
export function diffLists(list, saved) {
  const sp = new Map(sorted(saved).map((e, i) => [e.id, i])), lp = new Map(sorted(list).map((e, i) => [e.id, i]));
  const old = new Map(saved.map((e) => [e.id, entrySig(e, sp)]));
  const changed = new Set(list.filter((e) => old.get(e.id) !== entrySig(e, lp)).map((e) => e.id));
  const removed = saved.filter((e) => !lp.has(e.id)).length;
  return { changed, removed };
}

