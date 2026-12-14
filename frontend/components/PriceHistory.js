'use client';
import { useEffect, useRef, useState } from 'react';
import { inr } from '@/lib/api';
import { day } from '@/lib/sellers';

// one fixed colour per seller, checked for colour-blind separation in both themes
const SERIES = { store: 'var(--s-store)', blinkit: 'var(--s-blinkit)', instamart: 'var(--s-instamart)', zepto: 'var(--s-zepto)', bigbasket: 'var(--s-other)', mandi: 'var(--s-other)' };
const RANGES = [['3 months', 92], ['1 year', 366], ['All', 0]];

export default function PriceHistory({ records }) {
  const box = useRef(null);
  const [width, setWidth] = useState(560);
  const [days, setDays] = useState(0);
  const [at, setAt] = useState(null);
  useEffect(() => {
    if (!box.current) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(260, e.contentRect.width)));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, [records.length]);

  if (!records.length) return <p className="mut">No price records.</p>;
  const newest = Math.max(...records.map(r => Date.parse(r.at)));
  const shown = records.filter(r => !days || newest - Date.parse(r.at) <= days * 864e5);
  const times = shown.map(r => Date.parse(r.at)), prices = shown.map(r => r.price);
  const t0 = Math.min(...times), t1 = Math.max(...times), lo = Math.min(...prices), hi = Math.max(...prices);
  const H = 220, L = 52, R = 16, T = 14, B = 26, pad = (hi - lo || hi || 1) * 0.15, y0 = Math.max(0, lo - pad), y1 = hi + pad;
  const x = t => (t1 === t0 ? (L + width - R) / 2 : L + ((t - t0) / (t1 - t0)) * (width - L - R));
  const y = v => T + (H - T - B) * (1 - (v - y0) / (y1 - y0));
  const sellers = [...new Set(shown.map(r => r.platform))];
  const p = at === null ? null : shown[at];

  return (
    <div className="phist">
      <div className="row"><span className="price">{inr(records[records.length - 1].price)}</span><span className="mut">latest, {day(records[records.length - 1].at)}</span><span className="sp" />
        <span className="mut">lowest {inr(Math.min(...records.map(r => r.price)))}</span></div>
      {records.length < 2 ? <p className="mut">Only one price has been recorded, so there is no trend to draw yet.</p> : (
        <>
          <div className="row">{RANGES.map(([label, n]) => <button type="button" key={label} className={`fchip ${days === n ? 'on' : ''}`} onClick={() => { setDays(n); setAt(null); }}>{label}</button>)}</div>
          {sellers.length > 1 && <ul className="plegend">{sellers.map(s => <li key={s}><i style={{ background: SERIES[s] }} />{shown.find(r => r.platform === s).name}</li>)}</ul>}
          <div ref={box} className="chart">
            <svg width={width} height={H} role="img" aria-label="Recorded prices over time">
              {[0, 0.5, 1].map(f => { const v = y0 + (y1 - y0) * f; return <g key={f}><line className="grid-line" x1={L} x2={width - R} y1={y(v)} y2={y(v)} /><text className="tick" x={L - 8} y={y(v) + 4} textAnchor="end">₹{Math.round(v)}</text></g>; })}
              <text className="tick" x={L} y={H - 6}>{day(new Date(t0))}</text>
              {t1 !== t0 && <text className="tick" x={width - R} y={H - 6} textAnchor="end">{day(new Date(t1))}</text>}
              {sellers.map(s => <path key={s} className="pline" style={{ stroke: SERIES[s] }} d={shown.filter(r => r.platform === s).map((r, i) => `${i ? 'L' : 'M'}${x(Date.parse(r.at))},${y(r.price)}`).join('')} />)}
              {sellers.length > 1 && sellers.map(s => { const last = shown.filter(r => r.platform === s).pop(); return (
                <text key={s} className="tick" x={x(Date.parse(last.at))} y={y(last.price) - 10} textAnchor={x(Date.parse(last.at)) < L + 70 ? 'start' : 'end'}>{s === 'store' ? 'Shops' : last.name}</text>); })}
              {shown.map((r, i) => (
                <g key={i} tabIndex={0} aria-label={`${r.name} ${inr(r.price)} on ${day(r.at)}`} onPointerEnter={() => setAt(i)} onPointerLeave={() => setAt(null)} onFocus={() => setAt(i)} onBlur={() => setAt(null)}>
                  <circle cx={x(Date.parse(r.at))} cy={y(r.price)} r={13} fill="transparent" />
                  <circle className="pdot" style={{ fill: SERIES[r.platform] }} cx={x(Date.parse(r.at))} cy={y(r.price)} r={at === i ? 6 : 4.5} />
                </g>
              ))}
            </svg>
            {p && <div className="tip" style={{ left: Math.min(Math.max(x(Date.parse(p.at)), 90), width - 90), top: Math.max(y(p.price) - 58, 0) }}>
              <b>{inr(p.price)}</b><span>{p.name} · {day(p.at)}</span></div>}
          </div>
        </>
      )}
      <details>
        <summary>All {records.length} price record{records.length === 1 ? '' : 's'}</summary>
        <div className="overflow"><table><thead><tr><th>Date</th><th>Seller</th><th>Seen at</th><th>Price</th></tr></thead><tbody>
          {[...records].reverse().map((r, i) => <tr key={i}><td>{day(r.at)}</td><td>{r.name}</td><td className="mut">{r.where || '—'}</td><td><b>{inr(r.price)}</b></td></tr>)}
        </tbody></table></div>
      </details>
    </div>
  );
}
