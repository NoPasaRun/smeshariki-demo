"""Тема из трека -> спокойная фоновая пьеса в духе фоновой музыки Minecraft.

Шаги: Basic Pitch (аудио -> ноты) -> мелодия (верхний голос) и аккорды
-> замедление и прореживание -> fluidsynth (пианино + подложка из soundfont)
или свой синтез, если fluidsynth нет -> реверберация -> ogg.

Запуск: .venv/bin/python arrange.py <трек> [<трек> ...] --out out
Рядом с ogg кладутся MIDI: <имя>.raw.mid (всё, что услышал Basic Pitch)
и <имя>.arranged.mid (что сыграно) — их можно доправить в MuseScore/LMMS.
"""
import argparse
import os
import shutil
import subprocess
import sys

import numpy as np
import pretty_midi
import soundfile as sf
from scipy.signal import fftconvolve, butter, sosfilt

SR = 44100


# ---------- 1. Аудио -> ноты ----------

def transcribe(path):
    from basic_pitch.inference import predict
    from basic_pitch import ICASSP_2022_MODEL_PATH
    _, midi, notes = predict(path, ICASSP_2022_MODEL_PATH,
                             onset_threshold=0.5, frame_threshold=0.3,
                             minimum_note_length=80)
    # notes: (start, end, pitch, amplitude, bends)
    return midi, [(float(s), float(e), int(p), float(a)) for s, e, p, a, _ in notes]


# ---------- 2. Аранжировка ----------

def melody(notes, low, min_len, min_amp, gap):
    """Верхний голос: из нот, начавшихся почти одновременно, берём самую высокую."""
    cand = sorted((n for n in notes if n[2] >= low and n[1] - n[0] >= min_len and n[3] >= min_amp),
                  key=lambda n: n[0])
    out = []
    i = 0
    while i < len(cand):
        group = [cand[i]]
        j = i + 1
        while j < len(cand) and cand[j][0] - cand[i][0] < 0.06:
            group.append(cand[j]); j += 1
        top = max(group, key=lambda n: n[2])
        if out and top[0] - out[-1][0] < gap:      # слишком часто — пропускаем
            i = j; continue
        if out and out[-1][1] > top[0]:             # обрезаем наложение
            s, _, p, a = out[-1]; out[-1] = (s, top[0], p, a)
        out.append(top)
        i = j
    return out


# Профили тональностей Крумхансла — Кесслер: вес каждой ступени в мажоре и миноре
KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


def detect_key(notes):
    """Тоника 0..11 и лад ('major'/'minor') по длительностям звуковысотных классов."""
    w = np.zeros(12)
    for s, e, p, a in notes:
        w[p % 12] += (e - s) * a
    best = max(((np.corrcoef(w, np.roll(prof, k))[0, 1], k, mode)
                for k in range(12) for prof, mode in ((KK_MAJOR, 'major'), (KK_MINOR, 'minor'))))
    return best[1], best[2]


def parse_key(text):
    """'C', 'F#', 'Am', 'Ebm' -> (тоника, лад)."""
    t = text.strip()
    mode = 'major'
    if len(t) > 1 and t.endswith('m'):
        t, mode = t[:-1], 'minor'
    t = t[:1].upper() + t[1:]
    t = {'Db': 'C#', 'Eb': 'D#', 'Gb': 'F#', 'Ab': 'G#', 'Bb': 'A#'}.get(t, t)
    if t not in NAMES:
        raise ValueError(f'не понял тональность {text!r} (примеры: C, F#, Am, Ebm)')
    return NAMES.index(t), mode


# Смена лада от той же тоники: ступени, которыми мажор и натуральный минор отличаются (III, VI, VII)
TO_MINOR = {4: 3, 9: 8, 11: 10}
TO_MAJOR = {3: 4, 8: 9, 10: 11}


def change_mode(notes, tonic, src, dst):
    if src == dst:
        return notes
    m = TO_MINOR if dst == 'minor' else TO_MAJOR
    out = []
    for s, e, p, a in notes:
        d = (p - tonic) % 12
        out.append((s, e, p + m.get(d, d) - d, a))
    return out


