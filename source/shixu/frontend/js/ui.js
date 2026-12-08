/* 通用 UI 构件：二十四节气轮盘、节气插画、轻提示、模态框 */

export const esc = (s = '') =>
  String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* 把节气色向墨色混合，得到用于文字的前景色，保证浅色也有足够对比 */
export function deepen(hex, t = 0.42) {
  const n = parseInt(hex.replace('#', ''), 16);
  const r = Math.round(((n >> 16) & 255) * (1 - t) + 28 * t);
  const g = Math.round(((n >> 8) & 255) * (1 - t) + 27 * t);
  const b = Math.round((n & 255) * (1 - t) + 25 * t);
  return `rgb(${r},${g},${b})`;
}

export const hexA = (hex, a) => {
  const n = parseInt(hex.replace('#', ''), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};

const polar = (cx, cy, r, deg) => {
  const rad = (deg * Math.PI) / 180;
  return [cx + r * Math.cos(rad), cy + r * Math.sin(rad)];
};

function ring(cx, cy, r1, r2, a0, a1) {
  const [x0, y0] = polar(cx, cy, r2, a0);
  const [x1, y1] = polar(cx, cy, r2, a1);
  const [x2, y2] = polar(cx, cy, r1, a1);
  const [x3, y3] = polar(cx, cy, r1, a0);
  return `M${x0.toFixed(2)} ${y0.toFixed(2)} A${r2} ${r2} 0 0 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`
    + ` L${x2.toFixed(2)} ${y2.toFixed(2)} A${r1} ${r1} 0 0 0 ${x3.toFixed(2)} ${y3.toFixed(2)} Z`;
}

/**
 * 二十四节气轮盘
 * @param {Array} terms 节气列表（含 id/name/colorHex）
 * @param {number|null} activeId 高亮节气
 * @param {{center?:string, sub?:string, small?:boolean}} opt
 */
export function wheelSVG(terms, activeId = null) {
  const cx = 260, cy = 260;
  const rOut = 200, rIn = 158;
  const step = 360 / 24;
  const seg = terms.map((t, i) => {
    const a0 = -90 + i * step + 0.9;
    const a1 = -90 + (i + 1) * step - 0.9;
    const active = t.id === activeId;
    return `<path class="wheel__seg" d="${ring(cx, cy, rIn, rOut, a0, a1)}"
      fill="${t.colorHex}" fill-opacity="${active ? 0.92 : 0.2}"
      stroke="${active ? t.colorHex : 'none'}" stroke-width="1"
      data-term="${t.id}"><title>${t.name} · ${t.dateRange}</title></path>`;
  }).join('');

  const labels = terms.map((t, i) => {
    const deg = -90 + i * step + step / 2;
    const [x, y] = polar(cx, cy, rOut + 21, deg);
    const active = t.id === activeId;
    return `<text class="wheel__label${active ? ' is-active' : ''}" x="${x.toFixed(1)}" y="${(y + 4).toFixed(1)}"
      text-anchor="middle">${t.name}</text>`;
  }).join('');

  // 二分二至的菱形标记
  const marks = [4, 10, 16, 22].map((id) => {
    const t = terms.find((x) => x.id === id);
    if (!t) return '';
    const deg = -90 + (id - 1) * step + step / 2;
    const [x, y] = polar(cx, cy, rOut + 36, deg);
    return `<g><path d="M${x} ${y - 4} L${x + 4} ${y} L${x} ${y + 4} L${x - 4} ${y} Z"
      fill="${t.colorHex}" opacity=".75"/></g>`;
  }).join('');

  const ticks = Array.from({ length: 72 }, (_, i) => {
    const deg = -90 + i * 5;
    const major = i % 6 === 0;
    const [x0, y0] = polar(cx, cy, rIn - 12, deg);
    const [x1, y1] = polar(cx, cy, rIn - (major ? 24 : 18), deg);
    return `<line x1="${x0.toFixed(1)}" y1="${y0.toFixed(1)}" x2="${x1.toFixed(1)}" y2="${y1.toFixed(1)}"
      stroke="rgba(28,27,25,${major ? 0.25 : 0.12})" stroke-width="${major ? 1 : 0.6}"/>`;
  }).join('');

  const center = terms.find((t) => t.id === activeId) || terms[0];

  return `<div class="wheel">
    <svg viewBox="0 0 520 520" role="img" aria-label="二十四节气轮盘">
      <g class="wheel__spin" opacity=".5">
        <circle cx="${cx}" cy="${cy}" r="240" fill="none" stroke="rgba(28,27,25,.13)"
          stroke-width="0.8" stroke-dasharray="2 10"/>
      </g>
      <circle cx="${cx}" cy="${cy}" r="${rOut}" fill="none" stroke="rgba(28,27,25,.16)" stroke-width="1"/>
      <circle cx="${cx}" cy="${cy}" r="${rIn}" fill="none" stroke="rgba(28,27,25,.10)" stroke-width="0.8"/>
      ${seg}
      ${ticks}
      <circle cx="${cx}" cy="${cy}" r="${rIn - 30}" fill="${hexA(center.colorHex, 0.05)}"/>
      <circle cx="${cx}" cy="${cy}" r="${rIn - 30}" fill="none" stroke="${hexA(center.colorHex, 0.35)}" stroke-width="1"/>
      <text x="${cx}" y="${cy - 26}" text-anchor="middle" class="wheel__center-sub"
        style="letter-spacing:.32em">${center.season} · ${center.colorName}</text>
      <text x="${cx}" y="${cy + 16}" text-anchor="middle" class="wheel__center-name">${center.name}</text>
      <text x="${cx}" y="${cy + 44}" text-anchor="middle" class="wheel__center-sub">
        黄经 ${center.longitude}°</text>
      ${labels}
      ${marks}
    </svg>
  </div>`;
}

/** 节气卡片的「水墨山水」插画：由节气色与序号生成，同一节气始终一致 */
export function termArt(t, w = 240, h = 92) {
  const seed = (t.id * 37) % 100;
  const sunX = 40 + ((t.id * 53) % 160);
  const sunY = 22 + (seed % 18);
  const sunR = 9 + (t.id % 4) * 2.4;
  return `<svg class="term-card__art" viewBox="0 0 240 92" preserveAspectRatio="none" aria-hidden="true">
    <rect width="240" height="92" fill="${hexA(t.colorHex, 0.10)}"/>
    <circle cx="${sunX}" cy="${sunY}" r="${sunR}" fill="${t.colorHex}" opacity=".82"/>
    <circle cx="${sunX}" cy="${sunY}" r="${sunR + 7}" fill="none" stroke="${t.colorHex}" stroke-opacity=".28"/>
    <path d="M0 66 L34 48 L64 64 L96 42 L132 66 L168 50 L204 68 L240 54 L240 92 L0 92 Z"
      fill="${t.colorHex}" opacity=".22"/>
    <path d="M0 80 L42 66 L84 80 L126 64 L170 80 L210 68 L240 78 L240 92 L0 92 Z"
      fill="${t.colorHex}" opacity=".38"/>
    <line x1="0" y1="91" x2="240" y2="91" stroke="${t.colorHex}" stroke-opacity=".5"/>
  </svg>`;
}

let toastTimer = null;
export function toast(message) {
  const el = document.getElementById('toast');
  el.textContent = message;
  el.classList.add('is-show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('is-show'), 2200);
}

export function openModal(html) {
  const modal = document.getElementById('modal');
  modal.innerHTML = `<div class="modal__panel"><button class="modal__close" aria-label="关闭">×</button>${html}</div>`;
  modal.hidden = false;
  requestAnimationFrame(() => modal.classList.add('is-open'));
  modal.querySelector('.modal__close').onclick = closeModal;
  modal.onclick = (e) => { if (e.target === modal) closeModal(); };
}

export function closeModal() {
  const modal = document.getElementById('modal');
  modal.classList.remove('is-open');
  setTimeout(() => { modal.hidden = true; modal.innerHTML = ''; }, 200);
}

export const seasonClass = (s) => ({ 春: 'spring', 夏: 'summer', 秋: 'autumn', 冬: 'winter' }[s] || '');

export function setAccent(hex) {
  document.documentElement.style.setProperty('--accent', hex);
  document.documentElement.style.setProperty('--accent-soft', hexA(hex, 0.13));
}

export function smoothPath(ctx, pts) {
  ctx.beginPath();
  pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
}
