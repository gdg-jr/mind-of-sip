// Small formatting helpers shared by the windows (the same rules as the old classic page (retired in V69)'s inr / fmtDay).

// Rupees with Indian digit grouping and no decimals: 1234567 -> "₹12,34,567"
export const inr = (n) => '₹' + Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 });

// '2026-01-26' -> "26 Jan 2026" (the day is read as a local date so the time zone cannot shift it)
export const fmtDay = (iso) =>
  iso ? new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '';

// Signed rupees: +₹1,200 / −₹1,200 (a real minus sign). cls picks the green / red text class for a gain or loss.
export const sgn = (n) => (n >= 0 ? '+' : '−') + inr(Math.abs(n));
export const cls = (v) => (v >= 0 ? 'pos' : 'neg');
// '2026-01-26T10:15:00Z' -> "26 Jan 2026, 03:45:00 pm IST" (the time the numbers were fetched, always shown in Indian time)
export const ist = (iso) => new Date(iso).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: '2-digit', month: 'short', year: 'numeric',
  hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }) + ' IST';
// Starts a file download in the browser from data we already have (an Excel or PDF made by the server)
export function download(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a'); a.href = url; a.download = name; a.click();
  URL.revokeObjectURL(url);
}

// Short money for chart axes and bar ends: ₹950, ₹12k, ₹3.4 L (lakh), ₹1.2 Cr (crore), with a real minus sign for a loss.
export const short = (v) => {
  const a = Math.abs(v), s = v < 0 ? '−' : '';
  return a >= 1e7 ? s + '₹' + (a / 1e7).toFixed(1) + ' Cr' : a >= 1e5 ? s + '₹' + (a / 1e5).toFixed(1) + ' L'
    : a >= 1e3 ? s + '₹' + (a / 1e3).toFixed(0) + 'k' : s + '₹' + a;
};
