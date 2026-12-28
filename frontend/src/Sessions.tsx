import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { api } from './api';
import Conversation from './Conversation';

const criteria = [
  ['range', 'دامنهٔ زبان'], ['accuracy', 'دقت'], ['fluency', 'روانی'],
  ['coherence', 'انسجام'], ['interaction', 'تعامل'], ['pronunciation', 'وضوح تلفظ'],
] as const;
const topics = ['سفر', 'غذا', 'کار', 'سرگرمی', 'خرید', 'زندگی روزمره'];
const persianNumber = new Intl.NumberFormat('fa-IR');

type Report = Record<string, {
  score: number; quote: string | null; summary?: string;
  details?: { points: number; reason: string; quote: string }[];
} | null>;
export type Session = {
  id: number; started_at: number; server_now: number; voice_remaining_ms: number | null;
  language_level: string | null; topic: string | null;
  status: 'active' | 'waiting_reply' | 'pending' | 'processing' | 'done' | 'failed' | 'cancelled'; report: Report | null;
};

function Results({ session, onSession }: { session: Session; onSession: (session: Session) => void }) {
  return <>
    {session.language_level && <p>مبنای ارزیابی: <bdi>{session.language_level}</bdi></p>}
    <ResultDetails session={session} onSession={onSession} />
  </>;
}

function ResultDetails({ session, onSession }: { session: Session; onSession: (session: Session) => void }) {
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState(false);
  async function retry() {
    setRetrying(true);
    setRetryError(false);
    try { onSession(await api<Session>(`/conversations/${session.id}/retry-evaluation`, { method: 'POST' })); }
    catch { setRetryError(true); }
    finally { setRetrying(false); }
  }
  if (session.status === 'cancelled') return <p>این مکالمه پیش از پایان بسته شد.</p>;
  if (session.status === 'waiting_reply') return <p role="status">در انتظار آخرین پاسخ مکالمه…</p>;
  const failed = session.status === 'failed';
  const ready = session.status === 'done' || failed;
  return <>
    {failed && <p role="status">{session.report ? 'ارزیابی مجدد انجام نشد. کارنامهٔ قبلی نمایش داده می‌شود.' : 'ارزیابی این مکالمه انجام نشد.'}</p>}
    {!ready && <p role="status">{session.report ? 'در حال ارزیابی مجدد؛ کارنامهٔ قبلی نمایش داده می‌شود…' : 'در حال ارزیابی مکالمه…'}</p>}
    {ready && <div onClick={event => event.stopPropagation()}>
      <button type="button" disabled={retrying} onClick={() => void retry()}>
        {retrying ? 'در حال ارسال درخواست…' : failed ? 'تلاش دوباره برای ارزیابی' : 'ارزیابی مجدد'}
      </button>
      {retryError && <p role="alert">شروع دوبارهٔ ارزیابی انجام نشد.</p>}
    </div>}
    {session.report && <div className="session-scores">{criteria.map(([key, label]) => {
    const result = session.report?.[key];
    return <details key={key} onClick={event => event.stopPropagation()}>
      <summary><span>{label}</span><strong>{result ? `${result.score} از ۵` : 'قابل ارزیابی نیست'}</strong></summary>
      <div className="score-explanation">
        {result ? <>
          <p lang="fa" dir="rtl">{result.summary || 'در این کارنامه فقط شاهد نمره ثبت شده است.'}</p>
          {result.quote && <q dir="auto">{result.quote}</q>}
          {result.details?.map((detail, index) => <div key={index} className="score-evidence">
            <bdi>{detail.points > 0 ? '+' : '−'}۱</bdi> امتیاز: <span lang="fa" dir="rtl">{detail.reason}</span>
            <q dir="auto">{detail.quote}</q>
          </div>)}
        </> : <p>{key === 'pronunciation' ? 'ارزیاب صدای اصلی را بررسی نمی‌کند.' : 'برای قضاوت دربارهٔ این معیار شواهد کافی ثبت نشده است.'}</p>}
      </div>
    </details>;
    })}</div>}
  </>;
}

