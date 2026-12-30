"""學校篇：男生廁所、高中教室和走廊、教職員辦公室。尺寸和位置都從 specs/sets.js 來，這裡只決定長什麼樣。"""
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
from kit import box, group, kelvin, lathe, new, put, rod, slab, surface, tube
from rooms import lit, place, stamp
from things import M, TAU, plastic

DO = {"SET12": {}, "SET11": {}, "SET13": {}}


def part(sid, *names):
    """這個場景裡叫這個名字（或這種家具）的東西怎麼做。f(p, at, turn, 第幾個)，回傳做好的東西"""
    def w(f):
        for n in names:
            DO[sid][n] = f
        return f
    return w


# ---------- 對面那棟樓、樹、我們這邊的走廊：廁所和教室都看得到 ----------
def building(axis, line, away, lo, hi, floors, wall, band, dark=(0.35, 0.33, 0.3), bay=4.5, lamps=("L3",), seed=1):
    """對面的教室大樓：每層有矮牆、走廊、柱子、教室的門窗。axis：沿著 x 還是 y 長；line：正面在哪；away：往哪邊是樓的裡面（±1）"""
    P = (lambda u, n, z: (u, line + away * n, z)) if axis == "x" else (lambda u, n, z: (line + away * n, u, z))
    B = lambda name, u0, u1, n0, n1, z0, z1, m: box(name, P((u0 + u1) / 2, (n0 + n1) / 2, (z0 + z1) / 2), (u1 - u0, n1 - n0, z1 - z0) if axis == "x" else (n1 - n0, u1 - u0, z1 - z0), m, r=0)
    g = random.Random(seed)
    slabm = surface("對面樓板", "#a9a498", rough=(0.7, 0.9), dirt=0.3)
    back = surface("對面教室牆", "#8d8a7e", rough=(0.6, 0.8), dirt=0.25)
    door, win = surface("對面的門", "#54736b", rough=(0.4, 0.6), dirt=0.2), surface("對面的窗", "#20282b", rough=(0.06, 0.12))
    fr = surface("對面窗框", "#9da09c", rough=(0.4, 0.6))
    room = lit("對面教室的燈", kelvin(4900), {"L3": 7.0, "L2": 2.2})
    hallm = lit("對面走廊的燈", kelvin(5200), {"L3": 16.0})
    out = []
    zs = sorted(floors)
    for z in zs:
        out.append(B("對面樓板", lo, hi, -0.05, 2.4, z - 0.45, z, slabm))
        out.append(B("對面矮牆", lo, hi, 0, 0.14, z, z + 1.1, band))
        out.append(B("對面教室牆", lo, hi, 2.4, 2.5, z, z + 3.05, back))
        u = lo + 0.6
        while u + 9 < hi:                                       # 一間教室：前門、兩排窗、後門
            on = g.random() < 0.3
            for a, b, z0, z1, m in ((0.5, 1.45, 0, 2.1, door), (7.5, 8.45, 0, 2.1, door), (1.9, 4.2, 1.1, 2.6, room if on else win), (4.8, 7.1, 1.1, 2.6, room if on else win)):
                out.append(B("對面門窗", u + a, u + b, 2.36, 2.4, z + z0, z + z1, m))
                if m is not door:
                    out += [B("對面窗框", u + a + (b - a) * k / 3 - 0.02, u + a + (b - a) * k / 3 + 0.02, 2.33, 2.36, z + z0, z + z1, fr) for k in range(4)]
            if g.random() < 0.6:
                out.append(B("對面走廊的燈", u + 4.2, u + 5.4, 1.1, 1.2, z + 2.98, z + 3.02, hallm))
            u += 9
    top = zs[-1] + 3.05
    out.append(B("對面屋頂", lo, hi, -0.3, 2.6, top, top + 0.5, wall))
    out.append(B("對面屋頂", lo, hi, 0, 0.14, top + 0.5, top + 1.6, wall))
    u = lo
    while u <= hi:
        out.append(B("對面柱子", u - 0.24, u + 0.24, -0.12, 0.3, zs[0] - 4, top, wall))
        u += bay
    out.append(B("對面底下", lo, hi, 0.1, 2.5, zs[0] - 4, zs[0] - 0.45, surface("對面底下", "#5b5750", rough=(0.8, 0.95))))
    return [group("對面大樓", out)]


# ==================== 男生廁所 ====================
WET = [(-1.02, 1.05, 0.42), (-0.62, 1.55, 0.2), (1.02, 5.72, 0.42), (0.62, 5.35, 0.18), (1.33, 3.35, 0.2), (0.95, 0.75, 0.22), (-0.25, 2.55, 0.15)]


def toilet_shell(S):
    wall = rooms.tiles("廁所牆磚", "#cfcfc4", 0.1, 0.1, gap=0.0032, grout="#8f8b7e", vary=0.075, rough=(0.07, 0.2), tilt=0.012, odd=("#b9c2bd", 0.02), dirt=0.42, band=(1.5, 1.6, "#5f8580"), drip=0.45, damp=0.5, upper=(1.8, "#c6c3b4"))
    floor = rooms.tiles("廁所地磚", "#8a8d85", 0.1, 0.1, gap=0.004, grout="#5b5850", vary=0.16, rough=(0.22, 0.42), tilt=0.008, odd=("#6f7f7c", 0.035), dirt=0.75, wet=WET, bump=0.0012, stain="#4a4234")
    board = surface("隔間板", "#87a09a", "Plastic004", 0.6, detail=0.3, rough=(0.26, 0.4), bump=0.00012, dirt=0.12, low=0.5, smudge=("Fingerprints006", 0.8, 0.4), scratch=("Scratches002", 0.9, 0.35), extra=scribble)
    edge = surface("隔間板邊", "#3e4a48", rough=(0.4, 0.55), dirt=0.2)
    out_wall = rooms.paint("走廊牆", "#c9c4b2", low="#7e9791", split=1.25, dirt=0.3, scuff=0.45, drip=0.35, line="#5d756f")
    roof = rooms.paint("廁所天花板", "#cbc8bd", dirt=0.45, scuff=0, stain="#8f7a50")
    steel = M("不鏽鋼")
    gate = surface("入口門框", "#b3b0a4", "concrete_floor_worn_001", 0.6, detail=0.4, rough=(0.2, 0.36), dirt=0.3, low=0.4)
    alu = surface("鋁窗框", "#a7a9a6", rough=(0.35, 0.5), metal=0.9, dirt=0.3, spots=0.3)

    def walls(w):
        n = w["name"]
        if n == "入口這面牆":
            return wall, out_wall, gate
        if n == "走廊的矮牆":
            return None
        if n.startswith("隔間"):
            return board, board, edge
        return wall, wall, alu if n == "最裡面的牆" else None

    def hole(w, h):
        if h.get("name") == "入口門框":
            return dict(frame=dict(mat=gate, wide=0.055, deep=0.15, sill=surface("門檻石", "#6f6b62", rough=(0.25, 0.45), dirt=0.4)))
        if h.get("name") == "氣窗框":
            return dict(window=dict(frame=alu, gl=rooms.glass("氣窗玻璃", 0.2)), deep=0.034)
        return {}
    out = rooms.shell(S, dict(
        floor={"wc": floor, "out": rooms.terrazzo("走廊磨石子", base="#8d8576", wear=0.45, rough=(0.2, 0.45))}, ceil={"wc": roof, "out": rooms.paint("走廊天花板", "#cfccc0", dirt=0.3, scuff=0)},
        wall=walls, hole=hole, doors={"隔間門": stall_door}, stretch={"out": ((-14, 14), (-2.62, -0.12)), "入口這面牆": (-14, 14)},
        fill={"氣窗的霧面玻璃": rooms.frosted("氣窗的霧面玻璃", {"L1": 12.0, "L2": 1.3, "L3": 0.012}, {"L1": (1, 1, 1), "L2": (1.25, 0.9, 0.62), "L3": (0.8, 0.95, 1.3)}, low=1.85)}))
    # 磁磚收邊、隔間的上橫料和腳
    trim = surface("磁磚收邊", "#b9b8ac", rough=(0.12, 0.25), dirt=0.35)
    out += [box("磁磚收邊", (0, 6.395, 1.803), (4, 0.012, 0.014), trim, r=0.004), box("磁磚收邊", (-1.995, 3.2, 1.803), (0.012, 6.4, 0.014), trim, r=0.004), box("磁磚收邊", (1.995, 3.2, 1.803), (0.012, 6.4, 0.014), trim, r=0.004)]
    out.append(box("隔間上橫料", (-0.7, 4.375, 2.045), (0.045, 4.05, 0.04), M("鋁"), r=0.004))
    for y in (2.42, 3.39, 4.4, 5.41, 6.36):
        out += [lathe("隔間腳", [(0, 0), (0.028, 0), (0.028, 0.004), (0.012, 0.01), (0.012, 0.075), (0.02, 0.08), (0.02, 0.09), (0, 0.09)], (-0.7, y, 0), steel, 24)]
    for y in (2.37, 3.39, 4.4, 5.41):
        out.append(lathe("隔間腳", [(0, 0), (0.028, 0), (0.028, 0.004), (0.012, 0.01), (0.012, 0.075), (0.02, 0.08), (0.02, 0.09), (0, 0.09)], (-1.75, y, 0), steel, 24))
    return out


def scribble(N, vec, c):
    """隔間板上被鑰匙刮過、擦不掉的筆跡：只有線條，沒有字"""
    im = kit.image("GraffitiSet001", "Opacity")
    p = N.add("ShaderNodeNewGeometry").outputs["Position"]
    q = N.pic(p, im, 1.35, 0.37, 0.0)
    m = N.math("MULTIPLY", N.ramp(q, 0.3, 0.7), N.ramp(N.noise(p, 1.4, 3), 0.56, 0.66))
    return N.mix(N.math("MULTIPLY", m, 0.14), c, (0.12, 0.13, 0.14))


def stall_door(w, h, leaf):
    """隔間門：抗倍特板、三個鉸鏈、一個看得到紅綠的門閂"""
    b, st = kit.MATS["隔間板"], M("不鏽鋼")
    out = [box("隔間門", (w / 2, 0, h / 2), (w, 0.018, h), b, r=0.002)]
    for z in (0.2, h / 2, h - 0.2):
        out += [rod("鉸鏈", (0.002, 0, z - 0.035), (0.002, 0, z + 0.035), 0.0075, st, 16), box("鉸鏈", (0.024, 0, z), (0.045, 0.024, 0.05), st, r=0.002)]
    for s in (-1, 1):
        out += [slab("門閂", (w - 0.045, s * 0.0115, 0.96), (0.055, 0.006, 0.055), st, 0.027, 0.002, face="y"), box("門閂把", (w - 0.045, s * 0.02, 0.96), (0.038, 0.012, 0.01), st, r=0.003)]
    out.append(slab("門閂的顏色", (w - 0.045, -0.0148, 0.979), (0.018, 0.0012, 0.007), surface("門閂綠", "#4d7b57", rough=(0.3, 0.45)), 0.003, 0.0003, face="y"))
    out += [rod("衣帽鉤", (w / 2, 0.009, h - 0.18), (w / 2, 0.045, h - 0.17), 0.004, st, 12)]
    return [group("隔間門", out)]


