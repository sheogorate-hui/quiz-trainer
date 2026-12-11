#!/usr/bin/env python3
"""Собирает вопросы из Wikidata (CC0) и картинки с Wikimedia Commons (свободные лицензии).

Запуск: python3 -I collect_wikidata.py <папка_проекта> <папка_кэша>

Что делает:
  1. SPARQL-запросы: страны (флаги, столицы), картины, химические элементы, книги, фильмы.
  2. Кураторские списки (lists/landmarks.txt, lists/people.txt): ищет объект в Wikidata по названию.
  3. Для каждой картинки берёт у Commons автора и лицензию, скачивает уменьшенную копию в img/.
  4. Пишет data/raw_wikidata.json — заготовки вопросов (без вариантов ответа, их добавляет build_db.py).
"""
import json, pathlib, re, subprocess, sys, time, urllib.parse, urllib.request, html

UA = "quiz-trainer-builder/0.1"
PROJECT = pathlib.Path(sys.argv[1]).resolve()
CACHE = pathlib.Path(sys.argv[2]).resolve()
CACHE.mkdir(parents=True, exist_ok=True)
HERE = pathlib.Path(__file__).resolve().parent


def http(url, params=None, accept=None, binary=False, tries=5, pause=None):
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    err = ""
    for i in range(tries):
        if binary:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                return urllib.request.urlopen(req, timeout=90).read()
            except Exception as e:  # noqa
                err = str(e)
                if "HTTP Error 4" in err and "429" not in err:
                    break               # такого размера или файла нет: повторять бессмысленно
        else:
            r = subprocess.run(["curl", "-sS", "-m", "90", "-A", UA, "-w", "\\n%{http_code}", url], capture_output=True, text=True)
            body, _, code = r.stdout.rpartition("\n")
            if code == "200":
                return body
            err = f"HTTP {code} {r.stderr[:80]}"
        time.sleep(pause or (20 + 40 * i))      # на 429 ждём подольше
    raise RuntimeError(f"{url[:120]}: {err}")


def sparql(name, query):
    f = CACHE / f"sparql_{name}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    # Сервис запросов Wikidata бывает ограничен 1 запросом в минуту, поэтому ходим медленно.
    # Через curl: запросы из urllib сервис в такие периоды отклоняет (HTTP 429).
    txt = ""
    for attempt in range(3):
        r = subprocess.run(["curl", "-sS", "-m", "120", "-A", UA, "-G", "https://query.wikidata.org/sparql",
                            "--data-urlencode", "query=" + query, "-H", "Accept: application/sparql-results+json"],
                           capture_output=True, text=True)
        txt = r.stdout
        if txt.lstrip().startswith("{"):
            break
        print("  …ждём сервис Wikidata:", (txt or r.stderr)[:80].replace("\n", " "), flush=True)
        time.sleep(70)
    if not txt.lstrip().startswith("{"):
        print("  ! запрос не выполнен, раздел пропущен:", name, flush=True)
        return []
    rows = [{k: v["value"] for k, v in b.items()} for b in json.loads(txt)["results"]["bindings"]]
    f.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    time.sleep(65)
    return rows


def qid(uri):
    return uri.rsplit("/", 1)[-1]


def has_cyr(s):
    return bool(re.search("[А-Яа-яЁё]", s or ""))


def commons_file(uri):
    return urllib.parse.unquote(uri.rsplit("/", 1)[-1]).replace("_", " ")


