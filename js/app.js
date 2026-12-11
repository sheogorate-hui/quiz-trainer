/* Бланк: тренажёр для квизов. Без сборки и зависимостей: данные лежат в data/questions.js. */
(() => {
  'use strict';

  const DB = window.QUIZ_DB || { meta: {}, questions: [] };
  const QS = DB.questions;
  const byId = new Map(QS.map(q => [q.id, q]));
  const view = document.getElementById('view');
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  // ---------- хранение прогресса (только в браузере пользователя) ----------
  const LS_KEY = 'blank.v1';
  const defaults = () => ({ seen: {}, games: [], prefs: { time: 60, options: false, cats: [], kind: 'all' } });
  let store = defaults();
  try {
    const raw = JSON.parse(localStorage.getItem(LS_KEY) || 'null');
    if (raw && typeof raw === 'object') {            // берём только то, что похоже на наши данные
      const ok = v => v && typeof v === 'object' && !Array.isArray(v);
      if (ok(raw.seen)) Object.entries(raw.seen).forEach(([id, v]) => {
        if (ok(v) && Number.isFinite(v.r) && Number.isFinite(v.w)) store.seen[id] = { r: v.r, w: v.w, miss: !!v.miss, t: v.t || 0 };
      });
      if (Array.isArray(raw.games)) store.games = raw.games.filter(g => ok(g) && Number.isFinite(g.ok) && Number.isFinite(g.total)).slice(0, 30);
      if (ok(raw.prefs)) {
        const p = raw.prefs, d = store.prefs;
        if ([0, 30, 60].includes(p.time)) d.time = p.time;
        if (['all', 'text', 'pic'].includes(p.kind)) d.kind = p.kind;
        if (Array.isArray(p.cats)) d.cats = p.cats.filter(c => typeof c === 'string');
        d.options = !!p.options;
      }
    }
  } catch (e) { /* приватный режим: работаем без сохранения */ }
  const save = () => { try { localStorage.setItem(LS_KEY, JSON.stringify(store)); } catch (e) { /* нет места или запрет */ } };

  function record(q, right) {
    const s = store.seen[q.id] || (store.seen[q.id] = { r: 0, w: 0, miss: false });
    if (right) { s.r++; s.miss = false; } else { s.w++; s.miss = true; }
    s.t = Date.now();
    save(); badge();
  }
  // если пользователь засчитал или снял ответ вручную, переписываем последнюю запись
  function rerecord(q, right) {
    const s = store.seen[q.id]; if (!s) return;
    if (right) { s.w = Math.max(0, s.w - 1); s.r++; s.miss = false; } else { s.r = Math.max(0, s.r - 1); s.w++; s.miss = true; }
    save(); badge();
  }
  const missed = () => QS.filter(q => store.seen[q.id] && store.seen[q.id].miss);
  function badge() {
    const b = document.getElementById('missBadge'); const n = missed().length;
    b.hidden = n === 0; b.textContent = n;
  }

  // ---------- утилиты ----------
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const safeUrl = u => (/^https?:\/\//.test(u || '') ? u : '#');
  const plural = (n, a, b, c) => { const m = n % 100, k = n % 10; return m > 10 && m < 20 ? c : k === 1 ? a : k > 1 && k < 5 ? b : c; };
  const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

  const isLogic = q => q.set === 'chgk' || q.set === 'qv';   // ответ выводится из текста вопроса
  // взвешенная выборка: сначала то, что ещё не видели и в чём ошибались
  function pick(pool, n, exclude) {
    const ex = exclude || new Set();
    const scored = pool.filter(q => !ex.has(q.id)).map(q => {
      const s = store.seen[q.id];
      const w = !s ? 3 : s.miss ? 4 : 1 / (1 + s.r);
      return [Math.pow(Math.random(), 1 / w), q];
    }).sort((a, b) => b[0] - a[0]);
    const out = [], topics = {}, rest = [];
    for (const [, q] of scored) {
      // разнообразие: не больше двух вопросов одной темы «Своей игры» или одного вида (флаги, портреты и т. п.)
      const t = q.topic || (q.set === 'si' || isLogic(q) ? q.id : q.set);
      if ((topics[t] || 0) >= 2) { rest.push(q); continue; }
      topics[t] = (topics[t] || 0) + 1; out.push(q);
      if (out.length === n) break;
    }
    while (out.length < n && rest.length) out.push(rest.shift());   // если разных тем не хватило, добираем любыми
    out.forEach(q => ex.add(q.id));
    return shuffle(out);
  }

  // ---------- проверка ответа ----------
  const clean = s => String(s || '').normalize('NFC').toLowerCase().replace(/[̀́]/g, '').replace(/ё/g, 'е')
    .replace(/[^a-zа-я0-9]+/gi, ' ').replace(/\s+/g, ' ').trim();
  const BRACKETS = /\([^)]*\)|\[[^\]]*\]/g;
  const norm = s => clean(String(s || '').replace(BRACKETS, ' '));
  function lev(a, b) {
    if (Math.abs(a.length - b.length) > 2) return 3;
    let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
    for (let i = 1; i <= a.length; i++) {
      const cur = [i];
      for (let j = 1; j <= b.length; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = cur;
    }
    return prev[b.length];
  }
  // одно и то же слово в разных падежах: «акула» и «акулы», «футбол» и «футболом»
  function sameWord(a, b) {
    if (a === b) return true;
    const m = Math.min(a.length, b.length);
    if (m <= 4 || /\d/.test(a + b)) return false;
    let p = 0; while (p < m && a[p] === b[p]) p++;
    return p >= Math.max(4, Math.ceil(m * 0.75)) && a.length - p <= 3 && b.length - p <= 3;   // расходятся только окончания
  }
  // «В. Гауф», «Маяковский В.В.»: инициалы для зачёта не нужны
  const noInitials = s => { let p; do { p = s; s = s.replace(/(^|[\s.])[А-ЯЁ]\.(?=\s|[А-ЯЁ]|$)/g, '$1'); } while (s !== p); return s; };
  // все написания, которые засчитываются: сам ответ, зачёт из источника, варианты со скобками и без
  function variants(q) {
    const out = new Set();
    const add = s => { const n = clean(s); if (n) out.add(n); };
    for (const given of [q.a, ...(q.accept || [])]) {
      for (const raw of new Set([String(given || ''), noInitials(String(given || ''))])) {
        const bare = raw.replace(BRACKETS, ' ');
        add(bare);                                    // без скобок: «[Боба] Дилана» -> «Дилана»
        add(raw.replace(/[()\[\]]/g, ''));            // со словами из скобок: «Боба Дилана», «гаруспик[ом]» -> «гаруспиком»
        // отдельно то, что в скобках: второй вариант ответа в «Своей игре» («Джомолунгма (Эверест)»)
        // и русское произношение латинского ответа в ЧГК («GoPro [гоу про]»)
        const latin = !/[а-яё]/i.test(bare);
        for (const m of raw.matchAll(/\(([^)]+)\)|\[([^\]]+)\]/g)) {
          const t = (m[1] || m[2]).trim();
          if (clean(t).length >= 3 && (latin || (q.set === 'si' && /^[А-ЯЁA-Z]/.test(t)))) add(t);
        }
      }
    }
    return [...out];
  }
  // ответы на вопросы с вариантами (страны, столицы, элементы, люди): чужой ответ не может быть «опечаткой» в своём
  const KNOWN = new Set();
  QS.forEach(q => { if (q.options) [q.a, ...q.options].forEach(o => KNOWN.add(clean(o))); });
  // слова, которые рядом с числом можно не писать: «в 1980 году» = «1980», «на 3-ей» = «3»
  const FILL = new Set('в на о году год года г ей ой ый ая ое й я е м х лет век века веке градусов градуса'.split(' '));
  const core = s => s.split(' ').filter(w => !FILL.has(w));
  function isRight(q, input) {
    const x = clean(input); if (!x) return false;
    const vars = variants(q);
    if (vars.includes(x)) return true;
    if (KNOWN.has(x)) return false;                              // «Австрия» вместо «Австралии» не опечатка
    return vars.some(v => {
      if (/\d/.test(v) || /\d/.test(x)) {                        // числа и даты только точно, но без обязательных «году», «лет»
        const a = core(v), b = core(x);
        return a.length === b.length && a.length > 0 && a.every((w, i) => (/\d/.test(w + b[i]) ? w === b[i] : sameWord(w, b[i])));
      }
      const L = Math.max(v.length, x.length);
      if (lev(v, x) <= (L <= 4 ? 0 : L <= 8 ? 1 : 2)) return true; // опечатки прощаем
      const a = v.split(' '), b = x.split(' ');
      return a.length === b.length && a.every((w, i) => sameWord(w, b[i]));
    });
  }

  // ---------- навигация ----------
  let cleanup = null;                       // снимает таймеры и обработчики текущего экрана
  const routes = { '': home, game: gameSetup, train: trainSetup, mistakes: mistakesView, stats: statsView, about: aboutView };
  function go() {
    if (cleanup) { cleanup(); cleanup = null; }
    const name = location.hash.replace(/^#\/?/, '').split('?')[0];
    $$('.nav a').forEach(a => a.dataset.nav === name ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
    (routes[name] || home)();
    window.scrollTo(0, 0);
  }
  const render = html => { view.innerHTML = html; };

  // ---------- экран вопроса ----------
  // item: { q, mode: 'open' | 'choice', time: секунды или 0, label, n, total, color }
  // onAnswer(result) зовётся сразу после ответа, done(result) после кнопки «Дальше»; result: { right, given, timeout }
  function ask(host, item, done, nextLabel, onAnswer) {
    const { q, mode, time } = item;
    const useOptions = mode === 'choice' && q.options && q.options.length > 1;
    const isFlag = q.set === 'flags';
    host.innerHTML = `
      <section class="slip slip--${item.color || 0}" aria-labelledby="qtext">
        <div class="slip__head"><span>${esc(item.label || q.cat)}</span><span class="slip__count">${item.total ? `${item.n} / ${item.total}` : `№ ${item.n}`}</span></div>
        ${time ? `<div class="timer" role="timer" aria-label="Осталось секунд"><div class="timer__bar"><div class="timer__fill"></div></div><span class="timer__num">${time}</span></div>` : ''}
        ${q.topic ? `<p class="topic">Тема: ${esc(q.topic)}</p>` : ''}
        <h2 class="qtext" id="qtext">${esc(q.q)}</h2>
        ${q.img ? `<figure class="qimg${isFlag ? ' qimg--flag' : ''}"><img src="${esc(q.img.src)}" alt="Картинка к вопросу" loading="eager"></figure>` : ''}
        <div class="js-input">${useOptions
          ? `<div class="options">${q.options.map((o, i) => `<button type="button" class="opt" data-o="${esc(o)}"><kbd>${i + 1}</kbd>${esc(o)}</button>`).join('')}</div>`
          : `<form class="answer" autocomplete="off"><label for="ans">Ваш ответ</label>
               <input id="ans" name="ans" type="text" autocapitalize="off" autocorrect="off" spellcheck="false" enterkeyhint="done" placeholder="пишите здесь">
               <div class="row"><button class="btn" type="submit">Сдать ответ</button><button class="btn btn--ghost js-skip" type="button">Не знаю</button></div>
             </form>`}</div>
        <div class="js-verdict" aria-live="polite"></div>
      </section>`;
    const slip = $('.slip', host), input = $('#ans', host);
    let finished = false, left = time, tick = null;

    const stop = () => { if (tick) { clearInterval(tick); tick = null; } document.removeEventListener('keydown', onKey); };
    function finish(given, timeout) {
      if (finished) return; finished = true; stop();
      if (q.self && !useOptions && given) return judge(given, timeout);   // развёрнутый ответ сверяет сам игрок
      let right = !timeout || given ? isRight(q, given) : false;
      if (useOptions) right = norm(given) === norm(q.a);
      settle(right, given, timeout);
    }
    // ответ в источнике дан целой фразой: показываем его и спрашиваем, совпало ли по смыслу
    function judge(given, timeout) {
      $('.js-input', host).hidden = true;
      const v = $('.js-verdict', host);
      v.innerHTML = `
        <div class="reveal">
          <div class="reveal__label">Вы написали</div><div class="reveal__yours">${esc(given)}</div>
          <div class="reveal__label">Правильный ответ</div>
          <p class="reveal__answer reveal__answer--long">${esc(q.a)}</p>
          <p class="reveal__text">Ответ развёрнутый, поэтому сверьте сами: совпало по смыслу?</p>
          <div class="row"><button class="btn js-yes" type="button">Взял</button><button class="btn btn--ghost js-no" type="button">Не взял</button></div>
        </div>`;
      $('.js-yes', v).addEventListener('click', () => settle(true, given, timeout));
      $('.js-no', v).addEventListener('click', () => settle(false, given, timeout));
      $('.js-yes', v).focus({ preventScroll: true });
      $('.reveal', v).scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
    function settle(right, given, timeout) {
      record(q, right);
      $$('.opt', host).forEach(b => { b.disabled = true; if (norm(b.dataset.o) === norm(q.a)) b.classList.add('is-right'); else if (b.dataset.o === given) b.classList.add('is-wrong'); });
      if (input) { $('.js-input', host).hidden = true; }
      const res = { right, given, timeout: !!timeout };
      if (onAnswer) onAnswer(res);
      showVerdict(res);
    }
    function showVerdict(res) {
      const src = q.src || {};
      const v = $('.js-verdict', host);
      const authors = (src.authors || []).join(', ');
      v.innerHTML = `
        <div class="stamp ${res.right ? 'stamp--ok' : 'stamp--bad'}">${res.right ? 'Верно' : res.timeout && !res.given ? 'Время' : 'Мимо'}</div>
        <div class="reveal">
          ${!useOptions && res.given ? `<div class="reveal__label">Вы написали</div><div class="reveal__yours${res.right ? '' : ' is-bad'}">${esc(res.given)}</div>` : ''}
          <div class="reveal__label">Правильный ответ</div>
          <p class="reveal__answer${q.a.length > 60 ? ' reveal__answer--long' : ''}">${esc(q.a)}</p>
          ${q.zachet ? `<div class="reveal__label">Зачёт</div><p class="reveal__text">${esc(q.zachet)}</p>` : ''}
          ${q.comment ? `<div class="reveal__label">Комментарий</div><p class="reveal__text">${esc(q.comment)}</p>` : ''}
          <p class="credit">
            ${src.name ? `Вопрос: ${authors ? esc(authors) + ', ' : ''}${src.pack ? '«' + esc(src.pack) + '», ' : ''}<a href="${esc(safeUrl(src.url))}" target="_blank" rel="noopener">${esc(src.name)}</a>, ${esc(src.license || '')}.` : ''}
            ${q.img ? ` Изображение: ${q.img.author ? esc(q.img.author) + ', ' : ''}<a href="${esc(safeUrl(q.img.page))}" target="_blank" rel="noopener">Wikimedia Commons</a>, ${esc(q.img.license || '')}.` : ''}
          </p>
          <div class="row">
            <button class="btn js-next" type="button">${esc(nextLabel || 'Дальше')}</button>
            ${useOptions ? '' : `<button class="btn btn--ghost js-flip" type="button">${res.right ? 'Не засчитывать' : 'Засчитать мой ответ'}</button>`}
          </div>
        </div>`;
      $('.js-next', v).focus({ preventScroll: true });
      $('.js-next', v).addEventListener('click', () => done(res));
      $('.js-next', v).addEventListener('keydown', e => { if (e.repeat) e.preventDefault(); });   // зажатый Enter не листает вопросы
      const flip = $('.js-flip', v);
      if (flip) flip.addEventListener('click', () => { res.right = !res.right; rerecord(q, res.right); showVerdict(res); });
      $('.reveal', v).scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
    function onKey(e) {
      if (finished || !useOptions || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;   // Cmd+1 переключает вкладку, а не отвечает
      const i = '1234'.indexOf(e.key);
      if (i >= 0 && q.options[i] !== undefined) { e.preventDefault(); finish(q.options[i]); }
    }

    if (useOptions) {
      $$('.opt', host).forEach(b => b.addEventListener('click', () => finish(b.dataset.o)));
      document.addEventListener('keydown', onKey);
    } else {
      $('form', host).addEventListener('submit', e => {
        e.preventDefault();
        if (input.value.trim()) return finish(input.value.trim());
        input.placeholder = 'напишите ответ или нажмите «Не знаю»'; input.focus();   // пустой бланк случайно не сдать
      });
      input.addEventListener('keydown', e => { if (e.key === 'Enter' && e.repeat) e.preventDefault(); });
      $('.js-skip', host).addEventListener('click', () => finish(''));
      input.focus({ preventScroll: true });
    }
    if (time) {
      const fill = $('.timer__fill', host), num = $('.timer__num', host), box = $('.timer', host);
      const end = Date.now() + time * 1000;
      tick = setInterval(() => {
        left = Math.max(0, (end - Date.now()) / 1000);
        fill.style.setProperty('--left', (left / time).toFixed(3));
        num.textContent = Math.ceil(left);
        box.classList.toggle('timer--hot', left <= 10);
        if (left <= 0) finish(input ? input.value.trim() : '', true);   // время вышло: бланки собирают
      }, 200);
    }
    slip.scrollIntoView({ block: item.scroll || 'start', behavior: 'auto' });
    return stop;
  }

  // ---------- серия вопросов (игра, тренировка, ошибки) ----------
  // rounds: [{ title, note, color, items: [item] }], endless: функция, дающая следующий item, или null
  function play(cfg) {
    const results = [];
    let ri = 0, qi = 0, stopAsk = null, n = 0;
    cleanup = () => { if (stopAsk) stopAsk(); };
    const total = cfg.rounds.reduce((s, r) => s + r.items.length, 0);

    function intro() {
      const r = cfg.rounds[ri];
      if (!r) return finishAll();
      if (!r.items.length && !cfg.endless) { ri++; return intro(); }   // у тренировки вопросы добираются по одному, пустой список там норма
      if (cfg.rounds.length === 1 && !r.note) return next();
      render(`<div class="narrow"><section class="slip slip--${r.color || 0}">
        <div class="slip__head"><span>Раунд ${ri + 1} из ${cfg.rounds.length}</span><span class="slip__count">${r.items.length} ${plural(r.items.length, 'вопрос', 'вопроса', 'вопросов')}</span></div>
        <h1 style="margin-top:14px">${esc(r.title)}</h1><p>${esc(r.note || '')}</p>
        <div class="row"><button class="btn js-go" type="button">Начать раунд</button></div></section></div>`);
      $('.js-go').focus(); $('.js-go').addEventListener('click', next);
    }
    function next() {
      const r = cfg.rounds[ri];
      let item = r && r.items[qi];
      if (!item && cfg.endless) { item = cfg.endless(); if (item) { r.items.push(item); } }
      if (!item) { ri++; qi = 0; return intro(); }
      n++;
      render('<div class="narrow"><div id="askHost"></div><p class="row" style="margin-top:16px;justify-content:space-between"><button class="btn btn--line js-quit" type="button">Закончить</button><span class="muted small" id="tally"></span></p></div>');
      const okN = results.filter(x => x.right).length;
      $('#tally').textContent = results.length ? `Верно ${okN} из ${results.length}` : '';
      $('.js-quit').addEventListener('click', finishAll);
      const shown = Object.assign({ n: cfg.endless ? n : qi + 1, total: cfg.endless ? 0 : r.items.length, label: r.title, color: r.color }, item);
      const lastOne = !cfg.endless && ri === cfg.rounds.length - 1 && qi === r.items.length - 1;
      stopAsk = ask($('#askHost'), shown, () => { qi++; next(); }, lastOne ? 'К итогам' : 'Дальше',
        res => { res.q = item.q; res.round = ri; results.push(res); });   // тот же объект: ручной зачёт меняет и итог
    }
    function finishAll() {
      if (stopAsk) stopAsk();
      cleanup = null;
      cfg.onDone(results, total);
    }
    intro();
  }

  function summary(title, results, rounds, extra) {
    const ok = results.filter(r => r.right).length;
    const wrong = results.filter(r => !r.right);
    const rows = rounds && rounds.length > 1 ? rounds.map((r, i) => {
      const rs = results.filter(x => x.round === i);
      return `<tr><td>${i + 1}. ${esc(r.title)}</td><td class="num">${rs.filter(x => x.right).length} из ${rs.length}</td></tr>`;
    }).join('') : '';
    render(`<div class="narrow">
      <p class="muted small" style="text-transform:uppercase;letter-spacing:.05em;font-weight:600">${esc(title)}</p>
      <div class="score">${ok}<small> из ${results.length}</small></div>
      ${results.length ? '' : '<p class="muted">Вы не ответили ни на один вопрос.</p>'}
      ${rows ? `<table class="sheet"><thead><tr><th>Раунд</th><th class="num">Взято</th></tr></thead><tbody>${rows}</tbody></table>` : ''}
      <div class="row" style="margin:18px 0 26px">${extra || ''}<a class="btn btn--line" href="#/">На главную</a></div>
      ${wrong.length ? `<h2>Что не взято</h2><ul class="review">${wrong.map(r => `<li><q>${esc(r.q.q.length > 180 ? r.q.q.slice(0, 180) + '…' : r.q.q)}</q><b>${esc(r.q.a)}</b>${r.given ? ` <span class="muted">· вы: ${esc(r.given)}</span>` : ''}</li>`).join('')}</ul>` : ''}
    </div>`);
  }

  // ---------- главная ----------
  function home() {
    const text = QS.filter(q => !q.img), pics = QS.filter(q => q.img), logicN = QS.filter(isLogic).length;
    if (!QS.length) return render('<div class="panel empty"><h2>База вопросов не загружена</h2><p class="muted">Нет файла data/questions.js. Соберите его: python3 tools/build_db.py</p></div>');
    const answered = Object.keys(store.seen).filter(id => byId.has(id)).length;
    render(`
      <div class="home">
        <div>
          <h1>Минута на&nbsp;вопрос. Как на&nbsp;игре.</h1>
          <p class="lead">Тренажёр для классических квизов: ${logicN} ${plural(logicN, 'вопрос', 'вопроса', 'вопросов')} на логику, ${text.length - logicN} на эрудицию и ${pics.length} с картинками. Отвечайте письменно, как на бланке, и разбирайте то, что не взяли.</p>
          <div class="row" style="margin-top:22px">
            <a class="btn btn--sun" href="#/game">Сыграть игру</a>
            <a class="btn btn--line" href="#/train">Выбрать темы</a>
          </div>
          <p class="muted small" style="margin-top:18px">${answered ? `Вы уже ответили на ${answered} ${plural(answered, 'вопрос', 'вопроса', 'вопросов')} из ${QS.length}.` : 'Разминочный вопрос уже на бланке: можно ответить прямо сейчас.'}</p>
        </div>
        <div class="home__slip" id="warm"></div>
      </div>
      <div class="modes">
        <a class="mode" href="#/game"><b>Игра</b><span>Пять раундов, таймер, счёт по раундам. Логика, эрудиция, картинки и блиц.</span></a>
        <a class="mode" href="#/train"><b>Тренировка</b><span>Вопросы подряд по выбранным темам. Сначала новые и те, где ошибались.</span></a>
        <a class="mode" href="#/mistakes"><b>Ошибки</b><span>Всё, что вы не взяли. Вопрос уходит из списка после верного ответа.</span></a>
      </div>`);
    const used = new Set();
    let stopAsk = null;
    cleanup = () => { if (stopAsk) stopAsk(); };
    const warm = () => {
      // через раз вопрос на логику (из лёгких), через раз на эрудицию
      const wantLogic = used.size % 2 === 0;
      const short = QS.filter(q => !used.has(q.id) && q.q.length < 260 && (q.level || 2) <= 2);
      const kind = short.filter(q => isLogic(q) === wantLogic);
      const pool = shuffle(kind.length ? kind : short);
      const q = pool.find(x => !store.seen[x.id]) || pool[0]; if (!q) return;
      used.add(q.id);
      const first = used.size === 1;
      stopAsk = ask($('#warm'), { q, mode: 'open', time: 0, label: 'Разминка · ' + q.cat, n: used.size, total: 0, color: 1, scroll: 'nearest' }, warm, 'Ещё вопрос');
      if (first) window.scrollTo(0, 0);   // при открытии страницы показываем её с начала, дальше остаёмся у бланка
    };
    warm();
    const first = $('#ans'); if (first) first.blur();
  }

  // ---------- игра ----------
  function gameSetup() {
    const text = QS.filter(q => !q.img && !isLogic(q));
    const facts = text.filter(q => !q.options).length >= 12 ? text.filter(q => !q.options) : text;
    const easyFacts = facts.filter(q => (q.level || 2) <= 2);
    const logic = QS.filter(isLogic), logicEasy = logic.filter(q => (q.level || 3) <= 2), logicHard = logic.filter(q => (q.level || 3) >= 3);
    const pics = QS.filter(q => q.img), quick = QS.filter(q => q.options && q.options.length > 1);
    // раунды игры: больше всего вопросов на логику, факты для разминки и блица
    const plan = [
      { title: 'Разминка', hint: 'короткие вопросы на эрудицию', n: 5, pool: easyFacts.length >= 5 ? easyFacts : facts, mode: 'open',
        note: 'Пять коротких вопросов на эрудицию. Ответ пишете сами; опечатки прощаются, спорный ответ можно засчитать вручную.' },
      { title: 'Логика', hint: 'ответ можно вычислить из текста вопроса', n: 6, pool: logicEasy.length >= 6 ? logicEasy : logic, mode: 'open',
        note: 'Шесть вопросов, где ответ не нужно помнить: его можно вывести из подсказок в тексте. Читайте внимательно.' },
      { title: 'Картинки', hint: 'картины, портреты, здания, флаги', n: 5, pool: pics, mode: 'open',
        note: 'Пять вопросов с изображениями: кто это, что это, чья работа.' },
      { title: 'Логика потруднее', hint: 'вопросы, которые берёт не каждая команда', n: 6, pool: logicHard.length >= 6 ? logicHard : logic, mode: 'open',
        note: 'Ещё шесть вопросов на логику, посложнее. Ищите в тексте лишние на первый взгляд детали: обычно это и есть подсказка.' },
      { title: 'Блиц', hint: 'четыре варианта, 15 секунд на вопрос', n: 6, pool: quick, mode: 'choice', time: 15,
        note: 'Шесть быстрых вопросов с вариантами ответа. На каждый 15 секунд. Отвечать можно клавишами 1–4.' },
    ].filter(r => r.pool.length).map((r, i) => Object.assign(r, { n: Math.min(r.n, r.pool.length), color: i % 4 + 1 }));
    const total = plan.reduce((s, r) => s + r.n, 0);
    const t = store.prefs.time;
    render(`<div class="narrow">
      <h1>Классическая игра</h1>
      <p class="lead">${total} ${plural(total, 'вопрос', 'вопроса', 'вопросов')} в ${plan.length} раундах. После каждого ответа сразу виден разбор.</p>
      <ol class="rounds">
        ${plan.map((r, i) => `<li style="background:var(--slip-${r.color})"><i>${i + 1}</i><span>${esc(r.title)}<br><small>${esc(r.hint)}</small></span><small>${r.n}</small></li>`).join('')}
      </ol>
      <fieldset class="field"><legend>Время на вопрос (кроме блица)</legend>
        <div class="chips" id="timeChips">${[[30, '30 секунд'], [60, '60 секунд'], [0, 'Без таймера']].map(([v, l]) => `<button type="button" class="chip" data-v="${v}" aria-pressed="${t === v}">${l}</button>`).join('')}</div>
      </fieldset>
      <button class="btn btn--sun js-start" type="button">Начать игру</button>
    </div>`);
    $('#timeChips').addEventListener('click', e => {
      const b = e.target.closest('.chip'); if (!b) return;
      store.prefs.time = +b.dataset.v; save();
      $$('#timeChips .chip').forEach(c => c.setAttribute('aria-pressed', c === b));
    });
    $('.js-start').addEventListener('click', () => {
      const time = store.prefs.time, used = new Set();
      const rounds = plan.map(r => ({ title: r.title, note: r.note, color: r.color,
        items: pick(r.pool, r.n, used).map(q => ({ q, mode: r.mode, time: r.time === undefined ? time : r.time })) }));
      play({ rounds, onDone: (results, total) => {
        if (results.length === total) { store.games.unshift({ t: Date.now(), ok: results.filter(r => r.right).length, total }); store.games = store.games.slice(0, 30); save(); }
        summary(results.length === total ? 'Игра сыграна' : 'Игра прервана', results, rounds, '<a class="btn btn--sun" href="#/game">Ещё игра</a>');
      } });
    });
  }

  // ---------- тренировка ----------
  function trainSetup() {
    const cats = [...new Set(QS.map(q => q.cat))].sort((a, b) => a.localeCompare(b, 'ru'));
    const p = store.prefs;
    p.cats = (p.cats || []).filter(c => cats.includes(c));
    const pool = () => QS.filter(q => (!p.cats.length || p.cats.includes(q.cat)) && (p.kind === 'all' || (p.kind === 'pic') === !!q.img));
    render(`<div class="narrow">
      <h1>Тренировка</h1>
      <p class="lead">Вопросы идут подряд, пока не надоест. Сначала новые и те, в которых вы ошибались.</p>
      <div class="panel">
        <fieldset class="field"><legend>Темы (ничего не выбрано = все)</legend>
          <div class="chips" id="catChips">${cats.map(c => `<button type="button" class="chip" data-v="${esc(c)}" aria-pressed="${p.cats.includes(c)}">${esc(c)}<small>${QS.filter(q => q.cat === c).length}</small></button>`).join('')}</div></fieldset>
        <fieldset class="field"><legend>Вид вопросов</legend>
          <div class="chips" id="kindChips">${[['all', 'Все'], ['text', 'Только текст'], ['pic', 'Только картинки']].map(([v, l]) => `<button type="button" class="chip" data-v="${v}" aria-pressed="${p.kind === v}">${l}</button>`).join('')}</div></fieldset>
        <fieldset class="field"><legend>Время на вопрос</legend>
          <div class="chips" id="timeChips">${[[0, 'Без таймера'], [30, '30 секунд'], [60, '60 секунд']].map(([v, l]) => `<button type="button" class="chip" data-v="${v}" aria-pressed="${p.time === v}">${l}</button>`).join('')}</div></fieldset>
        <fieldset class="field"><legend>Как отвечать</legend>
          <div class="chips" id="optChips">${[[false, 'Писать ответ самому'], [true, 'С вариантами, где они есть']].map(([v, l]) => `<button type="button" class="chip" data-v="${v}" aria-pressed="${!!p.options === v}">${l}</button>`).join('')}</div></fieldset>
        <div class="row"><button class="btn btn--sun js-start" type="button">Начать</button><span class="muted" id="poolInfo"></span></div>
      </div></div>`);
    const info = () => { const n = pool().length; $('#poolInfo').textContent = n ? `Подходит ${n} ${plural(n, 'вопрос', 'вопроса', 'вопросов')}` : 'Под такой выбор вопросов нет: снимите часть фильтров'; $('.js-start').disabled = !n; };
    const single = (id, key, cast) => $(id).addEventListener('click', e => {
      const b = e.target.closest('.chip'); if (!b) return;
      p[key] = cast(b.dataset.v); save(); $$(id + ' .chip').forEach(c => c.setAttribute('aria-pressed', c === b)); info();
    });
    $('#catChips').addEventListener('click', e => {
      const b = e.target.closest('.chip'); if (!b) return;
      const on = b.getAttribute('aria-pressed') !== 'true'; b.setAttribute('aria-pressed', on);
      p.cats = $$('#catChips .chip[aria-pressed="true"]').map(c => c.dataset.v); save(); info();
    });
    single('#kindChips', 'kind', String); single('#timeChips', 'time', Number); single('#optChips', 'options', v => v === 'true');
    info();
    $('.js-start').addEventListener('click', () => {
      const used = new Set(), src = pool();
      const round = { title: p.cats.length === 1 ? p.cats[0] : 'Тренировка', color: 3, items: [] };
      play({ rounds: [round],
        endless: () => { if (used.size >= src.length) used.clear(); const q = pick(src, 1, used)[0]; return q ? { q, mode: p.options ? 'choice' : 'open', time: p.time, label: q.cat } : null; },
        onDone: results => summary('Тренировка окончена', results, null, '<a class="btn btn--sun" href="#/train">Ещё тренировка</a>') });
    });
  }

  // ---------- работа над ошибками ----------
  function mistakesView() {
    const list = missed();
    if (!list.length) return render(`<div class="narrow"><div class="panel empty"><h2>Ошибок пока нет</h2><p class="muted">Сюда попадают вопросы, на которые вы ответили неверно. Сыграйте игру или тренировку.</p><a class="btn btn--sun" href="#/game">Сыграть игру</a></div></div>`);
    render(`<div class="narrow"><h1>Работа над ошибками</h1>
      <p class="lead">${list.length} ${plural(list.length, 'вопрос', 'вопроса', 'вопросов')}, которые вы не взяли. Ответите верно, и вопрос уйдёт из списка.</p>
      <div class="row" style="margin-bottom:22px"><button class="btn btn--sun js-start" type="button">Пройти заново</button></div>
      <ul class="review">${list.slice(0, 60).map(q => `<li><q>${esc(q.q.length > 160 ? q.q.slice(0, 160) + '…' : q.q)}</q><span class="muted small">${esc(q.cat)}${q.img ? ' · с картинкой' : ''}</span></li>`).join('')}</ul></div>`);
    $('.js-start').addEventListener('click', () => {
      const round = { title: 'Работа над ошибками', color: 2, items: shuffle(list).slice(0, 20).map(q => ({ q, mode: 'open', time: 0, label: 'Ошибки · ' + q.cat })) };
      play({ rounds: [round], onDone: results => summary('Работа над ошибками', results, null, '<a class="btn btn--sun" href="#/mistakes">К списку ошибок</a>') });
    });
  }

  // ---------- статистика ----------
  function statsView() {
    const ids = Object.keys(store.seen).filter(id => byId.has(id));
    if (!ids.length) return render(`<div class="narrow"><div class="panel empty"><h2>Статистики пока нет</h2><p class="muted">Она появится после первых ответов.</p><a class="btn btn--sun" href="#/game">Сыграть игру</a></div></div>`);
    const cats = {};
    let r = 0, w = 0;
    ids.forEach(id => { const q = byId.get(id), s = store.seen[id]; const c = cats[q.cat] || (cats[q.cat] = { r: 0, w: 0, seen: 0 }); c.r += s.r; c.w += s.w; c.seen++; r += s.r; w += s.w; });
    const totalByCat = {}; QS.forEach(q => { totalByCat[q.cat] = (totalByCat[q.cat] || 0) + 1; });
    const rows = Object.entries(cats).sort((a, b) => (a[1].r / (a[1].r + a[1].w)) - (b[1].r / (b[1].r + b[1].w)));
    render(`<div class="narrow"><h1>Статистика</h1>
      <p class="lead">Верных ответов: ${r} из ${r + w} (${Math.round(100 * r / Math.max(1, r + w))}%). Пройдено ${ids.length} из ${QS.length} вопросов базы.</p>
      <h2 style="margin-top:26px">По темам</h2>
      <table class="sheet"><thead><tr><th>Тема</th><th>Верно</th><th class="num">Доля</th><th class="num">Пройдено</th></tr></thead><tbody>
      ${rows.map(([c, s]) => { const pc = Math.round(100 * s.r / Math.max(1, s.r + s.w)); return `<tr><td>${esc(c)}</td><td><div class="meter" role="img" aria-label="${pc}%"><i style="width:${pc}%"></i></div></td><td class="num">${pc}%</td><td class="num">${s.seen} из ${totalByCat[c]}</td></tr>`; }).join('')}
      </tbody></table>
      ${store.games.length ? `<h2>Последние игры</h2><table class="sheet"><thead><tr><th>Когда</th><th class="num">Счёт</th></tr></thead><tbody>${store.games.slice(0, 10).map(g => `<tr><td>${new Date(g.t).toLocaleString('ru-RU', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })}</td><td class="num">${g.ok} из ${g.total}</td></tr>`).join('')}</tbody></table>` : ''}
      <div class="row" style="margin-top:22px"><button class="btn btn--line js-reset" type="button">Сбросить прогресс</button></div></div>`);
    $('.js-reset').addEventListener('click', () => {
      if (!confirm('Удалить всю статистику и список ошибок? Отменить это нельзя.')) return;
      store = defaults(); save(); badge(); statsView();
    });
  }

  // ---------- источники ----------
  function aboutView() {
    const srcs = (DB.meta && DB.meta.sources) || [];
    render(`<div class="narrow prose"><h1>Источники и лицензии</h1>
      <p class="lead">Вопросы собраны из открытых источников. У каждого вопроса после ответа указаны автор, источник и лицензия.</p>
      <ul>${srcs.map(s => `<li><b>${esc(s.name)}</b>: ${s.count} ${plural(s.count, 'вопрос', 'вопроса', 'вопросов')}. ${esc(s.note || '')} Лицензия: ${s.license_url ? `<a href="${esc(safeUrl(s.license_url))}" target="_blank" rel="noopener">${esc(s.license)}</a>` : esc(s.license)}. <a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener">Сайт источника</a>.</li>`).join('')}</ul>
      <h2>Изображения</h2>
      <p>Все изображения взяты с Wikimedia Commons. Автор и лицензия каждого показаны после ответа на вопрос, полный список лежит в файле <a href="data/image_credits.json">data/image_credits.json</a>.</p>
      <h2>Ваши данные</h2>
      <p>Прогресс и статистика хранятся только в вашем браузере и никуда не отправляются.</p>
      ${DB.meta && DB.meta.built ? `<p class="muted small">База собрана ${esc(DB.meta.built)}.</p>` : ''}</div>`);
  }

  // ---------- запуск ----------
  $('#dbInfo').textContent = QS.length ? `В базе ${QS.length} ${plural(QS.length, 'вопрос', 'вопроса', 'вопросов')}` : '';
  badge();
  window.addEventListener('hashchange', go);
  // ссылка на уже открытый раздел («Ещё тренировка», «Ещё игра», пункт меню) не меняет адрес, поэтому экран перерисовываем сами
  document.addEventListener('click', e => {
    const a = e.target.closest && e.target.closest('a[href^="#"]');
    if (a && a.getAttribute('href') === location.hash) { e.preventDefault(); go(); }
  });
  go();
})();
