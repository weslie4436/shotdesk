"""窗外別人的樓。上半是學校對面那棟教室大樓，下半是公司窗外的舊大樓（block）。隔著十幾二十公尺，手機拍得到磁磚縫和走廊上的東西，所以要像有人在用。
一間教室寬 9 公尺、一層 3.5 公尺，做幾種樣子，一格一格蓋章，不會每一間都一樣。
每一格都照「面朝 -y」做：u 往右、n 往樓的裡面、z 往上，0 是矮牆外面、這一層的地板。沒有人、沒有字、沒有旗子。"""
import math
import random

import bpy
import numpy as np

import kit
import rooms
import things
from kit import box, kelvin, lathe, new, rod, surface
from rooms import join, lit, place, stamp
from things import M

W, F, STAIR = 9.0, 3.5, 4.5                                      # 一間教室多寬、一層多高、樓梯間多寬
DOORS, WINS = ((0.5, 1.45), (7.55, 8.5)), ((1.9, 4.2), (4.8, 7.1))
SILL, TOP, HEAD, ROOF = 1.1, 2.6, 2.95, F - 0.15                  # 窗台、窗戶頂、樑底、天花板
DEEP = 9.4                                                       # 教室最裡面那面牆


def B(name, u0, u1, n0, n1, z0, z1, m, r=0):
    return box(name, ((u0 + u1) / 2, (n0 + n1) / 2, (z0 + z1) / 2), (u1 - u0, n1 - n0, z1 - z0), m, r=r)


def by_mat(name, obs):
    """同一種材質的併成一個，蓋章的時候東西少很多"""
    q = {}
    for o in obs:
        q.setdefault(o.data.materials[0].name if o.data.materials else "", []).append(o)
    return [join(name, v) for v in q.values()]


class Stuff:
    """這棟樓用到的材質。z0 是哪個高度算某一層的地板"""

    def __init__(self, z0):
        st = (z0, F)
        self.low = rooms.tiles("對面矮牆磚", "#a08a74", 0.227, 0.06, gap=0.008, grout="#8b857a", vary=0.17, rough=(0.3, 0.55), shift=0.5, dirt=0.6, drip=0.9, storey=st, drips=(("Leaking003", 1.06, 1.0, 1.9, 0.2), ("Leaking001", 1.06, 0.75, 2.9, 0.6)))
        self.wall = rooms.paint("對面外牆", "#aaa290", dirt=0.5, scuff=0, drip=0.8, storey=st, drips=(("Leaking003", 3.5, 0.55, 1.6, 0.1), ("Leaking001", 2.95, 1.5, 1.3, 0.4)))
        self.back = rooms.paint("對面教室牆", "#b9b4a2", low="#7e9a8c", split=1.22, dirt=0.4, scuff=0.3, drip=0.3, line="#66857a", storey=st)
        self.roof = rooms.paint("對面走廊天花板", "#b5b2a6", dirt=0.5, scuff=0, stain="#8f7a50")
        self.cap = surface("對面矮牆頂", "#a39d90", rough=(0.5, 0.75), dirt=0.6)
        self.al = surface("對面窗框", "#a3a5a2", rough=(0.35, 0.55), metal=0.5, dirt=0.35)
        self.pvc = surface("對面水管", "#a5a093", rough=(0.4, 0.6), dirt=0.45)
        self.door = surface("對面的門", "#5b7a70", rough=(0.4, 0.6), dirt=0.35, scratch=("Scratches002", 0.4, 0.3))
        self.dark = surface("對面暗處", "#33332f", rough=(0.6, 0.8), dirt=0.2)
        self.white = surface("對面白漆", "#c4c0b3", rough=(0.4, 0.6), dirt=0.35)
        self.paper = surface("對面的紙（留白）", "#c9c4b2", rough=(0.5, 0.7), dirt=0.2)
        self.ac = surface("對面室外機", "#b5b2a6", rough=(0.45, 0.65), dirt=0.5)
        self.glass = rooms.glass("對面玻璃", 0.10)


def skeleton(q, w=W, openings=True):
    """不會變的部分：樑、樓板、矮牆、扶手、柱子、水管、教室牆、窗框"""
    m, half = q, W / 2
    out = [B("樑", 0, w, -0.02, 0.28, -0.55, 0, m.wall), B("樓板", 0, w, 0.28, 2.525, -0.15, 0, m.roof)]
    cols = [k * half for k in range(int(round(w / half)))]
    for u in cols:
        out += [B("橫樑", u - 0.15, u + 0.15, 0.28, 2.4, -0.5, -0.15, m.roof), B("柱子", u - 0.24, u + 0.24, -0.11, 0.31, -0.55, HEAD, m.wall)]
        out += [rod("水管", (u + 0.34, -0.075, -0.55), (u + 0.34, -0.075, HEAD), 0.048, m.pvc, 10)] + [B("水管束", u + 0.27, u + 0.41, -0.13, -0.02, z, z + 0.03, m.al) for z in (0.42, 1.9)]
    out += [B("矮牆", 0, w, 0, 0.14, 0, 1.05, m.low), B("矮牆頂", 0, w, -0.045, 0.185, 1.05, 1.10, m.cap)]
    out += [rod("扶手", (0, 0.07, 1.28), (w, 0.07, 1.28), 0.024, m.al, 10)] + [rod("扶手腳", (0.6 + 1.3 * k, 0.07, 1.1), (0.6 + 1.3 * k, 0.07, 1.27), 0.014, m.al, 8) for k in range(int(w / 1.3))]
    if not openings:
        return by_mat("對面大樓", out)
    n0, n1 = 2.4, 2.52
    for a, b in ((0, 0.5), (1.45, 1.9), (4.2, 4.8), (7.1, 7.55), (8.5, 9.0)):
        out.append(B("教室牆", a, b, n0, n1, 0, ROOF, m.back))
    out += [B("教室牆", a, b, n0, n1, TOP, ROOF, m.back) for a, b in DOORS + WINS]          # 只補門窗上面，不要跟旁邊的牆疊在一起
    for a, b in WINS:
        out.append(B("教室牆", a, b, n0, n1, 0, SILL, m.back))
        out.append(B("窗台", a - 0.05, b + 0.05, n0 - 0.09, n1 - 0.01, SILL - 0.035, SILL + 0.012, m.cap))
        out += [B("窗框", a, b, 2.42, 2.5, z, z + h, m.al) for z, h in ((SILL + 0.012, 0.05), (2.1, 0.05), (TOP - 0.05, 0.05))]
        out += [B("窗框", a + (b - a) * k / 4 - (0.025, 0.022, 0.03, 0.022, 0.025)[k] + (0.025, 0, 0, 0, -0.025)[k], a + (b - a) * k / 4 + (0.025, 0.022, 0.03, 0.022, 0.025)[k] + (0.025, 0, 0, 0, -0.025)[k], 2.425, 2.495, SILL + 0.06, TOP - 0.05, m.al) for k in range(5)]
    for a, b in DOORS:
        out += [B("門框", a, a + 0.05, 2.38, 2.5, 0, TOP, m.al), B("門框", b - 0.05, b, 2.38, 2.5, 0, TOP, m.al), B("門框", a + 0.05, b - 0.05, 2.385, 2.495, 2.07, 2.13, m.al)]
    out += [rod("線管", (0, 2.375, 2.74), (w, 2.375, 2.74), 0.013, m.pvc, 8), rod("線管", (3.05, 2.375, 2.74), (3.05, 2.375, ROOF), 0.011, m.pvc, 8)]
    return by_mat("對面大樓", out)


