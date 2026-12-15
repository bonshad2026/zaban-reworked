import { useEffect, useRef, useState } from 'react';
import Icon from './Icon';

export default function AudioPlayer({ src, label, compact = false, autoPlayOnce = false }: { src: string; label: string; compact?: boolean; autoPlayOnce?: boolean }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [failed, setFailed] = useState(false);
  const attempted = useRef(false);

  useEffect(() => {
    const element = audio.current;
    if (!autoPlayOnce || attempted.current || !element) return;
    attempted.current = true;
    void element.play().catch(() => {});
  }, [autoPlayOnce]);

  function update(element: HTMLAudioElement) {
    setTime(element.currentTime);
    setDuration(Number.isFinite(element.duration) ? element.duration : 0);
  }

  async function toggle() {
    const element = audio.current;
    if (!element) return;
    if (!element.paused) { element.pause(); return; }
    try {
      setFailed(false);
      await element.play();
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) setFailed(true);
    }
  }

  return (
    <div className={compact ? 'audio-player audio-player-compact' : 'audio-player'} dir="ltr" role="group" aria-label={label}>
      <audio hidden preload="metadata" ref={audio} src={src}
        onLoadedMetadata={event => update(event.currentTarget)}
        onDurationChange={event => update(event.currentTarget)}
        onTimeUpdate={event => update(event.currentTarget)}
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
        onEnded={() => setPlaying(false)}
        onError={() => { setPlaying(false); setFailed(true); }} />
      <button type="button" className="audio-toggle" aria-label={playing ? 'مکث' : 'پخش صدا'} onClick={() => void toggle()}>
        <Icon name={playing ? 'pause' : 'play'} />
      </button>
      <div className="audio-track">
        {duration > 0 ? <input type="range" aria-label="موقعیت پخش" min={0} max={duration} step={0.1}
          value={Math.min(time, duration)} onChange={event => {
            if (audio.current) { audio.current.currentTime = event.currentTarget.valueAsNumber; update(audio.current); }
          }} /> : <span className={playing ? 'audio-wave moving' : 'audio-wave'} aria-hidden="true">
            <i /><i /><i /><i /><i /><i /><i /><i /><i /><i /><i />
          </span>}
        {failed && <small role="alert" dir="rtl">پخش صدا ممکن نیست</small>}
      </div>
    </div>
  );
}
