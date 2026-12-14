'use client';
import { useState } from 'react';
import { useApp } from '@/components/AppProvider';
import { ProductImage } from '@/components/ui';
import { api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

export default function Shop() {
  const { addToCart, user } = useApp();
  const [f, setF] = useState({ q: '', category_id: '', sort: 'newest', min_price: '', max_price: '' });
  const [detail, setDetail] = useState(null);
  const set = k => e => setF(v => ({ ...v, [k]: e.target.value }));
  const cats = useLoad(() => api('/categories'));
  const products = useLoad(() => api('/products', { params: { ...f, limit: 100 } }), [f], 220);
  const canBuy = !user || user.role === 'customer';
  const add = p => p.stock > 0
    ? canBuy && <button className="sm" data-add={p.id} onClick={() => addToCart(p)}>Add to cart</button>
    : <span className="badge no">Sold out</span>;

  return (
    <div className="enter">
      <h1>Marketplace</h1>
      <div className="bar">
        <input type="search" placeholder="Search products…" value={f.q} onChange={set('q')} />
        <select value={f.category_id} onChange={set('category_id')}><option value="">All categories</option>{(cats.data || []).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
        <select value={f.sort} onChange={set('sort')}><option value="newest">Newest</option><option value="price_asc">Price: low → high</option><option value="price_desc">Price: high → low</option><option value="name">Name</option></select>
        <input type="number" min="0" placeholder="Min ₹" value={f.min_price} onChange={set('min_price')} />
        <input type="number" min="0" placeholder="Max ₹" value={f.max_price} onChange={set('max_price')} />
      </div>
      {products.error && <p className="err">{products.error}</p>}
      <div className="grid">
        {!products.data && Array.from({ length: 4 }, (_, i) => <div key={i} className="skel p-s" />)}
        {products.data?.items.map((p, i) => (
          <div key={p.id} className="card pcard reveal" style={{ '--i': Math.min(i, 10) }} data-tilt="11">
            <div className="media pop"><ProductImage src={p.image_url} alt={p.name} /></div>
            <h3><a href="#" onClick={e => { e.preventDefault(); setDetail(p); }}>{p.name}</a></h3>
            <div className="mut">{p.vendor} · {p.category || 'Uncategorised'}</div>
            <div className="row"><span className="price">{inr(p.price)}</span><span className="sp" />{add(p)}</div>
            {p.stock > 0 && p.stock < 10 && <div className="mut">🔥 Only {p.stock} left</div>}
            <span className="glare" />
          </div>
        ))}
        {products.data && !products.data.items.length && <div className="empty">Nothing found.</div>}
      </div>
      {detail && (
        <div className="modal" role="dialog" aria-modal="true" aria-label={detail.name} onClick={() => setDetail(null)} onKeyDown={e => e.key === 'Escape' && setDetail(null)}>
          <div className="card sheet" onClick={e => e.stopPropagation()}>
            <div className="media"><ProductImage src={detail.image_url} alt={detail.name} /></div>
            <div>
              <h2>{detail.name}</h2><p>{detail.description}</p>
              <p className="mut">Sold by {detail.vendor} · {detail.category} · {detail.stock} in stock</p>
              <p className="price">{inr(detail.price)}</p>
              <div className="row">{add(detail)}<button className="ghost sm" autoFocus onClick={() => setDetail(null)}>Close</button></div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
