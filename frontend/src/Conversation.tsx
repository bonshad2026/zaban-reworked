import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { api } from './api';
import Icon from './Icon';
import AudioPlayer from './AudioPlayer';
import type { Session } from './Sessions';

type TranscriptWord = { word: string; heard_ipa?: string | null; start?: number; end?: number };

type Message = {
  id: number; text: string | null; audio_url: string | null; kind?: string | null;
  transcription?: {
    status: 'pending' | 'done' | 'empty' | 'failed'; text: string | null;
    words?: TranscriptWord[] | null;
    segments?: { text: string; start: number; end: number }[] | null;
  } | null;
  reply?: { status: 'pending' | 'done' | 'failed' | 'skipped'; text: string | null; audio_status: 'pending' | 'done' | 'failed' | null; audio_url: string | null } | null;
};
type Capture = { recorder: MediaRecorder; stream: MediaStream; discard: boolean; timer?: number };

function Transcript({ transcription }: { transcription: NonNullable<Message['transcription']> }) {
  const words = transcription.words ?? [];
  const segments = transcription.segments ?? [];
  const hasPronunciation = words.some(word => 'heard_ipa' in word);
  const timedWords = words.filter((word): word is TranscriptWord & { start: number; end: number } =>
    typeof word.start === 'number' && typeof word.end === 'number');
  return <>
    {hasPronunciation ? <p className="transcript transcript-words" dir="ltr">
      {words.map(({ word, heard_ipa }, index) => <ruby key={index}>{word}<rt>{heard_ipa ?? ''}</rt></ruby>)}
    </p> : <p className="transcript" dir="auto">{transcription.text}</p>}
    {!!(timedWords.length || segments.length) && <details>
      <summary>{hasPronunciation ? 'زمان‌بندی تقریبی گفتار' : 'زمان‌بندی گفتار'}</summary>
      {!!segments.length && <><p>قطعه‌های گفتار (ثانیه)</p><ul dir="ltr">
        {segments.map(({ text, start, end }, index) => <li key={index}>{start.toFixed(2)}–{end.toFixed(2)} · {text}</li>)}
      </ul></>}
      {!!timedWords.length && <><p>واژه‌ها (ثانیه)</p><ul dir="ltr">
        {timedWords.map(({ word, start, end }, index) => <li key={index}>{start.toFixed(2)}–{end.toFixed(2)} · {word}
          {timedWords.length === words.length && index > 0 && ` · +${Math.max(0, start - timedWords[index - 1].end).toFixed(2)}s`}
        </li>)}
      </ul></>}
    </details>}
  </>;
}

