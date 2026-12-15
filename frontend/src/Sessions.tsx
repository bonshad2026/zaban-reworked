import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import Conversation from './Conversation';

const criteria = [
  ['range', 'دامنهٔ زبان'], ['accuracy', 'دقت'], ['fluency', 'روانی'],
  ['coherence', 'انسجام'], ['interaction', 'تعامل'], ['pronunciation', 'وضوح تلفظ'],
] as const;

type Report = Record<string, {
  score: number; quote: string | null; summary?: string;
  details?: { points: number; reason: string; quote: string }[];
} | null>;
export type Session = {
  id: number; started_at: number; server_now: number; voice_remaining_ms: number | null;
  status: 'active' | 'waiting_reply' | 'pending' | 'processing' | 'done' | 'failed'; report: Report | null;
};

function Results({ session, onSession }: { session: Session; onSession: (session: Session) => void }) {
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState(false);
  async function retry() {
    setRetrying(true);
    setRetryError(false);
    try { onSession(await api<Session>(`/conversations/${session.id}/retry-evaluation`, { method: 'POST' })); }
    catch { setRetryError(true); }
    finally { setRetrying(false); }
  }
  if (session.status === 'waiting_reply') return <p role="status">در انتظار آخرین پاسخ مکالمه…</p>;
  if (session.status === 'failed') return <div onClick={event => event.stopPropagation()}>
    <p role="status">ارزیابی این مکالمه انجام نشد.</p>
    <button type="button" disabled={retrying} onClick={() => void retry()}>تلاش دوباره برای ارزیابی</button>
    {retryError && <p role="alert">شروع دوبارهٔ ارزیابی انجام نشد.</p>}
  </div>;
  if (!session.report) return <p role="status">در حال ارزیابی مکالمه…</p>;
  return <div className="session-scores">{criteria.map(([key, label]) => {
    const result = session.report?.[key];
    return <details key={key} onClick={event => event.stopPropagation()}>
      <summary><span>{label}</span><strong>{result ? `${result.score} از ۵` : 'قابل ارزیابی نیست'}</strong></summary>
      <div className="score-explanation">
        {result ? <>
          <p>{result.summary || 'در این کارنامه فقط شاهد نمره ثبت شده است.'}</p>
          {result.quote && <q dir="auto">{result.quote}</q>}
          {result.details?.map((detail, index) => <div key={index} className="score-evidence">
            <bdi>{detail.points > 0 ? '+' : '−'}۱</bdi> امتیاز: {detail.reason}
            <q dir="auto">{detail.quote}</q>
          </div>)}
        </> : <p>{key === 'pronunciation' ? 'ارزیاب صدای اصلی را بررسی نمی‌کند.' : 'برای قضاوت دربارهٔ این معیار شواهد کافی ثبت نشده است.'}</p>}
      </div>
    </details>;
  })}</div>;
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

export function SessionRoom({ reviewId, back }: { reviewId: number | null; back: () => void }) {
  const [session, setSession] = useState<Session | null>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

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
  const waiting = session != null && session.status !== 'done' && session.status !== 'failed';
  useEffect(() => {
    if (!waiting || sessionId === undefined) return;
    const controller = new AbortController();
    let timer: number;
    async function refresh() {
      try {
        const value = await api<Session>('/conversations/' + sessionId, { signal: controller.signal });
        if (controller.signal.aborted) return;
        accept(value);
        if (value.status === 'done' || value.status === 'failed') return;
      } catch { if (controller.signal.aborted) return; }
      timer = window.setTimeout(refresh, active ? 4000 : 1000);
    }
    void refresh();
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [sessionId, waiting, active]);

  async function start() {
    setBusy(true);
    setError('');
    try { accept(await api<Session>('/conversations', { method: 'POST' })); }
    catch { setError('شروع مکالمه انجام نشد.'); }
    finally { setBusy(false); }
  }

  const canSend = reviewId === null && active;
  const seconds = Math.ceil((session?.voice_remaining_ms ?? 0) / 1000);
  const timer = [Math.floor(seconds / 60), seconds % 60].map(value => String(value).padStart(2, '0')).join(':');
  return <div className="session-room">
    <div className="session-toolbar">
      {reviewId !== null && <button type="button" onClick={back}>بازگشت به ارزیابی‌ها</button>}
      {canSend && session?.voice_remaining_ms != null && <span>زمان باقی‌ماندهٔ ویس: <bdi dir="ltr">{timer}</bdi></span>}
      {reviewId === null && (session === null || session?.status === 'done' || session?.status === 'failed') && <button type="button" className="primary" disabled={busy} onClick={() => void start()}>{session ? 'شروع مکالمهٔ تازه' : 'شروع مکالمه'}</button>}
      {error && <p role="alert">{error}</p>}
    </div>
    {session && <>
      <Conversation key={`chat-${session.id}`} sessionId={session.id} canSend={canSend} onSession={accept} />
      {!canSend && session.status !== 'waiting_reply' && <SessionResultDialog key={`result-${session.id}`} session={session} onSession={accept} />}
    </>}
  </div>;
}
