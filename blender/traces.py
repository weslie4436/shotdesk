"""不用布也有人味的東西：用過的痕跡（擋太陽的紙、撕掉海報的印子、電線壓條）和硬的雜物（安全帽、籃球、鐵盒、紙袋、獎狀框、手機架）。

布很難做得像真的，場景裡盡量不用（AGENTS.md「場景要像真的」）。原本會放布的地方，從這裡挑。
東西的原點都在底部中間、背靠 +y；貼在牆上的背在 y=0、面朝 -y。"""
import math
import random

import bpy
import numpy as np
from mathutils import Matrix, Vector

import desk
import furniture as fu
import kit
import rooms
from kit import box, group, lathe, loft, new, put, rod, slab, surface, tube
from things import M, TAU, Wave, plastic, real, sheet

SCR = ("Scratches002", 0.3, 0.35)
PF = ("Fingerprints006", 0.5, 0.25)


def rr(w, d, c, z, n=7):
    """圓角長方形的一圈點"""
    P = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for k in range(n):
            a = math.radians(a0 + 90 * k / (n - 1))
            P.append((sx * (w / 2 - c) + c * math.cos(a), sy * (d / 2 - c) + c * math.sin(a), z))
    return P


def pan(name, w, d, h, c, out, inside, t=0.0012):
    """淺盤（鐵盒、便當盒的一半）：外面一種漆、裡面一種"""
    return [loft(name, [rr(w - 0.006, d - 0.006, c, 0), rr(w, d, c, 0.003), rr(w, d, c, h - 0.0006), rr(w - t, d - t, c, h)], out, cap=(True, False), sharp=50),
            loft(name + "裡面", [rr(w - t, d - t, c, h), rr(w - 2 * t, d - 2 * t, c, h - 0.0006), rr(w - 2 * t, d - 2 * t, c, 0.004), rr(w - 0.008, d - 0.008, c, t)], inside, cap=(False, True), sharp=50)]


# ---------- 紙和牆上的痕跡 ----------
def thinpaper(name, color, light=0.55, folds=()):
    """會透光的紙：貼在玻璃上，太陽從後面照過來整張會亮。紙的纖維和受潮的地方比較暗。folds：摺過的線 (哪個方向, 離中心多遠)"""
    if name in kit.MATS:
        return kit.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    kit.MATS[name] = m
    N = kit.Nodes(m.node_tree)
    out, df, tl, mx = N.add("ShaderNodeOutputMaterial"), N.add("ShaderNodeBsdfDiffuse"), N.add("ShaderNodeBsdfTranslucent"), N.add("ShaderNodeMixShader")
    p = N.add("ShaderNodeNewGeometry").outputs["Position"]
    q = N.math("MULTIPLY", N.ramp(N.noise(p, 2.4, 4, 0.6, 0.8), 0.3, 0.7, 0.8, 1.0), N.ramp(N.noise(p, 260, 3, 0.7), 0.3, 0.7, 0.92, 1.05))
    s = N.add("ShaderNodeSeparateXYZ")
    N.link(N.add("ShaderNodeTexCoord").outputs["Object"], s.inputs[0])
    for axis, x in folds:                                        # 摺線：一條細細的暗線，旁邊亮一點
        d = N.math("SUBTRACT", s.outputs[axis], x)
        q = N.math("MULTIPLY", q, N.math("MULTIPLY", N.ramp(N.math("ABSOLUTE", d), 0.0004, 0.0032, 0.8, 1.0), N.ramp(N.math("ABSOLUTE", N.math("SUBTRACT", d, 0.0045)), 0.0, 0.004, 1.1, 1.0)))
    c = N.mix(1.0, kit.lin(color), q, "MULTIPLY")
    N.link(c, df.inputs[0])
    N.link(c, tl.inputs[0])
    mx.inputs[0].default_value = light
    N.link(df.outputs[0], mx.inputs[1])
    N.link(tl.outputs[0], mx.inputs[2])
    N.link(mx.outputs[0], out.inputs[0])
    return m


def frost(name="霧面壓克力", color="#c9d3d0", clear=0.14):
    """霧面壓克力：後面的燈和人影糊成一片，自己有一點點反光，邊緣看得到手印"""
    if name in kit.MATS:
        return kit.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    kit.MATS[name] = m
    N = kit.Nodes(m.node_tree)
    p = N.add("ShaderNodeNewGeometry").outputs["Position"]
    c = N.mix(1.0, kit.lin(color), N.ramp(N.noise(p, 3.1, 4, 0.6, 0.6), 0.3, 0.7, 0.88, 1.0), "MULTIPLY")
    last = None
    for kind, part in (("ShaderNodeBsdfDiffuse", 0), ("ShaderNodeBsdfTranslucent", 0.68), ("ShaderNodeBsdfTransparent", clear), ("ShaderNodeBsdfGlossy", 0.05)):
        s = N.add(kind)
        if kind.endswith(("Diffuse", "Translucent")):
            N.link(c, s.inputs[0])
        elif kind.endswith("Glossy"):
            s.inputs["Roughness"].default_value = 0.22
        if last is not None:
            mx = N.add("ShaderNodeMixShader")
            mx.inputs[0].default_value = part
            N.link(last, mx.inputs[1])
            N.link(s.outputs[0], mx.inputs[2])
            s = mx
        last = s.outputs[0]
    N.link(last, N.add("ShaderNodeOutputMaterial").inputs[0])
    return m