def panes(q):
    P = lambda u, n, z: (u, n, z)
    return [join("對面玻璃", [rooms.pane("對面玻璃", P, a, b, 2.46, SILL + 0.04, TOP - 0.02, q.glass) for a, b in WINS] + [rooms.pane("對面玻璃", P, a + 0.04, b - 0.04, 2.45, 2.12, TOP - 0.01, q.glass) for a, b in DOORS])]


def inside(q, kind):
    """教室裡面：天花板、兩排燈管、那一頭的窗、課桌椅。kind：上課（白天、傍晚開燈）、晚自習（晚上也開）、沒人"""
    g = random.Random({"上課": 1, "晚自習": 2, "沒人": 3}[kind])
    wl, fl = surface("對面教室裡", "#bbb6a4", rough=(0.6, 0.8), dirt=0.3), surface("對面教室地板", "#8a8576", rough=(0.25, 0.5), dirt=0.3)
    wood, leg = surface("對面桌面", "#a58c62", rough=(0.35, 0.55), dirt=0.25), surface("對面桌腳", "#6f958a", rough=(0.4, 0.6), dirt=0.25)
    out = [B("教室地板", 0.05, W - 0.05, 2.53, DEEP, 0.001, 0.02, fl), B("教室天花板", 0.05, W - 0.05, 2.53, DEEP, 2.86, 2.9, wl)]
    out += [B("教室側牆", a, a + 0.05, 2.53, DEEP, 0.02, 2.86, wl) for a in (0.05, W - 0.1)]
    out += [B("教室底牆", 0.1, W - 0.1, DEEP - 0.06, DEEP, 0.02, 0.95, wl), B("教室底牆", 0.1, W - 0.1, DEEP - 0.06, DEEP, 2.45, 2.86, wl)]
    for a, b in ((0.1, 0.7), (3.1, 3.5), (5.9, 6.3), (8.5, 8.9)):
        out.append(B("教室底牆", a, b, DEEP - 0.06, DEEP, 0.95, 2.45, wl))
    out += [B("那頭的窗框", a + 0.8 * k - 0.02, a + 0.8 * k + 0.02, DEEP - 0.05, DEEP - 0.01, 0.95, 2.45, q.al) for a in (0.7, 3.5, 6.3) for k in (1, 2)]
    for i in range(6):                                           # 課桌椅，只看得到上半截
        for j in range(5):
            u, n = 1.4 + 1.15 * i + g.uniform(-0.05, 0.05), 3.6 + 1.05 * j + g.uniform(-0.05, 0.05)
            out += [B("桌面", u - 0.3, u + 0.3, n - 0.2, n + 0.2, 0.72, 0.745, wood), B("桌子抽屜", u - 0.27, u + 0.27, n - 0.18, n + 0.18, 0.58, 0.72, leg), B("椅背", u + 0.42, u + 0.45, n - 0.18, n + 0.18, 0.62, 0.86, wood)]
    out += [B("教室裡的櫃子", 0.12, 0.6, 7.6, 9.1, 0.02, 1.85, q.dark), B("公布欄（留白）", W - 0.13, W - 0.1, 4.0, 7.6, 0.95, 2.1, q.paper)]
    out = by_mat("對面教室", out)
    sky = lit("對面教室那頭的窗", {"L1": (0.86, 0.94, 1.0), "L2": (1.0, 0.72, 0.42), "L3": (0.3, 0.36, 0.55)}, {"L1": 6.5, "L2": 2.2, "L3": 0.02})
    out.append(join("那頭的窗", [new("那頭的窗", [(a, DEEP - 0.02, 0.95), (b, DEEP - 0.02, 0.95), (b, DEEP - 0.02, 2.45), (a, DEEP - 0.02, 2.45)], [(0, 1, 2, 3)], sky) for a, b in ((0.7, 3.1), (3.5, 5.9), (6.3, 8.5))]))
    p = {"上課": {"L1": 24.0, "L2": 24.0, "L3": 0.0}, "晚自習": {"L1": 24.0, "L2": 24.0, "L3": 26.0}, "沒人": {}}[kind]
    tube_ = lit("對面教室的燈管 " + kind, kelvin(5000), p)
    out += [join("對面教室的燈座", [B("燈座", u - 0.62, u + 0.62, n - 0.09, n + 0.09, 2.73, 2.77, q.white) for u in (2.3, 4.6, 6.9) for n in (4.0, 6.2, 8.1)])]
    out += [join("對面教室的燈管", [B("燈管", u - 0.58, u + 0.58, n - 0.05, n + 0.05, 2.70, 2.729, tube_) for u in (2.3, 4.6, 6.9) for n in (4.0, 6.2, 8.1)])]
    return out


def leaf_door(q, a, b, open_):
    """一扇門：上面一塊小玻璃、下面一片踢板、把手。開著的就是推進去靠牆"""
    w = b - a - 0.1
    parts = [B("門", -w / 2, w / 2, -0.02, 0.02, 0.012, 2.065, q.door), B("門上的玻璃", -0.13, 0.17, -0.024, 0.024, 1.32, 1.86, q.dark), B("踢板", -w / 2 + 0.05, w / 2 - 0.05, -0.025, 0.025, 0.06, 0.32, q.al), B("把手", w / 2 - 0.13, w / 2 - 0.09, -0.06, 0.06, 0.95, 1.1, q.al)]
    o = join("對面的門", parts)
    if open_:
        return kit.put(o, (a + 0.08, 2.5 + w / 2 + 0.04, 0), 84)
    return kit.put(o, ((a + b) / 2, 2.455, 0), 0)


