/* 声音模态：以五声音阶（宫商角徵羽）为素材，按节气所属季节生成极简音景。
   全部由 Web Audio 实时合成，不依赖外部音频文件。 */

const SEASON_ROOT = { 春: 293.66, 夏: 329.63, 秋: 220.0, 冬: 246.94 }; // D4 / E4 / A3 / B3
const PENTATONIC = [0, 2, 4, 7, 9, 12, 14, 16];

let ctx = null;
let master = null;
let timer = null;
let step = 0;

function ensureCtx() {
  if (!ctx) {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    master = ctx.createGain();
    master.gain.value = 0.0;
    master.connect(ctx.destination);
  }
  return ctx;
}

function pluck(freq, when, gain = 0.16, dur = 2.4) {
  const osc = ctx.createOscillator();
  const osc2 = ctx.createOscillator();
  const env = ctx.createGain();
  osc.type = 'sine';
  osc2.type = 'triangle';
  osc.frequency.value = freq;
  osc2.frequency.value = freq * 2.004;
  const g2 = ctx.createGain();
  g2.gain.value = 0.16;
  env.gain.setValueAtTime(0.0001, when);
  env.gain.exponentialRampToValueAtTime(gain, when + 0.04);
  env.gain.exponentialRampToValueAtTime(0.0001, when + dur);
  osc.connect(env);
  osc2.connect(g2).connect(env);
  env.connect(master);
  osc.start(when); osc2.start(when);
  osc.stop(when + dur + 0.1); osc2.stop(when + dur + 0.1);
}

export const soundscape = {
  playing: false,
  season: '秋',

  start(season = '秋', onTick) {
    ensureCtx();
    if (ctx.state === 'suspended') ctx.resume();
    this.season = season;
    this.playing = true;
    master.gain.cancelScheduledValues(ctx.currentTime);
    master.gain.setTargetAtTime(0.9, ctx.currentTime, 0.6);
    step = 0;
    const root = SEASON_ROOT[season] || 293.66;
    const play = () => {
      const degree = PENTATONIC[(step * 3 + (step % 2 ? 2 : 0)) % PENTATONIC.length];
      const freq = root * Math.pow(2, degree / 12);
      pluck(freq, ctx.currentTime + 0.02, 0.14 + Math.random() * 0.05);
      if (Math.random() > 0.62) {
        pluck(root / 2, ctx.currentTime + 0.02, 0.07, 3.2);
      }
      step += 1;
      onTick && onTick();
    };
    play();
    timer = setInterval(play, 560);
  },

  stop() {
    if (!ctx) return;
    this.playing = false;
    clearInterval(timer);
    timer = null;
    master.gain.setTargetAtTime(0.0, ctx.currentTime, 0.25);
  },

  toggle(season, onTick) {
    if (this.playing) { this.stop(); return false; }
    this.start(season, onTick);
    return true;
  },
};