def sunpaper(w, h, color="#c9b98f", seed=1, sheets=1, curl=0.05):
    """貼在玻璃上擋太陽的紙：褪色的壁報紙，或好幾張考卷背面接起來。封箱膠帶貼四邊，下面一角翹起來"""
    g, a = random.Random(seed), Wave(seed)
    fold = [(2, g.uniform(-0.01, 0.01))] + ([(2, h * 0.25), (2, -h * 0.245), (0, g.uniform(-0.01, 0.01))] if sheets == 1 else [])
    m, tp = thinpaper("擋太陽的紙 %s %.2f %.2f" % (color, w, h), color, folds=fold), surface("泛黃的膠帶", "#b7a27a", rough=(0.2, 0.36), dirt=0.25, soft=0.002)
    out, n = [], sheets
    for i in range(n):
        ww = w / n + (0.012 if n > 1 else 0)
        cx, dz = -w / 2 + w / n * (i + 0.5), g.uniform(-0.008, 0.008) if n > 1 else 0

        def f(u, v, i=i, cx=cx, dz=dz, ww=ww):
            lift = curl * max(0, (u if (i + seed) % 2 else 1 - u) - v - 0.35) ** 2 * 2.2
            wave = 0.0022 * (1 + a(u * 1.3 + v * 0.8 + i)) + 0.0014 * (1 + a(v * 2.6 + i * 0.7 + 3))
            return cx + (u - 0.5) * ww, -0.001 - 0.0006 * i - wave - lift, h / 2 * (2 * v - 1) + dz + lift * 0.5
        out.append(real(sheet("擋太陽的紙", f, 22, 26, m)))
    spots = [(-w / 2 + 0.01, h / 2 - 0.02, 38), (w / 2 - 0.01, h / 2 - 0.02, -38), (0, h / 2, 90), (-w / 2, 0.02, 0), (w / 2, -0.04, 0), ((-1 if seed % 2 else 1) * w / 2, -h / 2 + 0.03, 40 if seed % 2 else -40)]
    out += [put(box("膠帶", (0, 0, 0), (g.uniform(0.055, 0.11), 0.0006, 0.024 if i % 3 else 0.044), tp, r=0), (x + g.uniform(-0.03, 0.03) * (t == 90), -0.0066 - 0.0007 * i, z + g.uniform(-0.05, 0.05) * (t == 0)), 0, (0, t + g.uniform(-9, 9))) for i, (x, z, t) in enumerate(spots)]
    return [group("擋太陽的紙", out)]


def scrap(x, z, t, seed, L=0.03, W=0.017):
    """撕剩的一小段膠帶，斷口是毛的"""
    g = random.Random(seed)
    top = [(-L / 2, W / 2), (L / 2 * g.uniform(0.5, 0.9), W / 2)]
    rag = [(L / 2 * g.uniform(0.6, 1.1), W / 2 - W * (k + 1) / 5) for k in range(4)]
    P = top + rag + [(L / 2 * g.uniform(0.4, 0.9), -W / 2), (-L / 2, -W / 2)]
    c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
    return new("撕剩的膠帶", [(x + a * c - b * s, -0.0012, z + a * s + b * c) for a, b in P], [tuple(range(len(P)))], surface("發黃的膠帶", "#ab9666", rough=(0.25, 0.45), dirt=0.35, soft=0.001))


def ghost(w=0.42, h=0.594, seed=1, color="#dcd7c8", nails=False):
    """撕掉海報的印子：那一塊牆比旁邊乾淨一點，角落還黏著一截發黃的膠帶"""
    g = random.Random(seed)
    clean = surface("牆上的印子 " + color, color, rough=(0.5, 0.7), alpha=lambda N, v: N.ramp(N.noise(v, 3.1, 4), 0.3, 0.7, 0.06, 0.3))
    out = [new("牆上的印子", [(-w / 2, -0.0006, -h / 2), (w / 2, -0.0006, -h / 2), (w / 2, -0.0006, h / 2), (-w / 2, -0.0006, h / 2)], [(0, 1, 2, 3)], clean)]
    for i, (sx, sz) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
        if g.random() < 0.72:
            out.append(scrap(sx * (w / 2 + 0.004), sz * (h / 2 + 0.002), 45 * sx * -sz + g.uniform(-14, 14) + (180 if sx > 0 else 0), seed * 5 + i, g.uniform(0.022, 0.04)))
    if nails:
        out += [rod("沒拔的釘子", (x, 0, h / 2 + 0.05), (x, -0.012, h / 2 + 0.053), 0.0014, M("舊鍍鉻"), 8) for x in (-w * 0.3, w * 0.36)]
    return [group("撕掉海報的印子", out)]


