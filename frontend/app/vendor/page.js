'use client';
import { useState } from 'react';
import { useApp } from '@/components/AppProvider';
import { Badge, RequireRole } from '@/components/ui';
import { api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

const NEXT = { pending: ['confirmed', 'cancelled'], confirmed: ['shipped', 'cancelled'], shipped: ['delivered'] };
const EMPTY = { id: '', name: '', description: '', image_url: '', price: '', stock: '', category_id: '' };

function Dashboard() {
  const { toast } = useApp();
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState('');
  const { data, error: loadError, reload } = useLoad(async () => {
    const me = await api('/vendor/me');
    if (me.status !== 'approved') return { me };
    const [products, orders, earnings, categories] = await Promise.all([api('/vendor/products'), api('/vendor/orders'), api('/vendor/earnings'), api('/categories')]);
    return { me, products, orders, earnings, categories };
  });
  if (!data) return <p className="err">{loadError}</p>;
  const { me, products, orders, earnings, categories } = data;
  if (me.status !== 'approved') return (
    <><h1>{me.shop_name}</h1><div className="card">Your vendor account is <Badge status={me.status} />.{' '}
      {me.status === 'pending' ? 'An administrator needs to approve it before you can list products.' : 'Contact support.'}</div></>
  );

  const act = async (fn, message) => { try { await fn(); toast(message); reload(); } catch (e) { toast(e.message, true); } };
  const set = k => e => setForm(v => ({ ...v, [k]: e.target.value }));
  const edit = p => setForm(Object.fromEntries(Object.keys(EMPTY).map(k => [k, p[k] ?? ''])));
  async function save(e) {
    e.preventDefault();
    const { id, ...body } = form;
    try {
      await api(id ? `/vendor/products/${id}` : '/vendor/products', { method: id ? 'PUT' : 'POST', body: { ...body, stock: +body.stock, category_id: body.category_id ? +body.category_id : null } });
      setForm(EMPTY); setError(''); toast('Saved'); reload();
    } catch (err) { setError(err.message); }
  }

  return (
    <div className="enter">
      <h1>{me.shop_name} <Badge status="approved" /> <span className="mut">commission {(me.commission_rate * 100).toFixed(1)}%</span></h1>
      <div className="stats">
        {[['Gross sales', earnings.gross], ['Commission', earnings.commission], ['Net earnings', earnings.net], ['Paid out', earnings.paid_out], ['Pending payout', earnings.pending_payout]]
          .map(([label, value]) => <div key={label} className="stat">{label}<b>{inr(value)}</b></div>)}
      </div>

      <h2>Orders</h2>
      <div className="card overflow">
        {orders.length ? (
          <table><thead><tr><th>#</th><th>Customer / ship to</th><th>Items</th><th>Subtotal</th><th>Payout</th><th>Status</th><th /></tr></thead><tbody>
            {orders.map(o => (
              <tr key={o.id}><td>{o.id}</td><td>{o.customer}<div className="mut">{o.shipping_address}</div></td>
                <td>{o.items.map((i, n) => <div key={n}>{i.product_name} × {i.quantity}</div>)}</td><td>{inr(o.subtotal)}</td>
                <td>{inr(o.vendor_payout)}<div className="mut">fee {inr(o.commission)}{o.settled ? ' · paid' : ''}</div></td>
                <td><Badge status={o.status} /></td>
                <td>{NEXT[o.status]?.map(s => <button key={s} data-os={`${o.id}:${s}`} className={`sm ${s === 'cancelled' ? 'red' : 'ghost'}`}
                  onClick={() => act(() => api(`/vendor/orders/${o.id}/status`, { method: 'PATCH', body: { status: s } }), 'Status updated')}>{s}</button>)}</td></tr>
            ))}
          </tbody></table>
        ) : <div className="empty">No orders yet.</div>}
      </div>

      <h2>Products</h2>
      <div className="two">
        <div className="card overflow">
          <table><thead><tr><th>Name</th><th>Price</th><th>Stock</th><th>Active</th><th /></tr></thead><tbody>
            {products.map(p => (
              <tr key={p.id}><td>{p.name}<div className="mut">{p.category}</div></td><td>{inr(p.price)}</td><td>{p.stock}</td><td>{p.is_active ? '✔' : '—'}</td>
                <td><button className="sm ghost" onClick={() => edit(p)}>Edit</button>{' '}
                  <button className="sm red" onClick={() => confirm('Delete this product?') && act(() => api(`/vendor/products/${p.id}`, { method: 'DELETE' }), 'Deleted')}>Delete</button></td></tr>
            ))}
          </tbody></table>
        </div>
        <form className="card stack" id="pf" onSubmit={save}>
          <h2 style={{ margin: 0 }}>{form.id ? 'Edit product' : 'Add product'}</h2>
          <label>Name<input name="name" required maxLength={200} value={form.name} onChange={set('name')} /></label>
          <label>Description<textarea rows={2} value={form.description} onChange={set('description')} /></label>
          <label>Image URL<input placeholder="https://…" value={form.image_url} onChange={set('image_url')} /></label>
          <div className="row">
            <label>Price ₹<input name="price" type="number" step="0.01" min="0.01" required value={form.price} onChange={set('price')} /></label>
            <label>Stock<input name="stock" type="number" min="0" required value={form.stock} onChange={set('stock')} /></label>
          </div>
          <label>Category<select value={form.category_id} onChange={set('category_id')}><option value="">—</option>{categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
          <div className="row"><button>Save</button><button type="button" className="ghost" onClick={() => setForm(EMPTY)}>Clear</button></div>
          <span className="err">{error}</span>
        </form>
      </div>
    </div>
  );
}

export default function Page() { return <RequireRole role="vendor"><Dashboard /></RequireRole>; }
