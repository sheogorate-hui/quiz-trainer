#!/usr/bin/env python3
"""Разбирает записи quizvopros.ru (скачанные fetch_quizvopros.py) на пары «вопрос и ответ».

Запуск: python3 -I collect_quizvopros.py <проект> <папка_с_сырыми_данными>
Пишет <проект>/data/raw_quizvopros.json. Тексты вопросов и ответов не правятся: убираются только
номер пункта и разметка. Вопросы публикуются с разрешения владельцев сайта.

Запись сайта устроена так: «Часть N», пронумерованные вопросы, слово «Ответы», пронумерованные ответы.
Берём только рубрики с текстовыми вопросами для квиза и только записи, где нумерация вопросов и ответов
идёт подряд от 1 без повторов: иначе (несколько списков в одной записи) ответы съезжают относительно вопросов.
Не берём: вопросы с картинкой или отсылкой к ней, пункты без ответа с тем же номером, викторины для детей
и к праздникам, «угадай по описанию» (там смысл вопроса задаёт заголовок записи).
"""
import html, json, pathlib, re, sys

PROJECT = pathlib.Path(sys.argv[1]).resolve()
RAW = pathlib.Path(sys.argv[2]).resolve()
CATEGORIES = {942, 943}          # «Вопросы текстовые», «Вопросы в картинках» (из них только пункты без картинок)
IMG = "⁣IMG⁣"
NEEDS_PICTURE = re.compile(r"перед вами|на (этой |этом |данной |данном )?(картинк|фото|изображени|снимк|рисунк|кадр|скриншот)|"
                           r"изображ[её]нн\w+ (на|выше|ниже)|посмотрите на|вы видите|см\. (фото|рис|карт)", re.I)
NUM = re.compile(r"(?m)^\s*(\d{1,2})\s*[.)]\s+")


def text(h):
    h = re.sub(r"(?is)<(script|style|ins|noscript|iframe)\b.*?</\1>", " ", h)      # реклама и счётчики
    h = re.sub(r"<img[^>]*>", IMG, h)
    t = re.sub(r"<(br|/p|/li|/h\d|/div|/tr)[^>]*>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r" ?\n ?", "\n", re.sub(r"\n\s*\n+", "\n", t)).strip()


def items(block):
    """Пункты «1. текст … 2. текст». Возвращает (словарь, подряд_ли_нумерация)."""
    parts = NUM.split("\n" + block)
    nums = [int(parts[i]) for i in range(1, len(parts) - 1, 2)]
    out = {int(parts[i]): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    return out, bool(nums) and nums == list(range(1, len(nums) + 1))


def tidy(s):
    s = re.split(r"\n?\s*—\s*///\s*—", s)[0]                 # разделитель, после которого идёт служебный текст сайта
    s = re.sub(r"\s*Примеры вопросов взяты из открытого доступа\.?\s*$", "", s)   # приписка сайта в конце записи
    s = re.sub(r"\n\s*[.…]\s*$", "", s)                      # одинокая точка на отдельной строке
    return s.strip()


def main():
    posts = []
    for f in sorted(RAW.glob("posts_*.json")):
        posts += json.loads(f.read_text(encoding="utf-8"))
    out, seen = [], set()
    skipped = {"другая рубрика": 0, "без ответов": 0, "сбой нумерации (записей)": 0, "картинка": 0, "нет пары": 0, "повтор": 0, "пусто": 0}
    for p in sorted(posts, key=lambda p: p["id"]):
        if not CATEGORIES & set(p.get("categories", [])):
            skipped["другая рубрика"] += 1; continue
        t = text(p["content"]["rendered"])
        marks = list(re.finditer(r"(?m)^\s*Ответы?\s*:?\s*$", t))
        if len(marks) != 1:                                     # нет ответов или несколько списков в одной записи
            skipped["без ответов" if not marks else "сбой нумерации (записей)"] += 1; continue
        m = marks[0]
        head = t[:m.start()]
        part = re.search(r"Часть\s+(\d+)", head)
        (qs, q_ok), (ans, a_ok) = items(head), items(t[m.end():])
        if not (q_ok and a_ok) or len(qs) < 3 or abs(len(qs) - len(ans)) > 1:
            skipped["сбой нумерации (записей)"] += 1; continue
        for n in sorted(qs):
            q, a = tidy(qs[n]), ans.get(n)
            if a is None:
                skipped["нет пары"] += 1; continue
            a = tidy(a)
            if IMG in q or IMG in a or NEEDS_PICTURE.search(q):
                skipped["картинка"] += 1; continue
            if len(q) < 25 or len(a) < 2:
                skipped["пусто"] += 1; continue
            key = re.sub(r"[^a-zа-яё0-9]+", "", q.lower())
            if key in seen:
                skipped["повтор"] += 1; continue
            seen.add(key)
            out.append({"key": f"{p['id']}-{n}", "q": q, "a": a, "url": p["link"],
                        "title": html.unescape(p["title"]["rendered"]).strip(),
                        "part": int(part.group(1)) if part else None, "date": p["date"][:10]})
    dst = PROJECT / "data" / "raw_quizvopros.json"
    dst.write_text(json.dumps({"source": "https://quizvopros.ru/", "questions": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"вопросов: {len(out)} | пропущено: {skipped} | файл: {dst}")


if __name__ == "__main__":
    main()
