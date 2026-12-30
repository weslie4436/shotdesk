"""窗外對面那棟教室大樓。教室和男廁都看得到，隔著十幾二十公尺，手機拍得到磁磚縫和走廊上的東西，所以要像有人在用。
一間教室寬 9 公尺、一層 3.5 公尺，做幾種樣子，一格一格蓋章，不會每一間都一樣。
每一格都照「面朝 -y」做：u 往右、n 往樓的裡面、z 往上，0 是矮牆外面、這一層的地板。沒有人、沒有字、沒有旗子。"""
import math
import random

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
