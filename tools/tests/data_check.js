const fs = require('fs'), path = require('path');
const { QS, ROOT, norm, isRight } = require('./load.js');
const out = (t, arr, n = 12) => { console.log(`\n## ${t}: ${arr.length}`); arr.slice(0, n).forEach(x => console.log('   ', typeof x === 'string' ? x : JSON.stringify(x))); };
const ids = new Set(), dupId = [];
QS.forEach(q => { if (ids.has(q.id)) dupId.push(q.id); ids.add(q.id); });
out('повтор id', dupId);
out('пустой вопрос/ответ/рубрика', QS.filter(q => !q.q || !q.a || !q.cat || !q.src).map(q => q.id));
out('нет файла картинки', QS.filter(q => q.img && !fs.existsSync(path.join(ROOT, q.img.src))).map(q => q.id + ' ' + q.img.src));
out('картинка 0 байт/мелкая', QS.filter(q => q.img && fs.existsSync(path.join(ROOT, q.img.src)) && fs.statSync(path.join(ROOT, q.img.src)).size < 300).map(q => q.img.src));
out('картинка без автора или лицензии', QS.filter(q => q.img && (!q.img.license || !q.img.page)).map(q => q.id + ' ' + JSON.stringify(q.img)));
const withOpt = QS.filter(q => q.options);
out('варианты: не 4', withOpt.filter(q => q.options.length !== 4).map(q => q.id + ' ' + q.options.length));
out('варианты: нет правильного', withOpt.filter(q => !q.options.some(o => norm(o) === norm(q.a))).map(q => q.id + ' | ' + q.a + ' | ' + q.options.join(' / ')));
out('варианты: повторы', withOpt.filter(q => new Set(q.options.map(norm)).size !== q.options.length).map(q => q.id + ' | ' + q.options.join(' / ')));
out('ответ не засчитывается сам себе', QS.filter(q => !q.self && !isRight(q, q.a)).map(q => q.id + ' | ' + q.a));
out('самопроверка: вопросов с развёрнутым ответом', QS.filter(q => q.self).map(q => q.id), 0);
out('вариант accept не засчитывается', QS.filter(q => (q.accept || []).some(v => norm(v) && !isRight(q, v))).map(q => q.id));
out('ответ виден в тексте вопроса', QS.filter(q => norm(q.a).length >= 4 && (' ' + norm(q.q) + ' ').includes(' ' + norm(q.a) + ' ')).map(q => `${q.id} [${q.set}] ${q.q.slice(0, 90)} => ${q.a}`), 40);
out('вариант accept виден в тексте вопроса', QS.filter(q => (q.accept || []).some(v => norm(v).length >= 4 && (' ' + norm(q.q) + ' ').includes(' ' + norm(v) + ' '))).map(q => `${q.id} [${q.set}] ${q.q.slice(0, 90)} => ${q.a} | ${q.accept.join(';')}`), 40);
const byQ = {}; QS.forEach(q => { const k = norm(q.q) + '|' + (q.img ? q.img.src : '') ; (byQ[k] = byQ[k] || []).push(q); });
out('одинаковые вопросы', Object.values(byQ).filter(a => a.length > 1).map(a => a.map(q => q.id + ':' + q.a).join(' ~ ') + ' :: ' + a[0].q.slice(0, 60)), 30);
out('мусор в тексте (теги, сущности, переводы строк, ссылки)', QS.filter(q => /<[a-z/]|&[a-z#0-9]+;|\n|https?:|\(pic|\s{2,}|^\s|\s$/i.test(q.q + '§' + q.a)).map(q => `${q.id} ${JSON.stringify((q.q + ' => ' + q.a).slice(0, 140))}`), 25);
out('ответ длиннее 45 знаков', QS.filter(q => q.a.length > 45).map(q => `${q.id} [${q.set}] ${q.a}`), 40);
out('ответ с цифрами', QS.filter(q => /\d/.test(q.a)).map(q => `${q.id} [${q.set}] ${q.a} | accept: ${(q.accept || []).join('; ')}`), 80);
out('ответ с римскими числами', QS.filter(q => /\b[IVXLC]+\b/.test(q.a)).map(q => `${q.id} [${q.set}] ${q.a} | accept: ${(q.accept || []).join('; ')}`), 40);
out('ответ со скобками/слэшем/«или»', QS.filter(q => /[()\[\]\/;]| или /.test(q.a)).map(q => `${q.id} [${q.set}] ${q.a} | accept: ${(q.accept || []).join('; ')}`), 60);
// чужой правильный ответ засчитывается как свой (внутри одного вида вопросов)
const sets = {}; QS.forEach(q => (sets[q.set] = sets[q.set] || []).push(q));
const conf = [];
for (const [s, qs] of Object.entries(sets)) { if (s === 'si' || s === 'chgk' || s === 'qv') continue;   // у авторских вопросов совпадение ответов не ошибка
  const answers = [...new Set(qs.map(q => q.a))];
  const seen = new Set();
  for (const q of qs) for (const o of answers) { if (norm(o) === norm(q.a)) continue; if ((q.accept||[]).some(v => norm(v) === norm(o))) continue; const k = s + '|' + [q.a, o].sort().join('|'); if (isRight(q, o) && !seen.has(k)) { seen.add(k); conf.push(`[${s}] правильный «${q.a}», засчитано «${o}»`); } } }
out('ЗАСЧИТЫВАЕТСЯ ЧУЖОЙ ОТВЕТ', conf, 80);
console.log('\nвсего вопросов', QS.length);