def chords(notes, length, window, tonic, mode, diatonic=True):
    """Каждые window секунд — трезвучие, лучше всего покрывающее звучащие ноты.
    Кандидаты — мажорные и минорные трезвучия (при diatonic — только ступени тональности),
    уложены от основного тона в октаве 48..59; бас — основной тон октавой ниже."""
    scale = [0, 2, 4, 5, 7, 9, 11] if mode == 'major' else [0, 2, 3, 5, 7, 8, 10]
    in_key = {(tonic + d) % 12 for d in scale}
    cands = []
    for r in range(12):
        for q, iv in (('maj', (0, 4, 7)), ('min', (0, 3, 7))):
            pcs = [(r + i) % 12 for i in iv]
            if diatonic and not all(pc in in_key for pc in pcs):
                continue
            cands.append((r, pcs))
    out = []
    t = 0.0
    while t < length:
        w = np.zeros(12)
        for s, e, p, a in notes:
            ov = min(e, t + window) - max(s, t)
            if ov > 0:
                w[p % 12] += ov * a * (1.5 if p < 60 else 1.0)
        if w.sum() > 0:
            # совпавшие ноты в плюс (основной тон весомее), чужие звучащие — в минус
            def score(c):
                r, pcs = c
                return 1.3 * w[r] + w[pcs[1]] + w[pcs[2]] - 0.5 * (w.sum() - w[pcs].sum()) / 9
            r, pcs = max(cands, key=score)
            root = 48 + r
            pitches = [root, root + (pcs[1] - r) % 12, root + (pcs[2] - r) % 12]
            out.append((t, t + window, pitches))
        t += window
    # склеиваем одинаковые соседние аккорды
    merged = []
    for c in out:
        if merged and merged[-1][2] == c[2] and abs(merged[-1][1] - c[0]) < 1e-6:
            merged[-1] = (merged[-1][0], c[1], c[2])
        else:
            merged.append(c)
    return merged


# ---------- 3. Звук ----------

def piano(freq, dur, vel):
    """Мягкое «пианино/челеста»: гармоники с затуханием, верхние гаснут быстрее."""
    tail = 2.5
    n = int((dur + tail) * SR)
    t = np.arange(n) / SR
    decay = 1.2 + 2.0 * (freq / 1000)              # высокие ноты гаснут быстрее
    out = np.zeros(n)
    for h, amp in ((1, 1.0), (2, 0.35), (3, 0.12), (4, 0.06), (6, 0.02)):
        f = freq * h * (1 + 0.0004 * h * h)        # лёгкая негармоничность струны
        if f > SR / 2.2:
            break
        out += amp * np.sin(2 * np.pi * f * t) * np.exp(-t * decay * (0.7 + 0.6 * h))
    env = np.minimum(1, t / 0.008)
    rel = np.clip(1 - (t - dur) / 0.6, 0, 1)        # отпускание клавиши
    return out * env * np.where(t < dur, 1, rel) * vel


def pad(freq, dur, vel):
    """Тихая подложка: синус + немного октавы, медленная атака и спад."""
    n = int((dur + 1.5) * SR)
    t = np.arange(n) / SR
    wob = 1 + 0.002 * np.sin(2 * np.pi * 0.3 * t)
    out = np.sin(2 * np.pi * freq * t * wob) + 0.15 * np.sin(2 * np.pi * 2 * freq * t)
    env = np.minimum(1, t / 1.2) * np.clip(1 - (t - dur) / 1.5, 0, 1)
    return out * env * vel


def place(buf, sig, start):
    i = int(start * SR)
    j = min(len(buf), i + len(sig))
    if i < j:
        buf[i:j] += sig[:j - i]


def reverb(x, seconds=3.5, wet=0.4, seed=1):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t * 6.9 / seconds)
    ir = sosfilt(butter(2, 3500, 'low', fs=SR, output='sos'), ir)
    ir /= np.sqrt((ir ** 2).sum())
    w = fftconvolve(x, ir)[:len(x) + n]
    d = np.concatenate([x, np.zeros(len(w) - len(x))])
    return (1 - wet) * d + wet * w * 2.0


