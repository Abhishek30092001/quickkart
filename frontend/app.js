/* B-POWER single-page app. Vanilla JS, no build step.
   Routes: #/compare  #/shop  #/cart  #/orders  #/vendor  #/admin  #/login */
const $app = document.getElementById('app');
const state = { user: JSON.parse(localStorage.getItem('user') || 'null'), token: localStorage.getItem('token'),
                cart: JSON.parse(localStorage.getItem('cart') || '[]') };

// ---------------------------------------------------------------- helpers
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const inr = n => n == null ? '—' : '₹' + Number(n).toLocaleString('en-IN', { maximumFractionDigits: 2 });
const debounce = (fn, ms = 300) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
function ago(iso) {
  const s = Math.max(0, (Date.now() - new Date(iso)) / 1000);
  if (s < 60) return 'just now';
  if (s < 3600) return Math.floor(s / 60) + ' min ago';
  if (s < 86400) return Math.floor(s / 3600) + ' h ago';
  return Math.floor(s / 86400) + ' d ago';
}
function toast(msg, bad) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.className = 'show' + (bad ? ' bad' : '');
  clearTimeout(toast.t); toast.t = setTimeout(() => t.className = '', 2800);
}
async function api(path, { method = 'GET', body, params } = {}) {
  const qs = params ? '?' + new URLSearchParams(Object.entries(params).flatMap(([k, v]) =>
    Array.isArray(v) ? v.map(x => [k, x]) : (v === '' || v == null || v === false ? [] : [[k, v]]))) : '';
  const res = await fetch('/api' + path + qs, {
    method, headers: { ...(body ? { 'Content-Type': 'application/json' } : {}),
      ...(state.token ? { Authorization: 'Bearer ' + state.token } : {}) },
    body: body ? JSON.stringify(body) : undefined });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && state.token) { logout(true); }
    const detail = data.errors ? data.errors.map(e => `${e.field}: ${e.message}`).join('; ') : data.detail;
    throw new Error(detail || res.statusText);
  }
  return data;
}
const save = () => {
  localStorage.setItem('cart', JSON.stringify(state.cart));
  if (state.token) { localStorage.setItem('token', state.token); localStorage.setItem('user', JSON.stringify(state.user)); }
  else { localStorage.removeItem('token'); localStorage.removeItem('user'); }
};
function logout(expired) { state.user = state.token = null; save(); if (expired) toast('Session expired – sign in again', true); location.hash = '#/login'; renderNav(); }
const guard = (fn) => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message, true); } };

// ---------------------------------------------------------------- platform logos (original badge marks, not the companies' artwork)
const GLYPH = { blinkit: 'b', zepto: 'Z', instamart: 'i', bigbasket: 'bb' };
function plogo(slug, color, name = '') {
  const h = (color || '#888').replace('#', ''), lum = (parseInt(h.slice(0, 2), 16) * .299 + parseInt(h.slice(2, 4), 16) * .587 + parseInt(h.slice(4, 6), 16) * .114) / 255;
  return `<span class="plogo" style="--c:${esc(color)};--t:${lum > .6 ? '#1f2937' : '#fff'}" aria-hidden="true">${esc(GLYPH[slug] || (name[0] || '?').toUpperCase())}</span>`;
}
const imgTag = (src, alt) => `<img src="${esc(src || '/static/img/placeholder.svg')}" alt="${esc(alt)}" loading="lazy" onerror="this.onerror=null;this.src='/static/img/placeholder.svg'">`;

// ---------------------------------------------------------------- theme
function setTheme(t) { document.documentElement.dataset.theme = t; localStorage.setItem('theme', t); renderNav(); }

