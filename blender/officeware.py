"""辦公家具：桌、椅、沙發、影印機、飲水機、電扇、屏風、鐵架、紙箱。教職員辦公室、銀行、公司共用。
跟灰模同一套規矩：做在原點、底貼地；家具的背靠 +y、正面朝 -y；椅子反過來，椅背在 -y、人朝 +y 坐。"""
import math
import random

import numpy as np
from mathutils import Matrix

import desk
import furniture as fu
import kit
import rooms
import things
from desk import bent
from furniture import ribbon
from kit import box, group, lathe, loft, new, put, rod, slab, surface, tube
from rooms import join
from things import M, TAU, Wave, plastic, strands

PF = ("Fingerprints006", 0.5, 0.25)


# ---------- 小工具 ----------
def outline(w, d, e=0.32, n=72):
    """圓角方形的一圈。e 越小越方"""
    out = []
    for i in range(n):
        q = TAU * i / n
        q += 0.17 * math.sin(4 * q)
        c, s = math.cos(q), math.sin(q)
        out.append((math.copysign(abs(c) ** e, c) * w / 2, math.copysign(abs(s) ** e, s) * d / 2))
    return out


def creases(w, d, n, seed):
    """坐久的皮：從邊邊往中間走的細摺痕，兩側微微鼓起來。回傳 f(x, y) = 高低差（公尺）"""
    g, L = random.Random(seed), []
    for i in range(n):
        q = TAU * (i + g.uniform(-0.35, 0.35)) / n
        s = 0.47 / max(abs(math.cos(q)), abs(math.sin(q)))
        x, y = w * s * math.cos(q), d * s * math.sin(q)
        L.append((x, y, math.atan2(-y, -x) + g.uniform(-0.75, 0.75), g.uniform(0.18, 0.5) * min(w, d), g.uniform(-0.3, 0.3), g.uniform(0.006, 0.012), g.uniform(0.0009, 0.0024)))

    def f(X, Y):
        z = np.zeros_like(X)
        for x, y, a, l, bend, wide, deep in L:
            u, v = (X - x) * math.cos(a) + (Y - y) * math.sin(a), (Y - y) * math.cos(a) - (X - x) * math.sin(a)
            t = np.clip((u / l + 0.12) / 1.12, 0, 1)
            q = (v - bend * l * t * t) / (wide * (1 - 0.45 * t))
            z -= deep * np.sin(math.pi * t) ** 0.8 * (1 - 1.1 * q * q) * np.exp(-q * q)
        return z
    return f


def cushion(name, w, d, h, mat, e=0.3, rr=None, bulge=0.012, dip=0.0, seed=1, n=72, piping=None, wave=0.003, flat=False, worn=0):
    """墊子：邊緣圓、中間鼓、坐久了有點凹、每個都不太一樣。底在 z=0。flat：底是平的（底座、扶手）；worn：坐出來的摺痕有幾條"""
    n = 280 if worn else n
    fold = creases(w, d, worn, seed) if worn else None
    rr = rr or h * 0.42
    a, b = Wave(seed, 3, 0.25, 1.0), Wave(seed + 31, 3, 0.25, 1.0)      # 起伏要慢，太密會變成一格一格的
    O, C, rings = outline(w, d, e, n), outline(w, d, 1.0, n), []

    def ring(ins, z, k, top):
        R = []
        for (x, y), (ox, oy) in zip(O, C):
            q = min(1.0, k * 1.3)                                # 越往中間越圓，不然四個角會拉出一個 X
            x, y = x + (ox - x) * q, y + (oy - y) * q
            fx, fy = max(0.0, 1 - 2 * ins / w), max(0.0, 1 - 2 * ins / d)
            x2, y2 = x * fx * (1 - k), y * fy * (1 - k)
            u, v = 2 * x2 / w, 2 * y2 / d
            up = bulge * (1 - u * u) * (1 - v * v) - dip * math.exp(-(u * u * 2.6 + v * v * 2.2)) if top else 0
            R.append((x2 + wave * 0.6 * a(v + z * 3), y2 + wave * 0.6 * b(u + z * 2), z + up + (wave * (a(u * 0.9 + v * 0.55) + b(v * 0.8 - u * 0.6)) if top else 0)))
        return R
    if flat:
        rings += [ring(0.004, 0, k, False) for k in (1.0, 0.5, 0.0)] + [ring(0, 0.004, 0, False)]
    else:
        rings += [ring(rr, 0, k, False) for k in (1.0, 0.5, 0.0)]
        rings += [ring(rr * (1 - math.sin(q)), rr * (1 - math.cos(q)), 0, False) for q in np.linspace(0, math.pi / 2, 7)[1:]]
    rings += [ring(rr * (1 - math.cos(q)), h - rr + rr * math.sin(q), 0, q > 0.7) for q in np.linspace(0, math.pi / 2, 8)]
    rings += [ring(rr, h, k, True) for k in np.linspace(0.06, 1.0, 40 if worn else 16)]      # 圈數太少，中間會皺成一顆星星
    if worn:
        for i in range(len(rings) - 41, len(rings)):
            X, Y, Z = np.array(rings[i]).T
            rings[i] = list(zip(X, Y, Z + fold(X, Y)))
    out = [loft(name, rings, mat, cap=(False, False), sharp=180)]
    if piping:
        for z, f in ((h - rr * 0.32, 0.27), (rr * 0.32, 0.27)) if not flat else ((h - rr * 0.32, 0.27),):
            ins = rr * f
            out.append(tube(name, [(x * (1 - 2 * ins / w), y * (1 - 2 * ins / d), z) for x, y in O], piping, mat, cyclic=True))
    return join(name, [things.real(o) if o.type != "MESH" else o for o in out])


def stand(ob, at=(0, 0, 0), rx=0, ry=0, rz=0):
    """把躺著的墊子立起來"""
    ob.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Rotation(math.radians(ry), 4, "Y") @ Matrix.Rotation(math.radians(rx), 4, "X") @ ob.matrix_world
    return ob


def leather(color="#2f2925"):
    return surface("皮 " + color, color, "Plastic012A", 0.16, detail=0.5, rough=(0.3, 0.5), bump=0.0005, dirt=0.25, smudge=("SurfaceImperfections016", 0.5, 0.35), scratch=("Scratches002", 0.5, 0.3), spec=0.45)


def vinyl(color="#2b2c2e"):
    """人造皮的椅面：繃緊的，不會皺。常坐的地方磨亮，有細刮痕"""
    return surface("人造皮 " + color, color, "Plastic012A", 0.11, detail=0.35, rough=(0.34, 0.55), bump=0.0003, dirt=0.3, smudge=("Fingerprints003", 0.7, 0.18), scratch=("Scratches002", 0.5, 0.2), spec=0.4)


def steel(color="#9a9c98"):
    return surface("烤漆鐵 " + color, color, "Plastic012A", 0.14, detail=0.25, rough=(0.34, 0.52), bump=0.00012, dirt=0.18, low=0.3, smudge=PF, scratch=("Scratches002", 0.6, 0.3))


def pull(x, y, z, w=0.13, mat=None):
    """抽屜的凹把手"""
    return [box("把手凹槽", (x, y - 0.0012, z), (w, 0.004, 0.024), M("橡膠黑"), r=0.001), box("把手", (x, y - 0.005, z + 0.011), (w + 0.006, 0.01, 0.005), mat or M("鋁"), r=0.0015)]


