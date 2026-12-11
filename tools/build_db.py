#!/usr/bin/env python3
"""Собирает единую базу вопросов data/questions.js (+ questions.json, image_credits.json).

Запуск: python3 -I build_db.py <папка_проекта> <папка_с_пакетами_gotquestions> [--free-only] [--prune]

  --free-only   не включать вопросы gotquestions.online (лицензия CC BY-NC-ND: только
                некоммерческое использование). Нужен, если тренажёр будет зарабатывать.

  --prune       удалить из img/ картинки, на которые не ссылается ни один вопрос.

Вопросы gotquestions берутся ДОСЛОВНО (лицензия запрещает переработку): текст, ответ,
зачёт и комментарий не редактируются, меняются только пробелы по краям.
"""
import json, pathlib, random, re, sys, datetime

PROJECT = pathlib.Path(sys.argv[1]).resolve()
GQ_DIR = pathlib.Path(sys.argv[2]).resolve()
FREE_ONLY = "--free-only" in sys.argv
NO_QV = "--no-quizvopros" in sys.argv
HERE = pathlib.Path(__file__).resolve().parent
random.seed(20261211)

GQ_LICENSE = "CC BY-NC-ND 4.0"
GQ_LICENSE_URL = "https://creativecommons.org/licenses/by-nc-nd/4.0/deed.ru"
OK_COPYRIGHT_IDS = {None, 7}        # None = лицензия сайта по умолчанию, 7 = авторы из списка CC BY-NC-ND

# ---------- «Своя игра»: тема -> рубрика тренажёра. Тем, которых тут нет, в базе не будет ----------
SI_THEMES = {
    "История": ["Колумб Америку открыл", "Сильные мира сего", "Оружие", "Ордена", "Все могут короли",
                "Великая Отечественная война", "Правители", "Титулы и звания", "Замки", "Организации"],
    "География": ["Париж", "География", "Великобритания", "Япония", "Плавали, знаем", "Метро", "Маяки"],
    "Наука и природа": ["Птички", "Обезьяны", "Фрукты", "Будьте здоровы", "Коты и кошки", "Флора и фауна",
                        "Изобретения", "О тех, кто летает", "Звери", "В мире животных", "Пауки", "Натура",
                        "Собаки", "Небо зовет", "Радио"],
    "Литература": ["Пушкин", "Литература и кино", "Сказки", "Книжный мир", "Вильям Шекспир",
                   "Мастер и Маргарита", "Нечисть"],
    "Кино и музыка": ["Синема", "История музыки", "Щас спою!", "Поющие мультгерои", "Музыка", "Кинематограф",
                      "Ролан Быков", "Война и искусство"],
    "Искусство": ["Кисти и краски", "Ах, мода", "Ах, мода, мода"],
    "Слова и числа": ["Вокруг цифры три", "Числа", "Одним словом", "От двух до пяти", "В переводе", "Буква А",
                      "-ИГРА-", "-ШОК-", "Союзы", "Всего три буквы", "В начале было С", "Сокращения",
                      "ОМС (Один мужик сказал)", "Все цвета радуги", "Все краски мира", "Желтая тема",
                      "Всё белое", "Дни"],
    "Разное": ["Ужас", "Реклама", "Свинская тема", "Что? Где? Когда?", "Самые-самые", "Каникулы",
               "Кое-что о Максимах", "Яблоко", "Медведи", "Ловись, рыбка!", "Золото", "Отцы и дети", "Роботы"],
}
THEME_CAT = {t: c for c, ts in SI_THEMES.items() for t in ts}
# «Спорт» 2005 года сильно устарел (действующие чемпионы, составы), поэтому не берём.


# Вопросы, которые не берём: устарели с 2005 года (действующие правители, губернаторы) или понятны только на месте.
SKIP_IDS = {504184, 504224, 504247, 504901, 505008, 505022, 505024, 505037, 504854}


