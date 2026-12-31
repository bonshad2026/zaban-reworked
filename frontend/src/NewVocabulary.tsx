import { useEffect, useRef, useState } from 'react';
import { api } from './api';

type Word = { id: number; value: string; grammatical_role: string | null; level: string; topic: string };

function WordCard({ word, position, total, onNext }: { word: Word; position: number; total: number; onNext: () => void }) {
  const card = useRef<HTMLElement>(null);
  const [status, setStatus] = useState<'pending' | 'saved' | 'failed'>('pending');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const element = card.current;
    if (!element) return;
    let visible = false;
    let started = false;
    let active = true;
    function saveIfVisible() {
      if (!visible || document.visibilityState !== 'visible' || started) return;
      started = true;
      api(`/vocabulary/${word.id}/seen`, { method: 'POST' })
        .then(() => { if (active) setStatus('saved'); })
        .catch(() => { if (active) setStatus('failed'); });
    }
    const observer = new IntersectionObserver(entries => {
      visible = entries.some(entry => entry.isIntersecting && entry.intersectionRatio >= 0.5);
      saveIfVisible();
    }, { threshold: 0.5 });
    observer.observe(element);
    document.addEventListener('visibilitychange', saveIfVisible);
    return () => { active = false; observer.disconnect(); document.removeEventListener('visibilitychange', saveIfVisible); };
  }, [word.id, attempt]);

  return <article className="vocabulary-card" ref={card}>
    <div className="vocabulary-card-header"><span className="vocabulary-badge">جدید</span><span>{position.toLocaleString('fa-IR')} از {total.toLocaleString('fa-IR')}</span></div>
    <h3 dir="ltr" lang="en">{word.value}</h3>
    <div className="vocabulary-meta" dir="ltr" lang="en">
      {word.grammatical_role && <span>{word.grammatical_role.replaceAll('_', ' ')}</span>}
      <span>{word.level}</span><span>{word.topic}</span>
    </div>
    {status === 'failed' && <div className="vocabulary-error" role="alert"><p>ثبت مشاهده انجام نشد. دوباره تلاش کنید.</p><button onClick={() => { setStatus('pending'); setAttempt(value => value + 1); }}>تلاش دوباره</button></div>}
    <button className="primary" disabled={status !== 'saved'} onClick={onNext}>{position === total ? 'دریافت کلمه‌های بیشتر' : 'کلمهٔ بعدی'}</button>
  </article>;
}

export default function NewVocabulary({ level, openProfile }: { level: string | null; openProfile: () => void }) {
  const [words, setWords] = useState<Word[]>();
  const [index, setIndex] = useState(0);
  const [failed, setFailed] = useState(false);
  const [batch, setBatch] = useState(0);

  useEffect(() => {
    if (!level) return;
    const controller = new AbortController();
    api<Word[]>('/vocabulary/new?count=10', { signal: controller.signal })
      .then(result => { setWords(result); setIndex(0); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [level, batch]);

  function loadNextBatch() {
    setWords(undefined);
    setFailed(false);
    setBatch(value => value + 1);
  }

  return <main className="vocabulary-page">
    <div className="topics-intro"><h2>یادگیری کلمه جدید</h2><p>کلمه‌های جدید متناسب با سطح شما، یکی‌یکی نمایش داده می‌شوند.</p></div>
    {!level ? <div className="vocabulary-message"><p>برای دریافت کلمه، ابتدا سطح زبان خود را در پروفایل انتخاب کنید.</p><button className="primary" onClick={openProfile}>رفتن به پروفایل</button></div>
      : failed ? <div className="vocabulary-message"><p role="alert">دریافت کلمه‌ها انجام نشد.</p><button onClick={loadNextBatch}>تلاش دوباره</button></div>
      : !words ? <p role="status">در حال دریافت کلمه‌ها…</p>
      : words.length === 0 ? <p>در حال حاضر کلمهٔ جدیدی برای سطح شما پیدا نشد.</p>
      : <WordCard key={words[index].id} word={words[index]} position={index + 1} total={words.length}
        onNext={() => index + 1 < words.length ? setIndex(index + 1) : loadNextBatch()} />}
  </main>;
}
