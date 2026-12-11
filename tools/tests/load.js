// Загружает логику зачёта из app.js (функции norm, lev, sameWord, isRight) и базу
const fs = require('fs'), path = require('path');
const ROOT = process.argv[2];
const src = fs.readFileSync(path.join(ROOT, 'js/app.js'), 'utf8');
const a = src.indexOf('// ---------- проверка ответа ----------'), b = src.indexOf('// ---------- навигация ----------');
const DB = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/questions.json'), 'utf8'));
const QS = DB.questions;
const pre = src.includes('const KNOWN') ? '' : '';
const fn = new Function('QS', src.slice(a, b) + '\nreturn { norm, lev, sameWord, isRight };');
module.exports = Object.assign({ DB, QS, ROOT }, fn(QS));
