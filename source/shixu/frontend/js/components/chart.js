/* 数据可视化构件：气温/降水组合图（Canvas，随容器自适应） */
import { hexA } from '../ui.js';

export function drawClimate(canvas, series, accent = '#7a6a8c', highlight = -1) {
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);

  const padL = 44, padR = 16, padT = 16, padB = 34;
  const iw = w - padL - padR;
  const ih = h - padT - padB;
  const n = series.length;

  const tempMax = 36, tempMin = 0;
  const precipMax = 200;
  const xOf = (i) => padL + (iw * i) / (n - 1);
  const yTemp = (v) => padT + ih - (v / tempMax) * ih;
  const yPre = (v) => padT + ih - (v / precipMax) * ih * 0.62;

  // 网格
  ctx.strokeStyle = 'rgba(28,27,25,.08)';
  ctx.lineWidth = 1;
  for (let v = 0; v <= 30; v += 10) {
    const y = yTemp(v);
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
    ctx.fillStyle = 'rgba(28,27,25,.42)';
    ctx.font = '10px "Microsoft YaHei", sans-serif';
    ctx.textAlign = 'right';
    ctx.fillText(`${v}℃`, padL - 8, y + 3);
  }

  // 降水柱
  const bw = Math.max(4, iw / n - 9);
  series.forEach((d, i) => {
    const y = yPre(d.precip);
    ctx.fillStyle = hexA('#3F5D7A', i === highlight ? 0.55 : 0.22);
    ctx.fillRect(xOf(i) - bw / 2, y, bw, padT + ih - y);
  });

  // 气温折线 + 面积
  const grad = ctx.createLinearGradient(0, padT, 0, padT + ih);
  grad.addColorStop(0, hexA(accent, 0.32));
  grad.addColorStop(1, hexA(accent, 0.02));
  ctx.beginPath();
  ctx.moveTo(xOf(0), yTemp(series[0].temp));
  series.forEach((d, i) => ctx.lineTo(xOf(i), yTemp(d.temp)));
  ctx.lineTo(xOf(n - 1), padT + ih);
  ctx.lineTo(xOf(0), padT + ih);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  ctx.beginPath();
  series.forEach((d, i) => (i ? ctx.lineTo(xOf(i), yTemp(d.temp)) : ctx.moveTo(xOf(i), yTemp(d.temp))));
  ctx.strokeStyle = accent;
  ctx.lineWidth = 2;
  ctx.lineJoin = 'round';
  ctx.stroke();

  // 数据点
  series.forEach((d, i) => {
    if (i % 3 !== 0 && i !== highlight) return;
    ctx.beginPath();
    ctx.arc(xOf(i), yTemp(d.temp), i === highlight ? 4 : 2.2, 0, Math.PI * 2);
    ctx.fillStyle = i === highlight ? '#fff' : accent;
    ctx.fill();
    ctx.strokeStyle = accent;
    ctx.lineWidth = 1.4;
    ctx.stroke();
  });

  // 横轴标签
  ctx.font = '10px "Microsoft YaHei", sans-serif';
  ctx.textAlign = 'center';
  series.forEach((d, i) => {
    if (i % 2 !== 0) return;
    ctx.fillStyle = i === highlight ? 'rgba(28,27,25,.9)' : 'rgba(28,27,25,.42)';
    ctx.fillText(d.name, xOf(i), h - 12);
  });
}
