'use client';
import { createContext, useContext, useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';

const Ctx = createContext(null);
export const useApp = () => useContext(Ctx);

/** 3D tilt for any [data-tilt] element: event delegation, rAF-throttled, off for touch / reduced motion. */
function useTilt() {
  useEffect(() => {
    if (!matchMedia('(hover: hover) and (pointer: fine)').matches || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let cur = null, raf = 0;
    const reset = el => { cancelAnimationFrame(raf); el.classList.remove('is-tilting'); el.style.setProperty('--rx', '0deg'); el.style.setProperty('--ry', '0deg'); };
    const move = e => {
      const t = e.target.closest?.('[data-tilt]');
      if (cur && cur !== t) reset(cur);
      cur = t;
      if (!t) return;
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const r = t.getBoundingClientRect(), px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height, max = +t.dataset.tilt || 10;
        t.classList.add('is-tilting');
        t.style.setProperty('--ry', ((px - 0.5) * 2 * max).toFixed(2) + 'deg');
        t.style.setProperty('--rx', ((0.5 - py) * 2 * max).toFixed(2) + 'deg');
        t.style.setProperty('--mx', (px * 100).toFixed(1) + '%');
        t.style.setProperty('--my', (py * 100).toFixed(1) + '%');
      });
    };
    const leave = () => cur && reset(cur);
    document.addEventListener('pointermove', move, { passive: true });
    document.documentElement.addEventListener('mouseleave', leave);
    return () => { document.removeEventListener('pointermove', move); document.documentElement.removeEventListener('mouseleave', leave); };
  }, []);
}

export default function AppProvider({ children }) {
  const router = useRouter();
  const [ready, setReady] = useState(false);     // localStorage has been read
  const [user, setUser] = useState(null);
  const [cart, setCart] = useState([]);
  const [theme, setTheme] = useState('light');
  const [city, setCityState] = useState('');
  // saved on this device: favourite product ids, the comparison basket and price alerts
  const [favs, setFavs] = useState([]);
  const [basket, setBasket] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [toastState, setToast] = useState({ msg: '', bad: false, show: false });
  const timer = useRef(null);
  useTilt();

  const toast = (msg, bad = false) => {
    setToast({ msg, bad, show: true });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setToast(t => ({ ...t, show: false })), 2800);
  };
  const logout = () => { localStorage.removeItem('token'); localStorage.removeItem('user'); setUser(null); router.push('/login/'); };
  const login = ({ access_token, user }) => { localStorage.setItem('token', access_token); localStorage.setItem('user', JSON.stringify(user)); setUser(user); };

  useEffect(() => {
    const read = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
    setUser(localStorage.getItem('token') ? read('user', null) : null);
    setCart(read('cart', []));
    setCityState(localStorage.getItem('city') || '');
    setFavs(read('favs', [])); setBasket(read('basket', [])); setAlerts(read('alerts', []));
    setTheme(document.documentElement.dataset.theme || 'light');
    setReady(true);
    const expired = () => { logout(); toast('Session expired – sign in again', true); };
    window.addEventListener('session-expired', expired);
    if ('serviceWorker' in navigator && location.port !== '3000') navigator.serviceWorker.register('/sw.js').catch(() => {});
    return () => window.removeEventListener('session-expired', expired);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (ready) localStorage.setItem('cart', JSON.stringify(cart)); }, [cart, ready]);
  useEffect(() => { if (ready) localStorage.setItem('favs', JSON.stringify(favs)); }, [favs, ready]);
  useEffect(() => { if (ready) localStorage.setItem('basket', JSON.stringify(basket)); }, [basket, ready]);
  useEffect(() => { if (ready) localStorage.setItem('alerts', JSON.stringify(alerts)); }, [alerts, ready]);

  const setCity = value => { localStorage.setItem('city', value); setCityState(value); };
  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    localStorage.setItem('theme', next);
    setTheme(next);
  };
  const toggleFav = id => setFavs(f => (f.includes(id) ? f.filter(x => x !== id) : [...f, id]));
  /** Quantity of a product in the comparison basket; 0 removes it. */
  const setQty = (id, quantity) => setBasket(b => {
    const q = Math.min(20, Math.max(0, quantity));
    if (!q) return b.filter(l => l.id !== id);
    if (b.some(l => l.id === id)) return b.map(l => (l.id === id ? { ...l, quantity: q } : l));
    if (b.length >= 20) { toast('The basket holds up to 20 products', true); return b; }
    return [...b, { id, quantity: q }];
  });
  const setAlert = (id, target) => setAlerts(a => [...a.filter(x => x.id !== id), ...(target > 0 ? [{ id, target }] : [])]);
  const addToCart = p => {
    setCart(c => c.some(l => l.product_id === p.id)
      ? c.map(l => (l.product_id === p.id ? { ...l, quantity: Math.min(l.quantity + 1, p.stock) } : l))
      : [...c, { product_id: p.id, quantity: 1, name: p.name, price: p.price, stock: p.stock, vendor: p.vendor }]);
    toast(`Added ${p.name}`);
  };

  return (
    <Ctx.Provider value={{ ready, user, login, logout, cart, setCart, addToCart, theme, toggleTheme, toast, city, setCity,
      favs, toggleFav, basket, setQty, setBasket, alerts, setAlert }}>
      {children}
      <div id="toast" role="status" className={`${toastState.show ? 'show' : ''} ${toastState.bad ? 'bad' : ''}`}>{toastState.msg}</div>
    </Ctx.Provider>
  );
}
