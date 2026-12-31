import { useEffect, useState } from 'react';
import { api } from './api';
import Icon from './Icon';

type Sense = { translation_fa?: string; definition_en?: string };
type Word = { id: number; value: string; grammatical_role: string | null; level: string; topic: string; pronunciation_uk: string | null; pronunciation_us: string | null; senses: Sense[] | null };
type Settings = { showMeaning: boolean; autoPlay: boolean };
const defaults: Settings = { showMeaning: false, autoPlay: false };
const roles: Record<string, string> = { noun: 'اسم', verb: 'فعل', adjective: 'صفت', adverb: 'قید', pronoun: 'ضمیر', preposition: 'حرف اضافه', conjunction: 'حرف ربط', determiner: 'تعیین‌کننده', exclamation: 'حرف ندا', number: 'عدد', article: 'حرف تعریف', indefinite_article: 'حرف تعریف نکره', definite_article: 'حرف تعریف معرفه', modal_verb: 'فعل وجهی', auxiliary_verb: 'فعل کمکی', linking_verb: 'فعل ربطی' };

function readSettings(key: string): Settings {
  try {
    const saved = JSON.parse(localStorage.getItem(key) || '{}');
    return { showMeaning: saved.showMeaning === true, autoPlay: saved.autoPlay === true };
  } catch { return defaults; }
}

function speak(value: string, onError: () => void) {
  if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) { onError(); return; }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(value);
  utterance.lang = 'en-US';
  utterance.onerror = onError;
  window.speechSynthesis.speak(utterance);
}

function WordCard({ word, position, total, settings, onNext, onSkip }: { word: Word; position: number; total: number; settings: Settings; onNext: () => void; onSkip: () => void }) {
  const [revealed, setRevealed] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [audioError, setAudioError] = useState(false);
  const meanings = (word.senses || []).filter(sense => sense && (sense.translation_fa || sense.definition_en));

  useEffect(() => {
    if (settings.autoPlay) speak(word.value, () => setAudioError(true));
    return () => { if ('speechSynthesis' in window) window.speechSynthesis.cancel(); };
  }, [word.id, word.value, settings.autoPlay]);

  async function confirmWord() {
    setSaving(true); setError('');
    try { await api(`/vocabulary/${word.id}/seen`, { method: 'POST' }); onNext(); }
    catch { setError('ثبت کلمه انجام نشد. دوباره تلاش کنید.'); setSaving(false); }
  }

  return <article className="vocabulary-card">
    <div className="vocabulary-card-header"><span className="vocabulary-badge">جدید</span><span>{position.toLocaleString('fa-IR')} از {total.toLocaleString('fa-IR')}</span></div>
    <div className="word-heading" dir="ltr"><h3 lang="en">{word.value}</h3><button type="button" className="icon-button" aria-label="پخش تلفظ" onClick={() => { setAudioError(false); speak(word.value, () => setAudioError(true)); }}><Icon name="volume" /></button></div>
    {audioError && <p className="vocabulary-hint" role="status">پخش تلفظ در این مرورگر در دسترس نیست.</p>}
    <div className="word-pronunciation" dir="ltr">{word.pronunciation_uk && <span>UK {word.pronunciation_uk}</span>}{word.pronunciation_us && <span>US {word.pronunciation_us}</span>}{!word.pronunciation_uk && !word.pronunciation_us && <span>تلفظ نوشتاری ثبت نشده است.</span>}</div>
    <div className="vocabulary-meta"><span dir="ltr">{word.level}</span>{word.grammatical_role && <span><bdi>{word.grammatical_role.replaceAll('_', ' ')}</bdi> · {roles[word.grammatical_role] || 'نقش نامشخص'}</span>}</div>
    <section className="word-section"><div className="word-section-heading"><h4>معنی کلمه</h4>{!settings.showMeaning && <button type="button" className="word-text-button" onClick={() => setRevealed(value => !value)}>{revealed ? 'پنهان کردن' : 'مشاهده معنی'}</button>}</div>
      {(settings.showMeaning || revealed) && (meanings.length ? <ul className="word-meanings">{meanings.map((sense, index) => <li key={index}>{sense.translation_fa && <span>{sense.translation_fa}</span>}{sense.definition_en && <small dir="ltr" lang="en">{sense.definition_en}</small>}</li>)}</ul> : <p className="vocabulary-hint">معنی این کلمه هنوز ثبت نشده است.</p>)}
    </section>
    {error && <p className="vocabulary-error" role="alert">{error}</p>}
    <div className="word-actions"><button className="primary" disabled={saving} onClick={confirmWord}>{saving ? 'در حال ثبت…' : 'کلمهٔ بعدی'}</button><button type="button" disabled={saving} onClick={onSkip}>فعلاً نه، بعداً</button></div>
  </article>;
}

export default function NewVocabulary({ level, username, openProfile }: { level: string | null; username: string; openProfile: () => void }) {
  const settingsKey = `zaban-vocabulary-settings:${username}`;
  const [settings, setSettings] = useState<Settings>(() => readSettings(settingsKey));
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [words, setWords] = useState<Word[]>();
  const [index, setIndex] = useState(0);
  const [failed, setFailed] = useState(false);
  const [batch, setBatch] = useState(0);

  useEffect(() => { localStorage.setItem(settingsKey, JSON.stringify(settings)); }, [settingsKey, settings]);
  useEffect(() => {
    if (!level) return;
    const controller = new AbortController();
    api<Word[]>('/vocabulary/new?count=10', { signal: controller.signal })
      .then(result => { setWords(result); setIndex(0); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [level, batch]);

  function loadNextBatch() { setWords(undefined); setFailed(false); setBatch(value => value + 1); }
  function next() { if (words && index + 1 < words.length) setIndex(index + 1); else loadNextBatch(); }

  return <main className="vocabulary-page">
    <div className="vocabulary-intro"><div className="topics-intro"><h2>یادگیری کلمه</h2><p>کلمه‌های جدید متناسب با سطح شما، یکی‌یکی نمایش داده می‌شوند.</p></div><button className="icon-button" type="button" aria-label="تنظیمات یادگیری کلمه" aria-expanded={settingsOpen} onClick={() => setSettingsOpen(value => !value)}><Icon name="settings" /></button></div>
    {settingsOpen && <section className="word-settings" aria-label="تنظیمات یادگیری کلمه"><h3>تنظیمات یادگیری</h3>
      <label><input type="checkbox" checked={settings.showMeaning} onChange={event => setSettings(current => ({ ...current, showMeaning: event.target.checked }))} /> نمایش همیشگی معنی</label>
      <label><input type="checkbox" checked={settings.autoPlay} onChange={event => setSettings(current => ({ ...current, autoPlay: event.target.checked }))} /> پخش خودکار تلفظ</label>
    </section>}
    {!level ? <div className="vocabulary-message"><p>برای دریافت کلمه، ابتدا سطح زبان خود را در پروفایل انتخاب کنید.</p><button className="primary" onClick={openProfile}>رفتن به پروفایل</button></div>
      : failed ? <div className="vocabulary-message"><p role="alert">دریافت کلمه‌ها انجام نشد.</p><button onClick={loadNextBatch}>تلاش دوباره</button></div>
      : !words ? <p role="status">در حال دریافت کلمه‌ها…</p>
      : words.length === 0 ? <p>در حال حاضر کلمهٔ جدیدی برای سطح شما پیدا نشد.</p>
      : <WordCard key={words[index].id} word={words[index]} position={index + 1} total={words.length} settings={settings} onNext={next} onSkip={next} />}
  </main>;
}
