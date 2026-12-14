'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useApp } from '@/components/AppProvider';
import { api } from '@/lib/api';

export default function Login() {
  const { login } = useApp();
  const router = useRouter();
  const [errors, setErrors] = useState({});
  const [selling, setSelling] = useState(false);

  async function send(e, key, path, body) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    try {
      const res = await api(path, { method: 'POST', body: body(data) });
      login(res);
      router.push({ vendor: '/vendor/', admin: '/admin/' }[res.user.role] || '/');
    } catch (err) { setErrors({ [key]: err.message }); }
  }
  const signIn = e => send(e, 'login', '/auth/login', d => ({ email: d.email, password: d.password }));
  const signUp = e => send(e, 'register', selling ? '/auth/register-vendor' : '/auth/register',
    d => ({ name: d.name, email: d.email, password: d.password, ...(selling ? { shop_name: d.shop, description: d.desc } : {}) }));

  return (
    <div className="enter">
      <h1>Sign in</h1>
      <div className="two">
        <form className="card stack" id="lf" onSubmit={signIn}>
          <h2 style={{ margin: 0 }}>Sign in</h2>
          <label>Email<input name="email" type="email" required autoComplete="username" /></label>
          <label>Password<input name="password" type="password" required autoComplete="current-password" /></label>
          <button>Sign in</button><span className="err">{errors.login}</span>
          <p className="mut">Demo (password <code>Password@123</code>): customer@bpower-demo.com · techhub@bpower-demo.com (vendor). Admin: admin@bpower-demo.com (hosted sites use a private password).</p>
        </form>
        <form className="card stack" id="rf" onSubmit={signUp}>
          <h2 style={{ margin: 0 }}>Create account</h2>
          <label>Name<input name="name" required /></label>
          <label>Email<input name="email" type="email" required /></label>
          <label>Password (min 8)<input name="password" type="password" minLength={8} required autoComplete="new-password" /></label>
          <label className="chk"><input type="checkbox" checked={selling} onChange={e => setSelling(e.target.checked)} /> I want to sell (vendor account, needs admin approval)</label>
          {selling && <><label>Shop name<input name="shop" required minLength={2} /></label><label>About your shop<textarea name="desc" rows={2} /></label></>}
          <button>Register</button><span className="err">{errors.register}</span>
        </form>
      </div>
    </div>
  );
}
