// Small formatting helpers shared by the windows (the same rules as the classic page's inr / fmtDay).

// Rupees with Indian digit grouping and no decimals: 1234567 -> "₹12,34,567"
export const inr = (n) => '₹' + Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 });

// '2026-01-26' -> "26 Jan 2026" (the day is read as a local date so the time zone cannot shift it)
export const fmtDay = (iso) =>
  iso ? new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '';
