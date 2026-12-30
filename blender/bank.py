"""銀行篇：小型銀行。營業廳、櫃檯、保險會客桌、提款區、主管位子、廁所、騎樓和對面的街。
尺寸和位置都從 specs/sets.js 來，這裡只決定長什麼樣。鈔票、存摺、招牌都是空白的，字後製再貼。"""
import math
import random

import numpy as np

import common
import desk
import furniture as fu
import kit
import officeware as ow
import rooms
import things
import traces
from kit import box, group, kelvin, lathe, loft, new, put, rod, slab, surface, tube
from rooms import join, lit, place, stamp
from school import stall_door
from things import M, TAU, Wave, plastic

DO = {"SET21": {}}


def part(*names):
    def w(f):
        for n in names:
            DO["SET21"][n] = f
        return f
    return w


# ---------- 材質 ----------
def wood(turn=True):
    """櫃檯的美耐板木皮：直的木紋、手摸過的油光、下面被鞋子踢到"""
    return surface("櫃檯木皮" + ("直" if turn else ""), "#7a6550", "oak_veneer_01", 1.0, keep=0.22, detail=0.85, rough=(0.26, 0.42), bump=0.0001, coat=0.1, dirt=0.16, low=0.35, smudge=("Fingerprints006", 0.7, 0.35), scratch=("SurfaceImperfections005", 0.8, 0.28), turn=(math.pi / 2, 0, 0) if turn else 0.0)


def granite():
    return surface("櫃檯石", "#5f584e", "Granite002A", 0.5, keep=0.35, detail=0.9, rough=(0.1, 0.17), dirt=0.1, smudge=("Fingerprints003", 0.45, 0.1), coat=0.15)      # 磨亮的石頭，髒污要淡：太重的話反光會破成一塊一塊，像灑了粉


def brushed():
    return surface("髮絲不鏽鋼", "#a9aaa8", rough=(0.26, 0.4), metal=1.0, dirt=0.08, smudge=("Fingerprints006", 0.5, 0.3), scratch=("Scratches002", 0.5, 0.18))


def extrude(name, pts, w, mat, r=0.004, seg=3):
    """側面的輪廓 (y, z) 往左右拉出厚度，邊緣倒圓"""
    n = len(pts)
    V = [(s * w / 2, y, z) for s in (-1, 1) for y, z in pts]
    F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    o = new(name, V, F, mat, True, sharp=30)
    if r:
        b = o.modifiers.new("倒角", "BEVEL")
        b.width, b.segments, b.limit_method, b.angle_limit = r, seg, "ANGLE", math.radians(25)
    return o


def flat_card(name, w, h, color="#cfccc2", seed=1):
    """一張沒有字的紙卡，朝 -y"""
    return [put(o, (0, 0, 0)) for o in fu.pinned(w, h, None, seed, color, pins=False)]


# ---------- 玻璃門面 ----------
def shopglass(flat, line, t, h, frame, gl, band=True, f=0.05, name="玻璃框"):
    """店面的固定玻璃：方管框、中間的直料、膝蓋高的橫料、腰部一條霧面貼紙（怕人撞上去）"""
    P = rooms.fr(flat, line)
    (u0, u1), (z0, z1), n = h["span"], h["z"], h.get("panes") or 1
    out = [rooms.bar(name, P, flat, (u0 + u1) / 2, 0, z, u1 - u0, 0.09, f, frame) for z in (z0 + f / 2, z1 - f / 2)]
    out += [rooms.bar(name, P, flat, u, 0, (z0 + z1) / 2, f, 0.089, z1 - z0 - 2 * f, frame) for u in (u0 + f / 2, u1 - f / 2)]
    W = (u1 - u0 - 2 * f) / n
    for i in range(n):
        a = u0 + f + i * W
        if i:
            out.append(rooms.bar(name, P, flat, a, 0, (z0 + z1) / 2, f * 0.9, 0.088, z1 - z0 - 2 * f, frame))
        out.append(rooms.pane("玻璃", P, a + (0.02 if i else 0), a + W - (0.02 if i < n - 1 else 0), 0, z0 + f, z1 - f, gl))
        if band:
            out.append(rooms.pane("霧面貼紙", P, a + (0.025 if i else 0), a + W - (0.025 if i < n - 1 else 0), 0.004, 1.03, 1.09, rooms.glass("霧面貼紙", 0.62)))
    return out


def slidedoor(flat, line, t, h, frame, gl, side=1, handle=False):
    """玻璃自動門：兩片玻璃關著，上面一個機箱和感應器，地上一條軌道"""
    P = rooms.fr(flat, line)
    (u0, u1), (z0, z1), n = h["span"], h["z"], h.get("panes") or 1
    out, W, e = [], (u1 - u0 - 0.06) / n, 0.038
    out += [rooms.bar("自動門框", P, flat, u, 0, (z1 - 0.04) / 2, 0.03, 0.12, z1 - 0.04, frame) for u in (u0 + 0.015, u1 - 0.015)] + [rooms.bar("自動門框", P, flat, (u0 + u1) / 2, 0, z1 - 0.02, u1 - u0, 0.12, 0.04, frame)]
    top = z1 - 0.2
    out.append(rooms.bar("自動門機箱", P, flat, (u0 + u1) / 2, side * 0.055, z1 - 0.115, u1 - u0 - 0.02, 0.15, 0.17, frame, 0.006))
    out.append(rooms.bar("自動門感應器", P, flat, (u0 + u1) / 2, side * 0.145, z1 - 0.13, 0.17, 0.035, 0.05, M("黑塑膠"), 0.008))
    for i in range(n):
        a = u0 + 0.03 + i * W
        n0 = side * 0.02
        out += [rooms.bar("自動門", P, flat, u, n0, top / 2 + 0.006, e, 0.034, top - 0.012, frame) for u in (a + e / 2 + 0.003, a + W - e / 2 - 0.003)]
        out += [rooms.bar("自動門", P, flat, a + W / 2, n0, z, W - 2 * e, 0.032, q, frame) for z, q in ((0.055, 0.09), (top - 0.03, 0.06))]
        out.append(rooms.pane("玻璃", P, a + e, a + W - e, n0, 0.1, top - 0.06, gl))
        out.append(rooms.pane("霧面貼紙", P, a + e, a + W - e, n0 + side * 0.004, 1.03, 1.09, rooms.glass("霧面貼紙", 0.62)))
    out.append(rooms.bar("自動門軌道", P, flat, (u0 + u1) / 2, side * 0.02, 0.003, u1 - u0, 0.07, 0.007, brushed()))
    return out


def glassdoor(w, h, leaf):
    """提款區通往大廳的玻璃門：上下鋁框、一支直把手"""
    a, gl = kit.MATS["門面鋁框"], kit.MATS["門面玻璃"]
    out = [box("玻璃門", (w / 2, 0, z), (w, 0.036, q), a, r=0.003) for z, q in ((0.06, 0.12), (h - 0.035, 0.07))] + [box("玻璃門", (x, 0, h / 2 + 0.025), (0.045, 0.035, h - 0.19), a, r=0.003) for x in (0.0225, w - 0.0225)]
    out.append(new("玻璃", [(0.045, 0, 0.12), (w - 0.045, 0, 0.12), (w - 0.045, 0, h - 0.07), (0.045, 0, h - 0.07)], [(0, 1, 2, 3)], gl))
    for s in (-1, 1):
        out += [rod("門把", (w - 0.1, s * 0.055, 0.85), (w - 0.1, s * 0.055, 1.25), 0.0125, brushed(), 22)] + [rod("門把", (w - 0.1, s * 0.0, z), (w - 0.1, s * 0.055, z), 0.008, brushed(), 14) for z in (0.9, 1.2)]
    out.append(new("霧面貼紙", [(0.05, 0.004, 1.03), (w - 0.05, 0.004, 1.03), (w - 0.05, 0.004, 1.09), (0.05, 0.004, 1.09)], [(0, 1, 2, 3)], rooms.glass("霧面貼紙", 0.62)))
    return [group("玻璃門", out)]


def toiletdoor(w, h, leaf):
    """廁所門：木紋美耐板、下面一塊通風百葉、水平把手"""
    m = surface("廁所門木皮", "#8a7156", "oak_veneer_01", 0.9, keep=0.22, detail=0.8, rough=(0.3, 0.46), dirt=0.2, low=0.45, smudge=("Fingerprints006", 0.7, 0.4), scratch=("Scratches002", 0.7, 0.3), turn=(math.pi / 2, 0, 0))
    st, al = brushed(), M("鋁")
    out = [box("廁所門", (w / 2, 0, h / 2 + 0.2), (w, 0.038, h - 0.4), m, r=0.002), box("廁所門", (w / 2, 0, 0.06), (w, 0.038, 0.12), m, r=0.002)]
    out += [box("廁所門", (x, 0, 0.26), (0.16, 0.0375, 0.28), m, r=0.001) for x in (0.08, w - 0.08)]
    out += [box("通風百葉", (w / 2, 0, 0.14 + 0.024 * i), (w - 0.33, 0.024, 0.003), al, r=0.0008, tilt=(38, 0)) for i in range(11)]
    out += [box("通風框", (w / 2, s * 0.02, z), (w - 0.31, 0.006, 0.02), al, r=0.002) for s in (-1, 1) for z in (0.125, 0.395)] + [box("通風框", (x, s * 0.02, 0.26), (0.02, 0.006, 0.25), al, r=0.002) for s in (-1, 1) for x in (0.165, w - 0.165)]
    for s in (-1, 1):
        out += [slab("門把", (w - 0.065, s * 0.0215, 1.0), (0.045, 0.006, 0.16), st, 0.02, 0.002, face="y"), rod("門把", (w - 0.065, s * 0.02, 1.03), (w - 0.065, s * 0.062, 1.03), 0.009, st, 18), rod("門把", (w - 0.065, s * 0.06, 1.03), (w - 0.185, s * 0.058, 1.03), 0.0085, st, 18)]
    out += [rod("鉸鏈", (0.0, 0.021, z - 0.05), (0.0, 0.021, z + 0.05), 0.0068, st, 14) for z in (0.25, h / 2, h - 0.25)]
    return [group("廁所門", out)]


# ---------- 外殼 ----------
def bank_shell(S):
    wall = rooms.paint("銀行牆", "#c7c2b5", dirt=0.22, scuff=0.35, drip=0.06, damp=0.1)
    stone = rooms.tiles("門面石板", "#857a6b", 0.6, 0.3, gap=0.004, grout="#5f584d", vary=0.07, rough=(0.16, 0.3), dirt=0.35, drip=0.3, face=("Granite001A", 0.8, 0.7))
    alu = surface("門面鋁框", "#8f8f8a", rough=(0.3, 0.44), metal=0.95, dirt=0.18, smudge=("Fingerprints006", 0.6, 0.35))
    gl = rooms.glass("門面玻璃", 0.03)
    panel = surface("隔間板白", "#c4c1b6", rough=(0.35, 0.5), dirt=0.2, low=0.2)
    wc = rooms.tiles("銀行廁所磚", "#c7c3b5", 0.3, 0.3, gap=0.003, grout="#8c877a", vary=0.05, rough=(0.08, 0.2), tilt=0.006, dirt=0.3, damp=0.25, drip=0.2, band=(1.2, 1.3, "#8a7a63"))
    surface("隔間板", "#9a9484", "Plastic004", 0.6, detail=0.3, rough=(0.26, 0.4), bump=0.00012, dirt=0.12, low=0.4, smudge=("Fingerprints006", 0.8, 0.4), scratch=("Scratches002", 0.9, 0.3))
    edge = surface("隔間板邊", "#4a4740", rough=(0.4, 0.55), dirt=0.2)
    frame = surface("廁所門框漆", "#8d8574", rough=(0.35, 0.5), dirt=0.25, low=0.3)
    gate = surface("門檻石", "#6f6b62", "Granite001A", 0.5, rough=(0.2, 0.4), dirt=0.4)

    def walls(w):
        return {"臨馬路的門面": (wall, stone, alu), "提款區的玻璃隔間": (panel, panel, alu), "廁所前面的牆": (wc, wall, frame), "廁所旁邊的牆": (wc, wall, None), "右邊的牆": (wall, wall, None),
                "廁所隔間": (kit.MATS["隔間板"], kit.MATS["隔間板"], edge), "廁所隔間的側板": (kit.MATS["隔間板"], kit.MATS["隔間板"], edge)}.get(w["name"], (wall, wall, None))

    def hole(w, h):
        n, flat, line, t = h.get("name") or "", isinstance(w["x"], list), None, None
        if n == "自動門框":
            return dict(make=lambda flat, line, t, h: slidedoor(flat, line, t, h, alu, gl), portal=(0.1, (0, 1, 0)))
        if n == "提款區的門框":
            return dict(make=lambda flat, line, t, h: slidedoor(flat, line, t, h, alu, gl), portal=(0.1, (0, 1, 0)))
        if n == "提款區通大廳的門框":
            return dict(frame=dict(mat=alu, wide=0.045, deep=0.09))
        if n == "廁所門框":
            return dict(frame=dict(mat=frame, wide=0.055, deep=0.13, sill=gate))
        if w["name"] in ("臨馬路的門面", "提款區的玻璃隔間"):
            q = dict(make=lambda flat, line, t, h: shopglass(flat, line, t, h, alu, gl))
            return {**q, "portal": (0.1, (0, 1, 0))} if w["name"] == "臨馬路的門面" else q
        return {}
    floor = rooms.tiles("拋光石英磚", "#aca493", 0.6, 0.6, gap=0.002, grout="#7d7464", vary=0.035, rough=(0.09, 0.24), tilt=0.0035, dirt=0.35, face=("Marble014", 1.7, 0.4))
    out = rooms.shell(S, dict(
        floor={"bank": floor, "arcade": rooms.tiles("騎樓地磚", "#8c7f6f", 0.3, 0.3, gap=0.004, grout="#5e574c", vary=0.12, rough=(0.35, 0.6), dirt=0.6, stain="#4a4234", bump=0.0014, odd=("#7d766c", 0.05))},
        ceil={"bank": rooms.boards("輕鋼架天花板"), "arcade": rooms.paint("騎樓天花板", "#bdb8aa", dirt=0.5, scuff=0, stain="#7d7052")},
        wall=walls, hole=hole, doors={"提款區的拉門": glassdoor, "廁所門": toiletdoor, "隔間門": stall_door}, stretch={"arcade": ((-22, 22), (-3.6, -0.12)), "臨馬路的門面": (-4.62, 5.12), "提款區後面的牆": (-4.62, -1.57), "提款區的玻璃隔間": (0, 2.81), "廁所前面的牆": (2.5, 5.12), "廁所旁邊的牆": (10.4, 13.42)}))
    # 地板底下墊一塊暗的，門面底下補石頭門檻
    out += [box("樓板", (0.25, 6.65, -0.06), (9.6, 13.6, 0.1), surface("樓板", "#3f3d39", rough=(0.8, 1.0)), r=0), box("門檻石", (0.25, -0.06, -0.0045), (9.6, 0.128, 0.01), gate, r=0.001)]
    # 廁所地磚：跟大廳不一樣，小塊、防滑
    out.append(new("廁所地", [(2.6, 10.4, 0.003), (5, 10.4, 0.003), (5, 13.3, 0.003), (2.6, 13.3, 0.003)], [(0, 1, 2, 3)], rooms.tiles("銀行廁所地磚", "#7c7568", 0.2, 0.2, gap=0.004, grout="#4f493f", vary=0.12, rough=(0.3, 0.5), dirt=0.55, wet=[(3.3, 11.2, 0.18), (3.0, 11.9, 0.14)], bump=0.0012)))
    # 踢腳線、天花板收邊
    sk = surface("石材踢腳", "#6d6456", "Granite001A", 0.6, keep=0.3, rough=(0.14, 0.3), dirt=0.3)
    L = [((-4.494, 1.43), (0.012, 2.86)), ((-4.494, 8.1), (0.012, 10.4)), ((4.994, 5.15), (0.012, 10.3)), ((0, 13.294), (5.0, 0.012)), ((-3.05, 2.804), (2.9, 0.012)), ((-3.05, 2.916), (2.9, 0.012)), ((3.24, 10.294), (1.38, 0.012)), ((2.494, 11.8), (0.012, 2.98))]
    out += [box("石材踢腳", (x, y, 0.05), (w, d, 0.1), sk, r=0.002) for (x, y), (w, d) in L]
    tr = M("鋁")
    for a, b in (((-4.5, 0), (5, 0)), ((5, 0), (5, 13.3)), ((-4.5, 13.3), (5, 13.3)), ((-4.5, 0), (-4.5, 13.3))):
        x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        out.append(box("天花板收邊", (x + (0.01 if a[0] == b[0] == -4.5 else -0.01 if a[0] == b[0] else 0), y + (0.01 if a[1] == b[1] == 0 else -0.01 if a[1] == b[1] else 0), 2.843), (abs(b[0] - a[0]) or 0.02, abs(b[1] - a[1]) or 0.02, 0.014), tr, r=0.002))
    return out


