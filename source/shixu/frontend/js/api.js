/* 与后端通信的唯一出口：统一错误处理、超时与轻量缓存 */
const BASE = '/api';
const cache = new Map();

async function request(path, options = {}) {
  const url = path.startsWith('http') ? path : BASE + path;
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`接口 ${path} 返回 ${res.status} ${text.slice(0, 120)}`);
  }
  return res.json();
}

const get = async (path, useCache = true) => {
  if (useCache && cache.has(path)) return cache.get(path);
  const data = await request(path);
  cache.set(path, data);
  return data;
};

const post = (path, body) =>
  request(path, { method: 'POST', body: JSON.stringify(body) });

export const api = {
  meta: () => get('/meta'),
  today: () => get('/terms/today'),
  terms: () => get('/terms').then((r) => r.items),
  term: (id) => get(`/terms/${id}`),
  graph: () => get('/graph'),
  stats: () => get('/stats/overview'),
  search: (q) => get(`/search?q=${encodeURIComponent(q)}`),
  qa: (question, uid) => post('/qa', { question, uid }),
  recommend: (uid) => get(`/recommend?uid=${encodeURIComponent(uid || '')}`, false),
  quizStart: (size = 5) => post(`/quiz/start?size=${size}`, {}),
  quizSubmit: (uid, answers) => post('/quiz/submit', { uid, answers }),
  profile: (uid) => get(`/users/${encodeURIComponent(uid)}/profile`, false),
  checkin: (uid) => post('/users/checkin', { uid }),
  notes: (uid) => get(`/users/${encodeURIComponent(uid)}/notes`, false),
  addNote: (uid, termId, content) => post('/users/notes', { uid, termId, content }),
};

/* 本地身份：演示场景下用 localStorage 维持一个稳定的访客账号 */
export function uid() {
  let id = localStorage.getItem('shixu_uid');
  if (!id) {
    id = 'guest-' + Math.random().toString(36).slice(2, 10);
    localStorage.setItem('shixu_uid', id);
  }
  return id;
}
