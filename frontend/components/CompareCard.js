'use client';
import { ago, inr } from '@/lib/api';
import { PlatformLogo, ProductImage } from './ui';

export default function CompareCard({ item, index }) {
  const best = item.offers.find(o => o.is_lowest);
  const off = Math.max(0, ...item.offers.map(o => o.discount_pct));
  return (
    <article className="card pc reveal" style={{ '--i': Math.min(index, 12) }} data-tilt="9">
      <div className="media pop"><ProductImage src={item.image_url} alt={item.name} />{off > 0 && <span className="ribbon">{off}% OFF</span>}</div>
      <h3 title={item.name}>{item.name}</h3>
      <div className="pc-best">
        {best ? <><span className="price">{inr(best.price)}</span><span className="on">on {best.platform}</span></> : <span className="mut">Unavailable everywhere</span>}
        {item.max_saving > 0 && <span className="save">Save {inr(item.max_saving)}</span>}
      </div>
      <div className="mini">
        {item.offers.map(o => (
          <div key={o.id} className={`mrow ${o.is_lowest ? 'low' : ''} ${o.in_stock ? '' : 'oos'}`} title={`${o.platform} · updated ${ago(o.last_updated)}`}>
            <PlatformLogo slug={o.platform_slug} color={o.color} name={o.platform} /><span className="mn">{o.platform}</span>
            {o.in_stock
              ? <><span className="eta">{o.delivery_minutes ? `${o.delivery_minutes} min` : ''}</span><b>{inr(o.price)}</b></>
              : <span className="badge no">Out of stock</span>}
          </div>
        ))}
      </div>
      <div className="mut pc-foot">Updated {ago(item.last_updated)}</div>
      <span className="glare" />
    </article>
  );
}