export function Evaluations({ open }: { open: (id: number) => void }) {
  const [sessions, setSessions] = useState<Session[]>();
  const [failed, setFailed] = useState(false);
  const pending = sessions?.some(item => item.status === 'waiting_reply' || item.status === 'pending' || item.status === 'processing');
  useEffect(() => {
    const controller = new AbortController();
    let timer: number;
    async function load() {
      try {
        const items = await api<Session[]>('/conversations', { signal: controller.signal });
        if (controller.signal.aborted) return;
        setSessions(items);
        setFailed(false);
        if (!items.some(item => item.status === 'waiting_reply' || item.status === 'pending' || item.status === 'processing')) return;
      } catch { if (controller.signal.aborted) return; setFailed(true); }
      timer = window.setTimeout(load, 1500);
    }
    void load();
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [pending]);
  return <main className="evaluation-list" aria-label="ارزیابی">
    {failed && <p role="alert">بارگیری ارزیابی‌ها انجام نشد.</p>}
    {!sessions && !failed && <p role="status">در حال بارگیری…</p>}
    {sessions?.length === 0 && <p>هنوز مکالمه‌ای تمام نشده است.</p>}
    {sessions?.map(session => <article key={session.id} className="session-card session-card-link" onClick={() => open(session.id)}>
      <h2><button type="button" onClick={event => { event.stopPropagation(); open(session.id); }}>
        مکالمهٔ {new Date(session.started_at * 1000).toLocaleString('fa-IR', { dateStyle: 'medium', timeStyle: 'short' })}
      </button></h2>
      <Results session={session} onSession={value => setSessions(current => current?.map(item => item.id === value.id ? value : item))} />
    </article>)}
  </main>;
}

function SessionResultDialog(props: Parameters<typeof Results>[0]) {
  const dialog = useRef<HTMLDialogElement>(null);

  return <>
    <button type="button" className="session-result-trigger" aria-haspopup="dialog" onClick={() => dialog.current?.showModal()}>
      کارنامه
    </button>
    <dialog ref={dialog} className="session-card session-result" aria-labelledby="session-result-title">
      <div className="session-result-header">
        <h2 id="session-result-title">ارزیابی مکالمه</h2>
        <button type="button" onClick={() => dialog.current?.close()}>بستن</button>
      </div>
      <Results {...props} />
    </dialog>
  </>;
}

export function SessionRoom({ reviewId, back, openProfile }: { reviewId: number | null; back: () => void; openProfile: () => void }) {
  const [session, setSession] = useState<Session | null>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [needsLevel, setNeedsLevel] = useState(false);
  const setup = useRef<HTMLDialogElement>(null);
  const starting = useRef(false);
  const [confirmId, setConfirmId] = useState<number | null>(null);
  const [minutes, setMinutes] = useState(1);
  const [topic, setTopic] = useState(topics[0]);
  const [customTopic, setCustomTopic] = useState('');
  const chosenTopic = (topic === 'custom' ? customTopic : topic).trim();
  const validTopic = chosenTopic.length > 0 && chosenTopic.split(/\s+/u).length <= 3;

  function accept(value: Session | null) {
    setSession(current => current && value && current.id === value.id && current.server_now > value.server_now ? current : value);
  }

  useEffect(() => {
    const controller = new AbortController();
    api<Session | null>(reviewId === null ? '/conversations/current' : '/conversations/' + reviewId, { signal: controller.signal })
      .then(value => { if (!controller.signal.aborted) accept(value); })
      .catch(() => { if (!controller.signal.aborted) setError('بارگیری مکالمه انجام نشد.'); });
    return () => controller.abort();
  }, [reviewId]);

  const sessionId = session?.id;
  const active = session?.status === 'active';
  const waiting = session != null && !['done', 'failed', 'cancelled'].includes(session.status);
  useEffect(() => {
    if (!waiting || sessionId === undefined) return;
    const controller = new AbortController();
    let timer: number;
    async function refresh() {
      try {
        const value = await api<Session>('/conversations/' + sessionId, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setSession(current => current?.id === value.id && current.server_now <= value.server_now ? value : current);
        if (['done', 'failed', 'cancelled'].includes(value.status)) return;
      } catch { if (controller.signal.aborted) return; }
      timer = window.setTimeout(refresh, active ? 4000 : 1000);
    }
    void refresh();
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [sessionId, waiting, active]);

  async function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!validTopic || starting.current) return;
    if (active) {
      setConfirmId(session.id);
      return;
    }
    await createConversation(null);
  }

  async function createConversation(replaceId: number | null) {
    if (!validTopic || starting.current) return;
    starting.current = true;
    setBusy(true);
    setError('');
    setNeedsLevel(false);
    try {
      accept(await api<Session>('/conversations', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ minutes, topic: chosenTopic, replace_id: replaceId }),
      }));
      setup.current?.close();
    }
    catch (reason) {
      setConfirmId(null);
      if (reason instanceof Error && reason.message === '409') { setNeedsLevel(true); setup.current?.close(); }
      else if (reason instanceof Error && reason.message === '412') {
        accept(await api<Session>('/conversations/current').catch(() => session ?? null));
        setError('مکالمهٔ فعال تغییر کرده است. دوباره تأیید کنید.');
      }
      else setError('شروع مکالمه انجام نشد.');
    }
    finally { starting.current = false; setBusy(false); }
  }

  const canSend = reviewId === null && active;
  const seconds = Math.ceil((session?.voice_remaining_ms ?? 0) / 1000);
  const timer = [Math.floor(seconds / 60), seconds % 60].map(value => String(value).padStart(2, '0')).join(':');
  return <div className="session-room">
    <div className="session-toolbar">
      {reviewId !== null && <button type="button" onClick={back}>بازگشت به ارزیابی‌ها</button>}
      {canSend && session?.voice_remaining_ms != null && <span>زمان باقی‌ماندهٔ ویس: <bdi dir="ltr">{timer}</bdi></span>}
      {reviewId === null && session !== undefined && <button type="button" className="primary" disabled={busy} onClick={() => { setError(''); setup.current?.showModal(); }}>{session ? 'شروع مکالمهٔ تازه' : 'شروع مکالمه'}</button>}
      {session?.topic && <span>موضوع: <bdi>{session.topic}</bdi></span>}
      {error && !setup.current?.open && <p role="alert">{error}</p>}
      {needsLevel && <p role="alert">برای شروع مکالمه، سطح زبان را در <button type="button" onClick={openProfile}>پروفایل</button> انتخاب کنید.</p>}
    </div>
    <dialog ref={setup} className="session-card session-result" aria-labelledby="setup-title"
      onClose={() => setConfirmId(null)} onCancel={event => { if (busy) event.preventDefault(); }}>
      {confirmId !== null ? <div className="session-setup">
        <h2 id="setup-title">شروع مکالمهٔ تازه</h2>
        <p>مکالمهٔ فعلی بدون کارنامه بسته می‌شود. مکالمهٔ تازه را شروع می‌کنید؟</p>
        <div className="session-result-header">
          <button key="keep" ref={button => { button?.focus(); }} type="button" disabled={busy} onClick={() => setConfirmId(null)}>ادامهٔ تنظیمات</button>
          <button type="button" className="primary" disabled={busy} onClick={() => void createConversation(confirmId)}>{busy ? 'در حال شروع…' : 'تأیید و شروع'}</button>
        </div>
      </div> : <form className="session-setup" onSubmit={start}>
        <h2 id="setup-title">شروع مکالمه</h2>
        <label>مدت کل ویس‌ها
          <select value={minutes} disabled={busy} onChange={event => setMinutes(Number(event.target.value))}>
            {Array.from({ length: 10 }, (_, index) => index + 1).map(value => <option key={value} value={value}>{persianNumber.format(value)} دقیقه</option>)}
          </select>
        </label>
        <label>موضوع
          <select value={topic} disabled={busy} onChange={event => setTopic(event.target.value)}>
            {topics.map(value => <option key={value}>{value}</option>)}
            <option value="custom">موضوع پیشنهادی من</option>
          </select>
        </label>
        {topic === 'custom' && <label>موضوع شما (حداکثر ۳ کلمه)
          <input dir="auto" value={customTopic} maxLength={120} required disabled={busy} onChange={event => {
            const value = event.target.value;
            const firstThree = value.match(/^\s*\S+(?:\s+\S+){0,2}\s*/u)?.[0];
            setCustomTopic(firstThree ?? value);
          }} />
        </label>}
        {error && <p role="alert">{error}</p>}
        <div className="session-result-header">
          <button className="primary" disabled={busy || !validTopic}>{busy ? 'در حال شروع…' : 'شروع'}</button>
          <button type="button" disabled={busy} onClick={() => { setError(''); setup.current?.close(); }}>لغو</button>
        </div>
      </form>}
    </dialog>
    {session && <>
      <Conversation key={`chat-${session.id}`} sessionId={session.id} canSend={canSend} onSession={accept} />
      {!canSend && session.status !== 'waiting_reply' && session.status !== 'cancelled' && <SessionResultDialog key={`result-${session.id}`} session={session} onSession={accept} />}
    </>}
  </div>;
}