export default function Conversation({ sessionId, canSend, onSession }: { sessionId: number; canSend: boolean; onSession: (session: Session) => void }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [retrying, setRetrying] = useState<number[]>([]);
  const [draft, setDraft] = useState('');
  const [voice, setVoice] = useState<'idle' | 'request' | 'recording' | 'ready'>('idle');
  const [clip, setClip] = useState<Blob | null>(null);
  const [preview, setPreview] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const capture = useRef<Capture | null>(null);
  const lifetime = useRef(0);
  const recordingRequest = useRef(0);
  const sentHere = useRef(new Set<number>());
  const list = useRef<HTMLDivElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const voiceButton = useRef<HTMLButtonElement>(null);
  const voiceOpen = voice !== 'idle';
  const query = '?session_id=' + sessionId;

  useEffect(() => {
    const generation = ++lifetime.current;
    api<Message[]>('/messages' + query).then(items => {
      if (lifetime.current !== generation) return;
      setLoaded(true);
      setMessages(current => {
        const known = new Set(items.map(item => item.id));
        return [...items, ...current.filter(item => !known.has(item.id))];
      });
    }).catch(() => { if (lifetime.current === generation) setError('بارگیری پیام‌ها انجام نشد.'); });
    return () => { lifetime.current++; stop(true); };
  }, [query]);
  const pendingParams = messages.filter(message => message.transcription?.status === 'pending'
    || message.reply?.status === 'pending').slice(0, 100).map(message => '&ids=' + message.id).join('');
  const latestMessage = messages.at(-1);
  const opener = messages.find(message => message.kind === 'opener');
  const canCompose = canSend && loaded && (!opener || opener.reply?.status === 'done');
  const latestId = latestMessage?.id;
  const latestTranscriptionStatus = latestMessage?.transcription?.status;
  const latestReplyStatus = latestMessage?.reply?.status;
  const latestAudioStatus = latestMessage?.reply?.audio_status;
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [latestId, latestTranscriptionStatus, latestReplyStatus, latestAudioStatus]);
  useEffect(() => {
    if (!pendingParams) return;
    const stream = new EventSource('/api/messages/events' + query + pendingParams);
    stream.onmessage = event => {
      const items = JSON.parse(event.data) as Message[];
      const updates = new Map(items.map(item => [item.id, item]));
      setMessages(current => current.map(item => updates.get(item.id) ?? item));
    };
    stream.addEventListener('complete', () => stream.close());
    return () => stream.close();
  }, [pendingParams, query]);
  useEffect(() => {
    if (!canSend) cancel();
  }, [canSend]);
  useEffect(() => {
    const element = dialog.current;
    if (voiceOpen && element && !element.open) element.showModal();
    if (!voiceOpen && element?.open) { element.close(); voiceButton.current?.focus(); }
  }, [voiceOpen]);
  useEffect(() => {
    if (!clip) { setPreview(''); return; }
    const url = URL.createObjectURL(clip);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [clip]);

  function stop(discard = false) {
    const item = capture.current;
    if (!item) return;
    item.discard ||= discard;
    if (item.timer !== undefined) window.clearTimeout(item.timer);
    if (item.recorder.state !== 'inactive') item.recorder.stop();
    item.stream.getTracks().forEach(track => track.stop());
    if (discard) capture.current = null;
  }

  function cancel() {
    recordingRequest.current++;
    stop(true);
    setClip(null);
    setVoice('idle');
  }

  async function start() {
    setError('');
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError('ضبط صدا به مرورگر سازگار و HTTPS یا localhost نیاز دارد.');
      return;
    }
    const generation = lifetime.current;
    const requestId = ++recordingRequest.current;
    setVoice('request');
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (lifetime.current !== generation || recordingRequest.current !== requestId) { stream.getTracks().forEach(track => track.stop()); return; }
      const recorder = new MediaRecorder(stream);
      const item: Capture = { recorder, stream, discard: false };
      const chunks: Blob[] = [];
      capture.current = item;
      recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      recorder.onstop = () => {
        if (item.timer !== undefined) window.clearTimeout(item.timer);
        item.stream.getTracks().forEach(track => track.stop());
        if (capture.current === item) capture.current = null;
        if (item.discard || lifetime.current !== generation) return;
        const blob = new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type });
        if (!blob.size) { setVoice('idle'); setError('صدایی ضبط نشد.'); return; }
        setClip(blob);
        setVoice('ready');
      };
      recorder.onerror = () => { cancel(); setError('ضبط صدا انجام نشد.'); };
      recorder.start();
      item.timer = window.setTimeout(() => stop(), 60_000);
      setVoice('recording');
    } catch {
      stream?.getTracks().forEach(track => track.stop());
      capture.current = null;
      if (lifetime.current === generation && recordingRequest.current === requestId) { setVoice('idle'); setError('دسترسی به میکروفن ممکن نیست.'); }
    }
  }

  async function retryReply(id: number) {
    const generation = lifetime.current;
    setRetrying(current => [...current, id]);
    setError('');
    try {
      const message = await api<Message>(`/messages/${id}/retry-reply`, { method: 'POST' });
      if (lifetime.current !== generation) return;
      sentHere.current.add(id);
      setMessages(current => current.map(item => item.id === id ? message : item));
    } catch {
      if (lifetime.current === generation) setError('تلاش دوباره انجام نشد. دوباره امتحان کن.');
    } finally {
      if (lifetime.current === generation) setRetrying(current => current.filter(item => item !== id));
    }
  }

  async function send(event?: FormEvent) {
    event?.preventDefault();
    const text = draft.trim();
    const audio = event ? null : clip;
    if (!canSend || busy || (!audio && !text) || (!event && !audio)) return;
    setBusy(true);
    setError('');
    try {
      const { session, ...message } = await api<Message & { session: Session }>((audio ? '/messages/audio' : '/messages') + query, {
        method: 'POST',
        headers: { 'Content-Type': audio?.type || 'application/json' },
        body: audio || JSON.stringify({ text }),
      });
      sentHere.current.add(message.id);
      setMessages(current => current.some(item => item.id === message.id) ? current : [...current, message]);
      onSession(session);
      if (audio) cancel();
      else setDraft(current => current.trim() === text ? '' : current);
    } catch (reason) {
      setError(reason instanceof Error && reason.message === '413' ? 'فایل صوتی بیش از حد بزرگ است.' : 'ارسال انجام نشد. دوباره تلاش کنید.');
    } finally { setBusy(false); }
  }

  return (
    <main className="chat" aria-label="مکالمه">
      <div className="messages" ref={list} role="log" aria-label="پیام‌ها">
        {!messages.length && <div className="empty"><span className="brand-mark"><Icon name="chat" /></span><h2>مکالمه را شروع کنید</h2><p>پیام بنویسید یا صدایتان را ضبط کنید</p></div>}
        {messages.map(message => <div className="chat-turn" key={message.id}>{message.kind !== 'opener' && <div className={message.audio_url ? 'bubble bubble-audio' : 'bubble'}>
          {message.audio_url ? <>
            <AudioPlayer src={message.audio_url} label="پیام صوتی" compact />
            {message.transcription?.status === 'pending' && <p className="transcript-status" role="status"><span className="spinner" /> در حال تبدیل صدا به متن</p>}
            {message.transcription?.status === 'done' && <Transcript transcription={message.transcription} />}
            {message.transcription?.status === 'empty' && <p className="transcript-status">گفتاری در این ضبط پیدا نشد.</p>}
            {message.transcription?.status === 'failed' && <p className="transcript-status">تبدیل صدا به متن انجام نشد.</p>}
          </> : <div dir="auto">{message.text}</div>}
        </div>}
        {message.reply?.status === 'done' && <div className={message.reply.audio_url ? 'bubble ai-bubble has-reply-audio' : 'bubble ai-bubble'}>
          <div dir="auto">{message.reply.text}</div>
          {message.reply.audio_url && <AudioPlayer src={message.reply.audio_url} label="صدای پاسخ" autoPlayOnce={sentHere.current.has(message.id) || (canSend && message.kind === 'opener')} compact />}
          {message.reply.audio_status === 'failed' && <p className="transcript-status">صدای پاسخ آماده نشد.</p>}
        </div>}
        {message.reply?.status === 'pending' && message.transcription?.status !== 'pending' &&
          <div className="bubble ai-bubble typing-dots" role="status" aria-label="در انتظار پاسخ"><span /><span /><span /></div>}
        {message.reply?.status === 'failed' && <div className="bubble ai-bubble">
          <div role="status">پاسخ هوش مصنوعی دریافت نشد.</div>
          <button type="button" disabled={retrying.includes(message.id)} onClick={() => void retryReply(message.id)}>تلاش دوباره</button>
        </div>}
        </div>)}
      </div>
      {error && !voiceOpen && <p className="chat-error" role="alert">{error}</p>}
      {canCompose && <form className="composer" onSubmit={send}>
        <textarea dir="auto" rows={1} maxLength={8000} aria-label="پیام" placeholder="پیام بنویسید…" value={draft} onChange={event => setDraft(event.target.value)}
          onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} />
        <button type="button" className="icon-button" ref={voiceButton} aria-label="ضبط صدا" disabled={busy} onClick={start}><Icon name="mic" /></button>
        <button className="primary icon-button" aria-label="ارسال پیام" disabled={busy || !draft.trim()}><Icon name="send" /></button>
      </form>}
      <dialog ref={dialog} className="voice-dialog" aria-labelledby="voice-title"
        onCancel={event => { event.preventDefault(); if (!busy && voice !== 'request') cancel(); }}>
        <div className="voice-content">
          {voice !== 'ready' && <div aria-hidden="true" className={'orb' + (voice === 'recording' ? ' pulsing' : '')}><span /><span /><span /><span /><span /></div>}
          <h2 id="voice-title">{voice === 'request' ? 'در انتظار دسترسی به میکروفن…' : voice === 'recording' ? 'در حال ضبط صدا…' : 'پیام صوتی آماده است'}</h2>
          {preview && <AudioPlayer key={preview} src={preview} label="پیش‌نمایش صدا" compact />}
          {error && <p role="alert">{error}</p>}
          <div className="voice-actions">
            <button disabled={busy || voice === 'request'} onClick={cancel}>لغو</button>
            {voice === 'recording' && <button className="primary" onClick={() => stop()}>پایان ضبط</button>}
            {voice === 'ready' && <button className="primary" disabled={busy} onClick={() => void send()}>ارسال صدا</button>}
          </div>
        </div>
      </dialog>
    </main>
  );
}
