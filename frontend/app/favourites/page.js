'use client';
import Link from 'next/link';
import { useApp } from '@/components/AppProvider';
import ProductCard from '@/components/ProductCard';
import { api } from '@/lib/api';
import { useLoad } from '@/lib/hooks';

export default function Favourites() {
  const { favs, city, ready } = useApp();
  const ids = favs.join();
  const { data, error } = useLoad(async () => (ids ? api('/compare/items', { params: { id: ids.split(','), city } }) : []), [ids, city]);
  return (
    <div className="enter">
      <h1>Favourites</h1>
      {error && <p className="err">{error}</p>}
      <div className="qgrid">{data?.map(i => <ProductCard key={i.id} item={i} />)}</div>
      {ready && !favs.length && <div className="empty">Nothing saved yet. Press the heart on any product. <Link href="/search/">Browse products</Link></div>}
      {data && favs.length > 0 && !data.length && <div className="empty">Your favourites are not recorded{city && ` in ${city}`}.</div>}
    </div>
  );
}
