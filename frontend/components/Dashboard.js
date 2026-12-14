'use client';
import { useState } from 'react';
import { AreaChart, BarList, Donut } from './Charts';
import { Badge } from './ui';
import { ago, api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

const RANGES = [[7, 'Last 7 days'], [30, 'Last 30 days'], [90, 'Last 90 days']];
const date = iso => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });

function Delta({ change, days }) {
  if (change === null || change === undefined) return <span className="delta mut">no earlier data to compare</span>;
  return <span className={`delta ${change < 0 ? 'down' : 'up'}`}>{change < 0 ? '↓' : '↑'} {Math.abs(change)}% <span className="mut">vs previous {days} days</span></span>;
}

function Kpi({ label, value, icon, children }) {
  return <div className="kpi card"><div><span className="mut">{label}</span><b>{value}</b>{children}</div><i aria-hidden="true">{icon}</i></div>;
}

function download(d) {
  const cell = v => `"${String(v).replace(/^[=+\-@]/, "'$&").replace(/"/g, '""')}"`;    // no spreadsheet formulas
  const rows = [['Date', 'Sales (INR)', 'Orders'], ...d.series.map(s => [s.date, s.sales, s.orders]),
    [], ['Top vendor', 'Sales (INR)', 'Orders'], ...d.top_vendors.map(v => [v.shop_name, v.sales, v.orders])];
  const url = URL.createObjectURL(new Blob([rows.map(r => r.map(cell).join(',')).join('\n')], { type: 'text/csv' }));
  const a = Object.assign(document.createElement('a'), { href: url, download: `report-last-${d.days}-days.csv` });
  a.click();
  URL.revokeObjectURL(url);
}

export default function Dashboard({ go }) {
  const [days, setDays] = useState(7);
  const [table, setTable] = useState(false);
  const { data: d, error } = useLoad(() => api('/admin/dashboard', { params: { days } }), [days]);
  if (error) return <p className="err">{error}</p>;
  if (!d) return <div className="skel p-s" />;
  const link = (tab, text = 'View all') => <button className="link" onClick={() => go(tab)}>{text}</button>;
  const failing = d.data.sources.filter(s => !s.ok);

  return (
    <div className="dash">
      <div className="dash-head">
        <div><h1>Dashboard</h1><p className="mut">What is happening in your marketplace.{d.sample_orders > 0 && ` Includes ${d.sample_orders} sample orders.`}</p></div>
        <span className="sp" />
        <select id="range" value={days} onChange={e => setDays(+e.target.value)} aria-label="Date range">
          {RANGES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <button className="ghost" id="report" onClick={() => download(d)}>⬇ Download report</button>
      </div>

      <div className="kpis">
        <Kpi label="Sales" value={inr(d.sales.value)} icon="💰"><Delta change={d.sales.change} days={d.days} /></Kpi>
        <Kpi label="Orders" value={d.orders.value} icon="🛒"><Delta change={d.orders.change} days={d.days} /></Kpi>
        <Kpi label="Vendors" value={d.vendors.value} icon="🏪"><span className="delta mut">+{d.vendors.new} new</span></Kpi>
        <Kpi label="Customers" value={d.customers.value} icon="👥"><span className="delta mut">+{d.customers.new} new</span></Kpi>
        <Kpi label="Products" value={d.products.value} icon="📦"><span className="delta mut">+{d.products.new} new</span></Kpi>
      </div>

      <div className="dgrid">
        <section className="card wide">
          <header><h2>Sales overview</h2><button className="link" onClick={() => setTable(t => !t)}>{table ? 'Show chart' : 'Show table'}</button></header>
          {table ? (
            <div className="overflow scroll"><table><thead><tr><th>Date</th><th>Sales</th><th>Orders</th></tr></thead><tbody>
              {d.series.map(s => <tr key={s.date}><td>{date(s.date)}</td><td>{inr(s.sales)}</td><td>{s.orders}</td></tr>)}
            </tbody></table></div>
          ) : <AreaChart points={d.series} />}
        </section>

        <section className="card">
          <header><h2>Recent orders</h2>{link('orders')}</header>
          {d.recent_orders.map(o => (
            <div key={o.id} className="item">
              <div><b>#{o.id} · {o.customer}</b><span className="mut">{o.vendors} · {date(o.created_at)}</span></div>
              <b>{inr(o.total)}</b><Badge status={o.status} />
            </div>
          ))}
          {!d.recent_orders.length && <div className="empty">No orders yet.</div>}
        </section>

        <section className="card">
          <header><h2>Vendors</h2>{link('vendors')}</header>
          <Donut label="vendors" parts={[
            { name: 'Approved', value: d.vendor_status.approved, color: 'var(--viz-good)' },
            { name: 'Pending', value: d.vendor_status.pending, color: 'var(--viz-warn)' },
            { name: 'Rejected', value: d.vendor_status.rejected, color: 'var(--viz-bad)' }]} />
        </section>

        <section className="card">
          <header><h2>Top vendors</h2>{link('vendors')}</header>
          {d.top_vendors.map((v, i) => (
            <div key={v.shop_name} className="item"><span className="rank">{i + 1}</span><div><b>{v.shop_name}</b><span className="mut">{v.orders} orders</span></div><b>{inr(v.sales)}</b></div>
          ))}
          {!d.top_vendors.length && <div className="empty">No sales in this period.</div>}
        </section>

        <section className="card">
          <header><h2>Recent registrations</h2>{link('customers', 'Customers')}</header>
          {d.registrations.map(r => (
            <div key={r.email} className="item">
              <div><b>{r.name}</b><span className="mut">{r.email} · {r.role}</span></div>
              <span className="mut">{date(r.created_at)}</span><Badge status={r.status} />
            </div>
          ))}
        </section>

        <section className="card">
          <header><h2>Money</h2>{link('settlement', 'Payouts')}</header>
          <div className="money"><span>Commission earned ({d.days} days)</span><b>{inr(d.finance.commission)}</b></div>
          <div className="money"><span>Pending vendor payouts</span><b>{inr(d.finance.pending_payout)}</b></div>
          <div className="money"><span>Paid out so far</span><b>{inr(d.finance.paid_out)}</b></div>
        </section>

        <section className="card">
          <header><h2>Real price data by city</h2></header>
          {d.data.cities.length
            ? <><BarList rows={d.data.cities.map(c => ({ name: c.city, value: c.observations }))} /><p className="mut">{d.data.observations} recorded prices across {d.data.city_count} cities.</p></>
            : <div className="empty">Not downloaded yet.</div>}
        </section>

        <section className="card">
          <header><h2>System</h2>{link('price data', 'Price data')}</header>
          <p className={failing.length ? 'status bad' : 'status ok'}>{failing.length ? `⚠ ${failing.length} price source(s) failing` : '✓ All price sources are working'}</p>
          {d.data.sources.map(s => <div key={s.source} className="money"><span>{s.ok ? '✓' : '⚠'} {s.source}</span><span className="mut">{s.records} records · {ago(s.at)}</span></div>)}
        </section>
      </div>
    </div>
  );
}
