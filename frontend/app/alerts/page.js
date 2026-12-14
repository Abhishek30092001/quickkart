'use client';
import { useState } from 'react';
import Link from 'next/link';
import { useApp } from '@/components/AppProvider';
import AlertDialog from '@/components/AlertDialog';
import { ProductImage } from '@/components/ui';
import { api, inr } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

export default function Alerts() {
  const { alerts, setAlert, city, ready } = useApp();
  const [editing, setEditing] = useState(null);
  const ids = alerts.map(a => a.id).join();
  const { data, error } = useLoad(async () => (ids ? api('/compare/items', { params: { id: ids.split(','), city } }) : []), [ids, city]);
  return (
    <div className="enter narrow">
      <h1>Price alerts</h1>
      <p className="mut">Saved on this device and checked each time you open the site. No email or notification is sent.</p>
      {error && <p className="err">{error}</p>}
      {data?.map(item => {
        const a = alerts.find(x => x.id === item.id);
        if (!a) return null;
        const hit = item.lowest_price != null && item.lowest_price <= a.target;
        return (
          <div key={item.id} className="card lrow">
            <div className="thumb"><ProductImage src={item.image_url} /></div>
            <div className="lname"><Link href={`/product/?id=${item.id}`}>{item.name}</Link>
              <span className="mut">Alert at {inr(a.target)} or less · now {inr(item.lowest_price)} on {item.best_platform}</span></div>
            <span className={`badge ${hit ? 'approved' : 'pending'}`}>{hit ? 'Price reached' : 'Watching'}</span>
            <button type="button" className="ghost sm" onClick={() => setEditing(item)}>Edit</button>
            <button type="button" className="red sm" onClick={() => setAlert(item.id, 0)}>Remove</button>
          </div>
        );
      })}
      {ready && !alerts.length && <div className="empty">No alerts yet. Press the bell on any product. <Link href="/search/">Browse products</Link></div>}
      {data && alerts.length > 0 && !data.length && <div className="empty">The products you were watching are not recorded{city && ` in ${city}`}.</div>}
      {editing && <AlertDialog item={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}