def bits(q, kind):
    """走廊上每間不一樣的東西：門開著還是關著、班級牌、貼的紙、掃具、花台、冷氣室外機、走廊的燈"""
    g = random.Random(kind * 11 + 3)
    out = [leaf_door(q, *DOORS[0], kind in (0, 3)), leaf_door(q, *DOORS[1], kind == 2)]
    out += [B("班級牌（留白）", 1.655, 1.685, 1.96, 2.36, 2.36, 2.58, q.white), B("班級牌（留白）", 1.65, 1.69, 1.95, 2.38, 2.58, 2.6, q.door)]
    for u, z, w, h in ((4.36, 1.62, 0.21, 0.297), (4.6, 1.58, 0.21, 0.297), (4.4, 1.28, 0.297, 0.21), (7.33, 1.6, 0.21, 0.297))[:2 + kind % 3]:
        out.append(kit.put(box("貼的紙（留白）", (0, 0, 0), (w, 0.002, h), q.paper, r=0), (u, 2.398, z), 0, tilt=(0, g.uniform(-3, 3))))
    for a, b in WINS:                                            # 窗玻璃上貼的紙、遮光的西卡紙
        if g.random() < 0.75:
            k = g.randrange(4)
            c = surface("對面貼窗的紙 %d" % (kind % 3), ("#b5a65f", "#a9aeb0", "#8fa392")[kind % 3], rough=(0.5, 0.7), dirt=0.2)
            u0 = a + (b - a) * k / 4 + 0.03
            out.append(B("貼窗的紙", u0, u0 + (b - a) / 4 - 0.06, 2.466, 2.468, SILL + 0.07, SILL + (0.42, 0.62, 0.9)[g.randrange(3)], c))
    out += [B("走廊燈座", u - 0.62, u + 0.62, 1.2, 1.36, 2.78, 2.83, q.white) for u in (2.25, 6.75)] + [rod("走廊燈的吊桿", (u + s, 1.28, 2.83), (u + s, 1.28, ROOF), 0.008, q.white, 8) for u in (2.25, 6.75) for s in (-0.45, 0.45)]
    if kind in (1, 3):                                           # 掛在牆上的掃具
        out += [B("掃具架", 8.52, 8.98, 2.36, 2.399, 1.62, 1.66, q.al)]
        for i, c in enumerate(("#8a4a3c", "#4d6f86", "#7d8a52")):
            u = 8.6 + 0.14 * i
            out += [rod("掃把柄", (u, 2.34, 0.62), (u + g.uniform(-0.01, 0.01), 2.34, 1.82), 0.011, q.al, 8), B("掃把頭", u - 0.05, u + 0.05, 2.31, 2.37, 0.38, 0.64, surface("對面掃把" + c, c, rough=(0.6, 0.8), dirt=0.4))]
    out = by_mat("對面走廊的東西", out)
    p = ({"L3": 24.0}, {"L1": 20.0, "L2": 20.0, "L3": 24.0}, {}, {"L3": 24.0})[kind]
    lamp = lit("對面走廊的燈 %d" % kind, kelvin((5200, 4300, 5000, 5600)[kind]), p)
    out.append(join("對面走廊的燈", [B("燈管", u - 0.58, u + 0.58, 1.25, 1.31, 2.755, 2.779, lamp) for u in (2.25, 6.75)]))
    if kind in (0, 2):
        out += outdoor_unit(q, 5.55 if kind else 3.3)
    if kind in (1, 2):                                           # 矮牆外面的花台，花草垂下來
        soil = surface("花台的土", "#3a2f25", rough=(0.9, 1.0), dirt=0.3)
        u0 = 0.75 if kind == 1 else 5.2 + 1.1
        out += [B("花台", u0, u0 + 2.3, -0.33, -0.046, 0.72, 0.96, q.wall), B("花台的土", u0 + 0.04, u0 + 2.26, -0.30, -0.08, 0.955, 0.965, soil)]
        out += rooms.tree((u0 + 1.15, -0.2, 1.06), (2.2, 0.42, 0.42), seed=60 + kind, n=330, leaf=0.07, trunk=False)
        out += rooms.tree((u0 + 0.8, -0.36, 0.72), (1.2, 0.2, 0.66), seed=70 + kind, n=170, leaf=0.06, trunk=False)
    return out


def outdoor_unit(q, u):
    """冷氣室外機：掛在矮牆外面的鐵架上，一條白色管槽沿著牆往上走"""
    dark = surface("室外機風口", "#3d3e3c", rough=(0.5, 0.7), dirt=0.4)
    out = [B("室外機", u - 0.42, u + 0.42, -0.41, -0.09, 0.32, 0.92, q.ac, 0.012), B("管槽", u + 0.5, u + 0.58, -0.055, -0.021, 0.5, 1.049, q.white), B("管槽", u + 0.5, u + 0.58, -0.075, -0.021, 2.951, 3.42, q.white)]
    out += [B("室外機鐵架", x - 0.02, x + 0.02, -0.44, -0.002, 0.27, 0.31, q.al) for x in (u - 0.3, u + 0.3)]
    c = kit.put(lathe("室外機風口", [(0, 0.004), (0.22, 0.004), (0.225, 0.0), (0.24, 0.0), (0.245, -0.01), (0, -0.01)], (0, 0, 0), dark, 32), (u - 0.1, -0.413, 0.62), 0, tilt=(90, 0))
    ring = [kit.put(lathe("室外機網", [(r - 0.004, 0.0), (r + 0.004, 0.0), (r + 0.004, 0.006), (r - 0.004, 0.006), (r - 0.004, 0.0)], (0, 0, 0), q.ac, 32), (u - 0.1, -0.419, 0.62), 0, tilt=(90, 0)) for r in (0.05, 0.1, 0.15, 0.2)]
    return by_mat("冷氣室外機", out[:3]) + by_mat("室外機鐵架", out[3:]) + [join("室外機風口", [things.real(c) if c.modifiers else c]), join("室外機網", [things.real(o) if o.modifiers else o for o in ring])]


