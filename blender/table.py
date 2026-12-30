"""讀尺寸表，還有機位的算法。不靠 Blender，誰都能用。"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def spec(path=None):
    """尺寸表：等號後面是純 JSON，網頁的灰模也讀同一份"""
    with open(path or os.path.join(HERE, "..", "specs", "studio.js"), encoding="utf-8") as f:
        s = f.read()
    return json.loads(s[s.index("=", s.index("window.")) + 1:].strip().rstrip(";"))


def axes(c):
    """機位的三個方向：右、上、前。跟 app/previz.js 一樣"""
    f = [b - a for a, b in zip(c["pos"], c["look"])]
    n = math.sqrt(sum(v * v for v in f))
    f = [v / n for v in f]
    m = math.hypot(f[0], f[1]) or 1
    r = [f[1] / m, -f[0] / m, 0.0]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    return r, u, f


def pixel(c, p, w, h):
    """空間裡的一點在圖上哪裡 (x, y, 離鏡頭多遠)"""
    r, u, f = axes(c)
    d = [a - b for a, b in zip(p, c["pos"])]
    z = sum(a * b for a, b in zip(d, f))
    k = c["mm"] / 36 * max(w, h) / z
    return w / 2 + k * sum(a * b for a, b in zip(d, r)), h / 2 - k * sum(a * b for a, b in zip(d, u)), z


def corners(p):
    """留白的板子（螢幕、名牌）看得到的那一面，四個角：左上、右上、右下、左下"""
    (x, y, z), (a, b, c) = p["at"], p["size"]
    if a > b:                                                  # 面朝主鏡頭（-y）
        return [(x - a / 2, y - b / 2, z + c / 2), (x + a / 2, y - b / 2, z + c / 2), (x + a / 2, y - b / 2, z - c / 2), (x - a / 2, y - b / 2, z - c / 2)]
    return [(x - a / 2, y + b / 2, z + c / 2), (x - a / 2, y - b / 2, z + c / 2), (x - a / 2, y - b / 2, z - c / 2), (x - a / 2, y + b / 2, z - c / 2)]
