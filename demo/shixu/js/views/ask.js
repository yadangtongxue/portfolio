/* 出版知识服务：问答、全文检索、个性化推荐与个人签册 */
import { api, uid } from '../api.js';
import { esc, setAccent, toast, deepen } from '../ui.js';

export async function renderAsk(el, params) {
  setAccent('#3F5D7A');
  const [reco, notes, meta] = await Promise.all([api.recommend(uid()), api.notes(uid()), api.meta()]);

  el.innerHTML = `
  <div class="wrap">
    <section class="section">
      <div class="section__head">
        <div>
          <span class="chapter">问学</span>
          <h2 class="section__title">向节气提一个问题</h2>
          <p class="section__sub">节气实体识别 ＋ 意图槽位匹配：习俗、农事、养生、诗词、物候、气候、时序，七类问法皆有答</p>
        </div>
        <div class="rule"></div>
        <span class="pill pill--ghost">已开放 ${meta.modalities.length} 种模态</span>
      </div>

      <div class="ask-box">
        <input id="q" placeholder="例如：立春有什么习俗 / 大暑怎么养生 / 「露从今夜白」写的是哪个节气" autocomplete="off">
        <button class="btn btn--accent" id="ask-btn">提问</button>
      </div>
      <div class="suggest-row" id="suggest"></div>

      <div id="answer-area"></div>
    </section>

    <section class="section section--tight">
      <div class="section__head">
        <div>
          <h3 class="section__title" style="font-size:22px">为你推荐</h3>
          <p class="section__sub">依据今日节气、时序距离与印章收集进度加权排序</p>
        </div>
        <div class="rule"></div>
      </div>
      <div class="reco-grid">
        ${reco.items.map((r) => `
          <a class="reco" href="#/term/${r.termId}">
            <span class="reco__bar" style="background:${r.colorHex}"></span>
            <span class="reco__reason">${esc(r.reason)} · 相关度 ${r.score}</span>
            <div class="reco__name" style="color:${deepen(r.colorHex, .35)}">${esc(r.name)}</div>
            <p class="reco__text">${esc(r.summary)}</p>
          </a>`).join('')}
      </div>
    </section>

    <section class="section section--tight">
      <div class="section__head">
        <div><h3 class="section__title" style="font-size:22px">我的签册</h3>
          <p class="section__sub">在任意节气页写下的笔记都会汇入这里</p></div>
        <div class="rule"></div>
        <span class="pill">${notes.items.length} 条笔记</span>
      </div>
      <div class="note-list" id="notes">
        ${notes.items.length ? notes.items.map((n) => `
          <div class="note-item" style="border-color:${n.color || 'var(--accent)'}">
            ${esc(n.content)}
            <small>${esc(n.termName || '未归属')} · ${esc(n.createdAt)}</small>
          </div>`).join('') : '<p style="color:var(--ink-3);font-size:13.5px">还没有笔记。去节气页写下第一句，积分 +3。</p>'}
      </div>
    </section>
  </div>`;

  const input = el.querySelector('#q');
  const area = el.querySelector('#answer-area');
  const suggestBox = el.querySelector('#suggest');
  const suggestions = ['立春有什么习俗', '大暑怎么养生', '清明之后的节气', '「露从今夜白」写的是哪个节气', '霜降的物候有哪些'];

  suggestBox.innerHTML = suggestions.map((s) => `<button class="chip" data-q="${s}">${s}</button>`).join('');
  suggestBox.addEventListener('click', (e) => {
    const b = e.target.closest('.chip');
    if (!b) return;
    input.value = b.dataset.q;
    ask();
  });

  el.querySelector('#ask-btn').addEventListener('click', ask);
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') ask(); });

  async function ask() {
    const question = input.value.trim();
    if (!question) { toast('先输入一个问题'); return; }
    area.innerHTML = '<p style="margin-top:26px;color:var(--ink-3);font-size:13px">正在检索知识库……</p>';
    try {
      const res = await api.qa(question, uid());
      area.innerHTML = answerHTML(res);
      area.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (err) {
      area.innerHTML = `<p style="margin-top:26px;color:var(--seal)">服务暂时不可用：${esc(err.message)}</p>`;
    }
  }

  if (params.get('q')) { input.value = params.get('q'); ask(); }
}

function answerHTML(res) {
  return `<div class="answer fade-in">
    <span class="answer__tag">${intentLabel(res.intent)}${res.term ? ` · ${esc(res.term.name)}` : ''}</span>
    <p class="answer__text">${esc(res.answer)}</p>
    ${res.cards && res.cards.length ? `<div class="answer__cards">
      ${res.cards.map((c) => `
        <a class="k-card" href="#/term/${c.termId}" style="border-left-color:${c.accent}">
          <div class="k-card__type">${esc(c.type)}</div>
          <div class="k-card__title">${esc(c.title)}</div>
          <p class="k-card__text">${esc(c.text)}</p>
        </a>`).join('')}
    </div>` : ''}
    ${res.related && res.related.length ? `<div style="margin-top:20px;display:flex;gap:8px;align-items:center;flex-wrap:wrap">
      <span style="font-size:12px;color:var(--ink-3);letter-spacing:.1em">同季延伸</span>
      ${res.related.map((r) => `<a class="chip" href="#/term/${r.id}">${esc(r.name)}</a>`).join('')}
    </div>` : ''}
  </div>`;
}

function intentLabel(intent) {
  return {
    wellness: '养生意图 · 命中', custom: '习俗意图 · 命中', farming: '农事意图 · 命中',
    poem: '诗词意图 · 命中', phenology: '物候意图 · 命中', climate: '数据意图 · 命中',
    color: '色彩意图 · 命中', neighbor: '时序意图 · 命中', today: '时令意图 · 命中',
    summary: '实体识别 · 总述', search: '全文检索 · 兜底', empty: '等待输入',
  }[intent] || '知识服务';
}

/* 检索结果页 */
export async function renderSearch(el, params) {
  setAccent('#3F5D7A');
  const keyword = params.get('q') || '';
  const data = keyword ? await api.search(keyword) : { keyword: '', total: 0, groups: [] };

  el.innerHTML = `
  <div class="wrap">
    <section class="section">
      <div class="section__head">
        <div>
          <span class="chapter">检索</span>
          <h2 class="section__title">全文检索「${esc(keyword)}」</h2>
          <p class="section__sub">同时命中节气释文、七十二候与二十四首节气诗词，按类型聚合</p>
        </div>
        <div class="rule"></div>
        <span class="pill">共 ${data.total} 条</span>
      </div>

      <div class="ask-box">
        <input id="sq" value="${esc(keyword)}" placeholder="输入关键词，如 雪、菊、霜" autocomplete="off">
        <button class="btn btn--accent" id="sq-btn">检索</button>
      </div>

      ${data.groups.map((g) => `
        <div class="result-group">
          <h4>${esc(g.label)} · ${g.items.length} 条</h4>
          <div class="result-list">
            ${g.items.map((it) => `
              <a class="result-row" href="#/term/${it.termId}">
                <b><i class="dotc" style="background:${it.color}"></i>${esc(it.title)}</b>
                <p>${esc(it.snippet)}</p>
              </a>`).join('')}
          </div>
        </div>`).join('') || `<p style="margin-top:30px;color:var(--ink-3);font-size:14px">
          没有找到「${esc(keyword)}」相关内容，试试「雪」「菊」「霜」等关键词。</p>`}
    </section>
  </div>`;

  const go = () => {
    const v = el.querySelector('#sq').value.trim();
    if (v) location.hash = `#/search?q=${encodeURIComponent(v)}`;
  };
  el.querySelector('#sq-btn').addEventListener('click', go);
  el.querySelector('#sq').addEventListener('keydown', (e) => { if (e.key === 'Enter') go(); });
}
