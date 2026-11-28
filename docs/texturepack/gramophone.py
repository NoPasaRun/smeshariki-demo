#!/usr/bin/env python3
"""Граммофон вместо проигрывателя (смотрит по facing из WorldMod) и иконка пака SmesharikiTexturePack.

    python3 gramophone.py ~/.minecraft/resourcepacks/SmesharikiTexturePack

Пишет модель assets/minecraft/models/block/jukebox.json (корпус — полный блок, чтобы
соседние грани не пропадали; пластинка, тонарм и труба сверху), текстуры
assets/smeshariki/textures/block/gramophone_*.png и pack.png.
"""
import json, math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter

root = os.path.expanduser(sys.argv[1])
tex_dir = os.path.join(root, "assets/smeshariki/textures/block")
model_dir = os.path.join(root, "assets/minecraft/models/block")
os.makedirs(tex_dir, exist_ok=True)
os.makedirs(model_dir, exist_ok=True)
rnd = random.Random(7)


def save(img, name):
    img.save(os.path.join(tex_dir, name + ".png"))


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))


# ---------- дерево ----------
WOOD = [(74, 36, 22), (98, 50, 28), (122, 64, 34), (146, 80, 42), (168, 98, 54)]


def wood_pixel(x, y, base=2):
    grain = math.sin(y * 1.7 + math.sin(x * 0.35) * 1.4) * 0.8 + rnd.uniform(-0.5, 0.5)
    i = max(0, min(4, base + int(round(grain))))
    return WOOD[i]


def wood(w=16, h=16, base=2):
    img = Image.new("RGBA", (w, h))
    for y in range(h):
        for x in range(w):
            img.putpixel((x, y), wood_pixel(x, y, base) + (255,))
    return img


GOLD = [(110, 70, 12), (170, 116, 26), (214, 160, 44), (246, 206, 88), (255, 240, 170)]


def panel_side(daisy=False):
    """Бок корпуса 12×8: рисуется в области x 2..13, y 4..11 (uv [2, 4, 14, 12])."""
    img = wood(base=2)
    for x in range(2, 14):
        img.putpixel((x, 4), WOOD[4] + (255,))   # карниз
        img.putpixel((x, 11), WOOD[0] + (255,))  # плинтус
    # утопленная филёнка: тень сверху-слева, свет снизу-справа
    for x in range(3, 13):
        img.putpixel((x, 5), WOOD[0] + (255,))
        img.putpixel((x, 10), WOOD[4] + (255,))
    for y in range(5, 11):
        img.putpixel((3, y), WOOD[0] + (255,))
        img.putpixel((12, y), WOOD[4] + (255,))
    for y in range(6, 10):
        for x in range(4, 12):
            img.putpixel((x, y), wood_pixel(x, y, 1) + (255,))
    for (x, y) in [(2, 4), (13, 4), (2, 11), (13, 11)]:
        img.putpixel((x, y), GOLD[2] + (255,))
    if daisy:
        cx, cy = 7.5, 7.5
        for y in range(6, 10):
            for x in range(4, 12):
                r = math.hypot(x - cx, y - cy)
                a = math.atan2(y - cy, x - cx)
                if r < 1:
                    img.putpixel((x, y), GOLD[3] + (255,))
                elif r < 1.6 + 1.2 * abs(math.cos(a * 2)):
                    img.putpixel((x, y), (250, 248, 236, 255))
    return img


save(panel_side(), "gramophone_side")
save(panel_side(daisy=True), "gramophone_front")

top = wood(base=3)
for i in range(2, 14):  # крышка 12×12: uv [2, 2, 14, 14]
    for p in [(i, 2), (2, i)]:
        top.putpixel(p, WOOD[4] + (255,))
    for p in [(i, 13), (13, i)]:
        top.putpixel(p, WOOD[1] + (255,))
save(top, "gramophone_top")
save(wood(base=1), "gramophone_bottom")

# ---------- пластинка на диске ----------
rec = Image.new("RGBA", (16, 16))
for y in range(16):
    for x in range(16):
        r = math.hypot(x - 7.5, y - 7.5)
        if r > 7.6:
            c = (120, 24, 34)  # бархат диска по краю
        elif r < 1.0:
            c = (230, 230, 230)
        elif r < 2.6:
            c = (236, 92, 152) if (x + y) % 3 else (252, 150, 196)  # розовая этикетка (цвет Нюши)
        else:
            c = (22, 22, 28) if int(r * 2) % 2 else (40, 40, 50)
            if 3 < r < 6.5 and (x - y) in (-1, 0):
                c = (92, 92, 110)  # блик
        rec.putpixel((x, y), c + (255,))
save(rec, "gramophone_record")

# ---------- латунь ----------
brass = Image.new("RGBA", (16, 16))
for y in range(16):
    for x in range(16):
        t = 0.5 + 0.5 * math.sin(x / 15 * math.pi)
        i = min(4, int(t * 4 + rnd.uniform(-0.3, 0.3) + 0.3))
        brass.putpixel((x, y), GOLD[max(0, i)] + (255,))
save(brass, "gramophone_brass")