# Вопросы «Что? Где? Когда?» берём только со статистикой турнира: не меньше 15 команд и доля взявших не ниже порога.
CHGK_MIN_RATE, CHGK_EASY_RATE, CHGK_LIMIT = 0.6, 0.75, 1200
# Пакеты «Своей игры», вопросы которых просмотрены (устаревшие и местные убраны через SKIP_IDS).
# Новый пакет добавляйте сюда только после такого же просмотра.
SI_PACKS = {7466, 7467, 7471, 7473, 7474}
NOT_RUSSIAN = re.compile("[іїєґўІЇЄҐЎ]")      # украинские и белорусские буквы: тренажёр на русском


def clean(s):
    return re.sub(r"[ \t]+\n", "\n", (s or "").replace("\r", "")).strip()


def accept_from_zachet(z):
    out = []
    for part in re.split(r"[;\n]", z or ""):
        part = part.strip(" .")
        if 1 < len(part) <= 40 and not re.search(r"смысл|точн|упоминани|слов|фамили|ответ", part, re.I):
            out.append(part)
    return out[:6]


def gq_question(pack, tour, q, cat, level, set_name):
    authors = [a["person"]["name"] for a in q.get("authors", [])] or [e["person"]["name"] for e in tour.get("editors", [])] \
        or [e["person"]["name"] for e in pack.get("editors", [])]
    d = {
        "id": f"gq{q['id']}", "set": set_name, "cat": cat, "level": level,
        "q": clean(q["text"]), "a": clean(q["answer"]),
        "src": {"name": "gotquestions.online", "url": f"https://gotquestions.online/question/{q['id']}",
                "authors": authors, "pack": pack["title"], "license": GQ_LICENSE},
    }
    if set_name == "si":
        d["topic"] = tour["title"]
    if clean(q.get("zachet")):
        d["zachet"] = clean(q["zachet"]); acc = accept_from_zachet(d["zachet"])
        if acc: d["accept"] = acc
    if clean(q.get("comment")):
        d["comment"] = clean(q["comment"])
    return d


def allowed(pack, tour, q):
    people = [a["person"] for a in q.get("authors", [])] + [e["person"] for e in tour.get("editors", [])] + \
             [e["person"] for e in pack.get("editors", [])]
    if not people or any(p.get("copyrightId") not in OK_COPYRIGHT_IDS for p in people):
        return False
    if q.get("takenDown") or pack.get("adultOnly") or pack.get("isAiGenerated") or q["id"] in SKIP_IDS:
        return False
    if any(clean(q.get(k)) for k in ("razdatkaPic", "razdatkaText", "audio", "answerPic", "razdatkaPicGeneric")):
        return False            # раздатку и звук не берём: права на картинки в пакетах неясны
    return bool(clean(q.get("text")) and clean(q.get("answer")))


