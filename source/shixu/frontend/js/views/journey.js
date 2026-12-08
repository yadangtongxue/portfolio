/* 出版游戏化：答题闯关 → 积分 → 印章墙 → 等级称号 */
import { api, uid } from '../api.js';
import { esc, setAccent, toast } from '../ui.js';

const KEYS = ['A', 'B', 'C', 'D'];
const state = { questions: [], index: 0, answers: [], phase: 'idle' };

export async function renderJourney(el, params) {
  setAccent('#B03A2E');
  // ?demo=1 使用预置的演示账号，便于展示完整收集进度
  const me = params.get('demo') ? 'demo' : uid();
  const [profile, today] = await Promise.all([api.profile(me), api.today()]);

  el.innerHTML = `
  <div class="wrap">
    <section class="section">
      <div class="section__head">
        <div>
          <span class="chapter">藏印</span>
          <h2 class="section__title">闯关藏印 · 把图鉴读完</h2>
          <p class="section__sub">每答对一题，即获得该节气的一枚印记；二十四印集齐，方称「时序掌印人」</p>
        </div>
        <div class="rule"></div>
        <span class="pill"><span class="dot" style="background:${today.current.colorHex}"></span>今日 ${esc(today.current.name)}</span>
      </div>

      <div class="profile-strip">
        <div class="profile-card">
          <div class="profile-card__rank">${esc(profile.level.title)}</div>
          <div class="profile-card__sub">第 ${profile.level.threshold} 积分达成${profile.level.nextTitle ? ` · 距「${esc(profile.level.nextTitle)}」还差 ${profile.level.nextThreshold - profile.points} 分` : ' · 已达最高等级'}</div>
          <div class="bar" style="margin-top:16px"><i style="width:${profile.level.progress}%"></i></div>
          <div class="profile-card__row"><span>累计积分</span><span>${profile.points}</span></div>
        </div>
        <div class="profile-card">
          <div class="big-num">${profile.medals.earned}<small>/ 24 印</small></div>
          <div class="profile-card__sub">印章收集进度</div>
          <div class="bar" style="margin-top:16px"><i style="width:${(profile.medals.earned / 24) * 100}%"></i></div>
          <div class="profile-card__row"><span>未收集</span><span>${24 - profile.medals.earned} 枚</span></div>
        </div>
        <div class="profile-card">
          <div class="big-num">${profile.streak}<small>天连签</small></div>
          <div class="profile-card__sub">${profile.lastCheckin ? `上次打卡 ${profile.lastCheckin}` : '还没有打卡记录'}</div>
          <button class="btn btn--sm btn--ghost" id="checkin" style="margin-top:16px;width:100%">每日打卡 +5 分</button>
          <div class="profile-card__row"><span>笔记</span><span>${profile.noteCount} 条</span></div>
        </div>
      </div>
    </section>

    <section class="section section--tight">
      <div class="section__head">
        <div><h3 class="section__title" style="font-size:22px">印章墙</h3>
          <p class="section__sub">集齐 24 枚印章，即为一次完整的阅读闭环</p></div>
        <div class="rule"></div>
        <button class="btn" id="quiz-start">开始闯关 · 5 题</button>
      </div>
      <div class="seal-wall" id="seal-wall"></div>
    </section>

    <section class="section" id="quiz-section"></section>
  </div>`;

  paintWall(el, profile.medals.wall);

  const quizBox = el.querySelector('#quiz-section');
  quizBox.innerHTML = idleHTML();
  el.querySelector('#quiz-start').addEventListener('click', () => startQuiz(quizBox, el, params, me));

  el.querySelector('#checkin').addEventListener('click', async () => {
    const res = await api.checkin(me);
    toast(res.message);
    renderJourney(el, params);
  });

  if (params.get('quiz') === '1') {
    quizBox.scrollIntoView({ block: 'center' });
    startQuiz(quizBox, el, params, me);
  }
}

function idleHTML() {
  const rows = [
    ['物候辨识', '「立春」三候之一'],
    ['诗词归属', '「露从今夜白」'],
    ['时序判断', '「清明」之后是'],
    ['习俗辨识', '「咬春」属哪节'],
    ['色彩辨识', '「芽色」属哪节'],
  ];
  return `<div class="quiz-idle">
    <div>
      <span class="chapter">闯关</span>
      <h3>五题一轮，答对即得印</h3>
      <p>题库由结构化知识条目自动派生，共 120 道；难度随题面类型变化，
         答对一题得 12 分，全对额外加 30 分，并点亮对应节气的一枚印章。</p>
    </div>
    <div class="quiz-idle__types">
      ${rows.map(([k, v]) => `<span>${k}<em>${v}</em></span>`).join('')}
    </div>
  </div>`;
}

