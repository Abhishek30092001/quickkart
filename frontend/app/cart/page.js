'use client';
import Link from 'next/link';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useApp } from '@/components/AppProvider';
import { api, inr } from '@/lib/api';

export default function Cart() {
  const { cart, setCart, user, toast } = useApp();
  const router = useRouter();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  if (!cart.length) return <><h1>Cart</h1><div className="empty">Your cart is empty. <Link href="/shop">Browse products</Link></div></>;

  const total = cart.reduce((s, l) => s + l.price * l.quantity, 0);
  const sellers = new Set(cart.map(l => l.vendor)).size;

  async function place(e) {
    e.preventDefault();
    if (user?.role !== 'customer') return router.push('/login/');
    const form = new FormData(e.currentTarget);
    setBusy(true); setError('');
    try {
      await api('/orders', { method: 'POST', body: { items: cart.map(({ product_id, quantity }) => ({ product_id, quantity })), shipping_address: form.get('addr'), payment_method: form.get('pay') } });
      setCart([]); toast('Order placed 🎉'); router.push('/orders/');
    } catch (err) { setError(err.message); setBusy(false); }
  }

  return (
    <div className="enter">
      <h1>Checkout</h1>
      <div className="two">
        <div className="card overflow">
          <table><thead><tr><th>Item</th><th>Qty</th><th>Price</th><th /></tr></thead><tbody>
            {cart.map(l => (
              <tr key={l.product_id}><td>{l.name}<div className="mut">{l.vendor}</div></td>
                <td><input type="number" min="1" max={l.stock} value={l.quantity} style={{ width: 70 }} aria-label="Quantity"
                  onChange={e => setCart(c => c.map(x => (x.product_id === l.product_id ? { ...x, quantity: Math.max(1, Math.min(+e.target.value || 1, l.stock)) } : x)))} /></td>
                <td>{inr(l.price * l.quantity)}</td>
                <td><button className="red sm" aria-label="Remove" onClick={() => setCart(c => c.filter(x => x.product_id !== l.product_id))}>✕</button></td></tr>
            ))}
          </tbody></table>
          <p className="row"><b className="sp">Total</b><span className="price">{inr(total)}</span></p>
          {sellers > 1 && <p className="mut">Your order will be split into {sellers} shipments, one per seller.</p>}
        </div>
        <form className="card stack" id="co" onSubmit={place}>
          <label>Shipping address<textarea name="addr" rows={3} required minLength={5} placeholder="Flat, street, city, PIN" /></label>
          <label>Payment<select name="pay"><option value="cod">Cash on delivery</option><option value="upi">UPI (mock)</option><option value="card">Card (mock)</option></select></label>
          <button disabled={busy}>{user?.role === 'customer' ? 'Place order' : 'Sign in to place order'}</button>
          <span className="err">{error}</span>
        </form>
      </div>
    </div>
  );
}
