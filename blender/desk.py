"""桌上的東西：書、考卷、杯子、瓶子、面紙、電腦、電話、檔案夾、計算機。學校、銀行、辦公室共用。
每一件都做在原點，底貼著桌面；人坐在 -y 那邊，東西的正面朝 -y。紙上、螢幕上都不放字，只有灰灰的線，字後製才貼。"""
import math
import random

import bpy
import numpy as np
from mathutils import Quaternion, Vector

import kit
import rooms
import things
from kit import box, group, lathe, loft, new, put, rod, slab, surface, tube
from things import M, TAU, Wave, plastic, sheet

# 書皮、筆記本的顏色：舊舊的，沒有一本是全新的
BOOK = ("#5b7a86", "#a86b4c", "#c2b07a", "#6f7f5c", "#8a5560", "#b9b3a4", "#4f5f78", "#c08f6a", "#7d8f99", "#96a07a", "#d0c8b4", "#6a5a72")


def bent(name, pts, r, mat, R=0.05, n=6):
    """直直的管子，轉角才彎（桌腳、椅腳、把手）"""
    P = [Vector(p) for p in pts]
    out = [P[0]]
    for a, b, c in zip(P[:-2], P[1:-1], P[2:]):
        u, v = a - b, c - b
        k = min(R, u.length * 0.49, v.length * 0.49)
        s, e = b + u.normalized() * k, b + v.normalized() * k
        out += [s * (1 - t) ** 2 + b * 2 * t * (1 - t) + e * t * t for t in np.linspace(0, 1, n)]
    out.append(P[-1])
    return tube(name, [tuple(p) for p in out], r, mat, smooth=False)


# ---------- 紙 ----------
def print_image(name, kind="課本", w=420, h=594, seed=1, dark=0.3):
    """印在紙上的東西：一行一行像字、但不是字的筆劃，幾個空格子。看得出是課本、考卷、表格，可是一個真的字都沒有。
    寫過的考卷多了藍筆，改過的再多了紅筆，改到一半的只有前面有紅筆、還沒打分數。位置都用一張 420×594 的紙在算，畫的時候放大 Z 倍"""
    key = f"印刷 {name}"
    if key in bpy.data.images:
        return bpy.data.images[key]
    Z = 3.4
    g, q = np.random.default_rng(seed), random.Random(seed)
    W, H, n = round(w * Z), round(h * Z), lambda v: max(0, round(v * Z))
    a, ink, pen = np.ones((H, W), np.float32), np.zeros((H, W), np.float32), np.ones((H, W, 3), np.float32)
    m = w * 0.09

    def bar(x0, x1, y0, y1, d):
        a[n(y0):n(y1), n(x0):n(x1)] = 1 - d

    def words(x0, x1, y, k=6.6, t=2):
        x, left = x0, q.randint(4, 12)
        while x < x1 - k:
            if left:
                kit.glyph(ink, n(x), n(y), n(k), t, q)
            x, left = x + k * 1.07, left - 1 if left else q.randint(3, 11)      # 空一格的地方是標點

    def stroke(P, color, t=3):
        """一筆畫過去"""
        for (x0, y0), (x1, y1) in zip(P[:-1], P[1:]):
            c = np.linspace(0, 1, int(math.hypot(x1 - x0, y1 - y0) * Z * 1.5) + 2)
            X, Y = ((x0 + (x1 - x0) * c) * Z).astype(int), ((y0 + (y1 - y0) * c) * Z).astype(int)
            for i in range(t):
                for j in range(t):
                    pen[np.clip(Y + i, 0, H - 1), np.clip(X + j, 0, W - 1)] = color

    def hand(x, y, L, k=8, color=(0.2, 0.25, 0.5)):
        """手寫的字：大小不一、歪歪的，認不出寫什麼"""
        end = x + L
        while x < end:
            for _ in range(q.randint(2, 4)):
                x0, y0 = x + q.uniform(-0.05, 0.5) * k, y + q.uniform(0, 0.8) * k
                stroke([(x0, y0), (x0 + q.uniform(-0.1, 0.55) * k, y0 + q.uniform(-0.1, 0.6) * k)] + ([(x0 + q.uniform(-0.3, 0.4) * k, y0 + q.uniform(0.2, 0.8) * k)] if q.random() < 0.4 else []), color, 2)
            x += k * q.uniform(0.85, 1.15)

    if kind == "課本":
        y = h * 0.1
        words(m, w * g.uniform(0.4, 0.6), y - 2, 11, 4)
        y += 34
        while y < h * 0.9:
            if g.random() < 0.14 and y < h * 0.62:                 # 一張圖
                hh = h * g.uniform(0.14, 0.22)
                x = m if g.random() < 0.5 else w * 0.45
                bar(x, x + w * 0.44, y, y + hh, dark * g.uniform(0.45, 0.8))
                y += hh + 18
                continue
            words(m, w * g.uniform(0.7, 0.92), y - 1.5, 7.4)
            y += 13 if g.random() < 0.85 else 25
    elif "考卷" in kind:
        words(w * 0.3, w * 0.7, h * 0.045, 11, 4)
        y, red, blue = h * 0.12, (0.72, 0.13, 0.12), (0.2, 0.25, 0.5)
        while y < h * 0.93:
            for x0, x1 in ((m, w * 0.48), (w * 0.53, w - m)):
                words(x0, x1 - 6, y - 1.5)
                if g.random() < 0.7:
                    e = x0 + (x1 - x0) * g.uniform(0.35, 0.8)
                    words(x0 + 14, e, y + 10.5)
                    if kind != "考卷" and e < x1 - 40 and q.random() < 0.8:       # 填空的地方有寫
                        bar(e + 4, x1 - 8, y + 19, y + 19.6, dark * 1.6)
                        hand(e + 7, y + 9.5, q.uniform(0.35, 0.95) * (x1 - e - 26), color=blue)
                if (kind == "改過的考卷" or kind == "改到一半的考卷" and x0 == m and y < h * 0.62) and q.random() < 0.92:
                    c = q.uniform(0.85, 1.25)
                    if q.random() < 0.8:                          # 打勾
                        stroke([(x0 - 9, y + 3), (x0 - 5 * c, y + 9 * c), (x0 + 9 * c, y - 8 * c)], red)
                    else:                                         # 錯的畫一撇，旁邊寫幾個字
                        stroke([(x0 + 9, y - 6 * c), (x0 - 7, y + 10 * c)], red)
                        hand(x0 + 0.45 * (x1 - x0), y - 7, q.uniform(18, 40), 7, red)
            y += int(g.integers(26, 44))
        bar(w * 0.505, w * 0.505 + 0.8, h * 0.1, h * 0.94, dark * 1.6)
        if kind != "考卷":                                        # 班級座號姓名那一欄
            bar(w * 0.09, w * 0.27, h * 0.083, h * 0.083 + 0.8, dark * 1.6)
            hand(w * 0.11, h * 0.063, w * 0.12, 9, blue)
        if kind == "改過的考卷":                                  # 分數：圈起來，底下畫兩條
            x, y = w * 0.8, h * 0.05
            hand(x - 12, y - 9, 22, 17, red)
            stroke([(x - 20, y + 14), (x + 24, y + 11)], red)
            stroke([(x - 16, y + 18), (x + 20, y + 15.5)], red)
    elif kind == "表格":
        ys = np.linspace(h * 0.14, h * 0.9, 13)
        for y in ys:
            bar(m, w - m, y, y + 1, dark * 1.5)
        for x in (m, w * 0.3, w * 0.62, w - m - 1):
            bar(x, x + 1, ys[0], ys[-1], dark * 1.5)
        for y in ys[:-1]:
            words(m + 8, w * g.uniform(0.2, 0.28), y + 14, 8)
        words(w * 0.32, w * 0.68, h * 0.065, 11, 4)
    elif kind == "報紙":
        bar(m / 2, w * 0.62, h * 0.03, h * 0.03 + 26, dark * 1.2)
        cols = np.linspace(m / 2, w - m / 2, 6)
        for x0, x1 in zip(cols[:-1], cols[1:]):
            y = h * 0.1
            while y < h * 0.96:
                if g.random() < 0.05:                             # 一塊照片
                    hh = h * g.uniform(0.08, 0.16)
                    bar(x0 + 3, x1 - 3, y, y + hh, dark * g.uniform(0.8, 1.3))
                    y += hh + 8
                elif g.random() < 0.05:                           # 標題
                    words(x0 + 3, x1 - g.integers(5, 30), y, 10, 5)
                    y += 18
                else:
                    words(x0 + 3, x1 - g.integers(3, 8), y, 4.7, 1)
                    y += 7
    elif kind in ("橫線", "筆記"):
        for i, y in enumerate(range(int(h * 0.1), int(h * 0.95), 22)):
            bar(m / 2, w - m / 2, y, y + 0.6, dark * 1.2)
            if kind == "筆記" and 0 < i < 15 and i not in (1, 7):      # 抄到一半的筆記，有的行空著、有的行只寫一半
                hand(m * (0.8 if i % 5 else 1.3), y - 15, w * q.choice((0.35, 0.6, 0.72, 0.78)), 12, (0.22, 0.23, 0.27))
    a *= 1 - min(0.9, dark * 2.1) * ink
    px = np.ones((H, W, 4), dtype=np.float32)
    px[..., :3] = a[..., None] * pen
    for ax in (0, 1):                                           # 墨水會暈開一點點
        px = (np.roll(px, 1, ax) + px * 2 + np.roll(px, -1, ax)) / 4
    im = bpy.data.images.new(key, W, H)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(px[::-1].ravel())
    im.pack()
    return im


