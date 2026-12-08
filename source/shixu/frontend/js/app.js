/* 路由与外壳：hash 路由 → 视图渲染，顶栏状态同步 */
import { api } from './api.js';
import { esc } from './ui.js';
import { renderHome } from './views/home.js';
import { renderAtlas } from './views/atlas.js';
import { renderDetail } from './views/detail.js';
import { renderGraph } from './views/graph.js';
import { renderJourney } from './views/journey.js';
import { renderAsk, renderSearch } from './views/ask.js';
import { renderApiDoc } from './views/apidoc.js';

const view = document.getElementById('view');

function parse() {
  const raw = location.hash.replace(/^#\/?/, '');
  const [pathPart, queryPart] = raw.split('?');
  const segs = pathPart.split('/').filter(Boolean);
  return { segs, params: new URLSearchParams(queryPart || '') };
}

function setActiveNav(name) {
  document.querySelectorAll('.nav a').forEach((a) => {
    a.classList.toggle('is-active', a.dataset.route === name);
  });
}

async function route() {
  const { segs, params } = parse();
  const head = segs[0] || 'home';
  const id = segs[1];
  setActiveNav(head === 'term' ? 'atlas' : head === 'search' ? 'ask' : head);

  view.innerHTML = `<div class="skeleton"><div class="skeleton__seal">时</div><p>正在载入时序……</p></div>`;
  try {
    if (head === 'home' || head === '') {
      await renderHome(view);
    } else if (head === 'atlas') {
      await renderAtlas(view);
    } else if (head === 'term') {
      await renderDetail(view, Number(id) || 1);
    } else if (head === 'graph') {
      await renderGraph(view);
    } else if (head === 'journey') {
      await renderJourney(view, params);
    } else if (head === 'ask') {
      await renderAsk(view, params);
    } else if (head === 'search') {
      await renderSearch(view, params);
    } else if (head === 'api') {
      await renderApiDoc(view);
    } else {
      view.innerHTML = `<div class="skeleton"><p>页面不存在，<a href="#/" style="text-decoration:underline">回到首页</a></p></div>`;
    }
  } catch (err) {
    console.error(err);
    view.innerHTML = `<div class="skeleton">
      <div class="skeleton__seal">!</div>
      <p style="color:#b03a2e">载入失败：${esc(err.message)}</p>
      <p style="margin-top:10px">请确认后端已启动（python run.py），接口地址 /api</p></div>`;
  }
  window.scrollTo({ top: 0, behavior: 'instant' in window ? 'instant' : 'auto' });
}

async function fillTopbar() {
  const meta = document.getElementById('topbar-meta');
  try {
    const today = await api.today();
    meta.innerHTML = `
      <span class="pill"><span class="dot" style="background:${today.current.colorHex}"></span>
        今日 ${esc(today.current.name)} · ${today.daysToNext} 天后 ${esc(today.next.name)}</span>`;
  } catch {
    meta.innerHTML = '<span class="pill pill--ghost">后端未连接</span>';
  }
}

window.addEventListener('hashchange', route);
window.addEventListener('load', () => {
  if (!location.hash) location.hash = '#/';
  else route();
});
fillTopbar();
route();
