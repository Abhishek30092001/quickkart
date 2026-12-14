'use client';
import { useState } from 'react';
import Link from 'next/link';
import { useApp } from '@/components/AppProvider';
import { BasketButton } from '@/components/ProductCard';
import { ProductImage } from '@/components/ui';
import { api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';
import { inkOn, sellerUrl } from '@/lib/sellers';

export default function Basket() {
  const { basket, setBasket, city, ready } = useApp();
  const [plan, setPlan] = useState('cheapest');
  const key = JSON.stringify(basket);
  const { data, error } = useLoad(async () => {
    if (!basket.length) return null;
    const items = await api('/compare/items', { params: { id: basket.map(l => l.id), city } });
    const lines = basket.filter(l => items.some(i => i.id === l.id)).map(l => ({ item_id: l.id, quantity: l.quantity }));
    return { items, plans: lines.length ? await api('/assistant/plan', { method: 'POST', body: { items: lines, city } }) : null };
  }, [key, city]);

  if (ready && !basket.length) return <><h1>Basket</h1><div className="empty">Your basket is empty. Press Add on any product to compare where to buy it. <Link href="/search/">Browse products</Link></div></>;
  if (!data) return error ? <p className="err">{error}</p> : <div className="skel p-s" />;
  const { items, plans } = data;
  const timed = Boolean(plans?.cheapest.eta);
  const chosen = plans && (timed ? plans[plan] : plans.cheapest);
  const gone = basket.length - items.length;

  return (
    <div className="enter">
      <div className="row"><h1 className="sp">Basket comparison</h1><button type="button" className="red sm" onClick={() => setBasket([])}>Empty basket</button></div>
      {error && <p className="err">{error}</p>}
      {gone > 0 && <p className="note">{gone} product{gone > 1 ? 's are' : ' is'} not recorded{city && ` in ${city}`} and left out.</p>}
      <div className="two">
        <div className="card">
          {items.map(i => (
            <div key={i.id} className="lline">
              <div className="thumb"><ProductImage src={i.image_url} /></div>
              <div className="lname"><Link href={`/product/?id=${i.id}`}>{i.name}</Link><span className="mut">from {inr(i.lowest_price)} on {i.best_platform}</span></div>
              <BasketButton id={i.id} />
            </div>
          ))}
        </div>
        {chosen && (
          <div>
            {timed
              ? <div className="tabs plans">{[['cheapest', 'Cheapest split'], ['single', 'One app only'], ['fastest', 'Fastest']].map(([k, label]) =>
                <button type="button" key={k} className={plan === k ? 'on' : ''} onClick={() => setPlan(k)}>{label} · {inr(plans[k].total)}</button>)}</div>
              : <h2 className="sec">Lowest recorded total: {inr(chosen.total)}</h2>}
            {plans.saving_vs_single > 0 && <p className="note good">Splitting saves {inr(plans.saving_vs_single)} over buying from one seller.</p>}
            {chosen.groups.map(g => (
              <div key={g.slug} className="card plan">
                <div className="row"><span className="stag" style={{ '--c': g.color, color: inkOn(g.color) }}>{g.platform}</span>{g.eta > 0 && <span className="mut">{g.eta} min</span>}<span className="sp" /><b>{inr(g.subtotal + g.delivery_fee)}</b></div>
                {g.lines.map(l => {
                  const url = sellerUrl({ platform_slug: g.slug }, l.name);
                  return (
                    <div key={l.item_id} className="row mut">
                      <span>{l.name} × {l.quantity}{!timed && <small> — {[l.seen_at, l.seen_on].filter(Boolean).join(', ')}</small>}</span>
                      <span className="sp" />{url && <a href={url} target="_blank" rel="noreferrer">Open ↗</a>}<span>{inr(l.line_total)}</span>
                    </div>
                  );
                })}
                {g.delivery_fee > 0 && <div className="row mut"><span>Delivery fee</span><span className="sp" /><span>{inr(g.delivery_fee)}</span></div>}
              </div>
            ))}
            {chosen.missing.length > 0 && <p className="err">Not available in this plan: {chosen.missing.join(', ')}</p>}
            {!timed && <p className="mut">Delivery fees are not included. Prices come from different places and dates, so check them before you buy.</p>}
          </div>
        )}
      </div>
    </div>
  );
}