def paper(kind=None, color="#d9d6cd", seed=1, dark=0.3):
    """紙。kind 是印了什麼（課本、考卷、寫過的考卷、改到一半的考卷、改過的考卷、表格、橫線、筆記、報紙），不寫就是白紙"""
    name = f"紙 {color} {kind}{seed}"
    if name in kit.MATS:
        return kit.MATS[name]

    def ink(N, vec, c):
        if not kind:
            return c
        t = N.add("ShaderNodeTexImage", image=print_image(f"{kind}{seed}", kind, seed=seed, dark=dark))
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], t.inputs[0])
        return N.mix(1.0, c, t.outputs[0], "MULTIPLY")
    return surface(name, color, "Paper001", 0.3, detail=0.5, rough=(0.75, 0.9), bump=0.0002, extra=ink)


def lie(seed=1, curl=0.006, z=0.0004):
    """一張紙攤在桌上，(u, v) 那一點離桌面多高：邊角翹一點，中間不會完全平"""
    a = Wave(seed, lo=0.4, hi=1.6)
    c = [random.Random(seed * 7 + i).uniform(0.2, 1) * curl for i in range(4)]
    return lambda u, v: z + c[0] * max(0, u + v - 1.4) ** 2 * 6 + c[1] * max(0, u - v - 0.4) ** 2 * 6 + c[2] * max(0, v - u - 0.4) ** 2 * 6 + c[3] * max(0, 0.6 - u - v) ** 2 * 6 + 0.0006 * (1 + a(u + v * 0.7))


def drape(w, d, h):
    """底下已經有一張 w × d、高低是 h(u, v) 的紙，上面再蓋東西：回傳「(x, y) 那裡最少要多高」。
    出了那張紙的邊，是慢慢降下來，不是垂直掉下去：紙有一點硬，不會貼著邊折"""
    def f(x, y):
        u, v = min(1, max(0, x / w + 0.5)), min(1, max(0, y / d + 0.5))
        return max(0.0, h(u, v) - 0.22 * math.hypot(x - (u - 0.5) * w, y - (v - 0.5) * d))
    return f


def page(name, w, d, mat, seed=1, curl=0.006, z=0.0004, under=None):
    """一張攤在桌上的紙。底下還有別的紙就給 under(x, y)，回傳那裡有多高，這張會順著蓋上去，不會被穿過來"""
    h = lie(seed, curl, z)

    def f(u, v):
        x, y = (u - 0.5) * w, (v - 0.5) * d
        return x, y, max(h(u, v), under(x, y) + 0.0009) if under else h(u, v)
    return sheet(name, f, *((14, 18) if not under else (30, 42)), mat, 0.00012)


def pile(n=8, size=(0.21, 0.297), mats=None, seed=1, loose=1.0, step=0.0009, curl=0.007, name="一疊紙"):
    """一疊紙：底下是一整塊，上面幾張各歪各的"""
    g = random.Random(seed)
    mats = mats or [paper()]
    h = n * step
    w, d = size
    out, z = [], 0.0
    blocks = max(1, int(h / 0.012))
    for i in range(blocks):                                      # 一小疊一小疊，對不齊
        t = h / blocks
        out.append(put(box(name, (0, 0, 0), (w, d, t * 0.98), mats[0] if len(mats) == 1 else mats[g.randrange(len(mats))], r=0.0006, seg=1), (g.uniform(-1, 1) * 0.004 * loose, g.uniform(-1, 1) * 0.005 * loose, z + t / 2), g.uniform(-1, 1) * 2.2 * loose))
        z += t
    for i in range(3):
        o = page(name, w, d, mats[(i + seed) % len(mats)], seed * 10 + i, curl * (1 + i * 0.4), z + 0.0008 * i)
        out.append(put(o, (g.uniform(-1, 1) * 0.007 * loose, g.uniform(-1, 1) * 0.007 * loose, 0), g.uniform(-1, 1) * 4 * loose))
    return out


def booklet(w=0.145, d=0.092, color="#5f7f78", band="#46625d", seed=1, curl=0.011, leaves=6):
    """薄薄一本小冊子（存摺、保險手冊）：書背在 +y 那條長邊，翻過很多次所以蓋不平。沒有字，只有色塊。
    每一層用同一個彎度、上面的彎多一點，內頁才不會穿出封面"""
    a, r = Wave(seed, lo=0.4, hi=1.3), 0.005
    cv = surface("小冊封面 " + color, color, "Paper001", 0.25, detail=0.4, rough=(0.3, 0.46), dirt=0.22, smudge=("Fingerprints006", 0.25, 0.35), scratch=("Scratches002", 0.3, 0.25))
    bd, pl = surface("小冊色塊 " + band, band, rough=(0.3, 0.46), dirt=0.2), surface("小冊留白", "#b9bfb2", rough=(0.4, 0.56), dirt=0.2)
    pg = paper("表格", "#cfccbc", 2)

    def layer(name, z, k, m, box_=(0.0, 1.0, 0.0, 1.0), nu=30, nv=22):
        u0, u1, v0, v1 = box_

        def f(u, v):
            u, v = u0 + (u1 - u0) * u, v0 + (v1 - v0) * v
            x, y = (u - 0.5) * w, (v - 0.5) * d
            cx, cy = max(abs(x) - (w / 2 - r), 0), max(abs(y) - (d / 2 - r), 0)
            if cx and cy and math.hypot(cx, cy) > r:             # 圓角
                q = r / math.hypot(cx, cy)
                x, y = math.copysign(w / 2 - r + cx * q, x), math.copysign(d / 2 - r + cy * q, y)
            return x, y, z + k * curl * (1 - v) ** 2 * (0.45 + 0.3 * (1 + a(u * 1.4)) / 2 + 0.4 * u ** 3)
        return sheet(name, f, nu, nv, m, 0.00012)
    out = [layer("小冊封底", 0.0003, 0.04, cv)]
    out += [layer("小冊內頁", 0.0007 + 0.0003 * i, 0.10 + 0.72 * (i / max(1, leaves - 1)) ** 1.6, pg, (0.006, 0.994, 0.012, 1.0)) for i in range(leaves)]
    top = 0.0007 + 0.0003 * leaves + 0.0003
    out += [layer("小冊封面", top, 1.0, cv), layer("小冊色塊", top + 0.00022, 1.0, bd, (0.05, 0.95, 0.70, 0.90)), layer("小冊留白", top + 0.00022, 1.0, pl, (0.05, 0.56, 0.14, 0.34))]
    out.append(box("小冊書背", (0, d / 2 - 0.0006, top / 2), (w - 0.008, 0.0022, top), cv, r=0.0008))
    return [group("小冊子", [things.real(o) if o.modifiers else o for o in out])]