def stairs(q):
    """樓梯間：整面磁磚，中間一格一格的花格磚，透得到後面的牆"""
    out = [B("樓梯間外牆", 0.31, 0.95, 0.001, 0.139, 1.1, HEAD, q.low), B("樓梯間外牆", STAIR - 0.95, STAIR - 0.24, 0.001, 0.139, 1.1, HEAD, q.low)]
    u0, u1 = 0.95, STAIR - 0.95
    out += [B("花格磚", u0 + (u1 - u0) * k / 8 - 0.03, u0 + (u1 - u0) * k / 8 + 0.03, 0.01, 0.13, 1.1, HEAD, q.wall) for k in range(1, 8)]
    out += [B("花格磚", u0, u1, 0.012, 0.128, 1.1 + 0.308 * k - 0.028, 1.1 + 0.308 * k + 0.028, q.wall) for k in range(1, 6)]
    out += [B("樓梯間的牆", 0.0, STAIR, 2.4, 2.5, 0, ROOF, q.back), B("樓梯平台", 0.3, STAIR - 0.3, 1.2, 2.4, 1.6, 1.75, q.roof)]
    lamp = lit("對面樓梯間的燈", kelvin(4100), {"L2": 10.0, "L3": 14.0})
    return by_mat("對面樓梯間", out) + [B("對面樓梯間的燈", STAIR / 2 - 0.3, STAIR / 2 + 0.3, 1.0, 1.1, 2.80, 2.84, lamp)]


def rooftop(q, L):
    """屋頂：矮牆、樓梯間凸出來的那一塊、不鏽鋼水塔、水管"""
    st = surface("不鏽鋼水塔", "#b9bbb8", rough=(0.2, 0.4), metal=1, dirt=0.3)
    out = [B("屋頂樑", 0, L, -0.3, 0.28, -0.55, 0.0, q.wall), B("屋頂", 0, L, 0.28, 9.0, -0.2, -0.02, q.roof), B("屋頂矮牆", 0, L, 0, 0.14, 0.0, 1.05, q.low), B("屋頂矮牆頂", 0, L, -0.045, 0.185, 1.05, 1.1, q.cap)]
    out = by_mat("對面屋頂", out)
    for u in (12.0, 33.6):
        out.append(B("樓梯間屋頂", u - 2.2, u + 2.2, 1.6, 6.0, 0, 2.9, q.wall))
        out += [lathe("水塔", [(0, 0), (0.85, 0), (0.85, 1.75), (0.7, 1.95), (0.25, 2.08), (0, 2.08)], (u + 0.9 * s, 3.4, 2.9), st, 28, sharp=50) for s in (-1, 1)]
        out.append(rod("水塔的管子", (u + 1.85, 2.6, 0), (u + 1.85, 2.6, 4.4), 0.03, q.pvc, 8))
    return out


ROW = ("教室", "樓梯", "教室", "教室", "樓梯", "教室", "教室", "教室")


def school(corner, turn, floors, seed=1):
    """整棟樓。corner：從正面看過去左上角起點的 (x, y)；turn：正面朝哪（0 朝 -y、-90 朝 -x、180 朝 +y）；floors：每一層的地板高度"""
    g, q = random.Random(seed), Stuff(floors[0])
    a = math.radians(turn)
    ex, out, L = (math.cos(a), math.sin(a)), [], sum(W if r == "教室" else STAIR for r in ROW)
    P = lambda u, z: (corner[0] + ex[0] * u, corner[1] + ex[1] * u, z)
    for fi, z in enumerate(sorted(floors)):
        u = 0.0
        for i, r in enumerate(ROW):
            if r == "樓梯":
                out += stamp("對面骨架短", lambda: skeleton(q, STAIR, False), P(u, z), turn) + stamp("對面樓梯間", lambda: stairs(q), P(u, z), turn)
                u += STAIR
                continue
            kind = (fi * 3 + i * 2 + g.randrange(2)) % 4
            use = "晚自習" if g.random() < 0.28 else ("上課" if g.random() < 0.7 else "沒人")
            out += stamp("對面骨架", lambda: skeleton(q), P(u, z), turn) + stamp("對面玻璃", lambda: panes(q), P(u, z), turn)
            out += stamp(("對面教室裡", use), lambda: inside(q, use), P(u, z), turn) + stamp(("對面走廊", kind), lambda: bits(q, kind), P(u, z), turn)
            u += W
    return out + stamp("對面屋頂", lambda: rooftop(q, L), P(0, max(floors) + F), turn)


# ---------- 公司窗外的舊大樓 ----------
H, TAU = 3.2, math.tau                                           # 一層多高


class Old:
    """一棟舊大樓的材質。color 是外牆磁磚的顏色，z0 是最底下那一層的地板"""

    def __init__(self, color, z0):
        st, n = (z0, H), "舊大樓" + color
        self.key = color
        self.wall = rooms.tiles(n, color, 0.227, 0.06, gap=0.008, grout="#7f7a6f", vary=0.13, rough=(0.3, 0.55), shift=0.5, dirt=0.65, drip=1.0, storey=st, drips=(("Leaking003", 0.97, 0.95, 1.7, 0.2), ("Leaking001", 3.2, 1.0, 2.3, 0.6)))
        self.band = rooms.paint(n + "樓板", "#a39b8b", dirt=0.6, scuff=0, drip=0.9, storey=st, drips=(("Leaking004", 3.21, 0.4, 1.5, 0.3),))
        self.side = rooms.paint("舊大樓側面", "#9b9485", dirt=0.6, scuff=0, drip=1.0, stain="#5d584d", storey=st, drips=(("Leaking003", 3.2, 2.9, 3.1, 0.1), ("Leaking001", 3.2, 2.2, 2.3, 0.4)))
        self.al = surface("舊大樓鋁窗", "#8f918e", rough=(0.35, 0.55), metal=0.5, dirt=0.4)
        self.brown = surface("舊大樓茶色鋁窗", "#54463a", rough=(0.35, 0.5), metal=0.5, dirt=0.3)
        self.iron = surface("舊大樓鐵窗", "#a7a9a6", rough=(0.3, 0.5), metal=0.8, dirt=0.45)
        self.pvc = surface("對面水管", "#a5a093", rough=(0.4, 0.6), dirt=0.45)
        self.ac = surface("對面室外機", "#b5b2a6", rough=(0.45, 0.65), dirt=0.5)
        self.white = surface("對面白漆", "#c4c0b3", rough=(0.4, 0.6), dirt=0.35)
        self.dark = surface("對面暗處", "#33332f", rough=(0.6, 0.8), dirt=0.2)
        self.rust = surface("舊大樓鐵鏽", "#6d4a35", rough=(0.7, 0.9), dirt=0.5)
        self.glass = rooms.glass("舊大樓玻璃", 0.13)


