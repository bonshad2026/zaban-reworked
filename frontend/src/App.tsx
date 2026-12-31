import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { Evaluations, SessionRoom } from './Sessions';
import TopicSessions from './TopicSessions';
import NewVocabulary from './NewVocabulary';
import Icon from './Icon';
import { api } from './api';
import './style.css';

type User = { username: string; language_level: string | null; language_levels: string[] };
type Page = 'chat' | 'evaluation' | 'profile' | 'topics' | 'vocabulary';
const pageTitle: Record<Page, string> = { chat: 'مکالمه', evaluation: 'ارزیابی', profile: 'پروفایل', topics: 'جلسه‌ها', vocabulary: 'یادگیری کلمه' };
const sidebarMedia = '(min-width: 768px)';
const wideMedia = '(min-width: 1024px)';

function Profile({ user, onSave }: { user: User; onSave: (user: User) => void }) {
  const [level, setLevel] = useState(user.language_level ?? '');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [failed, setFailed] = useState(false);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setNotice('');
    setFailed(false);
    try {
      onSave(await api<User>('/me', {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ language_level: level }),
      }));
      setNotice('سطح زبان ذخیره شد.');
    } catch {
      setFailed(true);
      setNotice('ذخیرهٔ سطح انجام نشد. دوباره تلاش کنید.');
    } finally { setBusy(false); }
  }

  return <main className="evaluation-list">
    <form className="session-card profile-form" onSubmit={save}>
      <h2>پروفایل <bdi>{user.username}</bdi></h2>
      <label htmlFor="profile-level">سطح زبان انگلیسی</label>
      <select id="profile-level" dir="ltr" required value={level} disabled={busy}
        onChange={event => { setLevel(event.target.value); setNotice(''); }}>
        <option value="" disabled>انتخاب سطح</option>
        {user.language_levels.map(value => <option key={value} value={value}>{value}</option>)}
      </select>
      <p>سطح انتخابی مبنای مکالمه و ارزیابی جلسه‌های تازه است.</p>
      <button type="submit" className="primary" disabled={busy || !level || level === user.language_level}>ذخیره</button>
      {notice && <p role={failed ? 'alert' : 'status'}>{notice}</p>}
    </form>
  </main>;
}

export default function App() {
  const [user, setUser] = useState<User | null>();
  const [page, setPage] = useState<Page>('chat');
  const [reviewId, setReviewId] = useState<number | null>(null);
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
  const [sidebar, setSidebar] = useState(() => matchMedia(sidebarMedia).matches);
  const [wide, setWide] = useState(() => matchMedia(wideMedia).matches);
  const [compactPreference, setCompactPreference] = useState<boolean | null>(null);
  const compact = compactPreference ?? !wide;
  const drawer = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const sidebarQuery = matchMedia(sidebarMedia);
    const wideQuery = matchMedia(wideMedia);
    function updateLayout() {
      if (sidebarQuery.matches) {
        drawer.current?.close();
        setMenuOpen(false);
      }
      setSidebar(sidebarQuery.matches);
      setWide(wideQuery.matches);
    }
    sidebarQuery.addEventListener('change', updateLayout);
    wideQuery.addEventListener('change', updateLayout);
    return () => {
      sidebarQuery.removeEventListener('change', updateLayout);
      wideQuery.removeEventListener('change', updateLayout);
    };
  }, []);

  function openMenu() {
    if (sidebar) {
      setCompactPreference(!compact);
      return;
    }
    drawer.current?.showModal();
    setMenuOpen(true);
  }

  function selectPage(next: Page) {
    setReviewId(null);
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
      setReviewId(null);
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
  const menu = (
        <div className="drawer-body">
          <div className="drawer-head">
            <span className="brand-mark"><Icon name="wave" /></span>
            <strong id="drawer-title" className="menu-label">زبان</strong>
            {!sidebar && <button className="icon-button" aria-label="بستن منو" onClick={() => drawer.current?.close()}><Icon name="close" /></button>}
          </div>
          <nav aria-label="منوی اصلی">
            <button aria-label="جلسه‌ها" title={sidebar && compact ? 'جلسه‌ها' : undefined} aria-current={page === 'topics' ? 'page' : undefined} onClick={() => selectPage('topics')}><Icon name="lessons" /><span className="menu-label">جلسه‌ها</span></button>
            <button aria-label="یادگیری کلمه" title={sidebar && compact ? 'یادگیری کلمه' : undefined} aria-current={page === 'vocabulary' ? 'page' : undefined} onClick={() => selectPage('vocabulary')}><Icon name="book" /><span className="menu-label">یادگیری کلمه</span></button>
            <button aria-label="مکالمه" title={sidebar && compact ? 'مکالمه' : undefined} aria-current={page === 'chat' ? 'page' : undefined} onClick={() => selectPage('chat')}><Icon name="chat" /><span className="menu-label">مکالمه</span></button>
            <button aria-label="ارزیابی" title={sidebar && compact ? 'ارزیابی' : undefined} aria-current={page === 'evaluation' ? 'page' : undefined} onClick={() => selectPage('evaluation')}><Icon name="chart" /><span className="menu-label">ارزیابی</span></button>
            <button aria-label="پروفایل" title={sidebar && compact ? 'پروفایل' : undefined} aria-current={page === 'profile' ? 'page' : undefined} onClick={() => selectPage('profile')}><Icon name="user" /><span className="menu-label">پروفایل</span></button>
          </nav>
          <div className="drawer-account">
            <span className="account-name menu-label"><Icon name="user" /> <bdi>{user.username}</bdi></span>
            <button className="icon-button" aria-label="خروج" onClick={logout}><Icon name="logout" /></button>
          </div>
        </div>
  );
  return (
    <div className="shell">
      <header className="topbar">
        <button type="button" className="icon-button" aria-label={sidebar ? (compact ? 'نمایش متن منو' : 'نمایش فقط آیکن‌های منو') : 'باز کردن منو'}
          aria-controls="dashboard-menu" aria-haspopup={sidebar ? undefined : 'dialog'} aria-expanded={sidebar ? !compact : menuOpen} onClick={openMenu}><Icon name="menu" /></button>
        <h1>{pageTitle[page]}</h1>
        {themeButton}
      </header>
      <div className="shell-layout">
        {sidebar ? <aside id="dashboard-menu" className={compact ? 'sidebar sidebar-compact' : 'sidebar'} aria-labelledby="drawer-title">{menu}</aside>
          : <dialog id="dashboard-menu" ref={drawer} className="drawer" aria-labelledby="drawer-title"
            onClose={() => setMenuOpen(false)} onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close(); }}>{menu}</dialog>}
        <div className="shell-content">
          {error && <p role="alert">{error}</p>}
          {page === 'chat' ? <SessionRoom key={reviewId ?? 'current'} reviewId={reviewId} back={() => selectPage('evaluation')}
            openProfile={() => selectPage('profile')} />
            : page === 'evaluation' ? <Evaluations open={id => { setReviewId(id); setPage('chat'); }} />
            : page === 'topics' ? <TopicSessions />
            : page === 'vocabulary' ? <NewVocabulary level={user.language_level} username={user.username} openProfile={() => selectPage('profile')} />
            : <Profile user={user} onSave={setUser} />}
        </div>
      </div>
    </div>
  );
}