DO["SET12"]["不用做"] = ("對面大樓", "對面大樓的走廊", "磁磚腰線", "走廊的柱子")      # 外面那一段和磁磚裡已經做了


@part("SET12", "外面")
def toilet_out(S):
    """門口外面：走廊的矮牆、欄杆、柱子、操場邊的樹、對面大樓"""
    low = rooms.tiles("矮牆磚", "#a8977f", 0.2, 0.06, gap=0.006, grout="#8b857a", vary=0.16, rough=(0.35, 0.6), shift=0.5, dirt=0.5, damp=0.3)
    cap = surface("矮牆頂", "#a39d90", rough=(0.5, 0.75), dirt=0.45)
    out = [box("走廊的矮牆", (0, -2.7, 0.53), (28, 0.16, 1.06), low, r=0), box("走廊的矮牆頂", (0, -2.7, 1.08), (28, 0.22, 0.045), cap, r=0.006)]
    out += [rod("欄杆", (-14, -2.7, 1.24), (14, -2.7, 1.24), 0.025, M("不鏽鋼"), 24)] + [rod("欄杆", (x, -2.7, 1.1), (x, -2.7, 1.235), 0.016, M("不鏽鋼"), 16) for x in np.arange(-13, 14, 1.5)]
    pillar = surface("走廊柱子", "#c2bdae", "painted_plaster_wall", 1.9, detail=0.4, rough=(0.5, 0.7), dirt=0.25, low=0.4)
    out += [box("走廊的柱子", (-1.6 + 4.5 * k, -2.66, 1.6), (0.42, 0.36, 3.2), pillar, r=0.012) for k in range(-3, 4)]
    out += [box("走廊的樑", (0, -2.66, 3.02), (28, 0.3, 0.36), pillar, r=0.008)]
    out += building("x", -16.8, -1, -30, 30, (-3.75, -0.25, 3.25), rooms.paint("對面外牆", "#8f8573", dirt=0.45, scuff=0, drip=0.7), rooms.paint("對面矮牆漆", "#857868", dirt=0.45, scuff=0, drip=0.7))
    ground = surface("操場", "#6d6a52", rough=(0.9, 1.0), dirt=0.4)
    out.append(new("地面", [(-60, -60, -7.5), (60, -60, -7.5), (60, 0, -7.5), (-60, 0, -7.5)], [(0, 1, 2, 3)], ground))
    for i, (x, y, z, w) in enumerate(((-3.2, -8.6, -0.2, 5.0), (2.6, -9.4, 0.4, 5.4), (8.5, -8.8, -0.5, 5.0))):
        out += rooms.tree((x, y, z), (w, w * 0.85, 4.4), seed=20 + i)
    rooms.portal(lambda u, n, z: (u, -2.62, z), -9, 9, 1.1, 2.84, 0, (0, 1, 0))
    return out


STONE = lambda: surface("洗手台石", "#9b958a", "Granite001A", 0.5, keep=0.35, detail=0.8, rough=(0.16, 0.34), dirt=0.25, smudge=("SurfaceImperfections016", 0.7, 0.5), scratch=("SurfaceImperfections005", 0.6, 0.3))


@part("SET12", "洗手台檯面")
def counter(p, at, turn, k):
    """石頭檯面，挖三個洞放洗手盆。檯面上有水漬"""
    (x, y, z), (w, d, h) = at, p["size"]
    m = STONE()
    top = box("洗手台檯面", (0, 0, 0), (w, d, h), m, r=0.006)
    for i in range(3):
        c = lathe("挖洞", [(0, -0.2), (0.187, -0.2), (0.187, 0.2), (0, 0.2)], (0.03, -0.68 + 0.68 * i, 0), m, 48)
        b = top.modifiers.new("洞", "BOOLEAN")
        b.operation, b.object, b.solver = "DIFFERENCE", c, "EXACT"
        c.hide_render = c.hide_viewport = True
        c["cutter"] = 1
    put(top, (x, y, z), turn)
    for o in list(kit.bpy.data.objects):
        if o.get("cutter") and o.name.startswith("挖洞"):
            o.location = (x + 0.03, y + o.location.y, z)
            o["cutter"] = 2
    return [top]


@part("SET12", "洗手台下面的矮牆", "洗手台的支腳")
def apron(p, at, turn, k):
    return [box(p["name"], at, p["size"], kit.MATS["廁所牆磚"], r=0.002)]


@part("SET12", "洗手盆")
def sink(p, at, turn, k):
    out = stamp("洗手盆", things.basin, (at[0] + 0.03, at[1], 0.8302), turn)
    out += stamp(("水龍頭", k % 2), lambda: things.tap("押" if k % 2 else "十字"), (at[0] - 0.215, at[1], 0.83), turn)
    return out


@part("SET12", "洗手台下的水管")
def under(p, at, turn, k):
    return stamp("排水管", things.trap, (-1.7, at[1], 0.69), 90)


@part("SET12", "鏡子")
def mirror(p, at, turn, k):
    m = surface("鏡面", "#dfe3e2", rough=(0.01, 0.05), metal=1, smudge=("SurfaceImperfections016", 0.8, 0.25), spots=0.3)
    (w, d, h) = p["size"]
    return [box("鏡子", at, (0.006, d, h), m, r=0.001)] + [box("鏡子邊", (at[0] - 0.002, at[1] + s * (d / 2 + 0.006), at[2]), (0.012, 0.014, h + 0.02), M("鋁"), r=0.002) for s in (-1, 1)] + [box("鏡子邊", (at[0] - 0.002, at[1], at[2] + s * (h / 2 + 0.006)), (0.012, d + 0.026, 0.014), M("鋁"), r=0.002) for s in (-1, 1)]


@part("SET12", "小便斗")
def urinal(p, at, turn, k):
    out = stamp("小便斗", things.urinal, (at[0], at[1], 0), turn)
    if k < 4:
        out += stamp("小便斗隔板", things.splitter, (1.8, at[1] + 0.4, 0), 0)
    return out


@part("SET12", "小便斗上方的水管", "隔間上方的水箱管線", "天花板的水管")
def pipes(p, at, turn, k):
    (w, d, h) = p["size"]
    r = w / 2
    m = surface("老水管", "#a9a698", rough=(0.4, 0.6), dirt=0.45, spots=0.2)
    a, b = (at[0], at[1] - d / 2, at[2]), (at[0], at[1] + d / 2, at[2])
    out = [rod(p["name"], a, b, r, m, 24)]
    for t in np.linspace(0.08, 0.92, 5):
        y = a[1] + (b[1] - a[1]) * t
        out += [rod("管束", (at[0], y - 0.012, at[2]), (at[0], y + 0.012, at[2]), r + 0.004, M("鏽鐵"), 20)]
        if at[2] > 2.6:
            out.append(rod("管束", (at[0], y, at[2]), (at[0], y, 3.0), 0.004, M("鏽鐵"), 10))
    return out


@part("SET12", "蹲式馬桶")
def squat(p, at, turn, k):
    return stamp("蹲式馬桶", things.squat, (at[0], at[1], 0.001), turn)


@part("SET12", "衛生紙垃圾桶")
def paper_bin(p, at, turn, k):
    return stamp("衛生紙垃圾桶", lambda: things.bin_("#5b8d99", 0.25, 0.27, "垃圾袋", 0.95, 3), at, turn)


@part("SET12", "拖把槽", "拖把槽裡面")
def mop_sink(p, at, turn, k):
    if p["name"] == "拖把槽裡面":
        return []
    (x, y, z), (w, d, h) = at, p["size"]
    m = kit.MATS["廁所牆磚"]
    t = 0.05
    out = [box("拖把槽", (x, y - d / 2 + t / 2, h / 2), (w, t, h), m, r=0.003), box("拖把槽", (x - w / 2 + t / 2, y + t / 2, h / 2), (t, d - t, h), m, r=0.003), box("拖把槽", (x + w / 2 - t / 2, y + t / 2, h / 2), (t, d - t, h), m, r=0.003), box("拖把槽", (x, y + d / 2 - t / 2, h / 2), (w - 2 * t, t, h), m, r=0.003), box("拖把槽底", (x, y, 0.13), (w - 2 * t, d - 2 * t, 0.02), surface("槽底", "#6b665a", rough=(0.15, 0.4), dirt=0.6), r=0)]
    out += stamp(("水龍頭", "槽"), lambda: things.tap("十字"), (x + 0.02, 6.385, 0.86), 0, tilt=(0, 0))
    out += [rod("水管", (x + 0.02, 6.38, 0.86), (x + 0.02, 6.38, 0.0), 0.011, M("舊鍍鉻"), 18)]
    return out


# ---------- 掃具和有人在用的痕跡 ----------
@part("SET12", "檯面上的菜瓜布")
def scrub(p, at, turn, k):
    return stamp("菜瓜布", things.sponge, (at[0], at[1], 0.83), turn)


@part("SET12", "洗手乳")
def handsoap(p, at, turn, k):
    return stamp("洗手乳", things.pump, (at[0], at[1], 0.83), 65)


@part("SET12", "門邊的垃圾桶")
def big_bin(p, at, turn, k):
    return stamp("門邊的垃圾桶", lambda: things.bin_("#4b5a57", 0.36, 0.58, "垃圾袋", 0.96, 8), at, turn)