def fused(name, obs):
    """跟 by_mat 一樣，同一種材質併成一個，但直接接點和面，不用 Blender 的指令。一格有一兩百件，用指令要好幾秒，這樣不到一秒"""
    q, out = {}, []
    for o in obs:
        q.setdefault(o.data.materials[0], []).append(o if o.type == "MESH" and not o.modifiers else things.real(o))
    for m, group in q.items():
        V, L, S, F, nv, nl = [], [], [], [], 0, 0
        for o in group:
            me = o.data
            v, l, s, f = np.empty(len(me.vertices) * 3, np.float32), np.empty(len(me.loops), np.int32), np.empty(len(me.polygons), np.int32), np.empty(len(me.polygons), bool)
            me.vertices.foreach_get("co", v)
            me.loops.foreach_get("vertex_index", l)
            me.polygons.foreach_get("loop_start", s)
            me.polygons.foreach_get("use_smooth", f)
            M = np.array(o.matrix_basis, dtype=np.float32)
            V.append(v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
            L.append(l + nv)
            S.append(s + nl)
            F.append(f)
            nv, nl = nv + len(v) // 3, nl + len(l)
        me = bpy.data.meshes.new(name)
        me.vertices.add(nv)
        me.vertices.foreach_set("co", np.concatenate(V).ravel())
        me.loops.add(nl)
        me.loops.foreach_set("vertex_index", np.concatenate(L))
        S = np.concatenate(S)
        me.polygons.add(len(S))
        me.polygons.foreach_set("loop_start", S)
        me.polygons.foreach_set("use_smooth", np.concatenate(F))
        me.update(calc_edges=True)
        me.set_sharp_from_angle(angle=math.radians(35))
        me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
        old = [x.data for x in group]
        bpy.data.batch_remove(group)
        bpy.data.batch_remove([x for x in old if not x.users])
    return out


def big(w):
    return 0.42, w - 0.42, 0.97, 2.4                             # 大窗：左、右、底、頂


def small(w):
    return (0.38, 0.98, 1.55, 2.25), (1.3, w - 0.36, 0.97, 2.3)  # 小窗那一排：廁所的小窗、房間的窗


def frontage(q, w, hs):
    """一格外牆：照窗戶挖洞，下面一條樓板，右邊一根水管"""
    out, u = [], 0.0
    for a, b, c, d in hs:
        out += [B("外牆", u, a, 0, 0.17, 0, H, q.wall), B("外牆", a, b, 0, 0.17, 0, c, q.wall), B("外牆", a, b, 0, 0.17, d, H, q.wall)]
        out += [B("窗台", a - 0.05, b + 0.05, -0.05, 0.05, c + 0.0005, c + 0.03, q.band), B("雨遮", a - 0.12, b + 0.12, -0.16, 0.012, d + 0.03, d + 0.09, q.band)]
        u = b
    out.append(B("外牆", u, w, 0, 0.17, 0, H, q.wall))
    out.append(B("樓板邊", 0, w, -0.035, -0.0006, H - 0.42, H - 0.09, q.band))
    return out


def sash(q, h, panes, frame, n=0.11, c0=0.03):
    """鋁窗：外框、一扇一扇錯開、玻璃"""
    a, b, c, d = h
    c, f = c + c0, 0.042
    out = [B("窗框", a, b, n - 0.045, n + 0.045, z, z + f, frame) for z in (c, d - f)] + [B("窗框", u, u + f, n - 0.044, n + 0.044, c + f, d - f, frame) for u in (a, b - f)]
    for k in range(panes):
        u0, u1, s = a + f + (b - a - 2 * f) * k / panes, a + f + (b - a - 2 * f) * (k + 1) / panes, 0.018 if k % 2 else -0.018
        out += [B("窗扇", u, u + 0.036, n + s - 0.012, n + s + 0.012, c + f, d - f, frame) for u in (u0, u1 - 0.036)] + [B("窗扇", u0 + 0.036, u1 - 0.036, n + s - 0.0115, n + s + 0.0115, z, z + 0.036, frame) for z in (c + f, d - f - 0.036)]
        out.append(rooms.pane("舊大樓玻璃", lambda u, m, z: (u, m, z), u0 + 0.03, u1 - 0.03, n + s, c + f + 0.03, d - f - 0.03, q.glass))
    return out


def blinds(q, h, down, tilt=0.6):
    """鋁百葉，放到一半"""
    a, b, c, d = h
    out, z = [B("百葉盒", a + 0.05, b - 0.05, 0.2, 0.25, d - 0.09, d - 0.045, q.white)], d - 0.12
    m = surface("舊大樓百葉", "#b9b6a8", rough=(0.35, 0.55), dirt=0.3)
    while z > d - (d - c) * down:
        out.append(kit.put(box("百葉", (0, 0, 0), (b - a - 0.12, 0.036, 0.002), m, r=0), ((a + b) / 2, 0.225, z), 0, tilt=(math.degrees(tilt), 0)))
        z -= 0.04
    return out + [B("百葉底", a + 0.06, b - 0.06, 0.213, 0.237, z - 0.012, z + 0.008, q.white)]


def cage(q, h, seed):
    """鐵窗：往外凸一截，白鐵管一根一根，上面一片浪板，裡面放盆栽和雜物"""
    a, b, c, d = h
    g = random.Random(seed)
    a, b, c, d, n = a - 0.06, b + 0.06, c - 0.12, d + 0.02, -0.40
    out = [B("鐵窗框", a, b, n - 0.012, n + 0.012, z - 0.012, z + 0.012, q.iron) for z in (c, (c + d) / 2 - 0.12, d)]
    out += [B("鐵窗框", u - 0.012, u + 0.012, n + 0.012, -0.001, z - 0.012, z + 0.012, q.iron) for u in (a + 0.012, b - 0.012) for z in (c, (c + d) / 2 - 0.12, d)]
    k = int((b - a) / 0.115)
    out += [rod("鐵窗管", (a + (b - a) * i / k, n, c), (a + (b - a) * i / k, n, d), 0.0075, q.iron, 8) for i in range(k + 1)]
    out += [rod("鐵窗管", (u, n + 0.115 * j, c), (u, n + 0.115 * j, d), 0.0075, q.iron, 8) for u in (a + 0.012, b - 0.012) for j in (1, 2, 3)]
    out += [B("鐵窗底", a + 0.03, b - 0.03, n + 0.04 + 0.075 * j, n + 0.075 + 0.075 * j, c + 0.012, c + 0.022, q.iron) for j in range(4)]
    out.append(corrugated("鐵窗浪板", (a - 0.06, b + 0.06), (n - 0.12, 0.0), (d + 0.02, d + 0.15), surface("舊大樓浪板%d" % (seed % 3), ("#7f8f86", "#9c9a8e", "#5d7a88")[seed % 3], rough=(0.4, 0.6), dirt=0.55)))
    pot = surface("舊大樓花盆", "#8a5a42", rough=(0.6, 0.8), dirt=0.4)
    for i in range(g.randrange(1, 4)):
        u = a + 0.25 + (b - a - 0.5) * g.random()
        r = g.uniform(0.07, 0.1)
        out.append(lathe("花盆", [(0, 0), (r * 0.72, 0), (r, r * 1.7), (r * 0.9, r * 1.7), (0, r * 1.55)], (u, n + 0.17, c + 0.023), pot, 16))
        out += rooms.tree((u, n + 0.17, c + 0.023 + r * 1.7 + 0.13), (0.34, 0.3, 0.34), seed=seed * 7 + i, n=60, leaf=0.075, trunk=False)
    if g.random() < 0.6:                                         # 塞在鐵窗裡的水桶、紙箱
        u = a + 0.3 + (b - a - 0.6) * g.random()
        out.append(B("鐵窗裡的箱子", u - 0.17, u + 0.17, n + 0.06, n + 0.3, c + 0.023, c + 0.26, surface("舊大樓紙箱", "#8f734f", rough=(0.7, 0.9), dirt=0.4)))
    return out


def corrugated(name, us, ns, zs, m, pitch=0.076, amp=0.009):
    """浪板：一條一條的波浪。us 左右、ns 前後、zs 前緣和後緣多高"""
    k = max(8, int((us[1] - us[0]) / pitch * 6))
    V = []
    for i in range(k + 1):
        u = us[0] + (us[1] - us[0]) * i / k
        w = amp * math.sin(TAU * (u - us[0]) / pitch)
        V += [(u, ns[0], zs[0] + w), (u, ns[1], zs[1] + w)]
    o = new(name, V, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(k)], m)
    o.data.polygons.foreach_set("use_smooth", [True] * k)
    return o