# ---------- 桌 ----------
def officedesk(top="#b7b0a0", body="#9a9c98", w=1.2, d=0.7, right=True, seed=0):
    """OA 辦公桌：美耐板桌面、鐵腳、三個抽屜"""
    t = surface("辦公桌面 " + top, top, "Plastic004", 0.6, detail=0.35, rough=(0.3, 0.5), bump=0.00012, dirt=0.22, smudge=("Fingerprints003", 0.55, 0.45), scratch=("SurfaceImperfections005", 0.7, 0.4), spots=0.25)
    s, e = steel(body), surface("桌邊條", "#55544f", rough=(0.4, 0.55), dirt=0.2)
    k = 1 if right else -1
    out = [slab("辦公桌", (0, 0, 0.7365), (w - 0.004, d - 0.004, 0.005), t, 0.02, 0.0012), slab("辦公桌", (0, 0, 0.7235), (w, d, 0.021), e, 0.022, 0.004)]
    for x in (-1, 1):
        out += [box("辦公桌", (x * (w / 2 - 0.018), 0.0, 0.36), (0.03, d - 0.06, 0.70), s, r=0.003), box("桌腳墊", (x * (w / 2 - 0.018), -d / 2 + 0.08, 0.006), (0.024, 0.04, 0.012), M("橡膠黑"), r=0.002), box("桌腳墊", (x * (w / 2 - 0.018), d / 2 - 0.08, 0.006), (0.024, 0.04, 0.012), M("橡膠黑"), r=0.002)]
    out.append(box("辦公桌", (0, d / 2 - 0.035, 0.45), (w - 0.07, 0.014, 0.5), s, r=0.002))
    x, pw = k * (w / 2 - 0.235), 0.39
    out.append(box("抽屜櫃", (x, 0.0, 0.385), (pw, d - 0.12, 0.645), s, r=0.003))
    y = -d / 2 + 0.054
    for z, h in ((0.625, 0.15), (0.467, 0.15), (0.225, 0.318)):
        out.append(slab("抽屜", (x, y, z), (pw - 0.016, 0.014, h - 0.008), s, 0.004, 0.0025, face="y"))
        out += pull(x, y - 0.007, z + h / 2 - 0.035, mat=s)
    out.append(lathe("抽屜鎖", [(0.0085, 0), (0.0085, 0.003), (0.004, 0.0035), (0, 0.0025)], (x + pw / 2 - 0.035, y - 0.007, 0.683), M("舊鍍鉻"), 24, tilt=(90, 0)))
    out.append(lathe("出線孔", [(0.032, 0.7392), (0.032, 0.7404), (0.024, 0.7404), (0.024, 0.7393), (0, 0.7393)], (-k * (w / 2 - 0.1), d / 2 - 0.07, 0), M("黑塑膠"), 32))
    return [group("辦公桌", out)]


def deskscreen(w=1.2, h=0.4, color="#7d8a8c", z0=0.74, foot=True, cap=0.0, t=0.028, notes=(), name="桌上隔板", seed=1):
    """鋼板屏風：鋁框包一圈，兩面烤漆，有刮痕和手印。notes：用磁鐵或膠帶貼在上面的小紙 (x, z, 寬, 高, 哪一面)"""
    f = surface("屏風鋼板 " + color, color, "Plastic012A", 0.14, detail=0.3, rough=(0.4, 0.6), bump=0.00014, dirt=0.28, smudge=("SurfaceImperfections016", 0.6, 0.3), scratch=("Scratches002", 0.7, 0.35), spec=0.4)
    a = M("鋁")
    out = [box(name, (0, 0, z0 + h / 2), (w - 0.03, t - 0.004, h - 0.03), f, r=0.004)]
    out += [slab(name + "框", (x, 0, z0 + h / 2), (0.02, t, h), a, 0.003, 0.002, face="x") for x in (-w / 2 + 0.01, w / 2 - 0.01)]
    out += [box(name + "框", (0, 0, z), (w - 0.036, t, 0.02), a, r=0.003) for z in (z0 + h - 0.01, z0 + 0.01)]
    if foot:
        out += [box(name + "夾", (x, 0, z0 - 0.012), (0.05, t + 0.02, 0.03), M("深灰塑膠"), r=0.004) for x in (-w * 0.36, w * 0.36)]
    if cap:
        out.append(box(name + "蓋", (0, 0, z0 + h + cap / 2), (w + 0.01, t + 0.014, cap), surface("屏風蓋", "#6b665c", rough=(0.4, 0.55), dirt=0.2), r=0.004))
    g = random.Random(seed)
    for i, (x, z, a_, b_, s) in enumerate(notes):
        q = fu.pinned(a_, b_, ("表格", "橫線", "課本", None)[i % 4], seed + i, color=("#d5d1c4", "#d8cf9e", "#cfd6d2", "#dcd8cf")[i % 4], pins=False, tape=i % 2 == 1)
        if i % 2 == 0:
            c = g.choice(("#a5443c", "#3f6f9a", "#c2a03f", "#3b3c3e"))
            q = q + [lathe("磁鐵", [(0.011, 0), (0.011, 0.005), (0.009, 0.007), (0, 0.007)], (g.uniform(-0.01, 0.01), -0.0032, b_ / 2 - 0.018), surface("磁鐵" + c, c, rough=(0.25, 0.4), dirt=0.2), 20, tilt=(90, 0))]
            q = [group("貼著的紙", q)]
        out += [put(o, (x, s * (t / 2 + 0.002), z), 0 if s < 0 else 180, (0, g.uniform(-3, 3))) for o in (q if isinstance(q, list) else [q])]
    return [group(name, out)]


def bossdesk(color="#5a3d28", w=1.8, d=0.85, name="主管桌"):
    """深色木紋大桌：桌墊、側板、前板有一道凹線、抽屜"""
    wd = surface("主管桌木皮 " + color, color, "oak_veneer_01", 0.9, keep=0.25, detail=0.9, rough=(0.2, 0.36), bump=0.00012, coat=0.25, dirt=0.12, smudge=("Fingerprints003", 0.5, 0.4), scratch=("SurfaceImperfections005", 0.7, 0.25), turn=(0, 0, math.pi / 2))
    wv = surface("主管桌木皮直 " + color, color, "oak_veneer_01", 0.9, keep=0.25, detail=0.9, rough=(0.24, 0.4), coat=0.2, dirt=0.15, low=0.25, turn=(math.pi / 2, 0, 0))
    out = [slab(name, (0, 0, 0.737), (w, d, 0.036), wd, 0.012, 0.006)]
    out += [box(name, (x, 0, 0.36), (0.05, d - 0.08, 0.715), wv, r=0.003) for x in (-w / 2 + 0.1, w / 2 - 0.1)]
    out += [box(name, (0, d / 2 - 0.1, 0.42), (w - 0.25, 0.025, 0.59), wv, r=0.002), box(name, (0, d / 2 - 0.085, 0.42), (w - 0.6, 0.012, 0.4), wv, r=0.004)]
    for x in (-w / 2 + 0.345, w / 2 - 0.345):
        out.append(box("抽屜櫃", (x, 0.02, 0.42), (0.42, d - 0.24, 0.58), wv, r=0.002))
        for z, h in ((0.62, 0.16), (0.45, 0.16), (0.235, 0.24)):
            out.append(box("抽屜", (x, -d / 2 + 0.133, z), (0.405, 0.018, h - 0.01), wv, r=0.003))
            out.append(tube("抽屜把手", [(x - 0.05, -d / 2 + 0.124, z), (x - 0.05, -d / 2 + 0.1, z), (x + 0.05, -d / 2 + 0.1, z), (x + 0.05, -d / 2 + 0.124, z)], 0.0045, M("舊鍍鉻"), smooth=False))
    out.append(slab("桌墊", (0.0, -d / 2 + 0.24, 0.7566), (0.62, 0.42, 0.003), leather("#26282a"), 0.012, 0.001))
    return [group(name, out)]