// ---------------------------------------------------------------- 3D tilt (event delegation, rAF-throttled, off for touch / reduced motion)
(function tilt() {
  if (!matchMedia('(hover: hover) and (pointer: fine)').matches || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  let cur = null, raf = 0;
  const reset = el => { el.classList.remove('is-tilting'); el.style.setProperty('--rx', '0deg'); el.style.setProperty('--ry', '0deg'); };
  document.addEventListener('pointermove', e => {
    const t = e.target.closest?.('[data-tilt]');
    if (cur && cur !== t) reset(cur);
    cur = t;
    if (!t) return;
    cancelAnimationFrame(raf);
    raf = requestAnimationFrame(() => {
      const r = t.getBoundingClientRect(), px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height, max = +t.dataset.tilt || 10;
      t.classList.add('is-tilting');
      t.style.setProperty('--ry', ((px - .5) * 2 * max).toFixed(2) + 'deg');
      t.style.setProperty('--rx', ((.5 - py) * 2 * max).toFixed(2) + 'deg');
      t.style.setProperty('--mx', (px * 100).toFixed(1) + '%'); t.style.setProperty('--my', (py * 100).toFixed(1) + '%');
    });
  }, { passive: true });
  document.documentElement.addEventListener('mouseleave', () => cur && reset(cur));
})();

// ---------------------------------------------------------------- nav + router
function renderNav() {
  const r = (location.hash || '#/compare').split('?')[0];
  const link = (h, label) => `<a href="${h}" class="${r === h ? 'on' : ''}">${label}</a>`;
  const n = state.cart.reduce((s, l) => s + l.quantity, 0);
  const u = state.user;
  document.getElementById('nav').innerHTML =
    link('#/compare', 'Compare prices') + link('#/shop', 'Marketplace') +
    (!u || u.role === 'customer' ? link('#/cart', `Cart${n ? `<span class="pill">${n}</span>` : ''}`) : '') +
    (u?.role === 'customer' ? link('#/orders', 'My orders') : '') +
    (u?.role === 'vendor' ? link('#/vendor', 'Vendor dashboard') : '') +
    (u?.role === 'admin' ? link('#/admin', 'Admin') : '') +
    (u ? `<a href="#" id="lo">Sign out (${esc(u.name.split(' ')[0])})</a>` : link('#/login', 'Sign in')) +
    `<button class="icon" id="theme" title="Toggle theme" aria-label="Toggle theme">${document.documentElement.dataset.theme === 'dark' ? '☀️' : '🌙'}</button>`;
  document.getElementById('theme').onclick = () => setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
  document.getElementById('lo')?.addEventListener('click', e => { e.preventDefault(); logout(); });
}
const routes = { '#/compare': pageCompare, '#/shop': pageShop, '#/cart': pageCart, '#/orders': pageOrders,
                 '#/vendor': pageVendor, '#/admin': pageAdmin, '#/login': pageLogin };
function route() {
  const key = (location.hash || '#/compare').split('?')[0];
  renderNav();
  const needs = { '#/orders': 'customer', '#/vendor': 'vendor', '#/admin': 'admin' }[key];
  if (needs && state.user?.role !== needs) { location.hash = '#/login'; return; }
  $app.classList.remove('enter'); void $app.offsetWidth; $app.classList.add('enter');
  window.scrollTo({ top: 0 });
  (routes[key] || pageCompare)().catch(e => $app.innerHTML = `<p class="err">${esc(e.message)}</p>`);
}
addEventListener('hashchange', route);

// ---------------------------------------------------------------- 1. price comparison
async function pageCompare() {
  $app.innerHTML = `<section class="hero"><h1>Compare quick-commerce prices instantly</h1>
      <p>Blinkit, Zepto, Instamart & BigBasket — lowest price, delivery time and stock in one place.</p>
      <div class="search"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
        <input type="search" id="q" placeholder='Search "milk", "atta", "maggi"…' autofocus autocomplete="off"><kbd>/</kbd></div></section>
    <div class="tiles" id="tiles">${'<div class="skel tile-s"></div>'.repeat(8)}</div>
    <div class="bar"><div class="pills" id="plats"></div><span class="sp"></span>
      <select id="sort"><option value="relevance">Sort: Name</option><option value="price_asc">Price: low → high</option>
        <option value="price_desc">Price: high → low</option><option value="discount">Biggest discount</option><option value="fastest">Fastest delivery</option></select>
      <input type="number" id="min" placeholder="Min ₹" min="0"><input type="number" id="max" placeholder="Max ₹" min="0">
      <label class="chk"><input type="checkbox" id="stock"> In stock only</label></div>
    <div id="meta" class="mut row"></div><div class="grid pgrid" id="results">${'<div class="skel p-s"></div>'.repeat(8)}</div>`;
  const [platforms, cats] = await Promise.all([api('/platforms'), api('/compare/categories')]);
  let cat = window._cat || '';
  plats.innerHTML = platforms.map(p => `<label class="pf" style="--c:${esc(p.color)}"><input type="checkbox" value="${esc(p.slug)}" checked>${plogo(p.slug, p.color, p.name)}${esc(p.name)}</label>`).join('');
  const drawTiles = () => tiles.innerHTML = `<button class="tile ${cat ? '' : 'on'}" data-cat=""><span class="tile-img all">✨</span><span>All</span></button>` +
    cats.map(c => `<button class="tile ${cat === c.name ? 'on' : ''}" data-cat="${esc(c.name)}"><span class="tile-img">${c.images.map((u, i) => `<img src="${esc(u)}" alt="" loading="lazy" style="--k:${i}" onerror="this.style.display='none'">`).join('')}</span><span>${esc(c.name)}</span></button>`).join('');
  drawTiles();
  let seq = 0;
  const run = guard(async () => {
    const mine = ++seq;                                   // ignore out-of-order responses while typing fast
    const picked = [...document.querySelectorAll('#plats input:checked')].map(i => i.value);
    const data = await api('/compare/search', { params: {
      q: q.value, sort: sort.value, category: cat, min_price: min.value, max_price: max.value,
      in_stock_only: stock.checked, platform: picked.length === platforms.length ? [] : picked, limit: 100 } });
    if (mine !== seq) return;
    meta.innerHTML = `<span class="live"><i></i>Live prices</span> · ${data.total} product${data.total === 1 ? '' : 's'}${cat ? ` in <b>${esc(cat)}</b>` : ''}`;
    results.innerHTML = data.items.map((it, n) => compareCard(it, n)).join('') || '<div class="empty" style="grid-column:1/-1">😕 No products match your filters.</div>';
  });
  tiles.onclick = e => { const t = e.target.closest('[data-cat]'); if (!t) return; cat = window._cat = t.dataset.cat; drawTiles(); run(); };
  const d = debounce(run, 220);
  [q, min, max].forEach(e => e.addEventListener('input', d));
  [sort, stock, plats].forEach(e => e.addEventListener('change', run));
  addEventListener('keydown', function k(e) { if (!document.getElementById('q')) return removeEventListener('keydown', k);
    if (e.key === '/' && document.activeElement.tagName !== 'INPUT') { e.preventDefault(); q.focus(); } });
  run();
}
function compareCard(it, idx) {
  const i = Math.min(idx, 12), best = it.offers.find(o => o.is_lowest);
  const off = Math.max(0, ...it.offers.map(o => o.discount_pct));
  return `<article class="card pc reveal" style="--i:${i}" data-tilt="9">
    <div class="media pop">${imgTag(it.image_url, it.name)}${off ? `<span class="ribbon">${off}% OFF</span>` : ''}</div>
    <h3 title="${esc(it.name)}">${esc(it.name)}</h3>
    <div class="pc-best">${best ? `<span class="price">${inr(best.price)}</span><span class="on">on ${esc(best.platform)}</span>` : '<span class="mut">Unavailable everywhere</span>'}
      ${it.max_saving > 0 ? `<span class="save">Save ${inr(it.max_saving)}</span>` : ''}</div>
    <div class="mini">${it.offers.map(o => `<div class="mrow ${o.is_lowest ? 'low' : ''} ${o.in_stock ? '' : 'oos'}" style="--c:${esc(o.color)}" title="${esc(o.platform)} · updated ${esc(ago(o.last_updated))}">
      ${plogo(o.platform_slug, o.color, o.platform)}<span class="mn">${esc(o.platform)}</span>
      ${o.in_stock ? `<span class="eta">${o.delivery_minutes ? o.delivery_minutes + ' min' : ''}</span><b>${inr(o.price)}</b>` : '<span class="badge no">Out of stock</span>'}</div>`).join('')}</div>
    <div class="mut pc-foot">Updated ${ago(it.last_updated)}</div><span class="glare"></span></article>`;
}

// ---------------------------------------------------------------- 2. marketplace (customer)
async function pageShop() {
  const cats = await api('/categories');
  $app.innerHTML = `<h1>Marketplace</h1><div class="bar">
    <input type="search" id="q" placeholder="Search products…">
    <select id="cat"><option value="">All categories</option>${cats.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select>
    <select id="sort"><option value="newest">Newest</option><option value="price_asc">Price: low → high</option>
      <option value="price_desc">Price: high → low</option><option value="name">Name</option></select>
    <input type="number" id="min" placeholder="Min ₹"><input type="number" id="max" placeholder="Max ₹"></div>
    <div class="grid" id="grid"></div><div id="detail"></div>`;
  const run = guard(async () => {
    const d = await api('/products', { params: { q: q.value, category_id: cat.value, sort: sort.value, min_price: min.value, max_price: max.value } });
    window._products = Object.fromEntries(d.items.map(p => [p.id, p]));
    grid.innerHTML = d.items.map((p, n) => `<div class="card pcard reveal" style="--i:${Math.min(n, 10)}" data-tilt="11"><div class="media pop">${imgTag(p.image_url, p.name)}</div>
      <h3><a href="#" data-detail="${p.id}">${esc(p.name)}</a></h3><div class="mut">${esc(p.vendor)} · ${esc(p.category || 'Uncategorised')}</div>
      <div class="row"><span class="price">${inr(p.price)}</span><span class="sp"></span>
      ${p.stock > 0 ? `<button class="sm" data-add="${p.id}">Add to cart</button>` : '<span class="badge no">Sold out</span>'}</div>
      ${p.stock > 0 && p.stock < 10 ? `<div class="mut">🔥 Only ${p.stock} left</div>` : ''}<span class="glare"></span></div>`).join('') || '<div class="empty">Nothing found.</div>';
  });
  const d = debounce(run);
  [q, min, max].forEach(e => e.addEventListener('input', d)); [cat, sort].forEach(e => e.addEventListener('change', run));
  grid.addEventListener('click', e => {
    const a = e.target.closest('[data-add]'), v = e.target.closest('[data-detail]');
    if (a) addToCart(+a.dataset.add);
    if (v) { e.preventDefault(); showDetail(window._products[+v.dataset.detail]); }
  });
  run();
}
function showDetail(p) {
  detail.innerHTML = `<div class="card reveal" style="margin-top:18px"><div class="two"><div class="media">${imgTag(p.image_url, p.name)}</div>
    <div><h2 style="margin-top:0">${esc(p.name)}</h2><p>${esc(p.description)}</p><p class="mut">Sold by ${esc(p.vendor)} · ${esc(p.category || '')} · ${p.stock} in stock</p>
    <div class="price">${inr(p.price)}</div><p><button data-add2="${p.id}" ${p.stock ? '' : 'disabled'}>Add to cart</button></p></div></div></div>`;
  detail.querySelector('[data-add2]').onclick = () => addToCart(p.id);
  detail.scrollIntoView({ behavior: 'smooth' });
}
function addToCart(id) {
  const p = window._products?.[id]; if (!p) return;
  const line = state.cart.find(l => l.product_id === id);
  if (line) line.quantity = Math.min(line.quantity + 1, p.stock); else state.cart.push({ product_id: id, quantity: 1, name: p.name, price: p.price, stock: p.stock, vendor: p.vendor });
  save(); renderNav(); toast(`Added ${p.name}`);
}

async function pageCart() {
  const total = state.cart.reduce((s, l) => s + l.price * l.quantity, 0);
  if (!state.cart.length) { $app.innerHTML = '<h1>Cart</h1><div class="empty">Your cart is empty. <a href="#/shop">Browse products</a></div>'; return; }
  const vendors = [...new Set(state.cart.map(l => l.vendor))];
  $app.innerHTML = `<h1>Checkout</h1><div class="two"><div class="card"><table><thead><tr><th>Item</th><th>Qty</th><th>Price</th><th></th></tr></thead><tbody>
    ${state.cart.map((l, i) => `<tr><td>${esc(l.name)}<div class="mut">${esc(l.vendor)}</div></td>
      <td><input type="number" min="1" max="${l.stock}" value="${l.quantity}" data-q="${i}" style="width:70px"></td>
      <td>${inr(l.price * l.quantity)}</td><td><button class="red sm" data-rm="${i}">✕</button></td></tr>`).join('')}</tbody></table>
      <p class="row"><b class="sp">Total</b><span class="price">${inr(total)}</span></p>
      ${vendors.length > 1 ? `<p class="mut">Your order will be split into ${vendors.length} shipments, one per seller.</p>` : ''}</div>
    <form class="card stack" id="co"><label>Shipping address<textarea name="addr" rows="3" required minlength="5" placeholder="Flat, street, city, PIN"></textarea></label>
      <label>Payment<select name="pay"><option value="cod">Cash on delivery</option><option value="upi">UPI (mock)</option><option value="card">Card (mock)</option></select></label>
      <button>${state.user?.role === 'customer' ? 'Place order' : 'Sign in to place order'}</button><span class="err" id="e"></span></form></div>`;
  $app.querySelectorAll('[data-q]').forEach(i => i.onchange = () => { state.cart[+i.dataset.q].quantity = Math.max(1, Math.min(+i.value || 1, state.cart[+i.dataset.q].stock)); save(); pageCart(); renderNav(); });
  $app.querySelectorAll('[data-rm]').forEach(b => b.onclick = () => { state.cart.splice(+b.dataset.rm, 1); save(); pageCart(); renderNav(); });
  co.onsubmit = async e => {
    e.preventDefault();
    if (state.user?.role !== 'customer') { location.hash = '#/login'; return; }
    try {
      await api('/orders', { method: 'POST', body: { items: state.cart.map(l => ({ product_id: l.product_id, quantity: l.quantity })),
        shipping_address: co.addr.value, payment_method: co.pay.value } });
      state.cart = []; save(); toast('Order placed 🎉'); location.hash = '#/orders';
    } catch (err) { e_.textContent = err.message; }
  };
  const e_ = document.getElementById('e');
}

async function pageOrders() {
  const orders = await api('/orders');
  $app.innerHTML = `<h1>My orders</h1>` + (orders.map(o => `<div class="card" style="margin-bottom:12px">
    <div class="row"><b>Order #${o.id}</b><span class="badge ${o.status}">${o.status}</span><span class="mut">${new Date(o.created_at).toLocaleString()}</span>
    <span class="sp"></span><b>${inr(o.total)}</b><span class="mut">${esc(o.payment_method)}</span></div>
    ${o.parts.map(p => `<div style="margin-top:8px"><span class="mut">Shipment from</span> <b>${esc(p.vendor)}</b> <span class="badge ${p.status}">${p.status}</span>
      <div class="mut">${p.items.map(i => `${esc(i.product_name)} × ${i.quantity}`).join(', ')} — ${inr(p.subtotal)}</div></div>`).join('')}
    </div>`).join('') || '<div class="empty">No orders yet.</div>');
}

// ---------------------------------------------------------------- auth
async function pageLogin() {
  $app.innerHTML = `<h1>Sign in</h1><div class="two">
    <form class="card stack" id="lf"><h2 style="margin:0">Sign in</h2><label>Email<input name="email" type="email" required></label>
      <label>Password<input name="password" type="password" required></label><button>Sign in</button><span class="err" id="le"></span>
      <p class="mut">Demo (password <code>Password@123</code>): customer@bpower-demo.com · techhub@bpower-demo.com (vendor) · admin@bpower-demo.com</p></form>
    <form class="card stack" id="rf"><h2 style="margin:0">Create account</h2>
      <label>Name<input name="name" required></label><label>Email<input name="email" type="email" required></label>
      <label>Password (min 8)<input name="password" type="password" minlength="8" required></label>
      <label class="chk"><input type="checkbox" name="vendor"> I want to sell (vendor account, needs admin approval)</label>
      <div id="vf" hidden><label>Shop name<input name="shop"></label><label>About your shop<textarea name="desc" rows="2"></textarea></label></div>
      <button>Register</button><span class="err" id="re"></span></form></div>`;
  rf.vendor.onchange = () => vf.hidden = !rf.vendor.checked;
  const done = ({ access_token, user }) => { state.token = access_token; state.user = user; save(); renderNav();
    location.hash = { vendor: '#/vendor', admin: '#/admin' }[user.role] || '#/compare'; };
  lf.onsubmit = async e => { e.preventDefault(); try { done(await api('/auth/login', { method: 'POST', body: { email: lf.email.value, password: lf.password.value } })); } catch (x) { le.textContent = x.message; } };
  rf.onsubmit = async e => { e.preventDefault();
    const v = rf.vendor.checked, b = { name: rf.name.value, email: rf.email.value, password: rf.password.value };
    try { done(await api(v ? '/auth/register-vendor' : '/auth/register', { method: 'POST', body: v ? { ...b, shop_name: rf.shop.value, description: rf.desc.value } : b })); } catch (x) { re.textContent = x.message; } };
}

// ---------------------------------------------------------------- vendor dashboard
async function pageVendor() {
  const me = await api('/vendor/me');
  if (me.status !== 'approved') {
    $app.innerHTML = `<h1>${esc(me.shop_name)}</h1><div class="card">Your vendor account is <span class="badge ${me.status}">${me.status}</span>.
      ${me.status === 'pending' ? 'An administrator needs to approve it before you can list products.' : 'Contact support.'}</div>`; return;
  }
  const [prods, orders, earn, cats] = await Promise.all([api('/vendor/products'), api('/vendor/orders'), api('/vendor/earnings'), api('/categories')]);
  $app.innerHTML = `<h1>${esc(me.shop_name)} <span class="badge approved">approved</span> <span class="mut">commission ${(me.commission_rate * 100).toFixed(1)}%</span></h1>
    <div class="stats"><div class="stat">Gross sales<b>${inr(earn.gross)}</b></div><div class="stat">Commission<b>${inr(earn.commission)}</b></div>
      <div class="stat">Net earnings<b>${inr(earn.net)}</b></div><div class="stat">Paid out<b>${inr(earn.paid_out)}</b></div><div class="stat">Pending payout<b>${inr(earn.pending_payout)}</b></div></div>
    <h2>Orders</h2><div class="card overflow">${orders.length ? `<table><thead><tr><th>#</th><th>Customer / ship to</th><th>Items</th><th>Subtotal</th><th>Payout</th><th>Status</th><th></th></tr></thead><tbody>
      ${orders.map(o => `<tr><td>${o.id}</td><td>${esc(o.customer)}<div class="mut">${esc(o.shipping_address)}</div></td>
        <td>${o.items.map(i => `${esc(i.product_name)} × ${i.quantity}`).join('<br>')}</td><td>${inr(o.subtotal)}</td>
        <td>${inr(o.vendor_payout)} <div class="mut">fee ${inr(o.commission)}${o.settled ? ' · paid' : ''}</div></td>
        <td><span class="badge ${o.status}">${o.status}</span></td>
        <td>${{ pending: ['confirmed', 'cancelled'], confirmed: ['shipped', 'cancelled'], shipped: ['delivered'] }[o.status]?.map(s =>
          `<button class="sm ${s === 'cancelled' ? 'red' : 'ghost'}" data-os="${o.id}:${s}">${s}</button>`).join(' ') || ''}</td></tr>`).join('')}</tbody></table>` : '<div class="empty">No orders yet.</div>'}</div>
    <h2>Products</h2><div class="two"><div class="card overflow"><table><thead><tr><th>Name</th><th>Price</th><th>Stock</th><th>Active</th><th></th></tr></thead><tbody>
      ${prods.map(p => `<tr><td>${esc(p.name)}<div class="mut">${esc(p.category || '')}</div></td><td>${inr(p.price)}</td><td>${p.stock}</td><td>${p.is_active ? '✔' : '—'}</td>
        <td><button class="sm ghost" data-edit="${p.id}">Edit</button> <button class="sm red" data-del="${p.id}">Delete</button></td></tr>`).join('')}</tbody></table></div>
      <form class="card stack" id="pf"><h2 style="margin:0" id="pft">Add product</h2><input type="hidden" name="id">
        <label>Name<input name="name" required maxlength="200"></label><label>Description<textarea name="description" rows="2"></textarea></label>
        <label>Image URL<input name="image_url" placeholder="https://…"></label>
        <div class="row"><label>Price ₹<input name="price" type="number" step="0.01" min="0.01" required></label><label>Stock<input name="stock" type="number" min="0" required></label></div>
        <label>Category<select name="category_id"><option value="">—</option>${cats.map(c => `<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select></label>
        <div class="row"><button>Save</button><button type="button" class="ghost" id="reset">Clear</button></div><span class="err" id="pe"></span></form></div>`;
  const byId = Object.fromEntries(prods.map(p => [p.id, p]));
  $app.onclick = guard(async e => {
    const os = e.target.closest('[data-os]'), ed = e.target.closest('[data-edit]'), dl = e.target.closest('[data-del]');
    if (os) { const [id, s] = os.dataset.os.split(':'); await api(`/vendor/orders/${id}/status`, { method: 'PATCH', body: { status: s } }); toast('Status updated'); pageVendor(); }
    if (ed) { const p = byId[ed.dataset.edit]; for (const k of ['id', 'name', 'description', 'image_url', 'price', 'stock']) pf[k].value = p[k]; pf.category_id.value = p.category_id ?? ''; pft.textContent = 'Edit product'; pf.scrollIntoView(); }
    if (dl && confirm('Delete this product?')) { await api(`/vendor/products/${dl.dataset.del}`, { method: 'DELETE' }); toast('Deleted'); pageVendor(); }
  });
  reset.onclick = () => { pf.reset(); pf.id.value = ''; pft.textContent = 'Add product'; };
  pf.onsubmit = async e => { e.preventDefault();
    const body = { name: pf.name.value, description: pf.description.value, image_url: pf.image_url.value, price: pf.price.value, stock: +pf.stock.value, category_id: pf.category_id.value ? +pf.category_id.value : null };
    try { await api(pf.id.value ? `/vendor/products/${pf.id.value}` : '/vendor/products', { method: pf.id.value ? 'PUT' : 'POST', body }); toast('Saved'); pageVendor(); }
    catch (x) { pe.textContent = x.message; } };
}

// ---------------------------------------------------------------- admin
async function pageAdmin(tab = window._adminTab || 'vendors') {
  window._adminTab = tab;
  const tabs = ['vendors', 'categories', 'products', 'orders', 'settlement', 'price data'];
  $app.innerHTML = `<h1>Administration</h1><div class="tabs">${tabs.map(t => `<button class="${t === tab ? 'on' : ''}" data-tab="${t}">${t}</button>`).join('')}</div><div id="pane"></div>`;
  $app.onclick = guard(async e => { const t = e.target.closest('[data-tab]'); if (t) pageAdmin(t.dataset.tab); });
  const pane = document.getElementById('pane');
  if (tab === 'vendors') {
    const vs = await api('/admin/vendors');
    pane.innerHTML = `<div class="card overflow"><table><thead><tr><th>Shop</th><th>Owner</th><th>Products</th><th>Commission</th><th>Status</th><th></th></tr></thead><tbody>
      ${vs.map(v => `<tr><td><b>${esc(v.shop_name)}</b><div class="mut">${esc(v.description)}</div></td><td>${esc(v.owner_name)}<div class="mut">${esc(v.owner_email)}</div></td><td>${v.product_count}</td>
        <td><input type="number" step="0.5" min="0" max="50" value="${(v.commission_rate * 100).toFixed(1)}" data-rate="${v.id}" style="width:70px"> %</td>
        <td><span class="badge ${v.status}">${v.status}</span></td><td>${['approved', 'rejected'].filter(s => s !== v.status).map(s => `<button class="sm ${s === 'approved' ? 'green' : 'red'}" data-vs="${v.id}:${s}">${s === 'approved' ? 'Approve' : 'Reject'}</button>`).join(' ')}</td></tr>`).join('')}</tbody></table></div>`;
    pane.onclick = guard(async e => { const b = e.target.closest('[data-vs]'); if (!b) return; const [id, status] = b.dataset.vs.split(':'); await api(`/admin/vendors/${id}`, { method: 'PATCH', body: { status } }); toast('Updated'); pageAdmin('vendors'); });
    pane.onchange = guard(async e => { const r = e.target.closest('[data-rate]'); if (r) { await api(`/admin/vendors/${r.dataset.rate}`, { method: 'PATCH', body: { commission_rate: String(r.value / 100) } }); toast('Commission updated (applies to new orders)'); } });
  }
  if (tab === 'categories') {
    const cs = await api('/categories');
    pane.innerHTML = `<div class="card"><form class="row" id="cf"><input name="n" placeholder="New category" required><button>Add</button></form>
      <table><tbody>${cs.map(c => `<tr><td>${esc(c.name)}</td><td class="mut">${esc(c.slug)}</td><td><button class="sm ghost" data-rn="${c.id}">Rename</button> <button class="sm red" data-dc="${c.id}">Delete</button></td></tr>`).join('')}</tbody></table></div>`;
    cf.onsubmit = guard(async e => { e.preventDefault(); await api('/admin/categories', { method: 'POST', body: { name: cf.n.value } }); pageAdmin('categories'); });
    pane.onclick = guard(async e => {
      const rn = e.target.closest('[data-rn]'), dc = e.target.closest('[data-dc]');
      if (rn) { const n = prompt('New name'); if (n) { await api(`/admin/categories/${rn.dataset.rn}`, { method: 'PUT', body: { name: n } }); pageAdmin('categories'); } }
      if (dc && confirm('Delete category?')) { await api(`/admin/categories/${dc.dataset.dc}`, { method: 'DELETE' }); pageAdmin('categories'); } });
  }
  if (tab === 'products') {
    const ps = await api('/admin/products');
    pane.innerHTML = `<div class="card overflow"><table><thead><tr><th>Product</th><th>Vendor</th><th>Price</th><th>Stock</th><th>Visible</th></tr></thead><tbody>
      ${ps.map(p => `<tr><td>${esc(p.name)}</td><td>${esc(p.vendor)}</td><td>${inr(p.price)}</td><td>${p.stock}</td>
        <td><button class="sm ${p.is_active ? 'green' : 'red'}" data-act="${p.id}:${!p.is_active}">${p.is_active ? 'Active' : 'Hidden'}</button></td></tr>`).join('')}</tbody></table></div>`;
    pane.onclick = guard(async e => { const b = e.target.closest('[data-act]'); if (!b) return; const [id, a] = b.dataset.act.split(':'); await api(`/admin/products/${id}/active`, { method: 'PATCH', params: { active: a } }); pageAdmin('products'); });
  }
  if (tab === 'orders') {
    const os = await api('/admin/orders');
    pane.innerHTML = os.map(o => `<div class="card" style="margin-bottom:10px"><div class="row"><b>#${o.id}</b> ${esc(o.customer)} <span class="badge ${o.status}">${o.status}</span><span class="sp"></span><b>${inr(o.total)}</b></div>
      ${o.parts.map(p => `<div class="mut">${esc(p.vendor)} · ${p.status} · ${inr(p.subtotal)} → fee ${inr(p.commission)}, payout ${inr(p.vendor_payout)}${p.settled ? ' ✔ paid' : ''}</div>`).join('')}</div>`).join('') || '<div class="empty">No orders.</div>';
  }
  if (tab === 'settlement') {
    pane.innerHTML = `<div class="card"><p>Pays out every <b>delivered</b> vendor order not yet settled: <code>payout = subtotal − commission</code>.</p><button id="run">Run settlement</button><pre id="out" class="mut"></pre></div>`;
    run.onclick = guard(async () => { const r = await api('/admin/settlements/run', { method: 'POST' }); out.textContent = r.length ? r.map(x => `Vendor #${x.vendor_id}: ${x.orders} order(s), payout ${inr(x.payout)}, commission ${inr(x.commission)}`).join('\n') : 'Nothing to settle.'; });
  }
  if (tab === 'price data') {
    const runs = await api('/admin/ingest-runs');
    pane.innerHTML = `<div class="card"><p>Prices refresh on a schedule. Trigger a run now:</p><button id="rf2">Refresh prices</button>
      <table><thead><tr><th>Run</th><th>Source</th><th>Started</th><th>Records</th><th>Errors</th><th>Message</th></tr></thead><tbody>
      ${runs.map(r => `<tr><td>${r.id}</td><td>${esc(r.source)}</td><td>${ago(r.started_at)}</td><td>${r.records}</td><td>${r.errors}</td><td class="mut">${esc(r.message)}</td></tr>`).join('')}</tbody></table></div>`;
    rf2.onclick = guard(async () => { rf2.disabled = true; await api('/admin/refresh-prices', { method: 'POST' }); toast('Prices refreshed'); pageAdmin('price data'); });
  }
}

route();