def split_ac(q, u, z):
    """分離式冷氣的室外機，鎖在鐵架上，架子下面一道鏽水"""
    dark = surface("室外機風口", "#3d3e3c", rough=(0.5, 0.7), dirt=0.4)
    out = [B("室外機", u - 0.4, u + 0.4, -0.40, -0.10, z, z + 0.56, q.ac, 0.012)] + [B("室外機鐵架", x - 0.02, x + 0.02, -0.43, -0.001, z - 0.045, z - 0.005, q.rust) for x in (u - 0.28, u + 0.28)]
    fan = kit.put(lathe("室外機風口", [(0, 0.004), (0.2, 0.004), (0.205, 0.0), (0.22, 0.0), (0.225, -0.01), (0, -0.01)], (0, 0, 0), dark, 28), (u - 0.1, -0.403, z + 0.28), 0, tilt=(90, 0))
    out += [fan] + [kit.put(lathe("室外機網", [(r - 0.004, 0.0), (r + 0.004, 0.0), (r + 0.004, 0.006), (r - 0.004, 0.006), (r - 0.004, 0.0)], (0, 0, 0), q.ac, 28), (u - 0.1, -0.409, z + 0.28), 0, tilt=(90, 0)) for r in (0.05, 0.1, 0.15)]
    out += [kit.tube("冷氣管", [(u + 0.36, -0.2, z + 0.2), (u + 0.47, -0.16, z + 0.24), (u + 0.5, -0.06, z + 0.5), (u + 0.5, -0.04, z + 0.95)], 0.028, q.white)]
    return out


