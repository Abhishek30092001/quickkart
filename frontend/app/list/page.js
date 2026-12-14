'use client';
import { useState } from 'react';
import { useApp } from '@/components/AppProvider';
import { PlatformLogo, ProductImage } from '@/components/ui';
import { api, inr } from '@/lib/api';

const PLANS = [['cheapest', '💰 Cheapest split'], ['single', '📦 One app only'], ['fastest', '⚡ Fastest']];
const EXAMPLE = '2 milk, atta, salt, 4 maggi, biscuits and toothpaste';

export default function SmartList() {
  const { city } = useApp();
  const [text, setText] = useState('');
  const [result, setResult] = useState(null);
  const [plan, setPlan] = useState('cheapest');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function run(fn) {
    setBusy(true); setError('');
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  const submit = e => { e.preventDefault(); run(async () => setResult(await api('/assistant/shopping-list', { method: 'POST', body: { text: text || EXAMPLE, city } }))); };

  // user swaps a product or changes a quantity -> re-optimise on the server
  const update = (index, change) => run(async () => {
    const items = result.items.map((l, i) => (i === index ? { ...l, ...change } : l));
    const basket = items.filter(l => l.match).map(l => ({ item_id: l.match.id, quantity: l.quantity }));
    setResult({ ...result, items, plans: basket.length ? await api('/assistant/plan', { method: 'POST', body: { items: basket, city } }) : null });
  });

  // recorded prices carry no delivery times or fees, and come from different places: then there is no basket to
  // "order", only the lowest recorded price per item
  const timed = Boolean(result?.plans?.cheapest.eta);
  const chosen = result?.plans?.[timed ? plan : 'cheapest'];
  return (
    <div className="enter">
      <section className="hero">
        <h1>Smart shopping list</h1>
        <p>Type your list the way you would say it. We find the products and the lowest recorded price for each.</p>
        <form onSubmit={submit} className="listbox">
          <textarea id="list" rows={3} maxLength={1000} value={text} onChange={e => setText(e.target.value)} placeholder={EXAMPLE} />
          <button disabled={busy}>{busy ? 'Working…' : 'Find best prices'}</button>
        </form>
      </section>
      {error && <p className="err">{error}</p>}
      {result && (
        <>
          <p className="mut">Read by {result.parser === 'ai' ? 'the AI parser' : 'the built-in parser'} · prices come only from the catalogue</p>
          <div className="two">
            <div className="card">
              <h2 style={{ marginTop: 0 }}>Your items</h2>
              {result.items.map((l, i) => (
                <div key={i} className="lline">
                  <div className="thumb">{l.match && <ProductImage src={l.match.image_url} />}</div>
                  <div className="lname"><span className="mut">“{l.query}”</span>
                    {l.match
                      ? <select value={l.match.id} onChange={e => update(i, { match: l.alternatives.find(a => a.id === +e.target.value) })}>
                          {l.alternatives.map(a => <option key={a.id} value={a.id}>{a.name} — from {inr(a.lowest_price)}</option>)}
                        </select>
                      : <span className="badge no">Not found</span>}
                  </div>
                  {l.match && <input type="number" min="1" max="20" value={l.quantity} aria-label="Quantity"
                    onChange={e => update(i, { quantity: Math.min(20, Math.max(1, +e.target.value || 1)) })} />}
                </div>
              ))}
            </div>
            {result.plans && (
              <div>
                {timed
                  ? <div className="tabs plans">{PLANS.map(([k, label]) => <button key={k} data-plan={k} className={plan === k ? 'on' : ''} onClick={() => setPlan(k)}>{label} · {inr(result.plans[k].total)}</button>)}</div>
                  : <h2 style={{ marginTop: 0 }}>Lowest recorded prices · {inr(chosen.total)}</h2>}
                {timed && result.plans.saving_vs_single > 0 && <p className="best"><span className="win">Splitting saves {inr(result.plans.saving_vs_single)} over using one app</span></p>}
                {chosen.groups.map(g => (
                  <div key={g.slug} className="card plan reveal">
                    <div className="row"><PlatformLogo slug={g.slug} color={g.color} name={g.platform} /><b>{g.platform}</b>{g.eta > 0 && <span className="mut">⏱ {g.eta} min</span>}<span className="sp" /><b>{inr(g.subtotal + g.delivery_fee)}</b></div>
                    {g.lines.map(line => <div key={line.item_id} className="row mut"><span>{line.name} × {line.quantity}
                      {!timed && <small> — {[line.seen_at, line.seen_on].filter(Boolean).join(', ')}</small>}</span><span className="sp" /><span>{inr(line.line_total)}</span></div>)}
                    {g.delivery_fee > 0 && <div className="row mut"><span>Delivery fee</span><span className="sp" /><span>{inr(g.delivery_fee)}</span></div>}
                  </div>
                ))}
                {!timed && <p className="mut">Delivery fees are not included. Prices are from different places and dates, so check them before you buy.</p>}
                {chosen.missing.length > 0 && <p className="err">Not available in this plan: {chosen.missing.join(', ')}</p>}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