# ---------- 書 ----------
def book(w=0.19, d=0.26, h=0.014, color="#5b7a86", seed=1, hard=False):
    """一本闔起來的書。書背在 -x"""
    c = surface("書皮 " + color, color, rough=(0.3, 0.5), dirt=0.2, smudge=("Fingerprints003", 0.2, 0.2), scratch=("Scratches002", 0.3, 0.25), coat=0.1)
    pg = surface("書頁", "#cfc8b4", rough=(0.8, 0.95), dirt=0.15, extra=lambda N, v, q: N.mix(N.math("MULTIPLY", N.ramp(N.math("FRACT", N.math("MULTIPLY", things.sep(N, v)[2], 900)), 0.3, 0.7), 0.22), q, (0.35, 0.32, 0.26)))
    t = 0.0022 if hard else 0.0006
    e = 0.003 if hard else 0.0
    out = [box("書頁", (0.001, 0, h / 2), (w - 0.004 - e, d - 0.002 - 2 * e, h - 2 * t), pg, r=0.0004, seg=1)]
    out += [box("書皮", (0, 0, z), (w, d, t), c, r=0.0004, seg=1) for z in (t / 2, h - t / 2)]
    out.append(box("書背", (-w / 2 + t / 2, 0, h / 2), (t, d, h), c, r=0.0008, seg=2))
    return out


def books(n=4, seed=1, size=(0.19, 0.26), loose=1.0, colors=BOOK):
    """一疊書、一疊作業本"""
    g = random.Random(seed)
    out, z = [], 0.0
    for i in range(n):
        h = g.uniform(0.006, 0.024)
        w, d = size[0] * g.uniform(0.9, 1.04), size[1] * g.uniform(0.92, 1.03)
        b = group("書", book(w, d, h, g.choice(colors), seed + i))
        out.append(put(b, (g.uniform(-1, 1) * 0.012 * loose, g.uniform(-1, 1) * 0.014 * loose, z), g.uniform(-1, 1) * 7 * loose + (180 if g.random() < 0.3 else 0)))
        z += h + 0.0003
    return out


def notebooks(n=22, seed=1, colors=("#7f9db0", "#b88f94", "#a9b58a", "#c4b47c")):
    """收回來還沒改的作業本，一大疊，薄薄的，有幾本夾歪了"""
    g = random.Random(seed)
    out, z = [], 0.0
    c = g.choice(colors)
    for i in range(n):
        h = g.uniform(0.0042, 0.0072)
        k = c if g.random() < 0.72 else g.choice(colors)
        b = group("作業本", book(0.18, 0.255, h, k, seed + i))
        off = 1 if g.random() < 0.86 else 3
        out.append(put(b, (g.uniform(-1, 1) * 0.005 * off, g.uniform(-1, 1) * 0.006 * off, z), g.uniform(-1, 1) * 2.4 * off + (180 if i % 10 > 4 else 0)))
        z += h
    return out


def open_book(seed=1, w=0.38, d=0.26, kind="課本"):
    """攤開的課本：中間的書溝、兩邊鼓起來的頁"""
    g = random.Random(seed)
    lift = [g.uniform(0.009, 0.016), g.uniform(0.006, 0.013)]
    if g.random() < 0.5:
        lift.reverse()
    out = [box("書皮", (0, 0, 0.0006), (w + 0.004, d + 0.004, 0.001), surface("書皮 " + BOOK[seed % 12], BOOK[seed % 12], rough=(0.3, 0.5), dirt=0.2), r=0.0003, seg=1)]
    for s, t in zip((-1, 1), lift):
        mat = paper(kind, "#d6d0c0", seed * 2 + (s > 0), 0.34)

        def top(u, v, s=s, t=t):
            q = u if s > 0 else 1 - u
            z = 0.0014 + t * (1 - (1 - q) ** 5) * (1 - 0.35 * q * q) if q > 0 else 0.002
            return s * q * w / 2, (v - 0.5) * d, z
        out.append(sheet("書頁", top, 20, 6, mat, 0.0003))
        side = surface("書頁", "#cfc8b4")
        for v in (0, 1):                                         # 上下的側邊
            V, F = [], []
            for i in range(21):
                x, y, z = top(i / 20 if s > 0 else 1 - i / 20, v)
                V += [(x, y * 0.999, 0.0011), (x, y * 0.999, z)]
            F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(20)]
            out.append(new("書頁", V, F, side))
        x, _, z = top(1 if s > 0 else 0, 0)
        out.append(new("書頁", [(x, -d / 2, 0.0011), (x, d / 2, 0.0011), (x, d / 2, z), (x, -d / 2, z)], [(0, 1, 2, 3)], side))
    return out


# ---------- 筆 ----------
def pen(color="#2b2f3a", L=0.14, style="原子筆"):
    """一枝筆，躺在桌上，筆尖朝 -y"""
    r = 0.0042 if style != "鉛筆" else 0.0036
    if style == "鉛筆":
        m = surface("鉛筆漆" + color, color, rough=(0.25, 0.4), dirt=0.1)
        rows = [[(x * r * math.cos(q), y, r + x * r * math.sin(q)) for q in np.linspace(0, TAU, 6, endpoint=False)] for x, y in ((1, L / 2), (1, -L / 2 + 0.02))]
        return [loft("鉛筆", rows, m, sharp=30), rod("鉛筆", (0, -L / 2 + 0.02, r), (0, -L / 2 + 0.004, r), r * 0.98, surface("鉛筆木頭", "#c9a26c", rough=(0.6, 0.8)), 14, r2=0.0011), rod("鉛筆", (0, -L / 2 + 0.005, r), (0, -L / 2, r), 0.0011, M("亮黑"), 8, r2=0.0002)]
    m = surface("筆桿" + color, color, rough=(0.15, 0.3), dirt=0.08)
    out = [rod(style, (0, -L / 2 + 0.012, r), (0, L / 2, r), r, m, 16), rod(style, (0, -L / 2 + 0.012, r), (0, -L / 2 + 0.002, r), r * 0.85, M("舊鍍鉻"), 14, r2=0.0012), box(style, (0.0, L / 2 - 0.024, r * 2.05), (0.0036, 0.04, 0.0016), M("舊鍍鉻"), r=0.0006)]
    return out


def eraser(seed=1):
    g = random.Random(seed)
    crumbs = surface("橡皮擦屑", "#5a5652", rough=(0.9, 1.0))
    out = [slab("橡皮擦", (0, 0, 0.006), (0.042, 0.02, 0.012), surface("橡皮擦白", "#cfccc4", rough=(0.6, 0.8), dirt=0.35), 0.004, 0.002), box("橡皮擦紙套", (-0.007, 0, 0.006), (0.026, 0.0206, 0.0126), surface("橡皮擦紙套", "#4d6d92", rough=(0.5, 0.7), dirt=0.2), r=0.0008)]
    for i in range(16):
        x, y = 0.04 + g.uniform(-0.05, 0.07), g.uniform(-0.05, 0.05)
        out.append(put(rod("橡皮擦屑", (-0.0022, 0, 0), (0.0022, 0, 0), 0.0006, crumbs, 6), (x, y, 0.0007), g.uniform(0, 180)))
    return out