# ---------- 椅 ----------
def star(z, mat="黑塑膠", chrome=False, R=0.29, seed=4):
    """五爪腳加輪子、氣壓棒。z：升到多高"""
    bk, m = M("黑塑膠"), M("鍍鉻") if chrome else M(mat)
    out = [rod("氣壓棒", (0, 0, 0.09), (0, 0, 0.25), 0.026, bk), rod("氣壓棒", (0, 0, 0.25), (0, 0, z), 0.014, M("鍍鉻"))]
    out.append(lathe("五爪", [(0, 0), (0.045, 0), (0.05, 0.012), (0.046, 0.05), (0.034, 0.062), (0, 0.062)], (0, 0, 0.066), m, 32))
    g = random.Random(seed)
    for i in range(5):
        a = math.radians(i * 72 + 36)
        d, e = np.array((-math.sin(a), math.cos(a), 0)), np.array((math.cos(a), math.sin(a), 0))
        rows = []
        for t, w, top, bot in ((0.03, 0.027, 0.124, 0.078), (0.11, 0.024, 0.117, 0.076), (0.2, 0.02, 0.1, 0.071), (R - 0.02, 0.0175, 0.086, 0.066), (R + 0.002, 0.012, 0.08, 0.067)):
            rows.append([tuple(d * t + e * w * cx + np.array((0, 0, bot if cy < 0 else top - 0.007 * abs(cx) ** 2))) for cx, cy in ((-1, -1), (-1, 1), (-0.55, 1), (0, 1), (0.55, 1), (1, 1), (1, -1))])
        out.append(loft("五爪", rows, m, sharp=50))
        c, q = d * (R - 0.01), math.radians(g.uniform(0, 360))
        f, r = np.array((-math.sin(q), math.cos(q), 0)), np.array((math.cos(q), math.sin(q), 0))
        out.append(rod("輪子", tuple(c + (0, 0, 0.066)), tuple(c + (0, 0, 0.045)), 0.0055, M("鐵灰")))
        v = c + f * 0.014
        for s in (-1, 1):
            out.append(rod("輪子", tuple(v + r * s * 0.006 + (0, 0, 0.025)), tuple(v + r * s * 0.022 + (0, 0, 0.025)), 0.025, bk, 28, r_edge=0.004))
        out.append(rod("輪子", tuple(v - r * 0.024 + (0, 0, 0.025)), tuple(v + r * 0.024 + (0, 0, 0.025)), 0.006, M("深灰塑膠"), 14))
    return out


def bow(ob, k, axis=0, along=1):
    """整塊往前彎一點（椅背貼著人的弧度）：沿著 axis 離中間越遠，往 along 方向越多"""
    W = np.array(ob.matrix_world)
    n = len(ob.data.vertices)
    a = np.zeros(n * 3)
    ob.data.vertices.foreach_get("co", a)
    P = a.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
    P[:, along] += k * P[:, axis] ** 2
    ob.data.vertices.foreach_set("co", ((P - W[:3, 3]) @ np.linalg.inv(W[:3, :3]).T).ravel())
    ob.data.update()
    return ob


def taskchair(color="#39424c", arms=True, seat=0.455, seed=1):
    """皮面打字椅：坐墊、椅背都是泡棉包人造皮，後面黑色塑膠殼，圈圈扶手。椅背上緣大約 1.0 公尺高"""
    f, bk = vinyl(color), M("黑塑膠")
    s = stand(cushion("椅子坐墊", 0.475, 0.455, 0.078, f, e=0.42, rr=0.03, bulge=0.006, dip=0.012, seed=seed, wave=0.002), (0, 0, seat - 0.062))
    out = [s, slab("椅子底殼", (0, 0, seat - 0.066), (0.44, 0.42, 0.018), bk, 0.09, 0.008), slab("椅子機構", (0, -0.02, seat - 0.1), (0.17, 0.24, 0.05), bk, 0.025, 0.008)]
    b = stand(cushion("椅子靠背", 0.43, 0.4, 0.062, f, e=0.4, rr=0.026, bulge=0.012, seed=seed + 5, wave=0.002), (0, -0.262, seat + 0.33), 97)
    sh = stand(cushion("椅背殼", 0.40, 0.37, 0.022, bk, e=0.4, rr=0.009, bulge=0.006, seed=seed + 6, wave=0.0), (0, -0.27, seat + 0.33), 97)
    out += [bow(b, 0.8), bow(sh, 0.8)]
    sp = [(0, -0.1, seat - 0.1), (0, -0.24, seat - 0.105), (0, -0.312, seat - 0.02), (0, -0.318, seat + 0.12), (0, -0.312, seat + 0.32)]
    out.append(ribbon("椅背脊柱", sp, (1, 0, 0), 0.055, 0.016, bk))
    if arms:
        for x in (-1, 1):
            P = [(x * 0.2, 0.1, seat - 0.085), (x * 0.262, 0.1, seat - 0.075), (x * 0.285, 0.115, seat + 0.05), (x * 0.28, 0.1, seat + 0.185), (x * 0.278, 0.0, seat + 0.2), (x * 0.278, -0.13, seat + 0.195), (x * 0.283, -0.155, seat + 0.05), (x * 0.262, -0.11, seat - 0.075), (x * 0.2, -0.1, seat - 0.085)]
            out.append(ribbon("椅子扶手", P, [(0, 1, 0), (0, 1, 0), (0.0, 1, 0.2), (0.6, 0.6, 0), (1, 0, 0), (1, 0, 0), (0, 1, 0.2), (0, 1, 0), (0, 1, 0)], 0.034, 0.02, bk, res=8))
            out.append(slab("扶手墊", (x * 0.278, -0.015, seat + 0.216), (0.055, 0.24, 0.022), surface("扶手墊", "#1d1d1e", "Plastic012A", 0.08, detail=0.3, rough=(0.5, 0.7), bump=0.0002, dirt=0.3), 0.025, 0.007))
    out += star(seat - 0.12, seed=seed)
    out += [rod("椅子拉桿", (0.06, 0.03, seat - 0.105), (0.24, 0.04, seat - 0.108), 0.0045, bk), slab("椅子拉桿", (0.255, 0.04, seat - 0.108), (0.05, 0.022, 0.008), bk, 0.008, 0.003)]
    return [group("辦公椅", out)]