DO["SET21"]["不用做"] = ("鐵捲門的橫條", "騎樓的柱子", "騎樓外緣的樑", "對面的騎樓", "對面的店面（留白）", "對面的招牌（留白）", "對面的樓上", "號碼牌吊桿", "警衛的高腳桌腳", "廁所洗手台櫃子")


# ---------- 外面的街 ----------
PLAIN = ("#aaa69b", "#5a1a17", "#6b1f1c")                      # 白色和紅色的車不加金屬粉


def scooter(color="#4b5053", seed=1, helmet=None):
    """機車：車頭朝 +y，兩輪在 y=0 和 1.22。照一般 125 的比例，沒有任何牌子"""
    g = random.Random(seed)
    pa = surface("機車漆 " + color, color, rough=(0.16, 0.34), coat=0.45, metal=0.0 if color in PLAIN else 0.35, dirt=0.5, spots=0.35, scratch=("Scratches002", 0.5, 0.45), low=0.7)
    bk, tyre, st = surface("機車黑塑膠", "#242628", rough=(0.42, 0.62), dirt=0.35), surface("輪胎", "#1b1b1c", rough=(0.7, 0.88), dirt=0.45), M("鍍鉻")
    vin = surface("機車坐墊", "#1f2021", "Leather011", 0.35, detail=0.3, rough=(0.36, 0.52), dirt=0.2)
    out = []
    for y in (0.0, 1.22):
        out.append(lathe("機車輪", [(0.135, -0.044), (0.19, -0.05), (0.215, -0.034), (0.222, 0), (0.215, 0.034), (0.19, 0.05), (0.135, 0.044)], (0, y, 0.222), tyre, 48, tilt=(0, 90)))
        out.append(lathe("機車輪框", [(0, -0.03), (0.03, -0.034), (0.05, -0.02), (0.115, -0.018), (0.138, -0.036), (0.138, 0.036), (0.115, 0.018), (0.05, 0.02), (0.03, 0.034), (0, 0.03)], (0, y, 0.222), surface("機車輪框", "#8b8c8c", rough=(0.3, 0.5), metal=0.7, dirt=0.45), 40, tilt=(0, 90)))

    def ring(y, w, z0, z1, e=0.42, n=36):
        return [(math.copysign(abs(math.cos(q)) ** e, math.cos(q)) * w / 2, y, (z0 + z1) / 2 + math.copysign(abs(math.sin(q)) ** e, math.sin(q)) * (z1 - z0) / 2) for q in np.linspace(0, TAU, n, endpoint=False)]
    out.append(loft("機車車身", [ring(y, *q) for y, *q in ((-0.36, 0.09, 0.62, 0.70), (-0.3, 0.17, 0.55, 0.745), (-0.18, 0.25, 0.47, 0.765), (0.0, 0.31, 0.4, 0.765), (0.2, 0.34, 0.34, 0.75), (0.38, 0.33, 0.3, 0.72), (0.52, 0.29, 0.28, 0.66), (0.58, 0.24, 0.29, 0.56))], pa, sharp=60))
    out.append(loft("機車底盤", [ring(y, *q) for y, *q in ((-0.12, 0.2, 0.3, 0.45), (0.1, 0.25, 0.2, 0.42), (0.45, 0.27, 0.17, 0.34), (0.85, 0.26, 0.2, 0.3), (0.98, 0.2, 0.24, 0.32))], bk, sharp=60))
    out.append(loft("機車坐墊", [ring(y, *q, 0.5) for y, *q in ((-0.26, 0.17, 0.745, 0.80), (-0.16, 0.25, 0.75, 0.845), (0.05, 0.27, 0.75, 0.85), (0.2, 0.28, 0.745, 0.825), (0.38, 0.25, 0.73, 0.8), (0.5, 0.17, 0.7, 0.755))], vin, sharp=70))
    out.append(slab("機車踏板", (0, 0.72, 0.31), (0.29, 0.36, 0.03), bk, 0.03, 0.006))
    # 前面的擋風板：往前鼓的一片，中間厚兩邊薄
    R = []
    for z, w, y, b, th in ((0.29, 0.26, 0.9, 0.05, 0.05), (0.42, 0.36, 0.92, 0.09, 0.06), (0.6, 0.42, 0.95, 0.13, 0.07), (0.78, 0.40, 0.955, 0.13, 0.08), (0.9, 0.30, 0.95, 0.10, 0.08), (0.98, 0.18, 0.955, 0.07, 0.07)):
        a = np.linspace(-1, 1, 15)
        R.append([(w / 2 * t, y + b * (1 - t * t), z) for t in a] + [(w / 2 * t * 0.96, y + b * (1 - t * t) - th * (1 - 0.7 * t * t), z) for t in a[::-1]])
    out.append(loft("機車擋板", R, pa, sharp=50))
    out.append(loft("機車擋板內側", [[(x * 0.8, y - 0.012, z) for x, y, z in r] for r in R[1:5]], bk, sharp=50))
    # 車殼一片一片接起來的縫，擋風板兩邊的黑色包邊
    gap = surface("車殼縫", "#0d0e0f", rough=(0.7, 0.9))
    rows = ((0.29, 0.26, 0.9), (0.42, 0.36, 0.92), (0.6, 0.42, 0.95), (0.78, 0.40, 0.955), (0.9, 0.30, 0.95), (0.98, 0.18, 0.955))
    out += [things.real(tube("擋板包邊", [(s * w / 2, y - 0.003, z) for z, w, y in rows], 0.0055, bk)) for s in (-1, 1)]
    for z, w, y, b in ((0.505, 0.391, 0.935, 0.11), (0.925, 0.265, 0.952, 0.0915)):
        out.append(things.real(tube("車殼縫", [(w / 2 * q, y + b * (1 - q * q) + 0.0012, z + 0.02 * (1 - q * q)) for q in np.linspace(-0.97, 0.97, 17)], 0.0022, gap)))
    side = [(y, *q) for y, *q in ((-0.3, 0.17, 0.55, 0.745), (-0.18, 0.25, 0.47, 0.765), (0.0, 0.31, 0.4, 0.765), (0.2, 0.34, 0.34, 0.75), (0.38, 0.33, 0.3, 0.72), (0.52, 0.29, 0.28, 0.66))]
    for s in (-1, 1):
        out.append(things.real(tube("車殼縫", [(s * (w / 2 + 0.0008), y, z0 + (z1 - z0) * 0.52) for y, w, z0, z1 in side], 0.0022, gap)))
        out.append(slab("車殼貼紙（留白）", (s * 0.169, 0.2, 0.63), (0.003, 0.15, 0.028), surface("車殼貼紙", "#8f8a7c", rough=(0.3, 0.5), dirt=0.4), 0.006, 0.0008, face="x", turn=s * -2))
    # 前土除：包住輪子上半，兩邊往下摺
    prof = [(-0.07, -0.075), (-0.069, -0.035), (-0.06, -0.008), (-0.035, 0.006), (0, 0.011), (0.035, 0.006), (0.06, -0.008), (0.069, -0.035), (0.07, -0.075)]
    a = [math.radians(q) for q in np.linspace(22, 168, 20)]
    e = lambda i: 1 - 0.5 * max(0, (abs(i - 9.5) - 6.5) / 3)     # 前後兩頭收一點
    P = [[(x * (0.9 + 0.1 * e(i)), 1.22 + math.cos(q) * (0.252 + d * e(i)), 0.222 + math.sin(q) * (0.252 + d * e(i))) for x, d in prof] for i, q in enumerate(a)]
    f = new("前土除", [v for r in P for v in r], [(i * 9 + j, i * 9 + j + 1, (i + 1) * 9 + j + 1, (i + 1) * 9 + j) for i in range(19) for j in range(8)], pa, True, sharp=180)
    f.modifiers.new("t", "SOLIDIFY").thickness = 0.005
    out.append(f)
    # 前叉：兩支黑管，上半截有車殼包著，伸進擋風板裡
    out += [rod("前叉", (s * 0.078, 1.222, 0.222), (s * 0.064, 1.06, 0.7), 0.019, M("鐵灰"), 20) for s in (-1, 1)] + [lathe("前輪軸蓋", [(0, -0.012), (0.022, -0.01), (0.024, 0), (0, 0.004)], (s * 0.095, 1.222, 0.222), M("鐵灰"), 20, tilt=(0, 90)) for s in (-1, 1)]
    out.append(loft("前叉蓋", [[(math.copysign(abs(math.cos(q)) ** 0.6, math.cos(q)) * w, y + math.copysign(abs(math.sin(q)) ** 0.6, math.sin(q)) * d, z) for q in np.linspace(0, TAU, 28, endpoint=False)] for z, y, w, d in ((0.455, 1.145, 0.092, 0.05), (0.56, 1.11, 0.098, 0.055), (0.68, 1.07, 0.1, 0.055), (0.78, 1.03, 0.09, 0.05))], bk, sharp=60))
    # 擋風板中間一塊黑色飾板和喇叭孔
    out += [loft("車頭飾板", [[(x * w, 0.955 + b + 0.012 - 0.03 * x * x, z) for x in np.linspace(-1, 1, 9)] + [(x * w, 0.955 + b - 0.02 - 0.03 * x * x, z) for x in np.linspace(1, -1, 9)] for z, w, b in ((0.7, 0.03, 0.13), (0.76, 0.065, 0.128), (0.84, 0.085, 0.112), (0.9, 0.07, 0.098))], bk, sharp=40)] + [slab("喇叭孔", (0, 1.103 - 0.02 * i, 0.79 + 0.022 * i), (0.09 - 0.012 * i, 0.004, 0.007), M("鐵灰"), 0.002, 0.001, face="y") for i in range(3)]
    # 把手、儀表、大燈、後照鏡、煞車拉桿
    out.append(loft("機車龍頭", [[(math.cos(q) * w, y + math.sin(q) * d, z) for q in np.linspace(0, TAU, 28, endpoint=False)] for z, w, d, y in ((0.95, 0.07, 0.05, 0.96), (0.99, 0.13, 0.085, 0.975), (1.04, 0.145, 0.095, 0.975), (1.075, 0.11, 0.07, 0.96), (1.09, 0.06, 0.04, 0.95))], pa, sharp=60))
    lamp = surface("大燈反光碗", "#b9bcbc", rough=(0.08, 0.2), metal=1)
    out += [lathe("大燈反光碗", [(0, -0.026), (0.012, -0.026), (0.013, -0.02), (0.034, -0.014), (0.052, 0.002), (0.058, 0.014)], (0, 1.052, 1.025), lamp, 40, tilt=(-90, 0)), lathe("大燈圈", [(0.056, 0.004), (0.06, 0.017), (0.066, 0.018), (0.069, 0.008), (0.067, -0.02)], (0, 1.052, 1.025), st, 40, tilt=(-90, 0)),
            lathe("大燈泡", [(0, 0.004), (0.006, 0.002), (0.009, -0.006), (0.009, -0.022)], (0, 1.052, 1.025), surface("大燈泡", "#8f8f8a", rough=(0.1, 0.2)), 20, tilt=(-90, 0)), lathe("大燈玻璃", [(0, 0.03), (0.03, 0.027), (0.05, 0.02), (0.058, 0.013)], (0, 1.052, 1.025), rooms.glass("機車燈玻璃", dirt=0.12), 40, tilt=(-90, 0))]
    for s in (-1, 1):
        out += [rod("機車把手", (s * 0.11, 0.965, 1.035), (s * 0.31, 0.915, 1.035), 0.0125, M("鐵灰"), 16), rod("握把", (s * 0.21, 0.94, 1.035), (s * 0.335, 0.909, 1.035), 0.0175, bk, 20), rod("煞車拉桿", (s * 0.18, 0.975, 1.03), (s * 0.325, 0.955, 1.02), 0.0055, st, 10)]
        out += [tube("後照鏡桿", [(s * 0.17, 0.955, 1.045), (s * 0.2, 0.95, 1.13), (s * 0.25, 0.945, 1.2)], 0.0055, bk), lathe("後照鏡", [(0, 0.012), (0.045, 0.01), (0.058, 0.002), (0.056, -0.008), (0.05, -0.0095), (0, -0.0095)], (s * 0.265, 0.94, 1.235), bk, 28, turn=s * 6, tilt=(90, 0))]
        out.append(slab("前方向燈", (s * 0.145, 1.0, 0.86), (0.035, 0.05, 0.07), surface("方向燈", "#a8641f", rough=(0.12, 0.25), coat=0.4), 0.01, 0.005, turn=s * -34))
    out += [things.real(tube("機車後扶手", [(-0.1, -0.12, 0.775), (-0.125, -0.24, 0.8), (-0.1, -0.36, 0.815), (0, -0.395, 0.82), (0.1, -0.36, 0.815), (0.125, -0.24, 0.8), (0.1, -0.12, 0.775)], 0.0125, st))]
    # 尾巴：尾燈、車牌（空白）、排氣管、傳動箱、中柱
    out += [slab("尾燈", (0, -0.355, 0.67), (0.13, 0.03, 0.055), surface("尾燈紅", "#6d1a17", rough=(0.1, 0.22), coat=0.5), 0.016, 0.006, face="y"), slab("車牌（留白）", (0, -0.35, 0.51), (0.26, 0.004, 0.14), surface("車牌", "#c3c1b8", rough=(0.3, 0.5), dirt=0.35), 0.008, 0.001, face="y", tilt=(-16, 0)), box("車牌架", (0, -0.32, 0.55), (0.06, 0.05, 0.12), bk, r=0.006)]
    out += [lathe("排氣管", [(0, -0.2), (0.03, -0.2), (0.045, -0.185), (0.05, -0.12), (0.05, 0.13), (0.038, 0.19), (0.018, 0.21)], (0.175, -0.04, 0.27), surface("排氣管", "#4d4f50", rough=(0.35, 0.55), metal=0.6, dirt=0.4), 28, tilt=(-86, 0)), slab("排氣管護片", (0.226, -0.03, 0.29), (0.008, 0.24, 0.06), st, 0.02, 0.003, face="x"), slab("傳動箱", (-0.135, 0.16, 0.26), (0.08, 0.46, 0.13), surface("傳動箱", "#77797a", rough=(0.4, 0.6), metal=0.5, dirt=0.5), 0.05, 0.012, face="x")]
    out += [rod("中柱", (s * 0.08, 0.32, 0.22), (s * 0.14, 0.26, 0.012), 0.011, M("鐵灰"), 12) for s in (-1, 1)]
    if helmet:                                                  # 安全帽掛在後照鏡上，或扣在坐墊上
        o = traces.helmet(helmet)[0]
        out.append(put(o, (0.268, 0.925, 1.142), 40, (9, 11)) if seed % 2 else put(o, (0.0, 0.05, 0.846), 170))
    q = group("停在騎樓外的機車", [things.real(o) if o.type != "MESH" else o for o in out])
    return [q]


