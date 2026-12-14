'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useApp } from './AppProvider';

export default function Header() {
  const path = usePathname().replace(/(.)\/$/, '$1');
  const { user, cart, logout, theme, toggleTheme } = useApp();
  const count = cart.reduce((s, l) => s + l.quantity, 0);
  const link = (href, label) => <Link href={href} className={path === href ? 'on' : ''}>{label}</Link>;
  return (
    <header className="top">
      <Link className="brand" href="/"><span className="mark">⚡</span><span>B-POWER<small>compare · shop · save</small></span></Link>
      <nav>
        {link('/', 'Compare')}
        {link('/list', 'Smart list')}
        {link('/real', 'Real prices')}
        {link('/shop', 'Marketplace')}
        {(!user || user.role === 'customer') && link('/cart', <>Cart{count > 0 && <span className="pill">{count}</span>}</>)}
        {user?.role === 'customer' && link('/orders', 'My orders')}
        {user?.role === 'vendor' && link('/vendor', 'Vendor dashboard')}
        {user?.role === 'admin' && link('/admin', 'Admin')}
        {user
          ? <a href="#" id="lo" onClick={e => { e.preventDefault(); logout(); }}>Sign out ({user.name.split(' ')[0]})</a>
          : link('/login', 'Sign in')}
        <button className="icon" id="theme" onClick={toggleTheme} aria-label="Toggle theme">{theme === 'dark' ? '☀️' : '🌙'}</button>
      </nav>
    </header>
  );
}