# ---------- 喝的 ----------
def boba(tea="#8a5a34", level=0.7, seed=1, pearls=True):
    """手搖杯：塑膠杯、封膜、粗吸管，喝到一半，杯底還有幾顆珍珠"""
    h, a, b = 0.142, 0.031, 0.0455
    cup = rooms.glass("手搖杯塑膠", 0.02, (0.9, 0.9, 0.88), "Smear004")
    k = lambda t: a + (b - a) * t
    drink = surface("飲料" + tea, tea, rough=(0.05, 0.12), dirt=0.1, spec=0.5)
    out = [lathe("手搖杯", [(0, 0.001), (a - 0.003, 0), (a, 0.003), (k(0.97), h - 0.004), (b + 0.003, h - 0.003), (b + 0.003, h)], (0, 0, 0), cup, 44, sharp=50)]
    if level > 0:
        out.append(lathe("飲料", [(0, 0.0025), (a - 0.0016, 0.0025), (k(level) - 0.0014, h * level), (0, h * level)], (0, 0, 0), drink, 40))
    film = surface("封膜", "#b9bfc2", rough=(0.12, 0.25), dirt=0.1, soft=0.0012)
    out.append(lathe("封膜", [(0, h + 0.0004), (b + 0.0025, h + 0.0002), (b + 0.0035, h - 0.0016)], (0, 0, 0), film, 44))
    st = surface("粗吸管", "#a5483f" if seed % 2 else "#3f6f6a", rough=(0.25, 0.4))
    out.append(rod("粗吸管", (-0.012, 0.006, h * 0.3), (0.016, -0.008, h + 0.085), 0.0056, st, 18))
    if pearls:
        g = random.Random(seed)
        pm = surface("珍珠", "#1c100b", rough=(0.12, 0.2))
        for i in range(14):
            q, r = g.uniform(0, TAU), a * 0.8 * math.sqrt(g.random())
            out.append(put(lathe("珍珠", [(0, 0), (0.0032, 0.0008), (0.0045, 0.0044), (0.0032, 0.008), (0, 0.009)], (0, 0, 0), pm, 12), (r * math.cos(q), r * math.sin(q), 0.003 + g.random() * 0.012)))
    return out


def pet(level=0.6, seed=1, h=0.205, label="#6f96a8"):
    """喝過的寶特瓶：瓶身有一圈一圈的凹槽"""
    r = 0.0325
    body = rooms.glass("寶特瓶塑膠", 0.015, (0.93, 0.96, 0.96), "Smear004")
    prof = [(0, 0.004), (r * 0.6, 0.001), (r * 0.92, 0), (r, 0.006)]
    for z in (0.03, 0.045, 0.06):
        prof += [(r, z - 0.005), (r - 0.0022, z), (r, z + 0.005)]
    prof += [(r, h * 0.62), (r * 0.94, h * 0.72), (r * 0.55, h * 0.86), (0.0125, h * 0.91), (0.0125, h * 0.94)]
    out = [lathe("寶特瓶", prof, (0, 0, 0), body, 44, sharp=60), lathe("寶特瓶蓋", [(0, 0), (0.0148, 0), (0.0148, 0.014), (0.0135, 0.0155), (0, 0.0155)], (0, 0, h * 0.925), surface("瓶蓋", "#c9cccb", rough=(0.35, 0.5), dirt=0.1), 28)]
    out.append(lathe("寶特瓶標籤", [(r + 0.0004, h * 0.36), (r + 0.0006, h * 0.6)], (0, 0, 0), surface("瓶標" + label, label, rough=(0.3, 0.45), dirt=0.1), 44))
    if level:
        z = h * level
        rr = r - 0.0012 if level < 0.62 else r * 0.9
        out.append(lathe("瓶裡的水", [(0, 0.004), (r - 0.003, 0.004), (r - 0.0016, 0.01), (rr, z), (0, z)], (0, 0, 0), rooms.glass("瓶裡的水", 0.0, (0.8, 0.86, 0.86)), 40))
    return out


def flask(color="#4b5f58", h=0.22, r=0.034, dent=True):
    """保溫瓶：烤漆瓶身、不鏽鋼瓶口、蓋子，底下磕掉一點漆"""
    m = surface("保溫瓶" + color, color, "Plastic012A", 0.1, detail=0.2, rough=(0.35, 0.5), dirt=0.12, scratch=("Scratches002", 0.25, 0.4), low=0.0)
    k = M("不鏽鋼")
    out = [lathe("保溫瓶", [(0, 0), (r - 0.003, 0), (r - 0.001, 0.003), (r - 0.001, 0.008), (r, 0.009), (r, h * 0.72), (r * 0.92, h * 0.78), (r * 0.74, h * 0.8)], (0, 0, 0), m, 44, sharp=45), lathe("保溫瓶口", [(r * 0.74, h * 0.795), (r * 0.76, h * 0.81), (r * 0.76, h * 0.83), (r * 0.7, h * 0.835)], (0, 0, 0), k, 40), lathe("保溫瓶蓋", [(r * 0.6, h * 0.82), (r * 0.84, h * 0.825), (r * 0.86, h * 0.84), (r * 0.84, h * 0.985), (r * 0.76, h), (0, h)], (0, 0, 0), M("深灰塑膠"), 40, sharp=45)]
    out.append(tube("保溫瓶提環", [(r * 0.84, 0, h * 0.93), (r * 1.25, 0, h * 0.96), (r * 1.3, 0, h * 0.86), (r * 1.2, 0, h * 0.8), (r * 0.98, 0, h * 0.74)], 0.0028, M("黑布")))
    return out


def bottle(color="#6f8fa6", h=0.235, seed=1):
    """學生的運動水壺：半透明瓶身、彈蓋、提把"""
    r = 0.0365
    body = surface("水壺" + color, color, rough=(0.2, 0.35), dirt=0.12, scratch=("Scratches002", 0.25, 0.35), coat=0.1)
    k = M("深灰塑膠")
    out = [lathe("水壺", [(0, 0), (r - 0.004, 0), (r, 0.005), (r, h * 0.36), (r * 0.93, h * 0.42), (r * 0.93, h * 0.52), (r, h * 0.58), (r, h * 0.74), (r * 0.8, h * 0.81), (0, h * 0.81)], (0, 0, 0), body, 44, sharp=50), lathe("水壺蓋", [(0, h * 0.8), (r * 0.86, h * 0.8), (r * 0.88, h * 0.81), (r * 0.86, h * 0.9), (r * 0.6, h * 0.935), (0, h * 0.935)], (0, 0, 0), k, 40, sharp=45), rod("水壺嘴", (0.008, 0, h * 0.93), (0.008, 0, h * 0.99), 0.0085, M("淺灰塑膠"), 20)]
    out.append(tube("水壺提把", [(-r * 0.8, 0, h * 0.86), (-r * 1.2, 0, h * 0.93), (-r * 0.9, 0, h * 1.02), (-r * 0.1, 0, h * 1.03), (r * 0.25, 0, h * 0.95)], 0.0042, k))
    return out


