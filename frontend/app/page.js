'use client';
import { useEffect, useRef, useState } from 'react';
import CompareCard from '@/components/CompareCard';
import { PlatformLogo } from '@/components/ui';
import { api } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

export default function ComparePage() {
  const [f, setF] = useState({ q: '', sort: 'relevance', category: '', min_price: '', max_price: '', in_stock_only: false });
  const [off, setOff] = useState([]);                       // platforms the user unticked
  const set = k => e => setF(v => ({ ...v, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }));
  const search = useRef(null);

  const meta = useLoad(() => Promise.all([api('/platforms'), api('/compare/categories')]));
  const [platforms, cats] = meta.data || [[], []];
  const picked = platforms.filter(p => !off.includes(p.slug)).map(p => p.slug);
  const results = useLoad(() => api('/compare/search', { params: { ...f, platform: off.length ? picked : [], limit: 100 } }),
    [f, off, platforms.length], 220);

  useEffect(() => {
    const key = e => { if (e.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName)) { e.preventDefault(); search.current.focus(); } };
    addEventListener('keydown', key);
    return () => removeEventListener('keydown', key);
  }, []);

  const data = results.data;
  // delivery time and stock exist only for feed/demo data; recorded prices have neither
  const live = Boolean(data?.items.some(i => i.offers.some(o => o.delivery_minutes)));
  return (
    <div className="enter">
      <section className="hero">
        <h1>Compare real grocery prices</h1>
        <p>Blinkit, Zepto, Instamart and shops — real prices recorded by shoppers, each with its date and place.</p>
        <div className="search">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          <input ref={search} type="search" id="q" placeholder='Search "milk", "atta", "maggi"…' value={f.q} onChange={set('q')} autoComplete="off" /><kbd>/</kbd>
        </div>
      </section>

      <div className="tiles">
        <button className={`tile ${f.category ? '' : 'on'}`} onClick={() => setF(v => ({ ...v, category: '' }))}><span className="tile-img all">✨</span><span>All</span></button>
        {cats.map(c => (
          <button key={c.name} data-cat={c.name} className={`tile ${f.category === c.name ? 'on' : ''}`} onClick={() => setF(v => ({ ...v, category: c.name }))}>
            <span className="tile-img">{c.images.map(u => <img key={u} src={u} alt="" loading="lazy" />)}</span><span>{c.name}</span>
          </button>
        ))}
      </div>

      <div className="bar">
        <div className="pills">
          {platforms.map(p => (
            <label key={p.slug} className="pf" style={{ '--c': p.color }}>
              <input type="checkbox" checked={!off.includes(p.slug)} onChange={() => setOff(o => (o.includes(p.slug) ? o.filter(s => s !== p.slug) : [...o, p.slug]))} />
              <PlatformLogo slug={p.slug} color={p.color} name={p.name} />{p.name}
            </label>
          ))}
        </div>
        <span className="sp" />
        <select id="sort" value={f.sort} onChange={set('sort')}>
          <option value="relevance">Sort: Name</option><option value="price_asc">Price: low → high</option><option value="price_desc">Price: high → low</option>
          <option value="discount">Biggest discount</option>{live && <option value="fastest">Fastest delivery</option>}
        </select>
        <input type="number" min="0" placeholder="Min ₹" value={f.min_price} onChange={set('min_price')} />
        <input type="number" min="0" placeholder="Max ₹" value={f.max_price} onChange={set('max_price')} />
        {live && <label className="chk"><input type="checkbox" checked={f.in_stock_only} onChange={set('in_stock_only')} /> In stock only</label>}
      </div>

      {results.error && <p className="err">{results.error}</p>}
      {data && <div className="mut row"><span className="live"><i />{live ? 'Live prices' : 'Recorded prices'}</span> · {data.total} product{data.total === 1 ? '' : 's'}{f.category && <> in <b>{f.category}</b></>}</div>}
      <div className="grid pgrid">
        {!data && Array.from({ length: 8 }, (_, i) => <div key={i} className="skel p-s" />)}
        {data && (picked.length ? data.items : []).map((it, i) => <CompareCard key={it.id} item={it} index={i} />)}
        {data && (!data.total || !picked.length) && <div className="empty" style={{ gridColumn: '1/-1' }}>{f.q || f.category || off.length || f.min_price || f.max_price ? '😕 No products match your filters.' : 'Real prices are being downloaded. Reload in a few seconds.'}</div>}
      </div>
    </div>
  );
}
