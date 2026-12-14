'use client';
import { useState } from 'react';
import Dashboard from '@/components/Dashboard';
import { useApp } from '@/components/AppProvider';
import { Badge, RequireRole } from '@/components/ui';
import { ago, api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

/** Each tab loads its own data; act() runs a mutation, reports it and reloads. */
function useTab(path) {
  const { toast } = useApp();
  const state = useLoad(() => api(path), [path]);
  const act = async (fn, message = 'Updated') => { try { await fn(); toast(message); state.reload(); } catch (e) { toast(e.message, true); } };
  return { ...state, act };
}

function Vendors() {
  const { data, act } = useTab('/admin/vendors');
  const patch = (id, body) => api(`/admin/vendors/${id}`, { method: 'PATCH', body });
  const rate = (v, value) => Number(value) / 100 !== v.commission_rate &&
    act(() => patch(v.id, { commission_rate: (value / 100).toFixed(4) }), 'Commission updated (applies to new orders)');
  return (
    <div className="card overflow"><table><thead><tr><th>Shop</th><th>Owner</th><th>Products</th><th>Commission</th><th>Status</th><th /></tr></thead><tbody>
      {data?.map(v => (
        <tr key={v.id}><td><b>{v.shop_name}</b><div className="mut">{v.description}</div></td><td>{v.owner_name}<div className="mut">{v.owner_email}</div></td><td>{v.product_count}</td>
          <td><input type="number" step="0.5" min="0" max="50" style={{ width: 70 }} aria-label="Commission percent" defaultValue={(v.commission_rate * 100).toFixed(1)} onBlur={e => rate(v, e.target.value)} /> %</td>
          <td><Badge status={v.status} /></td>
          <td>{v.status !== 'approved' && <button className="sm green" onClick={() => act(() => patch(v.id, { status: 'approved' }))}>Approve</button>}{' '}
            {v.status !== 'rejected' && <button className="sm red" onClick={() => act(() => patch(v.id, { status: 'rejected' }))}>Reject</button>}</td></tr>
      ))}
    </tbody></table></div>
  );
}

function Categories() {
  const { data, act } = useTab('/categories');
  const add = e => {
    e.preventDefault();
    const form = e.currentTarget;
    act(async () => { await api('/admin/categories', { method: 'POST', body: { name: form.elements.n.value } }); form.reset(); }, 'Added');
  };
  const rename = c => { const name = prompt('New name', c.name); if (name) act(() => api(`/admin/categories/${c.id}`, { method: 'PUT', body: { name } })); };
  return (
    <div className="card">
      <form className="row" onSubmit={add}><input name="n" placeholder="New category" required /><button>Add</button></form>
      <table><tbody>{data?.map(c => (
        <tr key={c.id}><td>{c.name}</td><td className="mut">{c.slug}</td>
          <td><button className="sm ghost" onClick={() => rename(c)}>Rename</button>{' '}
            <button className="sm red" onClick={() => confirm('Delete category?') && act(() => api(`/admin/categories/${c.id}`, { method: 'DELETE' }), 'Deleted')}>Delete</button></td></tr>
      ))}</tbody></table>
    </div>
  );
}

function Products() {
  const { data, act } = useTab('/admin/products');
  const toggle = p => act(() => api(`/admin/products/${p.id}/active`, { method: 'PATCH', params: { active: String(!p.is_active) } }));
  return (
    <div className="card overflow"><table><thead><tr><th>Product</th><th>Vendor</th><th>Price</th><th>Stock</th><th>Visibility</th><th /></tr></thead><tbody>
      {data?.map(p => (
        <tr key={p.id}><td>{p.name}</td><td>{p.vendor}</td><td>{inr(p.price)}</td><td>{p.stock}</td>
          <td><button className={`sm ${p.is_active ? 'green' : 'red'}`} onClick={() => toggle(p)}>{p.is_active ? 'Active' : 'Hidden'}</button></td>
          <td><button className="sm red" onClick={() => confirm(`Delete ${p.name}?`) && act(() => api(`/admin/products/${p.id}`, { method: 'DELETE' }), 'Deleted')}>Delete</button></td></tr>
      ))}
    </tbody></table></div>
  );
}

function Orders() {
  const { data } = useTab('/admin/orders');
  if (!data) return null;
  if (!data.length) return <div className="empty">No orders.</div>;
  return data.map(o => (
    <div key={o.id} className="card" style={{ marginBottom: 10 }}>
      <div className="row"><b>#{o.id}</b> {o.customer} <Badge status={o.status} /><span className="sp" /><b>{inr(o.total)}</b></div>
      {o.parts.map(p => <div key={p.id} className="mut">{p.vendor} · {p.status} · {inr(p.subtotal)} → fee {inr(p.commission)}, payout {inr(p.vendor_payout)}{p.settled ? ' ✔ paid' : ''}</div>)}
    </div>
  ));
}

function Settlement() {
  const [out, setOut] = useState('');
  const run = async () => {
    try {
      const rows = await api('/admin/settlements/run', { method: 'POST' });
      setOut(rows.length ? rows.map(x => `Vendor #${x.vendor_id}: ${x.orders} order(s), payout ${inr(x.payout)}, commission ${inr(x.commission)}`).join('\n') : 'Nothing to settle.');
    } catch (e) { setOut(e.message); }
  };
  return <div className="card"><p>Pays out every <b>delivered</b> vendor order not yet settled: <code>payout = subtotal − commission</code>.</p><button onClick={run}>Run settlement</button><pre className="mut">{out}</pre></div>;
}

function PriceData() {
  const { data, act } = useTab('/admin/ingest-runs');
  return (
    <div className="card overflow"><p>Prices refresh on a schedule. Trigger a run now:</p>
      <button onClick={() => act(() => api('/admin/refresh-prices', { method: 'POST' }), 'Prices refreshed')}>Refresh prices</button>{' '}
      <button className="ghost" onClick={() => act(() => api('/admin/refresh-real-prices', { method: 'POST' }), 'Real prices downloaded')}>Fetch real prices</button>
      <table><thead><tr><th>Run</th><th>Source</th><th>Started</th><th>Records</th><th>Errors</th><th>Message</th></tr></thead><tbody>
        {data?.map(r => <tr key={r.id}><td>{r.id}</td><td>{r.source}</td><td>{ago(r.started_at)}</td><td>{r.records}</td><td>{r.errors}</td><td className="mut">{r.message}</td></tr>)}
      </tbody></table>
    </div>
  );
}

function Customers() {
  const { data } = useTab('/admin/customers');
  return (
    <div className="card overflow"><table><thead><tr><th>Name</th><th>Email</th><th>Joined</th><th>Orders</th><th>Spent</th></tr></thead><tbody>
      {data?.map(c => <tr key={c.id}><td><b>{c.name}</b></td><td>{c.email}</td><td>{new Date(c.joined).toLocaleDateString('en-IN')}</td><td>{c.orders}</td><td>{inr(c.spent)}</td></tr>)}
    </tbody></table></div>
  );
}

function Payments() {
  const { data } = useTab('/admin/payments');
  return (
    <div className="card overflow"><table><thead><tr><th>Order</th><th>Amount</th><th>Method</th><th>Status</th><th>Reference</th><th>Date</th></tr></thead><tbody>
      {data?.map(p => <tr key={p.id}><td>#{p.order_id}</td><td>{inr(p.amount)}</td><td>{p.method}</td><td>{p.status}</td><td className="mut">{p.reference}</td><td>{new Date(p.created_at).toLocaleDateString('en-IN')}</td></tr>)}
    </tbody></table></div>
  );
}

// key: [icon, label, component]
const TABS = {
  dashboard: ['▦', 'Dashboard', Dashboard],
  vendors: ['🏪', 'Vendors', Vendors],
  products: ['📦', 'Products', Products],
  orders: ['🛒', 'Orders', Orders],
  customers: ['👥', 'Customers', Customers],
  categories: ['🏷', 'Categories', Categories],
  payments: ['💳', 'Payments', Payments],
  settlement: ['⇄', 'Payouts', Settlement],
  'price data': ['📈', 'Price data', PriceData],
};

function Admin() {
  const [tab, setTab] = useState('dashboard');
  const [, label, Pane] = TABS[tab];
  return (
    <div className="admin enter">
      <nav className="side card" aria-label="Admin sections">
        {Object.entries(TABS).map(([key, [icon, name]]) => (
          <button key={key} data-tab={key} className={key === tab ? 'on' : ''} aria-current={key === tab ? 'page' : undefined} onClick={() => setTab(key)}>
            <i aria-hidden="true">{icon}</i>{name}
          </button>
        ))}
      </nav>
      <div id="pane">
        {tab !== 'dashboard' && <h1>{label}</h1>}
        <Pane go={setTab} />
      </div>
    </div>
  );
}

export default function Page() { return <RequireRole role="admin"><Admin /></RequireRole>; }