def mug(color="#d6d2c7", h=0.094, r=0.0405, drink="#2a1a10", level=0.55, seed=1, spoon=False):
    """馬克杯：喝到一半，杯緣有一圈茶漬"""
    m = surface("馬克杯" + color, color, rough=(0.1, 0.2), coat=0.35, dirt=0.12, smudge=("Fingerprints003", 0.15, 0.2))
    out = [lathe("馬克杯", [(0, 0.003), (r * 0.7, 0.003), (r * 0.74, 0), (r * 0.8, 0), (r * 0.93, 0.006), (r, 0.016), (r, h - 0.002), (r - 0.0015, h), (r - 0.0035, h - 0.002), (r - 0.004, 0.012), (r * 0.7, 0.007), (0, 0.007)], (0, 0, 0), m, 48, sharp=60)]
    out.append(tube("馬克杯把", [(r - 0.002, 0, h * 0.82), (r + 0.016, 0, h * 0.86), (r + 0.029, 0, h * 0.68), (r + 0.027, 0, h * 0.4), (r + 0.012, 0, h * 0.24), (r - 0.002, 0, h * 0.22)], 0.0048, m))
    if level:
        out.append(lathe("杯裡的茶", [(r - 0.004, h * level), (0, h * level)], (0, 0, 0), surface("茶" + drink, drink, rough=(0.02, 0.06)), 40))
    if spoon:
        out.append(rod("茶匙", (0.012, 0, 0.012), (-r * 0.98, 0.006, h + 0.045), 0.0018, M("不鏽鋼"), 10))
    return out


def papercup(level=0.5, seed=1, color="#cfcabd", drink="#6d5030"):
    """紙杯：杯口捲一圈，中間印一條顏色"""
    a, b, h = 0.0255, 0.0365, 0.088
    m = surface("紙杯" + color, color, "Paper001", 0.15, detail=0.4, rough=(0.55, 0.75), dirt=0.08)
    k = lambda t: a + (b - a) * t
    out = [lathe("紙杯", [(0, 0.006), (a - 0.001, 0.006), (a, 0), (k(0.98), h - 0.002), (b + 0.0018, h - 0.001), (b + 0.002, h + 0.001), (b, h + 0.0022), (k(0.98) - 0.0008, h), (a - 0.0008, 0.008), (0, 0.008)], (0, 0, 0), m, 44, sharp=60), lathe("紙杯花邊", [(k(0.4) + 0.0003, h * 0.4), (k(0.56) + 0.0003, h * 0.56)], (0, 0, 0), surface("紙杯花邊", "#8fa39a", rough=(0.55, 0.75)), 44)]
    if level:
        out.append(lathe("紙杯裡的茶", [(k(level) - 0.001, h * level), (0, h * level)], (0, 0, 0), surface("茶" + drink, drink, rough=(0.02, 0.06)), 36))
    return out


# ---------- 面紙、零食、便當 ----------
def tissue(color="#8fa7a0", box_=True, seed=1):
    """面紙盒，抽到一半，上面那張立著"""
    m = surface("面紙盒" + color, color, "Paper001", 0.2, detail=0.4, rough=(0.4, 0.6), dirt=0.12)
    w, d, h = (0.235, 0.12, 0.075) if box_ else (0.19, 0.105, 0.05)
    if box_:
        out = [box("面紙盒", (0, 0, h / 2), (w, d, h), m, r=0.002)]
    else:                                                       # 抽取式一包：軟軟的塑膠袋
        a = Wave(seed)
        rows = [[(math.copysign(abs(math.cos(q)) ** 0.35, math.cos(q)) * w / 2 * k * (1 + 0.02 * a(q / TAU + z * 9)), math.copysign(abs(math.sin(q)) ** 0.4, math.sin(q)) * d / 2 * k * (1 + 0.03 * a(q / TAU * 2 + z * 5)), z * h) for q in np.linspace(0, TAU, 48, endpoint=False)] for z, k in ((0, 0.93), (0.08, 0.985), (0.5, 1.0), (0.86, 0.97), (1.0, 0.88))]
        out = [loft("面紙包", rows, surface("面紙包" + color, color, rough=(0.18, 0.35), soft=0.004, dirt=0.05), sharp=60)]
    out.append(slab("面紙口", (0, 0, h + 0.0002), (0.12, 0.03, 0.0006), surface("面紙口", "#c4c2ba", rough=(0.4, 0.6)), 0.014, 0.0001))
    a, b = Wave(seed + 5, 1, 2), Wave(seed + 9, 1, 2)

    def f(u, v):                                                # 抽到一半：下面收在口上，上面軟軟張開、往一邊倒
        q = (u - 0.5) * 2
        x = q * (0.03 + 0.026 * v)
        y = 0.012 * math.sin(q * 4.6 + 1.1 * v + seed) * (0.25 + v) + 0.03 * v * v * (0.7 + 0.4 * b(u * 0.8))
        return x, y, h - 0.004 + 0.066 * (1 - 0.3 * q * q + 0.12 * a(u * 0.8)) * math.sin(1.4 * v) / 0.985
    out.append(sheet("面紙", f, 48, 20, M("衛生紙"), 0.0004))
    return out


def snack(color="#a3472f", w=0.15, h=0.2, seed=1):
    """拆開的零食袋，躺著"""
    a, b = Wave(seed), Wave(seed + 3)
    m = surface("零食袋" + color, color, rough=(0.16, 0.34), soft=0.005, dirt=0.06)
    foil = surface("零食袋裡", "#a5a6a4", rough=(0.15, 0.35), metal=0.9, soft=0.004)
    out = []
    for s in (0, 1):
        def f(u, v, s=s):
            e = min(1, 4.5 * min(u, 1 - u)) ** 0.7 * min(1, 3.6 * v) ** 0.8
            z = (0.026 if s else 0.004) * e * (1 + 0.35 * a(u * 1.5 + v)) + 0.003 * b(u * 3 + v * 2) * e
            return (u - 0.5) * w * (1 - 0.06 * math.sin(math.pi * v)), (v - 0.5) * h, 0.0012 + (z if s else z * 0.3)
        out.append(sheet("零食袋", f, 84, 90, m if s else foil, 0.0003, inner=foil))
    out.append(box("零食袋封邊", (0, -h / 2, 0.0016), (w * 0.98, 0.012, 0.0012), m, r=0.0004))
    return out


def lunchbox(color="#b9a68a", open_=True, seed=1):
    """紙便當盒：吃完蓋回去、橡皮筋、一雙免洗筷插在旁邊"""
    m = surface("便當盒" + color, color, "Paper001", 0.25, detail=0.5, rough=(0.6, 0.8), dirt=0.2)
    rows = [[(math.copysign(abs(math.cos(q)) ** 0.3, math.cos(q)) * w / 2, math.copysign(abs(math.sin(q)) ** 0.3, math.sin(q)) * d / 2, z) for q in np.linspace(0, TAU, 56, endpoint=False)] for w, d, z in ((0.155, 0.1, 0.0), (0.178, 0.122, 0.044), (0.186, 0.13, 0.045), (0.186, 0.13, 0.049), (0.17, 0.114, 0.056), (0.16, 0.104, 0.057))]
    out = [loft("便當盒", rows, m, sharp=40)]
    side = ((0.0512, 0.0012), (0.0664, 0.0442), (0.0664, 0.0497), (0.0578, 0.0572), (0.052, 0.0583))       # 橡皮筋是繃緊的：從底下拉到盒蓋的邊，再翻過盒蓋。平滑的線會抄近路切進蓋子裡，看起來就斷成兩截
    out.append(tube("便當的橡皮筋", [(-0.012, -y, z) for y, z in side] + [(0.01, y, z) for y, z in side[::-1]], 0.0011, surface("橡皮筋", "#a8463a", rough=(0.5, 0.7)), smooth=False))
    ck = surface("免洗筷", "#cdb084", "ash_veneer", 0.4, keep=0.3, rough=(0.55, 0.75))
    for i in range(2):
        out.append(put(box("免洗筷", (0, 0, 0), (0.005, 0.2, 0.0045), ck, r=0.0008), (0.02 + 0.009 * i, 0.012 * i, 0.0614), 62 + 5 * i))
    return out