SOUNDFONTS = ['/usr/share/sounds/sf2/FluidR3_GM.sf2', '/usr/share/sounds/sf3/FluidR3_GM.sf3',
              '/usr/share/soundfonts/FluidR3_GM.sf2', '/usr/share/sounds/sf2/default-GM.sf2',
              '/usr/share/soundfonts/default.sf2']


def find_soundfont():
    return next((f for f in SOUNDFONTS if os.path.exists(f)), None)


def render_fluidsynth(mid, sfont, out_dir, pad_gain):
    """Играет MIDI через fluidsynth «сухо» (своя реверберация — потом), возвращает моно."""
    if pad_gain != 1.0:                       # громкость подложки и баса — правкой скоростей нажатия
        pm = pretty_midi.PrettyMIDI(mid)
        for ins in pm.instruments:
            if ins.name in ('pad', 'bass'):
                for n in ins.notes:
                    n.velocity = int(max(1, min(127, n.velocity * pad_gain)))
        mid = os.path.join(out_dir, '_tmp.mid')
        pm.write(mid)
    wav = os.path.join(out_dir, '_tmp.wav')
    subprocess.run(['fluidsynth', '-ni', '-q', '-R', '0', '-C', '0', '-g', '0.6', '-r', str(SR),
                    '-F', wav, sfont, mid], check=True)
    x, sr = sf.read(wav, always_2d=True)
    os.remove(wav)
    if mid.endswith('_tmp.mid'):
        os.remove(mid)
    if sr != SR:
        raise RuntimeError(f'fluidsynth выдал {sr} Гц вместо {SR}')
    return x.mean(axis=1)


def hz(p):
    return 440.0 * 2 ** ((p - 69) / 12)


# ---------- сборка ----------

