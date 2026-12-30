"""家具和設備：課桌椅、書包、置物櫃、掃具櫃、窗簾、電扇、冷氣、投影機、公佈欄。學校、銀行、辦公室共用。
跟灰模同一套規矩：做在原點、底貼地；家具的背靠 +y、正面朝 -y；椅子反過來，椅背在 -y、人朝 +y 坐。"""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import desk
import kit
import rooms
import things
from desk import bent
from kit import Nodes, box, group, lathe, lin, loft, new, put, rod, slab, surface, tube
from rooms import join, stamp
from things import M, TAU, Wave, cloth_mat, plastic, sheet, strands


# ---------- 小工具 ----------
def ribbon(name, pts, side, w, t, mat, res=5):
    """扁扁的帶子（書包背帶、手提帶）：pts 經過的點，side 帶子的寬往哪個方向（一個方向，或每個點一個）"""
    P = [Vector(p) for p in pts]
    S = [Vector(s) for s in side] if isinstance(side[0], (tuple, list, Vector)) else [Vector(side)] * len(P)
    C = []
    for i in range(len(P) - 1):                                  # 順一點
        a, b, c, d = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for k in range(res):
            u = k / res
            q = 0.5 * ((2 * b) + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
            C.append((q, S[i].lerp(S[i + 1], u)))
    C.append((P[-1], S[-1]))
    rows = []
    for i, (q, s) in enumerate(C):
        d = (C[min(i + 1, len(C) - 1)][0] - C[max(i - 1, 0)][0]).normalized()
        s = (s - d * s.dot(d)).normalized()
        n = d.cross(s)
        rows.append([tuple(q + s * (w / 2 * a) + n * (t / 2 * b)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    return loft(name, rows, mat, sharp=50)


def panel(name, w, d, corner, z, mat, t=0.012, n=22, edge=None, flip=None):
    """圓角的彎板子（椅面、椅背）。z(x, y) 是彎的形狀"""
    V, uv = [], []
    for j in range(n + 1):
        v = -1 + 2 * j / n
        y = v * d / 2
        e = max(0.0, abs(y) - (d / 2 - corner))
        half = w / 2 - corner + math.sqrt(max(0.0, corner * corner - e * e))
        for i in range(n + 1):
            x = (-1 + 2 * i / n) * half
            p = (x, y, z(x, y))
            V.append(flip(p) if flip else p)
            uv.append((x, y))
    F = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    o = new(name, V, F, mat, True, uv=np.array(uv), sharp=180)
    s = o.modifiers.new("t", "SOLIDIFY")
    s.thickness, s.offset = t, 0
    if edge:
        o.data.materials.append(edge)
        s.material_offset_rim = 1
    return o


def curtain_mat(name, color, through=0.45, stripe=None):
    """窗簾布：擋光但透一點亮"""
    if name in kit.MATS:
        return kit.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    kit.MATS[name] = m
    N = Nodes(t)
    out = N.add("ShaderNodeOutputMaterial")
    df, tl, mx = N.add("ShaderNodeBsdfDiffuse"), N.add("ShaderNodeBsdfTranslucent"), N.add("ShaderNodeMixShader")
    v = N.add("ShaderNodeTexCoord").outputs["Object"]
    c = N.mix(N.ramp(N.noise(v, 2.2, 4, 0.6), 0.35, 0.75, 0.0, 0.3), lin(color), tuple(q * 0.72 for q in lin(color)))
    weave = N.ramp(N.noise(v, 420, 2, 0.6), 0.25, 0.75, 0.86, 1.06)
    g = N.add("ShaderNodeCombineColor")
    for i in range(3):
        N.link(weave, g.inputs[i])
    c = N.mix(1.0, c, g.outputs[0], "MULTIPLY")
    N.link(c, df.inputs[0])
    N.link(c, tl.inputs[0])
    mx.inputs[0].default_value = through
    N.link(df.outputs[0], mx.inputs[1])
    N.link(tl.outputs[0], mx.inputs[2])
    N.link(mx.outputs[0], out.inputs[0])
    return m


def drape(w, h, folds, depth=0.05, mat=None, tie=None, seed=1, squeeze=0.55, name="窗簾", low=1.0):
    """垂下來的窗簾：沿著 y 走，原點在中心。tie 是離上緣多遠綁起來，squeeze 綁起來剩多寬"""
    g = random.Random(seed)
    a, b, c = Wave(seed, lo=0.5, hi=2.0), Wave(seed + 1, lo=0.5, hi=1.6), Wave(seed + 2, lo=1.0, hi=3.0)
    n = folds * 14

    def f(u, v):
        z = h / 2 - v * h
        k = 1.0
        if tie:
            t = v * h / tie
            k = 1 - (1 - squeeze) * (math.sin(math.pi / 2 * min(1, t)) ** 2.2 if t <= 1 else max(0.0, 1 - ((v * h - tie) / (h - tie)) ** 0.7 * 0.62))
        q = u * folds * TAU + 0.9 * a(u * 1.3) + 0.35 * v * c(u * 3)
        dp = depth * (0.75 + 0.35 * b(u * 2 + v * 0.4)) * (0.55 + 0.45 * k) * (0.45 + 0.55 * min(1, v * 9))
        x = dp * math.sin(q) + 0.012 * a(v * 2 + u)
        y = (u - 0.5) * w * k + 0.25 * dp * math.sin(2 * q) + 0.01 * b(v * 1.5)
        return x, y, z + (0.006 * math.sin(q * 0.5) if v > 0.97 else 0)
    out = [sheet(name, f, n, 46, mat, 0.0)]
    if tie:
        ww = w * squeeze / 2 + 0.012
        rows = [[(0.055 * math.cos(q) * (1 + 0.08 * math.sin(3 * q)), ww * math.sin(q), h / 2 - tie + z + 0.012 * math.sin(q)) for q in np.linspace(0, TAU, 40, endpoint=False)] for z in (-0.024, 0.0, 0.024)]
        o = loft(name + "綁帶", rows, mat, cap=(False, False), sharp=180)
        o.modifiers.new("t", "SOLIDIFY").thickness = 0.003
        out.append(o)
    return out


def scratch_ink(k=0.3, scale=0.45, seed=0.0):
    """課桌上刻的、畫的亂線。只有線條，沒有字"""
    def f(N, vec, c):
        q = N.pic(vec, kit.image("GraffitiSet001", "Opacity"), scale, 0.41 + seed, 0.0)
        m = N.math("MULTIPLY", N.ramp(q, 0.3, 0.75), N.ramp(N.noise(vec, 5.0, 3), 0.52, 0.64))
        c = N.mix(N.math("MULTIPLY", m, k), c, (0.09, 0.09, 0.11))
        s = things.sep(N, vec)
        pencil = N.ramp(N.noise(vec, 9, 4, 0.6), 0.5, 0.75)         # 鉛筆的灰、手蹭過的髒
        return N.mix(N.math("MULTIPLY", pencil, 0.2), c, (0.2, 0.19, 0.18))
    return f


# ---------- 課桌椅 ----------
def desk_frame():
    return surface("課桌鐵管", "#7d9691", "Plastic012A", 0.12, detail=0.25, rough=(0.3, 0.48), bump=0.00012, dirt=0.22, low=0.55, spots=0.45, scratch=("Scratches002", 0.35, 0.4))


def desktop():
    return surface("課桌板", "#b69a6e", "ash_veneer", 0.7, keep=0.25, detail=0.9, rough=(0.24, 0.42), dirt=0.28, smudge=("Fingerprints003", 0.4, 0.4), scratch=("SurfaceImperfections005", 0.45, 0.35), extra=scratch_ink(0.5))


def schooldesk():
    """學生桌：鐵管腳、木紋板、桌面下的抽屜（開口朝學生）、掛書包的鉤子"""
    fr, top, rim = desk_frame(), desktop(), surface("課桌封邊", "#3d3a35", rough=(0.4, 0.55), dirt=0.25, scratch=("Scratches002", 0.3, 0.3))
    k = M("橡膠黑")
    out = [slab("學生桌", (0, 0, 0.74), (0.602, 0.402, 0.0205), rim, 0.02, 0.003), slab("學生桌", (0, 0, 0.74), (0.5985, 0.3985, 0.0222), top, 0.019, 0.0014)]
    tray = [box("抽屜", (0, 0.012, 0.6205), (0.52, 0.33, 0.0016), fr, r=0.0004, seg=1), box("抽屜", (0, 0.176, 0.674), (0.52, 0.0016, 0.107), fr, r=0.0004, seg=1)]
    tray += [box("抽屜", (s * 0.2592, 0.012, 0.674), (0.0016, 0.33, 0.107), fr, r=0.0004, seg=1) for s in (-1, 1)]
    tray.append(rod("抽屜", (-0.26, -0.153, 0.622), (0.26, -0.153, 0.622), 0.0036, fr, 12))
    out += tray
    for s in (-1, 1):
        x = s * 0.272
        out.append(bent("桌腳", [(x, -0.162, 0.012), (x, -0.162, 0.716), (x, 0.162, 0.716), (x, 0.162, 0.012)], 0.0125, fr, 0.04))
        out.append(rod("桌腳", (x, -0.162, 0.1), (x, 0.162, 0.1), 0.0105, fr, 16))
        out += [lathe("桌腳套", [(0, 0), (0.0155, 0), (0.0165, 0.004), (0.0152, 0.032), (0.0128, 0.034)], (x, y, 0), k, 20) for y in (-0.162, 0.162)]
        out.append(tube("書包鉤", [(x + s * 0.012, 0.02, 0.672), (x + s * 0.045, 0.02, 0.668), (x + s * 0.058, 0.02, 0.678), (x + s * 0.058, 0.02, 0.695)], 0.0032, M("舊鍍鉻")))
    out.append(rod("桌腳", (-0.272, 0.162, 0.36), (0.272, 0.162, 0.36), 0.0105, fr, 16))
    return [join("學生桌", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


def stuffed(seed=1):
    """塞在抽屜裡的東西：課本、講義、揉掉的紙、便當袋"""
    g = random.Random(seed)
    out, x = [], -0.24
    z0 = 0.6215
    while x < 0.2:
        w = g.uniform(0.16, 0.21)
        if x + w > 0.255:
            break
        z = z0
        for i in range(g.randint(2, 5)):
            h = g.uniform(0.006, 0.02)
            if z + h > z0 + 0.09:
                break
            b = group("抽屜裡的書", desk.book(w, 0.25, h, g.choice(desk.BOOK), seed * 9 + i))
            put(b, (x + w / 2 + g.uniform(-0.008, 0.008), -0.012 + g.uniform(-0.02, 0.02), z), g.uniform(-4, 4))
            out.append(b)
            z += h + 0.0004
        if g.random() < 0.6 and z < z0 + 0.06:
            o = desk.page("抽屜裡的講義", w, 0.29, desk.paper("考卷", seed=seed), seed, 0.012, z + 0.002)
            out.append(put(o, (x + w / 2, -0.03, 0), g.uniform(-9, 9)))
        x += w + g.uniform(0.012, 0.04)
    if g.random() < 0.7:
        out.append(put(things.crumple("抽屜裡的紙團", 0.03, M("紙"), seed), (0.2, -0.1, z0 + 0.024)))
    return [join("抽屜裡的東西", [things.real(o) if o.modifiers else o for o in out])]


def schoolchair():
    """學生椅：彎木板的椅面和椅背，兩根鐵管一路彎上去。椅背在 -y"""
    fr, wd, ed = desk_frame(), surface("課椅板", "#b08f62", "ash_veneer", 0.6, keep=0.3, detail=1.0, rough=(0.22, 0.4), dirt=0.3, scratch=("SurfaceImperfections005", 0.4, 0.4), smudge=("Fingerprints003", 0.4, 0.3), extra=scratch_ink(0.35, 0.4, 0.3)), surface("課椅板邊", "#8a6f4c", "plywood", 0.3, keep=0.3, rough=(0.5, 0.7), dirt=0.3)
    out = [panel("學生椅", 0.38, 0.385, 0.06, lambda x, y: 0.4365 - 0.022 * max(0, (y - 0.09) / 0.1) ** 2 + 0.012 * (x / 0.19) ** 2 * (1 - max(0, y) / 0.19) - 0.006 + 0.01 * max(0, (-y - 0.12) / 0.07) ** 2, wd, 0.011, edge=ed)]
    out.append(panel("學生椅", 0.385, 0.205, 0.05, lambda x, y: 0.03 * (x / 0.19) ** 2 - 0.012 * (y / 0.1), wd, 0.011, edge=ed, flip=lambda p: (p[0], -0.2 + p[2] - 0.0, 0.735 + p[1])))
    k, st = M("橡膠黑"), M("舊鍍鉻")
    for s in (-1, 1):
        x = s * 0.168
        out.append(bent("椅腳", [(x, 0.172, 0.012), (x, 0.158, 0.4205), (x, -0.13, 0.4175), (x, -0.206, 0.62), (x, -0.226, 0.822)], 0.011, fr, 0.06, 7))
        out.append(bent("椅腳", [(x * 0.98, -0.06, 0.41), (x * 0.99, -0.15, 0.36), (x * 1.04, -0.195, 0.012)], 0.011, fr, 0.05, 6))
        out += [lathe("椅腳套", [(0, 0), (0.0145, 0), (0.0152, 0.004), (0.014, 0.03), (0.0114, 0.032)], q, k, 18) for q in ((x, 0.172, 0), (x * 1.04, -0.195, 0))]
        out += [rod("椅子鉚釘", (x * 0.93, -0.212 + 0.026, z), (x * 0.93, -0.212 + 0.032, z), 0.006, st, 14) for z in (0.7, 0.775)]
    out += [rod("椅腳", (-0.168, y, z), (0.168, y, z), 0.0095, fr, 14) for y, z in ((0.1, 0.414), (-0.1, 0.4115))]
    return [join("學生椅", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


# ---------- 書包、外套 ----------
def satchel(color="#36463d", seed=1, full=1.0):
    """側背書包，掛在桌邊的鉤子上。原點跟桌子同一點，書包在 +x 那側"""
    m = cloth_mat("書包" + color, color, "Fabric048", 0.12, bump=0.0009, dirt=0.3, detail=0.6, sheen=0.05, low=0.0)
    st, k = cloth_mat("書包帶" + color, color, "Fabric039", 0.06, bump=0.0008, dirt=0.35), M("黑塑膠")
    a, b = Wave(seed), Wave(seed + 4)
    x0, y0, lo, hi = 0.318, 0.02, 0.265, 0.6
    rows = []
    for t in np.linspace(0, 1, 15):
        th = (0.098 * full) * (1 - 0.35 * t) * min(1, 0.55 + 2.6 * t) ** 0.5
        wy = 0.3 * (1 - 0.03 * t) * min(1, 0.9 + 1.3 * t)
        ring = []
        for q in np.linspace(0, TAU, 40, endpoint=False):
            c, s = math.cos(q), math.sin(q)
            ring.append((x0 + th / 2 + math.copysign(abs(c) ** 0.55, c) * th / 2 * (1 + 0.08 * b(q / TAU * 2 + t * 2) * (c > 0)), y0 + math.copysign(abs(s) ** 0.4, s) * wy / 2 + 0.006 * a(t * 1.5 + q / TAU), lo + (hi - lo) * t - 0.012 * (1 - t) ** 3 * abs(c) + 0.004 * a(q / TAU * 3)))
        rows.append(ring)
    out = [loft("書包", rows, m, sharp=180)]

    def flap(u, v):
        y = y0 + (u - 0.5) * 0.302
        t = v * 1.12
        if t < 0.2:
            x, z = x0 + 0.012 + 0.076 * full * (t / 0.2), hi + 0.006 + 0.004 * math.sin(math.pi * t / 0.2)
        else:
            s = (t - 0.2) / 0.92
            x, z = x0 + 0.088 * full + 0.02 * math.sin(math.pi * min(1, s * 0.9)) * full + 0.004 * a(u * 2 + s), hi + 0.004 - s * 0.225 - 0.008 * (abs(u - 0.5) * 2) ** 6 * s
        return x, y, z + 0.003 * b(u * 2 + v)
    out.append(things.real(sheet("書包蓋", flap, 26, 26, m, 0.003)))
    out += [box("書包扣", (x0 + 0.107 * full, y0 + s * 0.085, lo + 0.13), (0.006, 0.026, 0.034), k, r=0.002) for s in (-1, 1)]
    out += [ribbon("書包扣帶", [(x0 + 0.1 * full, y0 + s * 0.085, lo + 0.18), (x0 + 0.106 * full, y0 + s * 0.085, lo + 0.13), (x0 + 0.1 * full, y0 + s * 0.085, lo + 0.05)], (0, 1, 0), 0.022, 0.002, st) for s in (-1, 1)]
    hk = (0.326, 0.02, 0.692)
    P = [(x0 + 0.04, y0 - 0.152, lo + 0.2), (x0 + 0.038, y0 - 0.15, hi - 0.02), (hk[0] + 0.012, y0 - 0.06, hk[2] - 0.035), (hk[0], y0, hk[2] + 0.002), (hk[0] + 0.012, y0 + 0.065, hk[2] - 0.035), (x0 + 0.038, y0 + 0.15, hi - 0.02), (x0 + 0.04, y0 + 0.152, lo + 0.2)]
    out.append(ribbon("書包背帶", P, (1, 0, 0), 0.036, 0.0024, st))
    P = [(hk[0] + 0.02, y0 - 0.03, hk[2] - 0.012), (hk[0] + 0.036, y0 - 0.09, hk[2] - 0.11), (hk[0] + 0.075, y0 - 0.1, hk[2] - 0.26), (hk[0] + 0.082, y0 - 0.01, hk[2] - 0.36 + 0.02 * seed % 3 * 0.01), (hk[0] + 0.076, y0 + 0.08, hk[2] - 0.25), (hk[0] + 0.036, y0 + 0.07, hk[2] - 0.1), (hk[0] + 0.02, y0 + 0.02, hk[2] - 0.012)]
    out.append(ribbon("書包背帶", P, [(0.3, 1, 0), (0.3, 1, 0), (0.6, 0.6, 0), (1, 0, 0), (0.6, -0.6, 0), (0.3, -1, 0), (0.3, -1, 0)], 0.036, 0.0024, st))
    return [join("書包", out)]


def backpack(color="#2b2e33", accent="#2b2e33", seed=1, w=0.3, h=0.42, d=0.15, straps=True, open_=False, name="後背包"):
    """後背包：背面（貼背那面）朝 +y，底在 z=0。前面有口袋、拉鍊、反光條，兩側有放水壺的網袋"""
    m = cloth_mat("背包" + color, color, "Fabric039", 0.16, bump=0.0009, dirt=0.25, detail=0.5)
    ac = cloth_mat("背包" + accent + "襯", accent, "Fabric048", 0.1, bump=0.0009, dirt=0.25, detail=0.5)
    zp, k = M("黑布"), M("黑塑膠")
    a, b = Wave(seed), Wave(seed + 3)

    def body(w, h, d, y0, z0, bulge, mat, nm, sq=0.5):
        rows = []
        for t in np.linspace(0, 1, 21):
            q0 = math.sin(math.pi * min(1, max(0, 0.02 + 0.96 * t)))
            r = min(1, q0 / 0.42) ** 0.42
            dy = d * (0.62 + 0.38 * r) * (1 + 0.14 * math.sin(math.pi * (0.15 + 0.5 * t))) * (0.8 if t > 0.97 or t < 0.02 else 1)
            wy = w * (0.86 + 0.14 * r) * (1 - 0.05 * t) * (0.93 if t in (0, 1) else 1)
            ring = []
            for q in np.linspace(0, TAU, 44, endpoint=False):
                c, s = math.cos(q), math.sin(q)
                n = 1 + bulge * a(q / TAU * 2 + t * 1.4)
                ring.append((math.copysign(abs(c) ** sq, c) * wy / 2 * n, y0 - d / 2 + math.copysign(abs(s) ** 0.62, s) * dy / 2 * (n if s < 0 else 1), z0 + h * (0.5 - 0.5 * math.cos(math.pi * (0.06 + 0.88 * t)) / math.cos(math.pi * 0.06)) + 0.004 * b(q / TAU * 2)))
            rows.append(ring)
        return loft(nm, rows, mat, sharp=180)
    out = [body(w, h, d, 0, 0, 0.03, m, name), body(w * 0.8, h * 0.52, d * 0.42, -d * 0.93, h * 0.045, 0.04, ac, name + "前袋")]
    for z, ww, y, s in ((h * 0.86, w * 0.4, -d * 0.72, 0.03), (h * 0.53, w * 0.33, -d * 1.17, 0.018)):     # 拉鍊弧線
        out.append(tube(name + "拉鍊", [(x * ww, y + 0.02 * abs(x) ** 3 + 0.0, z - s * abs(x) ** 2.5 - (0.05 if abs(x) == 1 else 0)) for x in np.linspace(-1, 1, 13)], 0.0032, zp))
    out.append(ribbon(name + "拉鍊頭", [(w * 0.18, -d * 0.76, h * 0.84), (w * 0.185, -d * 0.82, h * 0.8), (w * 0.18, -d * 0.83, h * 0.76)], (1, 0, 0), 0.008, 0.002, k))
    out.append(ribbon(name + "反光條", [(-w * 0.3, -d * 1.325, h * 0.17), (0, -d * 1.355, h * 0.165), (w * 0.3, -d * 1.325, h * 0.17)], (0, 0, 1), 0.01, 0.0015, surface("反光條", "#a9aaa6", rough=(0.25, 0.4), dirt=0.2)))
    out.append(ribbon(name + "提把", [(-0.035, -0.006, h * 0.95), (-0.03, -0.004, h * 1.04), (0.03, -0.004, h * 1.04), (0.035, -0.006, h * 0.95)], (0, 1, 0), 0.022, 0.004, m))
    if straps:
        for s in (-1, 1):
            x = s * w * 0.24
            out.append(ribbon(name + "背帶", [(x, -0.012, h * 0.9), (x, 0.03, h * 0.985), (x * 1.06, 0.075, h * 0.9), (x * 1.2, 0.085, h * 0.55), (x * 1.5, 0.05, h * 0.2), (x * 1.75, 0.0, h * 0.09)], (1, 0, 0), 0.056, 0.011, m))
            out.append(ribbon(name + "調整帶", [(x * 1.45, 0.055, h * 0.24), (x * 1.5, 0.05, h * 0.06), (x * 1.45, 0.045, -h * 0.1)], (1, 0, 0), 0.02, 0.002, zp))
    return [join(name, [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


def gymbag(color="#33383d", accent="#8a8f93", seed=1, w=0.5, h=0.26, d=0.24, name="運動提袋"):
    """圓筒運動提袋，扁扁的放在地上，提把倒向一邊"""
    m, ac = cloth_mat("提袋" + color, color, "Fabric039", 0.16, bump=0.0009, dirt=0.25), cloth_mat("提袋襯" + accent, accent, "Fabric039", 0.16, bump=0.0009, dirt=0.25)
    a, b = Wave(seed), Wave(seed + 2)
    rows = []
    for t in np.linspace(0, 1, 23):
        e = min(1, math.sin(math.pi * (0.03 + 0.94 * t)) / 0.35) ** 0.4
        rows.append([((t - 0.5) * w, d / 2 * e * math.copysign(abs(math.cos(q)) ** 0.75, math.cos(q)) * (1 + 0.06 * a(t * 3 + q / TAU)), max(0.002, h / 2 + h / 2 * e * math.copysign(abs(math.sin(q)) ** 0.8, math.sin(q)) * (1 + 0.1 * b(t * 2 + q / TAU * 2)) - 0.03 * (math.sin(q) > 0) * math.sin(math.pi * t) * (0.6 + 0.6 * a(t * 2)))) for q in np.linspace(0, TAU, 40, endpoint=False)])
    out = [loft(name, rows, m, sharp=180)]
    top = lambda t: max(p[2] for p in rows[int(t * 22)])
    out.append(tube(name + "拉鍊", [((t - 0.5) * w, 0.004 * a(t * 2), top(t) + 0.001) for t in np.linspace(0.08, 0.92, 15)], 0.0034, M("黑布")))
    for s in (-1, 1):
        y = s * d * 0.3
        fall = -0.06 if s < 0 else -0.02
        P = [(-w * 0.2, s * d * 0.5, h * 0.4), (-w * 0.2, y * 1.25, h * 0.86), (-w * 0.14, y + fall, h + 0.045), (0, y + fall * 1.7, h + 0.055), (w * 0.14, y + fall, h + 0.045), (w * 0.2, y * 1.25, h * 0.86), (w * 0.2, s * d * 0.5, h * 0.4)]
        out.append(ribbon(name + "提把", P, [(1, 0, 0), (1, 0, 0), (0.7, 0.7, 0), (0, 1, 0), (-0.7, 0.7, 0), (-1, 0, 0), (-1, 0, 0)], 0.032, 0.003, ac))
    return [join(name, [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


def pillow(color="#8d99a8", w=0.34, d=0.24, h=0.11, seed=1, name="午睡枕"):
    """午睡枕、抱枕、坐墊：中間鼓、四角尖尖的"""
    m = cloth_mat("枕頭" + color, color, "cotton_jersey", 0.18, bump=0.0008, dirt=0.18, sheen=0.3)
    a = Wave(seed)
    out = []
    for s in (1, -1):
        def f(u, v, s=s):
            x, y = 2 * u - 1, 2 * v - 1
            e = max(0.0, (1 - abs(x) ** 2.6) * (1 - abs(y) ** 2.6)) ** 0.42
            px, py = x * (1 - 0.07 * (1 - y * y)), y * (1 - 0.07 * (1 - x * x))
            return px * w / 2, py * d / 2, h * 0.46 + s * h * 0.5 * e * (1 + 0.12 * a(u * 1.6 + v)) * (0.86 if s < 0 else 1)
        out.append(sheet(name, f, 30, 24, m, 0.0))
    return [join(name, out)]


# ---------- 櫃子 ----------
def steelbox(name, w, d, h, m, inside, t=0.012, foot=0.05, shelves=()):
    """鐵櫃的殼：背靠 +y、開口朝 -y"""
    H = h - foot
    out = [box(name, (s * (w / 2 - t / 2), 0, foot + H / 2), (t, d, H), m, r=0.002) for s in (-1, 1)]
    out += [box(name, (0, 0, h - t / 2), (w - 0.001, d, t), m, r=0.002), box(name, (0, 0, foot + t / 2), (w - 2 * t, d - 0.002, t), m, r=0.001), box(name, (0, d / 2 - 0.003, foot + H / 2), (w - 2 * t, 0.004, H - 2 * t), inside, r=0)]
    out += [box(name + "層板", (0, 0.004, z), (w - 2 * t, d - 0.03, 0.012), inside, r=0.001) for z in shelves]
    if foot:
        out.append(box(name + "底", (0, 0.012, foot / 2), (w - 0.03, d - 0.05, foot), M("黑塑膠"), r=0.002))
    return out


def lockers(seed=1, w=0.9, d=0.4, h=0.9, colors=("#8fa39c",), cols=3, rows=3):
    """學生置物櫃：一格一格的門，有鎖頭、有貼紙殘膠、有一格沒關好"""
    g = random.Random(seed)
    m = surface("置物櫃漆", "#a9aba5", "Plastic004", 0.5, detail=0.3, rough=(0.32, 0.5), bump=0.0001, dirt=0.2, low=0.4, smudge=("Fingerprints006", 0.6, 0.3), scratch=("Scratches002", 0.5, 0.35))
    dk = surface("置物櫃裡面", "#4d514f", rough=(0.5, 0.7), dirt=0.3)
    dr = [surface("置物櫃門" + c, c, "Plastic004", 0.5, detail=0.3, rough=(0.3, 0.48), bump=0.0001, dirt=0.2, low=0.4, smudge=("Fingerprints006", 0.55, 0.4), scratch=("Scratches002", 0.4, 0.4), extra=scratch_ink(0.18, 0.9)) for c in colors]
    out = steelbox("學生置物櫃", w, d, h, m, dk, 0.014, 0.03, [0.03 + (h - 0.03) * i / rows for i in range(1, rows)])
    out += [box("學生置物櫃", (-w / 2 + w * i / cols, 0.004, h / 2 + 0.015), (0.012, d - 0.01, h - 0.06), m, r=0.001) for i in range(1, cols)]
    cw, ch = w / cols, (h - 0.03) / rows
    st, lb = M("舊鍍鉻"), surface("姓名貼（留白）", "#cbc7b8", rough=(0.5, 0.7), dirt=0.25)
    ajar = g.randrange(cols * rows) if g.random() < 0.75 else -1
    for i in range(cols):
        for j in range(rows):
            dw, dh = cw - 0.012, ch - 0.012
            x, z = -w / 2 + cw * (i + 0.5), 0.03 + ch * (j + 0.5)
            o = [box("置物櫃門", (dw / 2, 0, 0), (dw, 0.014, dh), dr[(i + j) % len(dr)], r=0.0022)]
            o += [box("置物櫃門孔", (dw / 2, -0.0066, dh / 2 - 0.045 - q * 0.013), (0.085, 0.0016, 0.0045), dk, r=0.0004, seg=1) for q in range(3)]
            o += [slab("置物櫃把手", (dw - 0.035, -0.0068, 0.0), (0.03, 0.004, 0.07), dk, 0.008, 0.0008, face="y"), rod("置物櫃鎖孔", (dw - 0.035, -0.006, -0.06), (dw - 0.035, -0.0125, -0.06), 0.0075, st, 18)]
            r = g.random()
            if r < 0.6:
                o.append(put(box("姓名貼（留白）", (0, 0, 0), (0.07, 0.0008, 0.022), lb, r=0), (dw * 0.36, -0.0075, 0.01 + g.uniform(-0.006, 0.006)), 0, (0, g.uniform(-3, 3))))
            if g.random() < 0.45:                                # 自己帶的鎖頭
                c = g.choice(("#8a7a3a", "#5d6468", "#3f5f7f", "#7f3a35"))
                lx, lz = dw - 0.035, -0.032
                o += [box("鎖頭", (lx, -0.017, lz - 0.026), (0.026, 0.012, 0.022), surface("鎖頭" + c, c, rough=(0.25, 0.4), metal=0.8, dirt=0.2), r=0.003), tube("鎖頭", [(lx - 0.008, -0.017, lz - 0.017), (lx - 0.008, -0.017, lz - 0.002), (lx, -0.017, lz + 0.006), (lx + 0.008, -0.017, lz - 0.002), (lx + 0.008, -0.017, lz - 0.017)], 0.0018, st)]
            q = group("置物櫃門", o)
            turn = -g.uniform(16, 34) if i * rows + j == ajar else (-g.uniform(1.5, 4) if g.random() < 0.15 else 0)
            put(q, (x - dw / 2, -d / 2 - 0.007, z), turn)
            out.append(q)
            if i * rows + j == ajar:                              # 門縫裡看得到東西
                z0 = 0.03 + ch * j + 0.013
                for n in range(3):
                    b = group("櫃裡的書", desk.book(0.17, 0.24, g.uniform(0.012, 0.024), g.choice(desk.BOOK), seed + n))
                    out.append(put(b, (x + g.uniform(-0.01, 0.01), -0.03, z0 + 0.024 * n), g.uniform(-8, 8)))
                t = things.crumple("櫃裡的毛巾", 0.075, cloth_mat("毛巾", "#9fb0b4", "cotton_jersey", 0.1), seed, 0.6)
                out.append(put(t, (x + 0.03, -0.09, z0 + 0.13)))
    return [join("學生置物櫃", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


def cabinet(w=0.9, d=0.42, h=1.8, color="#8f9490", split=(1,), open_=None, handle=True, glass=(), name="鐵櫃", inside=None, foot=0.05, shelves=None, seed=1):
    """辦公室的鐵櫃：對開門，上下可以分兩段。split 每一段佔多高；open_ {第幾扇: 開幾度}；glass 哪幾段是玻璃門；inside(段, 底高, 高) 放東西"""
    m = surface(name + "漆" + color, color, "Plastic004", 0.6, detail=0.3, rough=(0.33, 0.52), bump=0.00012, dirt=0.18, low=0.35, smudge=("Fingerprints006", 0.7, 0.3), scratch=("Scratches002", 0.7, 0.3))
    dk = surface("鐵櫃裡面", "#6d706c", rough=(0.5, 0.7), dirt=0.25)
    H = h - foot
    cuts = [foot]
    for s in split:
        cuts.append(cuts[-1] + H * s / sum(split))
    out = steelbox(name, w, d, h, m, dk, 0.014, foot, list(shelves or []) + cuts[1:-1])
    st, n = M("舊鍍鉻"), 0
    for r, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
        for s in (-1, 1):
            dw, dh = w / 2 - 0.006, b - a - 0.01
            o = []
            if r in glass:
                gl = rooms.glass("櫃門玻璃", 0.06)
                e = 0.045
                o += [box("櫃門", (s * -(dw / 2), 0, z), (dw, 0.016, e), m, r=0.002) for z in (dh / 2 - e / 2, -dh / 2 + e / 2)] + [box("櫃門", (s * -x, 0, 0), (e, 0.016, dh - 2 * e), m, r=0.002) for x in (e / 2, dw - e / 2)]
                o.append(new("櫃門玻璃", [(s * -e, 0, -dh / 2 + e), (s * -(dw - e), 0, -dh / 2 + e), (s * -(dw - e), 0, dh / 2 - e), (s * -e, 0, dh / 2 - e)], [(0, 1, 2, 3)], gl))
            else:
                o.append(box("櫃門", (s * -(dw / 2), 0, 0), (dw, 0.016, dh), m, r=0.0025))
            if handle:
                hx = s * -(dw - 0.032)
                o += [slab("櫃門把手", (hx, -0.0095, 0.02), (0.03, 0.006, 0.11), st, 0.006, 0.002, face="y"), slab("櫃門把手", (hx, -0.013, 0.024), (0.02, 0.004, 0.055), dk, 0.004, 0.0006, face="y"), rod("櫃門鎖", (hx, -0.012, -0.022), (hx, -0.0165, -0.022), 0.008, st, 20)]
            q = group("櫃門", o)
            deg = (open_ or {}).get(n, 0)
            put(q, (s * (w / 2 - 0.003), -d / 2 - 0.008, (a + b) / 2), (deg if s > 0 else -deg))
            out.append(q)
            n += 1
    ob = join(name, [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])
    more = []
    if inside:
        for r, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
            more += inside(r, a + 0.014, b - a - 0.02) or []
    return [ob] + more


def broomcloset():
    """掃具櫃：一扇門沒關好，裡面塞滿掃把"""
    out = cabinet(0.75, 0.45, 1.8, "#8b948f", (1,), {0: 26, 1: 0}, name="掃具櫃", foot=0.06)
    for i, (x, c, t) in enumerate(((-0.185, "#a5493c", 6), (-0.11, "#3f7a5c", -4), (0.06, "#2f5f8f", 5))):
        o = things.broom(c, 1.18, seed=5 + i)
        q = group("櫃裡的掃把", o if isinstance(o, list) else [o])
        put(q, (x, 0.06 - 0.07 * (i % 2), 0.075), 90 * (i % 2) + 10 * i, (t, 3 * (-1) ** i))
        out.append(q)
    q = things.longpan("#5b7f8f", 0.72)
    out.append(put(group("櫃裡的畚箕", q if isinstance(q, list) else [q]), (-0.2, -0.05, 0.08), 200, (0, 4)))
    return out


# ---------- 電扇、冷氣、投影機 ----------
def orbitfan(seed=1):
    """吸頂循環扇：圓網罩、三片葉子，掛在天花板底下，往旁邊歪一點。原點在天花板"""
    iv = surface("循環扇白", "#c4c0b2", rough=(0.35, 0.5), dirt=0.35, spots=0.2)
    bl = surface("循環扇葉", "#7f9fae", rough=(0.25, 0.4), dirt=0.5, soft=0.01)
    wi = surface("循環扇網", "#a8a69b", rough=(0.35, 0.5), metal=0.4, dirt=0.4)
    top = [lathe("循環扇", [(0, 0), (0.062, 0), (0.064, -0.006), (0.055, -0.05), (0.03, -0.062), (0, -0.062)][::-1], (0, 0, 0), iv, 36), rod("循環扇", (0, 0, -0.06), (0, 0, -0.13), 0.016, iv, 20)]
    b = [lathe("循環扇馬達", [(0, -0.345), (0.05, -0.345), (0.056, -0.335), (0.056, -0.33)], (0, 0, 0), iv, 32), lathe("循環扇馬達", [(0, -0.26), (0.06, -0.255), (0.075, -0.235), (0.075, -0.17), (0.055, -0.14), (0.02, -0.125), (0, -0.125)], (0, 0, 0), iv, 36), rod("循環扇馬達", (0, 0, -0.33), (0, 0, -0.25), 0.012, M("鐵灰"), 14)]
    for i in range(3):
        a = TAU * i / 3 + seed
        V = []
        for r in np.linspace(0.045, 0.198, 8):
            t = (r - 0.045) / 0.153
            for s in np.linspace(-1, 1, 7):
                q = a + s * (0.52 + 0.1 * math.sin(math.pi * t)) + 0.35 * t
                V.append((r * math.cos(q), r * math.sin(q), -0.298 + s * 0.019 * (1.2 - 0.4 * t) + 0.006 * (1 - s * s)))
        o = new("循環扇葉", V, [(i * 7 + j, i * 7 + j + 1, (i + 1) * 7 + j + 1, (i + 1) * 7 + j) for i in range(7) for j in range(6)], bl, True, sharp=180)
        o.modifiers.new("t", "SOLIDIFY").thickness = 0.0025
        b.append(o)
    P = []
    prof = [(0.05, -0.348), (0.1, -0.35), (0.16, -0.346), (0.205, -0.334), (0.226, -0.31), (0.23, -0.285), (0.226, -0.26), (0.2, -0.235), (0.14, -0.215), (0.07, -0.205)]
    for i in range(44):
        a = TAU * i / 44
        P.append([(r * math.cos(a), r * math.sin(a), z) for r, z in prof])
    b.append(strands("循環扇網", P, 0.0011, wi, 0, 3, 2))
    for r, z, rr in ((0.055, -0.349, 0.0018), (0.12, -0.3505, 0.0014), (0.18, -0.342, 0.0014), (0.2315, -0.286, 0.0034), (0.17, -0.225, 0.0014)):
        b.append(tube("循環扇網", [(r * math.cos(a), r * math.sin(a), z) for a in np.linspace(0, TAU, 28, endpoint=False)], rr, wi, cyclic=True))
    q = join("循環扇頭", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in b])
    c = Vector((0, 0, -0.12))
    q.matrix_world = Matrix.Translation(c) @ Matrix.Rotation(math.radians(13), 4, "X") @ Matrix.Translation(-c)
    return [join("循環扇", top + [q])]


def aircon(w=0.95, pipe=0.0, on=True):
    """分離式冷氣室內機：原點在中心，背靠 +y，出風口在下面。pipe 往左右拉出去的管槽多長"""
    wh = surface("冷氣白", "#cfccc2", rough=(0.3, 0.45), dirt=0.2, smudge=("Fingerprints006", 0.6, 0.2))
    dk, sl = M("黑塑膠"), surface("冷氣濾網", "#8f8e87", rough=(0.5, 0.7), dirt=0.4)
    sec = [(0.11, -0.15), (0.03, -0.15), (-0.045, -0.138), (-0.09, -0.112), (-0.108, -0.07), (-0.11, 0.02), (-0.106, 0.09), (-0.092, 0.135), (-0.06, 0.15), (0.11, 0.15)]
    rows = [[(x, y * k + (1 - k) * 0.05, z * k) for y, z in sec] for x, k in ((-w / 2, 0.965), (-w / 2 + 0.012, 1.0), (w / 2 - 0.012, 1.0), (w / 2, 0.965))]
    out = [loft("分離式冷氣", rows, wh, sharp=38)]
    out += [box("冷氣縫", (0, -0.1085, 0.072), (w * 0.985, 0.006, 0.0025), dk, r=0), box("冷氣縫", (0, -0.1075, -0.075), (w * 0.985, 0.006, 0.0025), dk, r=0)]
    out.append(put(box("冷氣出風口", (0, 0, 0), (w * 0.86, 0.075, 0.004), dk, r=0), (0, -0.044, -0.1395), 0, (-19, 0)))
    out.append(put(slab("冷氣導風板", (0, 0, 0), (w * 0.85, 0.072, 0.006), wh, 0.01, 0.002), (0, -0.085, -0.158), 0, (34 if on else -16, 0)))
    out += [box("冷氣上面的網", (0, 0.02, 0.1508), (w * 0.9, 0.14, 0.002), sl, r=0), box("冷氣標籤（留白）", (w * 0.36, -0.1108, -0.045), (0.07, 0.0012, 0.018), surface("冷氣標籤", "#9aa3a6", rough=(0.3, 0.45)), r=0), box("冷氣燈", (w * 0.36, -0.1092, -0.092), (0.012, 0.001, 0.004), surface("冷氣燈", "#5fa37a", rough=(0.3, 0.4)), r=0)]
    if pipe:
        s = 1 if pipe > 0 else -1
        out.append(box("冷氣管槽", (s * (w / 2 + abs(pipe) / 2), 0.075, -0.09), (abs(pipe), 0.065, 0.075), surface("管槽", "#c2beb0", rough=(0.4, 0.55), dirt=0.25), r=0.006))
    return [group("分離式冷氣", out)]


def projector():
    wh, dk = surface("投影機白", "#c9c7be", rough=(0.35, 0.5), dirt=0.2), M("黑塑膠")
    out = [slab("投影機", (0, 0, 0), (0.36, 0.3, 0.105), wh, 0.03, 0.012), rod("投影機鏡頭", (0.09, 0.14, 0.0), (0.09, 0.168, 0.0), 0.034, dk, 36), rod("投影機鏡片", (0.09, 0.166, 0.0), (0.09, 0.1695, 0.0), 0.026, M("亮黑"), 32)]
    out += [box("投影機散熱孔", (s * 0.1802, 0.0, -0.03 + 0.012 * i), (0.002, 0.2, 0.005), dk, r=0) for s in (-1, 1) for i in range(6)]
    out += [box("投影機插座", (-0.03 + 0.05 * i, -0.151, -0.012), (0.03, 0.003, 0.016), dk, r=0) for i in range(3)]
    out += [tube("投影機線", [(-0.03 + 0.05 * i, -0.152, -0.012), (-0.03 + 0.04 * i, -0.2, -0.01), (-0.01 + 0.02 * i, -0.19, 0.12), (0.005 * i, -0.04, 0.2), (0.004 * i, -0.028, 0.37)], 0.0032, dk if i % 2 else M("灰線")) for i in range(3)]
    return [group("投影機", out)]


def speaker(w=0.34, d=0.18, h=0.24):
    bx = surface("喇叭木箱", "#7d6a50", "ash_veneer", 0.5, keep=0.25, rough=(0.4, 0.6), dirt=0.3)
    cl = surface("喇叭網布", "#2f2e2b", "Fabric039", 0.12, rough=(0.85, 0.95), bump=0.0009, dirt=0.4)
    return [group("廣播喇叭", [box("廣播喇叭", (0, 0, 0), (w, d, h), bx, r=0.004), box("喇叭網", (0, -d / 2 - 0.003, 0), (w - 0.03, 0.01, h - 0.03), cl, r=0.004), tube("喇叭線", [(w / 2 - 0.03, d / 2 - 0.02, h / 2), (w / 2, d / 2 - 0.012, h / 2 + 0.12), (w / 2 - 0.02, d / 2 - 0.012, h / 2 + 0.33)], 0.0028, M("灰線"))])]


def clock(r=0.16, rim="#2f3b45", name="時鐘（留白，指針後製加）"):
    """牆上的時鐘：鐘面留白，指針後製加。面朝 -y"""
    face, rm = surface("鐘面", "#d3d0c5", rough=(0.4, 0.6), dirt=0.15), surface("鐘框" + rim, rim, rough=(0.25, 0.4), dirt=0.2)
    tk = surface("鐘刻度", "#4a4a48", rough=(0.5, 0.6))
    out = [lathe("時鐘", [(0, 0.0), (r - 0.012, 0.0), (r - 0.012, 0.012), (r - 0.004, 0.022), (r, 0.018), (r, -0.02), (0, -0.02)], (0, 0, 0), rm, 56, tilt=(90, 0)), lathe("鐘面", [(r - 0.012, 0.0006), (0, 0.0006)], (0, 0, 0), face, 48, tilt=(90, 0)), lathe("鐘玻璃", [(r - 0.012, 0.012), (r * 0.5, 0.0145), (0, 0.0155)], (0, 0, 0), rooms.glass("鐘玻璃", 0.03), 48, tilt=(90, 0))]
    for i in range(12):
        a = TAU * i / 12
        out.append(put(box("鐘刻度", (0, 0, 0), (0.004 if i % 3 else 0.006, 0.0006, 0.014), tk, r=0), ((r - 0.028) * math.sin(a), -0.0012, (r - 0.028) * math.cos(a)), 0, (0, math.degrees(a))))
    return [group("時鐘", out)]


def pinned(w, h, kind=None, seed=1, color="#d5d1c4", pins=True, tape=False):
    """貼在牆上、公佈欄上的紙：貼面在 y=0、朝 -y，下緣翹起來。內容只有灰灰的線或空白"""
    g = random.Random(seed)
    a = Wave(seed)
    c0, c1 = g.uniform(0.003, 0.016), g.uniform(0.002, 0.018)

    def f(u, v):
        e = c0 * max(0, u - v - 0.1) ** 2 * 3 + c1 * max(0, 0.9 - u - v) ** 2 * 3
        return (u - 0.5) * w, -0.0016 - e - 0.0012 * (1 + a(u * 1.2 + v)), (v - 0.5) * h
    o = [things.real(sheet("貼著的紙", f, 12, 14, desk.paper(kind, color, seed), 0.00015))]
    if pins:
        c = g.choice(("#a5443c", "#3f6f9a", "#c2a03f", "#4f7f5c", "#c9c6bc"))
        m = surface("圖釘" + c, c, rough=(0.25, 0.4))
        for x, z in ((-1, 1), (1, 1), (-1, -1), (1, -1))[: 4 if h > 0.35 else 2]:
            o.append(put(lathe("圖釘", [(0, 0), (0.0045, 0), (0.005, 0.002), (0.0032, 0.004), (0.0036, 0.008), (0, 0.0085)], (0, 0, 0), m, 14), (x * (w / 2 - 0.012), -0.002, z * (h / 2 - 0.012)), 0, (90, 0)))
    if tape:
        for x in (-1, 1):
            o.append(put(box("膠帶", (0, 0, 0), (0.045, 0.0006, 0.018), surface("透明膠帶", "#c4bb9d", rough=(0.2, 0.35), soft=0.001), r=0), (x * (w / 2 - 0.006), -0.0024, h / 2 - 0.004), 0, (0, x * 40 + g.uniform(-8, 8))))
    return [join("貼著的紙", o)]


def switchplate(n=2):
    wh = M("黃白塑膠")
    return [group("開關", [slab("開關", (0, -0.005, 0), (0.115, 0.01, 0.075), wh, 0.006, 0.002, face="y")] + [slab("開關鈕", ((i - (n - 1) / 2) * 0.034, -0.0112, 0), (0.026, 0.005, 0.05), surface("開關鈕", "#cdc6b2", rough=(0.35, 0.5), dirt=0.35), 0.003, 0.001, face="y", tilt=(4 if i % 2 else -4, 0)) for i in range(n)])]


def outlet():
    wh, dk = M("黃白塑膠"), M("黑塑膠")
    return [group("插座", [slab("插座", (0, -0.0045, 0), (0.115, 0.009, 0.072), wh, 0.006, 0.002, face="y")] + [box("插孔", (x + s * 0.0063, -0.0093, z), (0.0018, 0.001, 0.0085), dk, r=0) for x in (-0.024, 0.024) for s in (-1, 1) for z in (0,)])]


def extinguisher(h=0.5, r=0.07):
    """滅火器：紅瓶身、把手、壓力表、皮管。標籤留白"""
    rd, k = surface("滅火器紅", "#9a2620", rough=(0.2, 0.35), dirt=0.2, coat=0.2, smudge=("Fingerprints006", 0.4, 0.25)), M("黑塑膠")
    H = h - 0.09
    out = [lathe("滅火器", [(0, 0), (r - 0.006, 0), (r, 0.008), (r, H - 0.06), (r * 0.8, H - 0.02), (r * 0.35, H), (0, H)], (0, 0, 0), rd, 44, sharp=60), rod("滅火器頭", (0, 0, H - 0.005), (0, 0, H + 0.03), 0.018, M("舊鍍鉻"), 24)]
    out += [put(box("滅火器把手", (0, 0, 0), (0.022, 0.11, 0.008), k, r=0.003), (0, -0.045, H + 0.036), 0, (-8, 0)), put(box("滅火器把手", (0, 0, 0), (0.022, 0.12, 0.008), k, r=0.003), (0, -0.05, H + 0.064), 0, (10, 0)), rod("壓力表", (0.018, 0, H + 0.016), (0.03, 0, H + 0.016), 0.013, M("白塑膠"), 24)]
    out.append(tube("滅火器皮管", [(-0.015, 0.0, H + 0.016), (-0.05, -0.01, H + 0.015), (-r - 0.016, 0.0, H - 0.06), (-r - 0.016, 0.01, H * 0.5), (-r - 0.014, 0.01, H * 0.25)], 0.0085, k))
    out.append(lathe("滅火器標籤（留白）", [(r + 0.0006, H * 0.28), (r + 0.0006, H * 0.7)], (0, 0, 0), surface("滅火器標籤", "#c9c4b4", rough=(0.4, 0.55), dirt=0.2), 44))
    return [group("滅火器", out)]


def umbrella(color="#1f2430", L=0.84, seed=1, wet=False, hook=True):
    """收起來的雨傘：傘尖在原點、直立"""
    m = surface("傘布" + color, color, "Fabric039", 0.2, rough=(0.45, 0.7) if not wet else (0.15, 0.35), bump=0.0006, dirt=0.15)
    a = Wave(seed)
    rows = []
    for t, r in ((0.05, 0.006), (0.12, 0.017), (0.3, 0.026), (0.5, 0.03), (0.64, 0.027), (0.7, 0.018), (0.72, 0.01)):
        rows.append([(r * (1 + 0.2 * math.cos(8 * q + 5 * t)) * (1 + 0.1 * a(q / TAU * 2 + t * 2)) * math.cos(q), r * (1 + 0.2 * math.cos(8 * q + 5 * t)) * math.sin(q), t * L) for q in np.linspace(0, TAU, 48, endpoint=False)])
    out = [rod("雨傘", (0, 0, 0), (0, 0, 0.06 * L), 0.004, M("舊鍍鉻"), 12, r2=0.0045), loft("雨傘", rows, m, sharp=70), rod("雨傘", (0, 0, 0.7 * L), (0, 0, 0.84 * L), 0.0055, M("舊鍍鉻"), 12)]
    out.append(lathe("雨傘束帶", [(0.0305, -0.008), (0.032, 0), (0.0305, 0.008)], (0, 0, 0.52 * L), m, 32))
    k = M("黑塑膠")
    if hook:
        out.append(tube("雨傘把", [(0, 0, 0.82 * L), (0, 0, 0.95 * L), (0.004, 0, 1.0 * L), (0.03, 0, 1.035 * L), (0.06, 0, 1.0 * L), (0.062, 0, 0.955 * L)], 0.0095, k))
    else:
        out.append(rod("雨傘把", (0, 0, 0.82 * L), (0, 0, 0.98 * L), 0.0125, k, 20))
    return [group("雨傘", out)]


def umbrella_stand(colors=("#1f2430", "#6d2f36", "#4a5a4e", "#8a93a0"), h=0.5, r=0.13, seed=1, mat=None):
    """雨傘桶：塞幾把傘，每把倒向不同邊"""
    g = random.Random(seed)
    m = mat or plastic("#5f6a70")
    out = [lathe("雨傘桶", [(0, 0.004), (r * 0.82, 0.0), (r * 0.86, 0.006), (r, h - 0.006), (r + 0.008, h), (r + 0.006, h + 0.006), (r - 0.003, h), (r * 0.84, 0.012), (0, 0.012)], (0, 0, 0), m, 44, sharp=50)]
    for i, c in enumerate(colors):
        q = TAU * i / len(colors) + 0.5
        L = g.uniform(0.78, 0.9)
        u = umbrella(c, L, seed + i, hook=i % 3 != 2)[0]
        put(u, (r * 0.35 * math.cos(q + 2.6), r * 0.35 * math.sin(q + 2.6), 0.014), 0)
        b = Vector((r * 0.8 * math.cos(q) - r * 0.35 * math.cos(q + 2.6), r * 0.8 * math.sin(q) - r * 0.35 * math.sin(q + 2.6), h))
        u.rotation_mode = "QUATERNION"
        u.rotation_quaternion = b.to_track_quat("Z", "Y") @ Matrix.Rotation(g.uniform(0, 6), 3, "Z").to_quaternion()
        out.append(u)
    return out


def basket(w=0.5, d=0.36, h=0.24, color="#8fa0a8", seed=1, stuff=True):
    """塑膠收納籃：一條一條的洞，裡面亂塞東西"""
    m = plastic(color)
    out = []
    for s in (-1, 1):
        for k in range(4):
            z = 0.02 + k * (h - 0.03) / 3.4
            out += [box("收納籃", (0, s * d / 2, z), (w, 0.005, 0.018), m, r=0.001), box("收納籃", (s * w / 2, 0, z), (0.005, d, 0.018), m, r=0.001)]
        n = 11
        out += [box("收納籃", (-w / 2 + w * i / n, s * d / 2, h / 2), (0.008, 0.006, h), m, r=0.001) for i in range(n + 1)] + [box("收納籃", (s * w / 2, -d / 2 + d * i / 8, h / 2), (0.006, 0.008, h), m, r=0.001) for i in range(9)]
        out += [box("收納籃邊", (0, s * d / 2, h), (w + 0.016, 0.014, 0.014), m, r=0.004), box("收納籃邊", (s * w / 2, 0, h), (0.014, d + 0.016, 0.014), m, r=0.004)]
    out.append(box("收納籃底", (0, 0, 0.004), (w, d, 0.006), m, r=0.001))
    if stuff:
        g = random.Random(seed)
        for i in range(5):
            b = group("籃裡的書", desk.book(0.18, 0.25, g.uniform(0.01, 0.025), g.choice(desk.BOOK), seed + i))
            out.append(put(b, (-w * 0.27 + 0.03 * i, 0.01, 0.13), 0, (0, -76 + 4 * i)))
        out.append(put(things.crumple("籃裡的布", 0.085, cloth_mat("籃裡的布", "#a89a86", "cotton_jersey", 0.12), seed, 0.7), (w * 0.24, 0.03, 0.12)))
        out.append(put(rod("捲起來的海報", (0, 0, 0), (0.0, 0.0, 0.42), 0.022, desk.paper(None, "#cfcabb", 3), 24), (w * 0.05, 0.1, 0.02), 0, (4, 8)))
        out.append(put(rod("捲起來的海報", (0, 0, 0), (0.0, 0.0, 0.36), 0.017, desk.paper(None, "#c5bda5", 4), 24), (w * 0.12, 0.08, 0.02), 0, (-6, 14)))
    return [join("收納籃", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


def trophy(tall=1.0, seed=1):
    """獎盃：金色杯身、兩個耳朵、黑底座，名牌留白"""
    gd = surface("獎盃金", "#a8843c", rough=(0.18, 0.36), metal=1, dirt=0.3, smudge=("Fingerprints006", 0.2, 0.4))
    bk = surface("獎盃座", "#241d1a", rough=(0.15, 0.3), dirt=0.15)
    h = 0.28 * tall
    out = [box("獎盃座", (0, 0, 0.02), (0.1, 0.1, 0.04), bk, r=0.003), box("獎盃座", (0, 0, 0.048), (0.075, 0.075, 0.018), bk, r=0.003), box("獎盃名牌（留白）", (0, -0.0504, 0.02), (0.06, 0.001, 0.022), gd, r=0)]
    out.append(lathe("獎盃", [(0, 0.057), (0.028, 0.057), (0.03, 0.062), (0.012, 0.075), (0.008, 0.1), (0.013, 0.11), (0.01, 0.122), (0.03, 0.14), (0.044, 0.18), (0.047, 0.057 + h * 0.8), (0.052, 0.06 + h * 0.8), (0.048, 0.06 + h * 0.8), (0.04, 0.18), (0, 0.145)], (0, 0, 0), gd, 44))
    out += [tube("獎盃耳", [(s * 0.042, 0, 0.165), (s * 0.075, 0, 0.17), (s * 0.085, 0, 0.215), (s * 0.066, 0, 0.245), (s * 0.046, 0, 0.225)], 0.0034, gd) for s in (-1, 1)]
    if tall >= 1:
        out.append(ribbon("獎盃緞帶", [(0.03, -0.035, 0.15), (0.045, -0.045, 0.12), (0.05, -0.052, 0.06), (0.058, -0.056, 0.01)], (0.7, 0.7, 0), 0.02, 0.0008, surface("緞帶紅", "#8f2a28", rough=(0.35, 0.5))))
    return [group("獎盃", out)]


def watercan(color="#5d8f76"):
    m = plastic(color)
    return [group("澆花器", [lathe("澆花器", [(0, 0.002), (0.045, 0), (0.05, 0.005), (0.05, 0.13), (0.04, 0.15), (0.03, 0.155), (0.036, 0.15), (0.045, 0.128), (0.046, 0.008), (0, 0.006)], (0, 0, 0), m, 36, sharp=60), tube("澆花器嘴", [(0.044, 0, 0.03), (0.09, 0, 0.07), (0.12, 0, 0.15), (0.15, 0, 0.175)], 0.0075, m), tube("澆花器把", [(-0.036, 0, 0.148), (-0.07, 0, 0.18), (-0.1, 0, 0.14), (-0.085, 0, 0.08), (-0.049, 0, 0.05)], 0.0065, m)])]


def microphone():
    """無線麥克風，躺著"""
    k = M("黑塑膠")
    return [group("無線麥克風", [lathe("無線麥克風", [(0, -0.12), (0.013, -0.12), (0.015, -0.116), (0.0165, 0.05), (0.02, 0.066), (0.021, 0.07), (0.0205, 0.074)], (0, 0, 0.022), k, 32, tilt=(90, 0)), lathe("麥克風頭", [(0.02, 0.074), (0.0235, 0.082), (0.0245, 0.095), (0.021, 0.113), (0.011, 0.122), (0, 0.124)], (0, 0, 0.022), surface("麥克風網", "#6d6e70", rough=(0.35, 0.5), metal=0.9, grain=0.6), 32, tilt=(90, 0)), lathe("麥克風環", [(0.0212, 0.066), (0.0235, 0.07), (0.0212, 0.074)], (0, 0, 0.022), M("舊鍍鉻"), 32, tilt=(90, 0))])]


def phonebag(w=0.6, h=0.9, cols=5, rows=6, seed=1):
    """手機袋：掛在牆上的一格一格透明口袋，插了幾支手機。號碼留白，面朝 -y"""
    g = random.Random(seed)
    m = cloth_mat("手機袋布", "#3f5166", "Fabric039", 0.2, bump=0.0008, dirt=0.2)
    clear = rooms.glass("手機袋透明", 0.05, (0.95, 0.96, 0.96), "Smear004")
    out = [things.real(sheet("手機袋", lambda u, v: ((u - 0.5) * w, -0.004 - 0.004 * math.sin(math.pi * u * 2.3) * (1 - v), (v - 0.5) * h), 20, 20, m, 0.003))]
    tag = surface("手機袋號碼牌（留白）", "#c9c5b6", rough=(0.5, 0.7), dirt=0.2)
    pw, ph = w / cols, (h - 0.06) / rows
    for i in range(cols):
        for j in range(rows):
            x, z = -w / 2 + pw * (i + 0.5), -h / 2 + 0.02 + ph * j
            out.append(things.real(sheet("手機袋口袋", lambda u, v: (x + (u - 0.5) * pw * 0.9, -0.009 - 0.009 * math.sin(math.pi * u) * (0.4 + 0.6 * v), z + v * ph * 0.62), 8, 5, clear, 0.0)))
            out.append(box("手機袋號碼牌（留白）", (x, -0.0085, z + ph * 0.75), (0.03, 0.001, 0.016), tag, r=0))
            if g.random() < 0.62:
                c = g.choice(("#1b1c1f", "#c5c2ba", "#4a5a6a", "#8a6f6a", "#2f3b36"))
                out.append(put(slab("袋裡的手機", (0, 0, 0), (0.07, 0.008, 0.145), surface("手機殼" + c, c, rough=(0.15, 0.35), dirt=0.1), 0.009, 0.002, face="y"), (x, -0.0135, z + 0.078), 0, (0, g.uniform(-4, 4))))
    out += [rod("手機袋桿", (-w / 2 - 0.02, -0.006, h / 2), (w / 2 + 0.02, -0.006, h / 2), 0.006, M("木柄"), 14)]
    out += [tube("手機袋繩", [(-w / 2, -0.004, h / 2), (0, -0.002, h / 2 + 0.09), (w / 2, -0.004, h / 2)], 0.002, M("白線"), smooth=False)]
    return [join("手機袋", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in out])]
