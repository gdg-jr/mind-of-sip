import FundPicker from './FundPicker.jsx';
import { fundsIn } from '../calc.js';

// The "Show" (institution) and "Fund" drop-downs. Every table, chart and export follows the chosen View. 'pre' is '' on the Results tab and
// 'i_' on the SIP Info tab, so the two tabs have different element ids but share one choice.
export default function ViewSelects({ data, view, setView, pre = '' }) {
  const { inst, fund } = view;
  const fs = inst === 'all' ? [] : fundsIn(data, inst);
  const anyLive = fs.some((f) => f.active_sips > 0);
  // choosing another institution clears the fund choice (fixView then picks the only fund of a single-fund institution)
  const options = [
    ...(fs.length > 1 ? [{ value: '', text: 'All funds of ' + inst, live: anyLive }] : []),
    ...fs.map((f) => ({ value: String(f.scheme_code), text: f.fund, live: f.active_sips > 0 })),
  ];
  return (
    <>
      <label>Show <select id={pre + 'view'} value={inst} onChange={(e) => setView({ inst: e.target.value, fund: '' })}>
        <option value="all">All institutions combined</option>
        {data.institutions.map((i) => <option key={i.institution} value={i.institution}>{i.institution}</option>)}
      </select></label>
      {inst !== 'all' && <label>Fund<FundPicker id={pre + 'view_fund'} options={options} value={fund} onChange={(v) => setView({ inst, fund: v })} /></label>}
    </>
  );
}
