/* 节气图鉴：24 张卡片 + 季节筛选 */
import { api } from '../api.js';
import { termArt, esc, setAccent } from '../ui.js';

const SEASONS = ['全部', '春', '夏', '秋', '冬'];

export async function renderAtlas(el) {
  const terms = await api.terms();
  setAccent('#7FA46B');
  let active = '全部';

  el.innerHTML = `
  <div class="wrap">
    <section class="section">
      <div class="section__head">
        <div>
          <span class="chapter">图鉴</span>
          <h2 class="section__title">二十四节气图鉴</h2>
          <p class="section__sub">每一枚卡片都是一条出版条目：色彩、日期、候应、释文与跨模态关联</p>
        </div>
        <div class="rule"></div>
        <div class="filters" id="filters">
          ${SEASONS.map((s) => `<button class="chip${s === active ? ' is-active' : ''}" data-season="${s}">${s}</button>`).join('')}
        </div>
      </div>
      <div class="atlas-grid" id="grid"></div>
    </section>
  </div>`;

  const grid = el.querySelector('#grid');
  const draw = () => {
    const list = active === '全部' ? terms : terms.filter((t) => t.season === active);
    grid.innerHTML = list.map(card).join('');
    grid.querySelectorAll('.term-card').forEach((a) => {
      a.addEventListener('mouseenter', () => setAccent(a.dataset.color));
    });
  };

  el.querySelector('#filters').addEventListener('click', (e) => {
    const btn = e.target.closest('.chip');
    if (!btn) return;
    active = btn.dataset.season;
    el.querySelectorAll('.chip').forEach((c) => c.classList.toggle('is-active', c === btn));
    draw();
  });

  draw();
}

function card(t) {
  return `<a class="term-card" href="#/term/${t.id}" data-color="${t.colorHex}">
    ${termArt(t)}
    <div class="term-card__body">
      <span class="term-card__idx">${String(t.id).padStart(2, '0')}</span>
      <div class="term-card__name">${esc(t.name)}</div>
      <div class="term-card__range">${esc(t.dateRange)} · 黄经 ${t.longitude}°</div>
      <p class="term-card__summary">${esc(t.summary)}</p>
      <div class="term-card__foot">
        <span class="swatch"><i style="background:${t.colorHex}"></i>${esc(t.colorName)}</span>
        <span>${esc(t.season)}·${esc(t.keywords[0])}</span>
      </div>
    </div>
  </a>`;
}
