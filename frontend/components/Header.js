'use client';
import { Suspense, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useApp } from './AppProvider';
import Icon from './Icon';
import LocationPicker, { useLocations } from './LocationPicker';
import { api } from '@/lib/api';

/** Search box in the header: typing goes to the results page and updates it live. */
function HeaderSearch({ path }) {
  const router = useRouter();
  const q = useSearchParams().get('q') || '';
  const [text, setText] = useState(q);
  const typing = useRef(null);
  useEffect(() => { if (document.activeElement?.id !== 'hq') setText(q); }, [q]);
  const go = value => router[path === '/search' ? 'replace' : 'push'](`/search/?q=${encodeURIComponent(value.trim())}`);
  const change = e => {
    const value = e.target.value;
    setText(value);
    clearTimeout(typing.current);
    if (path === '/search') typing.current = setTimeout(() => go(value), 300);
  };
  return (
    <form className="hsearch" role="search" onSubmit={e => { e.preventDefault(); clearTimeout(typing.current); go(text); }}>
      <Icon name="search" /><input id="hq" type="search" value={text} onChange={change} placeholder="Search to compare prices" aria-label="Search products" autoComplete="off" />
    </form>
  );
}

function Location() {
  const { city, setCity } = useApp();
  const cities = useLocations().data || [];
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  useEffect(() => {
    const away = e => { if (!box.current?.contains(e.target)) setOpen(false); };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, []);
  return (
    <div className="loc" ref={box} onKeyDown={e => e.key === 'Escape' && setOpen(false)}>
      <button type="button" className="locbtn" aria-expanded={open} onClick={() => setOpen(o => !o)}><Icon name="pin" /><span>{city || 'All India'}</span><small>▾</small></button>
      {open && (
        <div className="locpop card">
          <b>Where are you?</b>
          <LocationPicker cities={cities} />
          <div className="chips">
            {[...cities].sort((a, b) => b.mandi - a.mandi).slice(0, 8).map(c => <button type="button" key={c.city} className={`chip ${city === c.city ? 'on' : ''}`}
              onClick={() => { setCity(c.city); setOpen(false); }}>{c.city} <span>{c.products}</span></button>)}
          </div>
          <p className="mut">Only cities where shoppers have recorded prices are listed.</p>
        </div>
      )}
    </div>
  );
}

export default function Header() {
  const path = usePathname().replace(/(.)\/$/, '$1');
  const { user, cart, logout, theme, toggleTheme, basket, alerts, city } = useApp();
  const [reached, setReached] = useState(0);

  // price alerts are checked whenever the site is opened or the alerts change
  useEffect(() => {
    if (!alerts.length) return setReached(0);
    api('/compare/items', { params: { id: alerts.map(a => a.id), city } })
      .then(items => setReached(items.filter(i => i.lowest_price != null && i.lowest_price <= alerts.find(a => a.id === i.id).target).length))
      .catch(() => {});
  }, [alerts, city]);

  const link = (href, icon, label, count) => (
    <Link href={href} className={path === href ? 'on' : ''}>
      {icon && <Icon name={icon} />}<span>{label}</span>{count > 0 && <span className="pill">{count}</span>}
    </Link>
  );
  return (
    <header className="top">
      <Link className="brand" href="/"><span className="mark">⚡</span><span>B-POWER<small>compare · shop · save</small></span></Link>
      <Location />
      {path === '/' ? <span className="sp" /> : <Suspense fallback={<span className="sp" />}><HeaderSearch path={path} /></Suspense>}
      <nav>
        {link('/deals', 'tag', 'Deals')}
        {link('/alerts', 'bell', 'Price alerts', reached)}
        {link('/basket', 'bag', 'Basket', basket.reduce((s, l) => s + l.quantity, 0))}
        {link('/shop', null, 'Shop')}
        {cart.length > 0 && (!user || user.role === 'customer') && link('/cart', null, 'Cart', cart.reduce((s, l) => s + l.quantity, 0))}
        {user?.role === 'customer' && link('/orders', null, 'My orders')}
        {user?.role === 'vendor' && link('/vendor', null, 'Vendor')}
        {user?.role === 'admin' && link('/admin', null, 'Admin')}
        {user
          ? <a href="#" id="lo" onClick={e => { e.preventDefault(); logout(); }}><Icon name="user" /><span>Sign out ({user.name.split(' ')[0]})</span></a>
          : link('/login', 'user', 'Sign in')}
        <button className="icon" id="theme" onClick={toggleTheme} aria-label="Toggle theme">{theme === 'dark' ? '☀️' : '🌙'}</button>
      </nav>
    </header>
  );
}
