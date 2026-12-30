"""運動篇：小間健身房的自由重量區。鏡子牆、啞鈴架、啞鈴椅、臥推架、深蹲架、史密斯機、壺鈴，前面是玻璃隔間和走道。
尺寸和位置都從 specs/sets.js 來，這裡只決定長什麼樣。沒有店名、沒有商標，重量的數字也留白，後製再貼。這裡沒有布：擦汗的毛巾不放，用紙巾和噴瓶。"""
import math
import random

import numpy as np

import across
import bank
import clutter as cl
import common
import desk
import furniture as fu
import goods
import kit
import office
import officeware as ow
import rooms
import things
from bank import brushed
from common import spot
from goods import card, disc, fuse, inked, litscreen, on, patch, rgb, soften, solid
from kit import box, group, kelvin, lathe, loft, new, put, rod, slab, surface, tube
from officeware import cushion, stand
from rooms import lit, stamp
from things import M, TAU, Wave, plastic, sheet

DO = {"SET61": {}}


def part(*names):
    def w(f):
        for n in names:
            DO["SET61"][n] = f
        return f
    return w


# ---------- 材質 ----------
def frame():
    """器材的鐵架：深灰粉體漆，手常摸的地方亮、槓鈴撞過的地方掉漆"""
    return surface("器材深灰漆", "#2c2e31", "Plastic012A", 0.14, detail=0.25, rough=(0.34, 0.52), bump=0.00015, dirt=0.25, low=0.25, smudge=("Fingerprints006", 0.5, 0.4), scratch=("Scratches002", 0.5, 0.55))


def silver():
    """椅子的鐵架：銀灰漆"""
    return surface("器材銀灰漆", "#8a8c8d", "Plastic012A", 0.14, detail=0.25, rough=(0.3, 0.48), metal=0.35, bump=0.00012, dirt=0.3, low=0.3, scratch=("Scratches002", 0.5, 0.45))


def yellow():
    """撞來撞去的黃漆"""
    return surface("器材黃漆", "#9c7a26", "Plastic012A", 0.14, detail=0.25, rough=(0.34, 0.52), bump=0.00012, dirt=0.35, scratch=("Scratches002", 0.4, 0.7))


def pad():
    """椅墊的黑皮：坐亮了、有汗漬"""
    return ow.vinyl("#1c1c1d")


def wrap():
    """包膠：啞鈴頭、槓片。黑裡面帶灰，邊邊磨白"""
    return surface("包膠", "#222223", "Plastic012A", 0.1, detail=0.35, rough=(0.44, 0.7), bump=0.0002, dirt=0.3, spots=0.12, smudge=("SurfaceImperfections016", 0.35, 0.45), scratch=("SurfaceImperfections005", 0.3, 0.45))


def steel():
    """啞鈴頭外面那塊鐵片、槓鈴的套筒"""
    return surface("槓鈴鍍鉻", "#97989a", detail=0.3, rough=(0.3, 0.42), metal=1, dirt=0.12, smudge=("Fingerprints003", 0.2, 0.12))


def knurl(axis="y", cz=0.0):
    """握把的滾花：一格一格的菱形，卡著一點止滑粉。axis 是握把的方向"""
    name = "滾花" + axis + str(cz)
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = rooms.blank_mat(name)
    v, s = N.add("ShaderNodeTexCoord").outputs["Object"], N.add("ShaderNodeSeparateXYZ")
    N.link(v, s.inputs[0])
    a, b = (s.outputs[0], s.outputs[1]) if axis == "y" else (s.outputs[1], s.outputs[0])
    q = N.math("MULTIPLY", N.math("ARCTAN2", N.math("SUBTRACT", s.outputs[2], cz), a), 0.0145)      # 繞一圈走了幾公尺
    tri = lambda c: N.math("ABSOLUTE", N.math("SUBTRACT", N.math("FRACT", N.math("MULTIPLY", c, 420.0)), 0.5))
    h = N.math("ADD", tri(N.math("ADD", q, b)), tri(N.math("SUBTRACT", q, b)))
    dust = N.math("MULTIPLY", N.ramp(N.noise(v, 9, 4, 0.6, 0.8), 0.45, 0.75), N.ramp(h, 0.2, 0.7, 1, 0))
    c = N.mix(N.math("MULTIPLY", dust, 0.5), kit.lin("#8d8e8f"), kit.lin("#bdb9b0"))
    N.shade(c, N.lerp(dust, 0.32, 0.7), metal=0.9, height=h, bump=0.0009)
    return m


def rubber():
    """黑橡膠地墊：細細的灰藍、黃顆粒，一公尺一塊的縫，走動的地方踩灰了"""
    name = "橡膠地墊"
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = rooms.blank_mat(name)
    N.uv()
    base = kit.lin("#232322")
    r, _, d = N.grid(1.0, 1.0, 0, 0.003, 0.4, 0.2)
    k = N.math("ADD", 0.9, N.math("MULTIPLY", r, 0.2))
    c = N.mix(1.0, base, N.xyz(k, k, k), "MULTIPLY")
    for scale, size, seed, chips in ((105, 0.2, 0.0, ("#6d7f8c", "#8f8a80", "#59666e", "#9a8548")), (190, 0.2, 7.7, ("#7d8a92", "#77736a", "#66757f", "#8d7c46"))):
        v = N.add("ShaderNodeTexVoronoi", feature="F1", i_Scale=scale, i_Randomness=1.0)
        N.link(N.xyz(N.u, N.v, seed), v.inputs["Vector"])
        s = N.add("ShaderNodeSeparateColor")
        N.link(v.outputs["Color"], s.inputs[0])
        hit = N.math("MULTIPLY", N.math("LESS_THAN", v.outputs["Distance"], N.math("MULTIPLY", N.math("ADD", 0.5, s.outputs[0]), size)), N.math("GREATER_THAN", s.outputs[2], 0.45))
        cr = N.add("ShaderNodeValToRGB")
        cr.color_ramp.interpolation = "CONSTANT"
        for i, q in enumerate(chips):
            e = cr.color_ramp.elements[i] if i < 2 else cr.color_ramp.elements.new(0)
            e.position, e.color = i / len(chips), (*kit.lin(q), 1)
        N.link(s.outputs[1], cr.inputs[0])
        c = N.mix(N.math("MULTIPLY", hit, 0.7), c, cr.outputs[0])
    dirty = N.ramp(N.noise(N.pos, 0.9, 5, 0.65, 0.6), 0.4, 0.74)
    c = N.mix(N.math("MULTIPLY", dirty, 0.3), c, kit.lin("#5b5852"))
    sc = N.ramp(N.pic(N.pos, kit.image("Scratches005", "Opacity"), 1.7, 0.6, 1.1), 0.2, 0.7)
    c = N.mix(N.math("MULTIPLY", sc, 0.12), c, (0.3, 0.29, 0.27))
    line = N.ramp(d, 0.0016, 0.003, 1, 0)
    c = N.mix(line, c, (0.006, 0.006, 0.006))
    sm = N.pic(N.pos, kit.image("SurfaceImperfections016", "Roughness"), 1.9, 0.1, 0.4)
    ro = N.math("ADD", N.lerp(dirty, 0.62, 0.8), N.math("MULTIPLY", N.math("SUBTRACT", sm, kit.mean(kit.image("SurfaceImperfections016", "Roughness"))), 0.5), True)
    N.shade(c, ro, height=N.math("ADD", N.math("MULTIPLY", N.noise(N.pos, 260, 2, 0.6), 0.3), N.math("SUBTRACT", 1.0, line)), bump=0.0009)
    return m


# ---------- 零件 ----------
def strut(name, a, b, w, d, mat, r=0.003):
    """兩點之間的方管，w 是 x 方向的寬。只能斜在同一個 x 或同一個 y 的平面裡"""
    a, b = np.array(a, float), np.array(b, float)
    L = float(np.linalg.norm(b - a))
    v = (b - a) / L
    return box(name, tuple((a + b) / 2), (w, d, L), mat, r=r, tilt=(-math.degrees(math.asin(v[1])), math.degrees(math.atan2(v[0], v[2])) if abs(v[0]) > 1e-6 else 0))


def dots(name, P, n, r, mat, seg=14):
    """一排洞：P 是洞的中心，n 是朝哪（x 或 y，帶正負）。每個洞是一片黑的小圓"""
    V, F = [], []
    ax, s = n[-1], -1 if n[0] == "-" else 1
    for x, y, z in P:
        i0 = len(V)
        for i in range(seg):
            q = TAU * i / seg * (s if ax == "x" else -s)
            a, b = r * math.cos(q), r * math.sin(q)
            V.append((x, y + a, z + b) if ax == "x" else (x + a, y, z + b))
        F.append(tuple(range(i0, i0 + seg)))
    return new(name, V, F, mat)


def plate(R=0.225, t=0.034, ring=None):
    """包膠槓片：外圈厚、中間薄、三個手把洞、鐵的軸孔。平放，軸朝 z，厚度中心在 0"""
    m, st = wrap(), steel()
    n, rr = 96, [0.05, 0.42 * R, 0.55 * R, 0.62 * R, 0.7 * R, 0.77 * R, 0.86 * R]
    V = [(r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), 0) for r in rr for i in range(n)]
    F = []
    for k in range(len(rr) - 1):
        for i in range(n):
            a = (i / n * 3) % 1.0
            if 2 <= k <= 4 and 0.24 < a < 0.76 and not (k in (2, 4) and not 0.29 < a < 0.71):       # 手把洞
                continue
            j = (i + 1) % n
            F.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    web = new("槓片", V, F, m, False)
    so = web.modifiers.new("t", "SOLIDIFY")
    so.thickness, so.offset = t * 0.62, 0
    be = web.modifiers.new("b", "BEVEL")
    be.width, be.segments, be.limit_method = 0.002, 2, "ANGLE"
    h = t / 2
    rim = lathe("槓片外圈", [(0.84 * R, -h * 0.6), (0.87 * R, -h * 0.97), (0.9 * R, -h), (R - 0.006, -h), (R - 0.0015, -h + 0.002), (R, -h + 0.006), (R, h - 0.006), (R - 0.0015, h - 0.002), (R - 0.006, h), (0.9 * R, h), (0.87 * R, h * 0.97), (0.84 * R, h * 0.6)], (0, 0, 0), m, 88, sharp=50)
    hub = lathe("槓片軸心", [(0.0262, -h * 0.94), (0.05, -h * 0.94), (0.056, -h * 0.6), (0.056, h * 0.6), (0.05, h * 0.94), (0.0262, h * 0.94)], (0, 0, 0), m, 44, sharp=40)
    ir = lathe("槓片軸孔", [(0.0258, -h), (0.034, -h), (0.034, -h * 0.9), (0.034, h * 0.9), (0.034, h), (0.0258, h), (0.0258, -h)], (0, 0, 0), st, 40, sharp=40)
    out = [web, rim, hub, ir]
    if ring:
        out += [lathe("槓片色圈", [(0.905 * R, s * (h + 0.0003)), (0.925 * R, s * (h + 0.0003))][::s], (0, 0, 0), surface("槓片色圈 " + ring, ring, rough=(0.45, 0.65), dirt=0.35), 80) for s in (-1, 1)]
    return [group("槓片", solid(out))]


SIZES = {45: (0.225, 0.052, "#8c7430"), 36: (0.18, 0.045, None), 28: (0.14, 0.036, None), 22: (0.11, 0.03, None)}