def gotquestions():
    si, chgk = [], []
    for f in sorted(GQ_DIR.glob("*.json"), key=lambda p: int(p.stem)):
        pack = json.loads(f.read_text(encoding="utf-8"))
        for tour in pack.get("tours", []):
            for q in tour.get("questions", []):
                if not allowed(pack, tour, q):
                    continue
                text = clean(q["text"])
                if NOT_RUSSIAN.search(text + clean(q["answer"])) or "\n" in clean(q["answer"]) \
                        or re.match(r"(дуплет|блиц)\b", text, re.I):
                    continue            # вопросы на других языках, составные (дуплет, блиц) и с пометками в поле ответа
                if pack.get("type") == "si":
                    cat = THEME_CAT.get(tour["title"].strip())
                    if pack["id"] not in SI_PACKS or not cat or len(text) > 400 or len(clean(q["answer"])) > 60:
                        continue        # «Свою игру» берём только из пакетов, которые просмотрены глазами
                    num = int(q.get("number") or 30)
                    si.append(gq_question(pack, tour, q, cat, 1 if num <= 30 else 2, "si"))
                elif pack.get("type") == "kvrm":
                    ca, tc = q.get("correctAnswers") or [], q.get("teamsCount") or []
                    if not (ca and tc and sum(tc) >= 15):
                        continue
                    rate = sum(ca) / sum(tc)
                    if rate < CHGK_MIN_RATE or len(text) > 420 or len(clean(q["answer"])) > 60:
                        continue
                    if re.search(r"раздат|перед вами|внимание, |в вопросе есть замен|\[", text, re.I) \
                            or re.search(r"см\. комментарий|картинк", clean(q["answer"]), re.I):
                        continue       # вопросы с раздаткой, заменами и пометками ведущему без контекста не играются
                    # вопросы на логику: чем больше команд взяли вопрос, тем он проще для одного игрока
                    d = gq_question(pack, tour, q, "Логика", 2 if rate >= CHGK_EASY_RATE else 3, "chgk")
                    d["rate"] = round(rate, 2)
                    chgk.append(d)
    chgk.sort(key=lambda d: -d["rate"])
    seen, uniq = set(), []
    for d in chgk:                      # один и тот же вопрос бывает в нескольких пакетах (синхрон и его перепечатка)
        key = re.sub(r"[^a-zа-яё0-9]+", "", d["q"].lower())
        if key not in seen:
            seen.add(key); uniq.append(d)
    return si, uniq[:CHGK_LIMIT]


# ---------- quizvopros.ru ----------
QV_LICENSE = "права принадлежат владельцам сайта"


def quizvopros():
    """Вопросы для квиза с quizvopros.ru (разобраны collect_quizvopros.py). Ответ на сайте часто дан целой фразой
    с пояснением: такие вопросы помечаем self, и игрок сверяет ответ сам."""
    f = PROJECT / "data" / "raw_quizvopros.json"
    if FREE_ONLY or NO_QV or not f.exists():
        return []
    out = []
    for it in json.loads(f.read_text(encoding="utf-8"))["questions"]:
        a = it["a"].strip()
        d = {"id": f"qv{it['key']}", "set": "qv", "cat": "Квизовые вопросы", "level": 2, "q": it["q"], "a": a,
             "src": {"name": "quizvopros.ru", "url": it["url"], "authors": [],
                     "pack": f"Часть {it['part']}" if it.get("part") else it["title"], "license": QV_LICENSE}}
        first, rest = qv_split(a)
        tail = re.fullmatch(r"(.{2,45}?)\s*\((.{60,})\)\.?", a, re.S)     # «Apple (длинное пояснение в скобках)»
        if tail and "(" not in tail.group(1) and qv_short(tail.group(1)):
            d["a"], d["comment"] = tail.group(1), tail.group(2)
        elif rest and qv_short(first):
            d["a"], d["comment"] = first, rest      # «Камчатка. Эзельсбанк — „ослиная скамья“…»: ответ и пояснение к нему
        elif not qv_short(a) or not re.search(r"[A-Za-zА-Яа-яЁё0-9]", a):
            d["self"] = True                        # ответ дан целой фразой: автоматически не проверить
        out.append(d)
    return out


def qv_short(s):
    """Короткий ответ, который можно сверить автоматически: одна фраза до пяти слов (пояснение в скобках не в счёт)."""
    core = re.sub(r"\([^)]*\)", " ", s).strip()
    return 0 < len(core) <= 45 and len(core.split()) <= 5 and not re.search(r"[.!?…:;]\s+\S", core)


def qv_split(a):
    """Делит «Ответ. Пояснение…» по концу первого предложения. Инициалы («А. С. Пушкин») границей не считаются."""
    for m in re.finditer(r"[.!?…]\s+(?=[А-ЯЁA-Z«\"„—–])", a):
        head = a[:m.start() + 1]
        last = re.findall(r"[A-Za-zА-Яа-яЁё]+", head)
        if last and len(last[-1]) >= 3:
            return head.strip(), a[m.end():].strip()
    return a, ""


# ---------- Wikidata ----------
WD_SRC = {"name": "Wikidata", "url": "https://www.wikidata.org/", "authors": [], "license": "CC0"}


