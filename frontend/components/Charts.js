'use client';
import { useEffect, useRef, useState } from 'react';
import { inr } from '@/lib/api';

const compact = n => new Intl.NumberFormat('en-IN', { notation: 'compact', maximumFractionDigits: 1 }).format(n);
const dayLabel = iso => new Date(`${iso}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });

/** Round axis maximum up to 1 / 2 / 2.5 / 5 x 10^n so ticks are clean numbers. */
function niceMax(v) {
  if (v <= 0) return 4;
  const pow = 10 ** Math.floor(Math.log10(v));
  return [1, 2, 2.5, 4, 5, 10].map(m => m * pow).find(m => m >= v);
}

/** One series (sales per day): 2px line, light wash, crosshair + tooltip on hover or arrow keys. */
export function AreaChart({ points }) {
  const box = useRef(null);
  const [width, setWidth] = useState(640);
  const [at, setAt] = useState(null);
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(280, e.contentRect.width)));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, []);

  const H = 300, L = 46, R = 12, T = 12, B = 26;
  const max = niceMax(Math.max(...points.map(p => p.sales), 0));
  const x = i => L + (points.length < 2 ? 0 : (i * (width - L - R)) / (points.length - 1));
  const y = v => T + (H - T - B) * (1 - v / max);
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.sales).toFixed(1)}`).join('');
  const every = Math.ceil(points.length / Math.max(3, Math.floor((width - L) / 70)));
  const hover = e => {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
    setAt(Math.max(0, Math.min(points.length - 1, Math.round(((px - L) / (width - L - R)) * (points.length - 1)))));
  };
  const key = e => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (step) { e.preventDefault(); setAt(i => Math.max(0, Math.min(points.length - 1, (i ?? points.length - 1) + step))); }
  };
  const p = at === null ? null : points[at];

  return (
    <div ref={box} className="chart">
      <svg width={width} height={H} role="img" aria-label="Sales per day" tabIndex={0}
        onPointerDown={hover} onPointerMove={hover} onPointerLeave={e => e.pointerType === 'mouse' && setAt(null)} onKeyDown={key} onBlur={() => setAt(null)}>
        {[0, 0.25, 0.5, 0.75, 1].map(f => (
          <g key={f}>
            <line className="grid-line" x1={L} x2={width - R} y1={y(max * f)} y2={y(max * f)} />
            <text className="tick" x={L - 8} y={y(max * f) + 4} textAnchor="end">{compact(max * f)}</text>
          </g>
        ))}
        {points.map((pt, i) => (i % every === 0 ? <text key={pt.date} className="tick" x={x(i)} y={H - 6} textAnchor={i === 0 ? 'start' : i === points.length - 1 ? 'end' : 'middle'}>{dayLabel(pt.date)}</text> : null))}
        <path className="area" d={`${line}L${x(points.length - 1)},${y(0)}L${x(0)},${y(0)}Z`} />
        <path className="series" d={line} />
        {p && <><line className="cross" x1={x(at)} x2={x(at)} y1={T} y2={y(0)} /><circle className="dot" cx={x(at)} cy={y(p.sales)} r={5} /></>}
      </svg>
      {p && <div className="tip" style={{ left: Math.min(Math.max(x(at), 70), width - 70), top: Math.max(y(p.sales) - 58, 0) }}>
        <b>{inr(p.sales)}</b><span>{dayLabel(p.date)} · {p.orders} order{p.orders === 1 ? '' : 's'}</span></div>}
    </div>
  );
}

/** Part-to-whole with a handful of named states. Counts and shares are written out next to it. */
export function Donut({ parts, label }) {
  const total = parts.reduce((s, p) => s + p.value, 0);
  const R = 60, C = 2 * Math.PI * R, shown = parts.filter(p => p.value > 0), gap = shown.length > 1 ? 2 : 0;
  let start = 0;
  return (
    <div className="donut">
      <svg viewBox="0 0 160 160" width="160" height="160" role="img" aria-label={label}>
        {shown.map(p => {
          const len = (p.value / total) * C, offset = start;
          start += len;
          return <circle key={p.name} cx="80" cy="80" r={R} fill="none" strokeWidth="18" style={{ stroke: p.color }}
            strokeDasharray={`${Math.max(len - gap, 0)} ${C}`} strokeDashoffset={-offset} transform="rotate(-90 80 80)">
            <title>{`${p.name}: ${p.value}`}</title></circle>;
        })}
        <text x="80" y="80" className="donut-total" textAnchor="middle">{total}</text>
        <text x="80" y="98" className="tick" textAnchor="middle">{label}</text>
      </svg>
      <ul className="legend">
        {parts.map(p => (
          <li key={p.name}><i style={{ background: p.color }} />{p.name}<b>{p.value}</b><span className="mut">{total ? Math.round((p.value / total) * 100) : 0}%</span></li>
        ))}
      </ul>
    </div>
  );
}

/** Magnitude by category: one hue, value written at the end of each bar. */
export function BarList({ rows }) {
  const max = Math.max(...rows.map(r => r.value), 1);
  return (
    <div className="bars">
      {rows.map(r => (
        <div key={r.name} className="bar-row" title={`${r.name}: ${r.value}`}>
          <span className="bar-name">{r.name}</span>
          <span className="bar-track"><span style={{ width: `${(r.value / max) * 100}%` }} /></span>
          <b>{r.value}</b>
        </div>
      ))}
    </div>
  );
}