def plates(at, axis, seq, seed=1, turn=0, gap=0.0025):
    """套在桿子上的一疊槓片。at 是第一片外側的位置，往 axis（+x -x +y -y）的方向一片一片疊；桿子比孔細，所以每片往下掉 1 公釐"""
    g, out, s, d = random.Random(seed), [], -1 if axis[0] == "-" else 1, 0.0
    for q in seq:
        R, t, c = SIZES[q]
        d += t / 2
        p = (at[0] + s * d, at[1], at[2] - 0.0012) if axis[-1] == "x" else (at[0], at[1] + s * d, at[2] - 0.0012)
        out.append((q, c, p, g.uniform(0, 360)))
        d += t / 2 + gap
    return out


def hang(items, at0, turn0, axis):
    """把上面算好的槓片蓋章蓋出來。先繞自己的軸轉，再立起來"""
    out = []
    for q, c, p, spin in items:
        R, t, _ = SIZES[q]
        w = spot(at0, turn0, *p)
        out += stamp(("槓片", q, axis[-1], int(spin) // 40), lambda: [turned(plate(R, t, c), spin, axis[-1])], w, turn0)
    return out


def turned(obs, spin, ax):
    """槓片立起來：軸從 z 轉到 x 或 y"""
    o = obs[0]
    T = kit.Matrix.Rotation(math.pi / 2, 4, "Y" if ax == "x" else "X") @ kit.Matrix.Rotation(math.radians(spin), 4, "Z")
    o.data.transform(T)
    return o


def dumbbell(r=0.085, L=0.09, w=0.125):
    """圓頭包膠啞鈴：兩顆頭、滾花握把中間胖一點、外面一塊鐵蓋。重量數字留白。橫躺，握把朝 y，中心在原點"""
    m, st = wrap(), steel()
    g = surface("啞鈴灰圈", "#8d8d8a", rough=(0.45, 0.65), dirt=0.3)
    out = [lathe("啞鈴握把", [(0.0135, -w / 2 - 0.004), (0.0135, -w * 0.32), (0.0158, 0), (0.0135, w * 0.32), (0.0135, w / 2 + 0.004)], (0, 0, 0), knurl("y"), 30, tilt=(90, 0))]
    for s in (-1, 1):
        o = [lathe("啞鈴頭", [(0.0142, 0), (0.024, 0), (0.026, 0.004), (r * 0.62, 0.006), (r * 0.9, 0.009), (r, 0.018), (r, L - 0.016), (r * 0.94, L - 0.006), (r * 0.8, L - 0.001), (r * 0.72, L), (r * 0.69, L - 0.004), (0, L - 0.004)], (0, 0, 0), m, 56, sharp=30), lathe("啞鈴鐵蓋", [(0, L - 0.0006), (r * 0.4, L - 0.0006), (r * 0.44, L - 0.0016), (r * 0.44, L - 0.005)][::-1], (0, 0, 0), st, 44), lathe("啞鈴灰圈", [(r * 0.62, L - 0.0036), (r * 0.52, L - 0.0036)], (0, 0, 0), g, 44), lathe("啞鈴束環", [(0.0145, -0.008), (0.0195, -0.007), (0.021, 0.0005)], (0, 0, 0), st, 28)]
        out += [put(x, (0, s * w / 2, 0), 0, (-90 * s, 0)) for x in o]
    return [group("啞鈴", solid(out))]


BELL = {0: (0.0855, 0.092), 1: (0.081, 0.088), 2: (0.0745, 0.084), 3: (0.069, 0.08), 4: (0.062, 0.076), 5: (0.056, 0.07)}


def bell(k, at, turn, tilt=(0, 0)):
    return stamp(("啞鈴", k), lambda: dumbbell(BELL[k][0], BELL[k][1]), at, turn, tilt=tilt)


def barbell(L=2.2, axis="x"):
    """奧林匹克槓：滾花的握桿、兩邊粗的套筒、擋環。橫的，中心在原點"""
    st, k = steel(), knurl("x")
    e = L / 2
    out = [rod("槓鈴桿", (-0.66, 0, 0), (0.66, 0, 0), 0.0142, st, 28)] + [rod("槓鈴滾花", (a, 0, 0), (b, 0, 0), 0.01455, k, 28) for a, b in ((-0.655, -0.42), (-0.4, -0.2), (-0.06, 0.06), (0.2, 0.4), (0.42, 0.655))]
    for s in (-1, 1):
        q = [(0.0145, 0), (0.024, 0.0), (0.037, 0.004), (0.0375, 0.008), (0.0375, 0.024), (0.036, 0.028), (0.0252, 0.031), (0.0249, e - 0.648 - 0.004), (0.0235, e - 0.648), (0.011, e - 0.648), (0.009, e - 0.653), (0, e - 0.653)]
        out.append(put(lathe("槓鈴套筒", q, (0, 0, 0), st, 36, sharp=40), (s * 0.648, 0, 0), 0, (0, 90 * s)))
    return [group("槓鈴", solid(out))]


def collar(c="#9c7a26"):
    """塑膠快扣：一圈加一個扳手，軸朝 x"""
    m = plastic(c)
    return [group("槓鈴扣", solid([put(lathe("槓鈴扣", [(0.0255, 0), (0.036, 0), (0.038, 0.003), (0.038, 0.027), (0.036, 0.03), (0.0255, 0.03)], (0, 0, 0), m, 36, sharp=40), (-0.015, 0, 0), 0, (0, 90)), slab("槓鈴扣扳手", (0, 0.012, 0.043), (0.024, 0.05, 0.009), M("黑塑膠"), 0.004, 0.002, tilt=(-14, 0)), rod("槓鈴扣軸", (-0.016, 0.036, 0.03), (0.016, 0.036, 0.03), 0.005, M("不鏽鋼"), 12)]))]


def cushion_(name, w, d, h, seed, worn=5):
    """椅墊：黑皮包著泡棉，底下一塊黑塑膠板"""
    return [cushion(name, w, d, h - 0.012, pad(), e=0.16, rr=min(0.018, h * 0.32), bulge=0.004, dip=0.004, seed=seed, wave=0.0014, piping=0.0022, worn=worn), slab(name + "底板", (0, 0, -0.006), (w - 0.02, d - 0.02, 0.014), M("黑塑膠"), 0.03, 0.002)]


def bolt(p, ax="z", r=0.009):
    """六角螺絲頭"""
    o = lathe("螺絲", [(r, 0), (r, 0.006), (r * 0.8, 0.0075), (0, 0.0075)], (0, 0, 0), M("不鏽鋼"), 6, sharp=10)
    return put(o, p, 0, {"z": (0, 0), "x": (0, 90), "-x": (0, -90), "y": (-90, 0), "-y": (90, 0)}[ax])


# ---------- 外殼 ----------
def gym_shell(S):
    dark = rooms.paint("健身房深牆", "#4c4d4e", dirt=0.25, scuff=0.22, stain="#8a867c", bump=0.0016)
    grey = rooms.paint("健身房灰牆", "#77787a", dirt=0.25, scuff=0.25, bump=0.0016)
    hall = rooms.paint("走道牆", "#a9a69c", low="#6f7173", split=1.1, dirt=0.25, scuff=0.5)
    out_ = rooms.tiles("外牆磚", "#8f8a7d", 0.1, 0.1, gap=0.006, dirt=0.5)
    alu = surface("健身房黑鐵框", "#1f2022", rough=(0.34, 0.5), metal=0.3, dirt=0.3, smudge=("Fingerprints006", 0.6, 0.35), scratch=("Scratches002", 0.5, 0.35))
    win = surface("健身房窗框", "#3a3b3c", rough=(0.36, 0.52), metal=0.4, dirt=0.4)
    gl, wgl = rooms.glass("隔間玻璃", 0.05), rooms.glass("健身房窗玻璃", 0.09)

    def walls(w):
        return {"玻璃隔間": (dark, hall, alu), "鏡子那面牆": (dark, out_, None), "有窗的牆": (out_, grey, win), "最後面的牆": (out_, dark, None), "走道的牆": (hall, hall, None)}[w["name"]]

    def hole(w, h):
        if w["name"] == "有窗的牆":
            return dict(window=dict(frame=win, gl=wgl, slid={0: 0.35} if h["span"][0] > 4 else {}, latch=M("舊鍍鉻"), side=-1), portal=(0.12, (-1, 0, 0)))
        if h.get("name"):
            return dict(frame=dict(mat=alu, wide=0.05, deep=0.13))
        return dict(make=lambda flat, line, t, hh: bank.shopglass(flat, line, t, hh, alu, gl, band=True, f=0.05))
    out = rooms.shell(S, dict(
        floor={"gym": rubber(), "hall": rooms.tiles("走道地磚", "#8c8a84", 0.6, 0.6, gap=0.002, grout="#5c5a55", vary=0.04, rough=(0.14, 0.3), tilt=0.003, dirt=0.4, face=("Granite001A", 0.8, 0.5))},
        ceil={"gym": rooms.paint("健身房黑天花板", "#1f1f20", dirt=0.1, scuff=0), "hall": rooms.boards("輕鋼架天花板")},
        wall=walls, hole=hole, doors={}, stretch={"hall": ((-9, 9), (-2.4, -0.12)), "走道的牆": (-9, 9)}))
    out += [box("樓板", (0, 3.0, -0.07), (18.2, 11.2, 0.12), surface("樓板", "#3f3d39", rough=(0.8, 1.0)), r=0), box("門口壓條", (0.1, -0.06, 0.004), (1.58, 0.14, 0.008), M("鋁"), r=0.003)]
    # 牆腳的黑橡膠踢腳、窗台
    sk = surface("橡膠踢腳", "#1f1f20", rough=(0.5, 0.7), dirt=0.45)
    out += [box("橡膠踢腳", c, s, sk, r=0.003) for c, s in (((-3.394, 4.2, 0.05), (0.012, 8.4, 0.1)), ((3.394, 4.2, 0.05), (0.012, 8.4, 0.1)), ((0, 8.394, 0.05), (6.8, 0.012, 0.1)), ((0, -2.394, 0.05), (18, 0.012, 0.1)))]
    sill = surface("窗台石", "#8f8a7d", "Granite001A", 0.6, keep=0.2, detail=0.7, rough=(0.25, 0.45), dirt=0.45)
    out += [box("窗台", (3.35, y, 1.139), (0.12, 2.84, 0.024), sill, r=0.004) for y in (2.1, 5.6)]
    # 頭上的樑：黑漆，兩根
    bk = rooms.paint("健身房黑天花板", "#1f1f20")
    out += [box("樑", (0, y, 3.17), (6.8, 0.3, 0.26), bk, r=0.004) for y in (2.9, 6.95)]
    return out


DO["SET61"]["不用做"] = ("對面的大樓",)


@part("外面")
def gym_out(S):
    """窗外：四樓看出去，對面兩棟舊大樓"""
    out = across.block((16.0, 18.4), -90, 5, 3.0, -13.4, 9, "#8f8878", seed=14, late=((4, 1), (5, 3), (3, 2)))
    out += across.block((17.2, 2.9), -90, 5, 2.8, -13.4, 7, "#8d6c5e", seed=16, lights=0.3, late=((4, 0), (3, 3)))
    out += across.block((30.0, 30.0), -90, 5, 2.8, -13.4, 11, "#7f8588", seed=12, lights=0.28, late=((6, 1), (7, 3)))
    out += across.street((9.5, 5.0, -6.5), (3.0, 16.0), 3600, {"L2": 0.4, "L3": 0.6})
    out += [rooms.veil((70, 0, 40), 220, 160, 90, ["L3"], 0.4), rooms.veil((69.5, 0, 40), 220, 160, 90, ["L2"], (0.24, 0.2, 0.14)), rooms.veil((3.75, 4.0, 1.9), 7.2, 2.2, 90, ["L3"], 0.12)]
    out.append(new("遠處的地", [(4, -60, -13.4), (120, -60, -13.4), (120, 90, -13.4), (4, 90, -13.4)], [(0, 1, 2, 3)], surface("遠處的地", "#5f5d57", rough=(0.8, 1.0), dirt=0.4)))
    return out


# ---------- 鏡子牆和啞鈴 ----------
@part("整面鏡子")
def mirror(p, at, turn, k):
    """五片鏡子拼起來：片跟片有一條細縫、下緣一條鋁溝、手印和擦過的痕跡"""
    (x, y, z), (_, w, h) = at, p["size"]
    if "鏡面" not in kit.MATS:
        m, N = rooms.blank_mat("鏡面")
        q = N.add("ShaderNodeSeparateXYZ")
        N.link(N.add("ShaderNodeNewGeometry").outputs["Position"], q.inputs[0])
        v = N.xyz(q.outputs[1], q.outputs[2], 0.0)
        a = N.pic(v, kit.image("Fingerprints006", "Roughness"), 0.55, 0.2, 0.6)
        b = N.pic(v, kit.image("SurfaceImperfections016", "Roughness"), 1.3, 0.7, 0.2)
        d = N.math("ADD", N.math("MULTIPLY", N.ramp(a, 0.35, 0.8), 0.5), N.math("MULTIPLY", N.ramp(b, 0.4, 0.8), 0.5))
        low = N.ramp(q.outputs[2], 0.5, 1.5, 1, 0.25)
        d = N.math("MULTIPLY", d, low)
        N.shade(N.mix(N.math("MULTIPLY", d, 0.5), (0.80, 0.82, 0.81), (0.55, 0.55, 0.54)), N.math("ADD", 0.012, N.math("MULTIPLY", d, 0.09)), metal=1.0)
    m, al, q = kit.MATS["鏡面"], M("鋁"), w / 5
    out = [box("鏡子", (-3.392, y - w / 2 + q * (i + 0.5), z), (0.006, q - 0.003, h), m, r=0.0012, tilt=(0, (0.05, -0.04, 0.02, 0.06, -0.03)[i])) for i in range(5)]
    return out + [box("鏡子下溝", (-3.389, y, z - h / 2 - 0.004), (0.018, w + 0.01, 0.022), al, r=0.002)] + [box("鏡子夾", (-3.387, y - w / 2 + q * i + (0.03 if i == 0 else -0.03 if i == 5 else 0), z + h / 2 - 0.006), (0.012, 0.03, 0.024), al, r=0.002) for i in range(6)]


TIER = ((0.365, -0.13, 0), (0.6725, 0.0, 2), (0.98, 0.13, 4))


@part("啞鈴架")
def rack(p, at, turn, k):
    """三層啞鈴架：兩片斜的側架，每層前後兩條托軌，前緣一排空白的重量牌"""
    def f():
        b, st, out = frame(), M("鐵灰"), []
        lab = desk.paper(None, "#b9b5a8", 5)
        for s in (-1, 1):
            x = s * 1.135
            out += [box("啞鈴架腳", (x, 0.0, 0.03), (0.07, 0.62, 0.05), b, r=0.004), strut("啞鈴架柱", (x, -0.2, 0.05), (x, 0.24, 0.99), 0.06, 0.06, b), strut("啞鈴架撐", (x, 0.26, 0.05), (x, 0.2, 0.9), 0.05, 0.05, b)] + [lathe("腳墊", [(0, 0), (0.026, 0), (0.026, 0.006), (0, 0.006)], (x, y, 0), M("橡膠黑"), 20) for y in (-0.27, 0.27)]
            out += [bolt((x + s * 0.03, y, z), "x" if s > 0 else "-x") for y, z in ((-0.105, 0.26), (0.03, 0.56), (0.155, 0.86))]
        for z, y, kk in TIER:                                       # 托軌：斜 12 度，兩條 L 形鐵
            r = BELL[kk][0]
            zz = z - r / math.cos(math.radians(12))
            for q in (-0.1, 0.1):
                c = (0, y + q * math.cos(math.radians(12)), zz + q * math.sin(math.radians(12)) - 0.004)
                out += [box("啞鈴托軌", c, (2.2, 0.075, 0.006), b, r=0.0015, tilt=(12, 0)), box("啞鈴托軌", (0, c[1] + (-0.036 if q < 0 else 0.036), c[2] + (-0.02 if q < 0 else 0.012)), (2.2, 0.006, 0.05), b, r=0.0015, tilt=(12, 0))]
            out += [box("重量牌（留白）", (-0.98 + 0.28 * i, y - 0.1 * math.cos(0.21) - 0.0402, zz - 0.0405), (0.06, 0.0008, 0.024), lab, r=0, tilt=(12, 0)) for i in range(8)]
        return [group("啞鈴架", solid(out))]
    return stamp("啞鈴架", f, at, turn)


@part("架上的啞鈴")
def racked(p, at, turn, k):
    """每層八顆，越下面越重。少了幾顆（在地上），有的放回去歪歪的"""
    g, out = random.Random(p.get("seed", 1)), []
    gone = {1: ((0, 3), (0, 4)), 9: ((1, 5), (2, 1))}[p.get("seed", 1)]
    for i, (z, y, kk) in enumerate(TIER):
        for c in range(8):
            if (i, c) in gone:
                continue
            q = kk + (1 if c > 3 else 0)
            dz = BELL[kk][0] - BELL[q][0]
            out += bell(q, spot(at, turn, -0.98 + 0.28 * c + g.uniform(-0.012, 0.012), y + g.uniform(-0.008, 0.008), z - dz), turn + (g.uniform(-9, 9) if g.random() < 0.3 else g.uniform(-2, 2)), (12, g.uniform(0, 360)))
    return out


@part("地上的啞鈴")
def floorbells(p, at, turn, k):
    r = BELL[2][0]
    return bell(2, spot(at, turn, 0, 0, r), turn, (0, 40)) + bell(2, spot(at, turn, 0.27, 0.05, r), turn - 13, (0, 200))


@part("啞鈴椅")
def bench(p, at, turn, k):
    """可以調角度的啞鈴椅，椅背立起來七十幾度。銀灰鐵架，前面有把手、後面兩個輪子"""
    def f():
        s, c, b = silver(), M("舊鍍鉻"), M("黑塑膠")
        out = [box("椅架主樑", (0, 0.15, 0.09), (0.07, 1.16, 0.06), s, r=0.005), box("椅架前腳", (0, -0.42, 0.04), (0.46, 0.07, 0.06), s, r=0.005), box("椅架後腳", (0, 0.72, 0.04), (0.5, 0.07, 0.06), s, r=0.005)]
        out += [box("腳套", (x, y, 0.036), (0.03, 0.078, 0.07), M("橡膠黑"), r=0.006) for x, y in ((-0.235, -0.42), (0.235, -0.42), (-0.255, 0.72), (0.255, 0.72))]
        out += [strut("椅架柱", (0, -0.06, 0.11), (0, 0.0, 0.4), 0.06, 0.08, s), box("椅墊托", (0, -0.03, 0.398), (0.2, 0.26, 0.008), s, r=0.002)]
        out += [stand(o, (0, -0.04, 0.412), 3) for o in cushion_("椅墊", 0.29, 0.36, 0.055, 3)]
        a = 73.5
        out += [stand(o, (0, 0.285, 0.79), a) for o in cushion_("椅背墊", 0.28, 0.7, 0.055, 8, 4)]
        out += [strut("椅背樑", (0, 0.2, 0.44), (0, 0.4, 1.06), 0.05, 0.04, s)]
        # 調角度的弧形鐵片：一格一格的缺口
        q = np.linspace(0, 1, 15)
        arc = [(0.06 + 0.62 * math.cos(math.radians(8 + 62 * t)), 0.12 + 0.62 * math.sin(math.radians(8 + 62 * t))) for t in q]
        out += [tube("角度鐵片", [(x, y, z) for y, z in arc], 0.0085, s, smooth=False) for x in (-0.028, 0.028)] + [rod("角度鐵片格", (-0.028, y, z), (0.028, y, z), 0.006, c, 12) for y, z in arc[1:-1]]
        out += [rod("椅背插銷", (-0.05, 0.318, 0.655), (0.085, 0.318, 0.655), 0.008, c, 16), lathe("插銷頭", [(0, 0), (0.016, 0), (0.018, 0.004), (0.018, 0.03), (0.012, 0.036), (0, 0.036)], (0.082, 0.318, 0.655), plastic("#9c7a26"), 22, tilt=(0, 90))]
        out += [tube("搬運把手", [(-0.06, -0.455, 0.045), (-0.06, -0.51, 0.06), (0.06, -0.51, 0.06), (0.06, -0.455, 0.045)], 0.0095, b)] + [lathe("椅架輪子", [(0, -0.012), (0.034, -0.012), (0.038, -0.008), (0.038, 0.008), (0.034, 0.012), (0, 0.012)], (x, 0.775, 0.04), M("橡膠黑"), 32, tilt=(0, 90)) for x in (-0.13, 0.13)] + [rod("輪軸", (-0.15, 0.775, 0.04), (0.15, 0.775, 0.04), 0.006, c, 12)]
        out += [bolt((s_ * 0.0352, y, 0.09), "x" if s_ > 0 else "-x") for s_ in (-1, 1) for y in (-0.05, 0.42)]
        return [group("啞鈴椅", solid(out))]
    return stamp("啞鈴椅", f, at, turn)


@part("泡棉滾筒")
def roller(p, at, turn, k):
    """按摩滾筒：一格一格的凸塊"""
    def f():
        e, prof, L = surface("滾筒泡棉", "#2a2b2c", rough=(0.7, 0.9), dirt=0.35, grain=3.0), [], 0.6
        for i in range(12):
            z = -L / 2 + L * i / 12
            prof += [(0.0725, z + 0.001), (0.0745, z + 0.004), (0.0745, z + 0.038), (0.0725, z + 0.041), (0.0685, z + 0.043), (0.0685, z + 0.048)]
        out = [lathe("泡棉滾筒", [(0.05, -L / 2)] + prof + [(0.0725, L / 2), (0.05, L / 2)], (0, 0, 0), e, 56, sharp=25), lathe("滾筒內管", [(0.05, -L / 2 - 0.001), (0.0505, L / 2 + 0.001)], (0, 0, 0), plastic("#9c7a26"), 48), lathe("滾筒內管", [(0.0455, L / 2 + 0.0005), (0.0455, -L / 2 - 0.0005)], (0, 0, 0), plastic("#9c7a26"), 48)] + [lathe("滾筒管口", [(0.0455, s * (L / 2 + 0.0006)), (0.0505, s * (L / 2 + 0.0006))][::s], (0, 0, 0), plastic("#9c7a26"), 48) for s in (-1, 1)]
        return [put(group("泡棉滾筒", solid(out)), (0, 0, 0), 0, (90, 0))]
    return stamp("泡棉滾筒", f, at, turn)


@part("喝水的瓶子")
def bottle(p, at, turn, k):
    """三種：寶特瓶、半透明的搖搖杯、黑色保溫瓶"""
    t, at = p.get("tone", 0.45), (*at[:2], at[2] if len(at) > 2 else 0.0)
    a = (at[0], at[1], at[2] + 0.0008)
    if t > 0.6:
        def shaker():
            g, b = rooms.glass("搖搖杯", 0.35, (0.82, 0.84, 0.84)), M("黑塑膠")
            return [group("搖搖杯", solid([lathe("搖搖杯", [(0, 0.003), (0.032, 0.002), (0.034, 0.006), (0.041, 0.168), (0.0425, 0.17)], (0, 0, 0), g, 44), lathe("搖搖杯蓋", [(0.043, 0.158), (0.0445, 0.16), (0.0445, 0.186), (0.04, 0.192), (0.014, 0.194), (0, 0.194)], (0, 0, 0), b, 44), lathe("搖搖杯嘴", [(0.0125, 0.19), (0.0125, 0.215), (0.009, 0.219), (0, 0.219)], (0.02, 0, 0), b, 24), tube("搖搖杯提環", [(-0.03, 0, 0.19), (-0.045, 0, 0.225), (-0.02, 0, 0.24), (0.0, 0, 0.215), (-0.004, 0, 0.192)], 0.0035, b), lathe("搖搖杯裡的水", [(0, 0.005), (0.032, 0.005), (0.0368, 0.09), (0, 0.09)], (0, 0, 0), surface("乳清", "#a08b70", rough=(0.2, 0.4)), 36)]))]
        return stamp("搖搖杯", shaker, a, turn + 70)
    if t < 0.4:
        return stamp("黑保溫瓶", lambda: [group("黑保溫瓶", solid(desk.flask("#2f3235", 0.25, 0.037)))], a, turn + 30)
    return stamp("運動水壺", lambda: [group("寶特瓶", solid(desk.pet(0.45, 3, 0.225, "#6f7f8a")))], a, turn + 20)


@part("地上的手機")
def phone(p, at, turn, k):
    return stamp("地上的手機", lambda: cl.phone_flat(False), (at[0], at[1], 0.0006), turn)


@part("紙巾和噴瓶架")
def papers(p, at, turn, k):
    """擦器材的紙巾架：鐵柱、大捲紙巾、垂下來一截、噴瓶掛在旁邊的圈裡"""
    def f():
        b, pp = frame(), surface("大捲紙巾", "#bdb8aa", "Paper001", 0.15, detail=0.4, rough=(0.8, 0.95), dirt=0.08)
        out = [slab("紙巾架底", (0, 0, 0.007), (0.3, 0.3, 0.014), b, 0.02, 0.003), box("紙巾架柱", (0, 0.06, 0.5), (0.05, 0.05, 0.98), b, r=0.004), slab("紙巾架托盤", (0, -0.03, 0.868), (0.25, 0.22, 0.006), b, 0.03, 0.002)]
        out += [lathe("大捲紙巾", [(0.02, 0.872), (0.094, 0.872), (0.096, 0.875), (0.096, 1.07), (0.094, 1.074), (0.021, 1.074), (0.02, 1.06)], (0, -0.03, 0), pp, 64), rod("紙巾架桿", (0, -0.03, 0.87), (0, -0.03, 1.1), 0.008, M("不鏽鋼"), 14)]
        w = Wave(4, lo=0.5, hi=2)
        out.append(sheet("垂下來的紙巾", lambda u, v: (0.0962 * math.cos(-1.9 + 0.12 * v) + 0.004 * w(u + v) + 0.02 * v * v, -0.03 + 0.0962 * math.sin(-1.9 + 0.12 * v) - 0.012 * v + 0.006 * w(v * 2 + u), 1.07 - 0.195 * u - 0.24 * v), 8, 16, pp, 0.0004))
        out += [put(lathe("噴瓶圈", [(0.042, -0.006), (0.046, -0.006), (0.046, 0.006), (0.042, 0.006), (0.042, -0.006)], (0, 0, 0), b, 36), (0.115, 0.0, 0.62)), box("噴瓶圈座", (0.045, 0.045, 0.62), (0.09, 0.02, 0.012), b, r=0.002)]
        return [group("紙巾和噴瓶架", solid(out))]
    return stamp("紙巾和噴瓶架", f, at, turn) + stamp("擦器材的噴瓶", lambda: [group("噴瓶", solid(cl.spray()))], spot(at, turn, 0.115, 0.0, 0.52), turn + 35)


# ---------- 臥推、槓片 ----------
@part("臥推架")
def press(p, at, turn, k):
    """平的臥推椅，兩根立柱、槓鈴鉤、兩邊掛著備用槓片"""
    def f():
        b, s, st = frame(), silver(), M("鐵灰")
        out = [stand(o, (0, -0.1, 0.397), 0) for o in cushion_("臥推椅墊", 0.3, 1.2, 0.062, 21, 7)]
        out += [box("臥推椅樑", (0, -0.08, 0.345), (0.07, 1.1, 0.06), b, r=0.004), box("臥推椅腳", (0, -0.56, 0.18), (0.066, 0.07, 0.3), b, r=0.004), box("臥推椅腳座", (0, -0.6, 0.035), (0.5, 0.08, 0.05), b, r=0.004), box("臥推椅後腳", (0, 0.45, 0.18), (0.066, 0.07, 0.3), b, r=0.004), box("臥推架底樑", (0, 0.52, 0.05), (1.19, 0.086, 0.07), b, r=0.004)]
        for x in (-0.56, 0.56):
            q = 1 if x > 0 else -1
            out += [box("臥推架柱", (x, 0.52, 0.65), (0.075, 0.09, 1.18), b, r=0.004), box("臥推架腳", (x, 0.38, 0.035), (0.08, 0.66, 0.05), b, r=0.004), box("柱頂蓋", (x, 0.52, 1.243), (0.077, 0.092, 0.006), M("黑塑膠"), r=0.002)]
            for z in (1.0488, 0.82):                                # 上下兩個鉤：黃的塑膠墊。上面那個剛好頂著槓鈴的桿子（桿心 1.045、半徑 1.42 公分）
                out += [box("槓鈴鉤", (x, 0.46, z - 0.055), (0.05, 0.05, 0.07), b, r=0.003), box("槓鈴鉤", (x, 0.425, z - 0.024), (0.05, 0.075, 0.012), plastic("#9c7a26"), r=0.003), box("槓鈴鉤", (x, 0.39, z - 0.002), (0.05, 0.014, 0.05), b, r=0.004, tilt=(12, 0))]
            out += [rod("槓片桿", (x + q * 0.03, 0.62, 0.42), (x + q * 0.24, 0.62, 0.42), 0.0245, M("舊鍍鉻"), 24), box("槓片桿座", (x, 0.59, 0.42), (0.07, 0.07, 0.07), b, r=0.003)]
            out += [box("腳套", (x, y, 0.03), (0.09, 0.03, 0.062), M("橡膠黑"), r=0.005) for y in (0.06, 0.7)]
            out += [bolt((x, 0.4745, z), "-y") for z in (0.12, 0.18)]
        out += [box("腳套", (x, -0.6, 0.03), (0.03, 0.09, 0.062), M("橡膠黑"), r=0.005) for x in (-0.25, 0.25)]
        return [group("臥推架", solid(out))]
    out = stamp("臥推架", f, at, turn)
    for s, ax in ((-1, "-x"), (1, "x")):
        out += hang(plates((s * 0.6, 0.62, 0.42), ax, ((36, 28) if (k + (s > 0)) % 2 else (28, 28, 22)), 5 + k), at, turn, ax)
    return out


@part("架上的槓鈴")
def loaded(p, at, turn, k):
    """槓鈴，兩邊各兩片。臥推那支的扣子是黃的，深蹲架那支沒扣"""
    squat = at[2] > 1.2
    # 深蹲架離牆只有一公尺，用 15 公斤那種短一點的槓（2.01 公尺）。2.2 公尺的會插進牆裡
    out = stamp("短槓鈴" if squat else "槓鈴", (lambda: barbell(2.01)) if squat else barbell, at, turn, tilt=(at[1] * 40 % 360, 0))
    seq = (45, 36) if squat else ((36, 22), (45,))[int(at[1] > 3)]
    for s, ax in ((-1, "-x"), (1, "x")):
        items = plates((s * 0.6805, 0, 0), ax, seq, 11 + int(at[1] * 3) + s)
        out += hang(items, at, turn, ax)
        end = 0.6805 + sum(SIZES[q][1] + 0.0025 for q in seq) + 0.016
        if not squat or s > 0:
            out += stamp(("槓鈴扣", squat), lambda: collar("#2a2b2d" if squat else "#9c7a26"), spot(at, turn, s * end, 0, 0), turn + (180 if s < 0 else 0), tilt=(-30 if s < 0 else 24, 0))
    return out


@part("槓片架")
def platetree(p, at, turn, k):
    """樹狀槓片架：中間一根柱子、左右各三支桿子"""
    def f():
        b = frame()
        out = [box("槓片架底", (0, y, 0.035), (0.5, 0.07, 0.05), b, r=0.004) for y in (-0.2, 0.2)] + [box("槓片架底", (0, 0, 0.034), (0.075, 0.42, 0.048), b, r=0.004), box("槓片架柱", (0, 0, 0.63), (0.075, 0.075, 1.16), b, r=0.004), box("柱頂蓋", (0, 0, 1.213), (0.077, 0.077, 0.006), M("黑塑膠"), r=0.002)]
        out += [rod("槓片桿", (s * 0.036, 0, z), (s * 0.25, 0, z + 0.012), 0.0245, M("舊鍍鉻"), 24) for s in (-1, 1) for z in (0.345, 0.77, 1.1)] + [box("腳套", (x, y, 0.03), (0.03, 0.08, 0.062), M("橡膠黑"), r=0.005) for x in (-0.25, 0.25) for y in (-0.2, 0.2)]
        return [group("槓片架", solid(out))]
    out = stamp("槓片架", f, at, turn)
    for s, ax in ((-1, "-x"), (1, "x")):
        for z, seq in ((0.35, (45, 45, 45) if s < 0 else (45, 45)), (0.775, (36, 36) if s < 0 else (36, 36, 36)), (1.105, (28, 22, 22) if s < 0 else (22, 28))):
            out += hang(plates((s * 0.044, 0, z), ax, seq, int(z * 10) + s), at, turn, ax)
    return out


# ---------- 深蹲架、史密斯機 ----------
def upright(x, y, h, faces, w=0.08):
    """方柱：一排一排的洞，每 5 公分一個"""
    b, k = frame(), surface("洞裡面", "#070707", rough=(0.7, 0.9))
    zs = np.arange(0.2, h - 0.08, 0.05)
    out = [box("架子的柱子", (x, y, h / 2), (w, w, h), b, r=0.005), box("柱頂蓋", (x, y, h + 0.003), (w + 0.002, w + 0.002, 0.006), M("黑塑膠"), r=0.002)]
    for n in faces:
        s = -1 if n[0] == "-" else 1
        out.append(dots("柱子的洞", [(x + s * (w / 2 + 0.0004), y, z) if n[-1] == "x" else (x, y + s * (w / 2 + 0.0004), z) for z in zs], n, 0.0125, k))
    return out


@part("深蹲架")
def squat(p, at, turn, k):
    """深蹲架：四根打滿洞的柱子、上面一支引體向上的橫桿、兩支黃色安全桿、槓鈴鉤、後面掛槓片、兩條彈力帶"""
    def f():
        b, y_, c, wh = frame(), yellow(), M("舊鍍鉻"), plastic("#2a2a2b")
        out = []
        for x in (-0.6, 0.6):
            s = 1 if x > 0 else -1
            for y in (0, 0.95):
                out += upright(x, y, 2.34, ("-y", "y", "-x" if s > 0 else "x"))
                out += [box("柱腳鐵板", (x, y, 0.004), (0.16, 0.16, 0.008), b, r=0.002)] + [bolt((x + a * 0.06, y + e * 0.06, 0.008)) for a in (-1, 1) for e in (-1, 1)]
            out += [box("架子側樑", (x, 0.475, z), (0.075, 0.87, 0.075), b, r=0.004) for z in (0.06, 2.3)]
            # 安全桿：從柱子往前伸，上面一條黑膠墊；槓鈴鉤
            out += [box("安全桿", (x, -0.3, 0.655), (0.05, 0.56, 0.07), y_, r=0.004), box("安全桿墊", (x, -0.3, 0.695), (0.044, 0.55, 0.012), wh, r=0.003), box("安全桿擋", (x, -0.572, 0.7), (0.05, 0.014, 0.09), y_, r=0.004), box("安全桿座", (x, -0.03, 0.66), (0.1, 0.03, 0.16), y_, r=0.004), rod("安全插銷", (x - s * 0.05, 0.0, 0.7), (x + s * 0.09, 0.0, 0.7), 0.011, c, 18)]
            out += [box("槓鈴鉤座", (x, -0.05, 1.32), (0.096, 0.02, 0.16), b, r=0.003), box("槓鈴鉤", (x, -0.1, 1.332), (0.05, 0.1, 0.022), wh, r=0.004), box("槓鈴鉤", (x, -0.148, 1.355), (0.05, 0.014, 0.07), wh, r=0.004), box("槓鈴鉤座", (x + s * 0.052, 0, 1.32), (0.01, 0.1, 0.16), b, r=0.002), rod("槓鈴鉤插銷", (x - s * 0.045, 0, 1.36), (x + s * 0.066, 0, 1.36), 0.011, c, 18)]
            out += [rod("槓片桿", (x + s * 0.04, 0.95, z), (x + s * 0.27, 0.95, z + 0.01), 0.0245, c, 24) for z in (0.62, 1.14)]
        out += [box("架子橫樑", (0, y, 2.3), (1.12, 0.075, 0.075), b, r=0.004) for y in (0.95,)] + [box("架子橫樑", (0, 0.95, 0.06), (1.12, 0.075, 0.075), b, r=0.004), rod("引體向上桿", (-0.56, 0, 2.24), (0.56, 0, 2.24), 0.0165, steel(), 26), rod("引體向上桿滾花", (-0.42, 0, 2.24), (-0.12, 0, 2.24), 0.0169, knurl("x"), 26), rod("引體向上桿滾花", (0.12, 0, 2.24), (0.42, 0, 2.24), 0.0169, knurl("x"), 26), box("架子牌（留白）", (0, -0.006, 2.3), (1.12, 0.012, 0.075), b, r=0.002)]
        # 彈力帶：掛在後面的短桿上
        for i, (x, c_, L) in enumerate(((-0.3, "#1c1c1d", 0.86), (-0.22, "#8c7430", 0.78))):
            m = surface("彈力帶" + c_, c_, rough=(0.5, 0.7), dirt=0.3)
            w = (0.022, 0.014)[i]
            P = [(x + 0.028 * math.sin(q) * (1 + 0.6 * max(0, -math.cos(q))), 2.24 - 0.02 - L / 2 + L / 2 * math.cos(q)) for q in np.linspace(0, TAU, 60, endpoint=False)]
            out.append(loft("彈力帶", [[(a, 0.875, z) for a, z in P], [(a, 0.875 - w * 2, z) for a, z in P]], m, cap=(False, False), smooth=True, sharp=80))
            out[-1].modifiers.new("t", "SOLIDIFY").thickness = 0.0045
        out.append(rod("彈力帶掛桿", (-0.34, 0.912, 2.222), (-0.34, 0.80, 2.222), 0.008, c, 14))
        out.append(rod("彈力帶掛桿", (-0.18, 0.912, 2.222), (-0.18, 0.80, 2.222), 0.008, c, 14))
        return [group("深蹲架", solid(out))]
    out = stamp("深蹲架", f, at, turn)
    for s, ax in ((-1, "-x"), (1, "x")):
        for z, seq in ((0.625, (45, 45) if s < 0 else (45, 36)), (1.145, (36, 28) if s < 0 else (28,))):
            out += hang(plates((s * 0.65, 0.95, z), ax, seq, int(z * 7) + s), at, turn, ax)
    return out


@part("舉重台的木板")
def platform(p, at, turn, k):
    """舉重台：三片木板、旁邊鋁條，刮痕、鞋印、止滑粉"""
    w, d, h = p["size"]

    def chalk(N, v, c):
        n = N.math("MULTIPLY", N.ramp(N.noise(v, 3.2, 5, 0.7, 1.2), 0.52, 0.78), N.ramp(N.noise(v, 26, 4, 0.7), 0.35, 0.65))
        return N.mix(N.math("MULTIPLY", n, 0.4), c, (0.62, 0.6, 0.56))
    m = surface("舉重台木板", "#7d6549", "laminate_floor_02", 1.4, keep=0.1, detail=0.9, rough=(0.3, 0.5), bump=0.0002, dirt=0.4, scratch=("SurfaceImperfections005", 0.8, 0.6), smudge=("SurfaceImperfections016", 0.8, 0.4), extra=chalk, turn=math.pi / 2)
    x, y = at[0], at[1]
    return [box("舉重台的木板", (x + (i - 1) * w / 3, y, h / 2), (w / 3 - 0.001, d, h), m, r=0.0015) for i in range(3)] + [box("舉重台邊條", (x + s * (w / 2 + 0.008), y, h / 2), (0.014, d + 0.03, h + 0.002), M("鐵灰"), r=0.002) for s in (-1, 1)] + [box("舉重台邊條", (x, y - d / 2 - 0.008, h / 2), (w, 0.014, h + 0.002), M("鐵灰"), r=0.002)]


@part("史密斯機")
def smith(p, at, turn, k):
    """史密斯機：槓鈴卡在兩支導軌上，旁邊一排掛鉤用的圓柱，後面掛槓片"""
    def f():
        b, c, y_ = frame(), M("舊鍍鉻"), yellow()
        out = []
        for x in (-0.98, 0.98):
            s = 1 if x > 0 else -1
            out += [box("史密斯柱", (x, y, 1.1), (0.08, 0.08, 2.2), b, r=0.005) for y in (0.05, 0.62)] + [box("史密斯底樑", (x, 0.2, 0.05), (0.09, 1.1, 0.08), b, r=0.005), box("史密斯頂樑", (x, 0.335, 2.16), (0.078, 0.5, 0.078), b, r=0.004)]
            out += [rod("導軌", (s * 0.86, -0.05, 0.1), (s * 0.86, -0.05, 2.13), 0.0175, c, 28), box("導軌座", (s * 0.89, -0.03, 0.1), (0.14, 0.09, 0.05), b, r=0.004), box("導軌座", (s * 0.89, -0.01, 2.14), (0.14, 0.12, 0.05), b, r=0.004)]
            out += [rod("掛鉤柱", (x - s * 0.04, 0.012, z), (x - s * 0.04, -0.028, z), 0.011, c, 16) for z in np.arange(0.4, 2.0, 0.125)]
            out += [lathe("滑套", [(0.018, -0.055), (0.031, -0.055), (0.033, -0.05), (0.033, 0.05), (0.031, 0.055), (0.018, 0.055)], (s * 0.86, -0.05, 1.3), M("鐵灰"), 32, sharp=40), box("安全擋塊", (s * 0.86, -0.05, 0.62), (0.075, 0.075, 0.05), y_, r=0.005), box("槓鈴掛鉤", (s * 0.915, -0.035, 1.3), (0.012, 0.05, 0.1), b, r=0.003, tilt=(-14, 0))]
            out += [rod("槓片桿", (x + s * 0.0, 0.66, z), (x + s * 0.0, 0.8, z + 0.008), 0.0245, c, 24) for z in (0.55, 1.05)]
            out += [box("腳套", (x, y, 0.045), (0.1, 0.03, 0.092), M("橡膠黑"), r=0.005) for y in (-0.35, 0.75)]
        out += [box("史密斯橫樑", (0, y, 2.16), (1.88, 0.078, 0.078), b, r=0.004) for y in (0.05, 0.62)] + [box("史密斯橫樑", (0, 0.62, 0.05), (1.88, 0.07, 0.07), b, r=0.004)]
        st = steel()
        out += [rod("史密斯槓", (-1.0, -0.05, 1.3), (1.0, -0.05, 1.3), 0.0142, st, 26)] + [rod("史密斯槓滾花", (a, -0.05, 1.3), (e, -0.05, 1.3), 0.01455, knurl("x", 1.3), 26) for a, e in ((-0.7, -0.25), (0.25, 0.7))] + [rod("史密斯套筒", (s * 1.0, -0.05, 1.3), (s * 1.27, -0.05, 1.3), 0.0247, st, 30) for s in (-1, 1)] + [rod("史密斯擋環", (s * 1.0, -0.05, 1.3), (s * 1.022, -0.05, 1.3), 0.037, st, 30) for s in (-1, 1)]
        return [group("史密斯機", solid(out))]
    out = stamp("史密斯機", f, at, turn)
    for s, ax in ((-1, "-x"), (1, "x")):
        out += hang(plates((s * 1.0225, -0.05, 1.3), ax, (45, 28), 40 + s), at, turn, ax)
        for z, seq in ((0.555, (45, 45) if s > 0 else (45,)), (1.055, (28, 22) if s > 0 else (36,))):
            out += hang(plates((s * 0.98, 0.665, z), "y", seq, int(z * 9) + s), at, turn, "y")
    return out


# ---------- 壺鈴、直立架、跳箱 ----------
def kettlebell(R=0.095, c="#8c7430"):
    """壺鈴：平底、圓身、粗把手，把手根部一圈顏色"""
    m, w = surface("壺鈴鑄鐵", "#232324", "Plastic012A", 0.1, detail=0.4, rough=(0.5, 0.75), bump=0.0004, dirt=0.35, spots=0.15, scratch=("SurfaceImperfections005", 0.3, 0.5)), surface("壺鈴色圈 " + c, c, rough=(0.45, 0.65), dirt=0.35)
    P = [(0, 0), (R * 0.62, 0), (R * 0.68, 0.004)] + [(R * math.sin(q), R * 0.92 - R * math.cos(q)) for q in np.linspace(0.82, 2.55, 16)] + [(R * 0.35, R * 0.92 + R * 0.93), (0, R * 0.92 + R * 0.95)]
    z = R * 0.92
    H = [(-R * 0.62, 0, z + R * 0.62), (-R * 0.7, 0, z + R * 1.15), (-R * 0.52, 0, z + R * 1.62), (0, 0, z + R * 1.72), (R * 0.52, 0, z + R * 1.62), (R * 0.7, 0, z + R * 1.15), (R * 0.62, 0, z + R * 0.62)]
    out = [lathe("壺鈴", P, (0, 0, 0), m, 56, sharp=50), tube("壺鈴把手", H, R * 0.168, m)] + [tube("壺鈴色圈", [(s * R * 0.665, 0, z + R * 0.93), (s * R * 0.695, 0, z + R * 1.1)], R * 0.176, w) for s in (-1, 1)]
    return [group("壺鈴", solid(out))]


@part("壺鈴架")
def kettles(p, at, turn, k):
    def f():
        b = frame()
        out = [box("壺鈴架側片", (s * 0.55, y, 0.36), (0.05, 0.05, 0.72), b, r=0.004) for s in (-1, 1) for y in (-0.18, 0.18)] + [box("壺鈴架側片", (s * 0.55, 0, z), (0.048, 0.32, 0.045), b, r=0.003) for s in (-1, 1) for z in (0.03, 0.69)]
        out += [box("壺鈴架層板", (0, 0, z), (1.06, 0.38, 0.03), b, r=0.003) for z in (0.2, 0.62)] + [box("壺鈴架層板邊", (0, s * 0.188, z + 0.018), (1.06, 0.008, 0.045), b, r=0.002) for s in (-1, 1) for z in (0.2, 0.62)] + [box("壺鈴架膠墊", (0, 0, z + 0.017), (1.05, 0.36, 0.005), M("橡膠黑"), r=0.001) for z in (0.2, 0.62)]
        return [group("壺鈴架", solid(out))]
    out, g = stamp("壺鈴架", f, at, turn), random.Random(6)
    for z, R, cs in ((0.22, 0.094, ("#8c7430", "#8c8c88", "#7a2f26", "#8c7430", "#3f5a72")), (0.64, 0.074, ("#8c8c88", "#3f5a72", "#8c7430", "#7a2f26", "#8c8c88"))):
        for i, c in enumerate(cs):
            if z > 0.5 and i == 3:                                  # 被拿走一顆，在地上
                continue
            out += stamp(("壺鈴", R, c), lambda: kettlebell(R, c), spot(at, turn, -0.42 + 0.21 * i + g.uniform(-0.008, 0.008), g.uniform(-0.03, 0.03), z), turn + g.uniform(-25, 25))
    return out + stamp(("壺鈴", 0.074, "#7a2f26"), lambda: [], spot(at, turn, 0.72, -0.34, 0.0005), turn + 50)


@part("直立槓鈴架")
def barstand(p, at, turn, k):
    """插著四支槓鈴的矮架子"""
    def f():
        b, h = frame(), surface("洞裡面", "#070707", rough=(0.7, 0.9))
        out = [box("槓鈴架板", (0, 0, z), (0.42, 0.42, 0.012), b, r=0.002) for z in (0.02, 0.254)] + [box("槓鈴架柱", (x * 0.185, y * 0.185, 0.137), (0.04, 0.04, 0.222), b, r=0.003) for x in (-1, 1) for y in (-1, 1)]
        out += [lathe("槓鈴架管", [(0.029, 0.026), (0.034, 0.026), (0.034, 0.27), (0.029, 0.27)], (x * 0.12, y * 0.12, 0), M("鐵灰"), 28) for x in (-1, 0, 1) for y in (-1, 0, 1)] + [lathe("槓鈴架管底", [(0.03, 0.2), (0, 0.2)], (x * 0.12, y * 0.12, 0), h, 24) for x in (-1, 0, 1) for y in (-1, 0, 1)]
        out += [rod("槓鈴架腳墊", (x * 0.185, y * 0.185, 0), (x * 0.185, y * 0.185, 0.0145), 0.016, M("橡膠黑"), 16) for x in (-1, 1) for y in (-1, 1)]
        return [group("直立槓鈴架", solid(out))]
    out = stamp("直立槓鈴架", f, at, turn)
    for i, (x, y) in enumerate(((-0.12, -0.12), (0.12, -0.12), (-0.12, 0.12), (0.12, 0.12))):
        out += stamp("槓鈴", barbell, spot(at, turn, x, y, 1.128), i * 40, tilt=((1.0, -0.8, 0.6, -1.1)[i], 90 + (0.5, -0.7, 0.9, -0.4)[i]))
    return out


@part("跳箱")
def plyo(p, at, turn, k):
    """夾板跳箱：指接的角、提手洞、邊邊跳到磨圓"""
    w, d, h = p["size"] if p.get("size") else (0.75, 0.5, 0.5)

    def f():
        m = surface("跳箱夾板", "#a5835a", "plywood", 0.9, keep=0.2, detail=0.8, rough=(0.45, 0.65), dirt=0.35, scratch=("SurfaceImperfections005", 0.5, 0.5), smudge=("SurfaceImperfections016", 0.6, 0.3))
        e, k_ = surface("夾板斷面", "#7f5f3c", "oak_veneer_01", 0.25, rough=(0.6, 0.8), dirt=0.35), surface("洞裡面", "#070707")
        out = [box("跳箱", (0, 0, h / 2), (w, d, h), m, r=0.004)]
        # 指接：角上深淺交錯的一格一格
        for sx in (-1, 1):
            for sy in (-1, 1):
                for i in range(5):
                    z, q = h * (i + 0.5) / 5, h / 5
                    if i % 2:
                        out.append(box("指接", (sx * (w / 2 - 0.0085), sy * (d / 2 + 0.0002), z), (0.018, 0.0014, q - 0.001), e, r=0))
                    else:
                        out.append(box("指接", (sx * (w / 2 + 0.0002), sy * (d / 2 - 0.0085), z), (0.0014, 0.018, q - 0.001), e, r=0))
        for sy in (-1, 1):
            out += [box("指接", (-w / 2 + w * (i + 0.5) / 7, sy * (d / 2 - 0.0085), h + 0.0002), (w / 7 - 0.001, 0.018, 0.0014), e, r=0) for i in (1, 3, 5)] + [slab("提手洞", (0, sy * (d / 2 + 0.0006), h * 0.72), (0.13, 0.0014, 0.038), k_, 0.018, 0.0002, face="y")]
        for sx in (-1, 1):
            out += [box("指接", (sx * (w / 2 - 0.0085), -d / 2 + d * (i + 0.5) / 5, h + 0.0002), (0.018, d / 5 - 0.001, 0.0014), e, r=0) for i in (1, 3)] + [slab("提手洞", (sx * (w / 2 + 0.0006), 0, h * 0.72), (0.0014, 0.13, 0.038), k_, 0.018, 0.0002, face="x")]
        out += [lathe("跳箱螺絲", [(0.0045, 0), (0.004, 0.0004), (0, 0.0002)], (x, y, h + 0.0003), M("舊鍍鉻"), 12) for x in (-0.3, 0, 0.3) for y in (-d / 2 + 0.009, d / 2 - 0.009)]
        return [group("跳箱", solid(out))]
    return stamp("跳箱", f, at, turn)


def chalkdust():
    """止滑粉：白白的一層"""
    return surface("止滑粉", "#c4c0b6", rough=(0.85, 1.0), grain=4.0, soft=0.004)


@part("止滑粉的架子")
def chalkstand(p, at, turn, k):
    """止滑粉盆：鐵架、圓盆、裡面白粉和一塊粉塊，盆邊和底座都沾白"""
    def f():
        b, w = frame(), chalkdust()
        out = [slab("粉盆底座", (0, 0, 0.008), (0.26, 0.26, 0.016), b, 0.02, 0.003), rod("粉盆柱", (0, 0, 0.016), (0, 0, 0.72), 0.022, b, 24)]
        out += [lathe("粉盆", [(0.02, 0.7), (0.07, 0.71), (0.115, 0.76), (0.128, 0.86), (0.132, 0.875), (0.128, 0.878), (0.122, 0.862), (0.108, 0.768), (0.066, 0.722), (0, 0.72)], (0, 0, 0), b, 56), lathe("止滑粉", [(0.1115, 0.784), (0.09, 0.79), (0.05, 0.783), (0.02, 0.793), (0, 0.79)], (0, 0, 0), w, 48)]
        g = random.Random(8)
        out += [slab("止滑粉塊", (g.uniform(-0.05, 0.05), g.uniform(-0.05, 0.05), 0.8), (0.05, 0.035, 0.026), w, 0.006, 0.004, turn=g.uniform(0, 180), tilt=(g.uniform(-12, 12), g.uniform(-12, 12))) for _ in range(3)]
        out += [slab("撒出來的粉", (g.uniform(-0.1, 0.1), g.uniform(-0.1, 0.1), 0.0166), (g.uniform(0.02, 0.05), g.uniform(0.015, 0.04), 0.0012), w, 0.006, 0.0004, turn=g.uniform(0, 180)) for _ in range(7)]
        return [group("止滑粉的架子", solid(out))]
    return stamp("止滑粉的架子", f, (at[0], at[1], 0), turn)


# ---------- 牆上 ----------
def show_art(w=560, h=315):
    """電視畫面（留白）：沒有字、沒有人，只有斜斜的色塊和光"""
    y, x = np.mgrid[0:h, 0:w].astype(float)
    x, y = x / w, y / h
    a = np.zeros((h, w, 3)) + np.array([0.05, 0.06, 0.075])
    s = (x * 1.3 + y * 0.9)
    for c, k, v in (([0.6, 0.42, 0.08], 0.55, 0.1), ([0.2, 0.26, 0.33], 0.95, 0.24), ([0.75, 0.56, 0.16], 1.5, 0.05), ([0.13, 0.18, 0.24], 1.72, 0.16)):
        a += np.array(c) * (np.abs(s - k) < v)[..., None]
    a += np.array([0.5, 0.45, 0.35]) * np.exp(-((x - 0.72) ** 2 * 14 + (y - 0.3) ** 2 * 18))[..., None] * 0.7
    return soften(np.clip(a, 0, 1), 3)


@part("牆上電視")
def tv(p, at, turn, k):
    b = M("黑塑膠")
    s = litscreen("健身房電視畫面", show_art, {"L1": 2.2, "L2": 2.0, "L3": 0.0})
    out = [slab("牆上電視", (0, 0, 0), (0.98, 0.045, 0.57), b, 0.012, 0.004, face="y"), card("電視畫面（留白）", 0.95, 0.535, s, (0, -0.0235, 0.004)), box("電視壁掛", (0, 0.045, 0), (0.36, 0.05, 0.26), M("鐵灰"), r=0.004)]
    return [put(o, at, turn, (-4, 0)) for o in fuse("牆上電視", out)] + [kit.cable("電視線", [(at[0] + 0.3, at[1] + 0.03, at[2] - 0.2), (at[0] + 0.33, 8.385, at[2] - 0.42), (at[0] + 0.32, 8.388, at[2] - 0.75)], 0.004, M("黑線"), None, 0.012, 5, 4)] + stamp("插座板", fu.outlet, (at[0] + 0.32, 8.396, at[2] - 0.8), 0)


@part("牆上的使用規則（留白）")
def rules(p, at, turn, k):
    """使用規則牌（留白）：黑底、黃條、四格圖示，沒有字"""
    w, _, h = p["size"]

    def art():
        W, H = 960, 336
        a = np.ones((H, W, 3)) * rgb("#26272a")
        patch(a, 0, 0, W * 0.03, H, rgb("#a98420"))
        for i in range(4):
            x = W * (0.13 + 0.225 * i)
            disc(a, x + 40, H * 0.36, 46, rgb("#b7b3a7"))
            disc(a, x + 40, H * 0.36, 39, rgb("#26272a"))
            if i % 2:
                patch(a, x + 14, H * 0.36 - 5, x + 66, H * 0.36 + 5, rgb("#b7b3a7"))
                patch(a, x + 14, H * 0.36 - 20, x + 24, H * 0.36 + 20, rgb("#b7b3a7"), 3)
                patch(a, x + 56, H * 0.36 - 20, x + 66, H * 0.36 + 20, rgb("#b7b3a7"), 3)
            else:
                patch(a, x + 28, H * 0.36 - 24, x + 52, H * 0.36 + 24, rgb("#b7b3a7"), 6)
            for j in range(3):
                patch(a, x - 20, H * (0.64 + 0.09 * j), x + (100, 80, 60)[(i + j) % 3], H * (0.64 + 0.09 * j) + 8, rgb("#8f8c83"))
        return soften(a)
    m = inked("使用規則牌", art, "#d9d5c8", (0.2, 0.36), 0.2)
    out = fuse("使用規則牌", [card("使用規則（留白）", w - 0.004, h - 0.004, m, (0, -0.0062, 0)), box("使用規則板", (0, 0, 0), (w, 0.01, h), M("亮黑"), r=0.002)]) + [lathe("固定釘", [(0.011, 0), (0.011, 0.006), (0.008, 0.009), (0, 0.009)], (x, -0.006, z), M("不鏽鋼"), 20, tilt=(90, 0)) for x in (-w / 2 + 0.03, w / 2 - 0.03) for z in (-h / 2 + 0.03, h / 2 - 0.03)]
    return [put(group("使用規則牌釘", out[1:]), (at[0], 8.391, at[2]), 0), put(out[0], (at[0], 8.391, at[2]), 0)]


@part("牆上的黃色線條")
def stripe(p, at, turn, k):
    """牆上刷的黃線，繞著後面這面牆走，跟燈條一樣斜斜轉一個角"""
    w, _, h = p["size"]
    m = surface("牆上黃漆", "#a98420", "painted_plaster_wall", 1.6, keep=0.0, detail=0.5, rough=(0.45, 0.65), dirt=0.3, bump=0.0004)
    x, z, y = at[0], at[2], 8.3988
    q = h / 2
    V = [(x - w / 2, y, z - q), (x + w / 2, y, z - q), (x + w / 2 + h, y, z + q), (x - w / 2, y, z + q)]
    return [new("牆上的黃色線條", V, [(0, 1, 2, 3)], m)]


@part("沒有字的時鐘")
def clock(p, at, turn, k):
    return stamp("健身房時鐘", lambda: fu.clock(0.165, "#1f2022"), (at[0], 8.378, at[2]), 0)


@part("工業扇")
def fan(p, at, turn, k):
    """壁掛工業扇：黑鐵網、三片鋁葉、一層灰"""
    def f():
        b, al, d = surface("工業扇黑漆", "#1d1e20", rough=(0.42, 0.62), dirt=0.45, spots=0.2), surface("扇葉鋁", "#8d8f90", rough=(0.3, 0.5), metal=0.8, dirt=0.4), M("鐵灰")
        out = []
        R = 0.33
        for y, bulge in ((-0.2, 0.045), (-0.04, -0.03)):                # 前後兩片網
            for i, r in enumerate(np.linspace(0.06, R, 9)):
                yy = y - bulge * (1 - (r / R) ** 2)
                out.append(tube("扇網", [(r * math.cos(q), yy, r * math.sin(q)) for q in np.linspace(0, TAU, 48, endpoint=False)], 0.0028 if r < R - 0.01 else 0.006, b, cyclic=True))
            out += [tube("扇網", [(r * math.cos(q), y - bulge * (1 - (r / R) ** 2), r * math.sin(q)) for r in np.linspace(0.05, R, 6)], 0.0024, b) for q in np.linspace(0, TAU, 28, endpoint=False)]
        out += [tube("扇網框", [(R * math.cos(q), y, R * math.sin(q)) for q in np.linspace(0, TAU, 60, endpoint=False)], 0.0075, b, cyclic=True) for y in (-0.2, -0.12, -0.04)]
        for i in range(3):
            q0 = TAU * i / 3 + 0.4
            o = sheet("扇葉", lambda u, v: ((0.05 + 0.235 * u) * math.cos(q0 + (v - 0.5) * (0.9 + 0.55 * u)), -0.12 + (v - 0.5) * 0.075 * (1.1 - 0.35 * u) + 0.01 * math.sin(math.pi * v), (0.05 + 0.235 * u) * math.sin(q0 + (v - 0.5) * (0.9 + 0.55 * u))), 14, 12, al, 0.0016)
            out.append(o)
        out += [lathe("扇葉軸", [(0, 0), (0.05, 0), (0.055, 0.006), (0.055, 0.06), (0.04, 0.072), (0, 0.075)], (0, -0.085, 0), d, 36, tilt=(90, 0)), lathe("扇馬達", [(0, 0), (0.07, 0), (0.075, 0.006), (0.075, 0.12), (0.06, 0.135), (0, 0.135)], (0, 0.085, 0), b, 40, tilt=(90, 0)), box("扇架", (0, 0.03, -0.11), (0.05, 0.05, 0.2), b, r=0.004), box("扇牆座", (0, 0.092, -0.14), (0.14, 0.012, 0.24), b, r=0.003), strut("扇架", (0, 0.085, -0.22), (0, 0.03, -0.12), 0.04, 0.03, b)]
        return [group("工業扇", solid(out))]
    return stamp("工業扇", f, at, turn, tilt=(9, 0)) + [kit.cable("工業扇線", [spot(at, turn, 0.05, 0.06, 0.1), spot(at, turn, 0.12, 0.088, 0.24), spot(at, turn, 0.14, 0.092, 3.29 - at[2])], 0.0035, M("黑線"), None, 0.008, 5, 9)]


# ---------- 天花板 ----------
@part("長條燈")
def linear(p, at, turn, k):
    """吊著的 LED 長條燈：黑鋁殼、下面一條霧白的光、兩條細鋼索"""
    def f():
        b = surface("燈殼黑", "#1b1b1c", rough=(0.35, 0.5), metal=0.4, dirt=0.25)
        return [group("長條燈", [box("長條燈", (0, 0, 0.002), (0.07, 2.6, 0.056), b, r=0.002)] + [rod("長條燈鋼索", (0, y, 0.03), (0, y, 3.299 - at[2]), 0.0014, M("不鏽鋼"), 8) for y in (-1.1, 1.1)] + [rod("鋼索座", (0, y, 0.03), (0, y, 0.042), 0.008, M("不鏽鋼"), 14) for y in (-1.1, 1.1)] + [kit.cable("長條燈線", [(0.01, 1.12, 0.03), (0.02, 1.13, 0.2), (0.0, 1.12, 3.29 - at[2])], 0.0025, M("黑線"), None, 0.01, 4, 3)])]
    g = lit("長條燈的光" + "".join(p.get("on", [])), kelvin(4300), on(p, 30.0))
    q, e = 0.0225, 1.285
    return stamp("長條燈", f, at, turn) + stamp(("長條燈的光", g.name), lambda: [new("長條燈的光", [(-q, -e, -0.0265), (q, -e, -0.0265), (q, e, -0.0265), (-q, e, -0.0265)], [(3, 2, 1, 0)], g)], at, turn)


@part("天花板的風管")
def duct(p, at, turn, k):
    """方風管：刷黑、一節一節的法蘭、出風口"""
    (x, y, z), (w, d, h) = at, p["size"]
    m = surface("黑風管", "#252627", rough=(0.45, 0.65), metal=0.3, dirt=0.4, spots=0.2)
    n = 7
    out = [box("天花板的風管", (x, y, z), (w, d, h), m, r=0.004)] + [box("風管法蘭", (x, y - d / 2 + d * i / n, z), (w + 0.05, 0.03, h + 0.05), m, r=0.002) for i in range(1, n)]
    out += [strut("風管折痕", (x - w / 2 - 0.0012, y - d / 2 + d * i / n + 0.05, z - h / 2 + 0.02), (x - w / 2 - 0.0012, y - d / 2 + d * (i + 1) / n - 0.05, z + h / 2 - 0.02), 0.002, 0.006, m, 0) for i in range(n)]
    for i in (1, 3, 5):                                              # 底下的出風口
        yy = y - d / 2 + d * (i + 0.5) / n
        out += [box("出風口", (x, yy, z - h / 2 - 0.006), (0.34, 0.5, 0.012), M("鐵灰"), r=0.002)] + [box("出風口葉片", (x, yy - 0.21 + 0.035 * j, z - h / 2 - 0.014), (0.31, 0.024, 0.002), M("鐵灰"), r=0, tilt=(35, 0)) for j in range(13)]
    return out + [rod("風管吊桿", (x + s * (w / 2 + 0.04), y - d / 2 + d * (i + 0.5) / 4, z - h / 2 - 0.02), (x + s * (w / 2 + 0.04), y - d / 2 + d * (i + 0.5) / 4, 3.299), 0.005, M("鐵灰"), 10) for s in (-1, 1) for i in range(4)] + [box("風管吊架", (x, y - d / 2 + d * (i + 0.5) / 4, z - h / 2 - 0.022), (w + 0.12, 0.03, 0.02), M("鐵灰"), r=0.002) for i in range(4)]


@part("監視器")
def domecam(p, at, turn, k):
    out = bank.dome(p, at, turn, k)
    for o in out:
        o.location.z = 3.298
    return out


@part("員工置物櫃")
def halllockers(p, at, turn, k):
    return stamp("走道置物櫃", lambda: fu.lockers(9, 0.9, 0.43, 1.8, ("#5d6163", "#5d6163", "#8c7430"), 3, 3), at, turn)


@part("走道的海報（留白）")
def hallposter(p, at, turn, k):
    """走道的大海報（留白）：黑底、黃的斜塊，沒有字也沒有人"""
    w, _, h = p["size"]

    def art():
        W, H = 540, 750
        y, x = np.mgrid[0:H, 0:W].astype(float)
        a = np.ones((H, W, 3)) * rgb("#242528")
        s = x / W + y / H * 0.6
        a[(s > 0.75) & (s < 0.95)] = rgb("#a98420")
        a[(s > 1.0) & (s < 1.05)] = rgb("#b7b3a7")
        patch(a, W * 0.08, H * 0.86, W * 0.6, H * 0.885, rgb("#b7b3a7"))
        patch(a, W * 0.08, H * 0.905, W * 0.45, H * 0.92, rgb("#8f8c83"))
        return soften(a)
    m = inked("走道海報", art, "#d9d5c8", (0.3, 0.5), 0.12)
    out = [card("海報（留白）", w - 0.05, h - 0.05, m, (0, -0.004, 0))] + [box("海報框", (0, 0, s * (h / 2 - 0.0125)), (w, 0.022, 0.025), M("鋁"), r=0.002) for s in (-1, 1)] + [box("海報框", (s * (w / 2 - 0.0125), 0, 0), (0.025, 0.022, h - 0.05), M("鋁"), r=0.002) for s in (-1, 1)]
    return [put(o, (at[0], -2.388, at[2]), 180) for o in fuse("走道的海報（留白）", out)]


# ---------- 尺寸表沒寫的小東西 ----------
def powder(name="地上的粉"):
    """地上的止滑粉：薄薄一層，中間多一點、往外散掉，細看是一顆一顆的。貼圖座標的橫向是離中心多遠"""
    if name in kit.MATS:
        return kit.MATS[name]

    def thin(N, v):
        far = N.add("ShaderNodeSeparateXYZ")
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], far.inputs[0])
        lump = N.math("MULTIPLY", N.ramp(far.outputs[0], 1.0, 0.15), N.ramp(N.noise(v, 6.0, 1, 0.5), 0.34, 0.68))
        return N.math("MULTIPLY", N.math("MULTIPLY", lump, N.ramp(N.noise(v, 190.0, 4, 0.7), 0.4, 0.66)), 0.62)
    return surface(name, "#a8a49a", rough=(0.9, 1.0), alpha=thin)


