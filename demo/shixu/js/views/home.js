/* 首页：品牌入口 + 今日节气 + 三大能力入口 + 数据总览 */
import { api } from '../api.js';
import { wheelSVG, esc, setAccent, hexA, deepen } from '../ui.js';
import { drawClimate } from '../components/chart.js';

export async function renderHome(el) {
  const [today, terms, stats] = await Promise.all([api.today(), api.terms(), api.stats()]);
  const cur = today.current;
  const nxt = today.next;
  setAccent(cur.colorHex);

  const c = stats.counts;
  el.innerHTML = `
  <div class="wrap">
    <section class="hero">
      <div class="hero__left fade-in">
        <div class="hero__eyebrow"><span></span>数字出版 · 跨模态案例</div>
        <h1>让节气<br>在<em>五种模态</em>里生长</h1>
        <div class="hero__en">Cross-modal Publishing of the 24 Solar Terms</div>
        <p class="hero__lead">
          以二十四节气为内容母题，把「文、图、声、数、网」编织成一册会呼吸的时序图鉴：
          可读、可听、可视、可玩，亦可在问答之间被重新讲述。
        </p>
        <div class="hero__actions">
          <a class="btn" href="#/atlas">进入节气图鉴</a>
          <a class="btn btn--ghost" href="#/graph">查看知识星图</a>
        </div>
        <div class="hero__stats">
          <div><b>${c.terms}</b><span>个节气</span></div>
          <div><b>${c.phenology}</b><span>条物候</span></div>
          <div><b>${c.quiz}</b><span>道题库</span></div>
          <div><b>5</b><span>种模态</span></div>
        </div>
      </div>
      <div class="hero__wheel fade-in">
        ${wheelSVG(terms, cur.id)}
      </div>
    </section>

    <section class="section section--tight">
      <div class="section__head">
        <div>
          <span class="chapter">壹 · 今日</span>
          <h2 class="section__title">此刻正处在「${esc(cur.name)}」</h2>
          <p class="section__sub">节气不仅是日期刻度，更是一整套关于气候、物候与人事的经验出版</p>
        </div>
        <div class="rule"></div>
        <a class="btn btn--ghost btn--sm" href="#/term/${cur.id}">展开全篇</a>
      </div>

      <div class="today">
        <div class="today__cell">
          <h4>今日节气</h4>
          <div class="today__name" style="color:${deepen(cur.colorHex, .35)}">${esc(cur.name)}
            <small>${esc(cur.dateRange)} · 太阳黄经 ${cur.longitude}°</small></div>
          <p class="today__desc">${esc(cur.summary)}</p>
          <div class="bar"><i style="width:${Math.max(8, 100 - (today.daysToNext / 15) * 100)}%"></i></div>
        </div>
        <div class="today__cell">
          <h4>时序倒计时</h4>
          <div class="today__count"><b>${today.daysToNext}</b><span>天后进入「${esc(nxt.name)}」</span></div>
          <p class="today__desc" style="font-size:13px">${esc(nxt.summary)}</p>
          <a class="btn btn--ghost btn--sm" style="margin-top:14px" href="#/term/${nxt.id}">预览 ${esc(nxt.name)}</a>
        </div>
        <div class="today__cell">
          <h4>三候 · 五日为一候</h4>
          <div class="hou-list">
            ${cur.phenology.map((p) => `<div><em>${esc(p.phase)}</em><b>${esc(p.name)}</b></div>`).join('')}
          </div>
          <p class="today__desc" style="font-size:12.5px;margin-top:10px">${esc(cur.phenology[0].desc)}</p>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="section__head">
        <div>
          <span class="chapter">贰 · 能力</span>
          <h2 class="section__title">三条主线，一个出版系统</h2>
          <p class="section__sub">知识可视化负责「看懂」，知识服务负责「问到」，游戏化负责「留下」</p>
        </div>
        <div class="rule"></div>
      </div>

      <div class="entries">
        <a class="entry" href="#/graph">
          ${entryArt(cur.colorHex)}
          <span class="entry__no">壹</span>
          <h3>出版知识可视化</h3>
          <p>把 24 节气、四季与七十二候组织成一张可交互的星图，时序关系与季节归属一屏可见。</p>
          <ul class="entry__list">
            <li><span>全局知识星图</span><span>30 节点 / 48 边</span></li>
            <li><span>节气轮盘</span><span>黄经 + 色彩</span></li>
            <li><span>气候序列图</span><span>气温 / 降水</span></li>
          </ul>
          <span class="entry__go">进入星图</span>
        </a>

        <a class="entry" href="#/ask">
          ${entryArt('#3F5D7A')}
          <span class="entry__no">贰</span>
          <h3>出版知识服务</h3>
          <p>检索、问答、推荐三件套：以实体识别与意图槽位解析，把结构化知识组织成自然语言答复。</p>
          <ul class="entry__list">
            <li><span>跨模态全文检索</span><span>节气/物候/诗词</span></li>
            <li><span>规则式问答</span><span>8 类意图</span></li>
            <li><span>个性化推荐</span><span>时序距离加权</span></li>
          </ul>
          <span class="entry__go">开始问学</span>
        </a>

        <a class="entry" href="#/journey">
          ${entryArt('#B03A2E')}
          <span class="entry__no">叁</span>
          <h3>出版游戏化</h3>
          <p>以「藏印」为主线：答对题目即得该节气印章，二十四印集齐，一册图鉴才算真正读完。</p>
          <ul class="entry__list">
            <li><span>答题闯关</span><span>5 题 / 轮</span></li>
            <li><span>印章墙</span><span>24 枚</span></li>
            <li><span>积分等级</span><span>6 级称号</span></li>
          </ul>
          <span class="entry__go">去闯关</span>
        </a>
      </div>
    </section>

    <section class="section">
      <div class="section__head">
        <div>
          <span class="chapter">叁 · 数据</span>
          <h2 class="section__title">把气候写成一条曲线</h2>
          <p class="section__sub">同一批内容，在数据模态下成为可比较、可追踪的年度序列</p>
        </div>
        <div class="rule"></div>
      </div>

      <div class="metrics">
        <div class="metric"><b>${c.terms}</b><span>节气条目</span></div>
        <div class="metric"><b>${c.phenology}</b><span>物候条目</span></div>
        <div class="metric"><b>${c.quiz}</b><span>知识题目</span></div>
        <div class="metric"><b>13</b><span>开放接口</span></div>
      </div>

      <div class="climate-panel">
        <div class="climate-panel__head">
          <h4>二十四节气气温与降水（华东地区多年平均 · 示意）</h4>
          <div class="legend">
            <span><i style="background:${cur.colorHex}"></i>平均气温 ℃</span>
            <span><i style="background:${hexA('#3F5D7A', 0.45)}"></i>平均降水 mm</span>
          </div>
        </div>
        <canvas id="climate" style="width:100%;height:260px"></canvas>
      </div>
    </section>
  </div>`;

  const canvas = el.querySelector('#climate');
  const idx = stats.series.findIndex((d) => d.name === cur.name);
  drawClimate(canvas, stats.series, cur.colorHex, idx);

  el.querySelectorAll('.wheel__seg').forEach((seg) => {
    seg.addEventListener('click', () => { location.hash = `#/term/${seg.dataset.term}`; });
  });
}

function entryArt(color) {
  return `<svg class="entry__art" viewBox="0 0 130 100" aria-hidden="true">
    <path d="M0 78 L26 58 L48 72 L72 50 L96 70 L118 56 L130 66 L130 100 L0 100 Z" fill="${color}" opacity=".18"/>
    <path d="M0 90 L30 76 L58 88 L86 72 L112 86 L130 78 L130 100 L0 100 Z" fill="${color}" opacity=".3"/>
    <circle cx="96" cy="24" r="12" fill="${color}" opacity=".55"/>
  </svg>`;
}