def strip_tags(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def commons_info(files, width):
    """Метаданные (автор, лицензия, ссылка на уменьшенную копию) пачками по 40 файлов."""
    cache_f = CACHE / "commons_info.json"
    cache = json.loads(cache_f.read_text(encoding="utf-8")) if cache_f.exists() else {}
    todo = [f for f in files if f"{f}|{width}" not in cache]
    for i in range(0, len(todo), 40):
        batch = todo[i:i + 40]
        txt = http("https://commons.wikimedia.org/w/api.php", {
            "action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|extmetadata|mime",
            "iiurlwidth": width, "titles": "|".join("File:" + b for b in batch)})
        q = json.loads(txt)["query"]
        norm = {n["to"]: n["from"] for n in q.get("normalized", [])}
        for p in q.get("pages", {}).values():
            title = norm.get(p["title"], p["title"])[5:]
            if "imageinfo" not in p:
                continue
            ii = p["imageinfo"][0]
            md = ii.get("extmetadata", {})
            cache[f"{title}|{width}"] = {
                "thumb": ii.get("thumburl") or ii.get("url"),
                "page": ii.get("descriptionurl"),
                "author": strip_tags(md.get("Artist", {}).get("value", ""))[:120],
                "license": strip_tags(md.get("LicenseShortName", {}).get("value", "")),
                "license_url": md.get("LicenseUrl", {}).get("value", ""),
            }
        cache_f.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        time.sleep(0.5)
    return {f: cache.get(f"{f}|{width}") for f in files}


def download(url, dst):
    # файл мог быть переименован под настоящий формат (png/jpg) при сборке базы
    if any(f.stat().st_size > 500 for f in dst.parent.glob(dst.stem + ".*")):
        return True
    try:
        data = http(url, binary=True)
    except Exception as e:
        print("  ! не скачалось:", dst.name, e)
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    time.sleep(0.4)
    return True


def attach_images(items, folder, width):
    """items: [{'key':..., 'file': <имя файла на Commons>, ...}] -> дополняет полем image или выкидывает."""
    info = commons_info([it["file"] for it in items], width)
    out = []
    for it in items:
        inf = info.get(it["file"])
        if not inf or not inf["thumb"]:
            print("  ! нет метаданных:", it["file"]); continue
        ext = inf["thumb"].rsplit(".", 1)[-1].lower().split("?")[0]
        if ext not in ("jpg", "jpeg", "png", "gif", "webp"):
            ext = "jpg"
        rel = f"img/{folder}/{it['key']}.{ext}"
        if not download(inf["thumb"], PROJECT / rel):
            # для части файлов сервер не отдаёт крупную копию: пробуем 500 px
            small = commons_info([it["file"]], 500).get(it["file"])
            if not small or not download(small["thumb"], PROJECT / rel):
                continue
        it["image"] = {"src": rel, "author": inf["author"], "license": inf["license"],
                       "license_url": inf["license_url"], "page": inf["page"]}
        out.append(it)
    return out


# ---------- 1. страны: флаги и столицы ----------
def countries():
    rows = sparql("countries", """
SELECT ?c ?cLabel ?cap ?capLabel ?flag ?links WHERE {
  ?c wdt:P31 wd:Q3624078; wdt:P41 ?flag; wikibase:sitelinks ?links .
  OPTIONAL { ?c wdt:P36 ?cap }
  FILTER NOT EXISTS { ?c wdt:P576 ?end }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "ru". }
}""")
    by = {}
    for r in rows:
        if not has_cyr(r.get("cLabel")):
            continue
        d = by.setdefault(qid(r["c"]), {"key": qid(r["c"]), "name": r["cLabel"], "links": int(r["links"]),
                                         "flags": set(), "caps": {}})
        d["flags"].add(commons_file(r["flag"]))
        if r.get("cap") and has_cyr(r.get("capLabel")):
            d["caps"][qid(r["cap"])] = r["capLabel"]
    res = []
    for d in by.values():
        if d["links"] < 150:      # непризнанные и исторические образования отсекаем
            continue
        d["file"] = sorted(d["flags"])[0]
        d["caps"] = sorted(d["caps"].values())
        del d["flags"]
        res.append(d)
    res.sort(key=lambda d: -d["links"])
    return res


# ---------- 2. картины ----------
def paintings():
    rows = sparql("paintings", """
SELECT ?p ?pLabel ?a ?aLabel ?img ?links ?death ?year WHERE {
  ?p wdt:P31 wd:Q3305213; wikibase:sitelinks ?links . FILTER(?links >= 20)
  ?p wdt:P170 ?a; wdt:P18 ?img .
  ?a wdt:P570 ?death .
  OPTIONAL { ?p wdt:P571 ?year }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "ru". }
}""")
    creators = {}
    for r in rows:
        if has_cyr(r.get("aLabel")):
            creators.setdefault(qid(r["p"]), [])
            if r["aLabel"] not in creators[qid(r["p"])]:
                creators[qid(r["p"])].append(r["aLabel"])
    seen, per_artist, res = set(), {}, []
    for r in sorted(rows, key=lambda r: -int(r["links"])):
        k = qid(r["p"])
        if k in seen or not has_cyr(r.get("pLabel")) or not has_cyr(r.get("aLabel")):
            continue
        if int(r["death"][:5].lstrip("+").split("-")[0] or 0) >= 1954 and not r["death"].startswith("-"):
            continue            # автор умер менее 70 лет назад: картина может быть под охраной
        if per_artist.get(r["a"], 0) >= 3:
            continue
        seen.add(k); per_artist[r["a"]] = per_artist.get(r["a"], 0) + 1
        y = r.get("year", "")
        res.append({"key": k, "title": r["pLabel"], "artist": r["aLabel"], "artists": creators.get(k, []), "links": int(r["links"]),
                    "year": y[:4] if y and not y.startswith("-") else "", "file": commons_file(r["img"])})
    return res[:90]


# ---------- 3. химические элементы ----------
def elements():
    rows = sparql("elements", """
SELECT ?e ?eLabel ?sym ?num WHERE {
  ?e wdt:P31 wd:Q11344; wdt:P246 ?sym; wdt:P1086 ?num .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "ru". }
}""")
    by = {}
    for r in rows:
        n = int(float(r["num"]))
        if has_cyr(r["eLabel"]) and 1 <= n <= 118:
            by[n] = {"key": qid(r["e"]), "name": r["eLabel"], "symbol": r["sym"], "num": n}
    return [by[n] for n in sorted(by)]


# ---------- 4. книги ----------
def books():
    rows = []
    for t in ("Q7725634", "Q8261"):          # литературное произведение, роман
        rows += sparql("books_" + t, """
SELECT ?b ?bLabel ?a ?aLabel ?links WHERE {
  ?b wdt:P31 wd:%s; wikibase:sitelinks ?links . FILTER(?links >= 60)
  ?b wdt:P50 ?a .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "ru". }
}""" % t)
    by = {}
    for r in rows:
        if not has_cyr(r.get("bLabel")) or not has_cyr(r.get("aLabel")):
            continue
        d = by.setdefault(qid(r["b"]), {"key": qid(r["b"]), "title": r["bLabel"], "links": int(r["links"]), "authors": []})
        if r["aLabel"] not in d["authors"]:
            d["authors"].append(r["aLabel"])
    res = [d for d in by.values() if len(d["authors"]) == 1]
    res.sort(key=lambda d: -d["links"])
    return res[:140]


# ---------- 5. фильмы: «Оскар» за лучший фильм ----------
def films():
    rows = sparql("films", """
SELECT ?f ?fLabel ?d ?dLabel ?date ?links WHERE {
  ?f wdt:P166 wd:Q102427; wdt:P57 ?d; wdt:P577 ?date; wikibase:sitelinks ?links .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "ru". }
}""")
    by = {}
    for r in rows:
        if not has_cyr(r.get("fLabel")) or not has_cyr(r.get("dLabel")):
            continue
        d = by.setdefault(qid(r["f"]), {"key": qid(r["f"]), "title": r["fLabel"], "links": int(r["links"]),
                                         "directors": [], "year": 9999})
        if r["dLabel"] not in d["directors"]:
            d["directors"].append(r["dLabel"])
        d["year"] = min(d["year"], int(r["date"][:4]))
    res = [d for d in by.values() if len(d["directors"]) == 1 and d["links"] >= 45]
    res.sort(key=lambda d: d["year"])
    return res


# ---------- 6. кураторские списки ----------
def read_list(name):
    """Строка списка: «Что искать в Wikidata | Ответ | вариант ответа | ...» (# комментарий)."""
    res = []
    for line in (HERE / "lists" / name).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split("|")]
        res.append({"search": parts[0], "answer": parts[1] if len(parts) > 1 and parts[1] else parts[0],
                    "accept": parts[2:]})
    return res