def ropes(at):
    """牆上一條鐵片、五個掛鉤：三條跳繩折起來掛著，把手垂在下面；一條細的彈力帶"""
    x, y, z = at
    st, out, g = M("舊鍍鉻"), [slab("掛鉤板", (x + 0.004, y, z), (0.006, 0.62, 0.045), M("鐵灰"), 0.004, 0.001, face="x")], random.Random(3)
    hooks = [y - 0.25 + 0.125 * i for i in range(5)]
    for h in hooks:
        out += [tube("掛鉤", [(x + 0.006, h, z + 0.004), (x + 0.036, h, z - 0.002), (x + 0.046, h, z + 0.012), (x + 0.046, h, z + 0.03)], 0.003, st)]
    for h, c, grip, n in ((hooks[0], "黑線", "#8c7430", 2), (hooks[1], "黑線", "#2c2e31", 3), (hooks[3], "白線", "#5a6a72", 2)):
        for i in range(n):                                                                   # 一條跳繩折成幾折
            a, low = 0.02 + 0.012 * i + g.uniform(0, 0.01), 0.42 + 0.035 * i + g.uniform(-0.02, 0.02)
            out.append(tube("跳繩", [(x + 0.03 + 0.004 * i, h - a * math.sin(q), z + 0.006 - low * (1 - math.cos(q)) / 2) for q in np.linspace(0, TAU, 26, endpoint=False)], 0.0024, M(c), cyclic=True))
        for s in (-1, 1):
            yy, top = h + s * 0.017 + g.uniform(-0.004, 0.004), z - 0.36 - g.uniform(0, 0.05)
            # 把手垂在繩圈前面。跟繩圈擺在同一層的話，繩子會從把手中間穿過去
            out += [tube("跳繩", [(x + 0.0405, h + s * 0.004, z + 0.008), (x + 0.047, h + s * 0.012, z - 0.12), (x + 0.053, yy, top)], 0.0024, M(c)), rod("跳繩把手", (x + 0.053, yy, top + 0.01), (x + 0.052, yy + s * 0.004, top - 0.13), 0.0115, plastic(grip), 18, r2=0.0095)]
    out.append(tube("細彈力帶", [(x + 0.026, hooks[4] - 0.045 * math.sin(q), z + 0.006 - 0.52 * (1 - math.cos(q)) / 2) for q in np.linspace(0, TAU, 30, endpoint=False)], 0.0055, surface("彈力帶灰", "#5c4a3a", rough=(0.5, 0.7), dirt=0.2), cyclic=True))
    return out