@part("停在騎樓外的機車")
def scooters(p, at, turn, k):
    s = k + (4 if at[0] > 0 else 0)
    c, h = (("#4b5053", "#2f3440"), ("#1f2124", None), ("#3d4a54", "#8f8c83"), ("#26352f", None), ("#5a1a17", "#232529"), ("#1f2c38", None), ("#aaa69b", "#4a4f55"))[s % 7]
    return stamp(("機車", s % 7), lambda: scooter(c, s + 1, h), (at[0], at[1], -0.12), turn + (s * 7) % 9 - 4, tilt=(0, (s * 5) % 5 - 2))


def shopin(x, w, y, H, seed):
    """對面店裡：天花板兩排燈、靠後面和兩邊的貨架、中間一座矮架、一格一格的東西。隔著一條馬路和兩層玻璃看，有東西就好，不用細"""
    g = random.Random(seed * 7)
    L, R, D = x - w / 2 + 0.12, x + w / 2 - 0.12, 3.35
    wl, fl = surface("對面店裡牆", "#a39e90", rough=(0.6, 0.8), dirt=0.35), surface("對面店裡地板", "#8d8678", rough=(0.18, 0.4), dirt=0.35)
    rack = surface("對面貨架", "#b3b0a6", rough=(0.4, 0.6), dirt=0.3)
    goods = [surface("對面貨 " + c, c, rough=(0.3, 0.6), dirt=0.2) for c in ("#7a352c", "#35505f", "#a78b48", "#53624a", "#bdb7a6", "#3f3b36", "#8d6142", "#cfcabb", "#5d4a58")]
    zc = 2.86
    out = [box("對面店裡", (x, y - D / 2 - 0.005, 0.0), (R - L - 0.05, D - 0.01, 0.03), fl, r=0), box("對面店裡", (x, y - D / 2, zc + 0.03), (R - L, D, 0.06), wl, r=0)] + [box("對面店裡", (s, y - D / 2, zc / 2), (0.05, D, zc), wl, r=0) for s in (L, R)]
    tube_ = lit("對面店裡的燈管%d" % (seed % 2), kelvin((5400, 4300)[seed % 2]), {"L1": 15, "L2": 15, "L3": 0})
    out += [box("對面店裡的燈管", (x, y - q, zc - 0.03), (R - L - 0.9, 0.1, 0.05), tube_, r=0) for q in (0.9, 2.3)]

    def fill(x0, x1, yy, z, top):
        """一層架子上的東西：寬窄高低都不一樣，偶爾空一格"""
        q = x0
        while q < x1 - 0.06:
            u, h = g.uniform(0.07, 0.24), g.uniform(0.45, 0.92) * top
            u = min(u, x1 - q)
            if g.random() < 0.9:
                out.append(box("對面的貨", (q + u / 2, yy + g.uniform(-0.03, 0.03), z + h / 2), (u - 0.012, 0.2, h), g.choice(goods), r=0))
            q += u
    for z in (0.12, 0.55, 0.98, 1.41, 1.84):                   # 靠後面那一排
        out.append(box("對面貨架", (x, y - D + 0.24, z), (R - L - 0.2, 0.36, 0.025), rack, r=0))
        fill(L + 0.14, R - 0.14, y - D + 0.26, z + 0.013, 0.36)
    m = x + (0.55 if seed % 2 else -0.5)                         # 中間的矮架，兩層半
    out += [box("對面貨架", (m, y - 1.55, z), (w * 0.44, 0.44, 0.025), rack, r=0) for z in (0.1, 0.5, 0.9, 1.28)]
    for z in (0.1, 0.5, 0.9):
        fill(m - w * 0.21, m + w * 0.21, y - 1.42, z + 0.013, 0.33)
    # 玻璃上貼著的空白海報，邊邊有點翹
    pp = surface("對面海報（留白）", "#b9b3a2", rough=(0.4, 0.6), dirt=0.3)
    out += [box("對面海報（留白）", (x + u, y + 0.035, z), (pw, 0.004, ph), pp, r=0) for u, z, pw, ph in ((-w / 2 + 0.95 + 0.1 * (seed % 3), 1.62, 0.52, 0.74), (w / 2 - 1.0, 1.5 + 0.06 * (seed % 2), 0.42, 0.6))]
    return [join("對面店裡", out[:4] + out[6:])] + out[4:6]


def shophouse(x, w, floors, color, seed):
    """對面的透天店面：樓下騎樓和鐵捲門或玻璃店面，樓上磁磚外牆、鋁窗、鐵窗、冷氣室外機。朝 +y，招牌都是空白的"""
    g = random.Random(seed)
    y, zb, H = -15.2, 3.5, 3.1
    wall = rooms.tiles("對面磁磚" + color, color, 0.22, 0.06, gap=0.005, grout="#8a8478", vary=0.12, rough=(0.3, 0.55), shift=0.5, dirt=0.5, drip=0.6)
    al, dk, wd = surface("對面鋁窗", "#8f908c", rough=(0.4, 0.6), metal=0.6, dirt=0.4), surface("對面暗處", "#2e2d2b", rough=(0.6, 0.8)), surface("對面窗玻璃", "#4c5459", rough=(0.08, 0.2), spec=0.8, dirt=0.3)
    top = zb + floors * H + 0.9
    out = [box("對面的樓上", (x, y - 2, (zb + top) / 2), (w, 4, top - zb), wall, r=0)]
    out += [box("對面的柱子", (x + s * (w / 2 - 0.25), y - 0.23, zb / 2), (0.5, 0.5, zb), wall, r=0.01) for s in (-1, 1)] + [box("對面騎樓的天花板", (x, y - 1.8, zb - 0.1), (w - 0.03, 3.6, 0.2), surface("對面騎樓頂", "#a39d8e", rough=(0.7, 0.9), dirt=0.5), r=0)]
    out += [box("對面店面後牆", (x, y - (3.3 if seed % 3 == 0 else 6.7), zb / 2), (w - 0.05, 0.1, zb), surface("對面店裡", "#5d5a52", rough=(0.6, 0.8), dirt=0.5), r=0)] + [box("對面隔間牆", (x + s * (w / 2 - 0.056), y - 1.7, zb / 2), (0.1, 3.0, zb), surface("對面騎樓牆", "#8a8476", rough=(0.6, 0.8), dirt=0.6), r=0) for s in (-1, 1)]
    if seed % 3 == 0:                                            # 鐵捲門拉下來的那一家
        out.append(new("對面鐵捲門", [(x - w / 2 + 0.4, y - 3.2, 0), (x + w / 2 - 0.4, y - 3.2, 0), (x + w / 2 - 0.4, y - 3.2, 3), (x - w / 2 + 0.4, y - 3.2, 3)], [(3, 2, 1, 0)], rooms.tiles("對面鐵捲門", "#8f8d84", 4.0, 0.08, gap=0.012, grout="#55534c", vary=0.03, rough=(0.4, 0.6), dirt=0.5)))
    else:
        out += [box("對面店面框", (x, y - 3.16, 0.15), (w - 0.8, 0.06, 0.3), al, r=0)] + [box("對面店面框", (x + u, y - 3.16, 1.5), (0.06, 0.06, 2.4), al, r=0) for u in (-w / 2 + 0.45, -0.5, 0.6, w / 2 - 0.45)]
        out += [box("對面店面框", (x, y - 3.16, 2.76), (w - 0.8, 0.07, 0.14), al, r=0), new("對面店面玻璃", [(x - w / 2 + 0.45, y - 3.2, 0.3), (x + w / 2 - 0.45, y - 3.2, 0.3), (x + w / 2 - 0.45, y - 3.2, 2.7), (x - w / 2 + 0.45, y - 3.2, 2.7)], [(3, 2, 1, 0)], rooms.glass("對面店面玻璃", dirt=0.12))]
        out += shopin(x, w, y - 3.24, zb, seed)
    c = ("#5f2c26", "#a39a7d", "#2c4454", "#4f5f47", "#8f897c")[seed % 5]
    n = lit("對面招牌 " + c, kit.lin(c), {"L1": 0.0, "L2": 2.6, "L3": 0.25})
    sg = surface("招牌底 " + c, c, rough=(0.3, 0.5), dirt=0.3)
    out += [box("對面的招牌（留白）", (x, y + 0.16, zb + 0.42), (w - 0.35, 0.26, 0.74), sg, r=0.01), new("對面招牌的光", [(x - w / 2 + 0.24, y + 0.3, zb + 0.09), (x + w / 2 - 0.24, y + 0.3, zb + 0.09), (x + w / 2 - 0.24, y + 0.3, zb + 0.75), (x - w / 2 + 0.24, y + 0.3, zb + 0.75)], [(3, 2, 1, 0)], n)]
    out[-1]["only"] = "L2,L3"
    W, q = w - 0.35, surface("招牌淺色塊", "#a7a293", rough=(0.35, 0.55), dirt=0.3)
    k = surface("招牌深色塊", "#3a3835", rough=(0.35, 0.55), dirt=0.3)
    out += [box("招牌色塊（留白）", (x - W * 0.36, y + 0.3, zb + 0.42), (0.48, 0.03, 0.48), (q, k)[seed % 2], r=0.005), box("招牌色塊（留白）", (x + W * (0.08 if seed % 3 else 0.02), y + 0.3, zb + 0.49), (W * (0.5 if seed % 3 else 0.4), 0.03, 0.26), q, r=0.005), box("招牌色塊（留白）", (x + W * 0.1, y + 0.3, zb + 0.22), (W * 0.42, 0.03, 0.09), (k, q)[seed % 2], r=0.005)]
    out.append(box("直的招牌（留白）", (x + w / 2 - 0.35, y + 0.75, zb + H * 1.4), (0.18, 0.9, 2.4), surface("招牌底 " + ("#99927f", "#4a322b", "#324b55")[seed % 3], ("#99927f", "#4a322b", "#324b55")[seed % 3], rough=(0.3, 0.5), dirt=0.35), r=0.01))
    for f in range(floors):
        z = zb + 1.05 + H * f + (0.55 if f == 0 else 0)
        for u in (-w * 0.24, w * 0.2):
            ww, hh = 1.35, 1.25
            out += [box("對面的窗", (x + u, y + 0.005, z + hh / 2), (ww, 0.05, hh), wd, r=0)] + [box("對面的窗框", (x + u, y + 0.035, z + q), (ww + 0.06, 0.04, 0.05), al, r=0) for q in (0, hh)] + [box("對面的窗框", (x + u + q, y + 0.036, z + hh / 2), (0.05, 0.04, hh), al, r=0) for q in (-ww / 2, 0, ww / 2)]
            if g.random() < 0.55:                                # 鐵窗：一格一格凸出來
                b = surface("對面鐵窗", "#a7a598", rough=(0.4, 0.6), metal=0.5, dirt=0.5)
                out += [box("鐵窗", (x + u + q, y + 0.34, z + hh / 2 - 0.05), (0.02, 0.02, hh + 0.35), b, r=0) for q in np.linspace(-ww / 2 - 0.1, ww / 2 + 0.1, 9)] + [box("鐵窗", (x + u, y + 0.34, z + q), (ww + 0.24, 0.024, 0.024), b, r=0) for q in (-0.22, 0.3, 0.8, hh + 0.12)] + [box("鐵窗", (x + u, y + 0.18, z + hh + 0.13), (ww + 0.3, 0.36, 0.02), b, r=0)]
            elif g.random() < 0.6:
                out.append(box("冷氣室外機", (x + u + 0.9, y + 0.2035, z - 0.1), (0.75, 0.3, 0.55), surface("室外機", "#b5b2a6", rough=(0.45, 0.65), dirt=0.45), r=0.01))
    out += [rod("雨水管", (x - w / 2 + 0.12, y + 0.06, 0.2), (x - w / 2 + 0.12, y + 0.06, top), 0.045, surface("雨水管", "#8d8a80", rough=(0.5, 0.7), dirt=0.5), 12)]
    return out


