'use client';
import { useApp } from '@/components/AppProvider';
import ProductCard from '@/components/ProductCard';
import { api } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

export default function Deals() {
  const { city } = useApp();
  const { data, error } = useLoad(() => api('/compare/search', { params: { discounted: true, sort: 'discount', limit: 100, city } }), [city]);
  return (
    <div className="enter">
      <h1>Price drops{city && ` in ${city}`}</h1>
      <p className="mut">Products whose recorded price was below the printed or usual price on the day it was seen.{data && ` ${data.total} found.`}</p>
      {error && <p className="err">{error}</p>}
      <div className="qgrid">
        {!data && !error && Array.from({ length: 8 }, (_, i) => <div key={i} className="skel p-s" />)}
        {data?.items.map(i => <ProductCard key={i.id} item={i} />)}
      </div>
      {data && !data.total && <div className="empty">No discounted products recorded{city && ` in ${city}`}.</div>}
    </div>
  );
}
