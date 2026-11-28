#!/usr/bin/env python3
"""Подготовка треков к дообучению MusicGen (см. README.md рядом).

Шаг 1:  python3 prepare.py <папка с треками>
        Создаёт <папка с треками>/captions.csv — по строке на трек. Впишите в колонку description,
        что звучит (настроение, темп, инструменты), по-английски: MusicGen понимает только английский.
Шаг 2:  python3 prepare.py <папка с треками> --out dataset [--seconds 15] [--style "smeshariki style"]
        Режет каждый трек на куски по --seconds секунд (моно, 32 кГц, wav), кладёт в папку --out
        вместе с metadata.csv (file_name, description) и упаковывает в dataset.zip для Google Диска.

Нужен ffmpeg. Хвост короче половины куска отбрасывается.
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys

AUDIO = (".mp3", ".ogg", ".wav", ".flac", ".m4a", ".opus")
RATE = 32000  # частота MusicGen


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def tracks(folder):
    return sorted(f for f in os.listdir(folder) if f.lower().endswith(AUDIO))


def write_template(folder, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["track", "description"])
        for t in tracks(folder):
            w.writerow([t, ""])
    print(f"Создан {path}: впишите описания (по-английски) и запустите снова с --out dataset")


def read_captions(path):
    with open(path, newline="", encoding="utf-8") as f:
        return {row["track"]: row["description"].strip() for row in csv.DictReader(f)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="папка с треками")
    ap.add_argument("--out", help="куда сложить нарезку (без него — только заготовка captions.csv)")
    ap.add_argument("--seconds", type=float, default=15.0, help="длина куска, 5–30 с")
    ap.add_argument("--style", default="", help="слова, которые добавятся в начало каждого описания, например 'smeshariki style'")
    a = ap.parse_args()

    captions_path = os.path.join(a.folder, "captions.csv")
    if not os.path.exists(captions_path):
        write_template(a.folder, captions_path)
        return
    if not a.out:
        print(f"{captions_path} уже есть. Для нарезки добавьте --out dataset")
        return
    if not 5 <= a.seconds <= 30:
        sys.exit("--seconds должно быть от 5 до 30")

    captions = read_captions(captions_path)
    os.makedirs(a.out, exist_ok=True)
    rows, empty = [], []
    for t in tracks(a.folder):
        desc = captions.get(t, "")
        if not desc:
            empty.append(t)
        desc = ", ".join(x for x in (a.style.strip(), desc) if x) or "instrumental track"
        src = os.path.join(a.folder, t)
        total = duration(src)
        base = os.path.splitext(t)[0].replace(" ", "_")
        start, n = 0.0, 0
        while total - start >= a.seconds / 2:
            name = f"{base}_{n:03d}.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-t", str(a.seconds), "-i", src,
                            "-ac", "1", "-ar", str(RATE), os.path.join(a.out, name)], check=True)
            rows.append((name, desc))
            start += a.seconds
            n += 1
        print(f"{t}: {n} кусков")
    with open(os.path.join(a.out, "metadata.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file_name", "description"])
        w.writerows(rows)
    archive = shutil.make_archive(os.path.abspath(a.out), "zip", a.out)
    print(f"Всего кусков: {len(rows)}, минут: {len(rows) * a.seconds / 60:.1f}. Архив: {archive}")
    if empty:
        print("Без описания (взято общее):", ", ".join(empty))


if __name__ == "__main__":
    main()