def options(right, pool, n=3):
    cand = [p for p in dict.fromkeys(pool) if p != right]
    opts = random.sample(cand, min(n, len(cand))) + [right]
    random.shuffle(opts)
    return opts


def real_src(rel):
    """Расширение файла приводим к настоящему формату (уменьшенные копии SVG приходят как PNG)."""
    path = PROJECT / rel
    if not path.exists():
        found = sorted(path.parent.glob(path.stem + ".*"))
        if not found:
            return None
        path = found[0]
    head = path.read_bytes()[:12]
    ext = "png" if head.startswith(b"\x89PNG") else "jpg" if head[:2] == b"\xff\xd8" else \
          "gif" if head[:3] == b"GIF" else "webp" if head[8:12] == b"WEBP" else None
    if ext is None:
        return None                 # скачалось не изображение
    if path.suffix[1:] != ext:
        new = path.with_suffix("." + ext); path.rename(new); path = new
    return str(path.relative_to(PROJECT))


def img(it):
    i = it["image"]
    src = real_src(i["src"])
    if not src:
        return None
    return {"src": src, "author": i["author"] or "", "license": i["license"] or "", "page": i["page"]}


def surname_variants(name):
    """«Питер Брейгель Старший» -> Брейгель; «Винсент Ван Гог» -> Ван Гог, Гог; «Лев Николаевич Толстой» -> Толстой."""
    parts = name.split()
    if len(parts) > 1 and parts[-1] in ("Старший", "Младший"):
        parts = parts[:-1]
    if len(parts) < 2:
        return []
    out = [parts[-1]]
    if parts[-2].lower() in ("ван", "де", "дель", "да", "фон", "ди", "ле", "конан"):
        out.insert(0, " ".join(parts[-2:]))
    if len(parts) == 3:
        out.append(f"{parts[0]} {parts[-1]}")
    return out


ACCEPT_EXTRA = {"Нестор Летописец": ["Нестор"]}
BOOK_SKIP_AUTHORS = {"различные авторы", "аноним", "Моисей", "Лука", "Апостол Павел", "Иоанн Патмосский", "Гитлер", "Фу Си",
                     "Ватсьяяна Малланага", "Вьяса", "Вальмики"}

# Картины, которые не берём (откровенные), и правки авторства там, где в Wikidata несколько создателей.
PAINTING_SKIP = {"Происхождение мира", "Спящие"}
PAINTING_FIX = {"Утро в сосновом лесу": ("Иван Шишкин", ["Шишкин", "Константин Савицкий", "Савицкий"])}

PEOPLE_CATS = [("Абай Кунанбаев", "Литература"), ("Валентина Терешкова", "Наука и природа"),
               ("Никколо Паганини", "Кино и музыка"), ("Джеймс Кук", "История"), ("Фрида Кало", "Искусство"),
               ("Уолт Дисней", "Кино и музыка")]