def meshchair(arms=True, seat="#2e3033"):
    """網背椅：沿用攝影棚的椅子，加扶手。回傳兩件（椅子、椅背的網）"""
    import hall
    from kit import MATS
    N = {k: M(k) for k in ("黑塑膠", "鍍鉻", "鐵灰", "深灰塑膠")}
    N["坐墊布"] = vinyl(seat)                                     # hall.chair 用這個名字找椅面的材質
    N["椅背網"] = MATS.get("椅背網") or surface("椅背網", "#232427", rough=(0.6, 0.75), alpha=hall.mesh_holes, spec=0.3)
    ob, net = hall.chair({}, N, (0, 0), 0)
    if not arms:
        return [ob, net]
    bk, z, out = M("黑塑膠"), 0.4625, [ob]
    for x in (-1, 1):
        out += [ribbon("椅子扶手", [(x * 0.16, -0.03, z - 0.095), (x * 0.25, -0.03, z - 0.09), (x * 0.272, -0.03, z - 0.02), (x * 0.272, -0.03, z + 0.19)], [(0, 1, 0)] * 4, 0.05, 0.018, bk, res=8), slab("扶手墊", (x * 0.272, -0.01, z + 0.2), (0.075, 0.24, 0.026), M("深灰塑膠"), 0.03, 0.008)]
    return [group("辦公椅", out), net]


def stackchair(color="#4a5258"):
    """會議椅、客椅：鍍鉻圓管腳，人造皮的坐墊和椅背"""
    f, c = vinyl(color), M("舊鍍鉻")
    out = []
    for x in (-1, 1):
        out.append(bent("客椅腳", [(x * 0.215, 0.215, 0.012), (x * 0.215, 0.2, 0.425), (x * 0.215, -0.17, 0.425), (x * 0.205, -0.275, 0.84)], 0.0115, c, 0.05))
        out.append(bent("客椅腳", [(x * 0.215, -0.06, 0.413), (x * 0.215, -0.245, 0.012)], 0.0115, c, 0.02))
        out += [rod("腳套", (x * 0.215, y, 0), (x * 0.215, y * 0.996, 0.03), 0.0145, M("橡膠黑"), 18) for y in (0.216, -0.243)]
    out.append(rod("客椅橫桿", (-0.215, 0.1, 0.413), (0.215, 0.1, 0.413), 0.009, c, 16))
    out.append(stand(cushion("客椅坐墊", 0.455, 0.44, 0.055, f, e=0.4, rr=0.022, bulge=0.006, dip=0.01, seed=3, wave=0.002), (0, 0.0, 0.432)))
    out.append(bow(stand(cushion("客椅靠背", 0.43, 0.32, 0.038, f, e=0.42, rr=0.016, bulge=0.008, seed=4, wave=0.002), (0, -0.215, 0.69), 103), 0.5))
    return [group("會議椅", out)]


def bosschair(color="#1f1c1b", seat=0.47):
    """主管椅：黑皮、一條一條鼓鼓的，高椅背、頭靠、金屬五爪"""
    k, out = leather(color), []
    for i, (h, w, t) in enumerate(((0.17, 0.5, 0.10), (0.165, 0.52, 0.105), (0.165, 0.52, 0.1), (0.16, 0.5, 0.095), (0.18, 0.44, 0.115))):
        z = seat + 0.09 + i * 0.158
        y = -0.255 - 0.02 * math.sin(math.pi * i / 4) - 0.022 * max(0, i - 2) - (0.0 if i < 4 else -0.012)
        out.append(bow(stand(cushion("主管椅靠背", w, h, t, k, e=0.3, rr=t * 0.42, bulge=0.016, seed=20 + i, wave=0.003), (0, y, z), 96 + 1.5 * i), 0.45))
    out.append(bow(stand(cushion("主管椅背板", 0.5, 0.84, 0.05, k, e=0.32, rr=0.02, bulge=0.012, seed=31, wave=0.002), (0, -0.31, seat + 0.42), 98), 0.45))
    for i in range(3):
        out.append(stand(cushion("主管椅坐墊", 0.52, 0.175, 0.115, k, e=0.3, rr=0.048, bulge=0.014, dip=0.012 if i < 2 else 0.0, seed=40 + i, wave=0.003), (0, -0.155 + 0.17 * i, seat - 0.075 - (0.008 if i == 2 else 0))))
    out.append(slab("主管椅底", (0, 0, seat - 0.085), (0.5, 0.48, 0.03), M("黑塑膠"), 0.06, 0.01))
    for x in (-1, 1):
        out.append(bent("主管椅扶手", [(x * 0.24, 0.16, seat - 0.08), (x * 0.31, 0.17, seat - 0.05), (x * 0.315, 0.18, seat + 0.18), (x * 0.31, -0.14, seat + 0.2), (x * 0.28, -0.28, seat + 0.16)], 0.014, M("鍍鉻"), 0.06, 8))
        out.append(stand(cushion("扶手皮墊", 0.062, 0.27, 0.04, k, e=0.4, rr=0.016, bulge=0.006, seed=50, wave=0.001), (x * 0.312, 0.02, seat + 0.185)))
    out += star(seat - 0.1, chrome=True, R=0.31, seed=9)
    return [group("主管椅", out)]


# ---------- 沙發、茶几 ----------
def sofa(w=1.8, seats=2, d=0.78, mat=None, seed=1, name="三人沙發"):
    """皮沙發：底座、扶手、坐墊、靠墊分開，坐墊坐久了有凹，邊上有滾條"""
    m = mat or leather("#33291f")
    sw = (w - 0.28) / seats
    out = [stand(cushion("沙發底座", w - 0.04, d - 0.06, 0.25, m, e=0.14, rr=0.02, bulge=0, seed=seed, wave=0.001, flat=True), (0, 0.01, 0.09))]
    for x in (-1, 1):
        out.append(stand(cushion("沙發扶手", 0.15, d - 0.02, 0.5, m, e=0.2, rr=0.045, bulge=0.008, seed=seed + 2 + x, wave=0.003, flat=True, piping=0.003), (x * (w / 2 - 0.075), 0, 0.09)))
        for y in (-d / 2 + 0.09, d / 2 - 0.09):
            out.append(rod("沙發腳", (x * (w / 2 - 0.12), y, 0), (x * (w / 2 - 0.12), y, 0.095), 0.02, M("舊鍍鉻"), 24, r2=0.024))
    out.append(stand(cushion("沙發後板", w - 0.3, 0.12, 0.66, m, e=0.2, rr=0.04, bulge=0, seed=seed + 5, wave=0.002, flat=True), (0, d / 2 - 0.075, 0.09)))
    for i in range(seats):
        x = (i - (seats - 1) / 2) * sw
        out.append(stand(cushion("沙發坐墊", sw - 0.008, d - 0.2, 0.145, m, e=0.17, rr=0.045, bulge=0.02, dip=0.03 if i % 2 == 0 else 0.02, seed=seed + 7 + i, wave=0.006, piping=0.003, worn=11), (x, -0.075, 0.325)))
        out.append(stand(cushion("沙發靠墊", sw - 0.012, 0.44, 0.15, m, e=0.2, rr=0.055, bulge=0.03, dip=0.012, seed=seed + 17 + i, wave=0.007, piping=0.003, worn=8), (x, 0.25, 0.655), 79))
    return [group(name, out)]