# ---------- 電腦、電話 ----------
def screen_glow(name, power, color=(0.92, 0.97, 1.08), dark=False):
    """開著的螢幕：灰灰一片，有幾塊視窗的影子，沒有字"""
    def dim(N, v):
        p = N.add("ShaderNodeTexCoord").outputs["UV"]
        s = N.add("ShaderNodeSeparateXYZ")
        N.link(p, s.inputs[0])
        u, w = s.outputs[0], s.outputs[1]
        bar = N.math("GREATER_THAN", w, 0.93)
        left = N.math("LESS_THAN", u, 0.2)
        line = N.math("MULTIPLY", N.math("GREATER_THAN", N.math("FRACT", N.math("MULTIPLY", w, 17)), 0.62), N.math("LESS_THAN", N.math("FRACT", N.math("MULTIPLY", u, 2.3)), 0.8))
        k = N.math("SUBTRACT", 1.0, N.math("MULTIPLY", line, 0.22))
        k = N.math("MULTIPLY", k, N.math("SUBTRACT", 1.0, N.math("MULTIPLY", N.math("MAXIMUM", bar, left), 0.45)))
        return k
    return rooms.lit(name, color, power, dim)


def monitor(on=None, w=0.54, h=0.32, seed=0, lift=0.13):
    """電腦螢幕：正面朝 -y。on 是 {時段: 多亮}，沒給就是關著"""
    k, g = M("黑塑膠"), M("亮黑")
    z = 0.012 + lift + h / 2
    out = [slab("電腦螢幕", (0, 0.004, z), (w, 0.02, h), k, 0.008, 0.003, face="y"), slab("電腦螢幕", (0, 0.026, z - 0.01), (w * 0.62, 0.034, h * 0.6), k, 0.03, 0.012, face="y")]
    x, a, b = w / 2 - 0.009, z - h / 2 + 0.018, z + h / 2 - 0.009
    mat = g if not on else screen_glow("螢幕光" + str(sorted(on.items())), on)
    out.append(new("螢幕畫面", [(-x, -0.0064, a), (x, -0.0064, a), (x, -0.0064, b), (-x, -0.0064, b)], [(0, 1, 2, 3)], mat, uv=np.array([(0, 0), (1, 0), (1, 1), (0, 1)])))
    out += [box("螢幕腳", (0, 0.045, 0.012 + (lift + 0.08) / 2), (0.055, 0.02, lift + 0.08), k, r=0.004), slab("螢幕腳", (0, 0.03, 0.006), (0.24, 0.18, 0.012), k, 0.03, 0.003)]
    out.append(box("螢幕燈號", (w / 2 - 0.03, -0.0064, z - h / 2 + 0.008), (0.006, 0.001, 0.0018), surface("螢幕燈號", "#5a8f6a", rough=(0.3, 0.5)), r=0))
    return out


def keyboard(color="黑塑膠", seed=0):
    """鍵盤：一顆一顆的鍵。上面不放字"""
    base, key = M(color), surface("鍵帽" + color, "#262729" if color == "黑塑膠" else "#c3bfb2", rough=(0.4, 0.6), smudge=("Fingerprints006", 0.2, 0.3), spots=0.35, dirt=0.1)
    out = [slab("鍵盤", (0, 0, 0.0085), (0.44, 0.135, 0.015), base, 0.008, 0.003, tilt=(3, 0))]
    V, F = [], []
    def cap(x, y, w, d):
        z0, z1 = 0.0145 + (y + 0.0675) * 0.052, 0.0205 + (y + 0.0675) * 0.052
        b = len(V)
        i = 0.0016
        V.extend([(x - w / 2, y - d / 2, z0), (x + w / 2, y - d / 2, z0), (x + w / 2, y + d / 2, z0), (x - w / 2, y + d / 2, z0), (x - w / 2 + i, y - d / 2 + i, z1), (x + w / 2 - i, y - d / 2 + i, z1), (x + w / 2 - i, y + d / 2 - i, z1), (x - w / 2 + i, y + d / 2 - i, z1)])
        F.extend([(b, b + 1, b + 5, b + 4), (b + 1, b + 2, b + 6, b + 5), (b + 2, b + 3, b + 7, b + 6), (b + 3, b, b + 4, b + 7), (b + 4, b + 5, b + 6, b + 7)])
    u = 0.0188
    for r in range(5):
        y, x = 0.03 - r * u, -0.205
        row = [1] * 15 if r == 0 else ([1.5] + [1] * 12 + [1.5]) if r == 1 else ([1.75] + [1] * 11 + [2.25]) if r == 2 else ([2.25] + [1] * 10 + [2.75]) if r == 3 else [1.25, 1.25, 1.25, 6.25, 1.25, 1.25, 1.25, 1.25]
        for k in row:
            cap(x + k * u / 2, y, k * u - 0.0024, u - 0.0024)
            x += k * u
        for c in range(3):
            cap(0.105 + c * u, y, u - 0.0024, u - 0.0024) if r in (0, 1, 4) or (r == 3 and c == 1) else None
        for c in range(4):
            cap(0.168 + c * u * 0.92, y, u * 0.92 - 0.0022, u - 0.0024)
    for c in range(13):
        cap(-0.196 + c * 0.0232 + (c > 0) * 0.008, 0.055, 0.0175, 0.012)
    out.append(new("鍵帽", V, F, key, False))
    return out


def mouse(color="黑塑膠"):
    rows = []
    for t in np.linspace(0, 1, 11):
        w = 0.030 * (math.sin(math.pi * (0.12 + 0.76 * t)) ** 0.35)
        h = 0.034 * (math.sin(math.pi * (0.1 + 0.62 * t + 0.1)) ** 0.7)
        rows.append([(w * math.cos(q), (0.5 - t) * 0.108, max(0.001, h * max(0, math.sin(q)) ** 0.6)) for q in np.linspace(0, math.pi, 15)])
    return [loft("滑鼠", rows, M(color), sharp=180, wrap=True), rod("滑鼠滾輪", (-0.003, 0.03, 0.026), (0.003, 0.03, 0.026), 0.009, M("深灰塑膠"), 18)]


def computer(on=None, seed=0, color="黑塑膠", cable_=True):
    """一整組：螢幕、鍵盤、滑鼠、滑鼠墊、後面垂下去的線。位置跟尺寸表的「電腦螢幕和鍵盤」一樣"""
    g = random.Random(seed)
    out = [put(group("電腦螢幕", monitor(on, seed=seed)), (0, 0.17, 0.0), g.uniform(-3, 3))]
    out.append(put(group("鍵盤", keyboard(color)), (-0.02, -0.12, 0), g.uniform(-4, 4)))
    out += [slab("滑鼠墊", (0.285, -0.12, 0.0012), (0.21, 0.18, 0.0024), surface("滑鼠墊", "#2b3138", rough=(0.42, 0.6), grain=0.4, dirt=0.3, smudge=("Fingerprints006", 0.5, 0.25), scratch=("Scratches002", 0.25, 0.2)), 0.012, 0.0006, turn=g.uniform(-5, 5)), put(group("滑鼠", mouse(color)), (0.28, -0.11, 0.0024), g.uniform(-18, 8))]
    if cable_:
        out += [tube("滑鼠線", [(0.28, -0.055, 0.012), (0.285, 0.0, 0.004), (0.24, 0.08, 0.003), (0.27, 0.2, 0.003), (0.2, 0.3, 0.003)], 0.0016, M("黑線")), tube("鍵盤線", [(-0.05, -0.05, 0.012), (-0.06, 0.02, 0.004), (0.02, 0.1, 0.003), (-0.09, 0.22, 0.003), (-0.03, 0.31, 0.003)], 0.0018, M("黑線")), tube("螢幕線", [(0.03, 0.215, 0.24), (0.04, 0.27, 0.12), (0.07, 0.31, 0.02), (0.06, 0.34, 0.004)], 0.0034, M("黑線"))]
    return out


