import { useEffect, useState } from 'react';

// V80: an institution name followed by a small "official site" link when the fund house's website is known (app/amc_sites.json on the server).
// The whole table of addresses is fetched once and shared by every InstLink on the page. A fund house that is not in the file shows its plain name.
let cache = null, pending = null;
const load = () => (cache ? Promise.resolve(cache) : pending || (pending = fetch('/api/amc-sites').then((r) => (r.ok ? r.json() : { sites: {} })).catch(() => ({ sites: {} }))
  .then((j) => (cache = j.sites || {}))));
// the same reduction the server uses (calc._site_key): lower case, no 'mutual fund', letters and digits only
const key = (n) => String(n || '').toLowerCase().replace(/mutual funds?/g, ' ').replace(/[^a-z0-9]/g, '');

export default function InstLink({ name }) {
  const [sites, setSites] = useState(cache);
  useEffect(() => { if (!cache) { let on = true; load().then((s) => on && setSites(s)); return () => { on = false; }; } }, []);
  const url = sites && sites[key(name)];
  return <>{name}{url && <> <a className="inst-site" href={url} target="_blank" rel="noopener noreferrer" title={`Official website of ${name} (opens in a new tab)`} onClick={(e) => e.stopPropagation()}>official site ↗</a></>}</>;
}