def cupring(x, y, z, r=0.032, seed=1, color="#1f120a", k=0.75):
    """杯底留在桌上的一圈：淡的、斷斷續續、邊會散，旁邊還有挪過一次的半圈。z 是桌面。
    不要用實心的一圈細線：近看就是拿筆畫的圓"""
    g, n = random.Random(seed), 96

    def faint(dark):
        def f(N, v):
            q = N.add("ShaderNodeSeparateXYZ")
            N.link(N.add("ShaderNodeTexCoord").outputs["UV"], q.inputs[0])
            edge = N.math("SUBTRACT", 1.0, N.math("ABSOLUTE", N.math("SUBTRACT", N.math("MULTIPLY", q.outputs[1], 2.0), 1.0)))
            gaps, grain = N.ramp(N.noise(v, 26.0, 2, 0.5), 0.36, 0.6, 0.1, 1.0), N.ramp(N.noise(v, 420.0, 3, 0.6), 0.25, 0.6, 0.6, 1.0)
            return N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(edge, 0.0, 0.85), N.math("MULTIPLY", gaps, grain)), dark)
        return f
    out = []
    for i, (dx, dy, dark, a0, a1) in enumerate(((0, 0, k, 0, TAU), (g.uniform(-0.012, 0.012), g.uniform(-0.012, 0.012), k * 0.5, g.uniform(0, 3), g.uniform(4.2, 5.6)))):
        w, V = Wave(seed * 7 + i, lo=1, hi=4), []
        for j in range(n + 1):
            t = j / n
            q, wide = a0 + (a1 - a0) * t, 0.0052 * (1 + 0.35 * w(t)) * (1 if not i else min(1.0, 6 * t, 6 * (1 - t)) + 0.02)
            V += [((r + e * wide / 2) * math.cos(q), (r + e * wide / 2) * math.sin(q), 0) for e in (-1, 1)]
        out.append(put(new("水痕", V, [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(n)], surface("水痕%.2f" % dark + color, color, rough=(0.25, 0.5), alpha=faint(dark)), uv=[(j / n, e) for j in range(n + 1) for e in (0, 1)]), (x + dx, y + dy, z + 0.0006 + 0.0006 * i)))
    return out


def trunking(pts, face, size=(0.022, 0.012), color="#c3bca8"):
    """牆上的電線壓條：貼著牆直直走、轉直角，每個接頭蓋一片。pts 是牆面上的點，face 是牆朝房間的方向 (±1, 0) 或 (0, ±1)"""
    m, (w, t) = surface("壓條 " + color, color, rough=(0.4, 0.56), dirt=0.3, low=0.2), size
    n = np.array((face[0], face[1], 0.0))
    out = []

    def bit(a, b, w, t, name):
        a, b = np.array(a, float), np.array(b, float)
        d = np.abs(b - a)
        s = np.where(np.abs(n) > 0.5, t, np.maximum(d + (w if name == "壓條接頭" else 0), w))
        out.append(box(name, tuple((a + b) / 2 + n * t / 2), tuple(s), m, r=0.002))
    for a, b in zip(pts, pts[1:]):
        bit(a, b, w, t, "壓條")
    for q in pts[1:-1]:
        bit(q, q, w * 0.65, t + 0.0016, "壓條接頭")
    return [group("壓條", out)]


def conduit(pts, face, boxes=(), r=0.0105, color="#97958a"):
    """牆上的明管：灰塑膠管、每隔一段一個鐵管夾、分線盒。pts、boxes 是牆面上的點，face 是牆朝房間的方向 (±1, 0) 或 (0, ±1)"""
    m, st = surface("明管 " + color, color, rough=(0.42, 0.6), dirt=0.45, spots=0.3), M("舊鍍鉻")
    n = np.array((face[0], face[1], 0.0))
    P = [np.array(p, float) + n * (r + 0.003) for p in pts]
    out = [desk.bent("明管", [tuple(p) for p in P], r, m, 0.05)]
    for a, b in zip(P, P[1:]):
        L = float(np.linalg.norm(b - a))
        d = (b - a) / L
        u = np.cross(d, n)
        for i in range(max(1, int(L / 0.6))):
            q = a + d * min(L - 0.07, 0.22 + 0.6 * i)
            out.append(fu.ribbon("管夾", [tuple(q + (u * math.cos(t) + n * math.sin(t)) * (r + 0.0014)) for t in np.linspace(0, math.pi, 9)], [tuple(d)] * 9, 0.015, 0.0014, st))
            for s in (-1, 1):
                e = q + u * s * (r + 0.009) - n * (r + 0.0018)
                out += [box("管夾", tuple(e), tuple(np.abs(d) * 0.015 + np.abs(u) * 0.018 + np.abs(n) * 0.0016), st, r=0.0005), box("管夾螺絲", tuple(e + n * 0.0014), tuple(np.abs(d) * 0.005 + np.abs(u) * 0.005 + np.abs(n) * 0.0016), st, r=0.0006)]
    for p in boxes:
        c = np.array(p, float) + n * 0.019
        out += [box("分線盒", tuple(c), tuple(np.abs(n) * 0.038 + (1 - np.abs(n)) * 0.088), m, r=0.006), box("分線盒蓋", tuple(c + n * 0.0195), tuple(np.abs(n) * 0.003 + (1 - np.abs(n)) * 0.08), m, r=0.0014)]
    return [group("明管", out)]


