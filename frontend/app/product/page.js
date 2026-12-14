'use client';
import { Suspense, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useApp } from '@/components/AppProvider';
import AlertDialog from '@/components/AlertDialog';
import Icon from '@/components/Icon';
import PriceHistory from '@/components/PriceHistory';
import ProductCard, { BasketButton, SellerTag } from '@/components/ProductCard';
import { ProductImage } from '@/components/ui';
import { api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';
import { day, sellerName, sellerUrl } from '@/lib/sellers';

function Product() {
  const id = useSearchParams().get('id');
  const router = useRouter();
  const { city, favs, toggleFav } = useApp();
  const [asking, setAsking] = useState(false);
  const { data, error } = useLoad(() => api(`/compare/items/${Number(id)}`, { params: { city } }), [id, city]);
  if (error) return <div className="empty">{error === 'Item not found' ? 'This product is no longer listed.' : error} <Link href="/search/">Browse products</Link></div>;
  if (!data) return <div className="skel p-s" />;
  const { item, history, similar } = data;
  const best = item.offers.find(o => o.is_lowest);
  const fav = favs.includes(item.id);
  const buy = best && sellerUrl(best, item.name);

  return (
    <div className="enter">
      <div className="pdp">
        <div className="pdp-img"><ProductImage src={item.image_url} alt={item.name} />{item.discount_pct > 0 && <span className="off">{item.discount_pct}% OFF</span>}</div>
        <div>
          <button type="button" className="link" onClick={() => router.back()}><Icon name="back" size={14} /> Back</button>
          <div className="row"><h1 className="sp">{item.name}</h1>
            <button type="button" className={`round ${fav ? 'on' : ''}`} aria-pressed={fav} aria-label="Favourite" onClick={() => toggleFav(item.id)}><Icon name="heart" filled={fav} /></button>
            <button type="button" className="ghost" onClick={() => setAsking(true)}><Icon name="bell" size={16} /> Set price alert</button></div>
          <p className="mut">{[item.size, `${item.offers.length} seller${item.offers.length === 1 ? '' : 's'} compared`, item.brand].filter(Boolean).join(' · ')}</p>
          {!data.in_city && <p className="note">Not recorded in {city}. Showing prices from all India.</p>}
          <div className="buyrow">
            {best && (buy
              ? <a className="buy" href={buy} target="_blank" rel="noreferrer">{['store', 'mandi'].includes(best.platform_slug) ? 'View price record' : `Find on ${sellerName(best)}`} · {inr(best.price)}</a>
              : <span className="buy">{sellerName(best)} · {inr(best.price)}</span>)}
            <BasketButton id={item.id} />
          </div>
          <div className="plist">
            {item.offers.map(o => (
              <div key={o.id} className="poffer">
                <div className="row"><SellerTag offer={o} />{o.delivery_minutes && <span className="mut">{o.delivery_minutes} min</span>}
                  {o.is_lowest && item.offers.length > 1 && <span className="cheap">Cheapest</span>}<span className="sp" />
                  {sellerUrl(o, item.name) && <a href={sellerUrl(o, item.name)} target="_blank" rel="noreferrer" className="mut">Open ↗</a>}</div>
                <div className="row"><span className="mut">{o.delivery_minutes ? o.title : `${o.title || o.platform} · seen ${day(o.last_updated)}`}</span><span className="sp" />
                  {o.mrp > o.price && <s>{inr(o.mrp)}</s>}<b className="price">{o.in_stock ? inr(o.price) : 'Out of stock'}</b></div>
                {o.unit_price != null && <div className="mut right">{inr(o.unit_price)}/{o.unit}</div>}
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="pdp two">
        <section className="card"><h2>Price history{city && data.in_city && ` in ${city}`}</h2><PriceHistory records={history} /></section>
        <section className="card"><h2>Product details</h2>
          <table><tbody>
            {[['Brand', item.brand], ['Category', item.category], ['Pack size', item.size], ['Barcode', /^\d+$/.test(item.code || '') && item.code]].filter(r => r[1])
              .map(([k, v]) => <tr key={k}><th>{k}</th><td>{v}</td></tr>)}
          </tbody></table>
          {/^\d+$/.test(item.code || '') && <p><a href={`https://prices.openfoodfacts.org/products/${item.code}`} target="_blank" rel="noreferrer">See the source records ↗</a></p>}
          {item.code?.startsWith('mandi-') && <p className="mut">Wholesale market price per kg, not a shop price. Source: <a href={item.offers[0].url} target="_blank" rel="noreferrer">data.gov.in daily mandi prices ↗</a></p>}
        </section>
      </div>

      {similar.length > 0 && <><h2 className="sec">Similar products</h2><div className="rail deals">{similar.map(i => <ProductCard key={i.id} item={i} />)}</div></>}
      {asking && <AlertDialog item={item} onClose={() => setAsking(false)} />}
    </div>
  );
}

export default function Page() { return <Suspense><Product /></Suspense>; }
