const paths = {
  wave: 'M3 12h2l2-5 3 10 4-12 3 9 2-2h2',
  menu: 'M4 6h16M4 12h16M4 18h16',
  close: 'm6 6 12 12M18 6 6 18',
  chat: 'M20 11a8 8 0 0 1-8 8H4l2-4a8 8 0 1 1 14-4ZM9 10h6m-6 4h4',
  chart: 'M4 4v16h16M8 15v-3m4 3V8m4 7V5',
  lessons: 'M4 5h16v14H4zM8 9h8M8 13h8M8 17h5',
  book: 'M12 6c-2-2-5-2-8-1v14c3-1 6-1 8 1m0-14c2-2 5-2 8-1v14c-3-1-6-1-8 1m0-14v14',
  user: 'M20 21a8 8 0 0 0-16 0m12-14a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
  lock: 'M7 10V7a5 5 0 0 1 10 0v3M5 10h14v11H5zM12 14v3',
  logout: 'M10 5H4v14h6m4-11 4 4-4 4m-5-4h9',
  mic: 'M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0V6Zm-3 5v1a6 6 0 0 0 12 0v-1m-6 7v3',
  send: 'M12 19V5m-6 6 6-6 6 6',
  play: 'M9 5v14l11-7z',
  volume: 'M4 10v4h4l5 4V6l-5 4H4Zm12-1a4 4 0 0 1 0 6m2-9a8 8 0 0 1 0 12',
  settings: 'M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7ZM10 2h4l.5 2.5c.6.2 1.2.4 1.7.7l2.2-1.4 2.8 2.8-1.4 2.2c.3.5.5 1.1.7 1.7l2.5.5v4l-2.5.5c-.2.6-.4 1.2-.7 1.7l1.4 2.2-2.8 2.8-2.2-1.4c-.5.3-1.1.5-1.7.7L14 22h-4l-.5-2.5c-.6-.2-1.2-.4-1.7-.7l-2.2 1.4-2.8-2.8 1.4-2.2c-.3-.5-.5-1.1-.7-1.7L1 14v-4l2.5-.5c.2-.6.4-1.2.7-1.7L2.8 5.6l2.8-2.8 2.2 1.4c.5-.3 1.1-.5 1.7-.7L10 2Z',
  pause: 'M9 5v14m6-14v14',
  moon: 'M20.9 13.4A8.5 8.5 0 0 1 10.6 3.1 9 9 0 1 0 20.9 13.4Z',
  sun: 'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M19 5l-1.5 1.5m-11 11L5 19m11-7a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
} as const;

export default function Icon({ name }: { name: keyof typeof paths }) {
  return <svg className="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}