def den(q, w, kind, hs):
    """窗戶裡面的房間。kind：辦公、住家、倉庫、不在（黑的）。燈另外給，才能同一間有開有關"""
    g = random.Random(kind)
    wl = surface("舊大樓房間牆" + kind, {"辦公": "#b7b3a4", "住家": "#b3a88f", "倉庫": "#8f8a7c", "不在": "#7d796d"}[kind], rough=(0.6, 0.85), dirt=0.35)
    D = 4.4
    out = [B("房間地板", 0.03, w - 0.03, 0.18, D, 0.02, 0.05, surface("舊大樓房間地板", "#6d675a", rough=(0.4, 0.7), dirt=0.4)), B("房間天花板", 0.03, w - 0.03, 0.18, D, 2.72, 2.76, wl), B("房間底牆", 0.03, w - 0.03, D, D + 0.05, 0.05, 2.72, wl)]
    out += [B("房間側牆", u, u + 0.04, 0.18, D, 0.05, 2.72, wl) for u in (0.03, w - 0.07)]
    files = [surface("舊大樓卷宗" + c, c, rough=(0.5, 0.7), dirt=0.25) for c in ("#4d6275", "#7c4a40", "#a7a08c", "#4f5f4c")]
    wood = surface("舊大樓木櫃", "#7d6243", rough=(0.45, 0.65), dirt=0.3)
    if kind == "辦公":                                           # 底牆一整排檔案架，窗邊一台螢幕的背面、一盆植物
        for r in range(4):
            out.append(B("檔案架", 0.3, w - 0.5, D - 0.36, D - 0.01, 0.42 + 0.46 * r, 0.44 + 0.46 * r, q.white))
            u = 0.34
            while u < w - 0.62:
                t = g.choice((0.05, 0.05, 0.08))
                if g.random() < 0.85:
                    out.append(B("卷宗", u, u + t - 0.004, D - 0.3, D - 0.03, 0.441 + 0.46 * r, 0.441 + 0.46 * r + g.uniform(0.27, 0.33), g.choice(files)))
                u += t
        out += [B("窗邊的桌子", 0.5, w - 0.7, 0.42, 1.1, 0.70, 0.74, wood), B("螢幕背面", 0.75, 1.27, 0.62, 0.66, 0.86, 1.2, q.dark), B("螢幕腳", 0.97, 1.05, 0.64, 0.7, 0.741, 0.9, q.dark), B("桌上的文件", 1.45, 1.75, 0.5, 0.72, 0.741, 0.93, files[2])]
    if kind == "住家":                                           # 五斗櫃、冰箱、牆上的月曆（留白）
        out += [B("五斗櫃", 0.35, 1.35, D - 0.5, D - 0.01, 0.05, 1.15, wood), B("冰箱", w - 0.95, w - 0.3, D - 0.62, D - 0.01, 0.05, 1.72, q.white), B("月曆（留白）", 1.55, 1.9, D - 0.02, D - 0.008, 1.35, 1.9, files[2]), B("櫃子上的電視", 0.5, 1.2, D - 0.32, D - 0.27, 1.2, 1.62, q.dark), B("衣櫃", 0.071, 0.62, 1.8, 3.0, 0.05, 2.05, wood)]
    if kind == "倉庫":                                           # 紙箱疊到窗邊
        ctn = surface("舊大樓紙箱", "#8f734f", rough=(0.7, 0.9), dirt=0.4)
        for i in range(9):
            u, z = 0.35 + (w - 1.1) * (i % 3) / 2.0 + g.uniform(-0.04, 0.04), 0.05 + 0.42 * (i // 3) * 1.0
            if i > 6 and g.random() < 0.5:
                continue
            out.append(kit.put(box("紙箱", (0, 0, 0.2), (0.5, 0.4, 0.4 - 0.002), ctn, r=0), (u + 0.12, 0.5 + g.uniform(0, 0.1), z + 0.42), g.uniform(-6, 6)))
        out.append(B("鐵架", 0.3, w - 0.4, D - 0.5, D - 0.02, 1.5, 1.53, q.iron))
    return out


def lamps(q, w, kind, late):
    """房間天花板的燈。辦公是兩片平板燈、住家是一盞圓的黃燈。late：半夜還亮著"""
    if kind == "住家":
        m = lit("舊大樓的燈 住家%d" % late, kelvin(3100), {"L1": 0.0, "L2": 26.0, "L3": 30.0 * late})
        return [lathe("圓的吸頂燈", [(0, -0.07), (0.16, -0.06), (0.22, -0.02), (0.22, 0.0), (0, 0.0)], (w / 2, 2.3, 2.715), m, 24)]
    c = {"辦公": 4900, "倉庫": 4100, "不在": 4900}[kind]
    m = lit("舊大樓的燈 %s%d" % (kind, late), kelvin(c), {"L1": 11.0, "L2": 13.0, "L3": 15.0 * late})
    return [B("房間的燈", w / 2 - 0.55, w / 2 + 0.55, n - 0.12, n + 0.12, 2.695, 2.718, m) for n in (1.3, 3.0)]


def bay(q, w, look, room, on, seed):
    """一格的窗和窗裡面。look：大窗、百葉、鐵窗、窗型冷氣、小窗。on：0 沒開燈、1 開到傍晚、2 半夜還亮著"""
    g = random.Random(seed)
    hs = small(w) if look == "小窗" else (big(w),)
    out, fr = [], q.brown if seed % 10 == 1 else q.al
    if look == "小窗":
        out += sash(q, hs[0], 1, fr) + sash(q, hs[1], 2, fr) + split_ac(q, 1.95, 0.16)
        out += [B("毛玻璃後面", hs[0][0] + 0.05, hs[0][1] - 0.05, 0.16, 0.165, hs[0][2] + 0.05, hs[0][3] - 0.05, q.white), rod("抽風口", (0.68, -0.09, 2.52), (0.68, 0.02, 2.52), 0.07, q.pvc, 16)]
    else:
        h = hs[0]
        out += sash(q, h, 4 if w > 2.8 else 3, fr)
        if look == "百葉":
            out += blinds(q, h, (0.45, 0.72, 1.0)[seed % 3], (0.5, 0.9, 0.2)[seed % 3])
        if look == "鐵窗":
            out += cage(q, h, seed)
        if look == "窗型冷氣":                                    # 右邊那格玻璃換成一台冷氣，上面補一塊板子
            u1 = h[1] - 0.05
            out += [B("窗型冷氣", u1 - 0.62, u1 - 0.02, -0.34, 0.4, h[2] + 0.075, h[2] + 0.5, q.ac, 0.01), B("補的板子", u1 - 0.64, u1, 0.03, 0.045, h[2] + 0.5, h[3] - 0.045, q.white), B("冷氣鐵架", u1 - 0.6, u1 - 0.04, -0.33, -0.001, h[2] + 0.02, h[2] + 0.05, q.rust)]
            out += [B("冷氣的百葉", u1 - 0.58, u1 - 0.06, -0.345, -0.341, h[2] + 0.11 + 0.034 * k, h[2] + 0.125 + 0.034 * k, q.dark) for k in range(11)]
        if g.random() < 0.35 and look != "鐵窗":                  # 玻璃上貼的紙、窗邊堆的東西
            u = h[0] + 0.1 + 0.5 * g.random()
            out.append(B("貼窗的紙", u, u + 0.36, 0.165, 0.167, h[2] + 0.12, h[2] + 0.62, surface("對面貼窗的紙 1", "#a9aeb0", rough=(0.5, 0.7), dirt=0.2)))
    out += den(q, w, room, hs) + (lamps(q, w, room, on - 1) if on else [])
    leaves = [o for o in out if o.name.startswith("窗外的樹")]
    return fused("舊大樓", [o for o in out if not o.name.startswith("窗外的樹")]) + leaves


def topdeck(q, L, D, seed):
    """屋頂：矮牆、鐵皮加蓋、白鐵水塔、水管、天線"""
    g = random.Random(seed)
    st = surface("不鏽鋼水塔", "#b9bbb8", rough=(0.2, 0.4), metal=1, dirt=0.3)
    out = [B("屋頂", 0.15, L - 0.15, 0.15, D, -0.02, 0.06, q.side), B("屋頂矮牆", 0, L, 0, 0.15, 0.0, 1.1, q.wall), B("屋頂矮牆頂", -0.03, L + 0.03, -0.04, 0.19, 1.1, 1.16, q.band)] + [B("屋頂矮牆", u, u + 0.15, 0.15, D, 0.0, 1.1, q.side) for u in (0, L - 0.15)]
    u0, u1 = L * 0.08, L * 0.5
    tin = surface("鐵皮加蓋", "#6f8478", rough=(0.4, 0.65), metal=0.3, dirt=0.6)
    out += [corrugated("鐵皮屋頂", (u0 - 0.3, u1 + 0.3), (0.5, 5.2), (2.75, 3.5), tin, 0.15, 0.016), corrugated_wall("鐵皮牆", (u0, u1), 0.95, (0.06, 2.8), surface("鐵皮牆", "#9d9a8c", rough=(0.45, 0.65), metal=0.2, dirt=0.6))]
    out += [B("鐵皮屋的窗", u0 + 0.8 + 1.7 * k, u0 + 1.9 + 1.7 * k, 0.9, 0.93, 1.35, 2.2, q.dark) for k in range(int((u1 - u0 - 1.0) // 1.7))] + [rod("鐵皮屋的柱子", (u, 0.6, 0.06), (u, 0.6, 2.75), 0.04, q.rust, 8) for u in (u0 - 0.1, (u0 + u1) / 2, u1 + 0.1)]
    for i, k in enumerate((0.66, 0.82)):
        u, r = L * k, (0.62, 0.52)[i]
        out += [B("水塔架", u + sx * r * 0.62 - 0.03, u + sx * r * 0.62 + 0.03, 2.4 + sy * r * 0.62 - 0.03, 2.4 + sy * r * 0.62 + 0.03, 0.06, 1.5, q.rust) for sx in (-1, 1) for sy in (-1, 1)] + [B("水塔架", u - r * 0.7, u + r * 0.7, 2.4 - r * 0.7, 2.4 + r * 0.7, 1.5, 1.56, q.rust)]
        out += [lathe("水塔", [(0, 0), (r, 0), (r, 1.35), (r * 0.8, 1.55), (r * 0.25, 1.66), (0, 1.66)], (u, 2.4, 1.56), st, 28, sharp=50), rod("水塔的管子", (u + r + 0.05, 2.2, 0.06), (u + r + 0.05, 2.2, 3.0), 0.025, q.pvc, 8)]
    u = L * 0.92
    out += [rod("天線", (u, 0.4, 0.06), (u, 0.4, 3.6), 0.018, q.iron, 8)] + [rod("天線", (u - 0.5 + 0.06 * k, 0.4, 3.5 - 0.22 * k), (u + 0.5 - 0.06 * k, 0.4, 3.5 - 0.22 * k), 0.007, q.iron, 6) for k in range(4)]
    return fused("舊大樓屋頂", out)


def corrugated_wall(name, us, n, zs, m, pitch=0.2, amp=0.012):
    k = max(8, int((us[1] - us[0]) / pitch * 6))
    V = []
    for i in range(k + 1):
        u = us[0] + (us[1] - us[0]) * i / k
        w = amp * math.sin(TAU * (u - us[0]) / pitch)
        V += [(u, n + w, zs[0]), (u, n + w, zs[1])]
    return new(name, V, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(k)], m)


def block(corner, turn, cols, w, z0, floors, color, seed=1, deep=9.0, lo=-7.0, lights=0.35, late=()):
    """一棟舊大樓。corner：從正面看過去左邊的牆角 (x, y)；turn：正面朝哪（0 朝 -y、-90 朝 -x）；cols 幾格、一格多寬 w；lo 以下看不到，用一塊牆代替；
    lights 有幾成的房間開著燈；late 是一定要亮到半夜的 [(第幾層, 第幾格)]，從 0 算。同一排上下的窗戶一樣大，裝了什麼、住了誰每層不一樣"""
    g, q = random.Random(seed), Old(color, z0)
    a = math.radians(turn)
    ex, ny, L = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a)), cols * w
    P = lambda u, z, n=0.0: (corner[0] + ex[0] * u + ny[0] * n, corner[1] + ex[1] * u + ny[1] * n, z)
    row = ["小窗" if c % 4 == (1 if cols < 4 else 2) else "大窗" for c in range(cols)]
    # 每棟樓從同一組格子裡挑：窗戶上裝了什麼、裡面住誰、燈開到幾點。0 沒開、1 開到傍晚、2 半夜還亮著
    ROOMS = (("百葉", "辦公", 2, 0), ("大窗", "辦公", 1, 1), ("鐵窗", "住家", 2, 0), ("百葉", "不在", 0, 2), ("窗型冷氣", "辦公", 0, 1), ("大窗", "倉庫", 0, 0), ("鐵窗", "不在", 0, 1), ("百葉", "辦公", 1, 1), ("大窗", "不在", 0, 2), ("窗型冷氣", "住家", 1, 0))
    TOILET = (("小窗", "住家", 2, 0), ("小窗", "不在", 0, 1), ("小窗", "住家", 0, 2))
    out, first, last = [], None, None
    for f in range(floors):
        z = z0 + H * f
        if z < lo:
            continue
        first = z if first is None else first
        for c in range(cols):
            pool = [k for k in (TOILET if row[c] == "小窗" else ROOMS) if k != last]
            lamp = [k for k in pool if k[2]]
            last = g.choice(lamp) if g.random() < lights and lamp else g.choice([k for k in pool if not k[2]])
            if (f, c) in late:
                last = [k for k in (TOILET if row[c] == "小窗" else ROOMS) if k[2] == 2][(f + c) % (1 if row[c] == "小窗" else 2)]
            look, room, on, k = last
            out += stamp(("舊大樓牆", color, w, row[c]), lambda: fused("舊大樓", frontage(q, w, small(w) if row[c] == "小窗" else (big(w),))), P(c * w, z), turn)
            out += stamp(("舊大樓", w, *last), lambda: bay(q, w, look, room, on, k + 10 * on), P(c * w, z), turn)
    top = z0 + H * floors

    def rest():                                                  # 房間後面的樓身、兩邊的側牆、水管、垂下來的電線
        h = top - first
        o = [B("樓身", 0.0, L, 4.6, deep, 0, h, q.side)] + [B("側牆", u, u + 0.025, 0.172, 4.6, 0, h, q.side) for u in (0.0, L - 0.025)]
        for c in range(cols):
            u = c * w + 0.14
            if c % 2 == 0:
                o.append(rod("外牆水管", (u, -0.075, 0), (u, -0.075, h + 0.4), 0.045, q.pvc, 10))
                o += [B("水管束", u - 0.06, u + 0.06, -0.125, -0.02, 1.2 + 1.6 * j, 1.225 + 1.6 * j, q.rust) for j in range(int(h / 1.6))]
        for j in range(4):
            u0, u1, z = g.uniform(0, L * 0.3), g.uniform(L * 0.6, L), g.uniform(0.3, h - 1.0)
            z = H * round(z / H) + 2.95 + 0.03 * j - (H if z > h - 2 else 0)
            o.append(kit.tube("外牆的電線", [(u0 + (u1 - u0) * t / 8, -0.055 - 0.01 * j, z - 0.16 * math.sin(math.pi * t / 8) - 0.03 * (t % 2)) for t in range(9)], 0.008, q.dark))
        return fused("舊大樓", o)
    out += stamp(("舊大樓樓身", color, seed), rest, P(0, first), turn) + stamp(("舊大樓屋頂", color, seed), lambda: topdeck(q, L, deep, seed), P(0, top), turn)
    under = kit.put(B("樓下", 0, L, 0, deep, 0, first - z0, q.wall), P(0, z0), turn)
    return out + [under]


def street(at, size, k, power):
    """街燈從底下照上來的光。半夜屋裡關了燈，天花板靠窗那一截會亮，就是它。鏡頭看不到這一片"""
    x, y, z = at
    m = lit("街上的光 %d" % k, kelvin(k), power)
    return [new("街上的光", [(x - size[0] / 2, y - size[1] / 2, z), (x + size[0] / 2, y - size[1] / 2, z), (x + size[0] / 2, y + size[1] / 2, z), (x - size[0] / 2, y + size[1] / 2, z)], [(0, 1, 2, 3)], m)]
