'use client';
import { Badge, RequireRole } from '@/components/ui';
import { api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

function Orders() {
  const { data, error } = useLoad(() => api('/orders'));
  return (
    <div className="enter">
      <h1>My orders</h1>
      {error && <p className="err">{error}</p>}
      {data?.map(o => (
        <div key={o.id} className="card order" style={{ marginBottom: 12 }}>
          <div className="row"><b>Order #{o.id}</b><Badge status={o.status} /><span className="mut">{new Date(o.created_at).toLocaleString()}</span><span className="sp" /><b>{inr(o.total)}</b><span className="mut">{o.payment_method}</span></div>
          {o.parts.map(p => (
            <div key={p.id} style={{ marginTop: 8 }}>
              <span className="mut">Shipment from</span> <b>{p.vendor}</b> <Badge status={p.status} />
              <div className="mut">{p.items.map(i => `${i.product_name} × ${i.quantity}`).join(', ')} — {inr(p.subtotal)}</div>
            </div>
          ))}
        </div>
      ))}
      {data && !data.length && <div className="empty">No orders yet.</div>}
    </div>
  );
}

export default function Page() { return <RequireRole role="customer"><Orders /></RequireRole>; }