@part("SET12", "掃具掛勾")
def hooks(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    out = [box("掃具掛勾", (x, y + d / 2 - 0.009, z), (w, 0.018, h), surface("掛勾木板", "#9c7a4d", "plywood", 0.6, keep=0.4, rough=(0.5, 0.7), dirt=0.35, turn=(0, math.pi / 2, 0)), r=0.003)]
    for i in range(4):
        u = x - w / 2 + w * (i + 0.5) / 4
        out.append(tube("掛勾", [(u, y - 0.01, z + 0.012), (u, y - 0.03, z + 0.008), (u, y - 0.05, z - 0.012), (u, y - 0.062, z + 0.0), (u, y - 0.064, z + 0.022)], 0.003, M("舊鍍鉻")))
    return out


@part("SET12", "排風扇")
def fan(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    g, dk = surface("排風扇灰", "#8f9189", rough=(0.4, 0.6), dirt=0.6, spots=0.3), M("橡膠黑")
    out = [box("排風扇", (x + s * (w / 2 - 0.02), y, z), (0.04, d, h), g, r=0.004) for s in (-1, 1)] + [box("排風扇", (x, y, z + s * (h / 2 - 0.02)), (w - 0.08, d, 0.04), g, r=0.004) for s in (-1, 1)]
    out.append(box("排風扇後面", (x, y + d / 2 - 0.004, z), (w - 0.06, 0.004, h - 0.06), dk, r=0))
    for r in np.linspace(0.04, w / 2 - 0.045, 6):
        out.append(tube("排風扇網", [(x + r * math.cos(a), y - d / 2, z + r * math.sin(a)) for a in np.linspace(0, TAU, 24, endpoint=False)], 0.0018, g, cyclic=True))
    for a in range(6):
        q = TAU * a / 6
        out.append(rod("排風扇網", (x, y - d / 2, z), (x + (w / 2 - 0.03) * math.cos(q), y - d / 2, z + (w / 2 - 0.03) * math.sin(q)), 0.002, g, 8))
    for a in range(4):
        q = math.degrees(TAU * a / 4 + 0.3)
        b = slab("扇葉", (0.085, 0, 0), (0.12, 0.09, 0.003), surface("扇葉", "#6b6d68", rough=(0.4, 0.6), dirt=0.7), 0.03, 0.001)
        b.matrix_world = kit.Matrix.Translation((x, y, z)) @ kit.Matrix.Rotation(math.radians(q), 4, "Y") @ kit.Matrix.Translation((0.085, 0, 0)) @ kit.Matrix.Rotation(math.radians(90 + 28), 4, "X")
        out.append(b)
    return out


@part("SET12", "廁所門上的紙（留白）")
def doorpaper(p, at, turn, k):
    """貼在隔間門外面的一張紙，字後製才貼（故障、請勿使用這種）。膠帶貼了又撕、撕了又貼"""
    def make():
        old = [traces.scrap(x, z, t, i + 3) for i, (x, z, t) in enumerate(((-0.13, 0.17, 12), (0.125, 0.19, -160), (-0.09, -0.19, 80)))]
        return fu.pinned(p["size"][1], p["size"][2], None, 5, "#d8d3c3", pins=False, tape=True) + old
    return stamp("門上的紙", make, at, 90, tilt=(0, 1.5))


@part("SET12", "腳踏墊")
def mat(p, at, turn, k):
    (w, d, h) = p["size"]
    m = surface("止滑墊橡膠", "#3d3f3e", rough=(0.42, 0.7), dirt=0.6, spots=0.7, grain=0.4, bump=0.0005, smudge=("SurfaceImperfections016", 0.4, 0.4))
    return [slab("腳踏墊", (at[0], at[1], 0.007), (w, d, 0.012), m, 0.03, 0.004, turn=turn), slab("腳踏墊邊", (at[0], at[1], 0.004), (w + 0.05, d + 0.05, 0.007), M("橡膠黑"), 0.04, 0.003, turn=turn)]


# ==================== 高中教室和走廊 ====================
WALLS11 = lambda: rooms.paint("教室牆", "#cbc7b8", low="#93aa9d", split=1.2, dirt=0.28, scuff=0.5, drip=0.12, line="#66857a")
HALLWALL = lambda: rooms.paint("走廊牆", "#c9c4b2", low="#7e9791", split=1.25, dirt=0.3, scuff=0.45, drip=0.35, line="#5d756f")
ROOF11 = lambda: rooms.paint("教室天花板", "#c9c6bb", dirt=0.4, scuff=0, stain="#8f7a50", drip=0.0)
PILLAR = lambda: rooms.paint("走廊柱子漆", "#c4bfb0", low="#8d9f98", split=1.25, dirt=0.3, scuff=0.5, drip=0.3, line="#66807a")


def tall(name, at, size, mat, r):
    """頂到天花板的樑和柱子：往上多伸 2 公分。頂面跟天花板貼齊的話，磨圓的邊會漏進一條太陽光"""
    return box(name, (at[0], at[1], at[2] + 0.01), (size[0], size[1], size[2] + 0.02), mat, r=r)


def classroom_shell(S):
    wall, hall_, roof = WALLS11(), HALLWALL(), ROOF11()
    out_wall = rooms.paint("外牆", "#b7a88f", dirt=0.35, scuff=0, drip=0.6)
    low = rooms.tiles("矮牆磚", "#a8977f", 0.2, 0.06, gap=0.006, grout="#8b857a", vary=0.16, rough=(0.35, 0.6), shift=0.5, dirt=0.5, damp=0.3)
    alu = surface("教室鋁窗", "#9c9f9b", rough=(0.35, 0.52), metal=0.85, dirt=0.35, spots=0.3)
    gl = rooms.glass("教室玻璃", 0.055)
    wood = surface("教室門框", "#6d6455", "Plastic004", 0.5, detail=0.4, rough=(0.3, 0.48), dirt=0.25, low=0.4)
    stone = surface("窗台石", "#a39c8c", "Granite001A", 0.6, keep=0.2, detail=0.7, rough=(0.25, 0.45), dirt=0.35)
    lock = M("舊鍍鉻")

    def walls(w):
        n = w["name"]
        return {"靠外面的窗牆": (wall, out_wall, stone), "靠走廊的牆": (hall_, wall, stone), "黑板後面的牆": (wall, wall, wall), "教室後面的牆": (wall, wall, wall), "隔壁班的牆": (hall_, wall, stone), "另一邊隔壁班的牆": (hall_, wall, stone), "欄杆矮牆": (low, low, low)}.get(n, (hall_, hall_, hall_))

    def hole(w, h):
        n = h.get("name") or ""
        if "門框" in n:
            return dict(frame=dict(mat=wood, wide=0.055, deep=0.15))
        if n == "樓梯口":
            return {}
        if w["name"] == "靠外面的窗牆":
            a = h["span"][0] < 1
            return dict(window=dict(frame=alu, gl=gl, slid={1: 0.82} if a else {2: 0.7}, latch=lock, screen=0 if a else 3, side=1), portal=(-0.12, (1, 0, 0)))
        if w["name"] == "靠走廊的牆":
            return dict(window=dict(frame=alu, gl=gl, slid={0: 0.86} if h["span"][0] > 3 else {1: -0.6}, latch=lock, side=-1))
        return dict(window=dict(frame=alu, gl=gl, latch=lock, side=-1), deep=-0.09)
    next_ = papered("隔壁班貼紙的窗", {"L1": 0.85, "L2": 0.1, "L3": 0.012})
    out = rooms.shell(S, dict(
        floor={"class": rooms.terrazzo("教室磨石子", base="#8f8a7c", strip=1.05, rough=(0.14, 0.4), wear=0.5), "hall": rooms.terrazzo("走廊磨石子", base="#8d8576", wear=0.45, rough=(0.2, 0.45)), "next": M("橡膠灰"), "prev": M("橡膠灰")},
        ceil={"class": roof, "hall": rooms.paint("走廊天花板", "#cfccc0", dirt=0.3, scuff=0)},
        wall=walls, hole=hole, doors={n: classdoor for n in ("後門", "前門", "隔壁後門", "隔壁前門")},
        fill={"隔壁班的玻璃": next_}))
    skirt = surface("踢腳線", "#6b6a5f", rough=(0.35, 0.55), dirt=0.4, low=0.4)                      # 牆腳磨石子收邊
    for x, y0, y1, n in ((-3.144, 0, 7.2, 1), (3.144, 1.52, 5.55, -1), (3.144, 0, 0.5, -1), (3.144, 6.57, 7.2, -1), (3.276, 1.52, 5.55, 1)):
        out.append(box("踢腳線", (x, (y0 + y1) / 2, 0.05), (0.012, y1 - y0, 0.1), skirt, r=0.003))
    out.append(box("踢腳線", (0, 0.006, 0.05), (6.3, 0.012, 0.1), skirt, r=0.003))
    # 走廊盡頭的樓梯：看得到往上的階梯和轉角的窗光
    st = rooms.terrazzo("樓梯磨石子", base="#8a8375", wear=0.5, rough=(0.25, 0.5))
    out += [box("樓梯", (4.05, 14.9 + 0.29 * i, 0.08 + 0.165 * i), (0.9, 0.3, 0.17), st, r=0.004) for i in range(9)]
    out += [box("樓梯間地板", (4.5, 16.2, -0.02), (2.6, 3.5, 0.04), st, r=0), box("樓梯間牆", (4.5, 17.95, 1.6), (2.7, 0.1, 3.4), hall_, r=0), box("樓梯間牆", (3.12, 16.2, 1.6), (0.1, 3.5, 3.4), hall_, r=0), box("樓梯間牆", (5.88, 16.2, 1.6), (0.1, 3.5, 3.4), hall_, r=0), box("樓梯間天花板", (4.5, 16.2, 3.32), (2.8, 3.6, 0.04), roof, r=0)]
    out.append(new("樓梯間的窗", [(4.7, 17.89, 1.5), (5.5, 17.89, 1.5), (5.5, 17.89, 2.6), (4.7, 17.89, 2.6)], [(0, 1, 2, 3)], rooms.frosted("樓梯間的窗", {"L1": 11.0, "L2": 1.8, "L3": 0.02}, {"L1": (1, 1, 1), "L2": (1.2, 0.95, 0.75), "L3": (0.8, 0.95, 1.3)}, low=1.5)))
    out.append(rod("樓梯扶手", (4.52, 14.8, 0.95), (4.52, 17.3, 2.35), 0.022, M("不鏽鋼"), 18))
    out += [rod("樓梯扶手", (4.52, 14.9 + 0.58 * i, 0.16 + 0.33 * i), (4.52, 14.9 + 0.58 * i, 1.0 + 0.325 * i), 0.011, M("不鏽鋼"), 12) for i in range(5)]
    return out


def papered(name, power):
    """隔壁班的窗戶貼滿紙擋太陽，教室的燈從後面透出來：一張一張深淺不一樣，疊到的地方比較暗，有幾格沒貼到"""
    def dim(N, v):
        s = rooms.sep3(N, N.add("ShaderNodeNewGeometry").outputs["Position"])
        a, b = N.math("DIVIDE", s[1], 0.39), N.math("DIVIDE", N.math("SUBTRACT", s[2], 0.94), 0.54)
        ia, ib = N.math("FLOOR", a), N.math("FLOOR", b)
        r = N.add("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
        N.link(rooms.Flat.xyz(N, ia, ib), r.inputs[0])
        fa, fb = N.math("SUBTRACT", a, ia), N.math("SUBTRACT", b, ib)
        edge = N.math("MAXIMUM", N.math("LESS_THAN", fa, 0.05), N.math("LESS_THAN", fb, 0.035))
        q = N.math("ADD", 0.5, N.math("MULTIPLY", r.outputs["Value"], 0.3))
        q = N.math("MULTIPLY", q, N.math("SUBTRACT", 1.0, N.math("MULTIPLY", edge, 0.34)))
        return N.math("ADD", q, N.math("MULTIPLY", N.math("GREATER_THAN", r.outputs["Value"], 0.86), 0.45))
    return lit(name, (0.93, 0.9, 0.78), power, dim)


def classdoor(w, h, leaf):
    """教室的木門：上面一塊玻璃、喇叭鎖、下面被踢髒的一截"""
    m = surface("教室門漆", "#5d7d73", "Plastic004", 0.6, detail=0.5, rough=(0.26, 0.45), bump=0.0002, dirt=0.2, low=0.75, smudge=("Fingerprints006", 0.8, 0.4), scratch=("Scratches002", 0.8, 0.4), extra=fu.scratch_ink(0.12, 1.1))
    st = M("舊鍍鉻")
    a, b, z0, z1 = w * 0.24, w * 0.76, h - 0.62, h - 0.2
    out = [box("教室門", (a / 2, 0, h / 2), (a, 0.036, h), m, r=0.002), box("教室門", ((b + w) / 2, 0, h / 2), (w - b, 0.036, h), m, r=0.002), box("教室門", ((a + b) / 2, 0, z0 / 2), (b - a, 0.036, z0), m, r=0.0), box("教室門", ((a + b) / 2, 0, (z1 + h) / 2), (b - a, 0.036, h - z1), m, r=0.0)]
    e = 0.02
    for s in (-1, 1):
        y = s * 0.02
        out += [box("門玻璃框", ((a + b) / 2, y, z), (b - a + 0.03, 0.01, e), m, r=0.002) for z in (z0, z1)] + [box("門玻璃框", (x, y, (z0 + z1) / 2), (e, 0.01, z1 - z0 - e), m, r=0.002) for x in (a, b)]
        out += [lathe("喇叭鎖", [(0.03, 0), (0.031, 0.004), (0.012, 0.008), (0.011, 0.03), (0.022, 0.036), (0.0265, 0.05), (0.024, 0.062), (0.012, 0.067), (0, 0.068)], (w - 0.065, s * 0.018, 1.0), st, 32, tilt=(90 * -s, 0))]
        out.append(box("踢腳板", (w / 2, s * 0.0185, 0.12), (w - 0.05, 0.0016, 0.2), M("不鏽鋼"), r=0.0004))
    out.append(new("門玻璃", [(a, 0, z0), (b, 0, z0), (b, 0, z1), (a, 0, z1)], [(0, 1, 2, 3)], rooms.glass("教室玻璃", 0.055)))
    out += [rod("鉸鏈", (0.0, 0.02, z - 0.05), (0.0, 0.02, z + 0.05), 0.007, st, 14) for z in (0.25, h / 2, h - 0.25)]
    out.append(box("門閂", (w - 0.09, 0.024, 1.32), (0.12, 0.012, 0.03), st, r=0.002))
    return [group("教室門", out)]


DO["SET11"]["不用做"] = ("對面大樓", "對面大樓的走廊", "對面大樓的柱子", "對面還亮著燈的教室", "窗外的樹", "走廊盡頭的牆的樓梯")


@part("SET11", "外面")
def class_out(S):
    """窗外的樹、對面大樓、操場、遠處的房子"""
    wall, band = rooms.paint("對面外牆", "#8f8573", dirt=0.45, scuff=0, drip=0.7), rooms.paint("對面矮牆漆", "#857868", dirt=0.45, scuff=0, drip=0.7)
    out = building("y", 19.7, 1, -26, 33, (-7.0, -3.5, 0.0, 3.5), wall, band, seed=4)
    ground = surface("中庭地", "#77736a", "Asphalt031", 3.0, detail=0.6, rough=(0.8, 0.95), dirt=0.4)
    grass = surface("草地", "#5f6b3f", rough=(0.9, 1.0), dirt=0.5, grain=3.0)
    out.append(new("中庭", [(5.9, -50, -7.45), (30, -50, -7.45), (30, 60, -7.45), (5.9, 60, -7.45)], [(0, 1, 2, 3)], ground))
    out.append(new("草地", [(-90, -70, -7.5), (-3.3, -70, -7.5), (-3.3, 80, -7.5), (-90, 80, -7.5)], [(0, 1, 2, 3)], grass))
    for i, (x, y, z, w, h) in enumerate(((-8.6, 1.0, 0.6, 4.4, 4.4), (-9.4, 4.7, 0.1, 4.8, 4.6), (-8.8, 8.4, 0.9, 4.2, 4.2), (-10.5, -4.5, -0.4, 5.0, 4.8), (-13.5, 12.5, 0.0, 5.0, 5.0))):
        out += rooms.tree((x, y, z), (w, w, h), seed=30 + i)
    for i, (x, y, z, w) in enumerate(((11.8, 1.5, -3.6, 4.2), (13.2, 9.5, -2.8, 4.8), (12.2, 17.0, -3.4, 4.4), (12.8, -7.0, -3.0, 4.4))):
        out += rooms.tree((x, y, z), (w, w, 4.0), seed=50 + i, n=3000)
    g = random.Random(6)                                        # 更遠的房子，只看得到樹縫裡一點點
    win = lit("遠處的窗", kelvin(3600), {"L3": 2.2, "L2": 0.7})
    for i in range(15):
        w, d, h = g.uniform(7, 15), g.uniform(8, 12), g.uniform(8, 24)
        x, y = g.uniform(-75, -42), -52 + i * 8.5
        c = g.choice(("#a7a097", "#b5a894", "#8f9290", "#b0a7a0", "#9a8f83"))
        out.append(box("遠處的房子", (x, y, -7.5 + h / 2), (d, w, h), surface("遠處外牆" + c, c, g.choice(("Facade018A", "Facade022A", "Facade018B")), 14, keep=0.35, detail=0.9, rough=(0.6, 0.85), dirt=0.3), r=0))
        out += [box("遠處的窗", (x + d / 2 + 0.03 + 0.012 * q, y + g.uniform(-w / 2 + 1, w / 2 - 1), -7.5 + g.uniform(2, h - 2)), (0.02, 1.3, 1.1), win, r=0) for q in range(4)]
    return out


# ---------- 黑板這面牆 ----------
def chalky(N, vec, c):
    """板擦擦過的粉痕：一道一道、中間比較白，角落擦不乾淨"""
    p = N.add("ShaderNodeNewGeometry").outputs["Position"]
    s = rooms.sep3(N, p)
    a = N.ramp(N.pic(p, kit.image("Smear002", "Roughness"), 1.5, 0.2, (0.0, 0.2, 0.0)), 0.3, 0.8)
    m = N.add("ShaderNodeMapping")
    m.inputs["Scale"].default_value, m.inputs["Rotation"].default_value = (0.9, 1, 6.5), (0, 0.18, 0)
    N.link(p, m.inputs["Vector"])
    w = N.ramp(N.noise(m.outputs[0], 1.6, 6, 0.68, 0.4), 0.36, 0.72)
    cloud = N.ramp(N.noise(p, 1.1, 3), 0.35, 0.7)
    k = N.math("MULTIPLY", N.math("ADD", N.math("MULTIPLY", w, 0.2), N.math("MULTIPLY", a, 0.12)), N.math("ADD", 0.35, N.math("MULTIPLY", cloud, 0.9)))
    c = N.mix(k, c, (0.62, 0.66, 0.6))
    line = N.math("LESS_THAN", N.math("ABSOLUTE", N.math("SUBTRACT", N.math("ADD", s[0], N.math("MULTIPLY", s[2], 0.004)), 1.33)), 0.0028)      # 右邊隔出值日生那一欄的直線
    line = N.math("MULTIPLY", line, N.ramp(N.noise(p, 60, 2), 0.35, 0.55))
    c = N.mix(N.math("MULTIPLY", line, 0.7), c, (0.8, 0.82, 0.76))
    low = N.ramp(s[2], 1.02, 1.16, 0.4, 0.0)                         # 靠粉筆槽那邊積粉
    return N.mix(N.math("MULTIPLY", low, N.ramp(N.noise(p, 7, 4, 0.7), 0.3, 0.7)), c, (0.6, 0.63, 0.57))


@part("SET11", "黑板")
def blackboard(p, at, turn, k):
    m = surface("黑板", "#1f3a30", rough=(0.62, 0.8), extra=chalky, bump=0.0, spec=0.3)
    (w, d, h) = p["size"]
    g = random.Random(5)
    out = [box("黑板", (at[0], 7.18, at[2]), (w, 0.036, h), m, r=0), box("黑板框", (at[0] - w / 2 - 0.018, 7.165, at[2]), (0.036, 0.065, h + 0.07), M("鋁"), r=0.004), box("黑板框", (at[0] + w / 2 + 0.018, 7.165, at[2]), (0.036, 0.065, h + 0.07), M("鋁"), r=0.004), box("黑板接縫", (at[0], 7.1615, at[2]), (0.0025, 0.001, h), surface("黑板縫", "#101a16", rough=(0.7, 0.8)), r=0)]
    for i, (x, z, c) in enumerate(((1.62, 2.12, "#a5443c"), (1.52, 2.03, "#3f6f9a"), (1.7, 1.98, "#c2a03f"), (-2.2, 2.1, "#c9c6bc"), (0.9, 1.2, "#3f7f5c"))):
        out.append(put(lathe("磁鐵", [(0, 0.007), (0.012, 0.007), (0.0145, 0.004), (0.015, 0), (0, 0)], (0, 0, 0), surface("磁鐵" + c, c, rough=(0.25, 0.4), dirt=0.2), 24), (x, 7.1615, z), 0, (90, 0)))
    o = fu.pinned(0.21, 0.297, "表格", 9, "#d3cfc0", pins=False)[0]
    out.append(put(o, (1.6, 7.1605, 1.9), 0, (0, 2.5)))
    return out


@part("SET11", "黑板鋁框上緣")
def boardtop(p, at, turn, k):
    return [box("黑板框", at, (p["size"][0], 0.066, 0.036), M("鋁"), r=0.004)]


@part("SET11", "黑板粉筆槽")
def tray(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    al, dust = M("鋁"), surface("粉筆灰", "#c4c4b8", rough=(0.95, 1.0), spec=0.1, alpha=lambda N, v: N.ramp(N.noise(v, 14, 5, 0.75), 0.42, 0.68), dirt=0.2)
    out = [box("粉筆槽", (x, y, z - 0.012), (w, d, 0.004), al, r=0.001), box("粉筆槽", (x, y - d / 2 + 0.003, z + 0.002), (w, 0.005, 0.03), al, r=0.002), box("粉筆槽", (x, y + d / 2 - 0.004, z + 0.006), (w, 0.008, 0.04), al, r=0.002)]
    out.append(new("粉筆灰", [(x - w / 2, y - d / 2 + 0.006, z - 0.0094), (x + w / 2, y - d / 2 + 0.006, z - 0.0094), (x + w / 2, y + d / 2 - 0.009, z - 0.0094), (x - w / 2, y + d / 2 - 0.009, z - 0.0094)], [(0, 1, 2, 3)], dust))
    g = random.Random(8)
    for i in range(15):                                         # 用到剩一截的粉筆
        c = g.choice(("#d8d5cc", "#d8d5cc", "#d8d5cc", "#cfb653", "#c98a92", "#7fa3b8"))
        L = g.uniform(0.012, 0.062)
        q = rod("粉筆", (-L / 2, 0, 0), (L / 2, 0, 0), 0.0048, surface("粉筆" + c, c, rough=(0.9, 1.0), spec=0.1), 14)
        out.append(q)
        u = x + g.choice((-1.55, -1.1, 0.1, 0.3, 1.2)) + g.uniform(-0.22, 0.22)
        q.matrix_world = kit.Matrix.Translation((u, y + g.uniform(-0.035, 0.03), z - 0.0045)) @ kit.Matrix.Rotation(g.uniform(-0.8, 0.8), 4, "Z") @ q.matrix_world
    return out


@part("SET11", "板擦")
def eraser(p, at, turn, k):
    def f():
        return [group("板擦", [box("板擦", (0, 0, 0.034), (0.15, 0.058, 0.02), surface("板擦木", "#9a7a50", "ash_veneer", 0.4, keep=0.3, rough=(0.5, 0.7), dirt=0.4), r=0.006), box("板擦絨布", (0, 0, 0.0125), (0.148, 0.056, 0.024), surface("板擦絨布", "#8f9a92", "Fabric048", 0.1, rough=(0.95, 1.0), bump=0.002, dirt=0.5), r=0.004)])]
    return stamp("板擦", f, (at[0], at[1], 0.991), turn)


@part("SET11", "粉筆盒")
def chalkbox(p, at, turn, k):
    m = surface("粉筆盒", "#b9ab86", "Paper001", 0.2, detail=0.6, rough=(0.7, 0.9), dirt=0.3)
    out = [box("粉筆盒", (0, 0, 0.0015), (0.12, 0.07, 0.003), m, r=0.0005)] + [box("粉筆盒", (s * 0.0595, 0, 0.028), (0.0015, 0.07, 0.056), m, r=0.0003) for s in (-1, 1)] + [box("粉筆盒", (0, s * 0.0345, 0.028), (0.12, 0.0015, 0.056), m, r=0.0003) for s in (-1, 1)]
    g = random.Random(3)
    for i in range(9):
        for j in range(4):
            c = g.choice(("#d8d5cc", "#d8d5cc", "#d8d5cc", "#cfb653", "#c98a92"))
            if g.random() < 0.8:
                out.append(rod("粉筆", (-0.05 + 0.0125 * i, -0.022 + 0.0145 * j, 0.004), (-0.05 + 0.0125 * i + g.uniform(-0.002, 0.002), -0.022 + 0.0145 * j, g.uniform(0.04, 0.062)), 0.0048, surface("粉筆" + c, c, rough=(0.9, 1.0), spec=0.1), 12))
    return [put(group("粉筆盒", out), (at[0], at[1], 0.991), turn)]


@part("SET11", "捲起來的投影布幕")
def screen(p, at, turn, k):
    (x, y, z), (w, _, _) = at, p["size"]
    wh, dk = M("白烤漆"), M("黑塑膠")
    out = [box("投影布幕", (x, y, z), (w, 0.1, 0.1), wh, r=0.026, seg=5)]
    out += [box("投影布幕邊", (x + s * (w / 2 + 0.012), y, z), (0.026, 0.108, 0.112), dk, r=0.012, seg=3) for s in (-1, 1)]
    out += [box("布幕下桿", (x, y - 0.012, z - 0.058), (w - 0.08, 0.028, 0.02), dk, r=0.006), box("布幕標籤（留白）", (x + w * 0.38, y - 0.0506, z), (0.12, 0.001, 0.03), surface("布幕標籤", "#8c9296", rough=(0.4, 0.55)), r=0)]
    out += [tube("布幕拉繩", [(x + 0.02, y - 0.014, z - 0.066), (x + 0.022, y - 0.016, z - 0.17), (x + 0.018, y - 0.014, z - 0.26)], 0.0018, M("白線")), lathe("布幕拉環", [(0.011, 0), (0.0135, 0.003), (0.011, 0.006)], (x + 0.018, y - 0.014, z - 0.275), dk, 20, tilt=(90, 0))]
    out += [box("布幕吊架", (x + s * w * 0.42, y + 0.06, z + 0.02), (0.03, 0.05, 0.05), M("鐵灰"), r=0.002) for s in (-1, 1)]
    return out


@part("SET11", "廣播喇叭")
def pa(p, at, turn, k):
    return stamp("廣播喇叭", fu.speaker, at, 0)


@part("SET11", "時鐘（留白，指針後製加）")
def clock(p, at, turn, k):
    return stamp("時鐘", fu.clock, (at[0], at[1] + 0.018, at[2]), 0)


def CORK():
    """軟木塞板：深淺碎粒，釘過很多次"""
    def ink(N, vec, c):
        v = N.add("ShaderNodeTexVoronoi", feature="F1", i_Scale=210.0)
        N.link(vec, v.inputs["Vector"])
        s = N.add("ShaderNodeSeparateColor")
        N.link(v.outputs["Color"], s.inputs[0])
        k = N.math("ADD", 0.7, N.math("MULTIPLY", s.outputs[0], 0.5))
        c = N.mix(1.0, c, rooms.Flat.xyz(N, k, k, k), "MULTIPLY")
        return N.mix(N.math("MULTIPLY", N.math("GREATER_THAN", s.outputs[1], 0.93), 0.6), c, kit.lin("#4a3420"))
    return surface("軟木塞", "#a27c50", rough=(0.8, 0.95), dirt=0.3, bump=0.0006, grain=0.5, extra=ink, spec=0.2)


def corkboard(at, size, face, color, name, cork=False):
    """公佈欄：鋁框、用過的圖釘。面是壁報紙打底，或是軟木塞（cork）"""
    (x, y, z), (w, d, h) = at, size
    n = -1 if face == "-y" else 1
    al = M("鋁")
    out = [box(name, (x, y, z), (w, d * 0.7, h), CORK() if cork else M("紙箱"), r=0.001)]
    if not cork:                                                 # 底下先貼一層壁報紙：一張一張接起來，褪色的程度不一樣，接縫看得到
        q, t = max(1, round(w / 0.78)), random.Random(int(w * 37))
        for i in range(q):
            ww, k = w / q, t.uniform(-0.09, 0.09)
            c = "#%02x%02x%02x" % tuple(max(0, min(255, int(int(color[j:j + 2], 16) * (1 + k)))) for j in (1, 3, 5))
            out.append(box("壁報紙", (x - w / 2 + ww * (i + 0.5), y + n * (d * 0.35 + 0.0004 + 0.0004 * (i % 2)), z + t.uniform(-0.002, 0.002)), (ww + 0.012, 0.0006, h - 0.004), surface("壁報紙 " + c, c, "Paper001", 0.4, detail=0.45, rough=(0.68, 0.86), dirt=0.3, spots=0.3), r=0, tilt=(0, t.uniform(-0.15, 0.15))))
    out += [box("公佈欄框", (x, y + n * d * 0.1, z + s * (h / 2 + 0.008)), (w + 0.045, d, 0.022), al, r=0.004) for s in (-1, 1)] + [box("公佈欄框", (x + s * (w / 2 + 0.008), y + n * d * 0.1, z), (0.022, d * 0.98, h - 0.004), al, r=0.004) for s in (-1, 1)]
    g = random.Random(int(w * 100))
    f = y + n * d * 0.35
    for i in range(int(6 + w * 5)):
        c = g.choice(("#a5443c", "#3f6f9a", "#c2a03f", "#4f7f5c", "#c9c6bc"))
        q = lathe("圖釘", [(0, 0), (0.0045, 0), (0.005, 0.002), (0.0032, 0.004), (0.0036, 0.008), (0, 0.0085)], (0, 0, 0), surface("圖釘" + c, c, rough=(0.25, 0.4)), 12)
        out.append(put(q, (x + g.uniform(-w / 2, w / 2) * 0.94, f, z + g.uniform(-h / 2, h / 2) * 0.93), 0, (-90 * n, 0)))
    return out


@part("SET11", "黑板旁邊的公佈欄（留白）")
def sideboard(p, at, turn, k):
    return corkboard((at[0], 7.182, at[2]), p["size"], "-y", "#4d6a5c", "公佈欄")


@part("SET11", "貼在公佈欄的紙（留白）")
def sidepaper(p, at, turn, k):
    (w, _, h) = p["size"]
    s = int(abs(at[2]) * 100)
    o = fu.pinned(w, h, ("表格", "課本", None)[s % 3], s, ("#d5d1c4", "#c9d0c8", "#d6cdb4")[s % 3])[0]
    return [put(o, (at[0], 7.171, at[2]), 0, (0, (s % 5) - 2))]


@part("SET11", "後面的佈告欄（留白）")
def backboard(p, at, turn, k):
    out = corkboard(at, p["size"], "+y", "#7a5f4d", "佈告欄")
    g = random.Random(11)                                       # 小考成績單、傳單、剪紙花邊：都沒有字
    for i in range(9):
        x, z = g.uniform(-2.2, 1.5), g.choice((1.32, 1.42, 2.18, 2.1))
        w, h = g.uniform(0.1, 0.2), g.uniform(0.1, 0.16)
        c = g.choice(("#cdb75c", "#c98f8f", "#9db58a", "#8fb0c4", "#d3cfc0"))
        out.append(put(fu.pinned(w, h, None if i % 2 else "橫線", 40 + i, c)[0], (x, at[1] + 0.0195, z), 180, (0, g.uniform(-9, 9))))
    for i in range(34):                                         # 上緣一排波浪花邊
        x = at[0] - 1.95 + i * 0.118
        out.append(put(lathe("花邊", [(0, 0), (0.062, 0), (0.062, 0.0006), (0, 0.0006)], (0, 0, 0), surface("花邊", "#b9785a", rough=(0.7, 0.9), dirt=0.1), 22), (x, at[1] + 0.0182 + 0.0003 * (i % 2), at[2] + 0.585), 0, (-90, 0)))
    return out


@part("SET11", "佈告欄上的紙（留白）")
def backpaper(p, at, turn, k):
    (w, _, h) = p["size"]
    s = int(abs(at[0]) * 100) + 3
    o = fu.pinned(w, h, ("表格", None, "課本", "考卷")[s % 4], s, ("#d5d1c4", "#d9cfae", "#c4d0c9", "#d8c6bf")[s % 4])[0]
    return [put(o, (at[0], 0.046, at[2]), 180, (0, (s % 5) * 0.8 - 1.6))]


# ---------- 講台 ----------
@part("SET11", "講台")
def stage(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    top = surface("講台木板", "#8a6e4c", "laminate_floor_02", 1.6, keep=0.25, detail=1.0, rough=(0.3, 0.55), bump=0.0006, dirt=0.45, scratch=("SurfaceImperfections005", 0.8, 0.6), low=0.0)
    side = surface("講台側板", "#6f583e", "ash_veneer", 1.0, keep=0.25, rough=(0.4, 0.6), dirt=0.4, low=0.3)
    st = M("鋁")
    return [box("講台", (x, y, h - 0.012), (w, d, 0.024), top, r=0.003), box("講台側板", (x, y, (h - 0.024) / 2), (w - 0.02, d - 0.02, h - 0.024), side, r=0.002), box("講台收邊", (x, y - d / 2, h - 0.004), (w, 0.03, 0.009), st, r=0.003)]


@part("SET11", "講桌")
def lectern(p, at, turn, k):
    def f():
        wd = surface("講桌木", "#8a6844", "oak_veneer_01", 0.9, keep=0.3, detail=1.0, rough=(0.26, 0.45), dirt=0.25, low=0.3, scratch=("SurfaceImperfections005", 0.6, 0.45), smudge=("Fingerprints006", 0.6, 0.3))
        top = surface("講桌面", "#9c7c55", "oak_veneer_01", 0.8, keep=0.3, rough=(0.22, 0.4), dirt=0.3, scratch=("SurfaceImperfections005", 0.5, 0.5), smudge=("Fingerprints003", 0.4, 0.4))
        out = [box("講桌", (0, 0, 0.885), (1.2, 0.6, 0.03), top, r=0.005), box("講桌", (0, 0.262, 0.44), (1.08, 0.018, 0.86), wd, r=0.002), box("講桌", (0, 0, 0.3), (1.06, 0.48, 0.02), wd, r=0.002), box("講桌", (0, 0.02, 0.655), (1.06, 0.46, 0.018), wd, r=0.002)]
        out += [box("講桌", (s * 0.55, 0.0, 0.435), (0.026, 0.55, 0.87), wd, r=0.003) for s in (-1, 1)]
        out += [box("講桌腳", (s * 0.55, u * 0.22, 0.006), (0.04, 0.06, 0.012), M("橡膠黑"), r=0.003) for s in (-1, 1) for u in (-1, 1)]
        return [group("講桌", out)]
    out = stamp("講桌", f, at, turn)
    q = lambda x, y, z: common.spot(at, turn, x, y, z)
    out += stamp("講桌裡的書", lambda: desk.books(5, 21), q(-0.33, 0.0, 0.665), turn + 5) + stamp("講桌裡的作業本", lambda: desk.notebooks(16, 5), q(0.3, 0.02, 0.665), turn - 8)
    out += stamp("講桌裡的收納籃", lambda: fu.basket(0.36, 0.26, 0.16, "#a89f8c", 3), q(0.25, 0.02, 0.31), turn) + stamp("粉筆盒備用", lambda: [box("粉筆盒", (0, 0, 0.03), (0.13, 0.09, 0.06), surface("粉筆盒", "#b9ab86"), r=0.001)], q(-0.3, -0.04, 0.31), turn + 12)
    return out


@part("SET11", "講桌上的點名簿")
def rollbook(p, at, turn, k):
    o = [group("點名簿", desk.book(0.23, 0.32, 0.022, "#3f5a4c", 2, True))]
    return [put(o[0], (at[0], at[1], 1.0505), turn)] + stamp(("筆", "#8a2a2a"), lambda: [group("筆", desk.pen("#8a2a2a"))], (at[0] + 0.02, at[1] - 0.03, 1.0727), turn + 62)


@part("SET11", "講桌上的考卷一疊")
def testpile(p, at, turn, k):
    return stamp("講桌上的考卷", lambda: desk.pile(46, (0.257, 0.364), [desk.paper("考卷", "#d7d2c4", 3), desk.paper("考卷", "#d7d2c4", 4)], 4, 1.2), (at[0], at[1], 1.0505), turn)


# ---------- 桌椅和窗邊 ----------
@part("SET11", "學生桌")
def desks(p, at, turn, k):
    out = stamp("學生桌", fu.schooldesk, at, turn)
    if k % 7 != 4:                                              # 有幾張抽屜是空的
        out += stamp(("抽屜", k % 6), lambda: fu.stuffed(k % 6 + 1), at, turn)
    return out


@part("SET11", "學生椅")
def chairs(p, at, turn, k):
    return stamp("學生椅", fu.schoolchair, at, turn)


@part("SET11", "窗台")
def sill(p, at, turn, k):
    (w, d, h) = p["size"]
    return [box("窗台", at, (w, d, h), surface("窗台石", "#a39c8c", "Granite001A", 0.6, keep=0.2, detail=0.7, rough=(0.25, 0.45), dirt=0.35), r=0.004)]


@part("SET11", "窗簾軌道")
def track(p, at, turn, k):
    (w, d, h) = p["size"]
    out = [box("窗簾軌道", at, (0.028, d, 0.022), M("鋁"), r=0.003)] + [box("軌道架", (at[0] - 0.03, at[1] + s * d * 0.42, at[2] + 0.004), (0.05, 0.02, 0.016), M("鐵灰"), r=0.002) for s in (-1, 1)]
    return out


@part("SET11", "置物櫃上的紙箱")
def boxtop(p, at, turn, k):
    return place("cardboard_box_01", (at[0], at[1], 0.9), turn + 90, 0.72, blank=True)


@part("SET11", "置物櫃上的球")
def ball(p, at, turn, k):
    return place("football", (at[0], at[1], 0.9), 40, 1.0, part="_inflated")


# ---------- 天花板 ----------
@part("SET11", "日光燈")
def tubes(p, at, turn, k):
    out = rooms.tube_lamp(at, turn, p.get("on", []), k=5200, power=30.0, dead=1 if k == 7 else None, warm=4300 if k == 3 else None)
    wh = surface("燈座白鐵", "#c9c7bf")
    out += [rod("吊桿", (at[0], at[1] + s * 0.42, at[2] + 0.02), (at[0], at[1] + s * 0.42, 3.3), 0.0055, wh, 12) for s in (-1, 1)]
    return out


@part("SET11", "黑板燈")
def boardlamp(p, at, turn, k):
    out = rooms.tube_lamp(at, turn, p.get("on", []), k=5000, power=26.0, twin=False, name="黑板燈")
    return out + [rod("吊桿", (at[0] + s * 0.42, at[1], at[2] + 0.02), (at[0] + s * 0.42, at[1], 3.3), 0.0055, surface("燈座白鐵", "#c9c7bf"), 12) for s in (-1, 1)]


@part("SET11", "走廊的燈")
def halllamp(p, at, turn, k):
    return rooms.tube_lamp(at, turn, p.get("on", []), k=4800, power=24.0, twin=False, name="走廊的燈", warm=None)


@part("SET11", "投影機")
def beamer(p, at, turn, k):
    return stamp("投影機", fu.projector, at, 0)


@part("SET11", "投影機吊桿")
def beamerpole(p, at, turn, k):
    return [rod("投影機吊桿", (at[0], at[1], 2.97), (at[0], at[1], 3.3), 0.02, M("白烤漆"), 20), box("投影機吊桿", (at[0], at[1], 3.294), (0.14, 0.14, 0.012), M("白烤漆"), r=0.003)]


@part("SET11", "教室的樑", "走廊的樑", "走廊外緣的樑")
def beam(p, at, turn, k):
    return [tall(p["name"], at, p["size"], ROOF11() if p["name"] == "教室的樑" else rooms.paint("走廊天花板", "#cfccc0", dirt=0.3, scuff=0), 0.006)]


@part("SET11", "窗邊的柱子", "走廊邊的柱子")
def pillar(p, at, turn, k):
    return [tall(p["name"], at, p["size"], WALLS11(), 0.01)]


@part("SET11", "走廊的柱子")
def hallpillar(p, at, turn, k):
    return [tall(p["name"], at, p["size"], PILLAR(), 0.012)]


# ---------- 走廊 ----------
@part("SET11", "欄杆上的橫桿")
def rail(p, at, turn, k):
    (w, d, h) = p["size"]
    cap = surface("矮牆頂", "#a39d90", rough=(0.5, 0.75), dirt=0.45)
    y0 = at[1] - d / 2
    return [box("矮牆頂", (at[0], at[1], 1.112), (0.2, d, 0.03), cap, r=0.006), rod("欄杆", (at[0], y0, at[2]), (at[0], y0 + d, at[2]), 0.0245, M("不鏽鋼"), 28)] + [rod("欄杆", (at[0], y, 1.12), (at[0], y, 1.19), 0.014, M("不鏽鋼"), 16) for y in np.arange(y0 + 0.6, y0 + d, 1.2)]


@part("SET11", "班牌（留白）", "隔壁班牌（留白）")
def sign(p, at, turn, k):
    (w, d, h) = p["size"]
    m, st = surface("班牌", "#bfc4bd", rough=(0.3, 0.45), dirt=0.2), M("舊鍍鉻")
    return [slab("班牌（留白）", at, (w, 0.022, h), m, 0.01, 0.003, face="y"), box("班牌邊", (at[0], at[1], at[2] + h / 2 + 0.006), (w + 0.01, 0.03, 0.014), st, r=0.003), box("班牌邊", (at[0], at[1], at[2] - h / 2 - 0.006), (w + 0.01, 0.03, 0.014), st, r=0.003), box("班牌座", (at[0] - w / 2 + 0.004, at[1], at[2]), (0.014, 0.07, h * 0.8), st, r=0.003)]


@part("SET11", "滅火器箱")
def firebox(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    rd = surface("滅火器箱紅", "#93302a", "Plastic004", 0.4, detail=0.3, rough=(0.3, 0.5), dirt=0.3, low=0.4, scratch=("Scratches002", 0.5, 0.4))
    t = 0.012
    out = [box("滅火器箱", (x, y + s * (d / 2 - t / 2), z), (w, t, h), rd, r=0.002) for s in (-1, 1)] + [box("滅火器箱", (x, y, z + s * (h / 2 - t / 2)), (w - 0.002, d - 2 * t, t), rd, r=0.002) for s in (-1, 1)] + [box("滅火器箱", (x - w / 2 + 0.003, y, z), (0.004, d - 2 * t, h - 2 * t), rd, r=0)]
    out += [box("滅火器箱腳", (x, y + s * (d / 2 - 0.03), (z - h / 2) / 2), (w * 0.8, 0.02, z - h / 2), M("鐵灰"), r=0.002) for s in (-1, 1)]
    out += stamp("滅火器", fu.extinguisher, (x + 0.01, y, z - h / 2 + t), 90, 0.96)
    return out


@part("SET11", "走廊的飲水機")
def fountain(p, at, turn, k):
    (x, y, z), (w, d, h) = at, p["size"]
    st, dk = M("不鏽鋼"), M("黑塑膠")
    out = [box("飲水機", (x, y, 0.42), (w, d, 0.84), st, r=0.008), box("飲水機", (x - 0.06, y, 1.13), (w - 0.12, d, 0.54), st, r=0.008), box("飲水機水槽", (x + 0.03, y, 0.845), (w - 0.1, d - 0.08, 0.014), dk, r=0.003)]
    out += [rod("飲水機水龍頭", (x + 0.13, y + 0.14 * i, 1.05), (x + 0.19, y + 0.14 * i, 1.03), 0.011, M("鍍鉻"), 16) for i in (-1, 0, 1)] + [box("飲水機按鍵", (x + 0.152, y + 0.14 * i, 1.12), (0.006, 0.04, 0.03), surface("飲水機鍵%d" % i, ("#3f6f9a", "#8f9a92", "#a5443c")[i + 1], rough=(0.3, 0.45)), r=0.002) for i in (-1, 0, 1)]
    return out


DO["SET11"]["最後"] = []


def loose11(S):
    """散落的小東西：插座、延長線、紙屑、落葉、走廊上的鞋印"""
    out = []
    out += stamp("插座", fu.outlet, (0.95 + 1.55, 7.198, 0.42), 0) + stamp("插座", fu.outlet, (-2.9, 7.198, 1.02), 0) + stamp("插座後", fu.outlet, (2.35, 0.002, 0.32), 180)
    out += stamp("教室開關", lambda: fu.switchplate(3), (3.148, 6.72, 1.25), -90) + stamp("教室開關", lambda: fu.switchplate(3), (3.148, 1.62, 1.25), -90)
    out += stamp("延長線", lambda: desk.sock_strip(0.36, 6, (0, 2)), (2.5, 7.02, 0.0), 8)
    g = random.Random(17)
    for i, (x, y) in enumerate(((1.3, 0.62), (1.78, 0.68), (0.36, 2.98), (-1.85, 3.1), (0.42, 5.32))):      # 沒丟進去的紙團、掉在走道的面紙
        out += stamp(("紙團", i % 3), lambda: things.litter(1, 0.026, 51 + i % 3, "紙"), (x, y, 0.001), 70 * i)
    lf = rooms.leafmat("落葉", "LeafSet024", (0.75, 0.6, 0.36), 0.2)
    items = []
    for i in range(26):
        x, y = g.uniform(3.6, 5.7), g.uniform(-3, 13)
        if x < 5.2 and g.random() < 0.6:
            x = g.uniform(5.35, 5.7)
        a = g.uniform(0, TAU)
        items.append(things.leafcard((x, y, 0.006), (math.cos(a), math.sin(a), 0.05), (0, 0, 1), 0.05, 0.075, (g.randrange(3), g.randrange(3)), things.CELLS["LeafSet024"], 0.1))
    out.append(things.leaves("走廊的落葉", items, lf))
    out += stamp("掃把", lambda: things.broom("#3f7a5c", 1.2, 9), (5.62, 9.2, 0.02), 95, tilt=(0, 9)) + stamp("畚箕", lambda: things.longpan("#8a5a4a", 0.74), (5.55, 9.55, 0.0), 82, tilt=(3, 0))
    return out


DO["SET11"]["最後"].append(loose11)



# ==================== 教職員辦公室 ====================
WALLS13 = lambda: rooms.paint("辦公室牆", "#cbc6b6", low="#b4bbb2", split=1.05, dirt=0.32, scuff=0.45, drip=0.15, line="#8a958d")


def staff_shell(S):
    wall, hall_ = WALLS13(), HALLWALL()
    out_wall = rooms.paint("外牆", "#b7a88f", dirt=0.35, scuff=0, drip=0.6)
    alu = surface("教室鋁窗", "#9c9f9b", rough=(0.35, 0.52), metal=0.85, dirt=0.35, spots=0.3)
    gl = rooms.glass("教室玻璃", 0.055)
    wood = surface("教室門框", "#6d6455", "Plastic004", 0.5, detail=0.4, rough=(0.3, 0.48), dirt=0.25, low=0.4)
    stone = surface("窗台石", "#a39c8c", "Granite001A", 0.6, keep=0.2, detail=0.7, rough=(0.25, 0.45), dirt=0.35)

    def walls(w):
        return {"靠走廊的牆": (wall, hall_, stone), "有窗戶的牆": (out_wall, wall, stone), "走廊的矮牆": None}.get(w["name"], (wall, wall, stone))

    def hole(w, h):
        if "門框" in (h.get("name") or ""):
            return dict(frame=dict(mat=wood, wide=0.055, deep=0.15))
        a = h["span"][0] < 0
        if w["name"] == "有窗戶的牆":
            return dict(window=dict(frame=alu, gl=gl, slid={1: 0.7} if a else {2: 0.55}, latch=M("舊鍍鉻"), screen=0 if a else 3, side=-1), portal=(0.12, (0, -1, 0)))
        return dict(window=dict(frame=alu, gl=gl, slid={1: 0.6} if a else {}, latch=M("舊鍍鉻"), side=1))
    out = rooms.shell(S, dict(
        floor={"room": rooms.terrazzo("辦公室磨石子", base="#908a7b", strip=1.2, rough=(0.13, 0.38), wear=0.45), "out": rooms.terrazzo("走廊磨石子", base="#8d8576", wear=0.45, rough=(0.2, 0.45))},
        ceil={"room": rooms.paint("辦公室天花板", "#cac7bc", dirt=0.4, scuff=0, stain="#8f7a50"), "out": rooms.paint("走廊天花板", "#cfccc0", dirt=0.3, scuff=0)},
        wall=walls, hole=hole, doors={"左邊的門": classdoor, "右邊的門": classdoor}, stretch={"out": ((-14, 14), (-2.62, -0.12)), "靠走廊的牆": (-14, 14)}))
    skirt = surface("踢腳線", "#6b6a5f", rough=(0.35, 0.55), dirt=0.4, low=0.4)
    out += [box("踢腳線", (x, 3.75, 0.05), (0.012, 7.5, 0.1), skirt, r=0.003) for x in (-4.494, 4.494)] + [box("踢腳線", (0, 7.494, 0.05), (9, 0.012, 0.1), skirt, r=0.003)]
    out += [box("踢腳線", ((a + b) / 2, 0.006, 0.05), (b - a, 0.012, 0.1), skirt, r=0.003) for a, b in ((-4.5, -4.0), (-2.98, 2.4), (3.42, 4.5))]
    # 窗台、窗簾軌道、牆上的插座和開關
    out += [box("窗台", (s * 2.175, 7.42, 0.935), (3.95, 0.16, 0.03), stone, r=0.004) for s in (-1, 1)]
    return out


DO["SET13"]["不用做"] = ("白板框", "簽到桌的腳", "檯燈桿", "檯燈頭", "窗外的樹", "對面大樓", "對面大樓的走廊", "檯燈的光")


@part("SET13", "電腦螢幕和鍵盤")
def staffscreens(p, at, turn, k):
    """傍晚、晚上的教職員辦公室比較暗，螢幕也要暗一點，不然曝光被它拉走。有幾台的人已經下班了"""
    return common.DO["電腦螢幕和鍵盤"]({**p, "screen": {"L1": 0.6, "L2": 0.1 if k == 1 else 0.0, "L3": 0.22 if k != 1 else 0.0}}, at, turn, k)


@part("SET13", "外面")
def staff_out(S):
    """走廊那邊跟男廁外面一樣；窗戶那邊是樹和圍牆外的房子。傍晚從鏡頭看出去要暗，不然屋裡沒開燈，外面會像大白天"""
    out = toilet_out(S) + [rooms.veil((0, 7.74, 1.75), 9.8, 2.6, 0, ["L2"], (0.21, 0.155, 0.2)), rooms.veil((0, -2.98, 2.0), 26, 2.6, 0, ["L2"], (0.21, 0.155, 0.2))]
    out.append(new("後面的地", [(-60, 7.7, -7.5), (60, 7.7, -7.5), (60, 90, -7.5), (-60, 90, -7.5)], [(0, 1, 2, 3)], surface("草地", "#5f6b3f", rough=(0.9, 1.0), dirt=0.5, grain=3.0)))
    for i, (x, y, z, w) in enumerate(((-3.4, 13.4, 0.1, 5.0), (2.4, 14.0, 0.5, 4.8), (7.5, 13.2, -0.2, 5.0), (-8.6, 14.5, 0.0, 5.2))):
        out += rooms.tree((x, y, z), (w, w * 0.9, 4.6), seed=70 + i)
    g, win = random.Random(9), lit("遠處的窗", kelvin(3600), {"L3": 0.8, "L2": 0.8})
    for i in range(12):
        w, d, h = g.uniform(7, 14), g.uniform(8, 12), g.uniform(9, 22)
        x, y, c = -48 + i * 8.6, g.uniform(42, 70), g.choice(("#a7a097", "#b5a894", "#8f9290", "#b0a7a0", "#9a8f83"))
        out.append(box("遠處的房子", (x, y, -7.5 + h / 2), (w, d, h), surface("遠處外牆" + c, c, g.choice(("Facade018A", "Facade022A", "Facade018B")), 14, keep=0.35, detail=0.9, rough=(0.6, 0.85), dirt=0.3), r=0))
        out += [box("遠處的窗", (x + g.uniform(-w / 2 + 1, w / 2 - 1), y - d / 2 - 0.03 - 0.012 * q, -7.5 + g.uniform(2, h - 2)), (0.8, 0.02, 0.9), win, r=0) for q in range(4)]
    return out


@part("SET13", "日光燈")
def stafftubes(p, at, turn, k):
    on = p.get("on", [])
    out = rooms.tube_lamp(at, turn, on, k=5000, power=30.0, dead=1 if at[0] > 3 and at[1] > 4 else None, warm=4200 if at[0] < 0 and at[1] > 4 else None)
    return out + [rod("吊桿", (at[0], at[1] + s * 0.42, at[2] + 0.02), (at[0], at[1] + s * 0.42, 3.1), 0.0055, surface("燈座白鐵", "#c9c7bf"), 12) for s in (-1, 1)]


@part("SET13", "正在改的考卷")
def marking(p, at, turn, k):
    """改到一半的考卷：旁邊一疊改好的、一疊還沒改的"""
    q = lambda x, y, z=0.0: common.spot((at[0], at[1], 0.7405), turn - 90, x, y, z)
    exam = lambda s: desk.paper("考卷", "#d7d2c4", s)
    out = stamp("改到一半", lambda: [desk.page("考卷", 0.257, 0.364, exam(5), 3, 0.006)], q(0, 0), turn - 90)
    out += stamp("改好的考卷", lambda: desk.pile(22, (0.257, 0.364), [exam(5), exam(6)], 5, 1.5), q(-0.29, 0.03), turn - 84)
    return out + stamp("還沒改的考卷", lambda: desk.pile(34, (0.257, 0.364), [exam(6), exam(7)], 6, 1.3), q(0.26, 0.09), turn - 95)


@part("SET13", "紅筆")
def redpen(p, at, turn, k):
    return stamp("紅筆", lambda: [group("紅筆", desk.pen("#8a2a2a"))], (at[0], at[1], 0.7425), turn)


@part("SET13", "鐵櫃上的獎盃")
def stafftrophy(p, at, turn, k):
    h = p["size"][2]
    return stamp(("獎盃", round(h, 2)), lambda: fu.trophy(h / 0.32), (at[0], at[1], at[2] - h / 2), 90)


@part("SET13", "門邊的簽到桌")
def signdesk(p, at, turn, k):
    (w, d, _), z = p["size"], at[2]
    m, s = surface("簽到桌面", "#9d8a6d", "ash_veneer", 0.9, keep=0.3, rough=(0.3, 0.5), dirt=0.3, scratch=("SurfaceImperfections005", 0.6, 0.45)), ow.steel("#7c8287")
    out = [box("簽到桌", (0, 0, z), (w, d, 0.026), m, r=0.003), box("簽到桌", (0, 0, z - 0.035), (w - 0.06, d - 0.06, 0.044), s, r=0.002)]
    out += [rod("簽到桌腳", (x * (w / 2 - 0.04), y * (d / 2 - 0.04), 0.004), (x * (w / 2 - 0.04), y * (d / 2 - 0.04), z - 0.05), 0.0135, s, 20) for x in (-1, 1) for y in (-1, 1)]
    return [put(group("簽到桌", out), (at[0], at[1], 0), turn)]


@part("SET13", "簽到簿")
def signbook(p, at, turn, k):
    out = [put(o, (at[0], at[1], 0.7335), turn) for o in desk.open_book(3, 0.42, 0.29, "表格")]
    out += stamp(("筆", "#2f4f86"), lambda: [group("筆", desk.pen("#2f4f86"))], (at[0] + 0.05, at[1] - 0.03, 0.745), turn + 50)
    return out + stamp("印台", lambda: [slab("印台", (0, 0, 0.012), (0.11, 0.075, 0.022), M("黑塑膠"), 0.006, 0.003), box("印台墊", (0, 0, 0.0235), (0.09, 0.055, 0.002), surface("紅印泥", "#7d231f", "Fabric039", 0.08, rough=(0.6, 0.8)), r=0)], (at[0] + 0.3, at[1] + 0.02, 0.7335), 14)


@part("SET13", "時鐘（留白，指針後製加）")
def staffclock(p, at, turn, k):
    return stamp("辦公室時鐘", lambda: fu.clock(0.16, "#4a3a2c"), (at[0], 0.004, at[2]), 180)


@part("SET13", "窗邊的百葉窗")
def windowblinds(p, at, turn, k):
    """鋁百葉，每一片放下來的高度不一樣，太陽照進來一條一條的"""
    w, _, h = p["size"]
    return stamp(("窗邊百葉", w, h), lambda: ow.blinds(w, h - 0.03, p.get("slat", 34), "#b9b5a6", int(h * 100)), (at[0], at[1], at[2] + h / 2 - 0.05), turn)


@part("SET13", "鑰匙板（留白）")
def keyboard_(p, at, turn, k):
    w, _, h = p["size"]
    g, st = random.Random(5), M("舊鍍鉻")
    out = [box("鑰匙板（留白）", (0, 0.008, 0), (w, 0.016, h), surface("鑰匙板", "#8d7350", "plywood", 0.6, keep=0.35, rough=(0.45, 0.65), dirt=0.3), r=0.003)]
    for i in range(20):
        x, z = -w / 2 + 0.04 + (i % 5) * (w - 0.08) / 4, h / 2 - 0.05 - (i // 5) * 0.095
        out.append(tube("鑰匙鉤", [(x, 0, z), (x, -0.012, z), (x, -0.014, z + 0.006)], 0.0011, st, smooth=False))
        out.append(box("鑰匙標（留白）", (x, -0.0004, z + 0.02), (0.03, 0.0008, 0.012), desk.paper(None, "#d6d0bd"), r=0))
        if g.random() < 0.72:
            c = g.choice(("#a8413a", "#3c6f9c", "#c9a23a", "#4c7a5c", "#c9c6bc"))
            t = g.uniform(-12, 12)
            out += [lathe("鑰匙圈", [(0.0085, -0.0007), (0.0099, 0), (0.0085, 0.0007), (0.0078, 0)], (x, -0.011, z - 0.009), st, 20, tilt=(90, 0)), slab("鑰匙牌", (x + 0.004, -0.0125, z - 0.034), (0.017, 0.003, 0.034), plastic(c), 0.004, 0.001, face="y", tilt=(0, t)), slab("鑰匙", (x - 0.005, -0.0085, z - 0.037), (0.008, 0.002, 0.044), M("鍍鉻"), 0.003, 0.0006, face="y", tilt=(0, -t))]
    return [put(group("鑰匙板（留白）", [things.real(o) if o.type != "MESH" else o for o in out]), at, 180)]


def loose13(S):
    """尺寸表裡沒有寫的小東西：桌上的便條、釘書機、紙杯、地上的插座和線、椅子拉出來的痕跡"""
    D = 0.7405
    out = []
    for x, y, t, s in ((-2.2, 2.86, -92, 1), (-1.98, 3.86, 86, 2), (1.05, 2.42, -94, 3), (1.32, 5.12, 84, 4), (2.92, 5.74, 184, 5), (-2.23, 5.06, -88, 6)):
        out += stamp(("便條紙", s), lambda: desk.sticky(3, s), (x, y, D), t)
    for x, y, t, c in ((-2.5, 2.3, -70, "#7a2f2c"), (1.8, 2.42, 60, "#33506e"), (1.1, 4.5, -30, "#3d3f42")):
        out += stamp(("釘書機", c), lambda: desk.stapler(c), (x, y, D), t)
    for x, y, t, c in ((-2.72, 3.86, -66, "#8a2a2a"), (-1.44, 2.56, 74, "#2f4f86"), (2.0, 3.92, 100, "#22262e"), (0.52, 2.44, -80, "#8a2a2a"), (3.3, 5.74, 160, "#2f4f86")):
        out += stamp(("筆", c), lambda: [group("筆", desk.pen(c))], (x, y, D + 0.001), t)
    out += stamp(("書", 31), lambda: desk.books(5, 31), (-2.24, 4.98, D), -86) + stamp(("書", 32), lambda: desk.books(3, 32), (1.7, 4.88, D), 96) + stamp(("書", 33), lambda: desk.books(4, 33), (3.62, 6.26, D), 172)
    out += stamp("講義夾", lambda: desk.files(8, 2), (-1.94, 5.36, D), 90)
    # 牆上的插座、開關；桌子中間拉到地上的線
    out += stamp("開關板", lambda: fu.switchplate(3), (2.36, 0.004, 1.28), 180) + stamp("插座板", fu.outlet, (-0.12, 0.004, 0.32), 180) + stamp("插座板", fu.outlet, (4.496, 4.3, 0.32), -90) + stamp("插座板", fu.outlet, (-4.496, 5.32, 0.32), 90)
    for i, (x, y) in enumerate(((-2.1, 2.35), (-2.12, 3.6), (1.2, 2.5), (1.18, 4.9))):
        out.append(kit.cable("桌下的線", [(x - 0.22, y, 0.05), (x + 0.03, y + 0.18, 0.006), (x + 0.01, y + 0.7, 0.006), (x - 0.06, y + 1.1, 0.02)], 0.0032, M(("黑線", "灰線")[i % 2]), 0.006, 0.06, 6, 40 + i))
    # 影印機旁邊的牆：兩張說明（只有格線），角落一條電線壓條
    out += stamp(("影印機說明", 1), lambda: fu.pinned(0.21, 0.297, "表格", 31, "#d3ceba", pins=False, tape=True), (-4.498, 6.3, 1.69), 90, tilt=(0, 1.2)) + stamp(("影印機說明", 2), lambda: fu.pinned(0.21, 0.297, "表格", 34, "#c9bf9f", pins=False, tape=True), (-4.498, 6.55, 1.665), 90, tilt=(0, -0.8))
    out += traces.trunking([(-4.498, 7.4, 0.32), (-4.498, 7.4, 2.88), (-4.498, 5.2, 2.88)], (1, 0))
    out += stamp("廢紙團", lambda: things.litter(1, 0.032, 41, "紙"), (-3.96, 6.86, 0.001), 30) + stamp("廢紙團2", lambda: things.litter(1, 0.028, 43, "紙"), (-3.82, 7.2, 0.001), 130)
    return out


def stafflamp(S):
    """加班那一盞檯燈：圓底座、兩節桿子、LED 燈條"""
    iv, g = plastic("#3a3d40"), lit("檯燈的光", kelvin(4300), rooms.on(["L2", "L3"], 34.0))
    a, b, c = (0.98, 3.42, 0.745), (1.04, 3.43, 0.99), (0.9, 3.455, 1.165)
    q = [lathe("檯燈座", [(0, 0), (0.078, 0), (0.08, 0.004), (0.074, 0.016), (0.02, 0.02), (0, 0.02)], (a[0], a[1], 0.7405), iv, 44), rod("檯燈桿", (a[0], a[1], 0.758), b, 0.0068, iv), rod("檯燈桿", b, c, 0.0062, iv), lathe("檯燈關節", [(0, -0.012), (0.013, -0.01), (0.013, 0.01), (0, 0.012)], b, iv, 22, tilt=(90, 0))]
    h = [slab("檯燈頭", (0, 0, 0.004), (0.22, 0.075, 0.018), iv, 0.02, 0.005), new("檯燈的光", [(-0.095, -0.026, -0.0056), (0.095, -0.026, -0.0056), (0.095, 0.026, -0.0056), (-0.095, 0.026, -0.0056)], [(3, 2, 1, 0)], g)]
    for o in h:
        put(o, tuple(np.array(c) + np.array((-0.02, 0.004, 0.0)) + np.array(o.location)), -20, (0, 6))
    return [group("檯燈", q)] + h


DO["SET13"]["最後"] = [loose13, stafflamp]

SHELL = {"SET12": toilet_shell, "SET11": classroom_shell, "SET13": staff_shell}
SKY = {"SET12": {"L1": dict(az=28, el=54), "L2": dict(az=24, el=14)}, "SET11": {"L1": dict(az=-68, el=47), "L2": dict(az=-78, el=13)}, "SET13": {"L1": dict(az=24, el=52), "L2": dict(sky=(0.44, 0.53, 0.84), power=0.42, sunp=0)}}
