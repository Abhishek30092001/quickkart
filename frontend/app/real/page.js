'use client';
import { useState } from 'react';
import { useApp } from '@/components/AppProvider';
import LocationPicker, { useLocations } from '@/components/LocationPicker';
import { PlatformLogo, ProductImage } from '@/components/ui';
import { api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

const SELLERS = {
  blinkit: ['Blinkit', '#f8cb46'], zepto: ['Zepto', '#7b2cbf'], instamart: ['Swiggy Instamart', '#fc8019'],
  bigbasket: ['BigBasket', '#6ab04c'], store: ['Shops', '#64748b'], mandi: ['Mandi (wholesale)', '#16a34a'],
};
const PAGE = 24;
const day = iso => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });

export default function RealPrices() {
  const [q, setQ] = useState('');
  const [platform, setPlatform] = useState('');
  const [limit, setLimit] = useState(PAGE);
  const { city, setCity } = useApp();
  const cities = useLocations().data || [];
  const { data, error } = useLoad(() => api('/observed', { params: { q, platform, limit, city } }), [q, platform, limit, city], 250);
  const pick = value => { setPlatform(value); setLimit(PAGE); };

  return (
    <div className="enter">
      <section className="hero">
        <h1>Real prices, seen by real shoppers</h1>
        <p>Recorded from price tags and receipts, including Blinkit, Zepto and Instamart. These are dated observations, not live prices.</p>
        <div className="search">
          <input type="search" id="rq" value={q} maxLength={100} placeholder='Search "protein", "milk", "maggi"…' aria-label="Search real prices"
            onChange={e => { setQ(e.target.value); setLimit(PAGE); }} />
        </div>
      </section>
      <div className="where">
        <LocationPicker cities={cities} />
        <div className="chips">
          {cities.slice(0, 6).map(c => <button key={c.city} data-city={c.city} className={`chip ${city === c.city ? 'on' : ''}`} onClick={() => { setCity(city === c.city ? '' : c.city); setLimit(PAGE); }}>{c.city} <span>{c.products}</span></button>)}
        </div>
      </div>
      <div className="tabs plans">
        {[['', 'All'], ...Object.entries(SELLERS).filter(([k]) => k !== 'bigbasket').map(([k, v]) => [k, v[0]])].map(([k, label]) =>
          <button key={k} data-seller={k} className={platform === k ? 'on' : ''} onClick={() => pick(k)}>{label}</button>)}
      </div>
      {error && <p className="err">{error}</p>}
      {data && <p className="mut">{data.total} products{city ? ` recorded in ${city}` : ''} · source: <a href="https://prices.openfoodfacts.org" target="_blank" rel="noreferrer">Open Prices</a> contributors (ODbL)</p>}
      <div className="grid">
        {!data && !error && Array.from({ length: 4 }, (_, i) => <div key={i} className="skel p-s" />)}
        {data?.items.map(item => (
          <div key={item.code} className="card pcard rcard">
            <div className="media"><ProductImage src={item.image_url} alt={item.title} /></div>
            <h3>{item.title}</h3>
            <div className="mut">{[item.brand, item.quantity].filter(Boolean).join(' · ') || `Barcode ${item.code}`}</div>
            {item.prices.map((p, i) => {
              const [name, color] = SELLERS[p.platform];
              return (
                <div key={i} className="rrow">
                  <PlatformLogo slug={p.platform} color={color} name={p.store} />
                  <span className="rwhere"><b>{p.platform === 'store' ? p.store || 'Shop' : p.platform === 'mandi' ? `${p.store} (wholesale)` : name}</b><span className="mut">{[p.city, day(p.observed_on)].filter(Boolean).join(' · ')}</span></span>
                  <span className="rprice">{inr(p.price)}{p.mrp && <s className="mut">{inr(p.mrp)}</s>}</span>
                  {p.price === item.prices[0].price && item.prices[item.prices.length - 1].price > p.price && <span className="badge approved">lowest seen</span>}
                </div>
              );
            })}
            <a className="mut" href={item.source_url} target="_blank" rel="noreferrer">View source ↗</a>
          </div>
        ))}
      </div>
      {data && !data.items.length && <div className="empty">{q || platform || city ? 'Nothing found. Try another city or All India.' : 'Real prices have not been downloaded yet. It happens shortly after the server starts.'}</div>}
      {data && data.total > data.items.length && limit < 100 && <p><button className="ghost" id="more" onClick={() => setLimit(l => Math.min(l + PAGE, 100))}>Show more</button></p>}
      {data && data.total > 100 && limit >= 100 && <p className="mut">Showing the first 100. Search to narrow down.</p>}
    </div>
  );
}