# ---------- раструб изнутри ----------
mouth = Image.new("RGBA", (16, 16))
for y in range(16):
    for x in range(16):
        r = max(abs(x - 7.5), abs(y - 7.5))
        if r > 6.6:
            c = GOLD[4] if (x + y) % 2 else GOLD[3]
        elif r > 5.6:
            c = GOLD[1]
        else:
            c = mix((30, 18, 6), GOLD[1], r / 5.6)
        mouth.putpixel((x, y), c + (255,))
save(mouth, "gramophone_mouth")

# ---------- модель ----------
T = "smeshariki:block/gramophone_"


def faces(all_tex, **over):
    f = {}
    for side in ("north", "south", "east", "west", "up", "down"):
        f[side] = {"texture": over.get(side, all_tex)}
    return f


SIDE_UV = [2, 4, 14, 12]
elements = [
    {"name": "корпус", "from": [2, 0, 2], "to": [14, 8, 14],
     "faces": {"north": {"texture": "#front", "uv": SIDE_UV},
               "south": {"texture": "#side", "uv": SIDE_UV},
               "east": {"texture": "#side", "uv": SIDE_UV},
               "west": {"texture": "#side", "uv": SIDE_UV},
               "up": {"texture": "#top", "uv": [2, 2, 14, 14]},
               "down": {"texture": "#bottom", "uv": [2, 2, 14, 14], "cullface": "down"}}},
    {"name": "пластинка", "from": [3, 8, 3], "to": [13, 9, 13],
     "faces": {"up": {"texture": "#record"},
               **{s: {"texture": "#record", "uv": [0, 7, 16, 8]} for s in ("north", "south", "east", "west")}}},
    {"name": "ось", "from": [7.5, 9, 7.5], "to": [8.5, 10, 8.5], "faces": faces("#brass")},
    {"name": "ручка: вал", "from": [14, 4, 7.25], "to": [15.5, 5.5, 8.75], "faces": faces("#brass")},
    {"name": "ручка: колено", "from": [15.5, 1.5, 7.5], "to": [16.5, 5.5, 8.5], "faces": faces("#brass")},
    {"name": "ручка: рукоять", "from": [16.5, 1.5, 7.25], "to": [18, 2.75, 8.75], "faces": faces("#wood")},
    {"name": "тонарм: стойка", "from": [6.75, 8, 11], "to": [9.25, 11, 13.5], "faces": faces("#brass")},
]


def rotate(v, ax, ay):
    """Поворот как у игры (Matrix4f.rotationZYX при z = 0): сначала X, потом Y."""
    x, y, z = v
    a, b = math.radians(ax), math.radians(ay)
    y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
    x, z = x * math.cos(b) + z * math.sin(b), -x * math.sin(b) + z * math.cos(b)
    return x, y, z


# Труба — цепочка сегментов от верха стойки: каждый наклонён к пластинке сильнее прежнего
# и повёрнут вбок, поэтому труба загибается и закручивается. Сегмент стоит вдоль своей оси Y,
# поворачивается вокруг своего начала, следующий начинается у его конца (с нахлёстом).
horn = [  # (ширина, длина, наклон к северу, поворот вбок)
    (1.4, 3.0, 12, 0), (1.9, 3.0, 24, 12), (2.6, 2.5, 36, 24), (3.6, 2.0, 46, 36),
    (5.2, 1.6, 54, 46), (7.6, 1.2, 60, 54), (10.0, 0.6, 64, 60),
]
px_, py_, pz_ = 8.0, 11.0, 12.25
for i, (w, length, tilt, turn) in enumerate(horn):
    h = w / 2
    last = i == len(horn) - 1
    elements.append({
        "name": "труба %d" % (i + 1),
        "from": [px_ - h, py_, pz_ - h], "to": [px_ + h, py_ + length, pz_ + h],
        "rotation": {"origin": [px_, py_, pz_], "x": -tilt, "y": turn, "z": 0},
        "faces": faces("#brass", up="#mouth" if last else "#brass"),
    })
    dx, dy, dz = rotate((0, length * 0.85, 0), -tilt, turn)
    px_, py_, pz_ = px_ + dx, py_ + dy, pz_ + dz

# Игра отвергает модель, если from/to (до поворота) вне -16..32.
for el in elements:
    for c in el["from"] + el["to"]:
        assert -16 <= c <= 32, (el["name"], el["from"], el["to"])