def teatable(w=1.0, d=0.55, top="玻璃"):
    """茶几：深色木框、玻璃或木頭桌面、下面一層放雜誌"""
    wd = surface("茶几木", "#4c3524", "oak_veneer_01", 0.8, keep=0.25, rough=(0.25, 0.42), dirt=0.15, coat=0.15, smudge=("Fingerprints003", 0.5, 0.3), scratch=("Scratches005", 0.8, 0.3))
    out = [slab("茶几", (0, 0, 0.402), (w, d, 0.03), wd, 0.012, 0.004)]
    out += [box("茶几腳", (x * (w / 2 - 0.05), y * (d / 2 - 0.05), 0.195), (0.05, 0.05, 0.385), wd, r=0.004) for x in (-1, 1) for y in (-1, 1)]
    out += [box("茶几橫木", (0, y * (d / 2 - 0.05), 0.36), (w - 0.15, 0.02, 0.05), wd, r=0.002) for y in (-1, 1)]
    out.append(box("茶几下層", (0, 0, 0.12), (w - 0.12, d - 0.12, 0.016), wd, r=0.002))
    if top == "玻璃":
        out.append(slab("茶几玻璃", (0, 0, 0.4195), (w - 0.02, d - 0.02, 0.005), surface("茶几玻璃", "#0f1513", rough=(0.02, 0.07), smudge=("Fingerprints003", 0.45, 0.4), spec=0.6), 0.012, 0.0015))
    return [group("茶几", out)]


