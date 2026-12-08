/* 静态演示层：拦截 /api 请求，用本地数据与轻量逻辑代替后端。
   目的：GitHub Pages 这类纯静态托管上也能完整浏览（不能跑 Python 后端）。
   真实逻辑仍在 source/shixu/backend 里。 */
(function () {
  var D = window.__SHIXU__;
  if (!D) { console.warn('mock-data.js 未加载'); return; }

  var K = {
    points: 'shixu_points',
    notes: 'shixu_notes',
    checkin: 'shixu_checkin',
    medals: 'shixu_medals'
  };
  function rd(k, dv) {
    try { var v = localStorage.getItem(k); return v === null ? dv : JSON.parse(v); }
    catch (e) { return dv; }
  }
  function wr(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }

  var db = {
    points: rd(K.points, 0),
    notes: rd(K.notes, []),
    checkin: rd(K.checkin, null),
    medals: rd(K.medals, [])
  };

  function res(body, status) {
    return Promise.resolve(new Response(JSON.stringify(body), {
      status: status || 200,
      headers: { 'Content-Type': 'application/json; charset=utf-8' }
    }));
  }

  var TERMS = D.terms;
  var DETAIL = D.detail;
  function byName(n) { return TERMS.filter(function (t) { return t.name === n; })[0]; }
  function detailOf(id) { return DETAIL[String(id)] || DETAIL['1']; }

  /* ---------- 问答：实体识别 + 意图槽位 ---------- */
  var INTENT = [
    ['custom', /习俗|民俗|怎么过|吃什么|讲究/],
    ['wellness', /养生|健康|饮食|起居|保养/],
    ['farming', /农事|耕种|耕作|农活|种植/],
    ['poem', /诗|词|名句|写的|作者/],
    ['phenology', /物候|三候|初候|二候|三候|候/],
    ['climate', /气候|温度|降水|气温|多少度/],
    ['neighbor', /之后|之后是|下一个|前后|接下来|顺序/],
    ['today', /今天|现在|当前|今日/]
  ];
  var FIELD = {
    custom: 'custom', wellness: 'wellness', farming: 'farming',
    poem: 'poem', phenology: 'phenology', climate: 'climate', neighbor: 'neighbors'
  };

  function localQA(question) {
    var q = String(question || '').trim();
    var hit = null;
    for (var i = 0; i < TERMS.length; i++) {
      if (q.indexOf(TERMS[i].name) >= 0) { hit = TERMS[i]; break; }
    }
    var intent = 'search';
    for (var j = 0; j < INTENT.length; j++) {
      if (INTENT[j][1].test(q)) { intent = INTENT[j][0]; break; }
    }
    if (!hit && intent === 'today') hit = byName(D.today.current.name);
    if (!hit) {
      var guess = TERMS.filter(function (t) {
        return t.keywords && t.keywords.some(function (k) { return q.indexOf(k) >= 0; });
      })[0];
      hit = guess || null;
    }
    if (!hit) {
      return {
        intent: 'empty', term: null,
        answer: '没有在 24 个节气实体里识别到明确的节气名。可以试试「立春有什么习俗」「大暑怎么养生」「霜降的物候」。',
        cards: [], related: []
      };
    }
    var t = detailOf(hit.id);
    var answer = '';
    var cards = [];
    if (intent === 'custom') answer = t.name + '的习俗：' + t.custom;
    else if (intent === 'wellness') answer = t.name + '时节的养生要点：' + t.wellness;
    else if (intent === 'farming') answer = t.name + '前后的农事：' + t.farming;
    else if (intent === 'poem') answer = '写' + t.name + '的这一句是「' + t.poem + '」——' + t.poemDynasty + '·' + t.poemAuthor + '《' + t.poemTitle + '》。';
    else if (intent === 'phenology') {
      var ph = (t.phenology || []).map(function (p) { return p.phase + '「' + p.name + '」：' + p.desc; }).join('');
      answer = t.name + '的三候——' + ph;
    } else if (intent === 'climate') {
      answer = t.name + '所在时段的多年平均：气温 ' + t.climate.temp + ' ℃，降水 ' + t.climate.precip + ' mm（华东地区示意数据）。';
    } else if (intent === 'neighbor') {
      answer = t.name + '之后是「' + t.neighbors.next.name + '」，之前是「' + t.neighbors.prev.name + '」。';
      cards = (t.neighbors.sameSeason || []).slice(0, 2).map(function (s) {
        var d = detailOf(s.id);
        return { termId: s.id, accent: s.colorHex, type: '同季', title: s.name, text: d.summary };
      });
    } else {
      answer = t.name + '：' + t.summary;
    }
    if (!cards.length) {
      cards = [
        { termId: t.id, accent: t.colorHex, type: '物候', title: (t.phenology[0] || {}).name || '三候', text: (t.phenology[0] || {}).desc || '' },
        { termId: t.id, accent: t.colorHex, type: '诗文', title: '《' + t.poemTitle + '》', text: t.poem }
      ];
    }
    return {
      intent: intent, term: { id: t.id, name: t.name }, answer: answer, cards: cards,
      related: (t.neighbors.sameSeason || []).slice(0, 3).map(function (s) { return { id: s.id, name: s.name }; })
    };
  }

  /* ---------- 检索 ---------- */
  function localSearch(keyword) {
    var kw = String(keyword || '').trim();
    if (!kw) return { keyword: '', total: 0, groups: [] };
    var g1 = [], g2 = [];
    TERMS.forEach(function (t) {
      var d = detailOf(t.id);
      var blob = [d.summary, d.custom, d.farming, d.wellness, d.poem].join('');
      if (blob.indexOf(kw) >= 0 || t.name.indexOf(kw) >= 0) {
        g1.push({ termId: t.id, title: t.name, snippet: d.summary, color: t.colorHex });
      }
      (d.phenology || []).forEach(function (p) {
        if ((p.name + p.desc).indexOf(kw) >= 0) {
          g2.push({ termId: t.id, title: t.name + ' · ' + p.phase + '「' + p.name + '」', snippet: p.desc, color: t.colorHex });
        }
      });
    });
    var groups = [];
    if (g1.length) groups.push({ label: '节气释文', items: g1.slice(0, 8) });
    if (g2.length) groups.push({ label: '七十二候', items: g2.slice(0, 8) });
    return { keyword: kw, total: g1.length + g2.length, groups: groups };
  }

  /* ---------- 闯关 ---------- */
  var QUIZ_ANS = {};
  function makeQuiz(size) {
    size = size || 5;
    var pool = TERMS.slice();
    for (var i = pool.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var tmp = pool[i]; pool[i] = pool[j]; pool[j] = tmp;
    }
    var picked = pool.slice(0, size);
    var qs = picked.map(function (t, idx) {
      var d = detailOf(t.id);
      var others = TERMS.filter(function (x) { return x.id !== t.id; });
      var opts = [t.name];
      while (opts.length < 4) {
        var r = others[Math.floor(Math.random() * others.length)];
        if (opts.indexOf(r.name) < 0) opts.push(r.name);
      }
      for (var k = opts.length - 1; k > 0; k--) {
        var m = Math.floor(Math.random() * (k + 1));
        var tt = opts[k]; opts[k] = opts[m]; opts[m] = tt;
      }
      var id = 'q' + idx;
      QUIZ_ANS[id] = { answer: opts.indexOf(t.name), name: t.name, tip: d.summary };
      var ph = (d.phenology && d.phenology[0]) ? d.phenology[0].name : d.poem;
      return {
        id: id, kind: idx % 2 ? 'poem' : 'phenology',
        question: idx % 2 ? ('「' + d.poem + '」写的是哪一个节气？') : ('「' + ph + '」是哪一候的物候？'),
        options: opts
      };
    });
    return { questions: qs };
  }
  function gradeQuiz(answers) {
    var correct = 0, details = [];
    (answers || []).forEach(function (a) {
      var rec = QUIZ_ANS[a.id];
      if (!rec) return;
      var ok = rec.answer === a.choice;
      if (ok) correct++;
      details.push({ correct: ok, explain: (ok ? '正确。' : '正确答案是「' + rec.name + '」。') + rec.tip });
    });
    var total = (answers || []).length || 1;
    var pts = correct * 12 + (correct === total ? 30 : 0);
    db.points += pts;
    wr(K.points, db.points);
    var newMedals = [];
    (answers || []).forEach(function (a, i) {
      var rec = QUIZ_ANS[a.id];
      if (!rec) return;
      if (rec.answer === a.choice) {
        var t = byName(rec.name);
        if (t && db.medals.indexOf(t.id) < 0) { db.medals.push(t.id); newMedals.push(t.name); }
      }
    });
    wr(K.medals, db.medals);
    return {
      correct: correct, total: total, pointsEarned: pts, totalPoints: db.points,
      level: levelOf(db.points), newMedals: newMedals, medalCount: db.medals.length, details: details
    };
  }

  /* ---------- 个人 ---------- */
  function levelOf(p) {
    var L = [
      { title: '初识节气', threshold: 0 }, { title: '观候之人', threshold: 60 },
      { title: '知时者', threshold: 150 }, { title: '顺四时者', threshold: 300 },
      { title: '时序守藏人', threshold: 600 }
    ];
    var cur = L[0], next = L[1];
    for (var i = 0; i < L.length; i++) {
      if (p >= L[i].threshold) { cur = L[i]; next = L[i + 1] || null; }
    }
    return {
      title: cur.title, threshold: cur.threshold, points: p,
      nextTitle: next ? next.title : '已至化境',
      nextThreshold: next ? next.threshold : cur.threshold,
      progress: next ? Math.min(100, Math.round((p - cur.threshold) / (next.threshold - cur.threshold) * 100)) : 100
    };
  }
  function profile() {
    return {
      uid: 'guest-local', nickname: '访客', points: db.points,
      streak: 0, lastCheckin: db.checkin, level: levelOf(db.points),
      medals: {
        earned: db.medals.length, total: 24,
        wall: TERMS.map(function (t) {
          return {
            termId: t.id, name: t.name, colorHex: t.colorHex,
            earned: db.medals.indexOf(t.id) >= 0, earnedAt: null
          };
        })
      }
    };
  }

  /* ---------- 拦截 fetch ---------- */
  var nativeFetch = window.fetch ? window.fetch.bind(window) : null;
  window.fetch = function (input, init) {
    var url = typeof input === 'string' ? input : (input && input.url) || '';
    var path = url.replace(/^https?:\/\/[^/]+/, '');
    if (path.indexOf('/api') !== 0) return nativeFetch ? nativeFetch(input, init) : Promise.reject(new Error('offline'));

    var body = {};
    try { if (init && init.body) body = JSON.parse(init.body); } catch (e) {}
    var method = ((init && init.method) || 'GET').toUpperCase();
    var rest = path.slice(4);
    var qIndex = rest.indexOf('?');
    var qs = new URLSearchParams(qIndex >= 0 ? rest.slice(qIndex + 1) : '');
    var p = qIndex >= 0 ? rest.slice(0, qIndex) : rest;

    if (p === '/meta') return res(D.meta);
    if (p === '/terms/today') return res(D.today);
    if (p === '/terms') return res({ total: TERMS.length, items: TERMS });
    if (/^\/terms\/\d+$/.test(p)) return res(detailOf(p.split('/')[2]));
    if (p === '/graph') return res(D.graph);
    if (p === '/stats/overview') {
      var s = JSON.parse(JSON.stringify(D.stats));
      s.counts.notes = db.notes.length;
      return res(s);
    }
    if (p === '/search') return res(localSearch(qs.get('q') || ''));
    if (p === '/recommend') return res(D.recommend);
    if (/^\/users\/[^/]+\/profile$/.test(p)) return res(profile());
    if (/^\/users\/[^/]+\/notes$/.test(p)) {
      if (method === 'POST') {
        var t2 = detailOf(body.termId);
        db.notes.push({
          termId: body.termId, termName: t2.name, content: body.content,
          color: t2.colorHex, createdAt: new Date().toISOString().slice(0, 16).replace('T', ' ')
        });
        db.points += 3; wr(K.points, db.points); wr(K.notes, db.notes);
        return res({ ok: true, points: db.points });
      }
      return res({ items: db.notes.slice().reverse() });
    }
    if (p === '/qa') return res(localQA(body.question));
    if (p === '/quiz/start') return res(makeQuiz(parseInt(qs.get('size') || '5', 10)));
    if (p === '/quiz/submit') return res(gradeQuiz(body.answers));
    if (p === '/users/checkin') {
      var today = new Date().toISOString().slice(0, 10);
      if (db.checkin === today) return res({ message: '今天已经签到过了，明天再来' });
      db.checkin = today; db.points += 10; wr(K.checkin, db.checkin); wr(K.points, db.points);
      return res({ message: '签到成功，积分 +10' });
    }
    return res({ ok: true });
  };

  /* 提示条：说明这是静态演示（?clean=1 时不显示，供截图使用） */
  window.addEventListener('DOMContentLoaded', function () {
    if (location.search.indexOf('clean') !== -1) return;
    var bar = document.createElement('div');
    bar.textContent = '静态演示版 · 数据已内置，交互均在前端完成';
    bar.style.cssText = 'position:fixed;left:50%;transform:translateX(-50%);bottom:14px;z-index:99;'
      + 'font:12px/1.6 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#6b6f76;'
      + 'background:rgba(255,255,255,.92);border:1px solid #e6e3de;border-radius:20px;padding:5px 14px;'
      + 'backdrop-filter:blur(6px);box-shadow:0 2px 10px rgba(0,0,0,.04)';
    document.body.appendChild(bar);
  });
})();
