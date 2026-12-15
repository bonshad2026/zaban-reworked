import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import Conversation from './Conversation';
import Icon from './Icon';
import { api } from './api';
import './style.css';

type User = { username: string };

export default function App() {
  const [user, setUser] = useState<User | null>();
  const [page, setPage] = useState<'chat' | 'evaluation'>('chat');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem('zaban-theme');
    return saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  });
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    localStorage.setItem('zaban-theme', dark ? 'dark' : 'light');
  }, [dark]);
  const themeButton = <button type="button" className="icon-button theme-button"
    aria-label={dark ? 'تم روشن' : 'تم تیره'} onClick={() => setDark(value => !value)}>
    <Icon name={dark ? 'sun' : 'moon'} />
  </button>;
  const [menuOpen, setMenuOpen] = useState(false);
  const drawer = useRef<HTMLDialogElement>(null);

  function openMenu() {
    drawer.current?.showModal();
    setMenuOpen(true);
  }

  function selectPage(next: 'chat' | 'evaluation') {
    setPage(next);
    drawer.current?.close();
  }
  useEffect(() => {
    let active = true;
    api<User>('/me').then(value => { if (active) setUser(value); }).catch(() => { if (active) setUser(null); });
    return () => { active = false; };
  }, []);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    setBusy(true);
    setError('');
    try {
      setUser(await api<User>('/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.fromEntries(fields)),
      }));
      setPage('chat');
    } catch (reason) {
      setError(reason instanceof Error && reason.message === '401'
        ? 'نام کاربری یا رمز عبور درست نیست.' : 'ورود انجام نشد. دوباره تلاش کنید.');
    } finally { setBusy(false); }
  }

  async function logout() {
    drawer.current?.close();
    setError('');
    try { await api('/logout', { method: 'POST' }); setUser(null); }
    catch { setError('خروج انجام نشد. دوباره تلاش کنید.'); }
  }

  if (user === undefined) return <main className="login-screen" role="status">در حال بارگذاری…</main>;
  if (!user) return (
    <main className="login-screen">
      <form className="login-card" onSubmit={login}>
        {themeButton}
        <div className="login-intro">
          <span className="brand-mark"><Icon name="wave" /></span>
          <h1>ورود به زبان</h1>
          <p>به فضای تمرین زبان خوش آمدید</p>
        </div>
        <label>نام کاربری<span className="field"><Icon name="user" /><input dir="ltr" name="username" autoComplete="username" autoCapitalize="none" required maxLength={80} /></span></label>
        <label>رمز عبور<span className="field"><Icon name="lock" /><input dir="ltr" name="password" type="password" autoComplete="current-password" required maxLength={256} /></span></label>
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? 'در حال ورود…' : 'ورود'}</button>
      </form>
    </main>
  );
  return (
    <div className="shell">
      <header className="topbar">
        <button className="icon-button" aria-label="باز کردن منو" aria-controls="dashboard-menu" aria-haspopup="dialog" aria-expanded={menuOpen} onClick={openMenu}><Icon name="menu" /></button>
        <h1>{page === 'chat' ? 'مکالمه' : 'ارزیابی'}</h1>
        {themeButton}
      </header>
      <dialog id="dashboard-menu" ref={drawer} className="drawer" aria-labelledby="drawer-title"
        onClose={() => setMenuOpen(false)} onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close(); }}>
        <div className="drawer-body">
          <div className="drawer-head">
            <span className="brand-mark"><Icon name="wave" /></span>
            <strong id="drawer-title">زبان</strong>
            <button className="icon-button" aria-label="بستن منو" onClick={() => drawer.current?.close()}><Icon name="close" /></button>
          </div>
          <nav aria-label="منوی اصلی">
            <button aria-current={page === 'chat' ? 'page' : undefined} onClick={() => selectPage('chat')}><Icon name="chat" /> مکالمه</button>
            <button aria-current={page === 'evaluation' ? 'page' : undefined} onClick={() => selectPage('evaluation')}><Icon name="chart" /> ارزیابی</button>
          </nav>
          <div className="drawer-account">
            <span className="account-name"><Icon name="user" /> <bdi>{user.username}</bdi></span>
            <button className="icon-button" aria-label="خروج" onClick={logout}><Icon name="logout" /></button>
          </div>
        </div>
      </dialog>
      {error && <p role="alert">{error}</p>}
      {page === 'chat' ? <Conversation /> : <main aria-label="ارزیابی" />}
    </div>
  );
}
