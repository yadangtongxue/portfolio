/* 知识星图：24 节气成环 · 四季枢纽放射 · 时序连边 */
import { api } from '../api.js';
import { esc, setAccent, hexA } from '../ui.js';

const SEASON_COLOR = { 春: '#7FA46B', 夏: '#C1583F', 秋: '#C98A52', 冬: '#3F5D7A' };

export async function renderGraph(el) {
  const [graph, today] = await Promise.all([api.graph(), api.today()]);
  setAccent(today.current.colorHex);

  el.innerHTML = `
  <div class="wrap">
    <section class="section">
      <div class="section__head">
        <div>
          <span class="chapter">星图</span>
          <h2 class="section__title">二十四节气知识星图</h2>
          <p class="section__sub">外环是时序相生的 24 个节气，内圈四方是四季枢纽，辐条表示归属关系</p>
        </div>
        <div class="rule"></div>
        <span class="pill pill--accent"><span class="dot"></span>今日 · ${esc(today.current.name)}</span>
      </div>

      <div class="graph-stage" id="stage">
        <canvas id="graph-canvas"></canvas>
        <div class="graph-hud">
          <b>星图 · 三十节点</b>
          24 节气 ＋ 4 季 ＋ 48 条关系边
        </div>
        <div class="graph-tip" id="tip"></div>
      </div>

      <div class="graph-legend">
        <span><i style="background:#7FA46B"></i>春 · 生发</span>
        <span><i style="background:#C1583F"></i>夏 · 繁盛</span>
        <span><i style="background:#C98A52"></i>秋 · 收敛</span>
        <span><i style="background:#3F5D7A"></i>冬 · 闭藏</span>
        <span style="margin-left:auto">点击任一节气可进入其跨模态详情页</span>
      </div>
    </section>
  </div>`;

  const canvas = el.querySelector('#graph-canvas');
  const stage = el.querySelector('#stage');
  const tip = el.querySelector('#tip');
  let hot = null;

  const layout = () => {
    const w = stage.clientWidth;
    const h = stage.clientHeight;
    const cx = w / 2;
    const cy = h / 2;
    const rTerm = Math.min(w, h) * 0.38;
    const rHub = rTerm * 0.42;
    const termNodes = graph.nodes.filter((n) => n.type === 'term');
    const nodes = [];
    termNodes.forEach((n, i) => {
      const a = (-90 + i * 15) * (Math.PI / 180);
      nodes.push({ ...n, x: cx + rTerm * Math.cos(a), y: cy + rTerm * Math.sin(a), r: 4.6 });
    });
    ['春', '夏', '秋', '冬'].forEach((s, i) => {
      const a = (-45 + i * 90) * (Math.PI / 180);
      nodes.push({
        id: `s${s}`, label: s, type: 'season', color: SEASON_COLOR[s],
        x: cx + rHub * Math.cos(a), y: cy + rHub * Math.sin(a), r: 26,
      });
    });
    return { w, h, cx, cy, rTerm, rHub, nodes };
  };

  let L = layout();

  const draw = () => {
    const dpr = window.devicePixelRatio || 1;
    canvas.width = L.w * dpr;
    canvas.height = L.h * dpr;
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, L.w, L.h);

    const terms = L.nodes.filter((n) => n.type === 'term');
    const hubs = L.nodes.filter((n) => n.type === 'season');

    // 参考圆
    [L.rTerm, L.rTerm * 0.7, L.rHub].forEach((r, i) => {
      ctx.beginPath();
      ctx.arc(L.cx, L.cy, r, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(28,27,25,${i === 0 ? 0.14 : 0.07})`;
      ctx.lineWidth = 1;
      ctx.setLineDash(i === 0 ? [] : [3, 6]);
      ctx.stroke();
      ctx.setLineDash([]);
    });

    // 四季色带：把 24 节气按季切成四段弧
    ['春', '夏', '秋', '冬'].forEach((sn) => {
      const idxs = terms.map((t, i) => (t.season === sn ? i : -1)).filter((i) => i >= 0);
      if (!idxs.length) return;
      const a0 = (-90 + idxs[0] * 15 - 7.5) * (Math.PI / 180);
      const a1 = (-90 + (idxs[idxs.length - 1] + 1) * 15 - 7.5) * (Math.PI / 180);
      ctx.beginPath();
      ctx.arc(L.cx, L.cy, L.rTerm - 9, a0, a1);
      ctx.arc(L.cx, L.cy, L.rTerm - 27, a1, a0, true);
      ctx.closePath();
      ctx.fillStyle = hexA(SEASON_COLOR[sn], 0.09);
      ctx.fill();
    });

    // 时序环
    ctx.beginPath();
    terms.forEach((n, i) => (i ? ctx.lineTo(n.x, n.y) : ctx.moveTo(n.x, n.y)));
    ctx.closePath();
    ctx.strokeStyle = 'rgba(28,27,25,.20)';
    ctx.lineWidth = 1.1;
    ctx.stroke();

    // 四季辐条
    hubs.forEach((hub) => {
      terms.filter((t) => t.season === hub.label).forEach((t) => {
        const g = ctx.createLinearGradient(hub.x, hub.y, t.x, t.y);
        g.addColorStop(0, hexA(hub.color, 0.4));
        g.addColorStop(1, hexA(t.color, 0.18));
        ctx.beginPath();
        ctx.moveTo(hub.x, hub.y);
        ctx.lineTo(t.x, t.y);
        ctx.strokeStyle = g;
        ctx.lineWidth = 1.2;
        ctx.stroke();
      });
    });

    // 节气节点与标签
    terms.forEach((n) => {
      const isHot = hot && hot.id === n.id;
      const isToday = n.label === today.current.name;
      ctx.beginPath();
      ctx.arc(n.x, n.y, isHot || isToday ? n.r + 3 : n.r, 0, Math.PI * 2);
      ctx.fillStyle = n.color;
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = 'rgba(251,249,244,.95)';
      ctx.stroke();

      if (isToday) {
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r + 9, 0, Math.PI * 2);
        ctx.strokeStyle = hexA(n.color, 0.55);
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      const cos = Math.cos(Math.atan2(n.y - L.cy, n.x - L.cx));
      const sin = Math.sin(Math.atan2(n.y - L.cy, n.x - L.cx));
      const labelR = n.r + 16;
      const lx = n.x + cos * labelR;
      const ly = n.y + sin * labelR + 4;
      ctx.font = `${isHot || isToday ? '600 ' : ''}12px "Songti SC", "SimSun", serif`;
      ctx.fillStyle = isHot || isToday ? 'rgba(28,27,25,.95)' : 'rgba(28,27,25,.62)';
      ctx.textAlign = Math.abs(cos) < 0.25 ? 'center' : cos > 0 ? 'left' : 'right';
      ctx.textBaseline = 'middle';
      ctx.fillText(n.label, lx, ly);
    });

    // 四季枢纽
    hubs.forEach((hub) => {
      ctx.beginPath();
      ctx.arc(hub.x, hub.y, hub.r, 0, Math.PI * 2);
      ctx.fillStyle = hexA(hub.color, 0.14);
      ctx.fill();
      ctx.strokeStyle = hexA(hub.color, 0.55);
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.font = '600 20px "Songti SC", "SimSun", serif';
      ctx.fillStyle = hub.color;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(hub.label, hub.x, hub.y + 1);
    });

    // 中心标识
    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(28,27,25,.86)';
    ctx.font = '600 17px "Songti SC", "SimSun", serif';
    ctx.fillText('二 十 四 节 气', L.cx, L.cy - 4);
    ctx.fillStyle = 'rgba(28,27,25,.4)';
    ctx.font = '10px "Microsoft YaHei", sans-serif';
    ctx.fillText('TWENTY-FOUR SOLAR TERMS', L.cx, L.cy + 16);
  };

  const pick = (mx, my) => {
    let best = null;
    let min = 18;
    L.nodes.forEach((n) => {
      const d = Math.hypot(n.x - mx, n.y - my);
      if (d < min) { min = d; best = n; }
    });
    return best;
  };

  canvas.addEventListener('mousemove', (e) => {
    const rect = canvas.getBoundingClientRect();
    const n = pick(e.clientX - rect.left, e.clientY - rect.top);
    if ((n && hot && n.id === hot.id) || (!n && !hot)) return;
    hot = n;
    draw();
    if (n) {
      tip.textContent = n.type === 'term' ? `${n.label} · 点击展开` : `${n.label}季 · ${n.label === '春' ? '生发' : n.label === '夏' ? '繁盛' : n.label === '秋' ? '收敛' : '闭藏'}`;
      tip.style.left = `${n.x + 16}px`;
      tip.style.top = `${n.y - 12}px`;
      tip.style.opacity = 1;
      canvas.style.cursor = n.type === 'term' ? 'pointer' : 'default';
    } else {
      tip.style.opacity = 0;
      canvas.style.cursor = 'default';
    }
  });

  canvas.addEventListener('click', (e) => {
    const rect = canvas.getBoundingClientRect();
    const n = pick(e.clientX - rect.left, e.clientY - rect.top);
    if (n && n.type === 'term') location.hash = `#/term/${n.termId}`;
  });

  canvas.addEventListener('mouseleave', () => { hot = null; tip.style.opacity = 0; draw(); });

  draw();
  window.addEventListener('resize', () => { L = layout(); draw(); }, { once: true });
}
