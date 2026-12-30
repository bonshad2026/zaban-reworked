import { useEffect, useState } from 'react';
import { api } from './api';

type Topic = {
  id: number;
  title: string;
  title_fa: string;
  subtopics: { id: number; title: string; title_fa: string | null; completed: boolean }[];
};

export default function TopicSessions() {
  const [topics, setTopics] = useState<Topic[]>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    api<Topic[]>('/communication-topics', { signal: controller.signal })
      .then(setTopics)
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, []);

  return <main className="topic-sessions">
    <div className="topics-intro"><h2>مسیر جلسه‌ها</h2><p>موضوع‌ها و پیشرفت شما در زیرموضوع‌های هر جلسه</p></div>
    {failed && <p role="alert">دریافت موضوع‌ها انجام نشد. دوباره تلاش کنید.</p>}
    {!topics && !failed && <p role="status">در حال بارگیری…</p>}
    {topics?.length === 0 && <p>هنوز موضوعی ثبت نشده است.</p>}
    {topics?.map(topic => {
      const completed = topic.subtopics.filter(subtopic => subtopic.completed).length;
      return <article className="topic-row" key={topic.id}>
        <div className="topic-heading">
          <h3>{topic.title_fa}</h3><span lang="en" dir="ltr">{topic.title}</span>
          <small>{completed.toLocaleString('fa-IR')} از {topic.subtopics.length.toLocaleString('fa-IR')} خوانده شده</small>
        </div>
        <ul className="topic-subtopics">{topic.subtopics.map(subtopic => <li key={subtopic.id} className={subtopic.completed ? 'is-complete' : ''}>
          <span className="subtopic-label"><span lang="en" dir="ltr">{subtopic.title}</span>{subtopic.title_fa && <span lang="fa">{subtopic.title_fa}</span>}</span>
          {subtopic.completed && <span className="topic-check" aria-label="خوانده شده">✓</span>}
        </li>)}</ul>
      </article>;
    })}
  </main>;
}