function paintWall(el, wall) {
  el.querySelector('#seal-wall').innerHTML = wall.map((s, i) => `
    <a class="seal${s.earned ? ' is-earned' : ''}" href="#/term/${s.termId}"
       title="${esc(s.name)}${s.earned ? ' · 已收集' : ' · 未收集'}">
      <span class="seal__idx">${String(i + 1).padStart(2, '0')}</span>
      <span class="seal__inner">${esc(s.name)}</span>
    </a>`).join('');
}

async function startQuiz(box, el, params, me) {
  const data = await api.quizStart(5);
  state.questions = data.questions;
  state.index = 0;
  state.answers = [];
  state.phase = 'playing';
  renderQuestion(box, el, params, me);
  box.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function renderQuestion(box, el, params, me) {
  const q = state.questions[state.index];
  box.innerHTML = `
    <div class="quiz-shell">
      <div class="q-head">
        <span>第 ${state.index + 1} / ${state.questions.length} 题 · ${kindLabel(q.kind)}</span>
        <span>答对 +12 分 · 全对再 +30 分</span>
      </div>
      <div class="bar" style="margin-bottom:26px"><i style="width:${(state.index / state.questions.length) * 100}%"></i></div>
      <div class="q-stem">${esc(q.question)}</div>
      <div class="q-opts">
        ${q.options.map((o, i) => `<button class="q-opt" data-i="${i}">
          <span class="q-opt__key">${KEYS[i]}</span>${esc(o)}</button>`).join('')}
      </div>
    </div>`;

  box.querySelectorAll('.q-opt').forEach((btn) => {
    btn.addEventListener('click', () => {
      box.querySelectorAll('.q-opt').forEach((b) => b.classList.remove('is-picked'));
      btn.classList.add('is-picked');
      state.answers.push({ id: q.id, choice: Number(btn.dataset.i) });
      setTimeout(() => {
        if (state.index + 1 < state.questions.length) {
          state.index += 1;
          renderQuestion(box, el, params, me);
        } else {
          finishQuiz(box, el, params, me);
        }
      }, 220);
    });
  });
}

async function finishQuiz(box, el, params, me) {
  let res;
  try {
    res = await api.quizSubmit(me, state.answers);
  } catch (err) {
    box.innerHTML = `<p style="color:var(--seal);padding:20px 0">提交失败：${esc(err.message)}</p>`;
    return;
  }
  state.phase = 'done';
  box.innerHTML = `
    <div class="quiz-shell">
      <div class="q-result">
        <span class="chapter">本轮结算</span>
        <div class="q-result__score">${res.correct}<small> / ${res.total}</small></div>
        <p class="q-result__line">
          获得 <b>${res.pointsEarned}</b> 积分 · 累计 ${res.totalPoints} 分 ·
          当前称号「${esc(res.level.title)}」
        </p>
        <p class="q-result__line" style="color:var(--ink-3);font-size:13px">
          ${res.newMedals.length ? `新收集印章 ${res.newMedals.length} 枚，共 ${res.medalCount} 枚` : '本轮没有新增印章，再试一次'}
        </p>
        <div style="display:flex;gap:10px;justify-content:center;margin:22px 0 4px">
          <button class="btn" id="again">再来一轮</button>
          <a class="btn btn--ghost" href="#/atlas">去图鉴复习</a>
        </div>
      </div>
      <div class="q-detail">
        ${res.details.map((d) => `<div>
          <i style="color:${d.correct ? '#4a7a4a' : '#b03a2e'}">${d.correct ? '✓' : '✕'}</i>
          <span>${esc(d.explain)}</span></div>`).join('')}
      </div>
    </div>`;

  box.querySelector('#again').addEventListener('click', () => startQuiz(box, el, params, me));

  // 刷新印章墙与等级
  const profile = await api.profile(me);
  paintWall(el, profile.medals.wall);
  const rank = el.querySelector('.profile-card__rank');
  const bigs = el.querySelectorAll('.profile-card .big-num');
  if (rank) rank.textContent = profile.level.title;
  if (bigs[0]) bigs[0].innerHTML = `${profile.medals.earned}<small>/ 24 印</small>`;
}

function kindLabel(kind) {
  return { phenology: '物候辨识', poem: '诗词归属', order: '时序判断', custom: '习俗辨识', color: '色彩辨识' }[kind] || '知识问答';
}
