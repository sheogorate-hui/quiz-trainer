#!/usr/bin/env python3
"""Скачивает пакеты с gotquestions.online и сохраняет их JSON (как есть) в папку.

Запуск: python3 -I fetch_gotquestions.py <папка_для_сырых_данных> <id> [<id> ...]
Сайт отдаёт пакет внутри HTML-страницы (Next.js payload). robots.txt запрещает
только /search, поэтому ходим строго по /pack/<id> и с паузой между запросами.
"""
import json, re, sys, time, urllib.request, pathlib

UA = "quiz-trainer-builder/0.1"

def extract_pack(html, pid):
    """На странице несколько объектов "pack" (в т.ч. соседние пакеты); берём тот, у которого наш id и есть вопросы."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html, flags=re.S)
    parts = []
    for ch in chunks:
        try:
            parts.append(json.loads('"' + ch + '"'))
        except Exception:
            pass
    s = "".join(parts)
    best = None
    for m in re.finditer(r'"pack":\{', s):
        try:
            obj, _ = json.JSONDecoder().raw_decode(s[m.end() - 1:])
        except Exception:
            continue
        if str(obj.get("id")) != str(pid):
            continue
        nq = sum(len(t.get("questions", [])) for t in obj.get("tours", []))
        if best is None or nq > best[0]:
            best = (nq, obj)
    return best[1] if best else None

def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    for pid in " ".join(sys.argv[2:]).split():
        dst = out / f"{pid}.json"
        if dst.exists():
            continue
        try:
            req = urllib.request.Request(f"https://gotquestions.online/pack/{pid}", headers={"User-Agent": UA})
            html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
            pack = extract_pack(html, pid)
            if pack is None:
                print(pid, "no pack"); 
            else:
                dst.write_text(json.dumps(pack, ensure_ascii=False), encoding="utf-8")
                nq = sum(len(t.get("questions", [])) for t in pack.get("tours", []))
                print(pid, pack.get("type"), nq, pack.get("title"), flush=True)
        except Exception as e:
            print(pid, "ERR", e, flush=True)
        time.sleep(1.0)

if __name__ == "__main__":
    main()