def clipboard(w=0.232, h=0.322, seed=1):
    """掛在釘子上的板夾，背貼牆、朝 -y，原點在板子中間：硬紙板、鐵夾、幾張表格（只有格線，沒有字），棉線綁一支筆"""
    bd, st, wh = surface("板夾板", "#6b4b34", rough=(0.35, 0.55), dirt=0.4, grain=0.2, scratch=("Scratches002", 0.5, 0.25)), M("舊鍍鉻"), M("白線")
    k = h / 2
    out = [slab("板夾板", (0, -0.006, 0), (w, 0.0032, h), bd, 0.012, 0.001, face="y")]
    for i, (c, a) in enumerate((("#c9c3ae", -0.9), ("#cfcab8", 0.7))):       # 下面壓著的是平的一疊，最上面那張才翹起來，不然紙會互相穿過去
        out.append(put(box("板夾的紙", (0, 0, 0), (0.209, 0.0012, 0.291), desk.paper(None, c, seed + i), r=0), (0.001 - 0.002 * i, -0.0083 - 0.0012 * i, -0.013), 0, (0, a)))
    out.append(put(fu.pinned(0.21, 0.292, "表格", seed, "#d4d0c2", pins=False)[0], (0.001, -0.0102, -0.011), 0, (0, -0.2)))
    out += [slab("板夾鐵片", (0, -0.0118, k - 0.022), (0.112, 0.002, 0.04), st, 0.006, 0.0008, face="y"), rod("板夾彈簧", (-0.03, -0.0165, k - 0.02), (0.03, -0.0165, k - 0.02), 0.0042, st, 16), rod("板夾夾口", (-0.054, -0.0145, k - 0.043), (0.054, -0.0145, k - 0.043), 0.0032, st, 14)]
    out.append(put(slab("板夾壓片", (0, 0, 0), (0.056, 0.0016, 0.032), st, 0.008, 0.0006, face="y"), (0, -0.0235, k - 0.008), 0, (34, 0)))
    out += [rod("釘子", (0, 0, k + 0.012), (0, -0.026, k + 0.016), 0.0014, st, 10), lathe("釘子頭", [(0, 0), (0.0034, 0), (0.0034, 0.001), (0, 0.0014)], (0, -0.026, k + 0.016), st, 14, tilt=(90, 0)), tube("板夾掛繩", [(-0.012, -0.0125, k - 0.004), (-0.004, -0.0125, k + 0.012), (0.0, -0.0125, k + 0.0158), (0.004, -0.0125, k + 0.012), (0.012, -0.0125, k - 0.004)], 0.0011, wh)]
    out += [tube("筆的線", [(0.052, -0.0165, k - 0.02), (0.09, -0.021, k - 0.014), (0.121, -0.016, k - 0.06), (0.1265, -0.0085, k - 0.18), (0.1275, -0.0065, k - 0.232)], 0.0009, wh), rod("綁著的筆", (0.1275, -0.0065, k - 0.228), (0.1295, -0.006, k - 0.352), 0.0042, plastic("#2f4f86"), 16), rod("綁著的筆", (0.1295, -0.006, k - 0.352), (0.1297, -0.006, k - 0.366), 0.0034, st, 14, r2=0.0012)]
    return [group("掛著的板夾", out)]