def arrange(path, out_dir, a):
    name = os.path.splitext(os.path.basename(path))[0] + a.suffix
    print(f'[{name}] распознаю ноты…', flush=True)
    raw_midi, notes = transcribe(path)
    if not notes:
        print(f'[{name}] нот не найдено, пропускаю'); return
    raw_midi.write(os.path.join(out_dir, name + '.raw.mid'))

    length = max(e for _, e, _, _ in notes)
    if a.max_seconds:
        notes = [n for n in notes if n[0] < a.max_seconds]
        length = min(length, a.max_seconds)

    tonic, mode = parse_key(a.key) if a.key else detect_key(notes)
    want = mode if a.mode == 'auto' else a.mode
    notes = change_mode(notes, tonic, mode, want)
    print(f'[{name}] тональность: {NAMES[tonic]} {"мажор" if mode == "major" else "минор"}'
          + ('' if want == mode else f' -> {NAMES[tonic]} {"мажор" if want == "major" else "минор"}'), flush=True)
    mel = melody(notes, a.low, 0.09, a.min_amp, a.gap)
    chs = chords(notes, length, a.window, tonic, want, a.diatonic)
    k = a.slow
    mel = [(s * k, e * k, p + 12 * a.octave, v) for s, e, p, v in mel]
    chs = [(s * k, e * k, ps) for s, e, ps in chs]
    total = length * k
    print(f'[{name}] нот: {len(notes)}, в мелодии: {len(mel)}, аккордов: {len(chs)}, '
          f'длина {total:.0f} с', flush=True)

    # MIDI того, что сыграно
    pm = pretty_midi.PrettyMIDI(initial_tempo=60)
    pi = pretty_midi.Instrument(program=0, name='melody')
    for s, e, p, v in mel:
        pi.notes.append(pretty_midi.Note(int(40 + 50 * min(v, 1)), p, s, max(e, s + 0.1)))
    pp = pretty_midi.Instrument(program=89, name='pad')
    for s, e, ps in chs:
        for p in ps:
            pp.notes.append(pretty_midi.Note(35, p, s, e))
    pb = pretty_midi.Instrument(program=0, name='bass')   # мягкий бас в начале аккорда
    for s, e, ps in chs:
        pb.notes.append(pretty_midi.Note(30, ps[0] - 12, s, s + 0.8))
    pm.instruments += [pi]
    if a.chords:
        pm.instruments += [pp, pb]
    mid = os.path.join(out_dir, name + '.arranged.mid')
    pm.write(mid)

    sfont = a.sf or find_soundfont()
    if a.engine == 'fluidsynth' or (a.engine == 'auto' and sfont and shutil.which('fluidsynth')):
        if not sfont:
            raise RuntimeError('не найден soundfont: sudo apt install fluid-soundfont-gm или --sf <файл.sf2>')
        print(f'[{name}] играю через fluidsynth: {sfont}', flush=True)
        buf = render_fluidsynth(mid, sfont, out_dir, a.pad_gain)
    else:
        print(f'[{name}] играю своим синтезом', flush=True)
        buf = np.zeros(int((total + 4) * SR))
        for s, e, p, v in mel:
            place(buf, piano(hz(p), max(e - s, 0.15), 0.25 + 0.35 * min(v, 1)), s)
        if a.chords:
            for s, e, ps in chs:
                for p in ps:
                    place(buf, pad(hz(p), e - s, 0.05), s)
                place(buf, piano(hz(ps[0] - 12), 0.8, 0.10), s)
    buf = reverb(buf, wet=a.wet)
    buf = sosfilt(butter(1, 6000, 'low', fs=SR, output='sos'), buf)  # без «звона»
    buf /= max(1e-9, np.abs(buf).max()) / 0.8
    nz = np.nonzero(np.abs(buf) > 1e-4)[0]
    buf = buf[: (nz[-1] + SR // 2) if len(nz) else len(buf)]

    wav = os.path.join(out_dir, name + '.wav')
    ogg = os.path.join(out_dir, name + '.ogg')
    sf.write(wav, buf.astype(np.float32), SR)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-ac', '1',
                    '-c:a', 'libvorbis', '-q:a', '5', ogg], check=True)
    os.remove(wav)
    print(f'[{name}] готово: {ogg}', flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('tracks', nargs='+')
    ap.add_argument('--out', default='out')
    ap.add_argument('--slow', type=float, default=1.7, help='во сколько раз медленнее (1.7)')
    ap.add_argument('--gap', type=float, default=0.18,
                    help='мин. расстояние между нотами мелодии в исходном темпе, с (0.18); больше — реже')
    ap.add_argument('--low', type=int, default=57, help='ниже этой ноты мелодию не ищем (57 = A3)')
    ap.add_argument('--min-amp', type=float, default=0.3, help='тише этого ноты мелодии отбрасываются')
    ap.add_argument('--octave', type=int, default=0, help='сдвиг мелодии на октавы (+1 выше)')
    ap.add_argument('--window', type=float, default=2.0, help='длина аккорда в исходном темпе, с')
    ap.add_argument('--wet', type=float, default=0.4, help='доля реверберации 0..1')
    ap.add_argument('--engine', choices=['auto', 'fluidsynth', 'synth'], default='auto',
                    help='чем играть: fluidsynth + soundfont (если есть) или свой синтез')
    ap.add_argument('--sf', help='свой soundfont .sf2/.sf3 (по умолчанию FluidR3_GM)')
    ap.add_argument('--pad-gain', type=float, default=1.0, help='громкость подложки и баса для fluidsynth (1.0)')
    ap.add_argument('--mode', choices=['auto', 'major', 'minor'], default='auto',
                    help='лад: auto — как в оригинале, major/minor — перевести в мажор/минор от той же тоники')
    ap.add_argument('--key', help='тональность оригинала вместо определения: C, F#, Am, Ebm…')
    ap.add_argument('--chromatic', dest='diatonic', action='store_false',
                    help='аккорды любых ступеней, а не только из тональности')
    ap.add_argument('--suffix', default='', help='добавить к имени выходных файлов')
    ap.add_argument('--no-chords', dest='chords', action='store_false', help='только мелодия')
    ap.add_argument('--max-seconds', type=float, default=0, help='взять только начало трека, с')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for t in a.tracks:
        try:
            arrange(t, a.out, a)
        except Exception as ex:  # один плохой трек не роняет остальные
            print(f'[{t}] ошибка: {ex}', file=sys.stderr)


if __name__ == '__main__':
    main()
