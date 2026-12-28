import { useEffect, useRef, useState } from 'react';
import GearIcon from './GearIcon.jsx';
import RowPanel from './RowPanel.jsx';
import { inr } from '../format.js';
import { isSwitchIn, isLump, lumpDate, nameOf, isStopped, livePause, pausedTip, openPause, todayStr, groupPick,
  undoStop, removePause, removeEntry, removeRedemption, removeTopup, removeGroup, sorted } from '../entries.js';

// Card 2, "SIPs to calculate": the list, the Actions menu of each row and the three Remove all buttons.
// The rows are always shown sorted (active SIPs first, then by fund name), as on the old classic page (retired in V69).
// 'panel' = {id, mode} of the row whose Edit / Stop / Pause / Resume / Redeem / Switch panel is open; 'menu' = the open Actions menu.
// 'change(list)' stores a changed list AND refreshes the results if there are any (the old classic page (retired in V69)'s afterChange); 'clear(list)' stores the
// list and clears the results (used by the Remove all buttons). 'controls' = the Calculate / Refresh / Auto refresh buttons shown before the
// status line; 'next' = the "Next refresh around ..." note; 'hasResults' = results are on screen.
export default function SipList({ unsaved, entries, change, clear, status, say, panel, setPanel, controls, next, hasResults, openFinder }) {
  const [menu, setMenu] = useState(null);   // {id, left, top} or null
  const menuEl = useRef(null);
  const rows = sorted(entries);

  // a result from entries.js: an error is shown under the list; a new list replaces the old one and the panel closes
  const done = (r, ok) => {
    if (r.error) { say(r.error); return; }
    change(r.list); setPanel(null);
    say(ok === 'saved' ? (hasResults ? 'Saved. Updating the results…' : '') : '');
  };

  // ---- the Actions menu: closes on a click elsewhere, Escape, a resize; the arrow keys move between the items ----
  useEffect(() => {
    if (!menu) return undefined;
    const onDown = (ev) => { if (!ev.target.closest('#actmenu') && !ev.target.closest('.actbtn')) setMenu(null); };
    const onKey = (ev) => {
      if (ev.key === 'Escape') { setMenu(null); return; }
      if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        const its = [...menuEl.current.querySelectorAll('button')], i = its.indexOf(document.activeElement);
        ev.preventDefault(); its[(i + (ev.key === 'ArrowDown' ? 1 : -1) + its.length) % its.length].focus();
      }
    };
    const onSize = () => setMenu(null);
    document.addEventListener('click', onDown); document.addEventListener('keydown', onKey); window.addEventListener('resize', onSize);
    return () => { document.removeEventListener('click', onDown); document.removeEventListener('keydown', onKey); window.removeEventListener('resize', onSize); };
  }, [menu]);

  // once the menu is on screen: put it under its button (or above if there is no room), keep it inside the page, focus the first item
  useEffect(() => {
    const m = menuEl.current; if (!menu || !m || menu.placed) return;
    const r = menu.btn.getBoundingClientRect(), w = m.offsetWidth, vw = document.documentElement.clientWidth;
    const left = Math.max(8, Math.min(r.left + scrollX, scrollX + vw - w - 8));
    const below = r.bottom + scrollY + 4, fits = r.bottom + m.offsetHeight + 8 < innerHeight;
    setMenu({ ...menu, placed: true, left, top: fits ? below : Math.max(scrollY + 8, r.top + scrollY - m.offsetHeight - 4) });
    // preventScroll: the menu is only moved under its button by the setMenu above AFTER this line runs, so without it the browser scrolls to
    // wherever the not-yet-placed menu sits (the top of the page) and the list jumps away from the row you were working on
    m.querySelector('button').focus({ preventScroll: true });
  }, [menu]);

  const openActions = (id, btn) => setMenu(menu && menu.id === id ? null : { id, btn });
  const toggle = (id, mode) => { setMenu(null); setPanel(panel && panel.id === id && panel.mode === mode ? null : { id, mode }); };

  const askRemove = (id) => {
    setMenu(null);
    if (!window.confirm('Are you sure you want to remove this SIP line?')) return;
    change(removeEntry(entries, id).list); if (panel && panel.id === id) setPanel(null);
  };

  // Remove all / active / dormant, with the same confirmation text as the old classic page (retired in V69)
  const askGroup = (which) => {
    const hit = entries.filter(groupPick[which]);
    if (!hit.length) { say(which === 'all' ? 'The list is already empty.' : 'No ' + which + ' lines to remove.'); return; }
    const what = { all: 'ALL ' + hit.length + ' SIP line(s)', active: hit.length + ' ongoing SIP line(s) (no end date)',
      dormant: hit.length + ' line(s) that have an end date or are one-time (lumpsum or switch-in)' }[which];
    if (!window.confirm('Remove ' + what + '?' + (which === 'all' ? '' : '\nSwitch-in rows fed by a removed SIP go with it.') + '\nThe results and charts are cleared too; click Calculate again afterwards.')) return;
    const l = removeGroup(entries, which).list;
    clear(l); setPanel(null);
    say('Removed ' + what + '. ' + (l.length ? l.length + ' line(s) left. Click Calculate to see the results again.' : 'The list is empty.'));
  };

  const menuEntry = menu && entries.find((x) => x.id === menu.id);
  const item = (label, cls, onClick, tip) => <button key={label} role="menuitem" className={cls} title={tip} onClick={onClick}>{label}</button>;

  const body = [];
  rows.forEach((e, n) => {
    const sw = e.kind === 'lumpsum', si = isSwitchIn(e), lump = isLump(e);
    const lp = livePause(e);
    body.push(
      <tr key={e.id}>
        {/* V83: the number blinks green while this line is not saved in the account (new, changed or imported since the last save) */}
        <td className="muted num">{unsaved && unsaved.has(e.id) ? <span className="live" title="Not saved in your account yet. Use Update my saved list.">{n + 1}</span> : n + 1}</td>
        <td className="fn">{si ? <span className="tag">Switch-in</span> : lump ? <span className="tag lump">Lumpsum</span> : null}{e.fund_name}
          {si && <><br /><span className="muted">from {nameOf(entries, e.switched_from)}</span></>}</td>
        <td className="f" data-label="Start">{e.start_month}/{e.start_year}</td>
        <td className="f" data-label="Day">{e.day_of_month}</td>
        <td className="f" data-label="Amount">{si ? <span className="muted">switched amount</span> : inr(e.amount)}</td>
        <td className="f" data-label="End date">{
          lump ? lumpDate(e) : sw ? '–'
            // 'Paused' (blinking orange, hover note) while a pause is on and the SIP has not been stopped; else the end date or 'Ongoing'
            : lp && !isStopped(e) ? <span className="paused-live" tabIndex={0} title={pausedTip(e, lp)}>Paused</span>
            : e.end_date || <span className="live">Ongoing</span>}</td>
        <td className="act"><button className="actbtn" onClick={(ev) => openActions(e.id, ev.currentTarget)} aria-haspopup="menu" title="Actions: edit, redeem, switch, stop, pause or remove this row" aria-label="Actions"><GearIcon size={15} /></button></td>
      </tr>);
    if (!sw && e.end_date) body.push(
      <tr key={e.id + 's'} className="sub"><td colSpan={7}>↳ ⏹ Stopped — no installments after <b>{e.end_date}</b>{' '}
        <button className="xbtn" onClick={() => change(undoStop(entries, e.id).list)} title="Make the SIP continue again">✕</button></td></tr>);
    (e.pauses || []).forEach((p, k) => {
      if (p.resume_on && p.resume_on <= todayStr()) return;   // a pause that has ended drops off the list; it still counts in the numbers
      body.push(
        <tr key={e.id + 'p' + k} className="sub"><td colSpan={7}>↳ ⏸ Paused from <b>{p.paused_from}</b> — {p.resume_on
          ? <>resumes <b>{p.resume_on}</b>{p.months ? ` (${p.months} month${p.months > 1 ? 's' : ''})` : ''}</> : 'until you click Resume'}{' '}
          <button className="xbtn" onClick={() => change(removePause(entries, e.id, k).list)} title="Remove this pause">✕</button></td></tr>);
    });
    e.redemptions.forEach((r, k) => body.push(
      <tr key={e.id + 'r' + k} className="sub"><td colSpan={7}>
        ↳ {r.switch_to ? <>Switch to <b>{nameOf(entries, r.switch_to)}</b></> : 'Redeem'} on {r.date} — {r.amount == null ? 'entire holding' : inr(r.amount)}{' '}
        <button className="xbtn" onClick={() => change(removeRedemption(entries, e.id, k).list)}>✕</button></td></tr>));
    (e.topups || []).forEach((t, k) => body.push(
      <tr key={e.id + 't' + k} className="sub"><td colSpan={7}>
        ↳ Top-up on {t.date} — {inr(t.amount)}{t.date > todayStr() ? ' (not invested yet)' : ''}{' '}
        <button className="xbtn" onClick={() => change(removeTopup(entries, e.id, k).list)} title="Remove this top-up">✕</button></td></tr>));
    if (panel && panel.id === e.id) body.push(<RowPanel key={e.id + 'panel'} e={e} mode={panel.mode} entries={entries} done={done} close={() => setPanel(null)} openFinder={openFinder} />);
  });

  return (
    <>
      <table id="entries" className="rows">
        <thead><tr><th>#</th><th>Fund name</th><th>Start</th><th>Day</th><th>Amount</th><th>End date</th><th>Actions</th></tr></thead>
        <tbody>{body}</tbody>
      </table>
      <p className="bar">
        {controls}
        <span style={{ flex: '1 1 140px', minWidth: 0 }}><span id="status">{status}</span> <span id="next" className="muted">{next}</span></span>
        <span id="removeGroup" style={{ marginLeft: 'auto', display: 'flex', gap: 8, flex: 'none' }}>
          <button id="rm_all" className="b-red" disabled={!entries.some(groupPick.all)} onClick={() => askGroup('all')} title="Remove every line">Remove all</button>
          <button id="rm_active" className="b-red" disabled={!entries.some(groupPick.active)} onClick={() => askGroup('active')} title="Remove every ongoing SIP (no end date)">Remove all active</button>
          <button id="rm_dormant" className="b-red" disabled={!entries.some(groupPick.dormant)} onClick={() => askGroup('dormant')} title="Remove every SIP that has an end date and every one-time line (lumpsum or switch-in)">Remove all dormant</button>
        </span>
      </p>
      {/* the floating Actions menu: which items show depends on the row (a stopped SIP or a one-time line has no Stop / Pause) */}
      <div id="actmenu" role="menu" ref={menuEl} style={menu && menuEntry ? { display: 'flex', left: menu.left ?? -9999, top: menu.top ?? 0 } : undefined}>
        {menu && menuEntry && (() => {
          const e = menuEntry, one = e.kind === 'lumpsum';
          return <>
            {item('Edit', 'b-plain', () => toggle(e.id, 'edit'), 'Change the fund, start, day or amount. Use Stop or Pause for the end date.')}
            {item('Redeem', 'b-blue', () => toggle(e.id, 'redeem'), 'Take money out on a date')}
            {!one && !isStopped(e) && item('Top-up', 'b-green', () => toggle(e.id, 'topup'), 'Add a one-time extra investment to this SIP')}
            {item('Switch', 'b-yellow', () => toggle(e.id, 'switch'), 'Move the holding into another fund')}
            {!one && !isStopped(e) && item('Stop', 'b-red', () => toggle(e.id, 'stop'), 'Set an end date: no installments after it')}
            {!one && !isStopped(e) && (openPause(e)
              ? item('Resume', 'b-green', () => toggle(e.id, 'resume'), 'Start the installments again')
              : item('Pause', 'b-orange', () => toggle(e.id, 'pause'), 'Skip installments for a while'))}
            {item('Remove', 'b-red', () => askRemove(e.id), 'Delete this row')}
          </>;
        })()}
      </div>
    </>
  );
}