def award(w=0.42, h=0.31, seed=1, color="#6f5a34"):
    """裱框的獎狀（留白）：紙泛黃、一圈金線，玻璃上有灰"""
    fr, gold = surface("獎狀框 " + color, color, "oak_veneer_01", 0.5, keep=0.2, rough=(0.25, 0.42), dirt=0.3, coat=0.2), surface("燙金線", "#9a7d42", rough=(0.35, 0.5), metal=0.6, dirt=0.2)
    out = [box("獎狀（留白）", (0, -0.008, 0), (w - 0.02, 0.002, h - 0.02), desk.paper(None, "#d2cab0", 4), r=0)]
    out += [box("獎狀框", (0, -0.011, s * (h / 2 - 0.011)), (w, 0.022, 0.022), fr, r=0.004) for s in (-1, 1)] + [box("獎狀框", (s * (w / 2 - 0.011), -0.011, 0), (0.022, 0.0215, h - 0.04), fr, r=0.004) for s in (-1, 1)]
    a, b = w / 2 - 0.045, h / 2 - 0.045
    for q, r in ((0, 0.0024), (0.008, 0.0009)):
        out += [box("燙金線", (0, -0.0094, s * (b - q)), (2 * (a - q) + r, 0.0004, r), gold, r=0) for s in (-1, 1)] + [box("燙金線", (s * (a - q), -0.0094, 0), (r, 0.0004, 2 * (b - q) + r), gold, r=0) for s in (-1, 1)]
    out.append(new("獎狀的玻璃", [(-w / 2 + 0.02, -0.0125, -h / 2 + 0.02), (w / 2 - 0.02, -0.0125, -h / 2 + 0.02), (w / 2 - 0.02, -0.0125, h / 2 - 0.02), (-w / 2 + 0.02, -0.0125, h / 2 - 0.02)], [(0, 1, 2, 3)], rooms.glass("相框玻璃", 0.05)))
    return [group("裱框的獎狀（留白）", out)]


