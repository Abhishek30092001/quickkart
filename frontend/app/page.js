'use client';
import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useApp } from '@/components/AppProvider';
import Icon from '@/components/Icon';
import ProductCard from '@/components/ProductCard';
import { ProductImage } from '@/components/ui';
import { api } from '@/lib/api';
import { useLoad } from '@/lib/hooks';
import { inkOn } from '@/lib/sellers';

export default function Home() {
  const router = useRouter();
  const { city, setCity } = useApp();
  const [q, setQ] = useState('');
  const home = useLoad(() => api('/compare/home', { params: { city } }), [city]);
  const cats = useLoad(() => api('/compare/categories'));
  const d = home.data;

  return (
    <div className="enter">
      <section className="landing">
        <h1>Compare grocery prices across quick commerce apps</h1>
        <form className="bigsearch" role="search" onSubmit={e => { e.preventDefault(); router.push(`/search/?q=${encodeURIComponent(q.trim())}`); }}>
          <Icon name="search" size={20} /><input id="q" type="search" value={q} onChange={e => setQ(e.target.value)} placeholder="Search to compare prices" aria-label="Search products" autoComplete="off" />
        </form>
        <p className="mut">Real prices recorded by shoppers, each with its date. They are not live.</p>
      </section>

      {home.error && <p className="err">{home.error}</p>}
      {d && d.total === 0 && (
        <div className="empty">{city
          ? <>No recorded prices in {city} yet. <button type="button" className="ghost sm" onClick={() => setCity('')}>Show all India</button></>
          : 'Real prices are being downloaded. Reload in a few seconds.'}</div>
      )}

      {d && d.total > 0 && (
        <>
          <h2 className="sec">Prices from {d.sellers.length} seller{d.sellers.length === 1 ? '' : 's'}{city && ` in ${city}`}</h2>
          <div className="sellers">
            {d.sellers.map(s => (
              <Link key={s.slug} href={`/search/?platform=${s.slug}`} className="seller">
                <span className="stag big" style={{ '--c': s.color, color: inkOn(s.color) }}>{s.name}</span>
                <small>{s.minutes ? `${s.minutes} min` : `${s.count} products`}</small>
              </Link>
            ))}
          </div>
        </>
      )}

      <div className="sechead"><h2 className="sec">Shop by category</h2><Link href="/search/">All products</Link></div>
      <div className="rail">
        {(cats.data || []).map(c => (
          <Link key={c.name} href={`/search/?category=${encodeURIComponent(c.name)}`} className="cat">
            <span><ProductImage src={c.images[0]} /></span><b>{c.name}</b>
          </Link>
        ))}
      </div>

      {d?.local?.length > 0 && (
        <>
          <div className="sechead"><h2 className="sec">Prices in {city}</h2><Link href="/search/">See all {d.total}</Link></div>
          <div className="rail deals">{d.local.map(i => <ProductCard key={i.id} item={i} />)}</div>
          {d.local.some(i => i.code?.startsWith('mandi-')) && <p className="mut">“Wholesale” items are government mandi market rates per kg, not shop or app prices.</p>}
        </>
      )}

      {d?.brands.length > 0 && (
        <>
          <h2 className="sec">Popular brands</h2>
          <div className="rail">
            {d.brands.map(b => (
              <Link key={b.name} href={`/search/?brand=${encodeURIComponent(b.name)}`} className="brandc">
                <span><ProductImage src={b.image} /></span><b>{b.name}</b>
              </Link>
            ))}
          </div>
        </>
      )}

      {d?.deals.length > 0 && (
        <>
          <div className="sechead"><h2 className="sec">Price drops</h2><Link href="/deals">See all {d.deal_count}</Link></div>
          <div className="rail deals">
            {d.deals.map(i => <ProductCard key={i.id} item={i} />)}
            <Link href="/deals" className="seeall"><span className="round"><Icon name="arrow" /></span><b>See all deals</b></Link>
          </div>
        </>
      )}
    </div>
  );
}