def scuffs(x, y, z, w, h, seed):
    """牆上被槓片蹭到的黑印：一道一道短短的弧，邊是散的，底下一層淡淡的灰。
    不要用一整塊長方形貼一張花紋：邊會是直的，遠遠就看得出來是貼上去的"""
    g = random.Random(seed)

    def worn(k, grit, edge):
        def f(N, v):
            q = N.add("ShaderNodeSeparateXYZ")
            N.link(N.add("ShaderNodeTexCoord").outputs["UV"], q.inputs[0])
            tent = lambda a: N.math("SUBTRACT", 1.0, N.math("ABSOLUTE", N.math("SUBTRACT", N.math("MULTIPLY", a, 2.0), 1.0)))
            core = N.math("MULTIPLY", N.ramp(tent(q.outputs[0]), 0.0, edge), N.ramp(tent(q.outputs[1]), 0.0, 0.95))
            return N.math("MULTIPLY", N.math("MULTIPLY", core, N.ramp(N.noise(v, grit, 4, 0.7), 0.3, 0.64)), k)
        return f
    deep, pale, haze = surface("撞痕深", "#232324", rough=(0.55, 0.75), alpha=worn(0.62, 130.0, 0.5)), surface("撞痕淺", "#3c3b39", rough=(0.6, 0.8), alpha=worn(0.34, 90.0, 0.8)), surface("撞痕灰", "#6a655b", rough=(0.7, 0.9), alpha=worn(0.2, 9.0, 1.0))
    quad = lambda c, s: [(y + a * w, z + b * h) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
    out = [new("撞痕", [(x - 0.0007, a, b) for a, b in quad(0, 0)][::-1], [(0, 1, 2, 3)], haze, uv=[(0, 1), (1, 1), (1, 0), (0, 0)])]
    nx, nz, n = max(2, round(w / 0.17)), max(2, round(h / 0.13)), 8
    for i in range(nx):
        for j in range(nz):
            if g.random() < 0.18:
                continue
            L, W, R, a0 = g.uniform(0.05, 0.13), g.uniform(0.006, 0.017), g.uniform(0.17, 0.225), g.uniform(-0.6, 0.9)
            cy, cz = y + w * (i + 0.5) / nx + g.uniform(-0.02, 0.02), z + h * (j + 0.5) / nz + g.uniform(-0.018, 0.018)
            V = []
            for e in range(n + 1):
                q = a0 + (e / n - 0.5) * L / R
                for s in (-1, 1):
                    V.append((x, cy + (R + s * W / 2) * math.sin(q) - R * math.sin(a0), cz + (R + s * W / 2) * math.cos(q) - R * math.cos(a0)))
            out.append(new("撞痕", V, [(2 * e, 2 * e + 2, 2 * e + 3, 2 * e + 1) for e in range(n)], g.choice((deep, pale, pale)), uv=[(e / n, s) for e in range(n + 1) for s in (0, 1)]))
    return out


def loose61(S):
    """粉、散落的槓片和扣子、鏡子上的貼紙、水管和灑水頭、喇叭、插座、門口的斜坡"""
    out, g = [], random.Random(5)
    b = surface("水管黑", "#232324", rough=(0.45, 0.6), dirt=0.3)
    # 止滑粉灑在粉盆和舉重台旁邊
    for i, (x, y, r) in enumerate(((1.42, 6.42, 0.34), (1.62, 6.1, 0.24), (2.2, 5.52, 0.28), (1.2, 6.8, 0.2))):
        n = 28
        a = Wave(30 + i, lo=1, hi=5)
        out.append(new("地上的粉", [(x, y, 0.0016 + 0.0003 * i)] + [(x + r * (1 + 0.3 * a(j / n)) * math.cos(TAU * j / n), y + r * (0.7 + 0.2 * a(j / n + 0.3)) * math.sin(TAU * j / n), 0.0016 + 0.0003 * i) for j in range(n)], [(0, j + 1, (j + 1) % n + 1) for j in range(n)], powder(), uv=[(0, 0)] + [(1, 0)] * n))
    # 靠在深蹲架旁邊的槓片、掉在地上的扣子
    R, t, c = SIZES[36]
    out += stamp("地上的槓片", lambda: [turned(plate(R, t, c), 20, "x")], (1.62, 7.42, R - 0.004), 0, tilt=(0, -9)) + stamp("地上的小槓片", lambda: plate(0.11, 0.03), (0.98, 4.28, 0.0155), 30) + stamp("地上的小槓片", lambda: [], (1.03, 4.17, 0.0155 + 0.0305), 75)
    out += stamp(("槓鈴扣", True), lambda: collar("#2a2b2d"), (1.52, 7.02, 0.0385), 60, tilt=(130, 0)) + stamp(("槓鈴扣", False), lambda: collar("#9c7a26"), (2.86, 2.62, 0.0385), 20, tilt=(150, 0))
    # 鏡子上的小貼紙（留白）、牆上的公告（留白）
    st = surface("鏡子貼紙", "#a98420", rough=(0.4, 0.6), dirt=0.2)
    out += [box("鏡子貼紙（留白）", (-3.3882, 0.72, 1.62), (0.0008, 0.17, 0.11), st, r=0, tilt=(1.5, 0)), box("鏡子貼紙（留白）", (-3.3882, 5.52, 1.55), (0.0008, 0.12, 0.12), desk.paper(None, "#c4c0b4", 6), r=0, tilt=(-2, 0))]
    out += [put(o, (3.3975, 0.42, 1.55), -90, (0, 0.8)) for o in goods.poster(0.3, 0.42, "注意", "#a98420", 41, True)]
    # 天花板：消防水管、灑水頭、線槽、喇叭
    out += [rod("消防水管", (x, 0.1, 3.05), (x, 8.3, 3.05), 0.024, b, 18) for x in (-2.75,)] + [rod("消防水管", (-3.3, 4.6, 3.05), (0.6, 4.6, 3.05), 0.016, b, 16)]
    for x, y in ((-2.75, 1.4), (-2.75, 4.0), (-2.75, 7.6), (-0.6, 4.6)):
        out += [rod("灑水頭管", (x, y, 3.05), (x, y, 2.98), 0.01, b, 12)] + stamp("灑水頭", office.sprinkler, (x, y, 2.98))
    out += [box("線槽", (-0.95, 4.2, 3.2), (0.2, 8.2, 0.05), b, r=0.003)] + [rod("線槽吊桿", (-0.95 + s * 0.11, y, 3.18), (-0.95 + s * 0.11, y, 3.299), 0.004, b, 8) for s in (-1, 1) for y in (0.8, 2.6, 4.6, 6.4, 8.0)]
    sp = surface("喇叭黑", "#1c1c1d", rough=(0.5, 0.7), dirt=0.3)
    out += [o for x, y, t_ in ((-3.22, 6.35, 60), (3.2, 7.9, -50)) for o in stamp("壁掛喇叭", lambda: [group("壁掛喇叭", [slab("壁掛喇叭", (0, 0, 0), (0.17, 0.15, 0.26), sp, 0.02, 0.006, tilt=(-10, 0)), box("喇叭網", (0, -0.078, -0.01), (0.15, 0.003, 0.235), surface("喇叭網", "#2f2e2c", rough=(0.5, 0.7), dirt=0.2), r=0.001, tilt=(-10, 0))])], (x, y, 2.62), t_)]
    for x, y, t_, s in ((-3.22, 6.35, 60, -1), (3.2, 7.9, -50, 1)):   # 喇叭不會自己浮著：背後一支短桿接到牆上的鐵座
        bx, by = x - 0.06 * math.sin(math.radians(t_)), y + 0.06 * math.cos(math.radians(t_))
        out += [rod("喇叭架", (bx, by, 2.62), (s * 3.396, by, 2.62), 0.011, sp, 16), box("喇叭架座", (s * 3.394, by, 2.62), (0.009, 0.075, 0.1), sp, r=0.002)]
    # 開關、插座
    out += stamp("插座板", fu.outlet, (3.396, 3.86, 0.42), -90) + stamp("插座板", fu.outlet, (-3.396, 6.05, 0.42), 90) + stamp("插座板", fu.outlet, (0.62, 8.396, 0.42), 0)
    # 跳箱後面的牆：一排掛鉤，掛著跳繩和彈力帶；旁邊一張貼歪的告示（留白）
    out += ropes((-3.398, 7.02, 1.86)) + [put(o, (-3.3975, 6.32, 1.6), 90, (0, -1.4)) for o in goods.poster(0.21, 0.297, "價目", "#8c7430", 43, True)]
    # 牆上被槓片撞到的黑印
    out += [o for i, (y, z, w, h) in enumerate(((1.2, 0.68, 0.5, 0.36), (3.98, 0.64, 0.58, 0.4), (2.7, 0.5, 0.6, 0.3))) for o in scuffs(3.3988, y, z, w, h, 61 + i)]
    return out


DO["SET61"]["最後"] = [loose61]

SHELL = {"SET61": gym_shell}
SKY = {"SET61": {"L1": dict(az=104, el=52), "L2": dict(sky=(0.30, 0.34, 0.6), power=0.06, sunp=0), "L3": dict(sky=(0.36, 0.38, 0.5), power=0.02, sunp=0)}}