def resolve(items, need_human):
    cache_f = CACHE / "resolve.json"
    cache = json.loads(cache_f.read_text(encoding="utf-8")) if cache_f.exists() else {}
    todo = [it["search"] for it in items if it["search"] not in cache]
    for i in range(0, len(todo), 40):           # 1) точные названия статей и перенаправления, по 40 за запрос
        batch = todo[i:i + 40]
        q = json.loads(http("https://ru.wikipedia.org/w/api.php", {"action": "query", "format": "json", "redirects": 1,
                       "prop": "pageprops", "ppprop": "wikibase_item", "titles": "|".join(batch)}))["query"]
        step = {}
        for kind in ("normalized", "redirects"):
            for n in q.get(kind, []):
                step[n["from"]] = n["to"]
        item = {p["title"]: p.get("pageprops", {}).get("wikibase_item") for p in q.get("pages", {}).values()}
        for t in batch:
            cur = t
            for _ in range(4):
                cur = step.get(cur, cur)
            if item.get(cur):
                cache[t] = [item[cur]]
        time.sleep(1.5)
    for it in items:                            # 2) остальное ищем по одному, не чаще раза в 2,5 секунды
        if it["search"] in cache:
            continue
        txt = http("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "format": "json",
                   "language": "ru", "uselang": "ru", "type": "item", "limit": 5, "search": it["search"]})
        cache[it["search"]] = [h["id"] for h in json.loads(txt).get("search", [])]
        cache_f.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        time.sleep(2.5)
    cache_f.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    ids = sorted({i for it in items for i in cache[it["search"]]})
    ent_f = CACHE / "entities.json"
    ents = json.loads(ent_f.read_text(encoding="utf-8")) if ent_f.exists() else {}
    todo = [i for i in ids if i not in ents]
    for i in range(0, len(todo), 45):
        txt = http("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "format": "json",
                   "ids": "|".join(todo[i:i + 45]), "props": "claims|labels|descriptions|sitelinks", "languages": "ru"})
        for k, e in json.loads(txt)["entities"].items():
            cl = e.get("claims", {})
            def vals(p):
                r = []
                for c in cl.get(p, []):
                    v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
                    if v is not None:
                        r.append(v["id"] if isinstance(v, dict) and "id" in v else v)
                return r
            ents[k] = {"label": e.get("labels", {}).get("ru", {}).get("value", ""),
                       "desc": e.get("descriptions", {}).get("ru", {}).get("value", ""),
                       "p31": vals("P31"), "p18": [v for v in vals("P18") if isinstance(v, str)],
                       "links": len(e.get("sitelinks", {}))}
        ent_f.write_text(json.dumps(ents, ensure_ascii=False), encoding="utf-8")
        time.sleep(2)
    res = []
    for it in items:
        cands = [(i, ents[i]) for i in cache[it["search"]] if i in ents and ents[i]["p18"]]
        if need_human:
            cands = [c for c in cands if "Q5" in c[1]["p31"]]
        else:
            cands = [c for c in cands if "Q5" not in c[1]["p31"]]
        if not cands:
            print("  ! не найдено:", it["search"]); continue
        i, e = max(cands, key=lambda c: c[1]["links"])
        res.append({"key": i, "answer": it["answer"], "accept": it["accept"], "wd_label": e["label"],
                    "wd_desc": e["desc"], "file": e["p18"][0], "links": e["links"]})
    return res


def main():
    out = {}
    print("страны…");   c = countries();  print(" ", len(c))
    out["countries"] = attach_images(c, "flags", 500)
    print("картины…");  p = paintings();  print(" ", len(p))
    out["paintings"] = attach_images(p, "paintings", 960)
    print("достопримечательности…")
    out["landmarks"] = attach_images(resolve(read_list("landmarks.txt"), False), "landmarks", 960)
    print(" ", len(out["landmarks"]))
    print("портреты…")
    out["people"] = attach_images(resolve(read_list("people.txt"), True), "people", 500)
    print(" ", len(out["people"]))
    print("элементы…"); out["elements"] = elements(); print(" ", len(out["elements"]))
    print("фильмы…");   out["films"] = films();       print(" ", len(out["films"]))
    print("книги…");    out["books"] = books();       print(" ", len(out["books"]))
    dst = PROJECT / "data" / "raw_wikidata.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("готово:", dst, {k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