model = {
    "parent": "minecraft:block/block",
    "ambientocclusion": True,
    "textures": {
        "particle": T + "side", "front": T + "front", "side": T + "side", "top": T + "top",
        "bottom": T + "bottom", "record": T + "record", "brass": T + "brass", "mouth": T + "mouth",
        "wood": T + "bottom",
    },
    "elements": elements,
    "display": {
        "gui": {"rotation": [30, 225, 0], "translation": [0, -1.5, 0], "scale": [0.55, 0.55, 0.55]},
        "ground": {"rotation": [0, 0, 0], "translation": [0, 1, 0], "scale": [0.2, 0.2, 0.2]},
        "fixed": {"rotation": [0, 0, 0], "translation": [0, -3, 0], "scale": [0.38, 0.38, 0.38]},
        "thirdperson_righthand": {"rotation": [75, 45, 0], "translation": [0, 1.5, 0], "scale": [0.28, 0.28, 0.28]},
        "thirdperson_lefthand": {"rotation": [75, 45, 0], "translation": [0, 1.5, 0], "scale": [0.28, 0.28, 0.28]},
        "firstperson_righthand": {"rotation": [0, 45, 0], "translation": [0, -1, 0], "scale": [0.3, 0.3, 0.3]},
        "firstperson_lefthand": {"rotation": [0, 225, 0], "translation": [0, -1, 0], "scale": [0.3, 0.3, 0.3]},
    },
}
with open(os.path.join(model_dir, "jukebox.json"), "w", encoding="utf-8") as f:
    json.dump(model, f, ensure_ascii=False, indent=1)

# Направление: свойство facing у проигрывателя добавляет WorldMod (JukeboxFacingMixin); модель смотрит на север.
states_dir = os.path.join(root, "assets/minecraft/blockstates")
os.makedirs(states_dir, exist_ok=True)
with open(os.path.join(states_dir, "jukebox.json"), "w", encoding="utf-8") as f:
    json.dump({"variants": {"facing=%s" % d: dict({"model": "minecraft:block/jukebox"}, **({"y": y} if y else {}))
                            for d, y in (("north", 0), ("east", 90), ("south", 180), ("west", 270))}}, f, indent=1)

# ---------- иконка пака: пластинка-ромашка и ноты ----------
S = 512
icon = Image.new("RGBA", (S, S))
px = icon.load()
for y in range(S):
    for x in range(S):
        r = math.hypot(x - S * 0.5, y - S * 0.45) / (S * 0.75)
        px[x, y] = mix((120, 214, 255), (52, 92, 210), min(1, r)) + (255,)
d = ImageDraw.Draw(icon)
# лучи
for k in range(16):
    a0 = k * math.tau / 16
    if k % 2:
        continue
    pts = [(S / 2, S / 2)] + [(S / 2 + 700 * math.cos(a), S / 2 + 700 * math.sin(a)) for a in (a0, a0 + math.tau / 16)]
    d.polygon(pts, fill=(255, 255, 255, 28))
cx = cy = S / 2
# лепестки
for k in range(12):
    a = k * math.tau / 12
    petal = Image.new("RGBA", (S, S))
    pd = ImageDraw.Draw(petal)
    pd.ellipse([cx - 46, cy - 236, cx + 46, cy - 90], fill=(255, 255, 250, 255), outline=(206, 200, 214, 255), width=6)
    icon.alpha_composite(petal.rotate(math.degrees(a), center=(cx, cy), resample=Image.BICUBIC))
d = ImageDraw.Draw(icon)
# пластинка
d.ellipse([cx - 140, cy - 140, cx + 140, cy + 140], fill=(24, 24, 32, 255), outline=(10, 10, 14, 255), width=6)
for rr in range(62, 136, 12):
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(52, 52, 66, 255), width=3)
d.arc([cx - 120, cy - 120, cx + 120, cy + 120], 200, 250, fill=(150, 150, 175, 255), width=8)
d.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=(255, 205, 40, 255), outline=(220, 150, 20, 255), width=6)
d.ellipse([cx - 32, cy - 32, cx + 32, cy + 32], fill=(240, 100, 160, 255))
d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=(250, 250, 250, 255))


def note(x, y, s, col, double=False):
    w = 3.2 * s
    d.ellipse([x - 9 * s, y - 6 * s, x + 9 * s, y + 6 * s], fill=col)
    d.rectangle([x + 9 * s - w, y - 44 * s, x + 9 * s, y], fill=col)
    if double:
        x2 = x + 34 * s
        d.ellipse([x2 - 9 * s, y - 6 * s, x2 + 9 * s, y + 6 * s], fill=col)
        d.rectangle([x2 + 9 * s - w, y - 44 * s, x2 + 9 * s, y], fill=col)
        d.polygon([(x + 9 * s - w, y - 44 * s), (x2 + 9 * s, y - 44 * s), (x2 + 9 * s, y - 34 * s), (x + 9 * s - w, y - 34 * s)], fill=col)
    else:
        d.polygon([(x + 9 * s, y - 44 * s), (x + 24 * s, y - 30 * s), (x + 22 * s, y - 24 * s), (x + 9 * s, y - 34 * s)], fill=col)


for (x, y, s, col, dbl) in [(70, 120, 1.9, (255, 92, 150, 255), True), (420, 96, 1.6, (255, 220, 60, 255), False),
                            (430, 440, 2.0, (130, 255, 160, 255), True), (78, 440, 1.5, (255, 150, 40, 255), False)]:
    shadow = Image.new("RGBA", (S, S))
    note_d = d
    d = ImageDraw.Draw(shadow)
    note(x + 6, y + 6, s, (20, 30, 90, 110), dbl)
    icon.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3)))
    d = note_d
    note(x, y, s, col, dbl)

icon.resize((256, 256), Image.LANCZOS).save(os.path.join(root, "pack.png"))
print("ok", root)
