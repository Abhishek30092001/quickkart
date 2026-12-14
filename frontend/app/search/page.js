'use client';
import { Suspense, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useApp } from '@/components/AppProvider';
import Icon from '@/components/Icon';
import ProductCard from '@/components/ProductCard';
import { api } from '@/lib/api';
import { useLoad } from '@/lib/hooks';
import { inkOn } from '@/lib/sellers';

const SORTS = [['relevance', 'Relevance'], ['price_asc', 'Price: low to high'], ['price_desc', 'Price: high to low'],
  ['unit_price', 'Unit price: low to high'], ['discount', 'Discount: high to low']];
const PAGE = 24;

/** All filters live in the address bar, so a result page can be shared or reloaded. */
function Results() {
  const router = useRouter();
  const params = useSearchParams();
  const { city, setCity } = useApp();
  const [brandText, setBrandText] = useState('');
  const [open, setOpen] = useState(false);              // filter panel on phones
  const q = params.get('q') || '';
  const f = {
    sort: params.get('sort') || 'relevance', category: params.get('category') || '',
    platform: params.getAll('platform'), brand: params.getAll('brand'),
    min_price: params.get('min') || '', max_price: params.get('max') || '',
    discounted: params.get('discounted') === '1', in_stock_only: params.get('stock') === '1', max_minutes: params.get('minutes') || '',
  };
  const key = params.toString();
  const [limit, setLimit] = useState({ key, n: PAGE });
  const n = limit.key === key ? limit.n : PAGE;
  const res = useLoad(() => api('/compare/search', { params: { q, ...f, city, limit: n } }), [key, city, n], 150);
  const cats = useLoad(() => api('/compare/categories'));
  const data = res.data;
  const facets = data?.facets || { platforms: [], brands: [] };

  function update(name, value) {
    const next = new URLSearchParams(params.toString());
    next.delete(name);
    [].concat(value).filter(v => v !== '' && v !== false && v != null).forEach(v => next.append(name, v === true ? '1' : v));
    router.replace(`/search/?${next}`, { scroll: false });
  }
  const toggle = (name, value) => update(name, f[name].includes(value) ? f[name].filter(v => v !== value) : [...f[name], value]);
  const chip = (on, label, onClick) => <button type="button" className={`fchip ${on ? 'on' : ''}`} aria-pressed={on} onClick={onClick}>{label}</button>;
  const filtered = [...params.keys()].some(k => !['q', 'sort'].includes(k));
  const brands = facets.brands.filter(b => b.name.toLowerCase().includes(brandText.toLowerCase())).slice(0, 30);

  return (
    <div className="results enter">
      <button type="button" className="ghost fbtn" onClick={() => setOpen(o => !o)}><Icon name="filter" size={16} /> Filters</button>
      <aside className={`filters ${open ? 'open' : ''}`} aria-label="Filters">
        <div className="row"><b>Filters</b><span className="sp" />{filtered && <button type="button" className="link" onClick={() => router.replace(`/search/?q=${encodeURIComponent(q)}`)}>Clear</button>}</div>
        <h4>Sort</h4>
        {SORTS.map(([v, label]) => <label key={v}><input type="radio" name="sort" checked={f.sort === v} onChange={() => update('sort', v === 'relevance' ? '' : v)} />{label}</label>)}
        <h4>Availability</h4>
        <label><input type="checkbox" checked={f.discounted} onChange={e => update('discounted', e.target.checked)} />Discounted only</label>
        {facets.has_stock && <label><input type="checkbox" checked={f.in_stock_only} onChange={e => update('stock', e.target.checked)} />In stock only</label>}
        {facets.has_times && <label><input type="checkbox" checked={f.max_minutes === '10'} onChange={e => update('minutes', e.target.checked ? '10' : '')} />Under 10 min</label>}
        <h4>Sellers</h4>
        {facets.platforms.map(p => (
          <label key={p.slug}><input type="checkbox" checked={f.platform.includes(p.slug)} onChange={() => toggle('platform', p.slug)} />
            <span className="stag" style={{ '--c': p.color, color: inkOn(p.color) }}>{p.name.replace('Swiggy ', '')}</span><span className="sp" /><span className="mut">{p.count}</span></label>
        ))}
        <h4>Price (₹)</h4>
        <div className="row range">
          <input type="number" min="0" placeholder="Min" value={f.min_price} onChange={e => update('min', e.target.value)} aria-label="Minimum price" />
          <input type="number" min="0" placeholder="Max" value={f.max_price} onChange={e => update('max', e.target.value)} aria-label="Maximum price" />
        </div>
        <h4>Category</h4>
        <select value={f.category} onChange={e => update('category', e.target.value)} aria-label="Category">
          <option value="">All categories</option>{(cats.data || []).map(c => <option key={c.name} value={c.name}>{c.name}</option>)}
        </select>
        <h4>Brand</h4>
        <input type="search" placeholder="Search brands" value={brandText} onChange={e => setBrandText(e.target.value)} aria-label="Search brands" />
        <div className="blist">
          {brands.map(b => (
            <label key={b.name}><input type="checkbox" checked={f.brand.some(x => x.toLowerCase() === b.name.toLowerCase())}
              onChange={() => update('brand', f.brand.some(x => x.toLowerCase() === b.name.toLowerCase()) ? f.brand.filter(x => x.toLowerCase() !== b.name.toLowerCase()) : [...f.brand, b.name])} />
              <span className="bname">{b.name}</span><span className="sp" /><span className="mut">{b.count}</span></label>
          ))}
        </div>
      </aside>

      <section>
        <div className="row chiprow">
          {chip(f.sort === 'price_asc', 'Cheapest first', () => update('sort', f.sort === 'price_asc' ? '' : 'price_asc'))}
          {chip(f.discounted, 'On discount', () => update('discounted', !f.discounted))}
          {facets.has_stock && chip(f.in_stock_only, 'In stock', () => update('stock', !f.in_stock_only))}
          {facets.has_times && chip(f.max_minutes === '10', 'Under 10 min', () => update('minutes', f.max_minutes === '10' ? '' : '10'))}
        </div>
        {res.error && <p className="err">{res.error}</p>}
        {data && <p className="mut">{data.total} product{data.total === 1 ? '' : 's'}{q && <> for “{q}”</>}{f.category && <> in {f.category}</>}{city && <> · seen in {city}</>}</p>}
        <div className="qgrid">
          {!data && !res.error && Array.from({ length: 8 }, (_, i) => <div key={i} className="skel p-s" />)}
          {data?.items.map(i => <ProductCard key={i.id} item={i} />)}
        </div>
        {data && !data.total && (
          <div className="empty">No products match.{city && <> <button type="button" className="ghost sm" onClick={() => setCity('')}>Search all India</button></>}</div>
        )}
        {data && data.total > data.items.length && n < 96 && <p className="center"><button type="button" className="ghost" onClick={() => setLimit({ key, n: n + PAGE })}>Show more</button></p>}
        {data && data.total > 96 && n >= 96 && <p className="mut center">Showing the first 96. Narrow the search to see others.</p>}
      </section>
    </div>
  );
}

export default function Page() { return <Suspense><Results /></Suspense>; }