def wikidata():
    f = PROJECT / "data" / "raw_wikidata.json"
    if not f.exists():
        print("! нет data/raw_wikidata.json: сначала запустите collect_wikidata.py"); return []
    raw = json.loads(f.read_text(encoding="utf-8"))
    out = []

    def add(key, set_name, cat, level, q, a, pool, image=False, accept=None, src_url=None):
        if image is None:
            return                  # картинка не скачалась: вопрос пропускаем
        d = {"id": f"wd-{set_name}-{key}", "set": set_name, "cat": cat, "level": level, "q": q, "a": a,
             "options": options(a, pool), "src": dict(WD_SRC, url=src_url or f"https://www.wikidata.org/wiki/{key}")}
        if image: d["img"] = image
        if accept: d["accept"] = [x for x in dict.fromkeys(accept) if x and x != a]
        out.append(d)

    cs = raw.get("countries", [])
    names = [c["name"] for c in cs]
    for i, c in enumerate(cs):
        lvl = 1 if i < 60 else 2 if i < 130 else 3
        add(c["key"], "flags", "География", lvl, "Флаг какой страны перед вами?", c["name"], names, img(c))
        if len(c["caps"]) == 1 and c["caps"][0].lower() not in c["name"].lower():
            caps = [x["caps"][0] for x in cs if len(x["caps"]) == 1]
            add(c["key"], "capitals", "География", lvl, f"Назовите столицу страны: {c['name']}.", c["caps"][0], caps)

    ps = []
    for p in raw.get("paintings", []):
        if p["title"] in PAINTING_SKIP:
            continue
        if p["title"] in PAINTING_FIX:
            p = dict(p, artist=PAINTING_FIX[p["title"]][0], extra=PAINTING_FIX[p["title"]][1])
        elif len(p.get("artists", [])) > 1:
            continue                # несколько авторов: однозначного ответа нет
        ps.append(p)
    artists = [p["artist"] for p in ps]; titles = [p["title"] for p in ps]
    for i, p in enumerate(ps):
        lvl = 1 if i < 25 else 2 if i < 60 else 3
        if i % 3 == 2:
            add(p["key"], "paintings", "Искусство", lvl, f"Как называется эта картина? Автор: {p['artist']}.", p["title"], titles, img(p))
        else:
            add(p["key"], "paintings", "Искусство", lvl, "Кто автор этой картины?", p["artist"], artists, img(p),
                surname_variants(p["artist"]) + p.get("extra", []))

    ls = raw.get("landmarks", [])
    for it in ls:
        add(it["key"], "landmarks", "География", 2, "Что изображено на фото?", it["answer"], [x["answer"] for x in ls], img(it),
            it["accept"] + [it["wd_label"]])

    pp = raw.get("people", [])
    order = [l.split("|")[1].strip() if "|" in l else l.strip()
             for l in (HERE / "lists" / "people.txt").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    cat_of, ci = {}, 0
    for name in order:
        cat_of[name] = PEOPLE_CATS[ci][1] if ci < len(PEOPLE_CATS) else "История"
        if ci < len(PEOPLE_CATS) and name == PEOPLE_CATS[ci][0]:
            ci += 1
    for it in pp:
        add(it["key"], "people", cat_of.get(it["answer"], "История"), 2, "Кто изображён на портрете?", it["answer"],
            [x["answer"] for x in pp], img(it), it["accept"] + [it["wd_label"]])

    es = raw.get("elements", [])
    known = {e["num"] for e in es if e["num"] <= 56} | {74, 78, 79, 80, 82, 86, 88, 92, 94}
    for e in es:
        if e["num"] in known:
            add(e["key"], "elements", "Наука и природа", 1 if e["num"] <= 20 else 2,
                f"Какой химический элемент обозначается символом {e['symbol']}?", e["name"], [x["name"] for x in es if x["num"] in known])

    bs, per_author = [], {}
    for b in raw.get("books", []):
        a = b["authors"][0]
        if a in BOOK_SKIP_AUTHORS or a.split()[-1].lower() in b["title"].lower() or per_author.get(a, 0) >= 3:
            continue                # священные тексты, анонимы, подсказка в названии, не больше трёх книг автора
        per_author[a] = per_author.get(a, 0) + 1
        bs.append(b)
    for i, b in enumerate(bs):
        a = b["authors"][0]
        add(b["key"], "books", "Литература", 1 if i < 50 else 2, f"Кто автор произведения «{b['title']}»?", a,
            [x["authors"][0] for x in bs], accept=surname_variants(a) + ACCEPT_EXTRA.get(a, []))

    fs = raw.get("films", [])
    for fm in fs:
        a = fm["directors"][0]
        add(fm["key"], "films", "Кино и музыка", 2 if fm["year"] >= 1970 else 3,
            f"Кто снял фильм «{fm['title']}» ({fm['year']}), получивший «Оскар» за лучший фильм?", a,
            [x["directors"][0] for x in fs], accept=surname_variants(a))
    return out


def main():
    wd = wikidata()
    si, chgk = ([], []) if FREE_ONLY else gotquestions()
    qv = quizvopros()
    key = lambda q: re.sub(r"[^a-zа-яё0-9]+", "", q["q"].lower().replace("\u0301", ""))
    have = {key(q) for q in si + chgk}          # тот же вопрос уже есть с автором и пакетом: оставляем его
    dup = [q for q in qv if key(q) in have]
    qv = [q for q in qv if key(q) not in have]
    if dup:
        print("  quizvopros: повторов с gotquestions убрано", len(dup))
    qs = si + chgk + qv + wd
    for q in qs:
        q.pop("rate", None)
    ids = [q["id"] for q in qs]
    assert len(ids) == len(set(ids)), "повторяющиеся id"
    sources = []
    if si or chgk:
        sources.append({"name": "gotquestions.online", "url": "https://gotquestions.online/copyright", "count": len(si) + len(chgk),
                        "license": GQ_LICENSE, "license_url": GQ_LICENSE_URL,
                        "note": "Вопросы «Своей игры» и «Что? Где? Когда?» приведены дословно, с указанием авторов. Только некоммерческое использование."})
    if qv:
        sources.append({"name": "quizvopros.ru", "url": "https://quizvopros.ru/", "count": len(qv),
                        "license": QV_LICENSE, "license_url": "",
                        "note": "Вопросы для квиза приведены дословно, со ссылкой на подборку, из которой взяты."})
    if wd:
        sources.append({"name": "Wikidata и Wikimedia Commons", "url": "https://www.wikidata.org/", "count": len(wd),
                        "license": "CC0 (данные)", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/deed.ru",
                        "note": "Вопросы составлены автоматически по данным Wikidata: флаги, столицы, картины, достопримечательности, портреты, химические элементы, книги, фильмы."})
    db = {"meta": {"built": datetime.date.today().isoformat(), "count": len(qs), "sources": sources}, "questions": qs}
    data = PROJECT / "data"; data.mkdir(exist_ok=True)
    js = json.dumps(db, ensure_ascii=False, separators=(",", ":"))
    (data / "questions.js").write_text("window.QUIZ_DB=" + js.replace("</", "<\\/") + ";\n", encoding="utf-8")
    (data / "questions.json").write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
    index = PROJECT / "index.html"
    if index.exists():              # новая версия базы = новый адрес скрипта, иначе браузер покажет старую копию
        stamp = datetime.datetime.now().strftime("%Y%m%d%H%M")
        html_text = re.sub(r'(data/questions\.js|js/app\.js|css/app\.css)(\?v=\d+)?', lambda m: f"{m.group(1)}?v={stamp}",
                           index.read_text(encoding="utf-8"))
        index.write_text(html_text, encoding="utf-8")
    credits = [{"file": q["img"]["src"], "author": q["img"]["author"], "license": q["img"]["license"], "page": q["img"]["page"]}
               for q in qs if q.get("img")]
    (data / "image_credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=1), encoding="utf-8")
    used = {c["file"] for c in credits}
    orphans = [f for f in (PROJECT / "img").glob("*/*") if f.is_file() and str(f.relative_to(PROJECT)) not in used]
    if orphans and "--prune" in sys.argv:       # картинки, на которые не ссылается ни один вопрос
        for f in orphans: f.unlink()
        print("  удалено лишних картинок:", len(orphans))
    elif orphans:
        print("  лишних картинок (уберёт ключ --prune):", len(orphans))
    by = {}
    for q in qs:
        by[(q["set"], q["cat"])] = by.get((q["set"], q["cat"]), 0) + 1
    for k in sorted(by): print(f"  {k[0]:10} {k[1]:18} {by[k]}")
    print("всего", len(qs), "| с картинками", len(credits), "| файл", round((data / 'questions.js').stat().st_size / 1024), "КБ")


if __name__ == "__main__":
    main()