@part("外面")
def bank_out(S):
    """騎樓的柱子和樑、柏油路、停車格、對面一整排透天店面、路燈和電線"""
    pil = rooms.tiles("騎樓柱磚", "#9a8f7e", 0.2, 0.2, gap=0.004, grout="#6a6356", vary=0.09, rough=(0.2, 0.4), dirt=0.5, drip=0.3)
    beam = rooms.paint("騎樓樑漆", "#aca592", dirt=0.45, scuff=0, drip=0.5)
    out = [box("騎樓的柱子", (x, -3.35, 1.75), (0.5, 0.5, 3.5), pil, r=0.008) for x in (-19.5, -14.6, -9.7, -4.8, 0.1, 5.0, 9.9, 14.8, 19.7)] + [box("騎樓外緣的樑", (0, -3.42, 3.35), (44, 0.4, 0.62), beam, r=0.008), box("騎樓隔壁", (-13.4, -0.06, 1.75), (17.5, 0.12, 3.5), beam, r=0), box("騎樓隔壁", (13.9, -0.06, 1.75), (17.5, 0.12, 3.5), beam, r=0), box("騎樓門面上方", (0.25, -0.13, 3.18), (9.8, 0.02, 0.64), surface("門面招牌底（留白）", "#7d8a83", rough=(0.3, 0.45), dirt=0.25), r=0)]
    road = surface("柏油", "#4b4b4a", "Asphalt031", 2.2, keep=0.3, detail=1.0, rough=(0.75, 0.95), bump=0.003, dirt=0.45)
    out.append(new("馬路", [(-40, -15.2, -0.12), (40, -15.2, -0.12), (40, -3.6, -0.12), (-40, -3.6, -0.12)], [(0, 1, 2, 3)], road))
    curb, wh = surface("路緣石", "#8d897e", rough=(0.7, 0.9), dirt=0.55), surface("標線", "#b7b4a8", rough=(0.6, 0.8), dirt=0.5)
    out += [box("路緣石", (0, y, -0.06), (80, 0.14, 0.122), curb, r=0.012) for y in (-3.62, -15.15)]
    out += [box("停車格", (x, -4.9, -0.1192), (0.06, 1.9, 0.0016), wh, r=0) for x in (-4.0, -3.2, -2.4, -1.6, -0.8, 1.0, 1.8, 2.6, 3.4, 4.2)] + [box("停車格", (x, -5.88, -0.1191), (w, 0.06, 0.0016), wh, r=0) for x, w in ((-2.4, 3.26), (2.6, 3.26))]
    out += [box("雙黃線", (0, -9.4 + s * 0.12, -0.1192), (80, 0.1, 0.0016), surface("黃標線", "#a8873f", rough=(0.6, 0.8), dirt=0.45), r=0) for s in (-1, 1)]
    out.append(lathe("人孔蓋", [(0.34, 0), (0.34, 0.004), (0.3, 0.006), (0, 0.006)], (2.2, -7.6, -0.1195), surface("人孔蓋", "#4d4a45", rough=(0.5, 0.7), metal=0.5, dirt=0.5), 40))
    x = -24.0
    for i, (w, f, c) in enumerate(((4.6, 3, "#8d8577"), (4.2, 4, "#7a6f66"), (4.8, 3, "#9a8d7c"), (4.2, 5, "#80827c"), (4.4, 3, "#8f7f70"), (4.6, 4, "#a0988a"), (4.2, 3, "#77716a"), (5.0, 4, "#91887b"), (4.4, 3, "#867a6d"), (4.6, 4, "#8d8b82"))):
        out += shophouse(x + w / 2, w - 0.04, f, c, i + 3)
        x += w
    # 對面騎樓邊停的機車、兩棵行道樹、店門口的盆栽
    for i, (sx, c, h) in enumerate(((-11.6, "#7d8284", None), (-10.7, "#1f2124", None), (-8.0, "#a8a498", None), (-3.4, "#23323f", None), (-2.6, "#8a8d8b", "#4a4f55"), (1.2, "#1f2124", None), (2.0, "#6b1f1c", None), (6.4, "#7d8284", None), (9.8, "#a8a498", None))):
        out += stamp(("機車", c, h), lambda: scooter(c, i + 1, h), (sx, -13.6, -0.12), 180 + (i * 7) % 9 - 4, tilt=(0, (i * 5) % 5 - 2))
    out += rooms.tree((-6.2, -13.9, 4.4), (3.4, 3.0, 3.6), 5, 2400) + rooms.tree((4.3, -13.9, 4.6), (3.8, 3.2, 3.8), 8, 2400)
    for i, sx in enumerate((-9.6, 0.2, 8.3)):
        out += place(("potted_plant_01", "potted_plant_02")[i % 2], (sx, -15.5, 0), 60 * i, 0.9)
    pole = surface("電線桿", "#7d7a72", rough=(0.7, 0.9), dirt=0.5)
    for px in (-9.2, 7.4):
        out += [rod("電線桿", (px, -14.6, -0.1), (px, -14.6, 9.4), 0.15, pole, 20, r2=0.1), tube("路燈桿", [(px, -14.5, 6.6), (px, -13.6, 7.4), (px, -12.4, 7.6)], 0.035, M("鐵灰")), slab("路燈", (px, -12.2, 7.58), (0.2, 0.55, 0.09), M("鐵灰"), 0.05, 0.01), new("路燈的光", [(px - 0.08, -12.42, 7.528), (px + 0.08, -12.42, 7.528), (px + 0.08, -11.98, 7.528), (px - 0.08, -11.98, 7.528)], [(3, 2, 1, 0)], lit("路燈的光", kelvin(3400), {"L2": 60.0, "L3": 420.0}))]
    out += [tube("電線", [(-9.2 + (16.6) * t, -14.6 + 0.1 * i, z - 0.55 * 4 * t * (1 - t)) for t in np.linspace(0, 1, 9)], 0.012, M("黑線")) for i, z in enumerate((8.9, 8.5, 7.9))]
    # 我們這一側的路燈：半夜從騎樓外斜斜照進來
    out += [rod("電線桿", (-7.6, -4.3, -0.1), (-7.6, -4.3, 8.6), 0.14, pole, 20, r2=0.1), slab("路燈", (-7.0, -5.0, 6.9), (0.5, 0.2, 0.09), M("鐵灰"), 0.05, 0.01), new("路燈的光", [(-7.2, -5.08, 6.85), (-6.8, -5.08, 6.85), (-6.8, -4.92, 6.85), (-7.2, -4.92, 6.85)], [(3, 2, 1, 0)], lit("路燈的光", kelvin(3400), {"L2": 60.0, "L3": 420.0}))]
    # 騎樓天花板的燈
    out += [slab("騎樓燈", (x, -1.8, 3.47), (0.3, 0.3, 0.06), M("白塑膠"), 0.14, 0.01) for x in (-7.0, -1.6, 3.4, 8.4)] + [lathe("騎樓燈的光", [(0, 0), (0.12, 0), (0.12, 0.004), (0, 0.004)], (x, -1.8, 3.434), lit("騎樓燈的光", kelvin(4300), {"L2": 14.0, "L3": 14.0}), 28) for x in (-7.0, -1.6, 3.4, 8.4)]
    return out


@part("鐵捲門")
def shutter(p, at, turn, k):
    """拉下來的鐵捲門：一條一條的捲片、底下一根收邊、中間有兩個通風的小洞排"""
    (x, y, z), (w, d, h) = at, p["size"]
    m = surface("鐵捲門漆", "#a3a197", rough=(0.36, 0.52), metal=0.35, dirt=0.35, spots=0.35, scratch=("Scratches002", 0.6, 0.35))
    pitch, V, F = 0.075, [], []
    prof = [(0.0, 0.0), (0.012, 0.006), (0.02, 0.02), (0.021, 0.038), (0.018, 0.055), (0.008, 0.067), (-0.004, 0.071)]
    n = int(h / pitch)
    for i in range(n):
        for a, b in prof:
            V += [(x - w / 2, y + a, i * pitch + b), (x + w / 2, y + a, i * pitch + b)]
    q = len(prof) * n
    F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(q - 1)]
    o = new("鐵捲門", V, F, m, True, sharp=60)
    o.modifiers.new("t", "SOLIDIFY").thickness = 0.0012
    return [o, box("鐵捲門底", (x, y, 0.025), (w, 0.05, 0.05), brushed(), r=0.004)] + [box("鐵捲門軌道", (x + s * (w / 2 + 0.02), y, h / 2), (0.06, 0.08, h), M("鋁"), r=0.003) for s in (-1, 1)]


# ---------- 櫃檯 ----------
@part("櫃檯外側面板")
def counterface(p, at, turn, k):
    """木皮面板一片一片拼，中間兩條不鏽鋼飾條"""
    (x, y, z), (w, d, h) = at, p["size"]
    out, n = [box("櫃檯外側面板", (x, y + 0.012, z), (w, d - 0.024, h), surface("面板縫", "#2b241d", rough=(0.5, 0.7)), r=0)], 8
    for i in range(n):
        out.append(box("櫃檯外側面板", (x - w / 2 + w / n * (i + 0.5), y - d / 2 + 0.012, z), (w / n - 0.004, 0.022, h - 0.002), wood(), r=0.0015))
    out += [box("櫃檯飾條", (x, y - d / 2 - 0.0005, q), (w, 0.005, 0.02), brushed(), r=0.001) for q in (0.82, 0.93)]
    # 行員那一面：淺色板子，貼著幾張小抄
    inn, yy = surface("櫃檯內板", "#a59d8c", "Plastic004", 0.6, detail=0.3, rough=(0.36, 0.52), bump=0.0001, dirt=0.25, low=0.35, scratch=("Scratches002", 0.6, 0.3)), y + d / 2
    out += [box("櫃檯內板", (x - w / 2 + w / 4 * (i + 0.5), yy + 0.004, z), (w / 4 - 0.003, 0.01, h - 0.004), inn, r=0.0015) for i in range(4)]
    for u, q, pw, ph, kind, s, c in ((-2.62, 0.93, 0.148, 0.105, "表格", 31, "#d2cdb9"), (-2.44, 0.94, 0.076, 0.076, "橫線", 32, "#d8cf8e"), (-0.95, 0.93, 0.21, 0.148, "表格", 33, "#cfd2cc"), (0.3, 0.94, 0.076, 0.076, "橫線", 34, "#d9b7b2"), (0.4, 0.93, 0.076, 0.076, "橫線", 35, "#d8cf8e"), (1.62, 0.93, 0.148, 0.105, "表格", 36, "#d2cdb9")):
        out += [put(o, (x + u, yy + 0.0105, q), 180, (0, (s * 7) % 5 - 2)) for o in fu.pinned(pw, ph, kind, s, c, pins=False, tape=True)]
    return out


@part("櫃檯踢腳")
def counterkick(p, at, turn, k):
    return [box("櫃檯踢腳", at, p["size"], brushed(), r=0.002)]


@part("櫃檯外側檯面")
def countertop(p, at, turn, k):
    (w, d, h) = p["size"]
    return [box("櫃檯外側檯面", at, (w, d, h), granite(), r=0.011, seg=4)]


@part("行員的工作檯面")
def tellertop(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    m = surface("行員檯面", "#a89f8d", "Plastic004", 0.6, detail=0.3, rough=(0.3, 0.46), bump=0.0001, dirt=0.28, smudge=("Fingerprints006", 0.5, 0.45), scratch=("SurfaceImperfections005", 0.6, 0.4))
    return [box("行員的工作檯面", (x, y - 0.002, z), (w, d - 0.004, h), m, r=0.002), box("行員檯面邊", (x, y + d / 2, z), (w, 0.004, h - 0.002), surface("檯面封邊", "#3f3a33", rough=(0.4, 0.55), dirt=0.2), r=0.0015)]


@part("窗口之間的隔板")
def divider(p, at, turn, k):
    """窗口之間：木皮側板，上面一截霧霧的壓克力"""
    x, y = at[0], at[1]
    ac = rooms.glass("隔板壓克力", 0.3)
    out = [box("窗口隔板", (x, y + 0.12, 0.985), (0.034, 0.56, 0.47), wood(), r=0.003), box("窗口隔板", (x, y - 0.33, 1.13), (0.034, 0.34, 0.09), wood(), r=0.003)]
    out += [slab("窗口隔板壓克力", (x, y - 0.05, 1.285), (0.008, 0.88, 0.13), ac, 0.03, 0.002, face="x")]
    out += [box("壓克力夾", (x, y + q, 1.215), (0.044, 0.05, 0.03), brushed(), r=0.003) for q in (-0.38, 0.3)]
    return out


@part("櫃檯兩端的側板")
def counterend(p, at, turn, k):
    return [box("櫃檯側板", at, p["size"], wood(), r=0.004)]


def pedestal(w=0.38, d=0.55, h=0.7, color="#8f928d"):
    """桌下的活動櫃：三個抽屜朝 -y、上面一把鎖、輪子"""
    s = ow.steel(color)
    out = [box("抽屜櫃", (0, 0.008, h / 2 + 0.025), (w, d - 0.016, h - 0.05), s, r=0.003)]
    z = 0.052
    for q in (0.3, 0.17, 0.17):
        out.append(slab("抽屜", (0, -d / 2 + 0.007, z + q / 2), (w - 0.012, 0.014, q - 0.008), s, 0.004, 0.0025, face="y"))
        out.append(slab("抽屜把手", (0, -d / 2 - 0.002, z + q - 0.03), (0.11, 0.012, 0.016), M("深灰塑膠"), 0.004, 0.003, face="y"))
        z += q
    out += [lathe("輪子", [(0, -0.012), (0.024, -0.012), (0.025, 0), (0.024, 0.012), (0, 0.012)], (x * (w / 2 - 0.05), y * (d / 2 - 0.07), 0.025), M("黑塑膠"), 20, tilt=(0, 90)) for x in (-1, 1) for y in (-1, 1)]
    return [group("抽屜櫃", out)]


@part("行員桌下的抽屜櫃")
def pedestals(p, at, turn, k):
    return stamp("行員抽屜櫃", pedestal, (at[0], at[1], 0), turn + 180)


@part("窗口號碼牌（留白）")
def number(p, at, turn, k):
    """吊在天花板的號碼燈箱：正反兩面都是空白的亮面"""
    (x, y, z), (w, d, h) = at, p["size"]
    g = lit("號碼燈箱", (0.92, 0.97, 1.0), rooms.on(["L1"], 2.6, L2=0.0), lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 3.0, 2), 0.3, 0.7, 0.9, 1.04))

    def f():
        out = [box("窗口號碼牌（留白）", (0, 0, 0), (w, d - 0.006, h), surface("號碼牌殼", "#6f8790", rough=(0.3, 0.45), dirt=0.2), r=0.006)]
        out += [box("號碼牌亮面", (0, s * (d / 2 - 0.002), 0.012), (w - 0.05, 0.004, h - 0.07), g, r=0.001) for s in (-1, 1)]
        out += [rod("號碼牌吊桿", (s * w * 0.32, 0, h / 2 - 0.01), (s * w * 0.32, 0, 2.85 - z), 0.006, M("鋁"), 14) for s in (-1, 1)] + [lathe("吊桿座", [(0, 0), (0.024, 0), (0.026, 0.004), (0.008, 0.02), (0, 0.02)][::-1], (s * w * 0.32, 0, 2.83 - z), M("白塑膠"), 24) for s in (-1, 1)]
        return [group("窗口號碼牌（留白）", out)]
    return stamp("號碼牌", f, at, turn + (k * 3) % 4 - 1)


@part("行員的螢幕")
def tellerscreen(p, at, turn, k):
    on = {"L1": 1.0, "L2": 0.9 if k != 2 else 0.0}
    return stamp(("行員電腦", k % 3, str(on)), lambda: desk.computer(on, k % 3), (at[0], at[1], 0.7505), turn)


