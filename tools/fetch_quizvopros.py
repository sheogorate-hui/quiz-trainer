#!/usr/bin/env python3
"""Скачивает записи и страницы quizvopros.ru через штатный интерфейс WordPress (wp-json) и сохраняет JSON как есть.

Запуск: python3 -I fetch_quizvopros.py <папка_для_сырых_данных>
robots.txt сайта просит паузу 40 секунд между запросами: соблюдаем её. Запросов мало,
потому что интерфейс отдаёт по 100 записей за раз. Уже скачанные файлы не запрашиваются повторно.
"""
import json, pathlib, sys, time, urllib.request, urllib.error

UA = "quiz-trainer-builder/0.1"
BASE = "https://quizvopros.ru/wp-json/wp/v2/"
PAUSE = 40
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
first = [True]


def get(url):
    if not first[0]:
        time.sleep(PAUSE)
    first[0] = False
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8")), int(r.headers.get("X-WP-TotalPages") or 1)


def dump(kind, fields):
    page, pages = 1, 1
    while page <= pages:
        f = out / f"{kind}_{page}.json"
        if f.exists():
            data = json.loads(f.read_text(encoding="utf-8"))
            pages = max(pages, page + (1 if len(data) == 100 else 0))
        else:
            try:
                data, pages = get(f"{BASE}{kind}?per_page=100&page={page}&_fields={fields}")
            except urllib.error.HTTPError as e:
                print(f"  ! {kind} стр. {page}: HTTP {e.code}"); break
            f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"{kind} стр. {page} из {pages}: {len(data)}", flush=True)
        page += 1


dump("categories", "id,name,slug,count,parent")
dump("posts", "id,date,link,title,categories,content")
dump("pages", "id,date,link,title,parent,content")
print("готово")