# ---------- 機器 ----------
def copier(seed=1):
    """落地影印機：四個紙匣、中間出紙口、上面掃描和自動送稿、右前方一塊斜的面板、左邊手送紙盤"""
    lt, dk, md = surface("影印機淺灰", "#b4b3ab", "Plastic012A", 0.12, detail=0.25, rough=(0.42, 0.58), bump=0.00016, dirt=0.25, smudge=PF), surface("影印機深灰", "#4a4c4e", "Plastic012A", 0.12, detail=0.3, rough=(0.42, 0.6), bump=0.0002, dirt=0.15, smudge=PF), M("橡膠黑")
    pp = desk.paper()
    out = [slab("影印機", (0, 0.0, 0.36), (0.6, 0.6, 0.66), lt, 0.02, 0.004)]
    for i in range(4):
        z = 0.125 + 0.145 * i
        out.append(slab("紙匣", (0, -0.304, z), (0.545, 0.016, 0.134), dk if i % 2 else lt, 0.006, 0.003, face="y"))
        out += [box("紙匣把手", (0, -0.3125, z + 0.03), (0.2, 0.004, 0.026), md, r=0.001), box("紙匣標籤", (0.2, -0.3126, z + 0.03), (0.06, 0.001, 0.022), pp, r=0)]
    out += [box("影印機", (0, 0.2, 0.765), (0.6, 0.2, 0.15), lt, r=0.004), box("影印機", (0.259, -0.1, 0.765), (0.08, 0.398, 0.149), lt, r=0.004), box("出紙盤", (-0.04, -0.08, 0.702), (0.5, 0.42, 0.012), dk, r=0.002, tilt=(6, 0))]
    out.append(put(join("印出來的紙", desk.pile(6, (0.21, 0.297), [pp], seed, 1.0)), (-0.06, -0.09, 0.712), 90, (0, -6)))
    out += [slab("掃描台", (0, 0.0, 0.885), (0.6, 0.58, 0.09), lt, 0.018, 0.004), box("掃描台縫", (0, 0.0, 0.932), (0.585, 0.565, 0.006), md, r=0)]
    out += [slab("送稿機", (-0.02, 0.02, 0.985), (0.55, 0.5, 0.1), lt, 0.03, 0.012), slab("送稿盤", (0.06, 0.0, 1.055), (0.36, 0.3, 0.012), dk, 0.012, 0.004, tilt=(0, 9)), box("送稿機蓋", (-0.2, 0.02, 1.042), (0.13, 0.46, 0.05), dk, r=0.012)]
    out += [box("放好的稿子", (0.07, 0.0, 1.066), (0.297, 0.21, 0.003), pp, r=0, tilt=(0, 9))]
    # 面板：斜斜的，螢幕亮著，旁邊幾顆按鈕
    P = [slab("面板", (0, 0, 0), (0.3, 0.17, 0.026), dk, 0.012, 0.005), box("面板螢幕", (-0.05, 0.005, 0.0135), (0.15, 0.105, 0.002), desk.screen_glow("影印機螢幕", {"L1": 1.6, "L2": 1.6}, (0.75, 0.9, 1.1)), r=0)]
    P += [lathe("面板按鈕", [(0.0075, 0), (0.0075, 0.003), (0.006, 0.004), (0, 0.004)], (0.062 + 0.026 * (i % 3), 0.045 - 0.026 * (i // 3), 0.013), lt if i != 8 else surface("開始鍵", "#3f8a63", rough=(0.35, 0.5)), 18) for i in range(9)]
    q = group("影印機面板", P)
    out.append(stand(q, (0.12, -0.35, 0.94), 24))
    # 左邊打開的手送紙盤
    out += [box("手送紙盤", (-0.4, -0.02, 0.6), (0.22, 0.34, 0.012), lt, r=0.003, tilt=(0, 24)), box("手送紙", (-0.385, -0.02, 0.6165), (0.2, 0.21, 0.003), pp, r=0, tilt=(0, 24))]
    out += [rod("影印機輪", (x, y - 0.012, 0.025), (x, y + 0.012, 0.025), 0.025, md, 20) for x in (-0.25, 0.25) for y in (-0.24, 0.24)]
    return [group("影印機", out)]


def dispenser(on=None, cups=True):
    """落地飲水機：出水口凹進去、冷溫熱三個鈕、滴水盤，旁邊一管紙杯"""
    w, d = 0.32, 0.36
    lt, dk = surface("飲水機白", "#c3c1b8", rough=(0.3, 0.46), dirt=0.2, low=0.35, smudge=("Fingerprints006", 0.6, 0.35)), surface("飲水機灰", "#55585a", rough=(0.3, 0.45), dirt=0.15, smudge=PF)
    out = [slab("飲水機", (0, 0, 0.365), (w, d, 0.67), lt, 0.018, 0.004), slab("飲水機", (0, 0, 1.08), (w, d, 0.28), lt, 0.018, 0.004), box("飲水機", (0, 0.1, 0.82), (w - 0.004, d - 0.2, 0.26), dk, r=0.002)]
    out += [box("飲水機側邊", (x * (w / 2 - 0.02), -0.05, 0.82), (0.038, d - 0.105, 0.25), lt, r=0.003) for x in (-1, 1)]
    out += [box("滴水盤", (0, -0.1, 0.707), (0.23, 0.13, 0.014), M("不鏽鋼"), r=0.003)] + [box("滴水盤條", (0, -0.15 + 0.0165 * i, 0.7155), (0.21, 0.005, 0.003), M("橡膠黑"), r=0) for i in range(7)]
    for i, c in enumerate(("#a8413a", "#c9c6bc", "#3c6f9c")):
        x = -0.07 + 0.07 * i
        out += [lathe("出水口", [(0.011, 0), (0.013, 0.004), (0.013, 0.03), (0.009, 0.036), (0, 0.036)], (x, -0.085, 0.905), M("舊鍍鉻"), 20), slab("出水按鈕", (x, -d / 2 - 0.004, 1.0), (0.042, 0.012, 0.028), surface("出水鈕" + c, c, rough=(0.3, 0.45), dirt=0.15), 0.006, 0.003, face="y")]
        if on:
            out.append(box("飲水機燈", (x, -d / 2 - 0.001, 1.032), (0.008, 0.003, 0.004), rooms.lit("飲水機燈%d" % i, ((1, 0.25, 0.1), (0.3, 1, 0.3), (0.3, 0.6, 1))[i], {k: 5.0 for k in on}), r=0))
    out += [slab("飲水機面板", (0, -d / 2 - 0.0005, 1.09), (w - 0.04, 0.006, 0.2), dk, 0.012, 0.002, face="y"), box("飲水機百葉", (0, -d / 2 - 0.001, 0.2), (0.2, 0.004, 0.16), dk, r=0.001)]
    out.append(box("飲水機底", (0, 0.012, 0.0155), (w - 0.05, d - 0.06, 0.031), M("黑塑膠"), r=0.002))
    if cups:
        out += [kit.lathe("紙杯筒", [(0.0425, 0.0), (0.043, 0.002), (0.043, 0.42), (0.036, 0.428)], (w / 2 + 0.05, -0.02, 0.74), rooms.glass("紙杯筒", 0.10, (0.80, 0.85, 0.87)), 40), kit.lathe("紙杯筒口", [(0.0435, 0), (0.046, 0.002), (0.046, 0.014), (0.0435, 0.016)], (w / 2 + 0.05, -0.02, 0.728), lt, 40), box("紙杯筒座", (w / 2 + 0.012, -0.02, 1.1), (0.03, 0.05, 0.03), lt, r=0.003)]
        out += [lathe("紙杯", [(0.0255, 0), (0.0355, 0.082), (0.037, 0.084), (0.0345, 0.084), (0.025, 0.003), (0, 0.003)], (w / 2 + 0.05, -0.02, 0.705 + 0.012 * i), surface("紙杯白", "#cfccc0", "Paper001", 0.2, rough=(0.6, 0.8), detail=0.3), 26) for i in range(26)]
    return [group("飲水機", out)]


def cage(R=0.2, D=0.13, n=64, wire=0.0011, mat=None):
    """電扇的網罩，朝 -y。原點在中心"""
    m = mat or surface("電扇網", "#a9a79c", rough=(0.35, 0.5), metal=0.5, dirt=0.4)
    prof = [(0.045, -D * 0.52), (R * 0.5, -D * 0.52), (R * 0.82, -D * 0.44), (R * 0.97, -D * 0.2), (R, 0.0), (R * 0.95, D * 0.2), (R * 0.75, D * 0.38), (R * 0.4, D * 0.46)]
    out = [strands("電扇網", [[(r * math.cos(a), y, r * math.sin(a)) for r, y in prof] for a in np.linspace(0, TAU, n, endpoint=False)], wire, m, 0, 3, 2)]
    for r, y, q in ((0.047, -D * 0.525, 0.0018), (R * 0.52, -D * 0.525, 0.0015), (R * 0.84, -D * 0.44, 0.0015), (R * 1.004, 0, 0.0036), (R * 0.74, D * 0.385, 0.0015)):
        out.append(tube("電扇網", [(r * math.cos(a), y, r * math.sin(a)) for a in np.linspace(0, TAU, 30, endpoint=False)], q, m, cyclic=True))
    return out


def blades(R, n=3, color="#7d9fb0", tw=0.022, turn=0.3, soft=0.012):
    m = surface("扇葉 " + color, color, rough=(0.22, 0.4), dirt=0.5, soft=soft)
    out = []
    for i in range(n):
        a, V = TAU * i / n + turn, []
        for r in np.linspace(R * 0.16, R * 0.88, 8):
            t = r / R
            for s in np.linspace(-1, 1, 7):
                q = a + s * (1.35 / n + 0.22 * math.sin(math.pi * t)) + 0.4 * t
                V.append((r * math.cos(q), s * tw * (1.25 - 0.5 * t) + 0.005 * (1 - s * s), r * math.sin(q)))
        o = new("扇葉", V, [(i2 * 7 + j, i2 * 7 + j + 1, (i2 + 1) * 7 + j + 1, (i2 + 1) * 7 + j) for i2 in range(7) for j in range(6)], m, True, sharp=180)
        o.modifiers.new("t", "SOLIDIFY").thickness = 0.0022
        out.append(o)
    return out


def standfan(h=1.08, color="#c0bdb1", blade="#7d9fb0", seed=1):
    """立扇：圓底座、伸縮桿、控制盒、馬達、網罩。頭往旁邊轉一點、低一點"""
    iv, out = surface("立扇殼 " + color, color, rough=(0.33, 0.5), dirt=0.3, spots=0.2, smudge=PF), []
    out += [lathe("立扇底座", [(0, 0), (0.18, 0), (0.183, 0.008), (0.17, 0.022), (0.05, 0.036), (0.034, 0.05), (0, 0.05)], (0, 0, 0), iv, 60), rod("立扇桿", (0, 0, 0.045), (0, 0, h * 0.62), 0.0165, iv), rod("立扇桿", (0, 0, h * 0.62), (0, 0, h - 0.24), 0.011, M("鍍鉻")), lathe("立扇束環", [(0.017, 0), (0.026, 0.006), (0.026, 0.03), (0.014, 0.038)], (0, 0, h * 0.62 - 0.006), M("深灰塑膠"), 28)]
    out.append(slab("立扇控制盒", (0, 0, h - 0.2), (0.085, 0.07, 0.13), iv, 0.02, 0.006))
    out += [box("立扇按鍵", (-0.027 + 0.018 * i, -0.037, h - 0.18 - (0.004 if i == 1 else 0)), (0.014, 0.012, 0.018), M("白塑膠") if i else surface("停止鍵", "#8a3a34", rough=(0.35, 0.5)), r=0.002) for i in range(4)]
    b = [lathe("立扇馬達", [(0, 0.17), (0.04, 0.168), (0.062, 0.15), (0.068, 0.09), (0.064, 0.05), (0.03, 0.035), (0, 0.035)], (0, 0, 0), iv, 36, tilt=(-90, 0)), lathe("扇葉蓋", [(0, 0.012), (0.02, 0.01), (0.027, 0), (0.027, -0.02)], (0, -0.02, 0), M("白塑膠"), 28, tilt=(90, 0)), lathe("網罩標牌", [(0, 0.004), (0.043, 0.002), (0.046, -0.004)], (0, -0.0705, 0), iv, 36, tilt=(90, 0)), rod("立扇旋鈕", (0, 0.1, 0.06), (0, 0.1, 0.095), 0.007, iv, 16)]
    b += cage(0.205, 0.135) + blades(0.19, 3, blade)
    q = join("立扇頭", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in b])
    q.matrix_world = Matrix.Translation((0, 0, h)) @ Matrix.Rotation(math.radians(14), 4, "Z") @ Matrix.Rotation(math.radians(7), 4, "X") @ q.matrix_world
    out += [q, rod("立扇頸", (0, 0.03, h - 0.14), (0, 0.06, h - 0.02), 0.018, iv, 20)]
    out.append(kit.cable("立扇線", [(0, 0.18, 0.004), (0.12, 0.32, 0.004), (0.02, 0.46, 0.004)], 0.0032, M("白線"), 0.004, 0.03, 5, seed))
    return [group("立扇", out)]


def wallfan(color="#c2bda9", blade="#88a3ab", swing=16, down=13, seed=1):
    """壁扇，背貼牆、朝 -y。原點在牆上的底座。兩條拉繩，其中一條斷過，用紅塑膠繩接長；線拉到旁邊的插座"""
    iv = surface("壁扇殼 " + color, color, rough=(0.33, 0.5), dirt=0.45, spots=0.3, smudge=PF)
    wh, bead = M("白線"), plastic("#b8b19a")
    out = [slab("壁扇座", (0, -0.011, -0.07), (0.1, 0.022, 0.17), iv, 0.02, 0.006, face="y"), slab("壁扇座", (0, -0.034, -0.1), (0.062, 0.05, 0.075), iv, 0.016, 0.006, face="y"),
           bent("壁扇臂", [(0, -0.04, -0.1), (0, -0.135, -0.1), (0, -0.165, -0.02)], 0.0155, iv, 0.05)]
    # 拉繩：一條原本的（白繩、塑膠頭），一條斷過接上去的
    out += [tube("壁扇拉繩", [(-0.02, -0.056, -0.135), (-0.021, -0.058, -0.24), (-0.019, -0.057, -0.345)], 0.0011, wh), lathe("拉繩頭", [(0, 0), (0.005, 0.002), (0.0062, 0.012), (0.0028, 0.026), (0, 0.027)], (-0.019, -0.057, -0.37), bead, 18),
            tube("壁扇拉繩", [(0.02, -0.056, -0.135), (0.021, -0.057, -0.2), (0.022, -0.056, -0.228)], 0.0011, wh), tube("接的繩子", [(0.022, -0.056, -0.222), (0.0265, -0.06, -0.23), (0.021, -0.053, -0.236), (0.024, -0.058, -0.33), (0.018, -0.052, -0.43), (0.025, -0.057, -0.485)], 0.0016, plastic("#a5443c"))]
    b = [lathe("壁扇馬達", [(0, 0.15), (0.038, 0.148), (0.058, 0.132), (0.063, 0.085), (0.06, 0.05), (0.03, 0.035), (0, 0.035)], (0, 0, 0), iv, 36, tilt=(-90, 0)), lathe("扇葉蓋", [(0, 0.012), (0.02, 0.01), (0.027, 0), (0.027, -0.02)], (0, -0.02, 0), M("白塑膠"), 28, tilt=(90, 0)), lathe("網罩標牌", [(0, 0.004), (0.036, 0.003), (0.044, -0.003)], (0, -0.07, 0), iv, 34, tilt=(90, 0))]
    b += cage(0.2, 0.135) + blades(0.185, 3, blade, turn=0.9)
    q = join("壁扇頭", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in b])
    q.matrix_world = Matrix.Translation((0, -0.255, 0.035)) @ Matrix.Rotation(math.radians(swing), 4, "Z") @ Matrix.Rotation(math.radians(down), 4, "X") @ q.matrix_world
    out += [q, tube("壁扇線", [(0.03, -0.006, -0.155), (0.034, -0.005, -0.25), (0.06, -0.005, -0.34), (0.135, -0.006, -0.372), (0.19, -0.02, -0.36), (0.21, -0.024, -0.33)], 0.0031, wh)]
    k = fu.outlet()[0]
    k.matrix_world = Matrix.Translation((0.23, 0, -0.33)) @ k.matrix_world
    out += [k, slab("插頭", (0.21, -0.018, -0.33), (0.026, 0.024, 0.024), wh, 0.006, 0.003, face="y")]
    return [group("壁扇", out)]


def deskfan(color="#c7c3b6", blade="#9fb6ad", seed=1):
    """桌上的小電扇"""
    iv = plastic(color)
    out = [lathe("桌扇底座", [(0, 0), (0.072, 0), (0.075, 0.006), (0.066, 0.016), (0.02, 0.024), (0, 0.024)], (0, 0, 0), iv, 44), bent("桌扇架", [(0.0, 0.03, 0.02), (0.0, 0.045, 0.06), (0.0, 0.05, 0.11), (0, 0.03, 0.15)], 0.008, iv, 0.03)]
    b = cage(0.092, 0.075, 40, 0.0009, plastic(color)) + blades(0.08, 4, blade, 0.01) + [lathe("桌扇馬達", [(0, 0.07), (0.024, 0.066), (0.03, 0.05), (0.03, 0.02), (0, 0.016)], (0, 0, 0), iv, 28, tilt=(-90, 0)), lathe("桌扇標牌", [(0, 0.003), (0.04, 0.002), (0.046, -0.002)], (0, -0.04, 0), iv, 30, tilt=(90, 0))]
    q = join("桌扇頭", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in b])
    q.matrix_world = Matrix.Translation((0, 0, 0.155)) @ Matrix.Rotation(math.radians(-10), 4, "X") @ q.matrix_world
    return [group("桌扇", out + [q])]


# ---------- 紙箱、鐵架 ----------
def carton(w=0.42, d=0.34, h=0.3, seed=1, tape=True, label=True, used=0.6):
    """封好的紙箱：上蓋兩片中間一條縫、膠帶、貼過又撕掉的單子。每個都有點歪、有點壓到"""
    g, m = random.Random(seed), M("紙箱")
    a = Wave(seed)
    rings = []
    for z, s in ((0.0, 0.994), (0.004, 1.0), (h * 0.33, 1 + 0.004 * used), (h * 0.66, 1 + 0.006 * used), (h - 0.004, 1.0), (h, 0.994)):
        P = []
        for x0, y0, x1, y1 in ((-1, -1, 1, -1), (1, -1, 1, 1), (1, 1, -1, 1), (-1, 1, -1, -1)):
            for t in np.linspace(0, 1, 7)[:-1]:
                x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                b = 1 + 0.012 * used * a(z * 2 + t + x0) * math.sin(math.pi * t)
                P.append((x * w / 2 * s * b, y * d / 2 * s * b, z))
        rings.append(P)
    out = [loft("紙箱", rings, m, sharp=40)]
    out.append(box("紙箱上蓋", (0, d / 4 + 0.0008, h + 0.0015), (w * 0.985, d / 2 - 0.0035, 0.003), m, r=0.0005, tilt=(g.uniform(0, 1.2), 0)))
    out.append(box("紙箱上蓋", (0, -d / 4 - 0.0008, h + 0.0015), (w * 0.985, d / 2 - 0.0035, 0.003), m, r=0.0005, tilt=(-g.uniform(0, 1.6), 0)))
    if tape:
        t = M("封箱膠帶")
        out += [box("封箱膠帶", (0, g.uniform(-0.004, 0.004), h + 0.0042), (w + 0.001, 0.048, 0.0006), t, r=0, turn=g.uniform(-1, 1))]
        out += [box("封箱膠帶", (x * (w / 2 + 0.0022), 0, h - 0.035), (0.0006, 0.048, 0.076), t, r=0) for x in (-1, 1)]
    if label:
        out += [box("寄件單", (g.uniform(-0.2, 0.2) * w, -d / 2 - 0.0028, h * g.uniform(0.45, 0.65)), (0.1, 0.0006, 0.07), desk.paper("表格", "#d8d5cb", 3), r=0, tilt=(0, g.uniform(-3, 3)))]
        if g.random() < 0.6:
            out += [box("寄件單", (g.uniform(-0.15, 0.15) * w, g.uniform(0.15, 0.3) * d, h + 0.0045), (0.14, 0.1, 0.0006), desk.paper("表格", "#d8d5cb", 3), r=0, turn=g.uniform(-8, 8))]
    return [group("紙箱", out)]


def rack(w=0.9, d=0.42, h=2.0, levels=(0.16, 0.72, 1.28, 1.84), color="#7c8287"):
    """角鋼架：L 形的柱子上一排洞、橫樑、合板層板"""
    s, wd, k = steel(color), surface("層板", "#8d8576", "plywood", 0.8, keep=0.35, rough=(0.6, 0.8), dirt=0.4), M("橡膠黑")
    out = []
    for x in (-1, 1):
        for y in (-1, 1):
            X, Y = x * (w / 2 - 0.0), y * (d / 2)
            out += [box("角鋼", (X - x * 0.001, Y - y * 0.02, h / 2), (0.002, 0.036, h), s, r=0), box("角鋼", (X - x * 0.019, Y - y * 0.001, h / 2), (0.038, 0.002, h), s, r=0), box("角鋼腳", (X - x * 0.018, Y - y * 0.018, 0.004), (0.045, 0.045, 0.008), k, r=0.001)]
            for z in np.arange(0.05, h, 0.05):
                out.append(slab("角鋼洞", (X - x * 0.022, Y + y * 0.0002, z), (0.011, 0.0008, 0.022), k, 0.005, 0.0001, face="y", seg=3))
    for z in levels:
        out += [box("橫樑", (0, y * (d / 2 - 0.002), z - 0.022), (w - 0.01, 0.003, 0.036), s, r=0) for y in (-1, 1)]
        out += [box("橫樑", (x * (w / 2 - 0.002), 0, z - 0.022), (0.003, d - 0.01, 0.036), s, r=0) for x in (-1, 1)]
        out += [box("層板", (0, 0, z + 0.0055), (w - 0.012, d - 0.012, 0.019), wd, r=0.001)]                 # 上緣在 z 加一公分半，尺寸表的東西就是照這個高度擺的
        out += [rod("螺絲", (x * (w / 2 - 0.02), y * (d / 2), z - 0.022), (x * (w / 2 - 0.02), y * (d / 2 + 0.004), z - 0.022), 0.005, M("舊鍍鉻"), 8) for x in (-1, 1) for y in (-1, 1)]
    return [group("鐵架", out)]


def blinds(w=1.0, drop=0.55, tilt=28, color="#b3b0a5", seed=1):
    """鋁百葉：一片一片，有兩三片歪掉，兩條拉繩"""
    m, out, g = surface("百葉片 " + color, color, rough=(0.35, 0.5), dirt=0.3, spots=0.2), [], random.Random(seed)
    out.append(slab("百葉頂", (0, 0, 0.03), (w, 0.04, 0.04), m, 0.004, 0.002, face="x"))
    n = int(drop / 0.021)
    c = [(-0.0125, 0.0008), (-0.006, 0.0022), (0, 0.0027), (0.006, 0.0022), (0.0125, 0.0008)]
    for i in range(n):
        q, z = math.radians(tilt + g.uniform(-2, 2) + (18 if g.random() < 0.06 else 0)), -0.004 - i * 0.021
        dz = g.uniform(-0.0012, 0.0012)
        V = []
        for x in np.linspace(-w / 2 + 0.006, w / 2 - 0.006, 13):
            V += [(x, a * math.cos(q) - b * math.sin(q), z + a * math.sin(q) + b * math.cos(q) + dz * x / w * 2) for a, b in c]
        out.append(new("百葉片", V, [(j * 5 + k, j * 5 + k + 1, (j + 1) * 5 + k + 1, (j + 1) * 5 + k) for j in range(12) for k in range(4)], m, True, sharp=180))
    z = -0.004 - n * 0.021
    out.append(slab("百葉底", (0, 0, z - 0.004), (w - 0.012, 0.026, 0.012), m, 0.004, 0.002, face="x"))
    for x in (-w * 0.38, 0, w * 0.38):
        out += [rod("百葉繩", (x, y, 0.01), (x, y, z), 0.0007, M("白線"), 6) for y in (-0.013, 0.013)]
    out += [rod("調光棒", (-w / 2 + 0.07, -0.028, 0.02), (-w / 2 + 0.075, -0.03, -0.62), 0.004, M("透明塑膠"), 8), tube("拉繩", [(w / 2 - 0.08, -0.026, 0.02), (w / 2 - 0.078, -0.028, -0.4), (w / 2 - 0.082, -0.028, -0.78)], 0.0013, M("白線"))]
    return [join("百葉窗", [things.real(o) if o.type != "MESH" else o for o in out])]


def whiteboard(w=1.8, h=1.2, seed=1, tray=True, lines=0):
    """白板，朝 -y，原點在中心：擦不乾淨的筆痕、鋁框、筆槽上幾支筆和板擦。lines：畫了幾條格線（行事曆那種）"""
    def ink(N, vec, c):
        p, im = vec, kit.image("Smear002", "Roughness")
        a = N.math("MULTIPLY", N.ramp(N.pic(p, im, 0.7, 0.2), 0.42, 0.75), N.ramp(N.noise(p, 2.3, 3), 0.42, 0.62))
        c = N.mix(N.math("MULTIPLY", a, 0.3), c, (0.22, 0.27, 0.42))
        b = N.math("MULTIPLY", N.ramp(N.noise(p, 7.0, 4, 0.6, 2.4), 0.6, 0.66), N.ramp(N.noise(p, 1.7, 2), 0.5, 0.62))
        return N.mix(N.math("MULTIPLY", b, 0.16), c, (0.35, 0.16, 0.14))
    m = surface("白板面%d" % seed, "#cfcfca", rough=(0.1, 0.26), dirt=0.12, smudge=("Smear004", 0.9, 0.35), extra=ink, coat=0.2)
    a = M("鋁")
    out = [box("白板（留白）", (0, 0, 0), (w, 0.012, h), m, r=0.001)]
    out += [slab("白板框", (0, -0.002, s * (h / 2 + 0.006)), (w + 0.03, 0.02, 0.018), a, 0.003, 0.002, face="x") for s in (-1, 1)] + [slab("白板框", (s * (w / 2 + 0.006), -0.002, 0), (0.018, 0.02, h + 0.02), a, 0.003, 0.002, face="z") for s in (-1, 1)]
    if lines:
        k = surface("白板格線", "#4d555e", rough=(0.4, 0.6))
        x0, x1, z0, z1 = -w / 2 + 0.05, w / 2 - 0.05, -h / 2 + 0.06, h / 2 - 0.16
        out += [box("白板格線", (x, -0.0064, (z0 + z1) / 2), (0.0025, 0.0006, z1 - z0), k, r=0) for x in np.linspace(x0, x1, 8)] + [box("白板格線", (0, -0.0064, z), (x1 - x0, 0.0006, 0.0025), k, r=0) for z in np.linspace(z0, z1, lines + 1)]
        g = random.Random(seed)
        for _ in range(9):                                       # 貼在格子裡的小磁鐵和便條
            out.append(lathe("白板磁鐵", [(0.011, 0), (0.011, 0.005), (0.009, 0.007), (0, 0.007)], (g.uniform(x0, x1), -0.0062, g.uniform(z0, z1)), plastic(g.choice(("#a8413a", "#3c6f9c", "#c9a23a", "#4c7a5c"))), 20, tilt=(90, 0)))
    if tray:
        out.append(box("白板筆槽", (0, -0.035, -h / 2 - 0.012), (0.42, 0.06, 0.008), a, r=0.002))
        out += [rod("白板筆", (-0.16 + 0.07 * i, -0.036 + 0.008 * (i % 2), -h / 2 + 0.0005), (-0.045 + 0.07 * i, -0.034, -h / 2 + 0.0005), 0.0085, plastic(c), 18) for i, c in enumerate(("#26303f", "#a8413a"))]
        out.append(slab("白板擦", (0.14, -0.036, -h / 2 + 0.008), (0.11, 0.045, 0.026), plastic("#2f5f8f"), 0.006, 0.003, turn=6))
    return [group("白板（留白）", out)]