def notecounter(seed=1):
    """點鈔機：斜面板、上面的進鈔口、前面接鈔的托盤和兩片撥葉。正面朝 -y"""
    a, b = surface("點鈔機殼", "#b3b1a6", rough=(0.36, 0.52), dirt=0.3, smudge=("Fingerprints006", 0.4, 0.4)), plastic("#3f464c")
    out = [extrude("點鈔機", [(-0.05, 0.0), (0.12, 0.0), (0.12, 0.15), (0.09, 0.178), (0.0, 0.178), (-0.075, 0.13), (-0.075, 0.105), (-0.03, 0.09), (-0.03, 0.03), (-0.05, 0.02)], 0.26, a, 0.006)]
    out += [box("點鈔機底", (0, -0.075, 0.012), (0.24, 0.085, 0.02), b, r=0.005), slab("點鈔機面板", (0.02, -0.045, 0.158), (0.17, 0.05, 0.004), b, 0.006, 0.001, tilt=(32, 0))]
    out += [slab("點鈔機數字窗", (-0.03, -0.0465, 0.1605), (0.055, 0.026, 0.002), lit("點鈔機數字窗", (1.0, 0.22, 0.12), rooms.on(["L1", "L2"], 0.5)), 0.003, 0.0004, tilt=(32, 0))]
    out += [slab("點鈔機鍵", (0.028 + 0.02 * (i % 4), -0.0375 - 0.017 * (i // 4), 0.1665 - 0.0105 * (i // 4)), (0.014, 0.01, 0.003), plastic("#a9aca8"), 0.002, 0.0006, tilt=(32, 0)) for i in range(8)]
    out += [box("進鈔口", (s * 0.1, 0.045, 0.196), (0.012, 0.075, 0.045), b, r=0.004) for s in (-1, 1)] + [box("進鈔口", (0, 0.084, 0.192), (0.2, 0.006, 0.04), b, r=0.002)]
    out += [lathe("撥葉", [(0, -0.006), (0.034, -0.006), (0.034, 0.006), (0, 0.006)], (s * 0.05, -0.03, 0.062), b, 24, tilt=(0, 90)) for s in (-1, 1)]
    if seed % 3 != 2:
        out += [put(o, (0, -0.078, 0.024), 0, (-14, 0)) for o in banknotes(26, seed)]
    return [group("點鈔機", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


def banknotes(n=20, seed=1, tone=0):
    """一疊「道具鈔」：只有淡淡的底色，沒有圖案、數字、頭像，不會跟真鈔混在一起"""
    c = ("#8f9fb0", "#b59a94", "#a3a58c")[tone % 3]
    return desk.pile(n, (0.152, 0.068), [surface("道具鈔（空白）" + c, c, "Paper001", 0.12, detail=0.3, rough=(0.65, 0.85), dirt=0.15)], seed, 0.7)


@part("點鈔機")
def counters(p, at, turn, k):
    return stamp(("點鈔機", k % 3), lambda: notecounter(k), (at[0], at[1], 0.7505), turn)


@part("印章和印泥")
def stamps_(p, at, turn, k):
    def f():
        wd, bk = surface("印章木", "#6d4a2e", "oak_veneer_01", 0.2, rough=(0.3, 0.5), dirt=0.2), M("黑塑膠")
        out = [slab("印章盤", (0, 0, 0.006), (0.17, 0.11, 0.012), plastic("#4c5357"), 0.012, 0.003)]
        for x, y, h, r in ((-0.055, 0.025, 0.055, 0.011), (-0.02, 0.028, 0.062, 0.013), (0.015, 0.024, 0.05, 0.01)):
            out.append(lathe("印章", [(0, 0), (r, 0), (r, h * 0.35), (r * 0.7, h * 0.5), (r * 0.85, h * 0.85), (r * 0.5, h), (0, h)], (x, y, 0.0125), wd if x < 0 else bk, 22))
        out += [lathe("印泥", [(0, 0), (0.03, 0), (0.031, 0.002), (0.031, 0.013), (0.028, 0.0135), (0.027, 0.01), (0, 0.0098)], (-0.035, -0.022, 0.0125), M("不鏽鋼"), 32), lathe("印泥紅", [(0, 0), (0.026, 0), (0.0255, 0.0015), (0, 0.002)], (-0.035, -0.022, 0.0222), surface("紅印泥", "#7d231f", "Fabric039", 0.08, rough=(0.6, 0.8)), 28)]
        out.append(slab("日期章", (0.06, 0.0, 0.032), (0.034, 0.05, 0.045), plastic("#7a2b26"), 0.008, 0.004, tilt=(0, 8)))
        return [group("印章和印泥", out)]
    return stamp("印章和印泥", f, (at[0], at[1], 0.7505), turn)


@part("一疊單據")
def slips(p, at, turn, k):
    def f():
        a = desk.pile(26, (0.21, 0.1), [desk.paper("表格", "#c9d0c4", 3), desk.paper("表格", "#d2c6c1", 4)], k + 2, 1.4)
        b = desk.pile(14, (0.21, 0.148), [desk.paper("表格", "#d3cfc2", 5), desk.paper("表格", "#c8cdd0", 6)], k + 5, 1.6)
        return [group("一疊單據", [put(o, (-0.02, 0.04, 0), 6) for o in b] + [put(o, (0.03, -0.09, 0), -4) for o in a])]
    return stamp(("單據", k % 4), f, (at[0], at[1], 0.7505), turn)


@part("客人用的筆座")
def chainpen(p, at, turn, k):
    """黏在檯面上的筆座，珠鏈接著一支筆"""
    def f():
        b, pn = M("黑塑膠"), group("筆", desk.pen("#22262e", 0.135))
        put(pn, (0.0, 0.006, 0.03), 80, (0, -58))
        out = [lathe("筆座", [(0, 0), (0.032, 0), (0.033, 0.004), (0.02, 0.016), (0.013, 0.034), (0.009, 0.036), (0, 0.03)], (0, 0, 0), b, 32), pn]
        P = [(0.03, 0.0, 0.004), (0.07, -0.02, 0.002), (0.1, 0.02, 0.002), (0.05, 0.05, 0.002), (0.0, 0.045, 0.004)]
        T = things.real(tube("珠鏈線", P, 0.0004, M("鍍鉻"), res=12))
        q = np.array([v.co for v in T.data.vertices])[::8]
        ball = [lathe("珠鏈", [(0, -0.0013), (0.0011, -0.0007), (0.0013, 0), (0.0011, 0.0007), (0, 0.0013)], tuple(v), M("鍍鉻"), 8) for v in q]
        return [group("客人用的筆座", out + [T] + ball)]
    return stamp("筆座", f, (at[0], at[1], 1.0805), turn + 20 * k)


@part("檯面上的立牌（留白）")
def standee(p, at, turn, k):
    """透明壓克力立牌，夾一張空白卡"""
    w, _, h = p["size"]

    def f():
        ac = rooms.glass("壓克力", 0.02)
        c = surface("立牌卡 %d" % (k % 3), ("#c9c4b4", "#b9c4c0", "#cbb9ae")[k % 3], "Paper001", 0.2, rough=(0.4, 0.6), dirt=0.1)
        return [group("檯面上的立牌（留白）", [box("立牌底", (0, 0, 0.002), (w, 0.07, 0.004), ac, r=0.001), box("立牌", (0, 0.0, h / 2), (w, 0.006, h), ac, r=0.002, tilt=(-9, 0)), box("立牌卡", (0, -0.0034, h / 2), (w - 0.012, 0.0008, h - 0.012), c, r=0, tilt=(-9, 0)), box("立牌色塊", (0, -0.004, h * 0.74), (w - 0.012, 0.0006, h * 0.2), surface("立牌色塊 %d" % (k % 3), ("#5b7c80", "#8a5f4b", "#6d7a55")[k % 3], rough=(0.4, 0.6)), r=0, tilt=(-9, 0))])]
    return stamp(("立牌", k % 3, w), f, (at[0], at[1], at[2] - h / 2), turn + (k * 5) % 9 - 4)


@part("保險桌的立牌（留白）")
def standee2(p, at, turn, k):
    return standee(p, (at[0], at[1], 0.7405 + p["size"][2] / 2), turn, 1)


@part("收款盤")
def tray(p, at, turn, k):
    (w, d, h) = p["size"]
    m = surface("收款盤", "#3d4a4c", rough=(0.34, 0.5), dirt=0.3, scratch=("Scratches002", 0.3, 0.4))
    out = [slab("收款盤", (0, 0, 0.004), (w, d, 0.008), m, 0.018, 0.003)] + [box("收款盤", (0, s * (d / 2 - 0.006), 0.011), (w - 0.03, 0.01, 0.014), m, r=0.004) for s in (-1, 1)] + [box("收款盤", (s * (w / 2 - 0.006), 0, 0.011), (0.01, d - 0.03, 0.014), m, r=0.004) for s in (-1, 1)]
    out += [box("收款盤的膠條", (0, -d / 2 + 0.03 + 0.012 * i, 0.0088), (w - 0.05, 0.003, 0.0018), M("橡膠黑"), r=0.0006) for i in range(10)]
    return [put(group("收款盤", out), (at[0], at[1], 1.0805), turn)]


def coin(r, c, seed=1):
    """硬幣：有凸起的邊、中間磨平的浮雕，不刻字也不刻頭像"""
    m = surface("硬幣 " + c, c, rough=(0.34, 0.55), metal=1.0, dirt=0.5, scratch=("Scratches002", 0.5, 0.3), smudge=("Fingerprints003", 0.3, 0.3))
    q = [(0, 0), (r - 0.0003, 0), (r, 0.0003), (r, 0.0015), (r - 0.0003, 0.0018), (r - 0.0011, 0.0018), (r - 0.0015, 0.0014)]
    q += [(r * 0.80, 0.0014), (r * 0.77, 0.0016), (r * 0.72, 0.0016), (r * 0.69, 0.0014), (r * 0.42, 0.0014), (r * 0.36, 0.00165), (r * 0.12, 0.0015), (0, 0.0015)]
    return put(group("硬幣", [lathe("硬幣", q, (0, 0, 0), m, 40)]), (0, 0, 0), seed * 47)


@part("收款盤裡的鈔票")
def cash(p, at, turn, k):
    small = [(-0.004, 0.0, 0.0, 0.013, "#7f7d76", 0, 0), (0.025, 0.013, 0.0, 0.011, "#86847c", 0, 0), (0.014, 0.0045, 0.0021, 0.013, "#7f7d76", 5, 3), (-0.026, 0.017, 0.0, 0.010, "#7a5a34", 0, 0), (0.032, -0.014, 0.0, 0.010, "#7a5a34", 0, 0)]
    coins = [put(coin(r, c, i + 1), (x, y, z), 0, tilt=(a, b)) for i, (x, y, z, r, c, a, b) in enumerate(small)]
    return [put(o, (at[0], at[1], 1.0905), turn) for o in banknotes(12, 3)] + [put(group("零錢", coins), (at[0] + 0.062, at[1] - 0.05, 1.0906), 0)]


@part("存摺")
def passbook(p, at, turn, k):
    """存摺：闔起來 14.5 × 9 公分，封面只有色塊沒有字，翻過很多次所以蓋不平"""
    o = put(desk.booklet(p["size"][0], p["size"][1])[0], (at[0], at[1], 1.0805), turn)
    return [o] + stamp("提款單", lambda: [desk.page("提款單", 0.21, 0.1, desk.paper("表格", "#c9d0c4", 3), 5, 0.004)], (at[0] - 0.195, at[1] - 0.085, 1.081), turn + 26)


@part("進櫃檯的小門")
def swing(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    st = brushed()
    return [box("進櫃檯的小門", at, (w, d, h), wood(), r=0.004)] + [rod("小門鉸鏈", (x - w / 2 + 0.012, y - d / 2 - 0.006, q - 0.05), (x - w / 2 + 0.012, y - d / 2 - 0.006, q + 0.05), 0.008, st, 16) for q in (0.25, 0.8)] + [box("小門插銷", (x + w / 2 - 0.08, y + d / 2 + 0.006, 0.88), (0.1, 0.012, 0.024), st, r=0.003), rod("小門插銷", (x + w / 2 - 0.1, y + d / 2 + 0.012, 0.88), (x + w / 2 - 0.02, y + d / 2 + 0.012, 0.88), 0.005, st, 12)]


@part("櫃檯和保險區之間的矮牆")
def lowwall(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    n, out = 5, [box("矮牆", (x, y, z), (w - 0.03, d - 0.01, h), surface("面板縫", "#2b241d", rough=(0.5, 0.7)), r=0)]
    for i in range(n):
        out += [box("櫃檯和保險區之間的矮牆", (x + s * (w / 2 - 0.009), y - d / 2 + d / n * (i + 0.5), z), (0.018, d / n - 0.004, h - 0.002), wood(), r=0.0015) for s in (-1, 1)]
    return out + [box("矮牆踢腳", (x + s * (w / 2 + 0.003), y, 0.05), (0.008, d, 0.1), brushed(), r=0.002) for s in (-1, 1)] + [box("矮牆", (x, y + s * (d / 2 - 0.004), z), (w - 0.002, 0.012, h - 0.001), wood(), r=0.002) for s in (-1, 1)]


@part("矮牆收邊")
def lowcap(p, at, turn, k):
    return [box("矮牆收邊", at, p["size"], wood(False), r=0.006)]


# ---------- 保險會客桌 ----------
@part("保險文件")
def policy(p, at, turn, k):
    f = lambda s, c="#d5d1c4": desk.paper("表格", c, s)
    out = stamp("保險文件", lambda: [group("保險文件", [desk.page("保險文件", 0.21, 0.297, f(6), 1, 0.006), put(desk.page("保險文件", 0.21, 0.297, f(7), 2, 0.008), (0.19, 0.02, 0.0008), -9), put(desk.page("保險文件", 0.21, 0.297, f(8, "#cfd3cf"), 3, 0.01), (0.13, -0.01, 0.0016), 5)])], (at[0] - 0.09, at[1], 0.7405), turn)
    c = surface("資料夾", "#4d6470", "Plastic004", 0.3, detail=0.3, rough=(0.3, 0.48), dirt=0.15)
    return out + stamp("保險資料夾", lambda: [group("保險資料夾", [slab("保險資料夾", (0, 0, 0.004), (0.235, 0.315, 0.008), c, 0.006, 0.002), desk.page("保險文件", 0.205, 0.29, f(9), 5, 0.004, 0.0085)])], (at[0] + 0.42, at[1] + 0.03, 0.7405), turn + 14)


@part("簽名的筆")
def signpen(p, at, turn, k):
    return stamp("簽名的筆", lambda: [group("簽名的筆", desk.pen("#23262d", 0.142))], (at[0], at[1], 0.7475), turn)


@part("兩張保險桌中間的屏風")
def bigscreen(p, at, turn, k):
    """下半截跟櫃檯同一種木皮，上半截霧面壓克力，鋁框。上面用膠帶貼了幾張空白的紙"""
    w, d, h = p["size"]
    a, mid = M("鋁"), 0.955
    out = [box("屏風下半", (0, 0, 0.51), (w - 0.05, 0.026, 0.87), wood(), r=0.001)]
    out += [box("屏風霧面板", (x, 0, (mid + h) / 2), (w / 2 - 0.035, 0.006, h - mid - 0.04), traces.frost(), r=0) for x in (-w / 4 + 0.002, w / 4 - 0.002)]
    out += [slab("屏風直料", (x, 0, 0.05 + (h - 0.05) / 2), (0.03, d, h - 0.05), a, 0.004, 0.002, face="z") for x in (-w / 2 + 0.015, w / 2 - 0.015)]
    out += [box("屏風橫料", (0, 0, z), (w - 0.06, d - 0.012, 0.03), a, r=0.002) for z in (0.065, mid, h - 0.015)] + [box("屏風中料", (0, 0, (mid + h) / 2), (0.022, d - 0.016, h - mid - 0.04), a, r=0.002)]
    out += [slab("屏風腳", (s * (w / 2 - 0.15), 0, 0.012), (0.05, 0.36, 0.024), a, 0.012, 0.004) for s in (-1, 1)] + [box("屏風腳", (s * (w / 2 - 0.15), 0, 0.04), (0.03, 0.03, 0.05), a, r=0.002) for s in (-1, 1)]
    for i, (x, z, b, c, s) in enumerate(((-0.58, 1.27, 0.21, 0.297, -1), (-0.3, 1.32, 0.148, 0.21, -1), (0.52, 1.24, 0.21, 0.148, 1), (0.22, 1.33, 0.1, 0.15, 1))):
        out += [put(o, (x, s * 0.0055, z), 0 if s < 0 else 180, (0, (1.6, -2.2, 0.8, 2.4)[i])) for o in fu.pinned(b, c, ("表格", None, "橫線", None)[i], 31 + i, color=("#d5d1c4", "#d3c78f", "#cfd6d2", "#dcd8cf")[i], pins=False, tape=True)]
    return [put(group("兩張保險桌中間的屏風", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out]), (at[0], at[1], 0), turn)]


# ---------- 等候區 ----------
def rowseat(n=4, color="#4a5859"):
    """等候排椅：一根橫樑兩支腳，四張包布皮的椅面椅背。人坐著朝 +y"""
    st, v, out = brushed(), surface("排椅皮 " + color, color, "Plastic012A", 0.35, detail=0.25, rough=(0.34, 0.5), bump=0.0002, dirt=0.3, soft=0.001, spec=0.4), []
    out.append(box("排椅橫樑", (0, 0.03, 0.335), (2.0, 0.06, 0.05), M("黑烤漆"), r=0.006))
    for s in (-1, 1):
        out += [box("排椅腳", (s * 0.8, 0.03, 0.17), (0.05, 0.05, 0.3), st, r=0.008), loft("排椅腳", [[(s * 0.8 + a * 0.028, y, z + b * 0.012) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for y, z in ((-0.27, 0.017), (-0.12, 0.03), (0.03, 0.036), (0.16, 0.03), (0.26, 0.017))], st, sharp=40)]
        out += [lathe("排椅腳墊", [(0, 0), (0.022, 0), (0.024, 0.004), (0.02, 0.012), (0, 0.012)], (s * 0.8, y, 0), M("黑塑膠"), 20) for y in (-0.255, 0.245)]
    for i in range(n):
        x = -0.78 + 0.52 * i
        c = ow.cushion("排椅面", 0.47, 0.44, 0.05, v, e=0.3, bulge=0.012, dip=0.012, seed=i + 1)
        out.append(put(c, (x, 0.0, 0.392), 0, (2.5, 0)))
        b = ow.cushion("排椅背", 0.47, 0.44, 0.042, v, e=0.3, bulge=0.01, dip=0.006, seed=i + 5)
        out.append(put(b, (x, -0.235, 0.665), 0, (100, 0)))
        out += [tube("排椅架", [(x + q, 0.04, 0.36), (x + q, -0.18, 0.36), (x + q, -0.245, 0.4), (x + q, -0.275, 0.56), (x + q, -0.305, 0.78)], 0.009, M("黑烤漆")) for q in (-0.15, 0.15)]
    for x in (-1.04, 0.0, 1.04):                                  # 扶手：頭尾和中間
        out += [tube("排椅扶手", [(x, 0.05, 0.36), (x, 0.09, 0.58), (x, 0.04, 0.625), (x, -0.16, 0.625), (x, -0.215, 0.58), (x, -0.2, 0.36)], 0.0105, st), slab("排椅扶手墊", (x, -0.06, 0.64), (0.042, 0.22, 0.02), M("黑塑膠"), 0.018, 0.006)]
    return [group("等候排椅", [things.real(o) if o.type != "MESH" else o for o in out])]


@part("等候排椅")
def rowseats(p, at, turn, k):
    return stamp("等候排椅", rowseat, at, turn)


@part("椅子上的廣告單")
def flyer(p, at, turn, k):
    def f():
        a = surface("廣告單（留白）", "#c4b48c", "Paper001", 0.2, rough=(0.25, 0.42), dirt=0.05)
        o = [desk.page("廣告單", 0.21, 0.29, desk.paper(None, "#d3cfc4", 4), 3, 0.012)]
        o.append(desk.page("廣告單色塊", 0.19, 0.12, a, 3, 0.009, 0.004))
        put(o[1], (0, 0.07, 0.0015))
        return [group("椅子上的廣告單", o)]
    return stamp("廣告單", f, (at[0], at[1], 0.447), turn, tilt=(-2, 1))


@part("抽號機")
def ticket(p, at, turn, k):
    """抽號機：立柱機身、斜的觸控面板、吐出一截號碼紙。正面朝 -y"""
    g = lit("抽號機螢幕", (0.78, 0.92, 1.0), rooms.on(p.get("on", ["L1"]), 1.6), lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 9.0, 2), 0.3, 0.7, 0.9, 1.05))

    def f():
        a, b = surface("抽號機殼", "#b6b3a8", rough=(0.32, 0.48), dirt=0.2, low=0.3, smudge=("Fingerprints006", 0.5, 0.4)), plastic("#48606a")
        out = [extrude("抽號機", [(-0.13, 0.05), (0.14, 0.05), (0.14, 1.27), (0.09, 1.3), (-0.02, 1.27), (-0.155, 1.1), (-0.155, 1.05), (-0.13, 1.0)], 0.32, a, 0.012), slab("抽號機底座", (0, 0.0, 0.026), (0.36, 0.34, 0.05), M("深灰塑膠"), 0.03, 0.008)]
        out += [slab("抽號機面板", (0, -0.0915, 1.187), (0.27, 0.225, 0.008), M("亮黑"), 0.014, 0.003, tilt=(51.5, 0)), slab("抽號機螢幕", (0, -0.0952, 1.1905), (0.225, 0.165, 0.003), g, 0.006, 0.0006, tilt=(51.5, 0))]
        out += [box("抽號機側邊", (s * 0.1608, 0, 0.62), (0.006, 0.2, 0.9), b, r=0.002) for s in (-1, 1)] + [slab("吐紙口", (0, -0.1335, 0.94), (0.12, 0.012, 0.034), M("黑塑膠"), 0.008, 0.003, face="y")]
        out.append(fu.ribbon("號碼紙（留白）", [(0, -0.13, 0.94), (0.002, -0.162, 0.938), (0.004, -0.18, 0.915), (0.006, -0.184, 0.875)], (1, 0, 0), 0.057, 0.0003, desk.paper(None, "#d3d0c6", 2), res=8))
        return [group("抽號機", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]
    return stamp("抽號機", f, at, turn)


@part("填單台")
def writing(p, at, turn, k):
    """站著填單的桌子：木皮桌、壓克力單據格、綁著鏈子的筆、老花眼鏡架。人站在 -y 那邊"""
    def f():
        w, st = wood(), brushed()
        out = [box("填單台", (0, 0, 1.02), (1.1, 0.42, 0.03), wood(False), r=0.005), box("填單台", (0, 0.05, 0.53), (0.96, 0.026, 0.95), w, r=0.002), box("填單台層板", (0, 0.0, 0.62), (0.92, 0.3, 0.018), w, r=0.002)]
        out += [box("填單台側板", (s * 0.48, 0.02, 0.53), (0.026, 0.34, 0.95), w, r=0.003) for s in (-1, 1)] + [box("填單台底", (0, 0.02, 0.03), (1.0, 0.38, 0.06), st, r=0.004)]
        ac = rooms.glass("壓克力", 0.02)
        for j in range(4):                                       # 四格單子，每格顏色不一樣
            x = -0.38 + 0.215 * j
            out += [box("單據格", (x, 0.155, 1.09), (0.2, 0.003, 0.11), ac, r=0.001), box("單據格", (x, 0.02, 1.062), (0.2, 0.003, 0.054), ac, r=0.001)] + [box("單據格", (x + s * 0.1, 0.088, 1.066), (0.003, 0.136, 0.062), ac, r=0.001) for s in (-1, 1)]
            c = ("#c4cfc6", "#d3c7c2", "#c6ccd4", "#d2cdb8")[j]
            out += [put(o, (x, 0.088, 1.0365), 90) for o in desk.pile((30, 12, 44, 20)[j], (0.115, 0.185), [desk.paper("表格", c, 10 + j)], j + 1, 0.8)]
        pn = group("筆", desk.pen("#22262e", 0.135))
        out += [put(pn, (0.3, -0.12, 1.0365), 32), lathe("筆座", [(0, 0), (0.026, 0), (0.027, 0.004), (0.012, 0.012), (0, 0.012)], (0.46, 0.02, 1.035), M("黑塑膠"), 28), tube("珠鏈", [(0.455, 0.0, 1.045), (0.44, -0.06, 1.0372), (0.4, -0.04, 1.0372), (0.37, -0.09, 1.0372), (0.345, -0.09, 1.0405)], 0.0011, M("鍍鉻"))]
        out += [put(desk.page("寫壞的單子", 0.21, 0.1, desk.paper("表格", "#c4cfc6", 10), 6, 0.009), (-0.12, -0.1, 1.0355), 12)]
        return [group("填單台", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]
    return stamp("填單台", f, at, turn)


@part("傳單架（留白）")
def leaflets(p, at, turn, k):
    """三層傳單架：鐵絲架、每格一疊素色傳單。朝 -y"""
    def f():
        a, out, g = M("黑烤漆"), [], random.Random(6)
        out += [rod("傳單架", (s * 0.245, 0.06, 0.02), (s * 0.245, 0.06, 1.56), 0.009, a, 18) for s in (-1, 1)] + [rod("傳單架", (-0.245, 0.06, z), (0.245, 0.06, z), 0.007, a, 14) for z in (0.4, 0.8, 1.18, 1.55)] + [tube("傳單架腳", [(s * 0.245, -0.16, 0.012), (s * 0.245, 0.0, 0.03), (s * 0.245, 0.17, 0.012)], 0.0095, a) for s in (-1, 1)]
        C = ("#c9c2ae", "#8fa9a6", "#c08f7a", "#b9b46f", "#8d9bb0", "#c9b8b0", "#a3b08f", "#d1cdbf", "#ad8f96")
        for r, z in enumerate((0.55, 0.95, 1.33)):
            out += [box("傳單架層", (0, 0.0, z), (0.49, 0.075, 0.004), a, r=0.001), rod("傳單架層", (-0.245, -0.036, z + 0.07), (0.245, -0.036, z + 0.07), 0.003, a, 10)] + [rod("傳單架層", (x, -0.036, z), (x, -0.036, z + 0.07), 0.0025, a, 8) for x in (-0.245, -0.082, 0.082, 0.245)]
            for j in range(3):
                c, n = C[(r * 3 + j) % 9], g.choice((3, 6, 10, 14))
                if (r, j) == (1, 2):
                    continue                                     # 有一格被拿光了
                m = surface("傳單（留白）" + c, c, "Paper001", 0.2, rough=(0.25, 0.42), dirt=0.08)
                w = surface("傳單白", "#cfccc2", "Paper001", 0.2, rough=(0.3, 0.5), dirt=0.08)
                x, t = -0.163 + 0.163 * j, g.uniform(-3, 3)
                out += [box("傳單", (x, 0.012 - 0.002 * n / 2, z + 0.11), (0.1, 0.0012 * n, 0.21), w, r=0.0004, tilt=(-13, t)), box("傳單", (x, 0.0095 - 0.0022 * n / 2 - 0.0012 * n / 2, z + 0.11), (0.1, 0.0008, 0.21), m, r=0, tilt=(-13, t))]
        return [group("傳單架（留白）", [things.real(o) if o.type != "MESH" else o for o in out])]
    return stamp("傳單架", f, at, turn)


@part("牆上的傳單架（留白）")
def wallrack(p, at, turn, k):
    """釘在牆上的壓克力傳單架：兩排三格，每格一疊素色傳單，有一格被拿光了。背貼牆、朝 -y"""
    def f():
        ac, st, out, g = rooms.glass("壓克力", 0.02), M("舊鍍鉻"), [], random.Random(9)
        wh = surface("傳單白", "#cfccc2", "Paper001", 0.2, rough=(0.3, 0.5), dirt=0.08)
        out.append(slab("傳單架背板", (0, -0.004, 0), (0.41, 0.004, 0.64), ac, 0.012, 0.001, face="y"))
        out += [lathe("傳單架螺絲", [(0, 0), (0.009, 0), (0.009, 0.004), (0.0075, 0.0055), (0, 0.0055)], (x * 0.185, -0.006, z * 0.302), st, 20, tilt=(90, 0)) for x in (-1, 1) for z in (-1, 1)]
        C = (("#8fa9a6", "#cbc5b2"), ("#c08f7a", "#d1cabb"), None, ("#c9c2ae", "#7f8fa6"), ("#b9b46f", "#cdc8b6"), ("#ad8f96", "#d0c9c0"))
        for r, z in enumerate((0.03, -0.28)):
            for j in range(3):
                x = (j - 1) * 0.13
                out += [box("傳單格", (x, -0.043, z + 0.055), (0.118, 0.0025, 0.11), ac, r=0.0008), box("傳單格", (x, -0.024, z), (0.118, 0.038, 0.0025), ac, r=0.0008)] + [box("傳單格", (x + s * 0.059, -0.024, z + 0.045), (0.0025, 0.038, 0.09), ac, r=0.0008) for s in (-1, 1)]
                c = C[r * 3 + j]
                if not c:
                    continue
                n, t = g.choice((3, 6, 9)), g.uniform(-2.5, 2.5)
                a, b = (surface("傳單（留白）" + q, q, "Paper001", 0.2, rough=(0.25, 0.42), dirt=0.08) for q in c)
                q = [box("傳單", (0, 0, 0), (0.1, 0.0012 * n, 0.21), wh, r=0.0004), box("傳單", (0, -0.0006 * n - 0.0005, 0), (0.1, 0.0008, 0.21), a, r=0), box("傳單色塊", (0, -0.0006 * n - 0.00105, 0.045 - 0.09 * (j % 2)), (0.1, 0.0004, 0.075), b, r=0)]
                out.append(put(join("傳單", q), (x + g.uniform(-0.004, 0.004), -0.0235, z + 0.108), 0, (-5, t)))
        return [group("牆上的傳單架（留白）", [things.real(o) if o.type != "MESH" else o for o in out])]
    return stamp("牆上的傳單架", f, (at[0] + p["size"][0] / 2 - 0.001, at[1], at[2]), -90)


@part("匯率牌（留白）")
def rates(p, at, turn, k):
    """牆上的匯率看板：鋁框黑底，格線之間是沒點亮的數字格"""
    d, w, h = p["size"]
    dk, a, seg = surface("匯率牌黑", "#17181a", rough=(0.14, 0.28), dirt=0.2), M("鋁"), surface("匯率牌暗格", "#2c1a17", rough=(0.25, 0.4))
    out = [box("匯率牌（留白）", (0, 0, 0), (w, d * 0.7, h), dk, r=0.003)] + [box("匯率牌框", (0, -d * 0.2, s * (h / 2 - 0.008)), (w, d * 0.7, 0.018), a, r=0.003) for s in (-1, 1)] + [box("匯率牌框", (s * (w / 2 - 0.008), -d * 0.2, 0), (0.018, d * 0.69, h - 0.03), a, r=0.003) for s in (-1, 1)]
    for r in range(6):
        z = h / 2 - 0.09 - r * 0.098
        out.append(box("匯率牌線", (0, -d * 0.35 - 0.0006, z + 0.049), (w - 0.05, 0.001, 0.0015), a, r=0))
        out += [box("匯率牌暗格", (x, -d * 0.35 - 0.0006, z), (0.17, 0.0012, 0.052), seg, r=0) for x in (0.08, 0.37)] + [box("匯率牌幣別（留白）", (-0.34, -d * 0.35 - 0.0006, z), (0.2, 0.0012, 0.04), surface("匯率牌白條", "#8d8b84", rough=(0.4, 0.6)), r=0)]
    return [put(group("匯率牌（留白）", out), at, -90)]


@part("圍欄柱")
def posts(p, at, turn, k):
    return stamp("圍欄柱", lambda: [group("圍欄柱", [lathe("圍欄柱", [(0, 0), (0.15, 0), (0.152, 0.006), (0.145, 0.018), (0.09, 0.032), (0.03, 0.04), (0.0255, 0.05), (0.0255, 0.86), (0.034, 0.865), (0.034, 0.945), (0.03, 0.955), (0, 0.958)], (0, 0, 0), brushed(), 44), lathe("圍欄頭", [(0.0345, 0.87), (0.0345, 0.935)], (0, 0, 0), M("黑塑膠"), 32)])], (at[0], at[1], 0), turn)


@part("圍欄的帶子")
def belt(p, at, turn, k):
    """伸縮帶：中間微微垂下來"""
    m = surface("伸縮帶", "#27394a", "Fabric048", 0.12, rough=(0.7, 0.88), dirt=0.15, sheen=0.2)
    out = []
    for a in (-3.0, -1.55):
        o = things.sheet("圍欄的帶子", lambda u, v, a=a: (a + 0.03 + 1.39 * u, 5.15 + 0.004 * math.sin(6 * u + v), 0.925 - 0.05 * v - 0.014 * 4 * u * (1 - u)), 30, 3, m, 0.0012)
        out.append(o)
    return out


@part("警衛的高腳桌")
def podium(p, at, turn, k):
    x, y, z = at
    st = M("黑烤漆")
    return [slab("警衛的高腳桌", (x, y, z), (0.45, 0.4, 0.028), wood(False), 0.03, 0.005), rod("高腳桌柱", (x, y, 0.03), (x, y, z - 0.01), 0.03, st, 28), lathe("高腳桌底", [(0, 0), (0.2, 0), (0.202, 0.006), (0.19, 0.016), (0.04, 0.03), (0, 0.03)], (x, y, 0), st, 48), box("高腳桌托", (x, y, z - 0.022), (0.2, 0.2, 0.012), st, r=0.003)]


@part("簽到簿")
def guardbook(p, at, turn, k):
    out = [put(o, (at[0] - 0.05, at[1] + 0.02, 1.0145), turn) for o in desk.open_book(4, 0.3, 0.21, "表格")]
    return out + stamp(("筆", "#2f4f86"), lambda: [group("筆", desk.pen("#2f4f86"))], (at[0] + 0.02, at[1] - 0.03, 1.027), turn + 50)


@part("門口地墊")
def mat(p, at, turn, k):
    (w, d, h) = p["size"]
    # 刮泥墊：一條一條的鋁條夾著橡膠，踩久了鋁條磨亮、縫裡卡灰
    al, rb = surface("刮泥墊鋁條", "#8f9190", rough=(0.3, 0.5), metal=1, dirt=0.45, scratch=("Scratches002", 0.4, 0.5)), surface("刮泥墊橡膠", "#2b2c2c", rough=(0.7, 0.9), dirt=0.6, spots=0.8, grain=0.5)
    out = [slab("門口地墊", (at[0], at[1], 0.004), (w, d, 0.008), M("橡膠黑"), 0.02, 0.003)]
    n = int((d - 0.07) / 0.032)
    for i in range(n):
        y = at[1] - (n - 1) * 0.016 + 0.032 * i
        out += [box("門口地墊", (at[0], y, 0.0098), (w - 0.07, 0.0085, 0.0045), al, r=0.0008), box("門口地墊", (at[0], y + 0.016, 0.0092), (w - 0.075, 0.019, 0.004), rb, r=0.0015)]
    return [group("門口地墊", out)]


# ---------- 提款區 ----------
def atm():
    """提款機：機身、斜面板、螢幕（空白的亮面）、卡口的綠光、出鈔口、遮住鍵盤的罩子、上面的燈箱、側邊的隱私板。正面朝 -y"""
    a = surface("提款機殼", "#b3b1a8", "Plastic004", 0.5, detail=0.25, rough=(0.3, 0.46), bump=0.0001, dirt=0.22, low=0.4, smudge=("Fingerprints006", 0.4, 0.5), scratch=("Scratches002", 0.6, 0.35))
    f, st, bk = surface("提款機面板", "#4b5f64", rough=(0.28, 0.42), dirt=0.2, smudge=("Fingerprints003", 0.4, 0.5)), brushed(), M("黑塑膠")
    out = [extrude("提款機", [(-0.3, 0.0), (0.43, 0.0), (0.43, 1.55), (-0.1, 1.55), (-0.13, 1.52), (-0.165, 1.04), (-0.2, 0.99), (-0.355, 0.95), (-0.36, 0.915), (-0.31, 0.88)], 0.64, a, 0.01)]
    out += [box("提款機下門", (0, -0.302, 0.45), (0.58, 0.008, 0.76), a, r=0.004), lathe("提款機鎖", [(0.012, 0), (0.012, 0.005), (0.005, 0.006), (0, 0.004)], (0.23, -0.306, 0.62), M("鍍鉻"), 22, tilt=(90, 0)), box("提款機踢腳", (0, -0.296, 0.04), (0.62, 0.016, 0.08), st, r=0.002)]
    # 斜面板（上半身往後斜 4 度）
    s = math.degrees(math.atan2(0.035, 0.48))
    g = lit("提款機螢幕", (0.62, 0.83, 1.0), rooms.on(["L1", "L2", "L3"], 1.9), lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 5.0, 2), 0.3, 0.7, 0.88, 1.05))
    at = lambda z, k=0.0: -0.165 + 0.035 * (z - 1.04) / 0.48 - k
    out += [box("提款機面板", (0, at(1.29, 0.004), 1.29), (0.6, 0.012, 0.47), f, r=0.006, tilt=(-s, 0)), slab("提款機螢幕框", (-0.05, at(1.245, 0.013), 1.245), (0.4, 0.012, 0.31), M("亮黑"), 0.012, 0.003, face="y", tilt=(-s, 0)), slab("提款機螢幕", (-0.05, at(1.245, 0.0205), 1.245), (0.345, 0.003, 0.26), g, 0.006, 0.0006, face="y", tilt=(-s, 0))]
    out += [slab("側邊鍵", (-0.05 + q * 0.222, at(1.16 + 0.055 * i, 0.012), 1.16 + 0.055 * i), (0.022, 0.012, 0.018), st, 0.004, 0.002, face="y", tilt=(-s, 0)) for q in (-1, 1) for i in range(4)]
    out += [slab("卡口", (0.235, at(1.34, 0.018), 1.34), (0.1, 0.03, 0.06), M("深灰塑膠"), 0.02, 0.006, face="y"), slab("卡口的光", (0.235, at(1.34, 0.034), 1.34), (0.074, 0.003, 0.02), lit("卡口的光", (0.2, 1.0, 0.45), rooms.on(["L1", "L2", "L3"], 1.4)), 0.008, 0.001, face="y"), box("卡口縫", (0.235, at(1.34, 0.036), 1.34), (0.056, 0.002, 0.004), bk, r=0)]
    out += [slab("明細表口", (0.235, at(1.21, 0.014), 1.21), (0.11, 0.02, 0.05), M("深灰塑膠"), 0.012, 0.005, face="y"), box("明細表口", (0.235, at(1.21, 0.025), 1.21), (0.084, 0.002, 0.007), bk, r=0)]
    out += [slab("出鈔口", (-0.05, -0.29, 0.958), (0.24, 0.07, 0.022), st, 0.012, 0.004, tilt=(14, 0)), box("出鈔口縫", (-0.05, -0.297, 0.9705), (0.19, 0.022, 0.002), bk, r=0.0005, tilt=(14, 0))]
    out.append(loft("鍵盤遮罩", [[(0.18 + x * w, y, z) for x, y, z in ((-1, -0.34, 0.955), (-1, -0.34, 0.975 + q), (-0.7, -0.335, 0.995 + q), (0.7, -0.335, 0.995 + q), (1, -0.34, 0.975 + q), (1, -0.34, 0.955))] for w, q in ((0.085, 0.0),)] + [[(0.18 + x * 0.09, y, z) for x, y, z in ((-1, -0.2, 0.985), (-1, -0.2, 1.05), (-0.7, -0.2, 1.075), (0.7, -0.2, 1.075), (1, -0.2, 1.05), (1, -0.2, 0.985))]], M("深灰塑膠"), sharp=35))
    out += [lathe("提款機鏡頭", [(0, 0), (0.011, 0), (0.012, 0.002), (0.008, 0.005), (0, 0.004)], (-0.05, at(1.455, 0.01), 1.455), M("亮黑"), 24, tilt=(90, 0)), box("提款機說明貼紙（留白）", (0.235, at(1.44, 0.0108), 1.44), (0.1, 0.001, 0.07), desk.paper(None, "#c9c6ba", 5), r=0, tilt=(-s, 0)), box("提款機說明貼紙（留白）", (-0.16, -0.3068, 0.74), (0.2, 0.001, 0.1), desk.paper(None, "#bfc4c0", 6), r=0)]
    # 上面的燈箱
    h = lit("提款機燈箱", (0.55, 0.86, 0.92), rooms.on(["L1", "L2", "L3"], 2.8), lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 3.0, 2), 0.3, 0.7, 0.85, 1.05))
    out += [box("提款機燈箱", (0, 0.02, 1.67), (0.64, 0.38, 0.24), f, r=0.01), box("提款機燈箱面（留白）", (0, -0.172, 1.67), (0.58, 0.006, 0.17), h, r=0.002)]
    # 側邊的隱私板
    out += [slab("隱私板", (0.46, -0.1, 1.16), (0.012, 0.73, 0.98), surface("隱私板", "#8f9896", rough=(0.35, 0.5), dirt=0.2, low=0.2, smudge=("Fingerprints006", 0.45, 0.5), scratch=("Scratches002", 0.6, 0.3)), 0.11, 0.002, face="x"), rooms.join("隱私板邊", [things.real(tube("隱私板邊", [(0.46, -0.1 + a * 0.372, 1.16 + b * 0.497) for a, b in ((-0.68, -1), (0.68, -1), (0.92, -0.94), (1, -0.76), (1, 0.76), (0.92, 0.94), (0.68, 1), (-0.68, 1), (-0.92, 0.94), (-1, 0.76), (-1, -0.76), (-0.92, -0.94))], 0.0085, st, cyclic=True, res=6))])] + [box("隱私板夾", (0.45, 0.2, z), (0.05, 0.06, 0.04), st, r=0.004) for z in (0.9, 1.4)]
    return [group("提款機", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


@part("提款機")
def atms(p, at, turn, k):
    return stamp("提款機", atm, at, turn)


@part("提款區的垃圾桶")
def atmbin(p, at, turn, k):
    return stamp("提款區垃圾桶", lambda: things.bin_("#7d7a70", 0.34, 0.62, "垃圾袋", 0.6, 12), (at[0], at[1], 0), turn) + stamp("明細表", lambda: things.litter(3, 0.03, 31, "紙"), (at[0] + 0.32, at[1] - 0.18, 0.001), 40)


@part("提款區牆上的公告（留白）")
def atmnotice(p, at, turn, k):
    w, d, h = p["size"]
    a = M("鋁")
    out = [box("公告", (0, 0, 0), (w, d * 0.5, h), desk.paper("課本", "#cfccc0", 4), r=0.001)] + [box("公告框", (0, -d * 0.2, s * (h / 2 + 0.004)), (w + 0.03, d, 0.018), a, r=0.003) for s in (-1, 1)] + [box("公告框", (s * (w / 2 + 0.004), -d * 0.2, 0), (0.018, d * 0.98, h), a, r=0.003) for s in (-1, 1)]
    return [put(group("提款區牆上的公告（留白）", out), at, 0)]


# ---------- 後場 ----------
@part("金庫門")
def vault(p, at, turn, k):
    """金庫門：厚鋼門框、一階一階的門扇、五爪輪盤、密碼轉盤、粗鉸鏈"""
    a = surface("金庫漆", "#6f7a78", rough=(0.3, 0.46), metal=0.35, dirt=0.25, spots=0.2, bump=0.0006, grain=2.0, low=0.3)
    b, st, ch = surface("金庫框漆", "#565f5e", rough=(0.34, 0.5), metal=0.35, dirt=0.3, low=0.3), brushed(), M("鍍鉻")
    out = [box("金庫門框", (s * 0.625, 0.06, 1.0245), (0.11, 0.18, 2.049), b, r=0.006) for s in (-1, 1)] + [box("金庫門框", (0, 0.06, 2.105), (1.36, 0.18, 0.11), b, r=0.006), box("金庫門檻", (0, 0.02, 0.012), (1.2, 0.2, 0.024), st, r=0.004)]
    out += [box("金庫門", (0, 0.02, 1.05), (1.13, 0.1, 2.0), a, r=0.012), box("金庫門", (0, -0.045, 1.05), (1.03, 0.05, 1.9), a, r=0.014), box("金庫門", (0, -0.074, 1.05), (0.93, 0.02, 1.8), a, r=0.008)]
    out += [rod("金庫鉸鏈", (0.565, -0.055, z - 0.15), (0.565, -0.055, z + 0.15), 0.036, st, 32) for z in (0.5, 1.65)] + [lathe("金庫鉸鏈頭", [(0, 0), (0.04, 0), (0.042, 0.006), (0.03, 0.018), (0, 0.022)], (0.565, -0.055, z + 0.15), ch, 32) for z in (0.5, 1.65)] + [box("金庫鉸鏈片", (0.5, -0.06, z), (0.1, 0.03, 0.2), st, r=0.004) for z in (0.5, 1.65)]
    x, z = -0.25, 1.1
    out += [lathe("金庫輪盤座", [(0, 0), (0.07, 0), (0.074, 0.006), (0.05, 0.018), (0.028, 0.024), (0.026, 0.05), (0, 0.05)], (x, -0.084, z), ch, 44, tilt=(90, 0))]
    for i in range(5):
        q = TAU * i / 5 + 0.35
        c, s = math.cos(q), math.sin(q)
        out += [rod("金庫輪盤", (x + 0.02 * c, -0.125, z + 0.02 * s), (x + 0.165 * c, -0.135, z + 0.165 * s), 0.0105, ch, 20, r2=0.009), lathe("金庫輪盤頭", [(0, -0.018), (0.012, -0.014), (0.0165, 0), (0.012, 0.014), (0, 0.018)], (x + 0.172 * c, -0.1355, z + 0.172 * s), M("亮黑"), 20, tilt=(90, 0))]
    out += [lathe("金庫轉盤", [(0, 0), (0.055, 0), (0.056, 0.01), (0.048, 0.014), (0.034, 0.015), (0.031, 0.034), (0.026, 0.037), (0, 0.037)], (0.2, -0.084, 1.28), ch, 60, tilt=(90, 0)), slab("金庫把手座", (0.2, -0.086, 1.0), (0.06, 0.008, 0.16), st, 0.02, 0.003, face="y"), rod("金庫把手", (0.2, -0.09, 1.02), (0.2, -0.13, 1.02), 0.011, ch, 20), rod("金庫把手", (0.2, -0.128, 1.02), (0.31, -0.128, 1.02), 0.0105, ch, 20), slab("金庫銘牌（留白）", (0.0, -0.086, 1.68), (0.22, 0.004, 0.07), M("鋁"), 0.006, 0.001, face="y")]
    out += [lathe("金庫螺絲", [(0, 0), (0.012, 0), (0.0125, 0.003), (0.007, 0.007), (0, 0.0075)], (u * 0.42, -0.084, 1.05 + v * 0.42), ch, 18, tilt=(90, 0)) for u in (-1, 1) for v in (-2, -1, 0, 1, 2)]
    return [put(group("金庫門", out), at, turn)]


@part("運鈔的手推車")
def cashcart(p, at, turn, k):
    """不鏽鋼推車，上面一個上鎖的鐵箱，下面一個裝零錢的塑膠箱"""
    x, y = at[0], at[1]
    st, bx = brushed(), surface("運鈔箱", "#4c5a5e", "Plastic004", 0.4, detail=0.3, rough=(0.36, 0.52), dirt=0.3, low=0.2, scratch=("Scratches002", 0.5, 0.45))
    out = [slab("推車板", (0, 0, z), (0.48, 0.7, 0.02), st, 0.02, 0.004) for z in (0.16, 0.5)] + [rod("推車柱", (a * 0.215, b * 0.32, 0.1), (a * 0.215, b * 0.32, 0.52 if b < 0 else 0.86), 0.0125, st, 20) for a in (-1, 1) for b in (-1, 1)] + [tube("推車把手", [(-0.215, 0.32, 0.85), (-0.215, 0.36, 0.9), (-0.17, 0.385, 0.92), (0.17, 0.385, 0.92), (0.215, 0.36, 0.9), (0.215, 0.32, 0.85)], 0.0125, st)]
    out += [lathe("推車輪", [(0, -0.013), (0.047, -0.013), (0.05, -0.006), (0.05, 0.006), (0.047, 0.013), (0, 0.013)], (a * 0.2, b * 0.29, 0.05), M("橡膠黑"), 32, tilt=(0, 90), turn=(a * 9 + b * 14)) for a in (-1, 1) for b in (-1, 1)]
    out += [slab("運鈔箱", (0, -0.04, 0.62), (0.36, 0.46, 0.21), bx, 0.012, 0.005), box("運鈔箱蓋縫", (0, -0.04, 0.685), (0.364, 0.464, 0.003), M("鐵灰"), r=0.0005), tube("運鈔箱提把", [(-0.05, -0.272, 0.65), (-0.05, -0.296, 0.65), (0.05, -0.296, 0.65), (0.05, -0.272, 0.65)], 0.006, st, smooth=False), slab("運鈔箱鎖", (0.1, -0.273, 0.66), (0.03, 0.012, 0.04), M("鍍鉻"), 0.004, 0.002, face="y")]
    out.append(put(traces.cashcrate()[0], (0, 0, 0.17), 2))
    return [put(group("運鈔的手推車", [things.real(o) if o.type != "MESH" else o for o in out]), (x, y, 0), turn + 6)]


@part("電腦螢幕和鍵盤")
def nightscreens(p, at, turn, k):
    """沒人的半夜，螢幕幾乎都關了，只有一台忘了關、停在很暗的待機畫面"""
    return common.DO["電腦螢幕和鍵盤"]({**p, "screen": {"L1": 0.6, "L2": 0.4 if k % 3 else 0.0, "L3": 0.12 if k == 1 else 0.0}}, at, turn, k)


# ---------- 廁所 ----------
@part("廁所洗手台檯面")
def wcstone(p, at, turn, k):
    """人造石檯面挖一個盆，下面木皮門櫃"""
    (x, y, z), (w, d, h) = at, p["size"]
    m = surface("廁所檯面石", "#b9b2a2", "Granite001A", 0.5, keep=0.25, detail=0.6, rough=(0.13, 0.24), dirt=0.25, smudge=("SurfaceImperfections016", 0.6, 0.2))

    def dig(o, at):
        """挖一個放得下臉盆的圓洞。底下的櫃子也要挖，不然櫃頂會從盆子裡面冒出來"""
        c = lathe("挖洞", [(0, -0.2), (0.187, -0.2), (0.187, 0.2), (0, 0.2)], at, m, 48)
        b = o.modifiers.new("洞", "BOOLEAN")
        b.operation, b.object, b.solver = "DIFFERENCE", c, "EXACT"
        o = things.real(o)
        kit.bpy.data.objects.remove(c)
        return o
    o = put(dig(box("廁所洗手台檯面", (0, 0, 0), (w, d, 0.04), m, r=0.006), (0.03, 0, 0)), (x, y, 0.81), 0)
    f = surface("廁所櫃木皮", "#7d6750", "oak_veneer_01", 0.9, keep=0.22, rough=(0.3, 0.46), dirt=0.25, low=0.4, turn=(math.pi / 2, 0, 0))
    out = [o, dig(box("廁所櫃", (x - 0.02, y, 0.43), (0.42, 0.85, 0.68), f, r=0.002), (x + 0.03, y, 0.81)), box("廁所櫃踢腳", (x - 0.04, y, 0.045), (0.36, 0.83, 0.09), surface("櫃腳黑", "#35322d", rough=(0.5, 0.7), dirt=0.4), r=0.002)]
    for s in (-1, 1):
        out += [box("廁所櫃門", (x + 0.196, y + s * 0.212, 0.43), (0.018, 0.418, 0.66), f, r=0.002), rod("廁所櫃把手", (x + 0.222, y + s * 0.035, 0.62), (x + 0.222, y + s * 0.035, 0.74), 0.005, brushed(), 14)] + [rod("廁所櫃把手", (x + 0.2, y + s * 0.035, q), (x + 0.222, y + s * 0.035, q), 0.004, brushed(), 12) for q in (0.635, 0.725)]
    return out


@part("廁所洗手盆")
def wcsink(p, at, turn, k):
    return stamp("洗手盆", things.basin, (at[0] + 0.02, at[1], 0.8302), turn) + stamp(("水龍頭", 1), lambda: things.tap("押"), (at[0] - 0.19, at[1], 0.83), turn)


@part("廁所鏡子")
def wcmirror(p, at, turn, k):
    m = surface("鏡面", "#dfe3e2", rough=(0.01, 0.05), metal=1, smudge=("SurfaceImperfections016", 0.8, 0.25), spots=0.3)
    (w, d, h) = p["size"]
    return [box("鏡子", at, (0.006, d, h), m, r=0.001)] + [box("鏡子邊", (at[0], at[1] + s * (d / 2 + 0.006), at[2]), (0.014, 0.014, h + 0.026), M("鋁"), r=0.002) for s in (-1, 1)] + [box("鏡子邊", (at[0], at[1], at[2] + s * (h / 2 + 0.006)), (0.014, d, 0.014), M("鋁"), r=0.002) for s in (-1, 1)]


@part("廁所擦手紙")
def towels(p, at, turn, k):
    """牆上的擦手紙盒：不鏽鋼殼，下面露一截紙"""
    (x, y, z), (w, d, h) = at, p["size"]
    st = brushed()
    out = [slab("擦手紙盒", (x, y, z), (w, d, h), st, 0.012, 0.004, face="x"), box("擦手紙盒縫", (x + w / 2, y, z - 0.02), (0.002, d - 0.02, 0.002), M("鐵灰"), r=0), lathe("擦手紙盒鎖", [(0.008, 0), (0.008, 0.003), (0, 0.003)], (x + w / 2, y, z + h / 2 - 0.03), M("鍍鉻"), 18, tilt=(0, 90))]
    a = Wave(4)
    return out + [things.sheet("擦手紙", lambda u, v: (x + 0.01 + 0.03 * v * v + 0.006 * a(u + v), y + (u - 0.5) * 0.21, z - h / 2 + 0.01 - 0.085 * v + 0.012 * a(u * 1.2)), 16, 8, M("衛生紙"), 0.0004)]


@part("廁所洗手乳")
def wcsoap(p, at, turn, k):
    return stamp("洗手乳", lambda: things.pump("#9fae9f"), (at[0], at[1], 0.8302), turn + 90)


@part("廁所標示（留白）")
def wcsign(p, at, turn, k):
    w, d, h = p["size"]
    return [slab("廁所標示（留白）", at, (w, d, h), surface("標示牌", "#5d7680", rough=(0.3, 0.46), dirt=0.15), 0.01, 0.002, face="y")]


# ---------- 天花板 ----------
@part("監視器")
def dome(p, at, turn, k):
    """半球監視器：白底座、深色透明罩、罩子裡看得到鏡頭"""
    def f():
        w, d = surface("監視器白", "#bdbab1", rough=(0.34, 0.5), dirt=0.2), surface("監視器罩", "#0d0f12", rough=(0.03, 0.09), coat=0.6, dirt=0.06)
        return [group("監視器", [lathe("監視器", [(0, 0), (0.078, 0), (0.08, -0.006), (0.078, -0.034), (0.06, -0.044), (0.052, -0.046)][::-1], (0, 0, 0), w, 44), lathe("監視器罩", [(0.052, -0.04)] + [(0.052 * math.cos(q), -0.044 - 0.05 * math.sin(q)) for q in np.linspace(0, math.pi / 2, 9)], (0, 0, 0), d, 40)])]
    return stamp("監視器", f, (at[0], at[1], 2.838), turn)


@part("逃生燈")
def exitlamp(p, at, turn, k):
    """門口上面那盞：朝大廳裡面"""
    return common.DO["逃生燈"](p, at, turn + 180, k)


def posterframe(w, h, c, seed):
    """鋁框海報（留白）：淡淡的底色和一塊色塊，外面一層透明板。朝 -y"""
    a = M("鋁")
    m = surface("海報底" + c, c, "Paper001", 0.3, detail=0.4, rough=(0.3, 0.5), dirt=0.08)
    n = surface("海報色塊 %d" % seed, ("#6f8c8d", "#a3795c", "#8a8f6c")[seed % 3], "Paper001", 0.3, detail=0.4, rough=(0.3, 0.5), dirt=0.08)
    out = [box("海報框（留白）", (0, -0.004, 0), (w, 0.006, h), m, r=0), box("海報色塊（留白）", (0, -0.0074, h * (0.27 if seed % 2 else -0.3)), (w - 0.03, 0.0008, h * 0.36), n, r=0)]
    out += [box("海報框", (0, -0.009, s * (h / 2)), (w + 0.024, 0.018, 0.022), a, r=0.003) for s in (-1, 1)] + [box("海報框", (s * (w / 2), -0.009, 0), (0.022, 0.0178, h), a, r=0.003) for s in (-1, 1)]
    out.append(new("海報框的透明板", [(-w / 2, -0.0135, -h / 2), (w / 2, -0.0135, -h / 2), (w / 2, -0.0135, h / 2), (-w / 2, -0.0135, h / 2)], [(0, 1, 2, 3)], rooms.glass("海報透明板", 0.03)))
    return [group("海報框（留白）", out)]


def loose21(S):
    """尺寸表裡沒寫的小東西：開關、插座、滅火器、貼在玻璃上的紙、地上的號碼紙、冷氣出風口、桌下的線"""
    out = []
    # 天花板：冷氣出風口、煙霧偵測器、灑水頭
    for x, y in ((-0.3, 4.5), (3.3, 5.1), (-2.7, 11.1), (0.9, 9.3)):
        out += stamp("出風口", vent, (x, y, 2.846), 0)
    for x, y in ((0.9, 3.3), (-2.1, 6.9), (3.9, 8.7), (-3.3, 0.9), (0.3, 12.3)):
        out += stamp("煙霧偵測器", lambda: [lathe("煙霧偵測器", [(0, 0), (0.05, 0), (0.052, -0.008), (0.044, -0.028), (0.03, -0.036), (0, -0.038)][::-1], (0, 0, 0), M("白塑膠"), 36)], (x, y, 2.848))
    # 牆上
    out += stamp("開關板", lambda: fu.switchplate(3), (4.996, 0.42, 1.28), -90) + stamp("插座板", fu.outlet, (4.996, 6.2, 0.32), -90) + stamp("插座板", fu.outlet, (4.996, 8.9, 0.32), -90) + stamp("插座板", fu.outlet, (-4.496, 7.7, 0.32), 90) + stamp("插座板", fu.outlet, (-4.496, 10.3, 0.32), 90)
    out += stamp("滅火器", fu.extinguisher, (-1.42, 2.78, 0), 180) + stamp("滅火器", fu.extinguisher, (-4.3, 4.72, 0), 70)
    # 門面玻璃裡面貼的海報（空白）、營業時間牌（空白）
    for x, z, w, h, c, s in ((1.58, 1.62, 0.42, 0.594, "#c6c4b9", 3), (2.055, 1.6, 0.42, 0.594, "#c4bda9", 4), (4.3, 1.58, 0.42, 0.594, "#b9bdb9", 5)):     # 貼在玻璃上、兩根窗框中間，不能跨過窗框
        out += [put(o, (x, -0.0545, z), 180) for o in fu.pinned(w, h, None, s, c, pins=False, tape=True)]
    out += [put(o, (-1.13, 0.012, 1.5), 180) for o in fu.pinned(0.21, 0.297, "表格", 8, "#d0ccbf", pins=False, tape=True)]
    # 等候區牆上兩張海報框、櫃檯後面牆上的鐘
    out += stamp("海報框1", lambda: posterframe(0.6, 0.85, "#c4bfae", 1), (-3.72, 2.912, 1.72), 180) + stamp("海報框2", lambda: posterframe(0.6, 0.85, "#b9bfba", 2), (-2.68, 2.912, 1.72), 180.6) + stamp("銀行時鐘", lambda: fu.clock(0.17, "#4a4d4e"), (-1.0, 13.294, 2.36), 0)
    # 地上：沒人撿的號碼紙、迴紋針；桌下的線
    out += stamp("號碼紙掉地上", lambda: [desk.page("號碼紙", 0.057, 0.09, desk.paper(None, "#d0cdc2", 3), 7, 0.01)], (0.62, 4.2, 0.001), 35) + stamp("號碼紙掉地上", lambda: [], (-2.7, 5.62, 0.001), 120)
    for i, x in enumerate((-3.72, -2.27, -0.82, 0.63)):
        out.append(kit.cable("桌下的線", [(x - 0.2, 6.62, 0.7), (x - 0.24, 6.56, 0.3), (x - 0.1, 6.58, 0.012), (x + 0.3, 6.55, 0.01)], 0.0032, M(("黑線", "灰線")[i % 2]), None, 0.02, 6, 60 + i))
    for i, y in enumerate((9.5, 10.7)):
        out.append(kit.cable("桌下的線", [(-2.9, y, 0.05), (-2.76, y + 0.2, 0.006), (-2.8, y + 0.7, 0.006)], 0.0032, M(("黑線", "灰線")[i % 2]), 0.006, 0.06, 6, 70 + i))
    # 行員的小東西：便條、護手霜、橡皮筋盒、檯面上一杯花
    out += common.screen_notes(S, ((-4.18, 6.7, 1), (-1.96, 6.72, 2), (-0.5, 6.7, 3)), 0.7505)
    for x, y, t, c in ((-1.86, 7.1, 200, "#7a2f2c"), (-0.045, 6.98, 174, "#33506e")):
        out += stamp(("釘書機", c), lambda: desk.stapler(c), (x, y, 0.7505), t)
    out += stamp("橡皮筋盒", rubberbands, (-3.02, 7.16, 0.7505), 12) + stamp("橡皮筋盒", rubberbands, (-0.035, 7.13, 0.7505), -20)
    return out


def vent():
    """四面出風的冷氣面板"""
    w = surface("出風口白", "#bdbab0", rough=(0.4, 0.55), dirt=0.35, spots=0.2)
    out = [slab("出風口", (0, 0, -0.006), (0.6, 0.6, 0.012), w, 0.01, 0.003)]
    for i in range(4):
        a = i * 90
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        out.append(box("出風口縫", (c * 0.235, s * 0.235, -0.013), (0.04, 0.4, 0.004), M("黑塑膠"), a, r=0.001))
        out.append(box("出風葉", (c * 0.238, s * 0.238, -0.017), (0.03, 0.39, 0.003), w, a, r=0.001, tilt=(0, 24)))
    out += [box("回風格", (0, -0.15 + 0.025 * j, -0.0135), (0.32, 0.004, 0.006), surface("回風格", "#8f8c82", rough=(0.5, 0.7), dirt=0.5), r=0.001) for j in range(13)]
    return [group("出風口", out)]


def rubberbands():
    """裝橡皮筋和迴紋針的小盒"""
    g, out = random.Random(3), [lathe("橡皮筋盒", [(0, 0), (0.036, 0), (0.038, 0.004), (0.041, 0.03), (0.039, 0.03), (0.036, 0.005), (0, 0.004)], (0, 0, 0), M("透明塑膠"), 36)]
    for i in range(12):
        q = [((0.016 + 0.004 * math.sin(3 * a + i)) * math.cos(a) + 0.012 * math.cos(i * 2.4), (0.013 + 0.005 * math.cos(2 * a + i)) * math.sin(a) + 0.012 * math.sin(i * 2.4), 0.006 + 0.0014 * i + 0.002 * math.sin(a * 2 + i)) for a in np.linspace(0, TAU, 12, endpoint=False)]
        out.append(tube("橡皮筋", q, 0.0007, plastic(("#a8813f", "#a8813f", "#8a3f33")[i % 3]), cyclic=True, res=4))
    return [group("橡皮筋盒", [things.real(o) if o.type != "MESH" else o for o in out])]


DO["SET21"]["最後"] = [loose21]

SHELL = {"SET21": bank_shell}
SKY = {"SET21": {"L1": dict(az=196, el=57), "L2": dict(az=236, el=8, power=2.2)}}
