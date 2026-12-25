// The Projection arithmetic, ported unchanged from projCalc / projNeeded in the old classic page (retired in V69). Pure functions: no screen code in here.

// Year-by-year values. The monthly SIP is paid at the start of each month, the yearly return is compounded monthly,
// and the SIP is raised by 'step' % once a year. Returns [{year, invested, value}] starting with year 0.
export function projCalc(p) {
  const r = Math.pow(1 + p.ret / 100, 1 / 12) - 1;
  const rows = [{ year: 0, invested: p.start, value: p.start }];
  let v = p.start, inv = p.start, s = p.sip;
  for (let m = 1; m <= p.years * 12; m++) {
    v = (v + s) * (1 + r);
    inv += s;
    if (m % 12 === 0) { rows.push({ year: m / 12, invested: inv, value: v }); s *= 1 + p.step / 100; }
  }
  return rows;
}

// The monthly SIP needed to reach p.goal. The final value grows in a straight line with the SIP, so one run with a SIP of 1 gives the scale.
export function projNeeded(p) {
  const base = projCalc({ ...p, sip: 0 }).pop().value;          // what the money already invested grows to
  const one = projCalc({ ...p, sip: 1, start: 0 }).pop().value;  // what a SIP of 1 a month grows to
  return { base, sip: p.goal > base ? Math.ceil((p.goal - base) / one) : 0 };
}