def tower(color="#232325", w=0.18, d=0.42, h=0.4):
    """桌子底下的主機"""
    m = surface("主機殼" + color, color, "Plastic012A", 0.12, detail=0.3, rough=(0.4, 0.55), bump=0.0001, spots=0.5, dirt=0.15, low=0.4)
    out = [box("電腦主機", (0, 0, h / 2 + 0.012), (w, d, h), m, r=0.004), box("電腦主機", (0, -d / 2 - 0.004, h / 2 + 0.012), (w * 0.96, 0.012, h * 0.97), M("黑塑膠"), r=0.005)]
    out += [box("主機腳", (sx * w * 0.36, sy * d * 0.38, 0.006), (0.03, 0.05, 0.012), M("橡膠黑"), r=0.003) for sx in (-1, 1) for sy in (-1, 1)]
    out += [box("光碟機", (0, -d / 2 - 0.0104, h * 0.86), (w * 0.82, 0.002, 0.034), M("深灰塑膠"), r=0.001), rod("主機電源", (0, -d / 2 - 0.009, h * 0.7), (0, -d / 2 - 0.013, h * 0.7), 0.0115, M("淺灰塑膠"), 24), box("主機插孔", (0, -d / 2 - 0.0104, h * 0.6), (0.07, 0.002, 0.014), M("亮黑"), r=0.001)]
    out += [box("主機散熱孔", (0, -d / 2 - 0.0103, h * 0.4 - i * 0.012), (w * 0.6, 0.002, 0.004), M("亮黑"), r=0) for i in range(12)]
    return out


