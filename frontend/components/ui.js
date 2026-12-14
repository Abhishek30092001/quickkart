'use client';
import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useApp } from './AppProvider';

const GLYPH = { blinkit: 'b', zepto: 'Z', instamart: 'i', bigbasket: 'bb' };
const PLACEHOLDER = '/static/img/placeholder.svg';

/** Original badge marks, not the companies' artwork. */
export function PlatformLogo({ slug, color = '#888888', name = '' }) {
  const h = color.replace('#', '');
  const lum = (parseInt(h.slice(0, 2), 16) * 0.299 + parseInt(h.slice(2, 4), 16) * 0.587 + parseInt(h.slice(4, 6), 16) * 0.114) / 255;
  return <span className="plogo" aria-hidden="true" style={{ '--c': color, '--t': lum > 0.6 ? '#1f2937' : '#fff' }}>{GLYPH[slug] || (name[0] || '?').toUpperCase()}</span>;
}

export function ProductImage({ src, alt = '' }) {
  return <img src={src || PLACEHOLDER} alt={alt} loading="lazy"
    onError={e => { if (!e.currentTarget.src.endsWith(PLACEHOLDER)) e.currentTarget.src = PLACEHOLDER; }} />;
}

export const Badge = ({ status }) => <span className={`badge ${status}`}>{status}</span>;

/** Client-side route guard. The API enforces roles itself; this is only UX. */
export function RequireRole({ role, children }) {
  const { ready, user } = useApp();
  const router = useRouter();
  useEffect(() => { if (ready && user?.role !== role) router.replace('/login/'); }, [ready, user, role, router]);
  return user?.role === role ? children : null;
}
