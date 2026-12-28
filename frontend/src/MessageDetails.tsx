import { useRef, useState } from 'react';
import { api } from './api';

type Timing = { start?: number; end?: number };
type Details = {
  words?: (Timing & { word: string; heard_ipa?: string | null })[];
  segments?: (Timing & { text: string })[];
  raw?: string | null;
  reply?: string;
};
type Note = { criterion: string; score: number; evidence: string; note: string; correction: string | null };

function time({ start, end }: Timing) {
  return start == null || end == null ? '—' : `${start.toFixed(2)} – ${end.toFixed(2)}`;
}

function Learner({ words = [], segments = [] }: Details) {
  if (!words.length && !segments.length) return <p>برای این پیام دادهٔ صوتی ثبت نشده است.</p>;
  return <>
    {!!words.length && <table dir="ltr">
      <thead><tr><th>کلمه</th><th>تلفظ</th><th>زمان (ثانیه)</th></tr></thead>
      <tbody>{words.map((item, index) => <tr key={index}>
        <td>{item.word}</td><td>{item.heard_ipa ?? '—'}</td><td>{time(item)}</td>
      </tr>)}</tbody>
    </table>}
    {!!segments.length && <h4>بازه‌های گفتار (ثانیه)</h4>}
    {segments.map((item, index) => <article dir="ltr" key={index}>
      <small>{time(item)}</small><div>{item.text}</div>
    </article>)}
  </>;
}

function Teacher({ raw, reply }: Details) {
  if (!raw) return <><article dir="ltr">{reply}</article><p>پاسخ خام برای این پیام ثبت نشده است.</p></>;
  let result: { reply: string; assessment: Note[] };
  try {
    result = JSON.parse(raw);
    if (typeof result.reply !== 'string' || !Array.isArray(result.assessment) ||
        result.assessment.some(note => !note || typeof note.note !== 'string' ||
          typeof note.evidence !== 'string' || typeof note.criterion !== 'string' ||
          typeof note.score !== 'number' || (note.correction !== null && typeof note.correction !== 'string'))) {
      return <pre dir="ltr">{raw}</pre>;
    }
  } catch {
    return <pre dir="ltr">{raw}</pre>;
  }
  return <>
    <article dir="ltr">{result.reply}</article>
    <h4>ارزیابی این نوبت</h4>
    {!result.assessment.length && <p>نکته‌ای ثبت نشده است.</p>}
    {result.assessment.map((note, index) => <article dir="ltr" key={index}>
      <strong>{note.criterion} <b data-positive={note.score > 0}>{note.score > 0 ? '+' : ''}{note.score}</b></strong>
      <blockquote>{note.evidence}</blockquote>
      <div>{note.note}</div>
      {note.correction && <div className="detail-correction">↳ {note.correction}</div>}
    </article>)}
    <details><summary>پاسخ خام مدل</summary><pre dir="ltr">{raw}</pre></details>
  </>;
}

export default function MessageDetails({ id, side }: { id: number; side: 'learner' | 'teacher' }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [data, setData] = useState<Details | 'failed' | null>(null);
  const title = side === 'learner' ? 'تلفظ و زمان‌بندی' : 'پاسخ کامل مدل';
  function open() {
    setData(null);
    dialog.current?.showModal();
    api<Details>(`/messages/${id}/details/${side}`).then(setData).catch(() => setData('failed'));
  }
  return <>
    <button type="button" className="detail-trigger" aria-label={title} title={title} onClick={open}>!</button>
    <dialog ref={dialog} className="voice-dialog message-details" aria-label={title} dir="rtl">
      <header><strong>{title}</strong><button type="button" onClick={() => dialog.current?.close()}>بستن</button></header>
      <section>
        {data === 'failed' ? <p role="alert">دریافت جزئیات انجام نشد.</p> :
          !data ? <p role="status">در حال دریافت…</p> :
          side === 'learner' ? <Learner {...data} /> : <Teacher {...data} />}
      </section>
    </dialog>
  </>;
}