def deskphone(color="深灰塑膠", seed=0):
    """桌上電話：話筒、捲捲的線、按鍵（不放數字）"""
    k, key = M(color), surface("電話按鍵", "#b9b6ab", rough=(0.4, 0.55), dirt=0.2)
    out = [loft("桌上電話", [[(x * w, y * d + yy, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, yy, z in ((0.088, 0.1, 0, 0.0), (0.09, 0.102, 0, 0.012))], k, sharp=40)]
    V = [(-0.09, -0.102, 0.012), (0.09, -0.102, 0.012), (0.09, 0.102, 0.012), (-0.09, 0.102, 0.012), (-0.088, -0.1, 0.028), (0.088, -0.1, 0.028), (0.088, 0.1, 0.066), (-0.088, 0.1, 0.066)]
    out.append(new("桌上電話", V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], k))
    be = out[-1].modifiers.new("b", "BEVEL")
    be.width, be.segments = 0.004, 2
    a = math.atan2(0.038, 0.2)
    up = lambda x, y, e=0: (x, y, 0.047 + y * 0.19 + e)
    for r in range(4):
        for c in range(3):
            out.append(box("電話按鍵", up(0.0 + c * 0.0185, 0.012 - r * 0.0165, 0.002), (0.014, 0.011, 0.005), key, r=0.0015, tilt=(math.degrees(a), 0)))
    for r in range(5):
        out.append(box("電話按鍵", up(0.068, 0.03 - r * 0.0165, 0.0018), (0.02, 0.007, 0.004), key, r=0.001, tilt=(math.degrees(a), 0)))
    out.append(slab("電話小螢幕", up(0.03, 0.062, 0.0014), (0.085, 0.032, 0.003), surface("電話小螢幕", "#5f6a5c", rough=(0.1, 0.2)), 0.003, 0.0006, tilt=(math.degrees(a), 0)))
    x = -0.055
    rows = []
    for t in np.linspace(0, 1, 15):                                # 話筒：兩頭大、中間細
        y = (t - 0.5) * 0.205
        e = abs(t - 0.5) * 2
        w, h = 0.0165 + 0.008 * max(0, e - 0.55) / 0.45, 0.012 + 0.006 * max(0, e - 0.55) / 0.45
        zz = 0.047 + y * 0.19 + 0.036 - 0.012 * e ** 2
        kk = 0.55 if t in (0, 1) else 1
        rows.append([(x + w * kk * math.copysign(abs(math.cos(q)) ** 0.6, math.cos(q)), y, zz + h * kk * math.copysign(abs(math.sin(q)) ** 0.6, math.sin(q))) for q in np.linspace(0, TAU, 22, endpoint=False)])
    out.append(loft("電話話筒", rows, k, sharp=60))
    P = []
    for i in range(150):                                         # 捲線
        t = i / 149
        c = Vector((x - 0.02 - 0.06 * math.sin(math.pi * t), -0.1 + 0.2 * t * 0.75, 0.008 + 0.012 * (1 - t)))
        q = i * 1.05
        P.append(tuple(c + Vector((0.0052 * math.cos(q), 0, 0.0052 * math.sin(q)))))
    out.append(tube("電話捲線", P, 0.0014, k, res=2))
    return out


def calculator(color="#3a3c40"):
    m, key = surface("計算機" + color, color, rough=(0.4, 0.55), dirt=0.15), surface("計算機按鍵", "#a9a79e", rough=(0.4, 0.55), dirt=0.25)
    t, e = (6, 0), 0.0052                                       # 斜斜的一塊：前緣剛好碰到桌面，後面有兩隻腳墊起來
    out = [slab("計算機", (0, 0, 0.011 + e), (0.105, 0.155, 0.016), m, 0.008, 0.003, tilt=t), box("計算機腳", (0, 0.06, 0.0074), (0.08, 0.008, 0.0148), m, r=0.001), slab("計算機螢幕", (0, 0.053, 0.0252 + e), (0.088, 0.026, 0.002), surface("計算機螢幕", "#7d8672", rough=(0.12, 0.2)), 0.002, 0.0005, tilt=(12, 0))]
    out += [box("計算機按鍵", (-0.036 + c * 0.018, 0.022 - r * 0.0185, 0.0205 + e + (0.022 - r * 0.0185) * 0.105), (0.0145, 0.0135, 0.005), key if c < 4 else surface("計算機紅鍵", "#a5503f", rough=(0.4, 0.55)), r=0.0015, tilt=t) for r in range(5) for c in range(5)]
    return out


# ---------- 文書 ----------
def binders(n=4, seed=1, w=0.07, colors=("#3e5a78", "#5d6b62", "#7a3f3c", "#b9b3a2", "#2f3134", "#8a7a55")):
    """一排檔案夾：書背朝 -y，標籤留白，寬窄不一，有一本歪著"""
    g = random.Random(seed)
    out = []
    x = -(n - 1) / 2 * (w + 0.01)
    lab, ring = surface("檔案夾標籤", "#c9c5b8", rough=(0.5, 0.7), dirt=0.15), M("舊鍍鉻")
    for i in range(n):
        c = colors[g.randrange(len(colors))]
        m = surface("檔案夾" + c, c, "Plastic004", 0.3, detail=0.4, rough=(0.35, 0.55), bump=0.0002, dirt=0.15, scratch=("Scratches002", 0.4, 0.3))
        h, d, t = g.uniform(0.29, 0.315), 0.25, 0.0022
        o = [box("檔案夾", (s * (w / 2 - t / 2), 0, h / 2), (t, d, h), m, r=0.0008) for s in (-1, 1)]
        o.append(box("檔案夾書背", (0, -d / 2 + t / 2, h / 2), (w, t, h), m, r=0.0012))
        o += [box("檔案夾裡的紙", (0, 0.012, h / 2 - 0.006), (w * g.uniform(0.45, 0.85), 0.21, h - 0.03), M("紙"), r=0.001), box("檔案夾標籤", (0, -d / 2 - 0.0003, h * 0.62), (w * 0.66, 0.0008, 0.1), lab, r=0.0002, seg=1)]
        o.append(lathe("檔案夾指孔", [(0.008, 0), (0.0115, 0), (0.0115, 0.0012), (0.008, 0.0012)], (0, -d / 2, 0.055), ring, 24, tilt=(90, 0)))
        b = group("檔案夾", o)
        lean = 9 if i == n - 1 and g.random() < 0.5 else g.uniform(-0.6, 0.6)
        put(b, (x + (0.022 if lean > 5 else 0), g.uniform(-0.008, 0.006), 0.004 if lean > 5 else 0), g.uniform(-1.5, 1.5), (0, -lean))
        out.append(b)
        x += w + g.uniform(0.004, 0.014)
    return out


def files(n=9, seed=1):
    """塑膠文件架，插滿卷宗，每一份露出來的高度不一樣"""
    g = random.Random(seed)
    m = plastic("#6b7076")
    out = [box("文件架", (0, 0, 0.004), (0.2555, 0.246, 0.006), m, r=0.002), box("文件架", (-0.128, 0, 0.1), (0.004, 0.25, 0.2), m, r=0.0015), box("文件架", (0.128, 0, 0.1), (0.004, 0.25, 0.2), m, r=0.0015), box("文件架", (0, 0.123, 0.1), (0.26, 0.004, 0.2), m, r=0.0015)]
    for i in range(n):
        c = g.choice(("#b98a4c", "#a86b5a", "#7f98a6", "#c2b48c", "#8fa07a", "#cfcabc"))
        h, t = g.uniform(0.225, 0.27), g.uniform(0.004, 0.018)
        o = box("卷宗", (0, 0, 0), (t, 0.225, h), surface("卷宗" + c, c, "Paper001", 0.3, detail=0.5, rough=(0.6, 0.85), dirt=0.15), r=0.001)
        out.append(put(o, (-0.112 + i * 0.224 / max(1, n - 1), g.uniform(-0.012, 0.0), 0.007 + h / 2), 0, (0, g.uniform(-3, 5))))
    return out


def pens(color="#2f3134", n=6, seed=1):
    """插滿筆的筆筒：筆尖站在筒底，筆身靠在筒口，一枝靠一邊。不能隨便亂歪，會從筒壁穿出來"""
    g = random.Random(seed)
    out = [lathe("筆筒", [(0, 0.002), (0.034, 0), (0.036, 0.003), (0.036, 0.098), (0.0345, 0.1), (0.033, 0.098), (0.033, 0.005), (0, 0.005)], (0, 0, 0), plastic(color), 40, sharp=50)]
    for i in range(n):
        q, L = (i + g.uniform(-0.25, 0.25)) * TAU / n, g.uniform(0.13, 0.15)
        p = group("筆", pen(g.choice(("#22262e", "#8a2a2a", "#2f4f86", "#c9b25a", "#c5c2b8", "#3d6a52")), L, "鉛筆" if g.random() < 0.25 else "原子筆"))
        for v in p.data.vertices:
            v.co = Vector((v.co.x, v.co.z - 0.004, v.co.y + L / 2))
        b, s = q + g.uniform(-0.9, 0.9), g.uniform(0.0, 0.02)
        foot, lip = Vector((s * math.cos(b), s * math.sin(b), 0.006)), Vector((0.0278 * math.cos(q), 0.0278 * math.sin(q), 0.099))
        put(p, foot)
        p.rotation_euler = ((lip - foot).to_track_quat("Z", "Y") @ Quaternion((0, 0, 1), g.uniform(0, TAU))).to_euler()
        out.append(p)
    return out


def calendar(seed=1):
    """三角桌曆，頁面留白"""
    m, pg = surface("桌曆底", "#5d5a52", rough=(0.5, 0.7), dirt=0.15), paper(None, "#d3cfc3", seed)
    out = [new("桌曆", [(-0.105, -0.045, 0), (0.105, -0.045, 0), (0.105, 0.045, 0), (-0.105, 0.045, 0), (-0.105, 0, 0.155), (0.105, 0, 0.155)], [(0, 1, 5, 4), (2, 3, 4, 5), (3, 2, 1, 0)], m)]
    a = math.degrees(math.atan2(0.155, 0.045))
    out.append(box("桌曆頁", (0, -0.0242, 0.079), (0.2, 0.146, 0.003), pg, r=0.0004, seg=1, tilt=(a, 0)))
    for i in range(18):
        x = -0.09 + i * 0.18 / 17
        out.append(tube("桌曆線圈", [(x, -0.006, 0.148), (x, -0.007, 0.158), (x, 0, 0.163), (x, 0.007, 0.158), (x, 0.006, 0.148)], 0.0007, M("舊鍍鉻"), res=3))
    return out


def sticky(n=3, seed=1, colors=("#d6c25a", "#d38f8f", "#9fc28a", "#8fb7cf")):
    """便利貼：貼在螢幕下緣，直立著，下緣翹起來。正面朝 -y，不寫字。原點是一整排的正中間，不是底，擺在桌上會插進桌子"""
    g = random.Random(seed)
    out = []
    for i in range(n):
        c = g.choice(colors)
        w = Wave(seed + i)
        o = sheet("便利貼", lambda u, v: ((u - 0.5) * 0.075, -0.0006 - 0.014 * (1 - v) ** 2.2 * (0.7 + 0.5 * w(u * 0.5)), (v - 0.5) * 0.075), 8, 8, surface("便利貼" + c, c, rough=(0.6, 0.8), dirt=0.06), 0.0002)
        out.append(put(o, (i * 0.085 - (n - 1) * 0.0425 + g.uniform(-0.012, 0.012), 0, g.uniform(-0.006, 0.006)), 0, (0, g.uniform(-6, 6))))
    return out


def stapler(color="#7a2f2c"):
    m, k = plastic(color), M("鐵灰")
    return [slab("釘書機", (0, 0, 0.005), (0.036, 0.13, 0.009), m, 0.012, 0.002), slab("釘書機", (0, 0.004, 0.032), (0.028, 0.128, 0.02), m, 0.012, 0.007, tilt=(-6, 0)), box("釘書機", (0, 0.0, 0.0195), (0.014, 0.12, 0.008), k, r=0.001, tilt=(-6, 0))]


def sock_strip(L=0.36, n=6, used=(0, 2, 3), seed=1):
    """延長線：開關、插頭、線亂亂的"""
    wh, dk = M("黃白塑膠"), M("黑塑膠")
    out = [slab("延長線", (0, 0, 0.016), (L, 0.055, 0.03), wh, 0.01, 0.004)]
    for i in range(n):
        x = -L / 2 + 0.05 + i * (L - 0.08) / (n - 1)
        out += [box("插孔", (x + s * 0.006, 0, 0.0312), (0.0016, 0.008, 0.0006), dk, r=0) for s in (-1, 1)]
        if i in used:
            out += [slab("插頭", (x, 0.0, 0.045), (0.024, 0.03, 0.026), dk if i % 2 else wh, 0.006, 0.004), tube("插頭線", [(x, 0.012, 0.05), (x, 0.045, 0.045), (x + 0.02, 0.08, 0.008), (x + 0.05 * (i - 2), 0.17, 0.004), (x + 0.04 * (i - 1), 0.3, 0.004)], 0.0027, dk if i % 2 else M("灰線"))]
    out.append(tube("延長線的線", [(-L / 2, 0, 0.016), (-L / 2 - 0.06, 0.0, 0.006), (-L / 2 - 0.12, 0.08, 0.004), (-L / 2 - 0.02, 0.16, 0.004), (-L / 2 - 0.2, 0.26, 0.004), (-L / 2 - 0.16, 0.42, 0.004)], 0.0036, wh))
    return out
