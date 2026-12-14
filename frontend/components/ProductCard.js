'use client';
import { useState } from 'react';
import Link from 'next/link';
import { useApp } from './AppProvider';
import AlertDialog from './AlertDialog';
import Icon from './Icon';
import { ProductImage } from './ui';
import { inr } from '@/lib/api';
import { day, inkOn, sellerName } from '@/lib/sellers';

export function SellerTag({ offer }) {
  return <span className="stag" style={{ '--c': offer.color, color: inkOn(offer.color) }}>{offer.platform_slug === 'store' ? 'Shop' : offer.platform.replace('Swiggy ', '')}</span>;
}

/** "Add" button that becomes a quantity stepper once the product is in the basket. */
export function BasketButton({ id }) {
  const { basket, setQty } = useApp();
  const n = basket.find(l => l.id === id)?.quantity || 0;
  return n
    ? <span className="stepper"><button type="button" aria-label="One less" onClick={() => setQty(id, n - 1)}>−</button><b>{n}</b><button type="button" aria-label="One more" onClick={() => setQty(id, n + 1)}>+</button></span>
    : <button type="button" className="addbtn" onClick={() => setQty(id, 1)}>Add</button>;
}

export default function ProductCard({ item }) {
  const { favs, toggleFav, alerts } = useApp();
  const [asking, setAsking] = useState(false);
  const href = `/product/?id=${item.id}`;
  const fav = favs.includes(item.id);
  return (
    <article className="qcard">
      <div className="qimg">
        <Link href={href} tabIndex={-1}><ProductImage src={item.image_url} alt={item.name} /></Link>
        {item.discount_pct > 0 && <span className="off">{item.discount_pct}% OFF</span>}
        <span className="qacts">
          <button type="button" className={`round ${fav ? 'on' : ''}`} aria-pressed={fav} aria-label="Favourite" onClick={() => toggleFav(item.id)}><Icon name="heart" filled={fav} size={16} /></button>
          <button type="button" className={`round ${alerts.some(a => a.id === item.id) ? 'on' : ''}`} aria-label="Set price alert" onClick={() => setAsking(true)}><Icon name="bell" size={16} /></button>
        </span>
        <span className="qadd"><BasketButton id={item.id} /></span>
      </div>
      <div className="qbrand">{item.brand || item.category}</div>
      <h3><Link href={href} title={item.name}>{item.name}</Link></h3>
      <div className="orows">
        {item.offers.slice(0, 3).map(o => (
          <Link key={o.id} href={href} className={`orow ${o.is_lowest && item.offers.length > 1 ? 'low' : ''} ${o.in_stock ? '' : 'oos'}`} title={o.title || o.platform}>
            <span className="oline"><SellerTag offer={o} /><span className="mut">{o.delivery_minutes ? `${o.delivery_minutes} min` : day(o.last_updated)}</span>
              <span className="sp" />{o.mrp > o.price && <s>{inr(o.mrp)}</s>}<b>{o.in_stock ? inr(o.price) : 'Out of stock'}</b></span>
            <span className="oline mut"><span>{['store', 'mandi'].includes(o.platform_slug) ? sellerName(o) : item.size}</span><span className="sp" />{o.unit_price != null && <span>{inr(o.unit_price)}/{o.unit}</span>}</span>
          </Link>
        ))}
        {item.offers.length > 3 && <Link href={href} className="mut more">+{item.offers.length - 3} more sellers</Link>}
      </div>
      {asking && <AlertDialog item={item} onClose={() => setAsking(false)} />}
    </article>
  );
}