def phonerack(w=0.58, h=0.74, cols=6, rows=4, seed=1):
    """手機架（留白）：掛在牆上的木格子，上課前一格放一支。號碼留白"""
    g = random.Random(seed)
    wd = surface("手機架木板", "#a88a5e", "plywood", 0.7, keep=0.35, rough=(0.42, 0.62), dirt=0.28)
    tag = desk.paper(None, "#d3ccb8", 6)
    d, cw, rh = 0.062, w / cols, h / rows
    out = [box("手機架背板", (0, -0.002, 0), (w, 0.004, h), wd, r=0)]
    out += [box("手機架", (s * (w / 2 + 0.005), -d / 2, 0), (0.01, d, h + 0.02), wd, r=0.0015) for s in (-1, 1)] + [box("手機架", (0, -d / 2, h / 2 + 0.005), (w, d, 0.01), wd, r=0.0015)]
    out += [box("手機架", (-w / 2 + cw * i, -d / 2 + 0.004, 0), (0.005, d - 0.012, h), wd, r=0.0008) for i in range(1, cols)]
    for j in range(rows):
        z = -h / 2 + rh * j
        out += [box("手機架", (0, -d / 2 + 0.001, z), (w, d - 0.002, 0.008), wd, r=0.001), box("手機架前緣", (0, -d + 0.003, z + 0.013), (w, 0.006, 0.026), wd, r=0.0012)]
        for i in range(cols):
            x = -w / 2 + cw * (i + 0.5)
            out.append(box("號碼（留白）", (x, -d - 0.0004, z + 0.013), (0.03, 0.0006, 0.015), tag, r=0))
            if g.random() < 0.6:
                c = g.choice(("#1b1c1f", "#b9b5aa", "#3f4e5c", "#7d6560", "#2f3b36", "#1b1c1f"))
                q = group("架上的手機", [slab("手機", (0, 0, 0.0745), (0.071, 0.0085, 0.149), surface("手機殼 " + c, c, rough=(0.18, 0.4), dirt=0.12, smudge=PF), 0.01, 0.002, face="y"), slab("手機螢幕", (0, -0.0044, 0.0745), (0.065, 0.0006, 0.142), M("亮黑"), 0.008, 0.0002, face="y")])
                out.append(put(q, (x + g.uniform(-0.005, 0.005), -d + 0.018, z + 0.005), 180 if g.random() < 0.35 else 0, (-9 if g.random() > 1 else -10, g.uniform(-2, 2))))
    return [group("手機架（留白）", [real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


# ---------- 硬的雜物 ----------
def helmet(color="#bfbab0", band="#4a4f55", seed=1):
    """騎車的半罩安全帽：開口朝 -y，帽簷上一片茶色鏡片，漆面有刮傷"""
    A, B, C, z0 = 0.123, 0.15, 0.146, 0.086
    sh = surface("安全帽 " + color, color, rough=(0.1, 0.24), coat=0.5, dirt=0.15, scratch=("Scratches002", 0.35, 0.3))
    st, k = surface("安全帽色帶 " + band, band, rough=(0.2, 0.35), coat=0.4), M("橡膠黑")

    def rim(q):                                                  # 從頭頂往下幾度到帽緣：前面高、兩側和後面低
        f = min(1.0, max(0.0, (-math.sin(q) - 0.28) / 0.5))
        return math.radians(121 + 4 * max(0.0, math.sin(q)) - 46 * f * f * (3 - 2 * f))

    def on(q, th, k=0.0):
        return (A + k) * math.sin(th) * math.cos(q), (B + k) * math.sin(th) * math.sin(q), z0 + (C + k) * math.cos(th)
    dome = lambda k: (lambda u, v: on(u * TAU, rim(u * TAU) * (1 - v) + 1e-3, k))
    out = [sheet("安全帽", dome(0.0), 96, 30, sh), sheet("安全帽裡面", dome(-0.018), 64, 20, surface("安全帽襯墊", "#1d1e20", rough=(0.85, 0.95), dirt=0.2))]
    out.append(tube("安全帽膠條", [on(q, rim(q), -0.008) for q in np.linspace(0, TAU, 72, endpoint=False)], 0.0098, k, cyclic=True, res=3))
    out.append(sheet("安全帽色帶", lambda u, v: on(u * TAU, math.radians(33 + 9 * v), 0.0007), 80, 3, st))
    lens = rooms.glass("茶色鏡片", 0.03, (0.34, 0.3, 0.26), "Smear004")
    span = math.radians(82)
    vis = lambda u, v: on(-math.pi / 2 + (u - 0.5) * 2 * span, math.radians(57 + 45 * v * (1 - 0.35 * abs(2 * u - 1) ** 3)), 0.012 + 0.006 * v)
    out.append(sheet("安全帽鏡片", vis, 44, 14, lens))
    out.append(tube("鏡片框", [vis(u, 0.0) for u in np.linspace(0, 1, 30)], 0.0032, k, res=3))
    for s in (-1, 1):
        q = -math.pi / 2 + s * span * 0.97
        p = Vector(on(q, math.radians(74), 0.012))
        n = Vector((p.x / A ** 2, p.y / B ** 2, (p.z - z0) / C ** 2)).normalized()
        o = lathe("鏡片轉軸", [(0, -0.006), (0.018, -0.006), (0.02, 0.0), (0.016, 0.005), (0, 0.006)], (0, 0, 0), M("深灰塑膠"), 30)
        o.matrix_world = Matrix.Translation(p) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4()
        out.append(o)
    return [group("安全帽", [real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


def basketball(r=0.12, color="#8f4f2f", seed=1):
    """籃球：顆粒皮、黑色的縫，打到髒髒的"""
    m, k = surface("籃球皮 " + color, color, rough=(0.45, 0.7), grain=0.5, bump=0.0006, dirt=0.5, spots=0.2), surface("籃球縫", "#1a1613", rough=(0.6, 0.8))
    out = [lathe("籃球", [(r * math.sin(t), -r * math.cos(t)) for t in np.linspace(0, math.pi, 49)], (0, 0, 0), m, 72, sharp=180)]
    q = np.linspace(0, TAU, 60, endpoint=False)
    e, s = r - 0.0011, math.sqrt(1 - 0.58 ** 2)
    rings = [[(e * math.cos(a), e * math.sin(a), 0) for a in q], [(0, e * math.cos(a), e * math.sin(a)) for a in q]] + [[(z * e * 0.58, e * s * math.cos(a), e * s * math.sin(a)) for a in q] for z in (-1, 1)]
    out += [tube("籃球縫", P, 0.0021, k, cyclic=True, res=2) for P in rings]
    o = group("籃球", [real(x) if x.type != "MESH" else x for x in out])
    o.matrix_world = Matrix.Translation((0, 0, r)) @ Matrix.Rotation(0.5 + seed, 4, "Z") @ Matrix.Rotation(0.7 + 0.4 * seed, 4, "X") @ Matrix.Rotation(0.3 * seed, 4, "Y")
    return [o]


def tinbox(color="#4a6175", seed=1, open_=True, w=0.206, d=0.086):
    """鐵鉛筆盒：漆刮掉了、角上露出鐵。打開的時候蓋子往後靠，裡面有筆、橡皮擦、尺"""
    g = random.Random(seed)
    lac = surface("鐵盒漆 " + color, color, rough=(0.2, 0.36), coat=0.25, dirt=0.18, scratch=SCR, smudge=PF)
    tin = surface("鐵盒裡面", "#a3a29a", rough=(0.3, 0.46), metal=0.9, dirt=0.25, scratch=("Scratches002", 0.25, 0.5))
    out, h = pan("鐵盒", w, d, 0.017, 0.011, lac, tin), 0.017
    lid = pan("鐵盒蓋", w + 0.0016, d + 0.0016, 0.0095, 0.0115, lac, tin)
    lid.append(slab("蓋子的壓紋", (0, 0, -0.0002), (w - 0.03, d - 0.026, 0.0014), lac, 0.006, 0.0006))
    out += [rod("鉸鏈", (s * w * 0.27 - 0.016, d / 2 + 0.001, h - 0.001), (s * w * 0.27 + 0.016, d / 2 + 0.001, h - 0.001), 0.0018, M("舊鍍鉻"), 12) for s in (-1, 1)]
    a = math.radians(-(108 + g.uniform(-4, 6))) if open_ else 0.0
    T = Matrix.Translation((0, d / 2 + 0.001, h)) @ Matrix.Rotation(a, 4, "X") @ Matrix.Translation((0, -d / 2 - 0.001, 0.0092)) @ Matrix.Rotation(math.pi, 4, "Y")
    for o in lid:
        o.matrix_world = T @ o.matrix_world
    out += lid
    if open_:
        for i in range(3 + seed % 2):
            p = group("筆", desk.pen(g.choice(("#2b2f3a", "#8a2a2a", "#2f4f86", "#c9b25a", "#3f6b57")), 0.142, "鉛筆" if g.random() < 0.35 else "原子筆"))
            out.append(put(p, (0.012 * (i % 2) - 0.008, -0.026 + 0.0125 * i, 0.0022 + (0.004 if i == 3 else 0)), 90 + (180 if i % 2 else 0) + g.uniform(-4, 4)))
        out.append(slab("橡皮擦", (-0.066, 0.025, 0.0082), (0.042, 0.019, 0.012), surface("橡皮擦白", "#c9c5ba", rough=(0.6, 0.8), dirt=0.45), 0.003, 0.002, turn=g.uniform(-12, 12)))
        out.append(box("橡皮擦紙套", (-0.058, 0.0255, 0.0083), (0.024, 0.0194, 0.0126), surface("橡皮擦套", "#3f5a7a", "Paper001", 0.1, rough=(0.5, 0.7)), r=0.001, turn=g.uniform(-3, 3)))
        out.append(box("尺", (0.028, 0.0315, 0.0045), (0.15, 0.021, 0.0018), M("透明塑膠"), r=0.0004))
    return [group("鐵鉛筆盒", [real(o) if o.type != "MESH" or o.modifiers else o for o in out])]


def bento(w=0.172, d=0.118, seed=1):
    """不鏽鋼便當盒：蒸過很多次，底部發黃，兩邊的扣子扣著"""
    st = surface("便當盒的鐵", "#a8a7a2", rough=(0.2, 0.36), metal=1, dirt=0.25, low=0.0, scratch=("Scratches002", 0.3, 0.4), smudge=("SurfaceImperfections016", 0.3, 0.2))
    out = [loft("鐵便當盒", [rr(w - 0.024, d - 0.024, 0.02, 0), rr(w - 0.01, d - 0.01, 0.026, 0.004), rr(w - 0.004, d - 0.004, 0.028, 0.014), rr(w, d, 0.03, 0.044), rr(w + 0.003, d + 0.003, 0.03, 0.0455), rr(w + 0.003, d + 0.003, 0.03, 0.047)], st, sharp=60),
           loft("鐵便當盒蓋", [rr(w + 0.005, d + 0.005, 0.031, 0.0465), rr(w + 0.006, d + 0.006, 0.031, 0.048), rr(w + 0.005, d + 0.005, 0.031, 0.056), rr(w - 0.004, d - 0.004, 0.028, 0.0595), rr(w - 0.02, d - 0.02, 0.022, 0.0598), rr(w - 0.026, d - 0.026, 0.02, 0.0585)], st, sharp=60)]
    for s in (-1, 1):
        x = s * (w / 2 + 0.0046)
        out += [box("便當盒扣子", (x, 0, 0.047), (0.0022, 0.034, 0.028), st, r=0.0009), rod("便當盒扣子", (x - s * 0.001, -0.02, 0.0345), (x - s * 0.001, 0.02, 0.0345), 0.0016, st, 10), box("便當盒扣子", (x - s * 0.005, 0, 0.0612), (0.012, 0.03, 0.0016), st, r=0.0006)]
    return [group("鐵便當盒", out)]


def paperbag(color="#a98f6a", w=0.26, d=0.105, h=0.33, seed=1, hang=False):
    """紙袋：兩側往裡摺、上緣有點塌，兩條紙繩提把一條站著、一條倒向旁邊，裡面露出一個盒子"""
    g, a, b = random.Random(seed), Wave(seed), Wave(seed + 6)
    m = surface("紙袋 " + color, color, "Paper001", 0.35, detail=0.6, rough=(0.62, 0.82), bump=0.0003, dirt=0.22)
    rows = []
    for t in np.linspace(0, 1, 14):
        k, q = d / 2 * (1 - 0.26 * t ** 2), 0.03 * t ** 1.3
        e = 0.0045 * t
        ring = [(-w / 2, -k), (-w / 4, -k - 0.004 * t * (1 + a(t))), (0, -k - 0.005 * t * (1 + a(t + 1))), (w / 4, -k - 0.004 * t * (1 + b(t))), (w / 2, -k), (w / 2 - q, 0), (w / 2, k), (w / 4, k + 0.003 * b(t + 2)), (0, k + 0.004 * b(t + 3)), (-w / 4, k), (-w / 2, k), (-w / 2 + q, 0)]
        rows.append([(x + e * a(t * 2 + i * 0.7), y + e * b(t * 2 + i * 0.9), h * t) for i, (x, y) in enumerate(ring)])
    out = [loft("紙袋", rows, m, cap=(True, False), sharp=22)]
    cord = surface("紙繩", "#8d7650", rough=(0.75, 0.9), grain=0.5, dirt=0.2)
    k = d / 2 * 0.74
    out.append(tube("紙袋提把", [(-0.055, -k, h - 0.035), (-0.055, -k + 0.002, h + 0.02), (-0.047, -k + 0.008, h + 0.075), (0, -k + 0.013, h + 0.1), (0.047, -k + 0.008, h + 0.075), (0.055, -k + 0.002, h + 0.02), (0.055, -k, h - 0.035)], 0.0026, cord))
    if hang:                                                     # 掛著的時候兩條提把都被拉直
        out.append(tube("紙袋提把", [(-0.055, k, h - 0.035), (-0.054, k - 0.002, h + 0.02), (-0.04, k - 0.014, h + 0.07), (0, k - 0.024, h + 0.097), (0.04, k - 0.014, h + 0.07), (0.054, k - 0.002, h + 0.02), (0.055, k, h - 0.035)], 0.0028, cord, res=5))
    else:
        out.append(tube("紙袋提把", [(-0.055, k, h - 0.035), (-0.055, k + 0.006, h + 0.004), (-0.048, k + 0.05, h + 0.012), (0, k + 0.078, h - 0.012), (0.048, k + 0.05, h + 0.01), (0.055, k + 0.006, h + 0.004), (0.055, k, h - 0.035)], 0.0026, cord))
    out.append(put(box("袋裡的盒子", (0, 0, 0), (w * 0.62, d * 0.52, h * 0.94), surface("袋裡的盒子 %d" % (seed % 3), ("#7d8a86", "#93796a", "#8a8f9a")[seed % 3], "Paper001", 0.3, detail=0.4, rough=(0.4, 0.6), dirt=0.15), r=0.002), (-0.014, 0.004, h * 0.5), 3, (0, 2.5)))
    return [group("紙袋", [real(o) if o.type != "MESH" else o for o in out])]


def putter(seed=1):
    """靠在牆角的推桿和三顆球：主管室裡沒人看的時候在玩的"""
    st, wt = M("鍍鉻"), surface("高爾夫球", "#cfccc2", rough=(0.25, 0.4), grain=0.4, bump=0.0003, dirt=0.25)
    out = [rod("推桿", (0, 0, 0.022), (0, 0, 0.64), 0.0045, st, 16, r2=0.006), rod("推桿握把", (0, 0, 0.62), (0, 0, 0.88), 0.0095, M("橡膠黑"), 20, r2=0.0125), slab("推桿頭", (0.03, 0, 0.0135), (0.112, 0.026, 0.024), st, 0.008, 0.003), box("推桿頭的線", (0.03, 0, 0.0258), (0.002, 0.022, 0.0006), M("亮黑"), r=0)]
    club = group("推桿", [real(o) if o.type != "MESH" or o.modifiers else o for o in out])
    club.matrix_world = Matrix.Rotation(math.radians(-9), 4, "X")
    balls = [lathe("高爾夫球", [(0.0214 * math.sin(t), 0.0214 - 0.0214 * math.cos(t)) for t in np.linspace(0, math.pi, 25)], (x, y, 0), wt, 32, sharp=180) for x, y in ((0.13, -0.05), (0.19, -0.02), (0.02, -0.19))]
    return [club] + balls


def cashcrate(w=0.4, d=0.56, h=0.17, color="#54636b"):
    """銀行裝零錢用的塑膠箱：有提手洞、蓋子扣著、貼一張空白標籤"""
    m = plastic(color, dirt=0.35)
    out = [loft("零錢箱", [rr(w - 0.05, d - 0.05, 0.014, 0), rr(w - 0.03, d - 0.03, 0.016, h * 0.82)], m, sharp=40), slab("零錢箱緣", (0, 0, h * 0.84), (w - 0.012, d - 0.012, 0.018), m, 0.018, 0.004), slab("零錢箱蓋", (0, 0, h * 0.93), (w - 0.022, d - 0.022, 0.02), m, 0.018, 0.005)]
    out += [slab("零錢箱肋", (s * (w / 2 - 0.02), y, h * 0.4), (0.008, 0.012, h * 0.7), m, 0.003, 0.001, face="x") for s in (-1, 1) for y in np.linspace(-d * 0.36, d * 0.36, 5)]
    out += [slab("零錢箱提手洞", (0, -d / 2 + 0.0185, h * 0.62), (0.11, 0.003, 0.026), M("亮黑"), 0.012, 0.001, face="y"), box("標籤（留白）", (0.1, -d / 2 + 0.0195, h * 0.32), (0.07, 0.001, 0.045), desk.paper(None, "#cfc9b6", 7), r=0)]
    return [group("零錢箱", out)]
