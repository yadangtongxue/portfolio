/* 节气详情：五种模态同屏呈现 —— 文、诗、候、数、声，并可留下阅读笔记 */
import { api, uid } from '../api.js';
import { esc, setAccent, toast, deepen } from '../ui.js';
import { soundscape } from '../audio.js';

let barsTimer = null;

export async function renderDetail(el, id) {
  const [term, terms, notes] = await Promise.all([api.term(id), api.terms(), api.notes(uid())]);
  setAccent(term.colorHex);
  soundscape.stop();

  const tempPct = Math.min(100, (term.climate.temp / 36) * 100);
  const precipPct = Math.min(100, (term.climate.precip / 200) * 100);

  el.innerHTML = `
  <div class="wrap">
    <section class="detail-head fade-in">
      <div>
        <h1 style="color:${deepen(term.colorHex)}">${esc(term.name)}</h1>
        <div class="detail-head__pinyin">${esc(term.pinyin)} · Solar Term ${String(term.id).padStart(2, '0')} / 24</div>
        <div class="detail-head__meta">
          <div>物候时段<b>${esc(term.dateRange)}</b></div>
          <div>太阳黄经<b>${term.longitude}°</b></div>
          <div>所属季节<b>${esc(term.season)}</b></div>
          <div>主题色<b>${esc(term.colorName)} ${term.colorHex}</b></div>
        </div>
      </div>
      <div class="detail-head__quote">「${esc(term.poem)}」<br>
        <span style="font-size:12px;font-family:var(--font-sans);color:var(--ink-3);letter-spacing:.1em">
        ${esc(term.poemDynasty)} · ${esc(term.poemAuthor)}《${esc(term.poemTitle)}》</span>
      </div>
    </section>

    <section class="detail-body">
      <div>
        <div class="prose-block">
          <h3><span>释文</span>节气总述</h3>
          <p>${esc(term.summary)}</p>
        </div>
        <div class="prose-block">
          <h3><span>习俗</span>人事与仪式</h3>
          <p>${esc(term.custom)}</p>
        </div>
        <div class="prose-block">
          <h3><span>农事</span>稼穑之时</h3>
          <p>${esc(term.farming)}</p>
        </div>
        <div class="prose-block">
          <h3><span>养生</span>顺时而居</h3>
          <p>${esc(term.wellness)}</p>
        </div>
        <div class="prose-block">
          <h3><span>诗</span>古人如何写下这一刻</h3>
          <blockquote class="poem">
            ${esc(term.poem)}。
            <cite>${esc(term.poemDynasty)} · ${esc(term.poemAuthor)}《${esc(term.poemTitle)}》</cite>
          </blockquote>
        </div>

        <div class="prose-block">
          <h3><span>记</span>我的阅读笔记</h3>
          <div class="note-box">
            <textarea id="note-input" placeholder="写下你与「${esc(term.name)}」有关的记忆、疑问或联想……"></textarea>
            <div style="display:flex;justify-content:flex-end;gap:8px">
              <button class="btn btn--sm" id="note-save">存入我的签册</button>
            </div>
          </div>
          <div class="note-list" id="note-list">
            ${notes.items.filter((n) => n.termId === term.id).map((n) => `
              <div class="note-item">${esc(n.content)}<small>${esc(n.createdAt)} · 积分 +3</small></div>`).join('')
              || '<p style="font-size:13px;color:var(--ink-3);margin-top:12px">还没有笔记。写下第一句，会获得 3 点积分。</p>'}
          </div>
        </div>

        <div class="prose-block">
          <h3><span>联</span>同季延伸 · ${esc(term.season)}季其余五节</h3>
          <div class="sib-row">
            ${term.neighbors.sameSeason.map((s2) => `
              <a class="sib" href="#/term/${s2.id}">
                <b style="color:${deepen(s2.colorHex, .3)}">${esc(s2.name)}</b>
                <span>${esc(terms.find((x) => x.id === s2.id).keywords[0])}</span>
              </a>`).join('')}
          </div>
        </div>
      </div>

      <aside>
        <div class="aside-card">
          <h4>三候 · 节气内部的时间颗粒</h4>
          <div class="timeline">
            ${term.phenology.map((p) => `
              <div class="timeline__item">
                <div class="timeline__phase">${esc(p.phase)}</div>
                <div class="timeline__name">${esc(p.name)}</div>
                <div class="timeline__desc">${esc(p.desc)}</div>
              </div>`).join('')}
          </div>
        </div>

        <div class="aside-card">
          <h4>数据模态 · 气候均值</h4>
          <div style="display:flex;gap:22px">
            <div style="flex:1">
              <div class="big-num">${term.climate.temp}<small>℃</small></div>
              <div class="bar"><i style="width:${tempPct}%"></i></div>
            </div>
            <div style="flex:1">
              <div class="big-num">${term.climate.precip}<small>mm</small></div>
              <div class="bar"><i style="width:${precipPct}%"></i></div>
            </div>
          </div>
          <p style="font-size:11.5px;color:var(--ink-3);margin-top:12px;line-height:1.7">
            华东地区多年平均，示意数据，用于演示数据模态与文本模态的互证。</p>
        </div>

        <div class="aside-card">
          <h4>声音模态 · 五声音阶音景</h4>
          <div class="player">
            <button class="player__btn" id="play" aria-label="播放音景">▶</button>
            <div class="player__bars" id="bars">
              ${Array.from({ length: 14 }, () => '<i></i>').join('')}
            </div>
          </div>
          <p class="player__hint" style="margin-top:12px">
            以${esc(term.season)}季调式实时合成，<span id="play-state">未播放</span></p>
        </div>

        <div class="aside-card">
          <h4>模态清单 · 一条内容，五种出口</h4>
          <div class="mods">
            ${term.modalities.map((m) => `<span class="mod-tag"><b>${m.name}</b>${esc(m.desc)}</span>`).join('')}
          </div>
        </div>

        <div class="aside-card">
          <h4>四时坐标 · 点选跳转</h4>
          ${['春', '夏', '秋', '冬'].map((sn) => `
            <div class="coord">
              <span class="coord__season">${sn}</span>
              <div class="coord__terms">
                ${terms.filter((x) => x.season === sn).map((x) =>
                  `<a href="#/term/${x.id}" class="${x.id === term.id ? 'is-cur' : ''}">${esc(x.name)}</a>`).join('')}
              </div>
            </div>`).join('')}
        </div>
      </aside>
    </section>

    <nav class="nav-adj">
      <a href="#/term/${term.neighbors.prev.id}"><span>上一个节气</span><b>${esc(term.neighbors.prev.name)}</b></a>
      <a href="#/term/${term.neighbors.next.id}"><span>下一个节气</span><b>${esc(term.neighbors.next.name)}</b></a>
    </nav>
  </div>`;

  // 音景播放
  const bars = [...el.querySelectorAll('#bars i')];
  const btn = el.querySelector('#play');
  const state = el.querySelector('#play-state');
  btn.addEventListener('click', () => {
    const playing = soundscape.toggle(term.season, () => {
      bars.forEach((b) => {
        b.style.height = `${18 + Math.random() * 82}%`;
        b.style.opacity = String(0.35 + Math.random() * 0.5);
      });
    });
    btn.textContent = playing ? '❚❚' : '▶';
    state.textContent = playing ? '正在播放' : '已暂停';
    if (!playing) {
      clearTimeout(barsTimer);
      bars.forEach((b) => { b.style.height = '20%'; b.style.opacity = '.35'; });
    }
  });

  // 笔记保存
  el.querySelector('#note-save').addEventListener('click', async () => {
    const input = el.querySelector('#note-input');
    const content = input.value.trim();
    if (!content) { toast('先写点什么吧'); return; }
    await api.addNote(uid(), term.id, content);
    toast('已存入签册，积分 +3');
    const list = el.querySelector('#note-list');
    const div = document.createElement('div');
    div.className = 'note-item';
    div.innerHTML = `${esc(content)}<small>刚刚 · 积分 +3</small>`;
    if (list.querySelector('p')) list.innerHTML = '';
    list.prepend(div);
    input.value = '';
  });
}
