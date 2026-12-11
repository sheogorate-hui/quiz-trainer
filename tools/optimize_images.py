#!/usr/bin/env python3
"""Сжимает скачанные картинки (macOS, утилита sips): до 800 px по длинной стороне, JPEG качество 60.

Запуск: python3 -I optimize_images.py <папка_проекта>
Флаги не трогаем: это маленькие PNG. Уже сжатые файлы помнит img/.optimized, повторно не пережимает.
"""
import pathlib, subprocess, sys

PROJECT = pathlib.Path(sys.argv[1]).resolve()
done_f = PROJECT / "img" / ".optimized"
done = set(done_f.read_text(encoding="utf-8").split("\n")) if done_f.exists() else set()
before = after = 0
for folder in ("paintings", "landmarks", "people"):
    for f in sorted((PROJECT / "img" / folder).glob("*")):
        rel = str(f.relative_to(PROJECT))
        if rel in done or f.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        head = f.read_bytes()[:4]
        size = f.stat().st_size
        if head[:2] == b"\xff\xd8" or (head.startswith(b"\x89PNG") and size > 250_000):
            out = f.with_suffix(".jpg")
            r = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "60", "-Z", "800", str(f), "--out", str(out)],
                               capture_output=True)
            if r.returncode == 0 and out.exists() and out != f:
                f.unlink()
            rel = str(out.relative_to(PROJECT)); f = out
        before += size; after += f.stat().st_size
        done.add(rel)
done_f.write_text("\n".join(sorted(x for x in done if x)), encoding="utf-8")
print(f"было {before / 1e6:.1f} МБ, стало {after / 1e6:.1f} МБ")
