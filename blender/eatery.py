"""店面篇：小吃店。騎樓邊的麵攤車、三張小桌、後面洗碗的地方，還有店裡一間很髒的廁所。
尺寸和位置都從 specs/sets.js 來，這裡只決定長什麼樣。沒有裝潢，每一樣都用了很多年：油膜、水痕、黑黴、鏽。
招牌、菜單、價目牌都是留白的，字後製再貼。"""
import json
import math
import random

import numpy as np
from mathutils import Vector

import bank
import common
import desk
import furniture as fu
import goods
import kit
import officeware as ow
import rooms
import school
import things
import traces
from common import spot
from goods import card, fuse, inked, litscreen, patch, rgb, soften, solid
from kit import box, group, kelvin, lathe, lin, loft, new, put, rod, slab, surface, tube
from rooms import lit, on, place, stamp
from things import M, TAU, Wave, lobes, plastic, sheet, strands

DO = {"SET71": {}}


def part(*names):
    def w(f):
        for n in names:
            DO["SET71"][n] = f
        return f
    return w


# ---------- 髒 ----------
def run(N, pos, wide, tall, lo, hi):
    """往下流的油、水、鏽：左右很密、上下拉得很長"""
    m = N.add("ShaderNodeMapping")
    m.inputs["Scale"].default_value = (1 / wide, 1 / wide, 1 / tall)
    N.link(pos, m.inputs["Vector"])
    return N.ramp(N.noise(m.outputs[0], 1.0, 4, 0.62, 0.2), lo, hi)


def greasy(k=0.4, c="#5b4420"):
    """油煙：黃黃褐褐一層，厚薄不一樣，有幾條往下滴"""
    def f(N, vec, col):
        p = N.add("ShaderNodeNewGeometry").outputs["Position"]
        a = N.math("MULTIPLY", N.ramp(N.noise(p, 3.7, 5, 0.65, 0.6), 0.36, 0.7), k)
        b = N.math("MULTIPLY", run(N, p, 0.018, 0.5, 0.56, 0.74), k * 1.1)
        return N.mix(N.math("MAXIMUM", a, b), col, lin(c))
    return f


def soil(m, fn):
    """現成的牆、地板、天花板再髒一層。fn(N, 顏色, 粗糙度) 回傳新的顏色和粗糙度。
    要記得現場座標：同一種材質在每個地方髒得不一樣，才不會像貼壁紙"""
    if m.get("soiled"):
        return m
    m["soiled"] = 1
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    N = rooms.Flat(m.node_tree)
    N.uv()
    q, r = b.inputs["Base Color"], b.inputs["Roughness"]
    ro = r.links[0].from_socket if r.links else N.math("ADD", r.default_value, 0.0)
    c, ro = fn(N, q.links[0].from_socket, ro)
    N.link(c, q)
    N.link(ro, r)
    return m


def near(N, at, r0, r1):
    """離一個點多近：r0 以內是 1，r1 以外是 0。at 可以只給 (x, y)"""
    s = 0.0
    for v, a in zip((N.x, N.y, N.z), at):
        d = N.math("SUBTRACT", v, a)
        s = N.math("ADD", N.math("MULTIPLY", d, d), s)
    return N.ramp(N.math("SQRT", s), r0, r1, 1.0, 0.0)


def tin(name="老白鐵", k=0.38, color="#a3a29c", rough=(0.28, 0.5)):
    """用了很多年的白鐵皮：油膜、水痕、菜瓜刷過的細痕"""
    return surface(name, color, rough=rough, metal=1.0, dirt=0.25, low=0.35, smudge=("Fingerprints006", 0.45, 0.45), scratch=("Scratches002", 0.2, 0.17), extra=greasy(k))      # 刮痕的圖放太大會像一根一根頭髮


def iron(name="黑鐵架", color="#2c2a27"):
    """噴黑漆的鐵架，油積了灰，邊角露出鏽"""
    def rust(N, vec, c):
        return N.mix(N.math("MULTIPLY", N.ramp(N.noise(vec, 21, 5, 0.7, 0.4), 0.58, 0.72), 0.75), c, lin("#6a3f25"))
    return surface(name, color, rough=(0.45, 0.72), dirt=0.3, spots=0.35, extra=rust)


def soot(name="燻黑的鍋底"):
    return surface(name, "#1c1916", rough=(0.55, 0.85), metal=0.3, dirt=0.4, spots=0.2)


def fire():
    """瓦斯的火：會發光的氣，不是實心的。只加光、不擋後面，底下亮、往上散掉"""
    name = "瓦斯的火"
    if name in kit.MATS:
        return kit.MATS[name]
    import bpy
    m = kit.MATS[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    N = kit.Nodes(m.node_tree)
    o, e, a, add, v = N.add("ShaderNodeOutputMaterial"), N.add("ShaderNodeEmission"), N.add("ShaderNodeBsdfTransparent"), N.add("ShaderNodeAddShader"), N.add("ShaderNodeValue")
    v.name = "power"                                               # sets.state 照時段開關就是找這個名字
    k = N.add("ShaderNodeAttribute", attribute_name="glow").outputs["Fac"]
    N.link(N.mix(N.ramp(k, 0.0, 0.8), (0.05, 0.13, 1.0), (0.24, 0.46, 1.0)), e.inputs[0])
    N.link(N.math("MULTIPLY", v.outputs[0], k), e.inputs[1])
    N.link(e.outputs[0], add.inputs[0])
    N.link(a.outputs[0], add.inputs[1])
    N.link(add.outputs[0], o.inputs[0])
    m["lit"] = json.dumps({"L1": 0.85, "L2": 0.85, "L3": 0.0})
    return m


def clear(name, tint="#eef2ec", thick=1.0, smear=0.05, gloss=0.02, film="#8f8a7c"):
    """看得穿的玻璃杯、玻璃瓶。每過一層壁帶一點顏色，愈斜的地方玻璃愈厚、顏色愈深，瓶身兩側和杯緣自然有一圈深色。
    不算折射，光線直直穿過去。用 surface(glass=…) 做的，光進不去、只剩反光，擺在鐵桌上像套了一個鐵杯。
    往下反射桌面的那部分壓低：鐵桌很亮，照實反射的話瓶底那一截看起來就是鐵的。燈的反光點在肩膀，不受影響。
    thick 側邊深多少；smear 手印和水漬多少，film 是水漬的顏色"""
    if name in kit.MATS:
        return kit.MATS[name]
    import bpy
    m = kit.MATS[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    N = kit.Nodes(m.node_tree)
    o, tr, gl, df, a, b = (N.add("ShaderNode" + x) for x in ("OutputMaterial", "BsdfTransparent", "BsdfGlossy", "BsdfDiffuse", "MixShader", "MixShader"))
    q, dot = N.add("ShaderNodeNewGeometry"), N.add("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    N.link(q.outputs["Normal"], dot.inputs[0])
    N.link(q.outputs["Incoming"], dot.inputs[1])
    slant = N.math("SUBTRACT", 1.0, N.math("ABSOLUTE", dot.outputs["Value"]), True)
    up = []
    for k in ("Normal", "Incoming"):
        up.append(N.add("ShaderNodeSeparateXYZ"))
        N.link(q.outputs[k], up[-1].inputs[0])
    back = N.math("SUBTRACT", N.math("MULTIPLY", N.math("MULTIPLY", dot.outputs["Value"], 2.0), up[0].outputs[2]), up[1].outputs[2])      # 反射出去的方向是往上還是往下
    way, c = N.math("ADD", 1.0, N.math("MULTIPLY", N.math("POWER", slant, 3.0), 5.0 * thick)), N.add("ShaderNodeCombineColor")
    for i, x in enumerate(lin(tint)):
        N.link(N.math("POWER", max(x, 1e-4), way), c.inputs[i])
    N.link(c.outputs[0], tr.inputs[0])
    gl.inputs["Roughness"].default_value = gloss
    N.link(N.math("MULTIPLY", N.math("ADD", 0.035, N.math("MULTIPLY", 0.965, N.math("POWER", slant, 5.0))), N.ramp(back, -0.35, 0.05, 0.22, 1.0)), a.inputs[0])
    N.link(tr.outputs[0], a.inputs[1])
    N.link(gl.outputs[0], a.inputs[2])
    v = N.add("ShaderNodeTexCoord").outputs["Object"]
    N.link(N.math("MULTIPLY", N.math("ADD", 0.3, N.math("MULTIPLY", 1.4, N.ramp(N.noise(v, 38, 4, 0.6, 0.2), 0.42, 0.7))), smear), b.inputs[0])
    df.inputs[0].default_value = (*lin(film), 1)
    N.link(a.outputs[0], b.inputs[1])
    N.link(df.outputs[0], b.inputs[2])
    N.link(b.outputs[0], o.inputs[0])
    return m


def flames(R, z, n, tall, seed):
    """爐頭上一圈火：根部連成一圈，每個火孔往外往上一小束。一根一根分開畫的話，遠遠看會像一排藍色的字"""
    g, m, rows = np.random.default_rng(seed), n * 6, 9
    q = np.linspace(0, TAU, m, endpoint=False)
    jet = 0.5 + 0.5 * np.cos(q * n)
    h = np.interp(q, np.linspace(0, TAU, n + 1), np.append(t := g.uniform(*tall, n), t[0])) * (0.5 + 0.5 * jet)
    P, K = [], []
    for v in np.linspace(0, 1, rows):
        r = R + h * v * 0.5
        P.append(np.stack([r * np.cos(q), r * np.sin(q), z + h * v], 1))
        K.append((1 - v) ** 1.5 * (0.45 + 0.55 * jet))
    F = [(j * m + i, j * m + (i + 1) % m, (j + 1) * m + (i + 1) % m, (j + 1) * m + i) for j in range(rows - 1) for i in range(m)]
    o = new("火", np.concatenate(P), F, fire(), True, sharp=180)
    o.data.attributes.new("glow", "FLOAT", "POINT").data.foreach_set("value", np.concatenate(K).astype(np.float32))
    return o


def wad(r, seed, mat, size=0.21, n=90, name="揉掉的衛生紙"):
    """揉成一團的衛生紙：拿一張紙真的折。順著最長的那邊一刀一刀往裡折，折到夠小為止；折痕是軟的、每一層都分開，邊邊會翻出來。
    things.paperball 是一顆有凹痕的球，貼近看像爆米花；最後硬壓成球的話會像蛋殼"""
    g = np.random.default_rng(seed)
    u = (np.arange(n + 1) / n - 0.5) * size
    x, y = [v.ravel() for v in np.meshgrid(u, u)]

    def ridge(k):                                                  # 一條一條的細皺：尖尖的脊
        a, b = g.uniform(0, TAU), g.uniform(0, TAU)
        t = (x * math.cos(a) + y * math.sin(a)) * k + 1.3 * np.sin((x * math.sin(a) - y * math.cos(a)) * k * 0.6 + b)
        return 1 - np.abs(np.sin(t))
    P = np.stack([x + 0.003 * np.sin(y * 90 + seed), y + 0.003 * np.sin(x * 70 + seed), 0.0035 * sum(ridge(k) for k in (90, 130, 190, 260))], 1)      # 撕的邊不直

    def field(P, k, amp):                                          # 慢慢變的亂流，讓每一層不要貼死
        out = np.zeros_like(P)
        for _ in range(4):
            d, a = g.standard_normal((3, 3)) * k / r, g.uniform(0, TAU, 3)
            out += np.sin(P @ d.T + a) * g.uniform(0.3, 1.0, 3)
        return out * amp * r / 2
    for i in range(40):
        P = P - P.mean(0)
        if np.quantile(np.linalg.norm(P, axis=1), 0.985) < 1.08 * r:
            break
        d = np.linalg.svd(P.T @ P)[0][:, 0] * (1 if i % 2 else -1) + g.standard_normal(3) * 0.36
        d /= np.linalg.norm(d)
        s = P @ d
        cut = max(s.max() * g.uniform(0.3, 0.62), 0.45 * r) + r * 0.2 * np.sin(P @ g.standard_normal(3) * 1.5 / r + g.uniform(0, TAU))      # 折線是彎的
        soft = r * g.uniform(0.04, 0.1)
        P = P + (np.minimum(cut - np.sqrt((s - cut) ** 2 + soft ** 2) + soft, s) - s)[:, None] * d
        P += field(P, g.uniform(0.9, 1.8), 0.05)
    P += field(P, 3.2, 0.03)
    P[:, 2] = (np.maximum(P[:, 2], np.quantile(P[:, 2], 0.05)) - np.quantile(P[:, 2], 0.05)) * 0.86      # 自己的重量：底下坐平、整團扁一點
    F = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    return new(name, P, F, mat, True, sharp=180)


def soggy(x, y, r, seed, z=0.0006):
    """濕掉、被踩過貼在地上的衛生紙：對折過兩三次，薄的地方透得到磁磚，疊起來的地方和皺的地方比較白，邊邊是撕爛的"""
    g, n = np.random.default_rng(seed), 84
    U, V = [v.ravel() for v in np.meshgrid(np.linspace(-0.5, 0.5, n + 1), np.linspace(-0.5, 0.5, n + 1))]
    P = np.stack([U * 3.3 * r, V * 2.6 * r], 1)
    wave = lambda k: np.sin(U * g.uniform(-k, k) + V * g.uniform(-k, k) + g.uniform(0, TAU))
    c = np.zeros(len(U))
    for k in (9, 14, 23, 31):
        a = g.uniform(0, TAU)
        c += (1 - np.abs(np.sin((U * math.cos(a) + V * math.sin(a)) * k + 1.1 * wave(7)))) ** 4 * (0.6 + 0.4 * wave(9))
    c = np.clip(c / 1.7, 0, 1)
    lay = np.zeros(len(U))
    for _ in range(3):                                             # 平平地折，折線有一點彎
        d = g.standard_normal(2)
        d /= np.linalg.norm(d)
        s = P @ d
        cut = np.quantile(s, g.uniform(0.6, 0.84)) + 0.12 * r * np.sin(P @ np.array([-d[1], d[0]]) * 1.7 / r + g.uniform(0, TAU))
        over = s > cut
        P = P - (2 * (s - cut) * over)[:, None] * d
        lay += over
    P += np.stack([wave(16), wave(16)], 1) * 0.05 * r
    e = 0.5 - np.maximum(np.abs(U), np.abs(V))
    thick = np.clip((e - 0.035 - 0.03 * (wave(22) + wave(37))) / 0.018, 0, 1) * np.clip(0.36 + 0.5 * c + 0.12 * wave(12), 0.12, 0.95)
    F = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    wet = surface("濕掉的衛生紙", "#c2bba9", rough=(0.28, 0.5), dirt=0.45, grain=0.3, bump=0.0004, alpha=lambda N, v: N.add("ShaderNodeAttribute", attribute_name="thick").outputs["Fac"])
    o = new("濕掉的衛生紙", np.stack([P[:, 0], P[:, 1], 0.0007 * lay + 0.0026 * c], 1), F, wet, True, sharp=180)
    o.data.attributes.new("thick", "FLOAT", "POINT").data.foreach_set("value", thick.astype(np.float32))
    return kit.move([o], (x, y, z), g.uniform(0, 360))


# ---------- 外殼 ----------
def oldwall(N, c, ro):
    """店裡的牆：左邊靠湯鍋那一段最黃，油一條一條往下滴；桌子旁邊被肩膀、椅背磨髒"""
    k = N.math("MULTIPLY", near(N, (-1.75, 1.25, 1.5), 0.3, 1.9), N.ramp(N.noise(N.pos, 2.9, 5, 0.62, 0.5), 0.25, 0.7, 0.35, 1.0))
    c = N.mix(N.math("MULTIPLY", k, 0.62), c, lin("#6a4c1f"))
    d = N.math("MULTIPLY", N.math("MULTIPLY", run(N, N.pos, 0.02, 0.8, 0.56, 0.7), N.ramp(k, 0.2, 0.7)), 0.75)
    c = N.mix(d, c, lin("#4a3010"))
    s = N.math("MULTIPLY", N.ramp(N.math("ABSOLUTE", N.math("SUBTRACT", N.z, 0.98)), 0.05, 0.34, 1.0, 0.0), N.ramp(N.noise(N.pos, 3.4, 5, 0.66, 0.4), 0.46, 0.7))
    c = N.mix(N.math("MULTIPLY", s, 0.4), c, lin("#5a4a31"))
    return c, N.math("ADD", ro, N.math("MULTIPLY", k, 0.12), True)


def oldceil(N, c, ro):
    """天花板：攤車和湯鍋上面燻成咖啡色，往後面慢慢淡掉"""
    n = N.ramp(N.noise(N.pos, 2.1, 5, 0.62, 0.6), 0.25, 0.75, 0.45, 1.0)
    k = N.math("MULTIPLY", near(N, (-1.1, 0.7), 0.4, 3.0), n)
    c = N.mix(N.math("MULTIPLY", k, 0.72), c, lin("#54391a"))
    q = N.math("MULTIPLY", near(N, (-1.0, 5.9), 0.1, 1.0), N.ramp(N.noise(N.pos, 26, 5, 0.72, 0.4), 0.5, 0.66))         # 後面潮濕，發黴
    return N.mix(N.math("MULTIPLY", q, 0.75), c, lin("#23231c")), ro


def pools(N, spots):
    """磨石子地上的積水 [(x, y, 半徑)]：中間一層水、外面一圈濕掉變深的、旁邊噴出去的水點。另外放一片上去的話，邊會像剪出來的"""
    water = damp = 0.0
    dots = N.ramp(N.noise(N.pos, 46.0, 1, 0.3, 0.2), 0.665, 0.69)
    for x, y, r in spots:
        a = (x * 7.3 + y * 3.1) % math.pi
        ex, ey = N.math("SUBTRACT", N.x, x), N.math("SUBTRACT", N.y, y)
        dx = N.math("MULTIPLY", N.math("ADD", N.math("MULTIPLY", ex, math.cos(a)), N.math("MULTIPLY", ey, math.sin(a))), 0.75)
        dy = N.math("MULTIPLY", N.math("SUBTRACT", N.math("MULTIPLY", ey, math.cos(a)), N.math("MULTIPLY", ex, math.sin(a))), 1.3)
        n = N.math("ADD", N.math("MULTIPLY", N.math("SUBTRACT", N.noise(N.pos, 3.9, 1, 0.4, 0.6), 0.5), r * 3.0), N.math("MULTIPLY", N.math("SUBTRACT", N.noise(N.pos, 13.0, 2, 0.5, 0.4), 0.5), r * 1.0))
        q = N.math("SUBTRACT", N.math("SQRT", N.math("ADD", N.math("MULTIPLY", dx, dx), N.math("MULTIPLY", dy, dy))), n)
        water = N.math("MAXIMUM", N.math("MAXIMUM", N.ramp(q, r * 0.86, r * 0.97, 1, 0), N.math("MULTIPLY", dots, N.ramp(q, r * 1.0, r * 2.4, 1, 0))), water)
        damp = N.math("MAXIMUM", N.ramp(q, r * 0.95, r * 1.5, 1, 0), damp)
    return water, damp


def oldfloor(N, c, ro):
    """地板：攤車後面、湯鍋旁邊踩出一條黑黑亮亮的油路；洗碗那裡是濕的"""
    n = N.ramp(N.noise(N.pos, 3.3, 5, 0.65, 0.7), 0.3, 0.7, 0.3, 1.0)
    k = N.math("MULTIPLY", N.math("MAXIMUM", near(N, (-0.9, 1.35), 0.25, 1.35), N.math("MULTIPLY", near(N, (0.25, 3.2), 0.1, 1.5), 0.55)), n)
    c = N.mix(N.math("MULTIPLY", k, 0.78), c, lin("#241c12"))
    w = N.math("MULTIPLY", near(N, (-0.8, 5.6), 0.35, 1.0), N.ramp(N.noise(N.pos, 3.1, 1, 0.4, 0.5), 0.4, 0.5))
    c = N.mix(N.math("MULTIPLY", w, 0.5), c, lin("#2b2820"))
    f = N.math("SUBTRACT", N.math("ADD", ro, N.math("MULTIPLY", k, -0.12)), N.math("MULTIPLY", w, 0.5))
    wet, damp = pools(N, [(-0.95, 5.72, 0.23), (-0.55, 5.62, 0.15), (-0.3, 5.92, 0.1), (-1.0, 6.12, 0.13)])
    c = N.mix(N.math("ADD", N.math("MULTIPLY", damp, 0.26), N.math("MULTIPLY", wet, 0.2)), c, lin("#1d1a13"))
    return c, N.lerp(wet, N.ramp(N.math("SUBTRACT", f, N.math("MULTIPLY", damp, 0.1)), 0.03, 1.0, 0.03, 1.0), 0.025)


WC = (0.55, 1.75, 4.71, 6.5)                                     # 廁所的四面牆在哪


def corner(N, r):
    """離牆角多近：角落的水乾不掉，黴從那裡長出來"""
    x0, x1, y0, y1 = WC
    dx = N.math("MINIMUM", N.math("SUBTRACT", N.x, x0), N.math("SUBTRACT", x1, N.x))
    dy = N.math("MINIMUM", N.math("SUBTRACT", N.y, y0), N.math("SUBTRACT", y1, N.y))
    return N.ramp(N.math("MAXIMUM", dx, dy), 0.0, r, 1.0, 0.0)      # 朝 y 的牆 dy 是 0、朝 x 的牆 dx 是 0，大的那個就是沿著牆離牆角多遠


def moldy(N, c, ro):
    """廁所的牆：磚縫和角落長黑黴，馬桶旁邊一片黃，排風扇和水管下面是鏽水"""
    dot = N.ramp(N.noise(N.pos, 62, 5, 0.74, 0.35), 0.5, 0.64)
    area = N.ramp(N.noise(N.pos, 2.3, 4, 0.6, 0.6), 0.4, 0.66)
    high = N.ramp(N.z, 1.5, 2.6, 0.25, 1.0)
    low = N.ramp(N.z, 0.05, 0.55, 1.0, 0.0)
    k = N.math("MULTIPLY", dot, N.math("MAXIMUM", N.math("MULTIPLY", corner(N, 0.28), 1.0), N.math("MULTIPLY", area, N.math("MAXIMUM", high, low))))
    pee = N.math("MULTIPLY", near(N, (1.16, 6.3, 0.15), 0.25, 0.95), N.ramp(N.noise(N.pos, 6.1, 5, 0.66, 0.6), 0.34, 0.66))
    c = N.mix(N.math("MULTIPLY", pee, 0.55), c, lin("#7d5c1c"))
    rust = 0.0
    for x, z, w in ((1.49, 2.04, 0.13), (0.96, 1.93, 0.27), (0.72, 1.7, 0.08)):     # 扇子、氣窗、水管接頭往下流
        s = N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(N.math("ABSOLUTE", N.math("SUBTRACT", N.x, x)), w * 0.6, w, 1.0, 0.0), N.math("MULTIPLY", N.ramp(N.z, z - 0.02, z, 1.0, 0.0), N.ramp(N.z, z - 1.1, z, 0.0, 1.0))), run(N, N.pos, 0.016, 0.9, 0.48, 0.68))
        rust = N.math("MAXIMUM", s, rust)
    rust = N.math("MULTIPLY", rust, N.math("GREATER_THAN", N.y, 6.3))
    c = N.mix(N.math("MULTIPLY", rust, 0.7), c, lin("#6b3a16"))
    c = N.mix(N.math("MULTIPLY", k, 0.9), c, lin("#1b1c17"))
    return c, N.math("ADD", ro, N.math("MULTIPLY", k, 0.4), True)


def filthy(N, c, ro):
    """廁所的地：牆邊黑一圈，馬桶腳下一圈黃褐色，走的地方是一層灰泥水"""
    edge = N.math("MULTIPLY", N.ramp(N.math("MINIMUM", N.math("MINIMUM", N.math("SUBTRACT", N.x, WC[0]), N.math("SUBTRACT", WC[1], N.x)), N.math("MINIMUM", N.math("SUBTRACT", N.y, WC[2]), N.math("SUBTRACT", WC[3], N.y))), 0.0, 0.17, 1.0, 0.0), N.ramp(N.noise(N.pos, 9.0, 5, 0.7, 0.6), 0.3, 0.6))
    c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(N.pos, 2.6, 5, 0.66, 0.8), 0.32, 0.66), 0.62), c, lin("#3f3524"))
    pee = N.math("MULTIPLY", near(N, (1.16, 5.98), 0.2, 0.52), N.ramp(N.noise(N.pos, 7.0, 5, 0.66, 0.5), 0.3, 0.62))
    c = N.mix(N.math("MULTIPLY", pee, 0.72), c, lin("#6e4d14"))
    return N.mix(N.math("MULTIPLY", edge, 0.88), c, lin("#16150f")), ro


def pvc(frame=False):
    """塑膠門：原本是米白色，曬黃了，把手旁邊一圈手垢，靠地那一截泡水發霉。
    門框要另外一份：門板的高度從門自己的底下算，門框每一支的零點在自己中間，用同一份會整支變黑"""
    def f(N, vec, c):
        w = N.add("ShaderNodeNewGeometry").outputs["Position"]
        p = N.add("ShaderNodeSeparateXYZ")
        N.link(w if frame else N.add("ShaderNodeTexCoord").outputs["Object"], p.inputs[0])
        x, z, at = p.outputs[0], p.outputs[2], w if frame else vec
        dx, dz = N.math("SUBTRACT", x, 1.29 if frame else 0.52), N.math("SUBTRACT", z, 1.08 if frame else 1.0)
        d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", dx, dx), N.math("MULTIPLY", N.math("MULTIPLY", dz, dz), 0.18 if frame else 0.5)))
        n = N.noise(at, 17.0, 5, 0.66, 0.1)
        c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(d, 0.03, 0.22 if frame else 0.26, 1.0, 0.0), N.ramp(n, 0.32, 0.64)), 0.6), c, lin("#4a3c26"))
        c = N.mix(N.math("MULTIPLY", run(N, vec, 0.02, 0.6, 0.58, 0.74), 0.28), c, lin("#5c4a2c"))
        wet = N.math("ADD", N.ramp(z, 0.0, 0.5, 1.0, 0.0), N.math("MULTIPLY", N.math("SUBTRACT", N.noise(at, 11.0, 5, 0.7, 0.1), 0.5), 1.1))
        c = N.mix(N.math("MULTIPLY", N.ramp(wet, 0.45, 1.05), 0.62), c, lin("#4b412b"))
        spot = N.math("MULTIPLY", N.ramp(N.noise(at, 150, 4, 0.72, 0.1), 0.53, 0.64), N.ramp(wet, 0.2, 0.75))
        return N.mix(N.math("MULTIPLY", spot, 0.85), c, lin("#1d1c15"))
    return surface("廁所塑膠門框" if frame else "廁所塑膠門", "#b7ad8f", rough=(0.3, 0.5), dirt=0.3, smudge=("Fingerprints006", 0.6, 0.4), scratch=("Scratches002", 0.7, 0.35), extra=f)


def pvcdoor(w, h, leaf):
    """便宜的塑膠門：兩塊凸起來的框、下面一段百葉（斷了一片）、喇叭鎖"""
    m, st = pvc(), M("舊鍍鉻")
    out = [box("廁所門", (x, 0, h / 2), (0.075, 0.034, h), m, r=0.004) for x in (0.0375, w - 0.0375)]
    out += [box("廁所門", (w / 2, 0, z), (w - 0.148, 0.033, t), m, r=0.003) for z, t in ((0.06, 0.12), (0.47, 0.1), (1.17, 0.09), (h - 0.05, 0.1))]
    for z0, z1 in ((0.518, 1.127), (1.213, h - 0.098)):          # 兩塊薄板，中間再凸一圈
        z, t = (z0 + z1) / 2, z1 - z0
        out.append(box("廁所門板", (w / 2, 0, z), (w - 0.146, 0.012, t + 0.004), m, r=0))
        for s in (-1, 1):
            a, b = (w - 0.15) / 2 - 0.035, t / 2 - 0.035
            out += [box("廁所門線板", (w / 2 + u * a, s * 0.008, z), (0.014, 0.008, 2 * b + 0.014), m, r=0.003) for u in (-1, 1)] + [box("廁所門線板", (w / 2, s * 0.008, z + u * b), (2 * a - 0.0135, 0.0079, 0.014), m, r=0.003) for u in (-1, 1)]
    for i in range(12):
        if i != 7:
            out.append(box("廁所門百葉", (w / 2, 0, 0.138 + 0.0255 * i), (w - 0.146, 0.03, 0.0035), m, r=0.001, tilt=(40, 0)))
    out.append(put(box("斷掉的百葉", (0, 0, 0), (w - 0.21, 0.028, 0.0035), m, r=0.001), (w / 2 + 0.028, 0.004, 0.309), 0, (52, 7)))
    for s in (-1, 1):                                              # 喇叭鎖
        out.append(lathe("喇叭鎖", [(0, 0), (0.033, 0), (0.034, 0.004), (0.02, 0.008), (0.0115, 0.014), (0.0115, 0.028), (0.022, 0.038), (0.027, 0.05), (0.025, 0.06), (0.012, 0.0645), (0, 0.065)], (w - 0.062, s * 0.0165, 1.0), st, 34, tilt=(-90 * s, 0)))
    out += [rod("鉸鏈", (0.001, 0.02, z - 0.045), (0.001, 0.02, z + 0.045), 0.006, M("鏽鐵"), 14) for z in (0.22, h / 2, h - 0.22)]
    return [group("廁所門", solid(out))]


def eatery_shell(S):
    wall = soil(rooms.tiles("小吃店牆磚", "#c4bfac", 0.15, 0.15, gap=0.003, grout="#75694f", vary=0.055, rough=(0.1, 0.28), tilt=0.011, odd=("#a9a287", 0.03), dirt=0.8, damp=0.5, drip=0.5, stain="#6b5530", upper=(1.5, "#b5aa8a")), oldwall)
    side = rooms.tiles("小吃店側牆磚", "#90826e", 0.2, 0.1, gap=0.004, grout="#5f574a", vary=0.1, rough=(0.2, 0.42), shift=0.5, dirt=0.65, drip=0.6, damp=0.3)
    wc = soil(rooms.tiles("小吃店廁所牆磚", "#adb5a4", 0.1, 0.1, gap=0.0032, grout="#4f4b3c", vary=0.09, rough=(0.12, 0.34), tilt=0.015, odd=("#bfae9a", 0.035), dirt=0.95, damp=0.95, drip=0.8, stain="#5b4a28", upper=(1.8, "#a39c82")), moldy)
    alu = surface("舊鋁窗", "#8f8e86", rough=(0.4, 0.6), metal=0.85, dirt=0.5, spots=0.4, extra=greasy(0.5))
    sill = surface("廁所門檻", "#6f6a5c", "Granite001A", 0.4, keep=0.2, rough=(0.25, 0.5), dirt=0.6)

    def walls(w):
        n = w["name"]
        return {"店面": (wall, side, side), "左邊的牆": (wall, side, side), "右邊的牆": (side, wall, side), "廁所右邊的牆": (side, wc, side), "最後面的牆": (side, wall, alu),
                "廁所最裡面的牆": (side, wc, alu), "廁所前面的牆": (wc, wall, wall), "廁所旁邊的牆": (wc, wall, wall)}[n]

    def hole(w, h):
        n = h.get("name")
        if n == "廁所門框":
            return dict(frame=dict(mat=pvc(True), wide=0.045, deep=0.13, sill=sill))
        if n in ("後面的窗框", "氣窗框"):
            return dict(window=dict(frame=alu, gl=rooms.glass("油油的玻璃", 0.3), side=-1), deep=0.034)
        return dict(portal=(0.1, (0, 1, 0)))
    dull = {"L1": (0.94, 1.0, 0.98), "L2": (1.2, 0.86, 0.55), "L3": (1.0, 0.86, 0.7)}
    out = rooms.shell(S, dict(
        floor={"shop": soil(rooms.terrazzo("小吃店磨石子", base="#7f7863", chips=("#b3ac96", "#54514a", "#97896a", "#737c6c"), wear=0.62, rough=(0.2, 0.46), strip=0.9, u0=-1.75, v0=0.02, stripc="#8a774a"), oldfloor), "back": kit.MATS["小吃店磨石子"],
               "wc": soil(rooms.tiles("小吃店廁所地磚", "#7f8a84", 0.05, 0.05, gap=0.004, grout="#3a372c", vary=0.17, rough=(0.2, 0.45), tilt=0.012, odd=("#a69a84", 0.05), dirt=0.9, bump=0.0012, stain="#4a3f26",
                                      wet=[(1.3, 5.25, 0.24), (0.92, 5.5, 0.17), (0.82, 6.12, 0.2), (1.5, 5.62, 0.12)]), filthy),
               "arcade": rooms.tiles("小吃店騎樓地磚", "#7c7468", 0.2, 0.2, gap=0.004, grout="#4f493e", vary=0.12, rough=(0.3, 0.55), dirt=0.75, stain="#3f3626", bump=0.0014, odd=("#8f7d6c", 0.05), wet=[(-0.35, -0.75, 0.13), (-1.55, -1.0, 0.18)])},
        ceil={"shop": soil(rooms.paint("小吃店天花板", "#b0a78f", dirt=0.5, scuff=0, stain="#6b5730"), oldceil), "back": kit.MATS["小吃店天花板"], "wc": soil(rooms.paint("小吃店廁所天花板", "#a8a28c", dirt=0.6, scuff=0, stain="#5d4c2c"), moldy),
              "arcade": rooms.paint("小吃店騎樓天花板", "#aca692", dirt=0.6, scuff=0, stain="#6f6143")},
        wall=walls, hole=hole, doors={"廁所門": pvcdoor}, stretch={"arcade": ((-20, 20), (-3.3, -0.12))},
        fill={"後面窗戶的玻璃": rooms.frosted("後面窗戶的玻璃", {"L1": 7.0, "L2": 0.3, "L3": 0.02}, dull, low=1.4), "廁所氣窗的玻璃": rooms.frosted("廁所氣窗的玻璃", {"L1": 15.0, "L2": 0.3, "L3": 0.02}, dull, low=1.7)}))
    out += [box("樓板", (0, 3.2, -0.062), (3.9, 6.8, 0.1), surface("樓板", "#3f3d39", rough=(0.8, 1.0)), r=0), box("門檻石", (0, -0.06, -0.0045), (3.74, 0.128, 0.01), sill, r=0.001)]
    out += [box("磁磚收邊", at, size, surface("小吃店磁磚收邊", "#b3ac94", rough=(0.14, 0.3), dirt=0.6), r=0.003) for at, size in (((-1.747, 3.25, 1.503), (0.01, 6.5, 0.012)), ((1.747, 2.305, 1.503), (0.01, 4.61, 0.012)))]
    q = kit.MATS["小吃店磁磚收邊"]
    out += [box("磁磚收邊", at, size, q, r=0.003) for at, size in (((1.525, 4.607, 1.503), (0.45, 0.01, 0.012)), ((0.447, 5.58, 1.503), (0.01, 1.84, 0.012)), ((-0.265, 6.497, 1.503), (1.43, 0.01, 0.012)))]
    out.append(box("門楣上的牆", (0, -0.06, 3.232), (3.74, 0.119, 0.36), side, r=0))         # 騎樓比店裡高一截
    # 廁所磁磚貼到 1.8 公尺，上面是油漆
    t = surface("廁所磁磚收邊", "#9aa08d", rough=(0.16, 0.34), dirt=0.8)
    out += [box("廁所磁磚收邊", (1.747, 5.605, 1.803), (0.01, 1.79, 0.012), t, r=0.003), box("廁所磁磚收邊", (0.553, 5.605, 1.803), (0.01, 1.79, 0.012), t, r=0.003), box("廁所磁磚收邊", (1.525, 4.713, 1.803), (0.45, 0.01, 0.012), t, r=0.003)]
    return out


DO["SET71"]["不用做"] = ("對面的騎樓", "對面的店面（留白）", "對面的招牌（留白）", "對面的樓上")


# ---------- 外面的街 ----------
FAR = (("#bdb59d", "#7a332b"), ("#2f5648", "#c9c2aa"), ("#94423a", "#cfc4a6"), ("#3c546b", "#c4c5bd"), ("#b39f6e", "#403a33"), ("#c2bdad", "#34506a"), ("#6f2f2a", "#c4ad78"))


def far_sign(i, w=1640, h=264):
    """對面的招牌：底色、一排像字的東西、旁邊一個圓圓的標誌、底下一行小的。不能用灰條代替，晚上隔著馬路也看得出來是假的"""
    g, (bg, fg) = random.Random(300 + i), FAR[i % len(FAR)]
    a, ink = np.ones((h, w, 3)) * rgb(bg), np.zeros((h, w), np.float32)
    n, k = 4 + i % 3, 128
    x0 = (w - n * (k + 34) + (170 if i % 2 else -150)) // 2
    for j in range(n):
        kit.glyph(ink, x0 + j * (k + 34), 34, k, 15, g)
    for j in range(9 + i % 4):
        kit.glyph(ink, x0 + 6 + j * 47, 190, 38, 4, g)
    a = a * (1 - ink[..., None]) + ink[..., None] * rgb(fg)
    u = x0 - 130 if i % 2 else x0 + n * (k + 34) + 90
    goods.disc(a, u, h / 2, 74, rgb(fg))
    goods.disc(a, u, h / 2, 52, rgb(bg))
    patch(a, u - 30, h / 2 - 8, u + 30, h / 2 + 8, rgb(fg))
    return soften(a, 2)


def far_film(i, w=740, h=300):
    """對面店面玻璃上貼的霧面膜：裡面的東西糊成一團一團的顏色，中間一條色帶和一行像字的東西"""
    g, r = np.random.default_rng(80 + i), random.Random(80 + i)
    s = np.ones((25, 62, 3)) * rgb("#a3a396")                       # 先在小張上畫，放大之後才夠糊
    for _ in range(60):
        x, y = int(g.integers(0, 60)), int(g.integers(6, 23))
        s[y:y + int(g.integers(2, 6)), x:x + int(g.integers(2, 5))] = rgb(("#7a5a4f", "#5f6c70", "#8f8362", "#6a705f", "#8d8576", "#5d5a55")[int(g.integers(6))]) * g.uniform(0.75, 1.05)
    s = soften(s, 8)
    y, x = np.linspace(0, 24, h), np.linspace(0, 61, w)
    a = np.stack([np.array([np.interp(x, range(62), row) for row in np.array([np.interp(y, range(25), s[:, j, k]) for j in range(62)]).T]) for k in range(3)], -1)
    a = soften(a, 40) * (1.05 - 0.4 * np.linspace(0, 1, h)[:, None, None])
    c, ink = rgb(FAR[(i + 2) % len(FAR)][0]), np.zeros((h, w), np.float32)
    patch(a, 0, h * 0.13, w, h * 0.33, c * 0.8)
    for j in range(8):
        kit.glyph(ink, 150 + j * 56, int(h * 0.165), 42, 4, r)
    a = a * (1 - ink[..., None]) + ink[..., None] * rgb("#bdb9aa")
    return soften(a, 1)


def opposite(x, w, floors, color, seed):
    """對面一間透天店面：銀行那邊做的房子，補上騎樓地板和門楣（不然會看穿到後面的天色），招牌換成有字的樣子，有兩間的玻璃貼了霧面膜"""
    y, i = -15.2, seed - 27
    out = []
    for o in bank.shophouse(x, w, floors, color, seed):
        if o.name.startswith(("對面招牌的光", "招牌色塊")):
            kit.bpy.data.objects.remove(o)
        else:
            out.append(o)
    out += [box("對面騎樓地板", (x, y - 1.68, -0.06), (w + 0.04, 3.34, 0.12), surface("對面騎樓地板", "#77736a", rough=(0.35, 0.6), dirt=0.6), r=0), box("對面門楣", (x, y - 3.2, 3.13), (w - 0.1, 0.14, 0.62), surface("對面騎樓牆", "#8a8476"), r=0)]
    W, H, z = w - 0.48, 0.66, 3.92
    face = lambda name, mat: put(card(name, W, H, mat), (x, y + 0.303, z), 180)
    day, night = face("對面招牌（留白）", inked("對面招牌%d" % i, lambda: far_sign(i), "#c9c5b8", (0.3, 0.5), 0.35, 0.1)), face("對面招牌的光", litscreen("對面招牌的光%d" % i, lambda: far_sign(i), {"L2": 2.2}))
    day["only"], night["only"] = "L1,L3", "L2"
    out += [day, night]
    if seed % 3 and i in (4, 5):
        h = 1.42 if i == 4 else 1.2
        out.append(put(card("對面店面的貼膜", w - 0.94, h, litscreen("對面貼膜%d" % i, lambda: far_film(i), {"L1": 0.4, "L2": 0.62})), (x, y - 3.186, 0.31 + h / 2), 180))
    return out


@part("外面")
def street(S):
    """騎樓：兩邊隔壁都拉下鐵門。馬路、對面一排透天店面、電線桿、路燈"""
    out = []
    skin = rooms.tiles("小吃店側牆磚", "#90826e", 0.2, 0.1)
    for s, c in ((-1, "#7f8a86"), (1, "#a08f74")):
        out += [box("隔壁的牆", (s * 2.21, -0.06, 1.7), (0.68, 0.12, 3.4), skin, r=0), box("隔壁的牆", (s * 4.35, -0.05, 3.05), (3.6, 0.1, 0.7), skin, r=0), box("隔壁的牆", (s * 13.05, -0.06, 1.7), (13.8, 0.12, 3.4), skin, r=0)]
        got = bank.shutter({"size": [3.44, 0.03, 2.7]}, (s * 4.35, -0.05, 0), 0, 0)
        m = surface("隔壁鐵捲門" + c, c, rough=(0.4, 0.6), metal=0.3, dirt=0.5, spots=0.3, low=0.6, scratch=("Scratches002", 0.6, 0.35), extra=lambda N, vec, q: N.mix(N.math("MULTIPLY", run(N, N.add("ShaderNodeNewGeometry").outputs["Position"], 0.03, 0.9, 0.54, 0.72), 0.45), q, lin("#5b3d25")))
        got[0].data.materials[0] = m
        out += got
        # 鐵門上貼了又撕的小廣告
        out += [put(o, (s * 4.35 + x, -0.0535, z), 0, (0, t)) for i, (x, z, w, t, q) in enumerate(((-0.9, 1.35, 0.15, 4, "#c6b58c"), (-0.62, 1.42, 0.11, -7, "#b7c0c0"), (0.4, 1.52, 0.21, 2, "#c9c3b0"), (1.05, 1.22, 0.12, 9, "#bd9d8d"))) for o in fu.pinned(w, w * 1.35, "橫線", 70 + i, q, pins=False)]
    road = surface("柏油", "#4b4b4a", "Asphalt031", 2.2, keep=0.3, detail=1.0, rough=(0.75, 0.95), bump=0.003, dirt=0.45)
    out.append(new("馬路", [(-40, -14.6, -0.12), (40, -14.6, -0.12), (40, -3.3, -0.12), (-40, -3.3, -0.12)], [(0, 1, 2, 3)], road))
    curb, wh = surface("路緣石", "#8d897e", rough=(0.7, 0.9), dirt=0.55), surface("標線", "#b7b4a8", rough=(0.6, 0.8), dirt=0.5)
    out += [box("路緣石", (0, y, -0.06), (80, 0.14, 0.122), curb, r=0.012) for y in (-3.32, -14.55)]
    out += [box("停車格", (x, -4.6, -0.1192), (0.06, 1.9, 0.0016), wh, r=0) for x in (-2.11, -1.29, -0.47, 0.35, 1.17, 1.99)] + [box("停車格", (-0.06, -5.58, -0.1191), (4.16, 0.06, 0.0016), wh, r=0)]
    out += [box("雙黃線", (0, -9.0 + s * 0.12, -0.1192), (80, 0.1, 0.0016), surface("黃標線", "#a8873f", rough=(0.6, 0.8), dirt=0.45), r=0) for s in (-1, 1)]
    far, x = [], -21.6
    for i, (w, f, c) in enumerate(((4.6, 3, "#8f8f86"), (4.4, 4, "#7d7468"), (4.2, 3, "#93836f"), (4.6, 3, "#868a84"), (4.4, 4, "#9b8f7e"), (4.4, 3, "#77736d"), (4.8, 5, "#8a8273"), (4.4, 3, "#95908a"), (4.6, 4, "#7b7f79"))):
        far += opposite(x + w / 2, w - 0.04, f, c, i + 27)
        x += w
    for i, (sx, c, h) in enumerate(((-8.4, "#7d8284", None), (-7.5, "#1f2124", "#4a4f55"), (-3.9, "#23323f", None), (-3.0, "#a8a498", None), (0.4, "#6b1f1c", None), (3.4, "#1f2124", None), (4.3, "#8a8d8b", "#2f3440"), (7.0, "#3d4a54", None))):
        far += stamp(("機車", c, h), lambda: bank.scooter(c, i + 1, h), (sx, -13.6, -0.12), 180 + (i * 5) % 9 - 4, tilt=(0, (i * 3) % 5 - 2))
    far += rooms.tree((2.1, -13.9, 4.8), (4.2, 3.6, 3.6), 25, 6000, 0.075) + rooms.tree((-9.8, -13.9, 5.0), (4.6, 4.0, 3.8), 28, 6000, 0.075)
    pole = surface("電線桿", "#7d7a72", rough=(0.7, 0.9), dirt=0.5)
    for px in (-5.7, 5.6):
        far += [rod("電線桿", (px, -14.6, -0.1), (px, -14.6, 9.4), 0.15, pole, 20, r2=0.1), tube("路燈桿", [(px, -14.5, 6.6), (px, -13.6, 7.4), (px, -12.4, 7.6)], 0.035, M("鐵灰")), slab("路燈", (px, -12.2, 7.58), (0.2, 0.55, 0.09), M("鐵灰"), 0.05, 0.01),
                new("路燈的光", [(px - 0.08, -12.42, 7.528), (px + 0.08, -12.42, 7.528), (px + 0.08, -11.98, 7.528), (px - 0.08, -11.98, 7.528)], [(3, 2, 1, 0)], lit("路燈的光", kelvin(3400), {"L2": 60.0, "L3": 420.0}))]
    far += [tube("電線", [(-5.7 + 11.3 * t, -14.6 + 0.1 * i, z - 0.4 * 4 * t * (1 - t)) for t in np.linspace(0, 1, 9)], 0.012, M("黑線")) for i, z in enumerate((8.9, 8.5, 7.9))]
    for o in far:                                                  # 這條路窄一點，對面整排往前挪
        o.location.y += 0.6
    # 騎樓天花板的燈（隔壁也有）、鐵捲門的軌道：白天門收在上面，兩邊的軌道還是看得到
    out += [slab("騎樓燈", (x, -1.7, 3.37), (0.3, 0.3, 0.06), M("黃白塑膠"), 0.14, 0.01) for x in (-5.0, 0.0, 5.0)] + [lathe("騎樓燈的光", [(0, 0), (0.12, 0), (0.12, 0.004), (0, 0.004)], (x, -1.7, 3.334), lit("騎樓燈的光", kelvin(4300), {"L2": 14.0, "L3": 14.0}), 28) for x in (-5.0, 0.0, 5.0)]
    out += [box("鐵捲門軌道", (s * 1.81, -0.142, 1.35), (0.06, 0.07, 2.7), surface("舊軌道", "#8d8c86", rough=(0.4, 0.6), metal=0.8, dirt=0.5, low=0.5), r=0.003) for s in (-1, 1)]
    out += [box("鐵捲門箱", (0, -0.13, 2.67), (3.56, 0.1, 0.09), surface("舊軌道", "#8d8c86"), r=0.004)]
    return out + far


@part("騎樓的柱子")
def columns(p, at, turn, k):
    w, d, h = p["size"]
    m = rooms.tiles("小吃店騎樓柱磚", "#8d8676", 0.1, 0.1, gap=0.003, grout="#57503f", vary=0.09, rough=(0.2, 0.42), dirt=0.6, drip=0.4, damp=0.4)
    out = [box("騎樓的柱子", at, (w, d, h), m, r=0.008)]
    for i, (z, a, c) in enumerate(((1.46, 0.19, "#c4b48e"), (1.3, 0.13, "#b3bdc0"), (1.6, 0.11, "#cfc9b6"))[:2 + k]):
        out += [put(o, (at[0] + (i - 0.8) * 0.13, at[1] + d / 2 - 0.0002, z), 180, (0, (4, -6, 9)[i])) for o in fu.pinned(a, a * 1.35, "橫線", 80 + i + k, c, pins=False)]
    return out


@part("騎樓外緣的樑")
def archbeam(p, at, turn, k):
    return [box("騎樓外緣的樑", at, (38, p["size"][1], p["size"][2]), rooms.paint("小吃店騎樓樑漆", "#a39b86", dirt=0.6, scuff=0, drip=0.6), r=0.008)]


@part("停在騎樓外的機車")
def scooters(p, at, turn, k):
    return bank.scooters(p, at, turn, (k * 2 + 3) % 7 - (4 if at[0] > 0 else 0))


# ---------- 碗盤 ----------
WHITE = "#cdc8b6"


def ware(name="美耐皿碗", color=WHITE):
    """用了很久的美耐皿碗盤：不亮了，筷子刮出細痕，邊邊有一點黃"""
    return surface(name, color, rough=(0.22, 0.42), dirt=0.22, coat=0.12, smudge=("SurfaceImperfections016", 0.3, 0.35), scratch=("Scratches002", 0.22, 0.4), extra=lambda N, v, c: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 14, 4, 0.6), 0.5, 0.75), 0.3), c, lin("#8d7a4f")))


OUT = ((0.0, 0.004), (0.026, 0.004), (0.028, 0.0), (0.033, 0.0), (0.0335, 0.007), (0.05, 0.0145), (0.068, 0.034), (0.0795, 0.056), (0.0835, 0.0655))
IN = ((0.0845, 0.0662), (0.0822, 0.0664), (0.0772, 0.0555), (0.0652, 0.0345), (0.047, 0.0175), (0.02, 0.0105), (0.0, 0.01))


def rim(prof, z):
    """這條輪廓在高度 z 的半徑"""
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return prof[-1][0]


def bowl(s=1.0, band="#4a6a82", h=1.0, color=WHITE):
    """一個碗：外面靠近碗口有一圈印的線，磨掉了一點"""
    m = ware("美耐皿碗" + color, color)
    out = [lathe("碗", [(r * s, z * s * h) for r, z in OUT + IN], (0, 0, 0), m, 56, sharp=50)]
    if band:
        b = surface("碗上的線" + band, band, rough=(0.3, 0.5), dirt=0.3)
        for z0, z1 in ((0.0555, 0.058), (0.0515, 0.0524)):
            out.append(lathe("碗上的線", [(rim(OUT, z) * s + 0.0003, z * s * h) for z in (z0, z1)], (0, 0, 0), b, 56))
    return out


def dish(R=0.105, band="#4a6a82"):
    """淺盤：盤底平、邊緣翹起來一圈"""
    k = R / 0.105
    out = [lathe("盤子", [(r * k, z) for r, z in ((0, 0.003), (0.05, 0.003), (0.052, 0), (0.058, 0), (0.0585, 0.004), (0.085, 0.0105), (0.1035, 0.0205), (0.105, 0.0218), (0.1035, 0.0226), (0.085, 0.0135), (0.062, 0.0085), (0, 0.0078))], (0, 0, 0), ware("美耐皿盤"), 64, sharp=50)]
    if band:
        out.append(lathe("盤子上的線", [(0.0945 * k, 0.01915), (0.0972 * k, 0.0205)], (0, 0, 0), surface("碗上的線" + band, band, rough=(0.3, 0.5), dirt=0.3), 64))
    return out


def saucer():
    """沾醬碟：醬油膏加一點辣醬，沒有攪勻"""
    def mixed(N, v, c):
        c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 46, 4, 0.6, 1.2), 0.5, 0.62), 0.85), c, lin("#8a3414"))
        return N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 150, 3, 0.6), 0.62, 0.7), 0.6), c, lin("#b0611f"))
    return [group("沾醬碟", solid([lathe("沾醬碟", [(0, 0.002), (0.022, 0.002), (0.0235, 0), (0.026, 0), (0.0265, 0.003), (0.036, 0.0115), (0.0415, 0.0188), (0.042, 0.0197), (0.041, 0.0202), (0.035, 0.0132), (0.025, 0.0055), (0, 0.005)], (0, 0, 0), ware(), 48),
                                 lathe("沾醬", [(0.0336, 0.012), (0.031, 0.0112), (0.015, 0.0113), (0, 0.0113)], (0, 0, 0), surface("沾醬", "#2f150a", rough=(0.04, 0.14), coat=0.5, extra=mixed), 40)]))]


def stackbowls(n=9, s=1.0, seed=1, band="#4a6a82"):
    """一疊碗：沒有疊很正，每個歪一點"""
    g, out = random.Random(seed), []
    for i in range(n):
        out += kit.move(bowl(s, band), (g.uniform(-1, 1) * 0.0016, g.uniform(-1, 1) * 0.0016, 0.0145 * s * i + (0.0004 * i)), g.uniform(0, 360), (g.uniform(-0.7, 0.7), g.uniform(-0.7, 0.7)))
    return [group("一疊碗", out)]


def sticks(paths, color="#a8804c", name="筷子"):
    """筷子：頭粗尾細，方的那一頭朝第一點"""
    m, out = surface("筷子" + color, color, "ash_veneer", 0.12, keep=0.25, rough=(0.4, 0.62), dirt=0.35, turn=(math.pi / 2, 0, 0)), []
    for a, b in paths:
        out.append(rod(name, a, b, 0.0036, m, 8, r2=0.0021))
    return out


# ---------- 吃的 ----------
def flesh(name, lean, fat, k=0.5, scale=(26, 26, 170), rough=(0.24, 0.42), coat=0.3, dark=None):
    """滷過、燙過的肉：一絲一絲的紋、夾著一層一層的油花，表面油亮"""
    def f(N, v, c):
        m = N.add("ShaderNodeMapping")
        m.inputs["Scale"].default_value = scale
        N.link(v, m.inputs["Vector"])
        a = N.noise(m.outputs[0], 1.0, 4, 0.6, 0.5)
        c = N.mix(N.math("MULTIPLY", N.ramp(a, 0.45, 0.62), k), c, lin(fat))
        return N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 90, 4, 0.7), 0.5, 0.72), 0.5), c, lin(dark) if dark else tuple(x * 0.4 for x in lin(lean)))
    return surface(name, lean, rough=rough, coat=coat, dirt=0.25, grain=0.25, bump=0.0004, extra=f)


def waxy(m, k=0.35, scale=0.006, radius=(1.0, 0.5, 0.35)):
    """光會透進去一點點：肉、油脂、豆腐。少了這個，近看像塑膠模型"""
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Subsurface Weight"].default_value, b.inputs["Subsurface Scale"].default_value = k, scale
    b.inputs["Subsurface Radius"].default_value = radius
    return m


PORK = lambda: waxy(flesh("白切肉", "#8f7563", "#ab9580", 0.6, (46, 46, 46), (0.28, 0.5), 0.2))      # 嘴邊肉
LIVER = lambda: flesh("豬肝", "#54392f", "#6b4c40", 0.35, (60, 60, 60), (0.26, 0.46), 0.25)
GUT = lambda: waxy(flesh("粉腸", "#a07c68", "#bb9d86", 0.5, (50, 50, 50), (0.16, 0.34), 0.45, "#6d4c3c"))
TONGUE = lambda: waxy(flesh("豬舌", "#8a6e62", "#a48b7d", 0.5, (70, 70, 70), (0.34, 0.55), 0.15, "#5f463c"))
EGG = lambda: flesh("滷蛋", "#7d5027", "#5b3516", 0.4, (18, 18, 18), (0.16, 0.32), 0.5, "#4a2a10")
TOFU = lambda: flesh("豆干", "#7f5630", "#9a7145", 0.4, (30, 30, 30), (0.32, 0.5), 0.2, "#4e2f14")
KELP = lambda: surface("海帶", "#222a19", rough=(0.2, 0.42), coat=0.25, dirt=0.3, grain=0.4, bump=0.0004, extra=lambda N, v, c: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 55, 4, 0.65), 0.42, 0.66), 0.55), c, lin("#3b4425")))
SOY = lambda: surface("醬油膏", "#1d0e07", rough=(0.04, 0.12), coat=0.5)
SCALLION = lambda: surface("蔥花", "#55803a", rough=(0.3, 0.5), extra=lambda N, v, c: N.mix(N.ramp(N.noise(v, 60, 2), 0.42, 0.62), c, lin("#a9b98a")))
GINGER = lambda: surface("薑絲", "#d2bd80", rough=(0.35, 0.55), coat=0.15)


def blob(name, w, d, h, mat, seed=1, wob=0.08, n=30, m=10, sq=2.4):
    """一塊軟軟的東西（肉、蛋）：底貼著盤子，輪廓歪歪的"""
    a, b, rows = lobes(seed), lobes(seed + 50, (2, 3, 4)), []
    for j in range(m + 1):
        q = -0.7 + (math.pi / 2 + 0.7) * j / m
        r, z = max(0.015, math.cos(q)) ** (2 / sq), (math.sin(q) + math.sin(0.7)) / (1 + math.sin(0.7)) * h
        rows.append([(w / 2 * r * math.cos(t) * (1 + wob * a(t / TAU + j * 0.02)), d / 2 * r * math.sin(t) * (1 + wob * a(t / TAU + 0.21 + j * 0.02)), max(0.0, z * (1 + wob * 0.9 * b(t / TAU)))) for t in np.linspace(0, TAU, n, endpoint=False)])
    return loft(name, rows, mat, sharp=180)


def slice_(name, w, d, t, face, skin, seed=1, bend=0.0, wob=0.1, n=28):
    """切下來的一片：兩面是肉，邊是皮。bend 中間拱起來多少"""
    a, V, F, MI = lobes(seed), [], [], []
    ring = [(w / 2 * math.cos(q) * (1 + wob * a(q / TAU)), d / 2 * math.sin(q) * (1 + wob * a(q / TAU + 0.3))) for q in np.linspace(0, TAU, n, endpoint=False)]
    up = lambda x: bend * (1 - min(1, (2 * x / w) ** 2))
    ks = (1.0, 0.7, 0.36)
    for top in (0, 1):
        for i, k in enumerate(ks):
            V += [(x * k * (0.985 if top and not i else 1), y * k * (0.985 if top and not i else 1), up(x * k) + top * t) for x, y in ring]
        V.append((0, 0, up(0) + top * t))
        b = top * (len(ks) * n + 1)
        for i in range(len(ks) - 1):
            for j in range(n):
                f = (b + i * n + j, b + i * n + (j + 1) % n, b + (i + 1) * n + (j + 1) % n, b + (i + 1) * n + j)
                F.append(f if top else f[::-1])
                MI.append(0)
        c = b + len(ks) * n
        for j in range(n):
            f = (b + (len(ks) - 1) * n + j, b + (len(ks) - 1) * n + (j + 1) % n, c)
            F.append(f if top else f[::-1])
            MI.append(0)
    b = len(ks) * n + 1
    F += [(j, (j + 1) % n, b + (j + 1) % n, b + j) for j in range(n)]
    MI += [1] * n
    o = new(name, V, F)
    for m in (face, skin):
        o.data.materials.append(m)
    o.data.polygons.foreach_set("material_index", MI)
    o.data.polygons.foreach_set("use_smooth", [True] * len(F))
    o.data.set_sharp_from_angle(angle=math.radians(50))
    o.data.update()
    return o

def BELLY():
    """三層肉：照剖面的高度一層瘦、一層肥，最上面是皮。每一層厚薄不一樣，邊界毛毛的——畫成平平的橫條會像三明治"""
    if "三層肉" in kit.MATS:
        return kit.MATS["三層肉"]

    def f(N, v, c):
        q = N.add("ShaderNodeSeparateXYZ")
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], q.inputs[0])
        h = N.math("ADD", q.outputs[1], N.math("MULTIPLY", N.math("SUBTRACT", N.noise(v, 21, 3, 0.55, 0.3), 0.5), 0.5))
        h = N.math("ADD", h, N.math("MULTIPLY", N.math("SUBTRACT", N.noise(v, 120, 4, 0.65), 0.5), 0.16))
        e = lambda a, b, s=0.035: N.math("MULTIPLY", N.ramp(h, a - s, a + s), N.ramp(h, b - s, b + s, 1.0, 0.0))
        fat = N.math("MAXIMUM", N.math("MAXIMUM", N.math("MULTIPLY", e(0.2, 0.24), 0.7), e(0.4, 0.55)), e(0.74, 0.96))
        m = N.add("ShaderNodeMapping")                             # 瘦的那幾層：一絲一絲的紋，深淺不一
        m.inputs["Scale"].default_value = (30, 30, 210)
        N.link(v, m.inputs["Vector"])
        c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(m.outputs[0], 1.0, 4, 0.65, 0.4), 0.4, 0.66), 0.6), c, lin("#6f5748"))
        c = N.mix(N.math("MULTIPLY", fat, N.ramp(N.noise(v, 60, 4, 0.7), 0.24, 0.5, 0.6, 1.0)), c, lin("#d3c8b2"))
        return N.mix(N.ramp(q.outputs[1], 0.945, 0.985), c, lin("#b3a08c"))
    return waxy(surface("三層肉", "#946f5d", rough=(0.26, 0.46), coat=0.18, dirt=0.2, grain=0.25, bump=0.0004, extra=f))


def belly(w, d, h, seed=1, name="三層肉"):
    """一塊帶皮的三層肉：歪歪的厚片，側面一層一層，上面的皮鼓鼓的。沒有兩塊一樣大"""
    a, b, c = lobes(seed, (1, 2, 3, 4)), lobes(seed + 40, (1, 2, 3)), lobes(seed + 80, (2, 3, 5))
    n, V, T, F = 52, [], [], []
    plan = []
    for i in range(n):
        q = TAU * i / n
        r = (abs(math.cos(q) * 2 / w) ** 3.2 + abs(math.sin(q) * 2 / d) ** 3.2) ** (-1 / 3.2) * (1 + 0.07 * a(i / n))
        plan.append((r * math.cos(q), r * math.sin(q)))
    prof = ((0.86, 0.0, 0.0), (0.95, 0.03, 0.03), (0.995, 0.16, 0.16), (0.985, 0.32, 0.32), (1.0, 0.48, 0.48), (0.985, 0.64, 0.64), (0.985, 0.78, 0.78), (0.955, 0.9, 0.9), (0.9, 0.975, 0.96), (0.8, 1.02, 1.0), (0.58, 1.05, 1.0), (0.3, 1.065, 1.0))
    for k, z, v in prof:
        for i, (x, y) in enumerate(plan):
            e = k * (1 + 0.035 * c(i / n + z * 0.11))
            V.append((x * e, y * e, z * h * (1 + 0.09 * b(i / n) * min(1, k * 1.2))))
            T.append((i / n, v))
    for j in range(len(prof) - 1):
        F += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    return [new(name, V, F + [tuple(range(n - 1, -1, -1)), tuple(range(len(V) - n, len(V)))], BELLY(), True, uv=np.array(T), sharp=180)]


def rasher(w, h, t, seed=1, name="切好的肉"):
    """切下來的一片三層肉，站著朝 -y：寬的那面看得到一層一層"""
    a, b, c = lobes(seed + 3, (1, 2, 3)), lobes(seed + 23, (1, 2, 3, 4)), Wave(seed)

    def f(u, v):
        e = 1 - 0.1 * abs(2 * v - 1) ** 5
        return (u - 0.5) * w * e * (1 + 0.06 * a(v * 0.45)) + 0.05 * w * a(v * 0.45 + 0.5), 0.0021 * c(u * 0.5 + v * 0.3), v * h * (1 + 0.06 * b(u * 0.45)) - h * 0.07 * abs(2 * u - 1) ** 4 * (2 * v - 1)
    return things.real(sheet(name, f, 16, 12, BELLY(), t, uv=lambda u, v: (v, u)))


def tongue(L, seed=1):
    """一條豬舌：舌尖薄、舌根厚，往旁邊彎一點"""
    a, rows, n = lobes(seed, (1, 2, 3)), [], 22
    for x, hw, hz in ((0.0, 0.004, 0.003), (0.02, 0.011, 0.008), (0.1, 0.018, 0.0135), (0.3, 0.0225, 0.0185), (0.55, 0.026, 0.024), (0.8, 0.0295, 0.0285), (0.93, 0.027, 0.0265), (0.985, 0.018, 0.018), (1.0, 0.006, 0.006)):
        y0 = 0.011 * math.sin(2.6 * x)
        rows.append([((x - 0.5) * L, y0 + hw * math.cos(q) * (1 + 0.06 * a(q / TAU + x * 0.2)), max(0.0, hz * 0.8 + hz * math.sin(q) * (1 + 0.05 * a(q / TAU + 0.4)))) for q in np.linspace(0, TAU, n, endpoint=False)])
    return loft("豬舌", rows, TONGUE(), sharp=180)


def bits(name, P, mat, seed=1):
    """很多小碎塊一次做成一個東西（肉燥、蔥花、薑末）。P 是 [(x, y, z, 長, 寬, 厚)]"""
    g, V, F = np.random.default_rng(seed), [], []
    for x, y, z, a, b, c in P:
        q, tx, ty = g.uniform(0, TAU), g.normal(0, 0.35), g.normal(0, 0.35)
        k = len(V)
        for i in range(8):
            u, v, w = ((i & 1) - 0.5) * a, ((i >> 1 & 1) - 0.5) * b, ((i >> 2 & 1) - 0.5) * c
            u, v, w = u * g.uniform(0.75, 1.2), v * g.uniform(0.75, 1.2), w * g.uniform(0.75, 1.2)
            w2 = w + u * tx + v * ty
            V.append((x + u * math.cos(q) - v * math.sin(q), y + u * math.sin(q) + v * math.cos(q), z + w2))
        F += [tuple(k + i for i in f) for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))]
    return new(name, V, [tuple(f) for f in F], mat, True, sharp=30)


def rings(P, seed=1):
    """蔥花：一小圈一小圈的，有的躺著有的站著。P 是 [(x, y, z, 半徑)]"""
    g, V, F, n = np.random.default_rng(seed), [], [], 9
    for x, y, z, r in P:
        a, b = g.uniform(0, TAU), g.choice((0.0, 0.25, 1.2), p=(0.5, 0.3, 0.2)) + g.normal(0, 0.12)
        k, h = len(V), g.uniform(0.0014, 0.0028)
        for rr, zz in ((r, 0), (r, h), (r * 0.66, h), (r * 0.66, 0)):
            for i in range(n):
                q = TAU * i / n
                u, v, w = rr * math.cos(q), rr * math.sin(q) * 0.86, zz
                v, w = v * math.cos(b) - w * math.sin(b), v * math.sin(b) + w * math.cos(b)
                V.append((x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a), z + w + r * abs(math.sin(b)) * 0.5))
        F += [(k + j * n + i, k + j * n + (i + 1) % n, k + (j + 1) % 4 * n + (i + 1) % n, k + (j + 1) % 4 * n + i) for j in range(4) for i in range(n)]
    return new("蔥花", V, F, SCALLION(), True, sharp=40)


def shreds(name, x, y, z, R, h, n, mat, L=0.03, r=0.0007, seed=1):
    """一小撮細絲：薑絲、小黃瓜絲。堆起來中間高"""
    g, P = random.Random(seed), []
    for i in range(n):
        a, k, q = g.uniform(0, TAU), R * math.sqrt(g.random()), g.uniform(0, TAU)
        cx, cy, l = x + k * math.cos(a), y + k * math.sin(a), L * g.uniform(0.6, 1.1)
        t = z + r + h * max(0, 1 - (k / R) ** 2) * g.uniform(0.35, 1.0)
        c, dz = g.uniform(-0.18, 0.18) * l, g.uniform(-0.25, 0.25) * l
        P.append([(cx - math.cos(q) * l / 2, cy - math.sin(q) * l / 2, max(z + r, t - dz * 0.5 - 0.0015)), (cx - math.sin(q) * c, cy + math.cos(q) * c, t), (cx + math.cos(q) * l / 2, cy + math.sin(q) * l / 2, max(z + r, t + dz * 0.5 - 0.0015))])
    return strands(name, P, r, mat, res=1, order=3, curve=2)


def pool(name, x, y, z, r, mat, seed=1, h=0.0016, long=1.3, turn=0):
    """一灘濃濃的醬：邊是圓滑的、鼓起來一點點"""
    w, n, c, s = lobes(seed), 60, math.cos(math.radians(turn)), math.sin(math.radians(turn))
    rows = []
    for k, u in ((1.0, 0.0), (0.985, 0.42), (0.94, 0.75), (0.84, 0.95), (0.5, 1.0), (0.03, 1.0)):
        row = []
        for q in np.linspace(0, TAU, n, endpoint=False):
            e = r * k * (1 + 0.3 * w(q / TAU))
            a, b = e * math.cos(q) * long, e * math.sin(q)
            row.append((x + a * c - b * s, y + a * s + b * c, z + h * u))
        rows.append(row)
    return loft(name, rows, mat, cap=(False, True), sharp=180)


def smear(spots, drags=(), seed=1, film=0.0, R=0.084, n=330):
    """盤子上剩的醬油膏：薄的地方淡褐色、看得到盤子，厚的地方才是黑的，邊緣慢慢淡掉，筷子拖過有痕跡，貼著盤底的弧度。
    整塊同一個顏色、邊切得很利、又平平一片浮在盤子上的話，看起來像剪下來的黑皮。
    spots (x, y, 半徑, 多厚, 拉長幾倍, 轉幾度)；drags (從 x, y, 到 x, y, 寬, 多厚)；film 旁邊一層淡淡的油。厚薄存在貼圖座標裡，合併成一塊也不會掉"""
    def cloud(k, i):
        g, q = np.random.default_rng(seed * 100 + i).random((k + 1, k + 1)), np.linspace(0, k, n + 1)
        j = np.minimum(q.astype(int), k - 1)
        f = q - j
        f = f * f * (3 - 2 * f)
        a = g[j] * (1 - f)[:, None] + g[j + 1] * f[:, None]
        return a[:, j] * (1 - f) + a[:, j + 1] * f
    soft = lambda q, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((hi - q) / (hi - lo), 0, 1))      # lo 以內是 1，hi 以外是 0
    u = np.linspace(-R, R, n + 1)
    X, Y = np.meshgrid(u, u)
    wob = 0.8 * (cloud(9, 1) - 0.5) + 0.22 * (cloud(21, 2) - 0.5) + 0.05 * (cloud(60, 3) - 0.5)
    BX, BY = X + 0.022 * (cloud(4, 6) - 0.5), Y + 0.022 * (cloud(4, 7) - 0.5)                          # 拖痕是彎的
    body, T = 0.5 + 0.5 * cloud(9, 4), np.zeros_like(X)
    for x, y, r, k, long, turn in spots:
        c, d = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        q = np.hypot(((X - x) * c + (Y - y) * d) / long, (Y - y) * c - (X - x) * d) / r + wob * min(1.0, r / 0.008)
        T = np.maximum(T, k * soft(q, 0.62, 1.0) * (body if r > 0.006 else 1) + 0.3 * k * np.exp(-((q - 0.86) / 0.09) ** 2))
        T = np.maximum(T, film * soft(q, 1.0, 2.6) * (0.3 + 0.9 * cloud(17, 5)))
    for i, (x, y, a, b, w, k) in enumerate(drags):
        l = math.hypot(a - x, b - y)
        c, d = (a - x) / l, (b - y) / l
        t, v = np.clip(((BX - x) * c + (BY - y) * d) / l, 0, 1), (BY - y) * c - (BX - x) * d
        e = np.hypot(BX - x - t * l * c, BY - y - t * l * d) / (w * (1 - 0.35 * t)) + 0.5 * wob
        lines = np.interp(v / w, np.linspace(-1.2, 1.2, 15), np.random.default_rng(seed * 10 + i).uniform(0.1, 1.0, 15))
        T = np.maximum(T, k * soft(e, 0.45, 1.0) * (1 - t) ** 0.7 * lines)
    T = np.clip(T, 0, 1)
    Z = np.interp(np.hypot(X, Y), (0, 0.062, 0.085, 0.1035), (0.0078, 0.0085, 0.0135, 0.0226)) + 0.00015 + 0.0007 * T
    use = T > 0.012
    idx = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
    j, i = np.nonzero(use[:-1, :-1] | use[1:, :-1] | use[:-1, 1:] | use[1:, 1:])
    F = np.stack([idx[j, i], idx[j, i + 1], idx[j + 1, i + 1], idx[j + 1, i]], 1)
    keep, F = np.unique(F, return_inverse=True)

    def thick(N):
        q = N.add("ShaderNodeSeparateXYZ")
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], q.inputs[0])
        return q.outputs[0]
    m = surface("剩下的醬", "#1b0c05", rough=(0.07, 0.16), coat=0.25, extra=lambda N, v, c: N.mix(N.ramp(thick(N), 0.1, 0.62), lin("#80501f"), c), alpha=lambda N, v: N.ramp(thick(N), 0.015, 0.5, 0.0, 0.97))
    P = np.stack([X, Y, Z], -1).reshape(-1, 3)[keep]
    return new("剩下的醬", P, F.reshape(-1, 4), m, True, np.stack([T.reshape(-1)[keep], 0 * T.reshape(-1)[keep]], 1), sharp=180)


def inside(d):
    """離碗中心 d 的地方，碗裡面的底有多高"""
    return float(np.interp(d, [r for r, _ in reversed(IN)], [z for _, z in reversed(IN)]))


def noodles(seed=1, R=0.068, z0=0.026, h=0.036, n=150, r=0.00155, mat=None, bed=True, low=lambda d: 0.0):
    """一團麵：一圈一圈繞著、疊著，中間高。底下墊一塊同色的，不會看穿到碗底。low 是容器裡面那個底的高度，麵不能比它低，不然會從碗外面冒出來"""
    g, P = random.Random(seed), []
    m = mat or surface("乾麵", "#c9ae78", rough=(0.2, 0.38), coat=0.35, dirt=0.3, extra=lambda N, v, c: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 34, 4, 0.65), 0.44, 0.66), 0.72), c, lin("#8a5d2c")))
    dome = lambda d: max(0.0, 1 - (d / R) ** 2.3)
    for i in range(n):
        a, c = g.uniform(0, TAU), R * 0.62 * math.sqrt(g.random())
        cx, cy, q, rr, way, lay = c * math.cos(a), c * math.sin(a), g.uniform(0, TAU), g.uniform(0.012, 0.045), g.choice((-1, 1)), g.random() ** 0.7
        grow, path = g.uniform(-0.0006, 0.0009), []
        for j in range(g.randint(12, 24)):
            q += way * min(0.62, 0.0085 / max(rr, 0.008))
            rr = max(0.008, rr + grow)
            x, y = cx + rr * math.cos(q), cy + rr * math.sin(q)
            d = math.hypot(x, y)
            if d > R:
                x, y, d = x * R / d, y * R / d, R
            path.append((x, y, max(low(d) + r * 1.5, z0 + r + h * dome(d) * (0.4 + 0.6 * lay) + 0.0016 * math.sin(j * 0.8 + i * 1.7))))
        P.append(path)
    out = [strands("麵", P, r, m, res=1, order=3, curve=2)]
    if bed:
        out.append(lathe("麵底", [(R * k, max(low(R * k) + 0.0008, z0 + h * 0.62 * dome(R * k))) for k in (1.0, 0.92, 0.85, 0.75, 0.65, 0.4, 0.2)] + [(0, z0 + h * 0.62)], (0, 0, 0), surface("麵底", "#7d5b30", rough=(0.3, 0.5), dirt=0.4), 40))
    return out, (lambda x, y: max(low(math.hypot(x, y)) + r * 2, z0 + h * dome(math.hypot(x, y))))


def drynoodle(seed=1):
    """一碗乾麵：麵上一點肉燥和蔥花，旁邊幾葉小白菜，筷子架在碗上"""
    def f():
        g = random.Random(seed * 31)
        out = bowl()
        ns, top = noodles(seed, low=inside)
        out += ns
        cx, cy = 0.012 * (1 if seed % 2 else -1), 0.006
        P = [(cx + k * math.cos(a), cy + k * math.sin(a), top(cx + k * math.cos(a), cy + k * math.sin(a)) + g.uniform(-0.0005, 0.003), g.uniform(0.003, 0.0065), g.uniform(0.0025, 0.005), g.uniform(0.002, 0.004)) for a, k in ((g.uniform(0, TAU), 0.03 * math.sqrt(g.random())) for _ in range(120))]
        out.append(bits("肉燥", P, flesh("肉燥", "#5b3219", "#7d4d28", 0.5, (60, 60, 60), (0.16, 0.34), 0.45), seed))
        out.append(rings([(x, y, top(x, y) + 0.0022, g.uniform(0.0022, 0.0036)) for x, y in ((g.gauss(-cx * 0.4, 0.02), g.gauss(0.012, 0.018)) for _ in range(46)) if math.hypot(x, y) < 0.062], seed))
        # 小白菜：兩三葉軟軟的貼在碗邊
        leaf, stem = surface("燙青菜", "#3f5f28", rough=(0.18, 0.36), coat=0.35, dirt=0.3, extra=lambda N, v, c: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 60, 4), 0.45, 0.65), 0.5), c, lin("#6b8a45"))), surface("菜梗", "#a9b88c", rough=(0.2, 0.4), coat=0.3)
        for i in range(3):
            a = math.pi * (0.9 + 0.22 * i) + 0.2 * seed
            w = things.Wave(seed * 9 + i)

            def lf(u, v, a=a, w=w):
                L, s = 0.05 * v, (u - 0.5) * 0.034 * math.sin(math.pi * min(1, 0.25 + v * 0.75)) ** 0.7
                rr = 0.066 - L * 0.75
                x, y = rr * math.cos(a) - s * math.sin(a), rr * math.sin(a) + s * math.cos(a)
                return x, y, top(x, y) + 0.004 + 0.0035 * w(u * 1.3 + v * 0.8) * (0.4 + v)
            out.append(things.real(sheet("小白菜", lf, 12, 14, leaf, 0.0005)))
            out.append(rod("菜梗", (0.071 * math.cos(a), 0.071 * math.sin(a), 0.05), (0.05 * math.cos(a), 0.05 * math.sin(a), top(0.05 * math.cos(a), 0.05 * math.sin(a)) + 0.004), 0.0038, stem, 10, r2=0.0022))
        out += sticks([((0.05, -0.128, 0.0716), (0.042, 0.098, 0.0693)), ((0.0605, -0.12, 0.0716), (0.049, 0.106, 0.069))])       # 架在碗的一邊
        return [group("一碗乾麵", solid(out))]
    return f


def kelp(L=0.013, r0=0.0035, dr=0.00075, turns=12, seed=1):
    """海帶捲：一片海帶捲兩三圈，壓得有點扁，邊邊不齊"""
    w, a1, k = things.Wave(seed), turns * 0.7 * 1.2, 0.82 + 0.03 * (seed % 5)
    f = lambda u, v: ((r0 + dr * u * turns) * math.cos(u * a1) * 1.12, (r0 + dr * u * turns) * math.sin(u * a1) * k, (v - 0.5) * L * (1 + 0.12 * w(u * 1.7)) + 0.03 * L * w(u + 0.4))
    return things.real(sheet("海帶捲", f, 44, 5, KELP(), 0.0016))


def fan(n, at, step, face, skin, w, d, t, tilt=24, turn=0, seed=1, name="肉片"):
    """切好的一排：一片壓著一片，像推倒的骨牌"""
    g, out, a = random.Random(seed), [], math.radians(turn)
    lift = math.sin(math.radians(tilt)) * w / 2
    for i in range(n):
        o = slice_(name, w * g.uniform(0.92, 1.06), d * g.uniform(0.92, 1.06), t * g.uniform(0.85, 1.2), face, skin, seed * 13 + i, 0.0012)
        u = (i - (n - 1) / 2) * step
        out.append(put(o, (at[0] + u * math.cos(a), at[1] + u * math.sin(a), at[2] + lift + 0.0004), turn + g.uniform(-5, 5), (g.uniform(-3, 3), tilt + g.uniform(-4, 4))))
    return out


def bellyrow(n, at, step, w, h, t, lean=62, turn=0, seed=1):
    """切好的三層肉排成一列，一片靠著一片往後躺"""
    g, out, a = random.Random(seed), [], math.radians(turn)
    for i in range(n):
        u, th = (i - (n - 1) / 2) * step, t * g.uniform(0.85, 1.3)
        q = lean + g.uniform(-5, 4)
        out += kit.move([rasher(w * g.uniform(0.9, 1.06), h * g.uniform(0.9, 1.06), th, seed * 13 + i)], (at[0] - u * math.sin(a) + g.uniform(-0.002, 0.002), at[1] + u * math.cos(a), at[2] + th / 2 * math.sin(math.radians(q)) + 0.0004), turn + g.uniform(-6, 6), (-q, 0))
    return out


def platter(seed=1):
    """一盤黑白切。1 切好剛端上來、2 吃剩的、3 滷味"""
    def f():
        out, g = dish(), random.Random(seed * 7)
        z = 0.009
        if seed == 1:
            out += bellyrow(6, (-0.022, 0.006, z), 0.0125, 0.046, 0.041, 0.0036, 71, 74, 1) + fan(7, (0.014, -0.036, z), 0.0105, LIVER(), LIVER(), 0.046, 0.03, 0.0036, 24, -10, 2, "豬肝")
            out += [shreds("薑絲", 0.056, 0.012, z, 0.018, 0.013, 90, GINGER(), 0.026, 0.0006, 3),
                    smear([(-0.052, -0.03, 0.0046, 0.9, 2.1, 62), (-0.044, -0.048, 0.0034, 0.95, 1.2, 40), (-0.037, -0.055, 0.0021, 0.9, 1.1, 0), (0.022, 0.03, 0.0028, 0.95, 1.2, 80), (-0.058, -0.012, 0.0019, 0.9, 1.0, 0)], (), 1, 0.12)]
            leaf = surface("九層塔", "#2f4a22", rough=(0.28, 0.45), coat=0.2)
            for i, (x, y, a) in enumerate(((0.05, -0.012, 40), (0.062, -0.022, 100), (0.045, -0.03, 200))):
                w = things.Wave(20 + i)
                o = things.real(sheet("九層塔", lambda u, v, w=w: ((u - 0.5) * 0.017 * math.sin(math.pi * v) ** 0.75, (v - 0.5) * 0.03, 0.002 + 0.003 * w(u + v) + 0.006 * abs(u - 0.5)), 8, 10, leaf, 0.0003))
                out.append(put(o, (x, y, z + 0.003 + 0.003 * i), a))
        elif seed == 2:
            for i, (x, y, t) in enumerate(((0.03, 0.03, 30), (0.02, -0.008, 118))):          # 剩兩片，平躺著
                out += kit.move([rasher(0.05, 0.036, 0.0036, 5 + i, "吃剩的肉")], (x, y, z + 0.0032), t, (-90, 0))
            out += [shreds("薑絲", -0.03, 0.03, z, 0.026, 0.002, 22, GINGER(), 0.024, 0.0006, 5),
                    smear([(-0.032, -0.028, 0.0175, 0.8, 1.5, 30), (0.046, -0.002, 0.0065, 0.75, 1.7, 70), (0.004, 0.055, 0.0026, 0.9, 1.1, 0), (-0.056, 0.016, 0.002, 0.9, 1.0, 0), (0.06, 0.026, 0.0016, 0.85, 1.2, 20), (0.004, -0.056, 0.0032, 0.9, 1.3, 50)],
                          [(-0.024, -0.036, 0.036, -0.052, 0.0125, 0.34), (-0.042, -0.02, -0.06, 0.018, 0.009, 0.3), (-0.02, -0.018, 0.012, 0.03, 0.0095, 0.26)], 2, 0.16)]
        else:
            for i in range(8):                                     # 豆干切片
                o = box("豆干片", (0, 0, 0), (0.0052, 0.038, 0.036), TOFU(), r=0.0008)
                out.append(put(o, (-0.052 + i * 0.0085, 0.02 + g.uniform(-0.002, 0.002), z + 0.0165), g.uniform(-4, 4), (0, 28 + g.uniform(-4, 4))))
            for i in range(7):                                     # 海帶捲
                out.append(put(kelp(0.013, seed=i), (-0.044 + 0.022 * (i % 5) + (0.011 if i > 4 else 0), -0.026 - 0.018 * (i // 5), z + 0.0082 + 0.0015 * (i // 5)), g.uniform(0, 360), (g.uniform(-8, 8), g.uniform(-8, 8))))
            for i in range(2):                                     # 切開的滷蛋：蛋白吃了色，中間一塊蛋黃
                x, y = 0.052, 0.03 - 0.037 * i
                out += [put(slice_("滷蛋", 0.044, 0.036, 0.019, surface("蛋白", "#b59a72", rough=(0.25, 0.42), coat=0.25, dirt=0.35), EGG(), 3 + i, 0, 0.03), (x, y, z), 30 * i), put(slice_("蛋黃", 0.023, 0.021, 0.0012, surface("蛋黃", "#b58a3c", rough=(0.55, 0.75), grain=0.6, bump=0.0006), surface("蛋黃", "#b58a3c"), 7 + i, 0, 0.06), (x + 0.002, y, z + 0.0188), 30 * i)]
            out += [pool("醬油膏", 0.0, 0.046, z, 0.013, SOY(), 12, 0.001, 2.6, 0), rings([(g.uniform(-0.05, 0.04), g.uniform(-0.04, 0.035), z + 0.024 + g.uniform(-0.003, 0.002), g.uniform(0.0022, 0.0034)) for _ in range(14)], 4)]
        return fuse("一盤黑白切", out)
    return f


def fine(ring, step):
    """一圈點，直的邊多切幾刀。圓角長方形的直邊只有頭尾兩點，照它做彎的洞會變成有角的"""
    out = []
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        m = max(1, math.ceil(math.dist(a, b) / step - 1e-6))
        out += [tuple(e + (f - e) * t / m for e, f in zip(a, b)) for t in range(m)]
    return out


def sep(N):
    s = N.add("ShaderNodeSeparateXYZ")
    N.link(N.add("ShaderNodeTexCoord").outputs["Object"], s.inputs[0])
    return s.outputs


def broth(N, v, c):
    """清湯：靠碗邊淺，透出碗的白；中間深一點。整碗一個顏色會像芥末醬"""
    q = sep(N)
    d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", q[0], q[0]), N.math("MULTIPLY", q[1], q[1])))
    c = N.mix(N.ramp(N.math("ADD", d, N.math("MULTIPLY", N.math("SUBTRACT", N.noise(v, 40, 3), 0.5), 0.012)), 0.018, 0.064), c, lin("#c0ae84"))
    return N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 70, 4, 0.7, 0.6), 0.5, 0.72), 0.3), c, lin("#d0c19a"))


def soup(seed=1):
    """一碗湯：清湯上面浮著油珠和芹菜末，三顆貢丸，一支湯匙靠在碗邊"""
    def f():
        s, g = 0.83, random.Random(seed * 17)
        out = bowl(s, "#7d3a30", 1.09)
        z = 0.0465
        out.append(lathe("湯", [(rim(tuple((r, h * 1.09) for r, h in reversed(IN)), z / s) * s + 0.0004, z), (0.03, z + 0.0001), (0, z + 0.0001)], (0, 0, 0), surface("清湯", "#8a7647", rough=(0.02, 0.05), coat=0.4, dirt=0.12, extra=broth, alpha=lambda N, v: N.math("ADD", 0.4, N.math("MULTIPLY", N.noise(v, 34, 3, 0.6, 0.6), 0.34))), 48))
        ball = flesh("貢丸", "#a98f78", "#bba68f", 0.4, (50, 50, 50), (0.24, 0.42), 0.3)
        for x, y, r in ((-0.02, 0.012, 0.0165), (0.012, 0.024, 0.0155), (-0.006, -0.02, 0.016)):
            out.append(put(blob("貢丸", 2 * r, 2 * r, 2 * r, ball, int(r * 1e5), 0.02, 24, 12, 2.0), (x, y, z - r * 1.35)))
        out.append(bits("芹菜末", [(k * math.cos(a), k * math.sin(a), z + 0.0004, 0.0028, 0.0024, 0.0016) for a, k in ((g.uniform(0, TAU), 0.05 * math.sqrt(g.random())) for _ in range(40))], surface("芹菜末", "#6d8a45", rough=(0.3, 0.5)), seed))
        oil = things.drops("油珠", 0.93)
        for _ in range(26):
            a, k, r = g.uniform(0, TAU), 0.05 * math.sqrt(g.random()), g.uniform(0.0009, 0.0032)
            out.append(lathe("油珠", [(r, 0), (r * 0.9, 0.00028), (r * 0.5, 0.0004), (0, 0.00042)], (k * math.cos(a), k * math.sin(a), z + 0.0002), oil, 14))
        st = tin("鐵湯匙", 0.1, "#a9a9a6", (0.14, 0.3))
        rows = [(0.0, 0.004, 0.0), (0.008, 0.017, -0.001), (0.024, 0.0215, -0.0075), (0.04, 0.017, -0.005), (0.052, 0.006, 0.004), (0.075, 0.0042, 0.0172), (0.0935, 0.0046, 0.0266), (0.12, 0.0052, 0.039), (0.15, 0.0062, 0.053), (0.156, 0.003, 0.0555)]      # 湯匙頭泡在湯裡，柄靠在碗口
        V = [(x, e * w, h + (0.004 * abs(e) if x < 0.05 else 0)) for x, w, h in rows for e in (-1, -0.5, 0, 0.5, 1)]
        o = new("湯匙", V, [(5 * i + j, 5 * i + j + 1, 5 * i + j + 6, 5 * i + j + 5) for i in range(len(rows) - 1) for j in range(4)], st, True, sharp=70)
        o.modifiers.new("t", "SOLIDIFY").thickness = 0.0011
        s2 = o.modifiers.new("圓", "SUBSURF")
        s2.levels = s2.render_levels = 2
        out.append(put(things.real(o), (0.0, -0.028, z - 0.0125), 62))
        return [group("一碗湯", solid(out))]
    return f


@part("一碗乾麵")
def noodlebowl(p, at, turn, k):
    s = p.get("seed", 1)
    return stamp(("一碗乾麵", s), drynoodle(s), at, turn)


@part("一盤黑白切")
def sidedish(p, at, turn, k):
    s = p.get("seed", 1)
    return stamp(("黑白切", s), platter(s), at, turn)


@part("一碗湯")
def soupbowl(p, at, turn, k):
    s = p.get("seed", 1)
    return stamp(("一碗湯", s), soup(s), at, turn)


@part("吃完的碗")
def emptybowl(p, at, turn, k):
    """吃完的：碗底一圈醬、幾根麵、兩片蔥，筷子隨手擱著，旁邊一團擦過嘴的衛生紙"""
    def f():
        g, out = random.Random(5), bowl()
        out.append(lathe("碗底的醬", [(0.05, 0.0208), (0.044, 0.0172), (0.03, 0.0135), (0, 0.0128)], (0, 0, 0), surface("碗底的醬", "#4a2a12", rough=(0.06, 0.18), coat=0.4, alpha=lambda N, v: N.ramp(N.noise(v, 30, 4, 0.6), 0.36, 0.52, 0.12, 0.95)), 48))
        P = []
        for i in range(7):
            a, q = g.uniform(0, TAU), g.uniform(0, TAU)
            c, L = 0.024 * math.sqrt(g.random()), g.uniform(0.02, 0.05)
            P.append([(c * math.cos(a) + (t - 0.5) * L * math.cos(q) + 0.006 * math.sin(t * 7 + i) * math.sin(q), c * math.sin(a) + (t - 0.5) * L * math.sin(q) - 0.006 * math.sin(t * 7 + i) * math.cos(q), 0.0155 + 0.012 * max(0, (math.hypot(c * math.cos(a) + (t - 0.5) * L * math.cos(q), c * math.sin(a) + (t - 0.5) * L * math.sin(q)) - 0.02) / 0.03)) for t in np.linspace(0, 1, 7)])
        out.append(strands("剩的麵", P, 0.0015, surface("剩的麵", "#a98a55", rough=(0.25, 0.4), coat=0.3), res=1, order=3, curve=2))
        out.append(rings([(g.gauss(0, 0.018), g.gauss(0, 0.018), 0.0162, 0.003) for _ in range(9)], 8))
        out += sticks([((0.036, -0.128, 0.0745), (0.022, 0.098, 0.0712)), ((0.05, -0.12, 0.0745), (0.034, 0.108, 0.0705))])
        out += kit.move([wad(0.033, 77, M("衛生紙"), 0.19)], (0.15, -0.05, 0.0), 40)
        return [group("吃完的碗", solid(out))]
    return stamp("吃完的碗", f, at, turn)


# ---------- 麵攤車 ----------
@part("麵攤車")
def cart(p, at, turn, k):
    """白鐵攤車：前面三片板子，老闆那面是爐口、抽屜、三扇門和一片鎖死的板子；四根方管撐著上面的架子，右邊是玻璃櫃"""
    def f():
        s, fr, dk, bk = tin(), tin("攤車方管", 0.3, "#a9a8a2"), surface("攤車裡面", "#2a2621", rough=(0.5, 0.75), dirt=0.5), M("黑塑膠")
        out = []
        for i in range(3):                                         # 客人那面：板子之間的縫、一排鉚釘
            x = -0.5733 + 0.5733 * i
            out.append(box("攤車車身", (x, -0.345, 0.462), (0.5703, 0.01, 0.7), s, r=0.002))
            out += [lathe("鉚釘", [(0.0042, 0), (0.0036, 0.0014), (0, 0.0019)], (x + u * 0.27, -0.35, z), s, 12, tilt=(90, 0)) for u in (-1, 1) for z in np.linspace(0.15, 0.78, 6)]
        out += [box("攤車側板", (u * 0.855, 0.0, 0.462), (0.01, 0.68, 0.7), s, r=0.002) for u in (-1, 1)]
        out += [box("攤車底", (0, 0, 0.118), (1.7, 0.68, 0.01), dk, r=0), box("攤車裡的背板", (0, -0.12, 0.47), (1.69, 0.01, 0.68), dk, r=0)]
        # 老闆那面：上面一條爐口開著，下面是門和抽屜
        y = 0.345
        out += [box("攤車框", (u, y - 0.012, 0.4614), (0.026, 0.026, 0.6972), fr, r=0.002) for u in (-0.841, 0.16, 0.841)] + [box("攤車框", (0, y - 0.013, z), (1.655, 0.022, 0.024), fr, r=0.002) for z in (0.124, 0.8)] + [box("攤車框", (-0.34, y - 0.0135, 0.555), (0.972, 0.021, 0.02), fr, r=0.002), box("攤車框", (0.5, y - 0.0135, 0.605), (0.654, 0.021, 0.02), fr, r=0.002)]
        for x0, x1, z0, z1, side in ((-0.826, -0.342, 0.138, 0.543, 1), (-0.338, 0.145, 0.138, 0.543, -1), (0.175, 0.498, 0.138, 0.593, 1), (0.502, 0.826, 0.138, 0.593, -1)):
            x, w = (x0 + x1) / 2, x1 - x0
            out.append(box("攤車門", (x, y + 0.002, (z0 + z1) / 2), (w, 0.016, z1 - z0), s, r=0.003))
            if x0 > -0.8:
                out.append(slab("攤車門把", ((x1 - 0.04) if side > 0 else (x0 + 0.04), y + 0.0145, z1 - 0.09), (0.02, 0.011, 0.09), bk, 0.008, 0.003, face="y"))
            else:                                                  # 後面就是湯鍋爐，門打不開：這一片做成鎖死的板子，四角四顆螺絲、沒有把手
                out += [lathe("攤車板子的螺絲", [(0, 0), (0.0062, 0), (0.0058, 0.0016), (0.003, 0.0026), (0, 0.0028)], (u, y + 0.01, z), M("舊鍍鉻"), 16, tilt=(-90, 0)) for u in (x0 + 0.018, x1 - 0.018) for z in (z0 + 0.018, z1 - 0.018)]
            if x1 < 0.16:                                          # 爐子那兩扇門要透氣，沖了幾條縫
                out += [box("透氣縫", (x, y + 0.0105, z0 + 0.07 + 0.026 * i), (w * 0.6, 0.004, 0.007), dk, r=0.001) for i in range(5)]
        out += [box("攤車抽屜", (0.5, y + 0.002, 0.7025), (0.65, 0.016, 0.165), s, r=0.003), slab("抽屜把手", (0.5, y + 0.0145, 0.7), (0.12, 0.012, 0.022), bk, 0.008, 0.003, face="y"), lathe("抽屜鎖", [(0, 0), (0.009, 0), (0.009, 0.003), (0.0035, 0.004), (0, 0.003)], (0.72, y + 0.01, 0.72), M("舊鍍鉻"), 20, tilt=(-90, 0))]
        # 爐口裡：兩顆爐頭、鍋底、藍色的火。火另外放：kit.group 只留形狀，每一點多亮會不見
        hot = []
        for i, x in enumerate((-0.6, -0.12)):
            out += [lathe("鍋身", [(0, 0.612), (0.17, 0.612), (0.19, 0.625), (0.198, 0.65), (0.198, 0.826)], (x, -0.04, 0), soot(), 48), lathe("爐頭", [(0, 0.5), (0.07, 0.5), (0.08, 0.52), (0.08, 0.545), (0.05, 0.56), (0, 0.555)], (x, -0.04, 0), M("鏽鐵"), 32)]
            out += [box("爐架", (x + 0.12 * math.cos(q), -0.04 + 0.12 * math.sin(q), 0.585), (0.13, 0.012, 0.05), iron(), math.degrees(q), r=0.002) for q in (0.5, 2.07, 3.64, 5.21)]
            hot += kit.move([flames(0.07, 0.549, 30, (0.016, 0.028), 5 + i)], (x, -0.04, 0), 0)
            out += [rod("瓦斯開關", (x + 0.2, y - 0.004, 0.68), (x + 0.2, y + 0.018, 0.68), 0.021, plastic("#8f2f28"), 24), box("瓦斯開關", (x + 0.2, y + 0.022, 0.68), (0.009, 0.012, 0.038), plastic("#8f2f28"), r=0.002)]
        out.append(tube("爐子的瓦斯管", [(-0.84, 0.2, 0.52), (-0.6, 0.2, 0.51), (-0.12, 0.2, 0.51), (0.0, 0.2, 0.51)], 0.009, M("舊鍍鉻")))
        out += [box("爐口板", (x, y - 0.006, 0.68), (0.06, 0.004, 0.22), s, r=0.001) for x in (-0.4, 0.08)]
        # 檯面：四邊往下折，一圈擋水
        out += [box("攤車檯面", (0, 0, 0.8415), (1.76, 0.79, 0.027), tin("攤車檯面", 0.3, "#abaaa5", (0.22, 0.42)), r=0.004)]
        for x in (-0.6, -0.12):
            out.append(lathe("鍋圈", [(0.232, 0.8551), (0.224, 0.86), (0.2165, 0.872), (0.215, 0.9405), (0.2185, 0.947), (0.2165, 0.95), (0.2125, 0.948), (0.21, 0.941), (0.209, 0.87)], (x, -0.04, 0), fr, 64))
        # 鍋裡的湯：煮麵水濃濃的，邊邊一圈白沫
        broth = surface("煮麵水", "#9a8a5e", rough=(0.03, 0.1), coat=0.3, dirt=0.35, extra=lambda N, v, c: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 11, 4, 0.62, 0.8), 0.48, 0.64), 0.6), c, lin("#c9bd97")))
        for x in (-0.6, -0.12):
            w, n = lobes(int(x * -100)), 72
            out.append(lathe("煮麵水", [(0.2095, 0.9), (0.1, 0.9005), (0, 0.9004)], (x, -0.04, 0), broth, 56))
            out.append(loft("白沫", [[(x + r * math.cos(q) * (1 + (0.05 * w(q / TAU) if r < 0.2 else 0)), -0.04 + r * math.sin(q) * (1 + (0.05 * w(q / TAU) if r < 0.2 else 0)), z) for q in np.linspace(0, TAU, n, endpoint=False)] for r, z in ((0.2094, 0.9035), (0.202, 0.9045), (0.194, 0.9028), (0.186, 0.9006))], surface("白沫", "#c3bb9f", rough=(0.4, 0.6), grain=0.9, bump=0.0012), cap=(False, False), sharp=180))
        # 四根方管、上面的架子
        out += [box("攤車柱子", (u * 0.865, v * 0.38, 1.4135), (0.026, 0.026, 1.117), fr, r=0.002) for u in (-1, 1) for v in (-1, 1)] + [box("攤車頂", (0, 0, 1.985), (1.8, 0.82, 0.026), s, r=0.004)]
        out += [box("攤車頂的邊", (0, v * 0.405, 1.952), (1.79, 0.004, 0.05), s, r=0.001) for v in (-1, 1)] + [box("攤車頂的邊", (u * 0.893, 0, 1.952), (0.004, 0.806, 0.0498), s, r=0.001) for u in (-1, 1)]
        out.append(box("攤車橫桿", (0, -0.38, 1.3125), (1.704, 0.02, 0.02), fr, r=0.002))
        # 玻璃櫃：底盤墊高，前面和兩邊是玻璃，老闆那面開著，中間一層玻璃板
        gl = rooms.glass("攤車玻璃", 0.16)
        x0, x1, y0, y1 = 0.094, 0.85, -0.386, 0.044
        X, Y = (x0 + x1) / 2, (y0 + y1) / 2
        out += [box("玻璃櫃底盤", (X, Y, 0.984), (x1 - x0, y1 - y0, 0.014), fr, r=0.002)] + [box("玻璃櫃腳", (x, y_, 0.916), (0.02, 0.02, 0.122), fr, r=0.002) for x in (x0 + 0.02, x1 - 0.02) for y_ in (y0 + 0.02, y1 - 0.02)]
        out += [box("玻璃櫃框", (x, y_, 1.142), (0.014, 0.014, 0.302), fr, r=0.0015) for x in (x0 + 0.007, x1 - 0.007) for y_ in (y0 + 0.007, y1 - 0.007)]
        P = lambda *v: new("玻璃櫃玻璃", list(v), [(0, 1, 2, 3)], gl)
        out += [P((x0 + 0.014, y0 + 0.006, 0.992), (x1 - 0.014, y0 + 0.006, 0.992), (x1 - 0.014, y0 + 0.006, 1.292), (x0 + 0.014, y0 + 0.006, 1.292))] + [P((x, y0 + 0.014, 0.992), (x, y1 - 0.014, 0.992), (x, y1 - 0.014, 1.292), (x, y0 + 0.014, 1.292)) for x in (x0 + 0.006, x1 - 0.006)]
        out += [box("玻璃櫃頂", (X, Y, 1.2965), (x1 - x0 + 0.012, y1 - y0 + 0.004, 0.006), gl, r=0), box("玻璃櫃層板", (X, y1 - 0.09, 1.1335), (x1 - x0 - 0.03, 0.17, 0.005), gl, r=0), box("層板的邊", (X, y1 - 0.004, 1.134), (x1 - x0 - 0.028, 0.01, 0.014), fr, r=0.001)]
        out += [slab("玻璃櫃的燈", (X, y1 - 0.03, 1.284), (0.5, 0.026, 0.014), M("黃白塑膠"), 0.006, 0.002), box("玻璃櫃的燈管", (X, y1 - 0.03, 1.2755), (0.46, 0.014, 0.003), lit("玻璃櫃的燈", kelvin(4200), on(["L1", "L2"], 9.0)), r=0)]
        # 腳輪
        for u in (-1, 1):
            for v in (-1, 1):
                out += [rod("攤車輪子", (u * 0.8 - 0.017, v * 0.3, 0.048), (u * 0.8 + 0.017, v * 0.3, 0.048), 0.048, M("橡膠黑"), 28), box("輪架", (u * 0.8, v * 0.3, 0.099), (0.05, 0.05, 0.03), M("鏽鐵"), r=0.003)] + [box("輪架", (u * 0.8 + e * 0.022, v * 0.3, 0.07), (0.003, 0.034, 0.06), M("鏽鐵"), r=0.001) for e in (-1, 1)]
        return [group("麵攤車", solid(out))] + hot
    return stamp("麵攤車", f, at, turn)


@part("攤車上的小菜")
def deli(p, at, turn, k):
    """玻璃櫃裡今天的小菜：滷蛋豆干海帶一盤、豬頭皮嘴邊肉豬心一盤、粉腸一盤"""
    def f():
        g, st, out = random.Random(4), tin("小菜盤", 0.22, "#a9a9a5", (0.2, 0.38)), []
        for x in (-0.24, 0, 0.24):
            out += [put(o, (x, 0, -0.0035)) for o in traces.pan("小菜盤", 0.21, 0.345, 0.036, 0.018, st, st, 0.0012)]
        oil = surface("滷汁", "#4b2a12", rough=(0.04, 0.12), coat=0.4)
        out += [new("滷汁", [(x - 0.095, -0.163, z), (x + 0.095, -0.163, z), (x + 0.095, 0.163, z), (x - 0.095, 0.163, z)], [(0, 1, 2, 3)], m) for x, z, m in ((-0.24, 0.007, oil), (0.0, 0.0045, surface("肉汁", "#7d6546", rough=(0.05, 0.16), coat=0.3)), (0.24, 0.0045, surface("肉汁", "#7d6546")))]
        # 左：滷蛋、豆干、海帶
        for i in range(11):
            x, y, z = -0.3 + 0.041 * (i % 4) + g.uniform(-0.003, 0.003), -0.135 + 0.047 * (i // 4) + g.uniform(-0.003, 0.003), 0.002
            out.append(put(blob("滷蛋", 0.04, 0.052, 0.038, EGG(), i, 0.015, 26, 12, 2.0), (x, y, z), g.uniform(0, 360)))
        for i in range(9):
            out.append(put(box("豆干", (0, 0, 0), (0.05, 0.05, 0.02), TOFU(), r=0.005, seg=3), (-0.3 + 0.054 * (i % 3) + g.uniform(-0.004, 0.004), 0.025 + 0.02 * (i // 3) + g.uniform(-0.003, 0.003), 0.014 + 0.017 * (i // 3)), g.uniform(-12, 12), (g.uniform(-3, 8), g.uniform(-5, 5))))
        for i in range(10):
            out.append(put(kelp(0.034 + 0.002 * (i % 3), 0.0035, 0.00072, 14, i), (-0.31 + 0.046 * (i % 4) + g.uniform(-0.004, 0.004), 0.118 + 0.034 * (i // 4) - (0.018 if i > 7 else 0), 0.023 + (0.03 if i > 7 else 0)), g.uniform(-20, 20), (90 if i % 3 else 78, 0)))
        # 中：整塊還沒切的——兩塊帶皮的三層肉、一條豬舌疊在上面、豬肝、幾塊嘴邊肉
        out += kit.move(belly(0.15, 0.064, 0.037, 21), (-0.012, 0.112, 0.002), 7) + kit.move(belly(0.128, 0.058, 0.033, 22), (0.02, 0.043, 0.002), -9) + kit.move([tongue(0.165, 4)], (0.002, 0.078, 0.036), 163, (4, -3))
        out += [put(blob("豬肝", 0.1, 0.078, 0.026, LIVER(), 47, 0.13, 40, 11, 2.6), (-0.045, -0.035, 0.002), 24), put(blob("豬肝", 0.078, 0.066, 0.024, LIVER(), 49, 0.15, 36, 11, 2.6), (0.052, -0.03, 0.002), 70)]
        for i, (x, y, z, w, d, h, t) in enumerate(((-0.058, -0.115, 0.002, 0.066, 0.045, 0.024, 20), (0.002, -0.122, 0.002, 0.06, 0.048, 0.027, -35), (0.06, -0.112, 0.002, 0.058, 0.05, 0.022, 60), (-0.025, -0.098, 0.022, 0.062, 0.042, 0.02, 100))):
            out.append(put(blob("嘴邊肉", w, d, h, PORK(), 90 + i, 0.2, 34, 10, 2.5), (x, y, z), t))
        # 右：粉腸，細細長長、一節一節的，盤成一堆；前面一排油豆腐
        for i in range(4):
            w, y0, P = lobes(i + 60, (1, 2, 3)), -0.02 + 0.043 * i, []
            for t in range(46):
                k = t / 45
                P.append((0.24 + 0.074 * math.sin(t * 0.72 + i) * (0.8 + 0.2 * w(k)), y0 + 0.045 * (k - 0.5) + 0.02 * math.cos(t * 1.44 + i) + 0.008 * w(k + 0.3), 0.0105 + 0.0125 * (i % 2) + 0.009 * (1 + math.sin(t * 0.36 + 2 * i))))
            o = tube("粉腸", P, 0.0082, GUT())
            for j, q in enumerate(o.data.splines[0].points):       # 一節胖一節瘦
                q.radius = 1.0 + 0.2 * math.sin(j * 1.9 + i) - (0.32 if j % 7 == 3 else 0)
            out.append(o)
        tof = waxy(flesh("油豆腐", "#8f5f2c", "#b08244", 0.6, (34, 34, 34), (0.4, 0.62), 0.08, "#6a4119"), 0.2)
        for i in range(9):
            out.append(put(blob("油豆腐", 0.047 * g.uniform(0.92, 1.06), 0.042 * g.uniform(0.92, 1.06), 0.031 * g.uniform(0.86, 1.08), tof, 120 + i, 0.05, 40, 13, 4.2), (0.24 + 0.053 * (i % 3 - 1) + g.uniform(-0.003, 0.003) if i < 6 else 0.215 + 0.052 * (i - 6), -0.137 + 0.047 * (i // 3) if i < 6 else -0.118, 0.002 if i < 6 else 0.032), g.uniform(-12, 12), (g.uniform(-5, 5), g.uniform(-5, 5))))
        out = fuse("攤車上的小菜", out)
        # 上層玻璃板：三個小碟
        up = []
        for i, (x, m) in enumerate(((-0.24, "皮蛋"), (0.0, "黃瓜"), (0.24, "花生"))):
            up += kit.move(dish(0.07, None), (x, 0.125, 0.1415), 40 * i)
            if m == "皮蛋":
                up += [put(blob("皮蛋", 0.032, 0.044, 0.03, flesh("皮蛋", "#2a2f28", "#4a4a35", 0.4, (30, 30, 30), (0.08, 0.2), 0.6), 70 + j, 0.02, 24, 10, 2.0), (x + 0.036 * (j - 1), 0.125 + 0.004 * j, 0.1495), 20 * j) for j in range(3)]
            elif m == "黃瓜":
                cu, cs = surface("小黃瓜", "#9fb27a", rough=(0.2, 0.4), coat=0.3), surface("小黃瓜皮", "#34532a", rough=(0.25, 0.45))
                up += [put(slice_("小黃瓜", 0.027, 0.025, 0.004, cu, cs, j, 0, 0.02, 20), (x + g.gauss(0, 0.02), 0.125 + g.gauss(0, 0.018), 0.15 + 0.0045 * (j // 5)), g.uniform(0, 360), (g.uniform(-14, 14), g.uniform(-14, 14))) for j in range(18)]
            else:
                up += [put(blob("花生", 0.0085, 0.013, 0.008, surface("花生", "#a5714a", rough=(0.35, 0.55), dirt=0.3), j % 6, 0.05, 12, 6, 2.0), (x + 0.038 * math.sqrt(j / 60) * math.cos(j * 2.4), 0.125 + 0.038 * math.sqrt(j / 60) * math.sin(j * 2.4), 0.15 + 0.006 * (1 - j / 60)), g.uniform(0, 360)) for j in range(60)]
        return out + [group("玻璃櫃上層的小碟", solid(up))]
    return stamp("攤車上的小菜", f, at, turn)


@part("煮麵的網杓")
def baskets(p, at, turn, k):
    """三支煮麵的網杓泡在鍋裡，木柄靠在鍋邊"""
    def f():
        st, wd, out, W = tin("網杓鐵絲", 0.2, "#9f9e98"), surface("網杓木柄", "#7d5a35", "ash_veneer", 0.3, keep=0.25, rough=(0.45, 0.65), dirt=0.5, turn=(math.pi / 2, 0, 0)), [], []
        for i, (x, y, a) in enumerate(((-0.09, 0.07, 128), (0.09, 0.07, 46), (0.0, -0.09, 200))):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            R, z0, z1 = 0.052, -0.11, -0.012
            for j in range(16):                                    # 斜的網子
                for w in (-1, 1):
                    W.append([(x + R * (0.72 + 0.28 * t) * math.cos(j * TAU / 16 + w * t * 1.1), y + R * (0.72 + 0.28 * t) * math.sin(j * TAU / 16 + w * t * 1.1), z0 + (z1 - z0) * t) for t in np.linspace(0, 1, 5)])
            out += [tube("網杓圈", [(x + R * math.cos(q), y + R * math.sin(q), z1) for q in np.linspace(0, TAU, 28, endpoint=False)], 0.0024, st, cyclic=True)]
            e = (x + (R + 0.21) * c, y + (R + 0.21) * s, 0.2)
            out += [rod("網杓柄", (x + R * c, y + R * s, z1), (x + (R + 0.05) * c, y + (R + 0.05) * s, 0.038), 0.0035, st, 10), rod("網杓木柄", (x + (R + 0.045) * c, y + (R + 0.045) * s, 0.034), e, 0.0115, wd, 16, r2=0.0095)]
        out.append(strands("網子", W, 0.0008, st, res=0, order=2, curve=1))
        return [group("煮麵的網杓", solid(out))]
    return stamp("煮麵的網杓", f, at, turn)


@part("鍋蓋")
def lid(p, at, turn, k):
    """鋁鍋蓋：蓋面有凹痕、一圈水垢，黑色的頭鎖歪了"""
    def f():
        m = tin("鋁鍋蓋", 0.34, "#a8a7a1", (0.26, 0.46))
        out = [lathe("鍋蓋", [(0.2105, 0.001), (0.216, 0.0), (0.2175, 0.003), (0.216, 0.008), (0.2, 0.011), (0.192, 0.017), (0.13, 0.03), (0.05, 0.037), (0, 0.038)], (0, 0, 0), m, 64), lathe("鍋蓋裡面", [(0.2095, 0.0012), (0.19, 0.014), (0.1, 0.03), (0, 0.034)], (0, 0, 0), m, 48)]
        out.append(lathe("鍋蓋頭", [(0, 0), (0.012, 0), (0.011, 0.01), (0.017, 0.018), (0.0245, 0.026), (0.022, 0.033), (0, 0.035)], (0.001, 0, 0.0365), M("黑塑膠"), 28, tilt=(3, 2)))
        return [group("鍋蓋", out)]
    return stamp("鍋蓋", f, (at[0], at[1], at[2] + 0.0005), turn)


@part("砧板和菜刀")
def board(p, at, turn, k):
    """白塑膠砧板剁出一堆刀痕，中間吃了色；菜刀躺在上面。開店的時候上面有切到一半的肉"""
    def wood(N, v, c):
        q = sep(N)
        x, y = N.math("DIVIDE", q[0], 0.17), N.math("DIVIDE", N.math("ADD", q[1], 0.01), 0.1)
        d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", x, x), N.math("MULTIPLY", y, y)))
        c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(d, 0.25, 1.05, 1.0, 0.0), N.ramp(N.noise(v, 17, 5, 0.66, 0.6), 0.25, 0.65, 0.4, 1.0)), 0.78), c, lin("#7d5a35"))
        return N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 60, 5, 0.7), 0.52, 0.7), 0.35), c, lin("#5b3f25"))

    def f():
        g = random.Random(12)
        out = [slab("砧板", (0, 0, 0.02), (0.4, 0.27, 0.039), surface("砧板", "#beb69c", rough=(0.38, 0.6), dirt=0.3, scratch=("Scratches002", 0.12, 0.5), smudge=("SurfaceImperfections016", 0.3, 0.4), extra=wood), 0.03, 0.004)]
        cut, V, F = surface("砧板刀痕", "#5d4a30", rough=(0.6, 0.8), alpha=lambda N, v: N.ramp(N.noise(v, 90.0, 3), 0.34, 0.6, 0.1, 0.75)), [], []
        for _ in range(150):                                       # 大多同一個方向，中間最密
            x, y, L, a, w = g.gauss(0.0, 0.07), g.gauss(-0.01, 0.045), 0.02 + 0.07 * g.random(), math.radians(g.gauss(82, 9)), g.uniform(0.0003, 0.0008)
            if abs(x) > 0.17 or abs(y) > 0.1:
                continue
            b = len(V)
            for i in range(5):
                s = i / 4
                u, h = (s - 0.5) * L, w / 2 * min(1.0, 5 * s + 0.12, 5 * (1 - s) + 0.12)
                V += [(min(0.19, max(-0.19, x + u * math.cos(a) - e * h * math.sin(a))), min(0.125, max(-0.125, y + u * math.sin(a) + e * h * math.cos(a))), 0.0397) for e in (-1, 1)]
            F += [(b + 2 * i, b + 2 * i + 1, b + 2 * i + 3, b + 2 * i + 2) for i in range(4)]
        out.append(new("砧板刀痕", V, F, cut))
        # 菜刀：平躺著，刀背厚、刀口亮
        st = surface("菜刀", "#8f8f8c", rough=(0.18, 0.38), metal=1, dirt=0.35, scratch=("Scratches002", 0.1, 0.5), smudge=("SurfaceImperfections016", 0.2, 0.5), spots=0.3)
        z = 0.0398
        A = [(-0.05, -0.028), (0.142, -0.032), (0.149, -0.024), (0.15, 0.05), (0.144, 0.058), (-0.05, 0.062)]
        n = len(A)
        V = [(x, y, z + 0.0002) for x, y in A] + [(x, y, z + (0.0009 if y < 0 else 0.0032)) for x, y in A]
        out += [new("菜刀", V, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], st, True, sharp=20), loft("菜刀柄", [[(x, 0.02 + ry * math.cos(q), z + 0.0125 + rz * math.sin(q)) for q in np.linspace(0, TAU, 18, endpoint=False)] for x, ry, rz in ((-0.05, 0.009, 0.007), (-0.056, 0.0135, 0.0115), (-0.1, 0.0125, 0.011), (-0.14, 0.0145, 0.012), (-0.163, 0.0135, 0.0115), (-0.167, 0.009, 0.008))], M("木柄"), sharp=60)]
        return fuse("砧板", out)

    def food():
        z, out = 0.0404, []
        out += bellyrow(8, (0.052, -0.088, z), 0.0098, 0.05, 0.039, 0.0036, 67, -84, 31)
        out += kit.move(belly(0.105, 0.056, 0.036, 9), (-0.05, -0.088, z), 8)
        g = random.Random(8)
        out += [bits("肉屑", [(g.gauss(0.0, 0.06), g.gauss(-0.07, 0.016), z + 0.0012, g.uniform(0.003, 0.009), g.uniform(0.002, 0.004), 0.002) for _ in range(26)], PORK(), 6)]
        return fuse("砧板上的肉", out)
    out = stamp("砧板", f, at, turn)
    more = stamp("砧板上的肉", food, at, turn)
    for o in more:
        o["only"] = "L1,L2"
    return out + more


@part("一疊碗")
def bowls(p, at, turn, k):
    s = p.get("seed", 0)
    return stamp(("一疊碗", s), lambda: stackbowls(9 if not s else 8, 1.0, 3 + s, ("#4a6a82", "#8a3a30")[s % 2]), at, 30)


@part("醬料罐")
def sauces(p, at, turn, k):
    """三個白鐵罐：醬油膏、豬油、蔥花，各插一支小杓子，罐口都沾到了"""
    def f():
        st, out = tin("調味罐", 0.42, "#a5a49e"), []
        for i, (x, y, m) in enumerate(((-0.075, 0, SOY()), (0.04, 0.01, surface("豬油", "#c3b48a", rough=(0.12, 0.3), coat=0.3)), (0.15, 0, SCALLION()))):
            out += [lathe("調味罐", [(0, 0.001), (0.047, 0), (0.049, 0.003), (0.0485, 0.1), (0.0505, 0.104), (0.05, 0.1085), (0.0475, 0.107), (0.0465, 0.1), (0.0465, 0.004), (0, 0.004)], (x, y, 0), st, 44), lathe("罐子裡", [(0.0462, 0.082), (0.03, 0.0828), (0, 0.083)], (x, y, 0), m, 36)]
            if i == 2:
                g = random.Random(3)
                out.append(rings([(x + 0.043 * math.sqrt(g.random()) * math.cos(a), y + 0.043 * math.sqrt(g.random()) * math.sin(a), 0.083 + g.uniform(0, 0.005), g.uniform(0.0024, 0.0042)) for a in (g.uniform(0, TAU) for _ in range(170))], 5))
            else:
                out.append(pool("罐口的醬", x + 0.03, y - 0.034, 0.1088, 0.006, m, 3 + i, 0.0008, 1.8, -40))
            a = (0.6, 2.2, 1.2)[i]
            c, s = math.cos(a), math.sin(a)
            out += [rod("小杓子", (x - 0.018 * c, y - 0.018 * s, 0.075), (x + 0.082 * c, y + 0.082 * s, 0.172), 0.0032, st, 10), slab("小杓子頭", (x + 0.086 * c, y + 0.086 * s, 0.1755), (0.022, 0.012, 0.0025), st, 0.005, 0.0008, turn=math.degrees(a), tilt=(0, -44))]
        return [group("醬料罐", solid(out))]
    return stamp("醬料罐", f, at, turn)


@part("攤車的燈泡")
def cartlamp(p, at, turn, k):
    """鋁燈罩、一顆黃燈泡，電線從架子上垂下來"""
    def f():
        a = tin("鋁燈罩", 0.5, "#a19f97", (0.3, 0.5))
        inn = surface("燈罩裡面", "#b9b29c", rough=(0.3, 0.5), dirt=0.45)
        prof = [(0.018, -0.028), (0.034, -0.032), (0.052, -0.046), (0.082, -0.078), (0.1, -0.094)]
        return [group("攤車的燈", solid([lathe("燈罩", prof, (0, 0, 0), a, 48), lathe("燈罩裡面", [(r - 0.0014, z - 0.0012) for r, z in prof], (0, 0, 0), inn, 48), lathe("燈罩邊", [(0.0985, -0.0955), (0.1015, -0.0955), (0.1015, -0.0925), (0.0985, -0.0925), (0.0985, -0.0955)], (0, 0, 0), a, 48), lathe("燈頭", [(0, 0.012), (0.012, 0.01), (0.019, -0.002), (0.02, -0.034), (0.016, -0.066), (0, -0.066)], (0, 0, 0), M("黑塑膠"), 24), tube("燈線", [(0, 0, 0.008), (0.002, 0, 0.03), (0.0, 0.0, 0.052), (0, 0, 0.0715)], 0.0028, M("黑線")), lathe("燈泡座", [(0, -0.062), (0.0135, -0.062), (0.0135, -0.086), (0, -0.086)], (0, 0, 0), M("舊鍍鉻"), 20)]))]
    out = stamp("攤車的燈", f, at, turn)
    lamps = p.get("on", [])
    g = lit("攤車燈泡" + "".join(lamps), kelvin(2850), {l: {"L1": 34.0, "L2": 46.0, "L3": 26.0}[l] for l in lamps})
    return out + stamp(("攤車燈泡", g.name), lambda: [lathe("燈泡", [(r, z) for r, _, z in kit.through([(0.0132, 0, -0.085), (0.0165, 0, -0.092), (0.0255, 0, -0.107), (0.03, 0, -0.1205), (0.0268, 0, -0.1355), (0.016, 0, -0.146), (0.006, 0, -0.1495)], 5)] + [(0, -0.15)], (0, 0, 0), g, 48)], at, turn)


@part("攤車頂上的外帶盒")
def takeaway(p, at, turn, k):
    """攤車架子上堆的：一箱外帶紙碗、一條塑膠杯、一包塑膠袋，都蒙了一層油灰"""
    def f():
        g = random.Random(6)
        out = kit.move(ow.carton(0.42, 0.33, 0.18, 7), (-0.28, 0.02, 0), 3)
        cup, m = surface("外帶碗", "#c4bea9", "Paper001", 0.2, detail=0.4, rough=(0.45, 0.65), dirt=0.35), surface("外帶碗的線", "#8d4a35", rough=(0.4, 0.6), dirt=0.3)
        for j, (y, z) in enumerate(((-0.105, 0.052), (-0.002, 0.052), (0.101, 0.052), (-0.05, 0.142), (0.052, 0.142))):       # 躺著的一條一條紙碗
            n = (11, 13, 10, 9, 12)[j]
            for i in range(n):
                x = 0.06 + 0.024 * i + g.uniform(-0.001, 0.001)
                out.append(lathe("外帶碗", [(0.036, 0.0), (0.0495, 0.052), (0.0515, 0.054), (0.0505, 0.056), (0.0485, 0.054), (0.035, 0.002)], (x, y, z), cup, 26, tilt=(0, 90)))
                if i % 4 == 0:
                    out.append(lathe("外帶碗的線", [(0.0462, 0.038), (0.0482, 0.046)], (x, y, z), m, 26, tilt=(0, 90)))
        return [group("攤車頂上的外帶盒", solid(out))]
    return stamp("攤車頂上的外帶盒", f, at, turn)


# ---------- 菜單、價目牌（字後製再貼） ----------
def column(ink, x, y, k, n, t, g, step=1.12):
    """直的一行像字的筆劃"""
    for i in range(n):
        kit.glyph(ink, int(x), int(y + i * k * step), int(k), t, g)


def price_art(w=1000, h=600, seed=3):
    """攤車前面的價目牌：白塑膠板、紅框，一直排一直排，價錢的圈空著"""
    g, ink, red = random.Random(seed), np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    a = np.ones((h, w, 3)) * rgb("#d3cbb2")
    for x0, y0, x1, y1 in ((16, 16, w - 16, 26), (16, h - 26, w - 16, h - 16), (16, 16, 26, h - 16), (w - 26, 16, w - 16, h - 16)):
        patch(a, x0, y0, x1, y1, rgb("#93322a"))
    n = 8
    for i in range(n):
        x = 58 + i * (w - 110) / n
        column(ink, x + 18, 58, 62, g.choice((3, 4, 4, 5)), 6, g)
        for r, c in ((38, "#93322a"), (32, "#d3cbb2")):
            goods.disc(a, x + 50, h - 84, r, rgb(c))
        if i:
            patch(a, x - 4, 50, x - 2, h - 50, rgb("#b39a83"))
    a = a * (1 - 0.86 * ink[..., None]) + ink[..., None] * 0.86 * rgb("#2a2522")
    return soften(a, 2)


@part("攤車前面的價目牌（留白）")
def pricelist(p, at, turn, k):
    w, d, h = p["size"]

    def f():
        m = inked("攤車價目牌", price_art, "#cfc9b6", (0.24, 0.42), 0.35, 0.1)
        out = [card("價目牌（留白）", w - 0.004, h - 0.004, m, (0, -d / 2 - 0.0002, 0)), box("價目牌板", (0, 0, 0), (w, d, h), plastic("#b8b098", dirt=0.4), r=0.002)]
        out += [tube("綁價目牌的繩子", kit.through([(x, -0.008, h / 2 - 0.02), (x, -0.0105, h / 2 + 0.005), (x + 0.004, 0.006, h / 2 + 0.06), (x, 0.0172, h / 2 + 0.1)]), 0.0016, surface("塑膠繩", "#8f3a32", rough=(0.4, 0.6))) for x in (-0.28, 0.28)]
        return fuse("攤車前面的價目牌（留白）", out)
    return stamp("攤車價目牌", f, at, turn)


@part("湯鍋爐")
def stockpot(p, at, turn, k):
    """地上的快速爐，坐一鍋大骨湯：鍋底燻黑、湯汁溢出來乾掉的痕跡，鍋蓋沒蓋緊、插著大湯杓"""
    def f():
        ir, al = iron(), surface("湯鍋鋁", "#9f9e98", rough=(0.3, 0.52), metal=1, dirt=0.3, scratch=("Scratches002", 0.5, 0.35), extra=burnt)
        out = [bent_("爐架", [(u * 0.205, v * 0.205, 0.0), (u * 0.1595, v * 0.1595, 0.371)], 0.011, ir) for u in (-1, 1) for v in (-1, 1)]
        out += [tube("爐架圈", [(R * math.cos(q), R * math.sin(q), z) for q in np.linspace(0, TAU, 40, endpoint=False)], 0.009, ir, cyclic=True) for R, z in ((0.225, 0.374), (0.13, 0.374), (0.266, 0.12))]
        out += [box("爐架", (0.178 * math.cos(q), 0.178 * math.sin(q), 0.374), (0.1, 0.014, 0.016), ir, math.degrees(q), r=0.002) for q in np.linspace(0.785, 0.785 + TAU, 4, endpoint=False)]
        out += [lathe("快速爐頭", [(0, 0.2), (0.05, 0.2), (0.075, 0.24), (0.09, 0.29), (0.06, 0.3), (0, 0.292)], (0, 0, 0), M("鏽鐵"), 36), tube("快速爐管", [(0, 0, 0.215), (0.0, -0.1, 0.2), (0.0, -0.24, 0.2)], 0.013, M("鏽鐵")), lathe("快速爐開關", [(0, 0), (0.018, 0), (0.018, 0.02), (0, 0.022)], (0.0, -0.235, 0.2), plastic("#8f2f28"), 22, tilt=(90, 0))]
        hot = [flames(0.078, 0.293, 30, (0.024, 0.046), 9)]
        out += [lathe("湯鍋", [(0, 0.386), (0.205, 0.384), (0.216, 0.394), (0.218, 0.41), (0.218, 0.822), (0.2225, 0.828), (0.221, 0.833), (0.215, 0.831), (0.2135, 0.822), (0.2135, 0.4), (0, 0.396)], (0, 0, 0), al, 64)]
        out += [bent_("鍋耳", [(s * 0.217, -0.055, 0.745), (s * 0.262, -0.055, 0.752), (s * 0.262, 0.055, 0.752), (s * 0.217, 0.055, 0.745)], 0.0062, al, 0.02) for s in (-1, 1)]
        out += [lathe("大骨湯", [(0.2134, 0.765), (0.1, 0.766), (0, 0.766)], (0, 0, 0), surface("大骨湯", "#a08d62", rough=(0.03, 0.12), coat=0.35, dirt=0.4), 48)]
        out += kit.move([lathe("湯鍋蓋", [(0.224, 0.0), (0.2275, 0.003), (0.226, 0.007), (0.2, 0.011), (0.12, 0.022), (0.04, 0.027), (0, 0.0275)], (0, 0, 0), al, 64), lathe("湯鍋蓋", [(0.2225, 0.0008), (0.19, 0.008), (0.08, 0.021), (0, 0.024)], (0, 0, 0), al, 48), tube("湯鍋蓋把手", [(-0.045, 0, 0.0265), (-0.044, 0, 0.05), (0, 0, 0.0585), (0.044, 0, 0.05), (0.045, 0, 0.0265)], 0.0055, M("黑塑膠"))], (0.0, 0.056, 0.8365), 10, (3.0, 0))
        out += [rod("大湯杓", (0.05, -0.12, 0.7), (0.094, -0.232, 0.965), 0.0058, tin("湯杓", 0.3), 14), tube("大湯杓鉤", [(0.094, -0.232, 0.963), (0.0985, -0.243, 0.992), (0.0975, -0.262, 0.994), (0.0945, -0.262, 0.975)], 0.0052, tin("湯杓", 0.3))]
        return [group("湯鍋爐", solid(out))] + hot
    return stamp("湯鍋爐", f, at, turn)


def burnt(N, v, c):
    """鍋子外面：下半截燻黑，上面有湯汁溢出來、流下來乾掉的褐色"""
    q = sep(N)
    n = N.noise(v, 7.0, 5, 0.65, 0.6)
    k = N.math("MULTIPLY", N.ramp(N.math("ADD", q[2], N.math("MULTIPLY", n, 0.16)), 0.46, 0.68, 1.0, 0.0), 0.92)
    c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", run(N, v, 0.03, 0.4, 0.5, 0.66), N.ramp(q[2], 0.45, 0.8)), 0.8), c, lin("#5b3d1c"))
    return N.mix(k, c, lin("#1d1915"))


def bent_(name, P, r, m, R=0.03):
    return desk.bent(name, P, r, m, R)


# ---------- 桌子、凳子 ----------
def rubbed(N, v, c):
    """桌面：前後兩邊手肘天天磨，花紋磨白了；中間一圈一圈的碗底印、擦不掉的油"""
    q = sep(N)
    e = N.ramp(N.math("ABSOLUTE", q[1]), 0.16, 0.3)
    n = N.noise(v, 8.0, 5, 0.66, 0.5)
    c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", e, N.ramp(n, 0.3, 0.6)), 0.55), c, lin("#a39a80"))
    c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 5.2, 5, 0.68, 0.7), 0.5, 0.72), 0.45), c, lin("#5a4a2e"))
    return c


@part("美耐皿方桌")
def melamine(p, at, turn, k):
    """老式美耐板桌：淡綠色碎花磨掉了，鋁邊、黑鐵腳，桌腳墊了一塊紙板"""
    def f():
        top = surface("美耐板桌面", "#8f9c86", rough=(0.16, 0.36), coat=0.25, dirt=0.35, smudge=("SurfaceImperfections016", 0.35, 0.5), scratch=("Scratches002", 0.35, 0.4), extra=lambda N, v, c: rubbed(N, v, N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 210, 2, 0.5), 0.5, 0.58), 0.5), c, lin("#c1c2ab"))))
        al, leg = surface("桌子鋁邊", "#9c9b94", rough=(0.28, 0.46), metal=1, dirt=0.4, scratch=("Scratches002", 0.3, 0.4)), iron("桌腳黑鐵", "#2f2d2a")
        out = [slab("美耐板桌面", (0, 0, 0.738), (0.894, 0.594, 0.024), top, 0.012, 0.0008), slab("桌子鋁邊", (0, 0, 0.7373), (0.9, 0.6, 0.0245), al, 0.014, 0.0015)]
        out += [box("桌子橫檔", (0, s * 0.24, 0.695), (0.75, 0.018, 0.044), leg, r=0.002) for s in (-1, 1)] + [box("桌子橫檔", (s * 0.39, 0, 0.695), (0.018, 0.45, 0.0438), leg, r=0.002) for s in (-1, 1)]
        for sx in (-1, 1):
            for sy in (-1, 1):
                out += [rod("桌腳", (sx * 0.39, sy * 0.24, 0.02), (sx * 0.39, sy * 0.24, 0.72), 0.0165, leg, 24), lathe("桌腳套", [(0, 0), (0.0195, 0), (0.0205, 0.004), (0.019, 0.035), (0.0165, 0.036)], (sx * 0.39, sy * 0.24, 0), M("橡膠灰"), 24)]
        return [group("美耐皿方桌", solid(out))]
    return stamp("美耐皿方桌", f, at, turn)


@part("摺疊鐵桌")
def folding(p, at, turn, k):
    """白鐵摺疊桌：四邊往下捲，桌面一堆圓圈狀的刷痕和凹痕，腳可以往裡摺"""
    def scour(N, v, c):
        c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 6.0, 5, 0.68, 0.8), 0.46, 0.72), 0.4), c, lin("#6f6858"))
        return N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 28.0, 4, 0.7, 0.8), 0.55, 0.7), 0.25), c, lin("#50462f"))

    def f():
        st = surface("白鐵桌面", "#a7a69f", rough=(0.24, 0.44), metal=1.0, dirt=0.22, smudge=("SurfaceImperfections016", 0.4, 0.6), scratch=("Scratches002", 0.13, 0.18), bump=0.0, extra=scour)
        leg = tin("桌腳白鐵", 0.3, "#9b9a93")
        n, m = 36, 24                                              # 桌面不是真的平：放熱鍋燙凸、敲凹了幾處
        w1 = Wave(8)
        g = lambda u, v: ((u - 0.5) * 0.898, (v - 0.5) * 0.598, 0.7492 - 0.0007 * (1 + w1(u * 1.5 + v * 0.7)) * math.sin(math.pi * u) * math.sin(math.pi * v))
        out = [things.real(sheet("白鐵桌面", g, n, m, st, 0.0009)), slab("白鐵桌邊", (0, 0, 0.7332), (0.9, 0.6, 0.0275), st, 0.012, 0.004), box("桌底板", (0, 0, 0.722), (0.8, 0.5, 0.012), M("鐵灰"), r=0.002)]
        for sy in (-1, 1):
            out += [desk.bent("摺疊腳", [(-0.37, sy * 0.25, 0.012), (-0.37, sy * 0.25, 0.714), (0.37, sy * 0.25, 0.714), (0.37, sy * 0.25, 0.012)], 0.0125, leg, 0.03), rod("摺疊腳橫桿", (-0.37, sy * 0.25, 0.2), (0.37, sy * 0.25, 0.2), 0.009, leg, 18)]
            for sx in (-1, 1):
                out += [lathe("桌腳套", [(0, 0), (0.0155, 0), (0.0165, 0.004), (0.015, 0.03), (0.0125, 0.031)], (sx * 0.37, sy * 0.25, 0), M("橡膠黑"), 22), box("摺疊腳撐", (sx * 0.2775, sy * 0.236, 0.6295), (0.266, 0.003, 0.016), M("舊鍍鉻"), r=0.0008, tilt=(0, sx * 42.4))]
                out += [rod("腳撐鉚釘", (sx * x, sy * 0.2372, z), (sx * x, sy * 0.2322, z), 0.0042, M("舊鍍鉻"), 14) for x, z in ((0.37, 0.545), (0.185, 0.714))]
        return [group("摺疊鐵桌", solid(out))]
    return stamp("摺疊鐵桌", f, at, turn)


@part("塑膠圓凳")
def stools(p, at, turn, k):
    c = p.get("color", "#9c3a30")
    return stamp(("塑膠圓凳", c), lambda: goods.roundstool(c), at, turn)


@part("倒扣的塑膠凳")
def upside(p, at, turn, k):
    c = p.get("color", "#9c3a30")
    return stamp(("塑膠圓凳", c), lambda: goods.roundstool(c), (at[0], at[1], at[2] + 0.4552), turn, tilt=(180, 0))


@part("疊起來的塑膠凳")
def stoolpile(p, at, turn, k):
    g, out = random.Random(3), []
    for i in range(6):                                             # 一張隔 5 公分，四支腳對齊：再近或轉歪一點，下面那張的腳會從上面那張穿出來
        c = ("#9c3a30", "#9c3a30", "#3f6179", "#9c3a30", "#3f6179", "#9c3a30")[i]
        out += stamp(("塑膠圓凳", c), lambda: goods.roundstool(c), (at[0], at[1], at[2] + 0.05 * i), turn + 90 * g.randrange(4) + g.uniform(-0.3, 0.3))
    return out


@part("鐵圓凳")
def ironstool(p, at, turn, k):
    """老鐵凳：四支鐵管腳、一圈踏腳，椅面是暗紅色的美耐板，邊緣崩了"""
    def f():
        leg = iron("鐵凳腳", "#3a3936")
        seat = surface("鐵凳椅面", "#6d352b", rough=(0.18, 0.4), coat=0.25, dirt=0.35, scratch=("Scratches002", 0.22, 0.5), smudge=("SurfaceImperfections016", 0.3, 0.4), extra=lambda N, v, c: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 11, 5, 0.68, 0.7), 0.48, 0.68), 0.55), c, lin("#8d6a52")))
        out = [lathe("鐵凳椅面", [(0, 0.4555), (0.138, 0.4555), (0.1395, 0.4545), (0.1395, 0.434), (0, 0.434)], (0, 0, 0), seat, 56), lathe("鐵凳邊", [(0.139, 0.4552), (0.148, 0.4552), (0.1505, 0.452), (0.1505, 0.428), (0.147, 0.426), (0.139, 0.428), (0.139, 0.4552)], (0, 0, 0), surface("鐵凳邊", "#8d8b84", rough=(0.3, 0.5), metal=1, dirt=0.5, spots=0.4), 56)]
        for a in range(4):
            q = math.pi / 4 + a * math.pi / 2
            c, s = math.cos(q), math.sin(q)
            out += [desk.bent("鐵凳腳", [(0.06 * c, 0.06 * s, 0.425), (0.122 * c, 0.122 * s, 0.425), (0.163 * c, 0.163 * s, 0.01)], 0.0105, leg, 0.03), lathe("鐵凳腳套", [(0, 0), (0.0135, 0), (0.0145, 0.004), (0.013, 0.026), (0.0105, 0.027)], (0.163 * c, 0.163 * s, 0), M("橡膠黑"), 20)]
        out.append(tube("鐵凳踏腳", [(0.146 * math.cos(q), 0.146 * math.sin(q), 0.165) for q in np.linspace(0, TAU, 40, endpoint=False)], 0.0055, leg, cyclic=True))
        return [group("鐵圓凳", solid(out))]
    return stamp("鐵圓凳", f, at, turn)


# ---------- 桌上的東西 ----------
@part("桌上的調味料")
def condiments(p, at, turn, k):
    """每桌都有：一罐辣椒醬插著小湯匙、一瓶烏醋、一罐胡椒。蓋子邊都是乾掉的醬"""
    s = p.get("seed", 1)

    def f():
        g, out = random.Random(s * 5), []
        gl, chili = clear("醬料玻璃", "#e6e6d8", 1.0, 0.16, 0.05, "#6f5b3c"), surface("辣椒醬", "#5e1a0b", rough=(0.12, 0.3), coat=0.4, grain=0.7, bump=0.001, extra=lambda N, v, c: N.mix(N.ramp(N.noise(v, 190, 3, 0.7), 0.56, 0.64), c, lin("#b08a3a")))
        h = (0.05, 0.034, 0.062)[s % 3]
        out += [lathe("辣椒罐", [(0, 0.002), (0.029, 0.0005), (0.031, 0.004), (0.031, 0.074), (0.027, 0.084), (0.0285, 0.088), (0.0285, 0.0985), (0.0265, 0.0995), (0.0262, 0.086), (0.0285, 0.073), (0.0285, 0.006), (0, 0.006)], (-0.07, 0, 0), gl, 40), lathe("辣椒醬", [(0, 0.0062), (0.0283, 0.0062), (0.0283, h), (0.02, h + 0.003), (0, h + 0.002)], (-0.07, 0, 0), chili, 36)]
        st = tin("小湯匙", 0.2, "#a5a5a1", (0.16, 0.34))
        out += [rod("小湯匙", (-0.082, 0.006, h - 0.012), (-0.046, -0.012, 0.128), 0.0021, st, 10), slab("小湯匙", (-0.0455, -0.0123, 0.131), (0.012, 0.0018, 0.022), st, 0.005, 0.0006, turn=20, tilt=(10, 24)), pool("乾掉的醬", -0.07 + 0.024, -0.018, 0.0987, 0.004, chili, s, 0.001, 1.6, 30)]
        dark = clear("烏醋", "#241009", 1.0, 0.05, 0.05, "#5d5140")
        lab = surface("醋瓶標籤（留白）", ("#b7ab86", "#a7853f", "#b9b3a0")[s % 3], "Paper001", 0.2, detail=0.3, rough=(0.4, 0.6), dirt=0.45)
        out += [lathe("烏醋瓶", [(0, 0.002), (0.027, 0), (0.029, 0.004), (0.029, 0.112), (0.026, 0.126), (0.0135, 0.142), (0.0125, 0.158), (0.0145, 0.16), (0.0145, 0.164), (0, 0.165)], (0, 0.03, 0), dark, 40), lathe("醋瓶標籤（留白）", [(0.0293, 0.03), (0.0293, 0.09)], (0, 0.03, 0), lab, 40), lathe("醋瓶蓋", [(0, 0.1838), (0.0055, 0.183), (0.0068, 0.176), (0.0125, 0.172), (0.0142, 0.168), (0.0142, 0.157), (0.012, 0.157)], (0, 0.03, 0), plastic(("#9a3529", "#b08a35", "#4d6b4a")[s % 3]), 26)]
        out += [lathe("胡椒罐", [(0, 0.001), (0.023, 0), (0.0245, 0.003), (0.0225, 0.066), (0.0215, 0.069), (0, 0.069)], (0.07, 0, 0), surface("胡椒罐", "#a89c83", rough=(0.1, 0.25), glass=0.5, ior=1.3, dirt=0.3), 34), lathe("胡椒", [(0, 0.002), (0.0225, 0.0025), (0.0212, 0.044), (0, 0.046)], (0.07, 0, 0), surface("胡椒粉", "#9d8f74", rough=(0.8, 1.0), grain=0.8, bump=0.0004), 28), lathe("胡椒蓋", [(0.0232, 0.066), (0.024, 0.068), (0.0235, 0.082), (0.019, 0.089), (0, 0.0905)], (0.07, 0, 0), plastic(("#9a3529", "#c4bca4", "#476a86")[s % 3]), 32)]
        out += [lathe("胡椒孔", [(0, 0.0002), (0.0011, 0.0002)], (0.07 + 0.008 * math.cos(a), 0.008 * math.sin(a), 0.0904), M("亮黑"), 8) for a in np.linspace(0, TAU, 6, endpoint=False)]
        return [group("桌上的調味料", solid(out))]
    return stamp(("桌上的調味料", s), f, at, turn)


@part("筷子筒")
def chopsticks(p, at, turn, k):
    """白鐵筷子筒插滿筷子，高高低低，顏色深淺不一"""
    s = p.get("seed", 1)

    def f():
        g, st, out = random.Random(s * 11), tin("筷子筒", 0.32, "#a4a39d"), []
        out += [lathe("筷子筒", [(0, 0.002), (0.039, 0), (0.0415, 0.002), (0.0415, 0.125), (0.0435, 0.128), (0.0428, 0.13), (0.0402, 0.128), (0.0402, 0.004), (0, 0.004)], (0, 0, 0), st, 48)]
        out += [slab("筷子筒的孔", (0.0416 * math.cos(q), 0.0416 * math.sin(q), z), (0.0009, 0.005, 0.016), M("亮黑"), 0.0024, 0.0002, turn=math.degrees(q), face="x") for q in np.linspace(0, TAU, 14, endpoint=False) for z in (0.028, 0.056, 0.084)]
        P = [[], []]
        for i in range(34):
            a, r = i * 2.39996, 0.034 * math.sqrt((i + 0.4) / 34)
            x, y = r * math.cos(a), r * math.sin(a)
            tx, ty, h = x * g.uniform(0.75, 1.12) + g.uniform(-0.003, 0.003), y * g.uniform(0.75, 1.12) + g.uniform(-0.003, 0.003), g.uniform(0.2, 0.226)
            m = max(1.0, math.hypot(tx, ty) / 0.0375)
            P[i % 5 == 0].append(((tx / m * 1.1, ty / m * 1.1, h), (x * 0.9, y * 0.9, 0.006)))
        out += sticks(P[0], "#a98a5c") + sticks(P[1], "#7a5233")
        return [group("筷子筒", solid(out))]
    return stamp(("筷子筒", s), f, at, 40 * s)


def beer(near=False):
    """棕色玻璃瓶，標籤留白、泡過水翹起來一角。near 是放在桌上會拍到近的，瓶身看得穿；裝在籃子裡、冰箱裡的不用"""
    g = clear("喝完的酒瓶", "#d3b876", 1.0, 0.05, 0.03) if near else surface("棕色玻璃", "#4a2a12", rough=(0.03, 0.14), glass=0.72, ior=1.35, dirt=0.18, coat=0.3)
    out = [lathe("玻璃瓶", [(0, 0.008), (0.022, 0.003), (0.03, 0.0), (0.033, 0.005), (0.033, 0.145), (0.0315, 0.158), (0.021, 0.182), (0.0148, 0.2), (0.0135, 0.226), (0.0152, 0.228), (0.0152, 0.234), (0.0135, 0.236), (0.0108, 0.235), (0.0105, 0.2), (0.0185, 0.178), (0.0295, 0.152), (0.0305, 0.14), (0.0305, 0.01), (0, 0.012)], (0, 0, 0), g, 44)]
    out.append(lathe("瓶子標籤（留白）", [(0.0333, 0.045), (0.0333, 0.112)], (0, 0, 0), surface("酒標（留白）", "#a9a183", "Paper001", 0.2, detail=0.3, rough=(0.4, 0.6), dirt=0.4), 44))
    out.append(lathe("瓶子標籤（留白）", [(0.0334, 0.0565), (0.0334, 0.06)], (0, 0, 0), surface("酒標線", "#6f5a35", rough=(0.4, 0.6), dirt=0.3), 44))
    return out


@part("玻璃瓶和杯子")
def bottle(p, at, turn, k):
    s = p.get("seed", 1)

    def f():
        gl = clear("喝剩的玻璃杯", "#edf1ec", 1.0, 0.045)
        x, y, h = 0.12, -0.03, (0.018, 0.045)[s % 2]
        out = beer(True) + [lathe("小玻璃杯", [(0, 0.006), (0.0235, 0.002), (0.0245, 0), (0.0255, 0.004), (0.029, 0.0885), (0.0282, 0.09), (0.0272, 0.0885), (0.0237, 0.01), (0, 0.011)], (x, y, 0), gl, 40)]
        r = 0.0237 + 0.0035 * (h - 0.01) / 0.0785 - 0.0003
        out.append(lathe("杯裡剩的", [(0, 0.0112), (0.0234, 0.0104), (r, h), (0, h + 0.0002)], (x, y, 0), clear("杯裡剩的", "#e8bd62", 0.3, 0.02, 0.02, "#a8822f"), 36))
        return [group("玻璃瓶和杯子", solid(out))]
    return stamp(("玻璃瓶和杯子", s), f, at, turn)


def slip_art(w=300, h=570):
    """點菜單：一格一格的表，前面是品名、後面是數量格，有兩格用藍筆畫了正字"""
    g, ink = random.Random(9), np.zeros((h, w), np.float32)
    a = np.ones((h, w, 3)) * rgb("#d6cfb8")
    for i in range(3):
        kit.glyph(ink, int(w * 0.28 + i * 46), 18, 40, 4, g)
    pen = np.zeros_like(ink)
    n = 13
    for r in range(n):
        y = 82 + r * (h - 110) / n
        patch(a, 14, y - 6, w - 14, y - 4.4, rgb("#8f8672"))
        for i in range(g.choice((3, 4, 4, 5))):
            kit.glyph(ink, int(24 + i * 25), int(y + 3), 22, 2, g)
        for i in range(2):
            kit.glyph(ink, int(186 + i * 14), int(y + 7), 13, 2, g)
        if r in (1, 5):
            for i in range(r // 3 + 1):
                kit.glyph(pen, int(236 + i * 20), int(y + 2), 22, 3, g)
    for x in (14, 176, 226, w - 15):
        patch(a, x, 76, x + 1.6, h - 34, rgb("#8f8672"))
    a = a * (1 - 0.8 * ink[..., None]) + 0.8 * ink[..., None] * rgb("#3a342c")
    a = a * (1 - 0.8 * pen[..., None]) + 0.8 * pen[..., None] * rgb("#27396b")
    return soften(a, 1)


@part("桌上的點菜單（留白）")
def order(p, at, turn, k):
    def f():
        m = inked("點菜單", slip_art, "#d2cbb4", (0.5, 0.7), 0.25)
        w1 = Wave(3)
        o = sheet("桌上的點菜單（留白）", lambda u, v: ((u - 0.5) * 0.1, (v - 0.5) * 0.19, 0.0006 + 0.0012 * (1 + w1(u * 0.8 + v * 0.6)) * (0.3 + abs(v - 0.5)) + 0.004 * max(0, u + v - 1.6) ** 2 * 4), 14, 22, m, 0.00012)
        return [things.real(o)]
    return stamp("桌上的點菜單", f, (at[0], at[1], at[2] - 0.0015), turn)


# ---------- 備料檯、碗架 ----------
def rack(p, at, turn, k):
    """牆上的白鐵層架：一疊湯碗、一疊小碗，旁邊一個塑膠籃，裡面一把湯匙"""
    s = p.get("seed", 0)

    def f():
        st, g, out = tin("碗架白鐵", 0.42, "#9f9e97"), random.Random(s + 2), []
        out += [box("牆上的碗架", (0, 0, 0), (0.8, 0.26, 0.014), st, r=0.002), box("牆上的碗架", (0, -0.1316, 0.004), (0.802, 0.004, 0.03), st, r=0.001), box("牆上的碗架", (0, 0.1285, 0.03), (0.7984, 0.003, 0.074), st, r=0.0008)]
        for x in (-0.3, 0.3):
            out += [box("碗架撐", (x, 0.124, -0.08), (0.028, 0.008, 0.16), st, r=0.001), rod("碗架撐", (x, 0.12, -0.15), (x, -0.105, -0.01), 0.0065, st, 12)]
        out += [put(o, (-0.24, 0.0, 0.0072)) for o in stackbowls(6 + s, 1.0, 21 + s)] + [put(o, (-0.04, 0.01, 0.0072)) for o in stackbowls(5, 0.83, 31 + s, "#7d3a30")]
        c = plastic(("#4e6b5a", "#6b7f8c")[s % 2], dirt=0.45)
        out += [put(o, (0.22, 0, 0.0072)) for o in traces.pan("塑膠籃", 0.25, 0.19, 0.075, 0.02, c, c, 0.002)]
        # 籃子裡：湯匙一把（柄朝同一邊）、一捲橡皮筋、一包沒開的筷子
        sp = tin("鐵湯匙", 0.1, "#a9a9a6", (0.14, 0.3))
        for i in range(9):
            y = -0.066 + 0.0165 * i
            out += [rod("湯匙柄", (0.13 + g.uniform(0, 0.02), y, 0.05 + g.uniform(0, 0.02)), (0.24, y * 0.8, 0.034 + g.uniform(0, 0.012)), 0.0032, sp, 8), put(blob("湯匙頭", 0.05, 0.034, 0.009, sp, i, 0.02, 18, 6), (0.258, y * 0.8, 0.034 + 0.003 * (i % 3)), 0)]
        return [group("牆上的碗架", solid(out))]
    return stamp(("牆上的碗架", s), f, at, turn)


DO["SET71"]["牆上的碗架"] = rack


@part("備料檯")
def preptable(p, at, turn, k):
    """白鐵備料檯：下層一箱麵、一籃青菜；檯面上一盤撒了粉、分好一份一份的生麵"""
    def f():
        st, g, out = tin("備料檯白鐵", 0.34, "#a2a19b"), random.Random(5), []
        out += [box("備料檯", (0, 0, 0.785), (0.72, 0.5, 0.03), st, r=0.004), box("備料檯", (0, 0.247, 0.84), (0.72, 0.006, 0.09), st, r=0.001), box("備料檯下層", (0, 0, 0.27), (0.67, 0.45, 0.018), st, r=0.003)]
        out += [box("備料檯腳", (sx * 0.33, sy * 0.22, 0.39), (0.03, 0.03, 0.77), st, r=0.002) for sx in (-1, 1) for sy in (-1, 1)] + [lathe("備料檯腳座", [(0, 0), (0.02, 0), (0.021, 0.004), (0.014, 0.012), (0.0135, 0.02), (0, 0.02)], (sx * 0.33, sy * 0.22, 0), M("橡膠黑"), 18) for sx in (-1, 1) for sy in (-1, 1)]
        out += kit.move(ow.carton(0.26, 0.32, 0.26, 12), (-0.16, 0.03, 0.279), 0)
        # 青菜籃：塑膠籃裡一把一把的葉子
        c = plastic("#8f3a32", dirt=0.45)
        out += [put(o, (0.17, 0.02, 0.2795)) for o in traces.pan("菜籃", 0.28, 0.3, 0.12, 0.03, c, c, 0.003)]
        lf, stem = surface("青菜葉", "#3d5e2a", rough=(0.3, 0.5), dirt=0.25, extra=lambda N, v, q: N.mix(N.ramp(N.noise(v, 40, 4), 0.42, 0.66, 0.0, 0.6), q, lin("#6f8d45"))), surface("青菜梗", "#b3bf9a", rough=(0.3, 0.5))
        for i in range(26):
            w1, a, L = Wave(i), g.uniform(-30, 30) + (180 if i % 2 else 0), g.uniform(0.1, 0.15)
            o = things.real(sheet("青菜葉", lambda u, v, w1=w1, L=L: ((u - 0.5) * 0.075 * math.sin(math.pi * min(1, 0.2 + 0.8 * v)) ** 0.8, (v - 0.2) * L, 0.012 * w1(u * 1.6 + v) + 0.03 * v * v + 0.01 * abs(u - 0.5)), 12, 14, lf, 0.0005))
            z = 0.33 + 0.075 * (i / 26)
            out += kit.move([o, rod("青菜梗", (0, -0.022, 0.003), (0, 0.055, 0.008), 0.0052, stem, 10, r2=0.0018)], (0.17 + g.uniform(-0.06, 0.06), 0.02 + g.uniform(-0.035, 0.035), z), a + 90, (g.uniform(-12, 20), g.uniform(-25, 25)))
        # 生麵：白色塑膠盤、一坨一坨
        tray, raw = plastic("#a9a592", dirt=0.35), surface("生麵", "#c6b68c", rough=(0.6, 0.85), dirt=0.2)
        out += [put(o, (-0.02, 0.0, 0.8005)) for o in traces.pan("麵盤", 0.21, 0.36, 0.034, 0.02, tray, tray, 0.002)]
        for i in range(8):
            ns, _ = noodles(40 + i, 0.036, 0.0, 0.017, 46, 0.0012, raw, False)
            out += [put(o, (-0.067 + 0.094 * (i % 2), -0.13 + 0.087 * (i // 2), 0.8045), g.uniform(0, 360)) for o in ns]
        out.append(new("麵粉", [(-0.12, -0.172, 0.8049), (0.08, -0.172, 0.8049), (0.08, 0.172, 0.8049), (-0.12, 0.172, 0.8049)], [(0, 1, 2, 3)], surface("麵粉", "#cfcab8", rough=(0.9, 1.0), alpha=lambda N, v: N.ramp(N.noise(v, 28, 5, 0.7, 0.5), 0.42, 0.66, 0.0, 0.85))))
        return [group("備料檯", solid(out))]
    return stamp("備料檯", f, at, turn)


@part("備料檯上的塑膠袋")
def stripedbag(p, at, turn, k):
    """紅白條紋塑膠袋：裝著東西、袋口沒綁，垮在檯面上"""
    w, d, h = p["size"]

    def f():
        def stripe(N, v, c):
            q = sep(N)
            return N.mix(N.math("GREATER_THAN", N.math("FRACT", N.math("MULTIPLY", N.math("ADD", q[0], N.math("MULTIPLY", N.noise(v, 6, 2), 0.02)), 34.0)), 0.55), c, lin("#94362d"))
        m = surface("紅白塑膠袋", "#c3beb0", rough=(0.2, 0.42), dirt=0.2, soft=0.004, extra=stripe)
        w1, w2 = Wave(31), Wave(32)
        n, rows = 90, []
        for j in range(15):
            t = j / 14
            z = h * (0.02 + 1.5 * t if t < 0.6 else 0.92 + (t - 0.6) * 0.9)
            r = (0.78 + 0.35 * math.sin(math.pi * min(1, t * 1.25)) ** 0.7) * (1 if t < 0.6 else 1 - (t - 0.6) * 1.35)
            am = 0.012 + 0.09 * max(0, t - 0.35)
            row = []
            for i in range(n):
                q = TAU * i / n
                k_ = r * (1 + am * (1 - 2 * abs(math.sin(q * 7 + 3 * w1(t) + 1.7))) + am * 0.7 * w2(q / TAU * 5 + t))
                row.append((w / 2 * 0.9 * k_ * math.cos(q) + 0.05 * max(0, t - 0.6), d / 2 * 0.9 * k_ * math.sin(q), max(0.0006, z + 0.009 * w1(q / TAU * 3 + t))))
            rows.append(row)
        o = loft("備料檯上的塑膠袋", rows, m, cap=(True, False), sharp=60)
        # 袋口兩個提耳，往旁邊垮
        ears = [sheet("塑膠袋提耳", lambda u, v, s=s: (s * (w * 0.2 + 0.04 * v) + (u - 0.5) * 0.045 * (1 - 0.4 * v), 0.01 * math.sin(u * 9 + s) + 0.012 * w1(u + v), h * 1.24 + 0.055 * math.sin(v * 2.4)), 14, 12, m, 0.0002) for s in (-1, 1)]
        return [group("備料檯上的塑膠袋", solid([o] + ears))]
    return stamp("備料檯上的塑膠袋", f, (at[0], at[1], at[2] - h / 2 + 0.0004), turn)


# ---------- 牆上 ----------
def menu_art(w=1500, h=740, seed=5):
    """牆上的菜單：白底、紅色的標題列，一欄一欄直的品名和價錢"""
    g, ink = random.Random(seed), np.zeros((h, w), np.float32)
    red, a = rgb("#8d2f27"), np.ones((h, w, 3)) * rgb("#d0c8b0")
    patch(a, 0, 0, w, h * 0.17, red)
    wh = np.zeros_like(ink)
    for i in range(6):
        kit.glyph(wh, int(w * 0.24 + i * w * 0.095), int(h * 0.03), int(h * 0.11), 9, g)
    a = a * (1 - 0.9 * wh[..., None]) + 0.9 * wh[..., None] * rgb("#d8cfb4")
    n = 13
    for i in range(n):
        x = 30 + i * (w - 60) / n
        if i:
            patch(a, x - 6, h * 0.2, x - 3.6, h * 0.96, rgb("#a5665a"))
        m = g.choice((3, 4, 4, 5))
        column(ink, x + 22, h * 0.225, 62, m, 6, g, 1.13 if m < 5 else 1.02)
        k = np.zeros_like(ink)
        for j in range(2):
            kit.glyph(k, int(x + 28 + j * 25), int(h * 0.80), 30, 4, g)
        a = a * (1 - 0.88 * k[..., None]) + 0.88 * k[..., None] * red
    a = a * (1 - 0.84 * ink[..., None]) + 0.84 * ink[..., None] * rgb("#2b2621")
    # 改過價錢，貼了兩張白貼紙
    for x, y in ((4, 0.79), (9, 0.795)):
        X = 30 + x * (w - 60) / n
        patch(a, X + 14, h * y, X + 90, h * (y + 0.075), rgb("#dcd8c8"))
        k = np.zeros_like(ink)
        for j in range(2):
            kit.glyph(k, int(X + 26 + j * 27), int(h * (y + 0.012)), 32, 4, g)
        a = a * (1 - 0.9 * k[..., None]) + 0.9 * k[..., None] * rgb("#22304f")
    patch(a, 0, h - 9, w, h, red)
    return soften(a, 1)


def aged(name, art, base="#c9c1a8", rough=(0.25, 0.45), k=0.45):
    """印好的板子掛久了：發黃、油煙往下流、上緣積灰"""
    m = inked(name, art, base, rough, 0.35, 0.12)
    if m.get("aged"):
        return m
    m["aged"] = 1
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    N = rooms.Flat(m.node_tree)
    N.uv()
    q = b.inputs["Base Color"]
    c = q.links[0].from_socket
    c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(N.pos, 4.2, 5, 0.66, 0.6), 0.34, 0.72), k), c, lin("#7d5f2c"))
    c = N.mix(N.math("MULTIPLY", run(N, N.pos, 0.02, 0.5, 0.56, 0.74), k * 0.8), c, lin("#5c4320"))
    N.link(c, q)
    return m


@part("牆上的菜單（留白）")
def menu(p, at, turn, k):
    (x, y, z), (t, w, h) = at, p["size"]
    al = surface("菜單鋁框", "#9a988f", rough=(0.35, 0.5), metal=0.9, dirt=0.5)
    out = [card("牆上的菜單（留白）", w - 0.03, h - 0.03, aged("牆上的菜單", menu_art), (x - 0.0065, y, z), -90), box("菜單底板", (x + 0.003, y, z), (0.0165, w - 0.012, h - 0.012), plastic("#a79f87", dirt=0.4), r=0.001)]
    out += [box("菜單框", (x - 0.002, y, z + s * (h / 2 - 0.009)), (0.022, w, 0.018), al, r=0.002) for s in (-1, 1)] + [box("菜單框", (x - 0.002, y + s * (w / 2 - 0.009), z), (0.0218, 0.018, h - 0.037), al, r=0.002) for s in (-1, 1)]
    return out


def strip_art(seed):
    def f(w=150, h=600):
        g, ink = random.Random(seed), np.zeros((h, w), np.float32)
        a = np.ones((h, w, 3)) * rgb(("#94332a", "#8a2e28", "#9a4436")[seed % 3])
        n = (4, 3, 5)[seed % 3]
        column(ink, 34, 40, 84, n, 11, g, 1.14 if n < 5 else 1.0)
        for i in range(2):
            kit.glyph(ink, 34 + i * 42, 520, 40, 6, g)
        return soften(a * (1 - 0.88 * ink[..., None]) + 0.88 * ink[..., None] * rgb("#1d1715"), 1)
    return f


@part("加賣的紅紙條")
def redslip(p, at, turn, k):
    """手寫的紅紙條：褪成橘紅色、上面兩截發黃的膠帶、下緣翹起來"""
    (x, y, z), (t, w, h) = at, p["size"]
    k = 0 if y > 3 else 1 if y > 1.4 else 2                        # 三張寫的不一樣

    def f():
        m = inked(f"紅紙條{k}", strip_art(k + 1), "#d0c8b6", (0.55, 0.75), 0.3)
        w1 = Wave(k + 41)
        o = things.real(sheet("加賣的紅紙條", lambda u, v: ((u - 0.5) * w, -0.001 - 0.0016 * (1 + w1(u + v * 1.4)) - 0.02 * max(0, 0.22 - v) ** 1.6 * (1 + 0.6 * u), (v - 0.5) * h), 10, 26, m, 0.00015))
        tp = surface("發黃膠帶", "#a88f56", rough=(0.15, 0.35), coat=0.2, dirt=0.3, alpha=lambda N, v: N.ramp(N.noise(v, 30, 3), 0.3, 0.6, 0.55, 0.8))
        return fuse("加賣的紅紙條", [o] + [put(box("膠帶", (0, 0, 0), (0.05, 0.0004, 0.018), tp, r=0), (s * w * 0.36, -0.0052, h / 2 - 0.006), 0, (0, s * 35)) for s in (-1, 1)])
    return stamp(("紅紙條", k), f, (1.7498, y, z), -90, tilt=(0, (1.2, -1.6, 0.8)[k % 3]))


def calendar_art(w=380, h=520):
    """月曆：上面一張褪色的山水照片，下面一格一格的日期，星期天是紅的"""
    g, r = random.Random(2), np.random.default_rng(2)
    a = np.ones((h, w, 3)) * rgb("#d3cdb9")
    top = int(h * 0.42)
    Y = np.linspace(0, 1, top)[:, None, None]
    a[:top] = rgb("#a9b7bb") * (1 - Y) + rgb("#c3c0aa") * Y
    X = np.arange(w)
    for i, (c, b, s) in enumerate((("#7f959b", 0.42, 5), ("#5f7a78", 0.58, 8), ("#46604f", 0.74, 11), ("#33483a", 0.9, 15))):
        y = top * b - sum(top * 0.12 / (j + 1) * np.sin(X / w * (j + 1) * s * 0.55 + r.uniform(0, 6)) for j in range(4))
        for x in range(w):
            a[int(max(0, y[x])):top, x] = rgb(c)
    patch(a, 0, top, w, top + 34, rgb("#8d2f27"))
    red, ink = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    cw, ch = (w - 24) / 7, (h - top - 50) / 5
    for d in range(31):
        i = d + 2
        x, y = 12 + (i % 7) * cw, top + 44 + (i // 7) * ch
        t = red if i % 7 == 0 else ink
        for q in range(1 if d < 9 else 2):
            kit.glyph(t, int(x + 8 + q * 13), int(y + 2), 19, 3, g)
        for q in range(2):
            kit.glyph(ink, int(x + 9 + q * 10), int(y + 26), 9, 1, g)
    for t, c in ((red, "#93322a"), (ink, "#2f2b27")):
        a = a * (1 - 0.85 * t[..., None]) + 0.85 * t[..., None] * rgb(c)
    return soften(a, 1)


@part("牆上的月曆（留白）")
def calendar(p, at, turn, k):
    w, h = p["size"][1], p["size"][2]

    def f():
        m, w1 = inked("牆上的月曆", calendar_art, "#cfc7b0", (0.35, 0.55), 0.3, 0.1), Wave(17)
        out = [things.real(sheet("牆上的月曆（留白）", lambda u, v: ((u - 0.5) * w, -0.0045 - 0.0012 * (1 + w1(u + v)) - 0.03 * max(0, 0.3 - v) ** 2 * (0.6 + u), (v - 0.5) * h), 14, 20, m, 0.00015))]
        out += [box("月曆後面幾張", (0, -0.0021, 0.002), (w - 0.004, 0.0034, h - 0.012), desk.paper(None, "#c4bda6", 3), r=0), box("月曆夾條", (0, -0.0052, h / 2 - 0.006), (w + 0.004, 0.0085, 0.016), surface("月曆夾條", "#8d8b83", rough=(0.3, 0.5), metal=0.8, dirt=0.4), r=0.002)]
        out += [tube("月曆掛線", [(-0.05, -0.004, h / 2), (0, -0.007, h / 2 + 0.028), (0.05, -0.004, h / 2)], 0.0008, M("灰線")), lathe("牆上釘子", [(0, 0), (0.0035, 0), (0.0035, 0.001), (0.0013, 0.0015), (0.0013, 0.026), (0, 0.026)], (0, -0.0155, h / 2 + 0.03), M("鏽鐵"), 12, tilt=(-90, 0))]
        return fuse("牆上的月曆（留白）", solid(out))
    return stamp("牆上的月曆", f, (-1.7412, at[1], at[2]), 90, tilt=(0, -1.1))


def licence_art(tall):
    def f():
        w, h = (300, 400) if tall else (400, 300)
        g, ink = random.Random(3 + tall), np.zeros((h, w), np.float32)
        a = np.ones((h, w, 3)) * rgb("#cfcab4" if tall else "#c8cdb8")
        for i, c in ((10, "#7f8f6a"), (16, "#a39a6e")):
            for x0, y0, x1, y1 in ((i, i, w - i, i + 3), (i, h - i - 3, w - i, h - i), (i, i, i + 3, h - i), (w - i - 3, i, w - i, h - i)):
                patch(a, x0, y0, x1, y1, rgb(c))
        n = 6
        for i in range(n):
            kit.glyph(ink, int(w / 2 - n * 15 + i * 30), 34, 25, 3, g)
        for r in range(6 if tall else 4):
            y = 84 + r * 38
            for i in range(g.randint(3, 5)):
                kit.glyph(ink, 38 + i * 19, y, 16, 2, g)
            for i in range(g.randint(4, 7)):
                kit.glyph(ink, int(w * 0.45) + i * 17, y, 15, 2, g)
        a = a * (1 - 0.8 * ink[..., None]) + 0.8 * ink[..., None] * rgb("#37332c")
        x0, y0, s = w - 112, h - 110, 62                           # 右下角一個紅色的方印
        for r in ((x0, y0, x0 + s, y0 + 5), (x0, y0 + s - 5, x0 + s, y0 + s), (x0, y0, x0 + 5, y0 + s), (x0 + s - 5, y0, x0 + s, y0 + s)):
            patch(a, *r, rgb("#b0594a"))
        st = np.zeros((h, w), np.float32)
        for i in range(4):
            kit.glyph(st, x0 + 9 + 23 * (i % 2), y0 + 9 + 23 * (i // 2), 21, 3, g)
        a = a * (1 - 0.8 * st[..., None]) + 0.8 * st[..., None] * rgb("#b0594a")
        return soften(a, 1)
    return f


@part("執照的框（留白）")
def licence(p, at, turn, k):
    w, h = p["size"][1], p["size"][2]
    k = int(h > w)

    def f():
        fr, out = surface(f"執照框{k}", ("#5b4028", "#8f8a7b")[k % 2], "ash_veneer" if k % 2 == 0 else "Plastic004", 0.3, keep=0.25, rough=(0.3, 0.5), dirt=0.45), []
        out += [card("執照（留白）", w - 0.036, h - 0.036, aged(f"執照{k}", licence_art(h > w), "#cdc6af", (0.3, 0.5), 0.3), (0, -0.0095, 0)), box("執照背板", (0, -0.004, 0), (w - 0.01, 0.008, h - 0.01), M("紙箱"), r=0)]
        out += [box("執照框", (0, -0.0095, s * (h / 2 - 0.01)), (w, 0.019, 0.02), fr, r=0.003) for s in (-1, 1)] + [box("執照框", (s * (w / 2 - 0.01), -0.0095, 0), (0.02, 0.0188, h - 0.041), fr, r=0.003) for s in (-1, 1)]
        out.append(new("執照玻璃", [(-w / 2 + 0.02, -0.0125, -h / 2 + 0.02), (w / 2 - 0.02, -0.0125, -h / 2 + 0.02), (w / 2 - 0.02, -0.0125, h / 2 - 0.02), (-w / 2 + 0.02, -0.0125, h / 2 - 0.02)], [(0, 1, 2, 3)], rooms.glass("執照玻璃", 0.12)))
        return fuse("執照的框（留白）", solid(out))
    return stamp(("執照的框", k), f, (-1.7497, at[1], at[2]), 90, tilt=(0, (0.9, -1.4)[k % 2]))


def news_art(w=940, h=530):
    """電視在播新聞：藍色的攝影棚背景、下面一條標題框，沒有人、沒有字，糊糊的"""
    g = np.random.default_rng(6)
    Y, X = np.mgrid[0:h, 0:w].astype(float)
    a = np.ones((h, w, 3)) * rgb("#1f3a5c") * (0.7 + 0.6 * np.exp(-(((X - w * 0.6) / (w * 0.4)) ** 2 + ((Y - h * 0.35) / (h * 0.5)) ** 2)))[..., None]
    for x in np.linspace(0.04, 0.96, 9):
        patch(a, w * x - 3, 0, w * x + 3, h * 0.72, rgb("#4f7ba0"))
    patch(a, w * 0.56, h * 0.12, w * 0.92, h * 0.56, rgb("#7a93a3"))
    patch(a, w * 0.58, h * 0.15, w * 0.90, h * 0.53, rgb("#5e6f63"))
    for i in range(7):
        patch(a, w * (0.59 + 0.044 * i), h * (0.24 + 0.1 * g.random()), w * (0.62 + 0.044 * i), h * 0.53, rgb(("#8d8676", "#6d7f8c", "#a39275")[i % 3]))
    patch(a, 0, h * 0.62, w * 0.5, h * 0.74, rgb("#8d9aa3"))
    patch(a, 0, h * 0.72, w * 0.5, h * 0.76, rgb("#3d4d5c"))
    patch(a, w * 0.04, h * 0.77, w * 0.96, h * 0.90, rgb("#b9bdbb"))
    patch(a, w * 0.04, h * 0.77, w * 0.16, h * 0.90, rgb("#96352c"))
    patch(a, 0, h * 0.925, w, h, rgb("#24344b"))
    patch(a, w * 0.03, h * 0.04, w * 0.11, h * 0.11, rgb("#96352c"))
    r = random.Random(4)
    ink = np.zeros((h, w), np.float32)
    for i in range(11):
        kit.glyph(ink, int(w * 0.19 + i * 62), int(h * 0.795), 48, 6, r)
    for i in range(24):
        kit.glyph(ink, int(w * 0.03 + i * 36), int(h * 0.943), 24, 3, r)
    a = np.where(ink[..., None] > 0.5, np.where(Y[..., None] > h * 0.91, 0.75, 0.13), a)
    return soften(a, 4)


@part("牆上電視")
def tv(p, at, turn, k):
    """舊電視：架在牆上往下斜，螢幕反光、邊框積灰，線垂下來走到插座"""
    def f():
        b = plastic("#1c1b1a", dirt=0.45)
        s = litscreen("小吃店電視畫面", news_art, on(p.get("on", []), 2.1))
        out = [slab("牆上電視", (0, 0, 0), (0.98, 0.05, 0.57), b, 0.014, 0.004, face="y"), card("電視畫面（留白）", 0.93, 0.515, s, (0, -0.026, 0.008)), box("電視壁掛", (0, 0.034, 0), (0.3, 0.024, 0.22), M("鐵灰"), r=0.003)]
        return fuse("牆上電視", out)
    return stamp("小吃店電視", f, at, turn, tilt=(6, 0))


@part("監視器")
def domecam(p, at, turn, k):
    out = bank.dome(p, at, turn, k)
    for o in out:
        o.location.z += 3.048 - 2.838
    return out


@part("配電箱")
def fusebox(p, at, turn, k):
    """老配電箱：灰鐵門關不緊、鏽從角落長出來，兩支明管往上"""
    def f():
        a = surface("老電箱漆", "#7f8078", rough=(0.4, 0.6), dirt=0.45, spots=0.5, scratch=("Scratches002", 0.5, 0.4), extra=greasy(0.6))
        out = [box("配電箱", (0, 0.004, 0), (0.36, 0.088, 0.5), a, r=0.004), *kit.move([slab("配電箱門", (0.165, -0.004, 0), (0.33, 0.009, 0.47), a, 0.006, 0.0025, face="y")], (-0.165, -0.041, 0), -3.2), slab("配電箱把手", (0.13, -0.066, 0.0), (0.022, 0.008, 0.07), M("黑塑膠"), 0.008, 0.003, face="y")]
        out += [rod("配電箱鉸鏈", (-0.168, -0.044, z - 0.025), (-0.168, -0.044, z + 0.025), 0.004, M("鏽鐵"), 12) for z in (-0.17, 0.17)]
        return [group("配電箱", out)]
    y, z = at[1], at[2]
    return stamp("配電箱", f, at, turn) + traces.conduit([(-1.748, y - 0.08, z + 0.25), (-1.748, y - 0.08, 3.046)], (1, 0), color="#8d8873") + traces.conduit([(-1.748, y + 0.06, z + 0.25), (-1.748, y + 0.06, 3.046)], (1, 0), r=0.0135, color="#8d8873")


@part("天花板的樑")
def beam(p, at, turn, k):
    w, d, h = p["size"]
    return [box("天花板的樑", (at[0], at[1], 3.05 - h / 2 + 0.001), (w, d, h), kit.MATS["小吃店天花板"], r=0.004)]


@part("燈管")
def tubes(p, at, turn, k):
    """每支都是不同時候換的，顏色不一樣：前面最白，後面那支舊了發黃，廁所那支發綠"""
    n = p["name"]
    kk, w = {"燈管（前面）": (6100, 25.0), "燈管（中間）": (5100, 27.0), "燈管（後面）": (4300, 21.0), "燈管（廁所）": (5600, 15.0)}[n]
    return rooms.tube_lamp(at, turn, p.get("on", []), k=kk, twin=False, hood=False, name="燈管", power=w)


# ---------- 後面：洗碗的地方 ----------
def limed(N, v, c):
    """水槽：水垢白白一片、排水孔旁邊一圈褐色"""
    c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 7.0, 5, 0.68, 0.8), 0.46, 0.7), 0.5), c, lin("#8d8a7c"))
    return N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 21.0, 5, 0.7, 0.6), 0.54, 0.7), 0.45), c, lin("#5d4c2f"))


@part("不鏽鋼水槽")
def sink(p, at, turn, k):
    """雙槽白鐵水槽：一邊泡著碗盤，另一邊堆著洗好的；水龍頭從牆上伸出來，接了一段紅色軟管"""
    def f():
        st, g, out = tin("水槽白鐵", 0.24, "#9f9f99", (0.2, 0.42)), random.Random(8), []
        inn = surface("水槽裡面", "#8f8f88", rough=(0.22, 0.45), metal=1.0, dirt=0.3, scratch=("Scratches002", 0.2, 0.5), extra=limed)
        W, D, z1 = 1.22, 0.55, 0.825
        for s in (-1, 1):                                          # 兩個槽：往下 24 公分，圓角
            x, y, w, d = s * 0.29, -0.02, 0.5, 0.4
            rr = lambda a, b, c, z, x=x, y=y: [(x + px, y + py, z) for px, py, _ in traces.rr(a, b, c, 0)]
            out.append(loft("水槽", [rr(w, d, 0.05, z1), rr(w - 0.006, d - 0.006, 0.05, z1 - 0.004), rr(w - 0.012, d - 0.012, 0.05, z1 - 0.2), rr(w - 0.05, d - 0.05, 0.06, z1 - 0.232), rr(0.1, 0.1, 0.049, z1 - 0.24)], inn, cap=(False, True), sharp=70))
            out += [lathe("水槽排水孔", [(0, 0.0005), (0.03, 0.0005), (0.036, 0.002), (0.04, 0.0)], (x, y, z1 - 0.2395), M("舊鍍鉻"), 30)] + [lathe("水槽排水孔", [(0, 0), (0.0032, 0)], (x + 0.018 * math.cos(q), y + 0.018 * math.sin(q), z1 - 0.2388), M("亮黑"), 10) for q in np.linspace(0, TAU, 7, endpoint=False)]
        # 檯面：兩個洞的平板（一圈一圈連起來），四邊往下折
        rim_ = lambda x, a, b, c: [(x + px, -0.02 + py) for px, py, _ in traces.rr(a, b, c, 0)]
        for s in (-1, 1):
            hole_ = rim_(s * 0.29, 0.5, 0.4, 0.05)
            n = len(hole_)
            x0, x1 = (-W / 2, 0.0) if s < 0 else (0.0, W / 2)
            edge = []
            for px, py in hole_:                                  # 洞邊的點往外推到這半邊的長方形上
                dx, dy = px - s * 0.29, py + 0.02
                k_ = min(((x1 - s * 0.29) / dx if dx > 1e-9 else (x0 - s * 0.29) / dx if dx < -1e-9 else 9e9), ((D / 2 + 0.02) / dy if dy > 1e-9 else (-D / 2 + 0.02) / dy if dy < -1e-9 else 9e9))
                edge.append((s * 0.29 + dx * k_, -0.02 + dy * k_))
            V = [(a, b, z1) for a, b in hole_] + [(a, b, z1) for a, b in edge]
            F = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
            o = new("水槽檯面", V, F, st)
            out.append(o)
            for i in range(n):                                     # 轉角：前一點在直的邊、後一點在橫的邊，中間補一個三角形
                (ax, ay), (bx, by) = edge[i], edge[(i + 1) % n]
                if abs(ax - bx) > 1e-6 and abs(ay - by) > 1e-6:
                    c_ = (ax, by) if min(abs(ax - x0), abs(ax - x1)) < 1e-6 else (bx, ay)
                    out.append(new("水槽檯面", [(ax, ay, z1), (*c_, z1), (bx, by, z1)], [(0, 1, 2)], st))
        out += [box("水槽邊", (0, -D / 2 + 0.001, z1 - 0.0195), (W, 0.003, 0.04), st, r=0.001)] + [box("水槽邊", (s * (W / 2 - 0.0015), 0, z1 - 0.0195), (0.003, D - 0.004, 0.0398), st, r=0.001) for s in (-1, 1)]
        out += [box("水槽背板", (0, 0.266, 0.902), (W, 0.006, 0.156), st, r=0.001), box("水槽背板", (0, 0.2695, 0.9812), (W + 0.002, 0.015, 0.004), st, r=0.001)]
        out += [rod("水槽腳", (sx * 0.56, sy * 0.22, 0.0), (sx * 0.56, sy * 0.22, 0.8), 0.0165, st, 20) for sx in (-1, 1) for sy in (-1, 1)] + [rod("水槽橫桿", (-0.56, sy * 0.22, 0.17), (0.56, sy * 0.22, 0.17), 0.009, st, 14) for sy in (-1, 1)]
        pv = surface("水管灰", "#8d8f8a", rough=(0.4, 0.6), dirt=0.6)
        out += [rod("水槽排水管", (s * 0.29, -0.02, 0.585), (s * 0.29, -0.02, 0.2 if s < 0 else 0.33), 0.021, pv, 22) for s in (-1, 1)] + [desk.bent("水槽排水管", [(0.29, -0.02, 0.34), (0.29, -0.02, 0.28), (-0.27, -0.02, 0.24)], 0.02, pv, 0.03), desk.bent("水槽排水管", [(-0.29, -0.02, 0.22), (-0.29, -0.02, 0.05), (-0.29, 0.2, 0.03)], 0.021, pv, 0.04)]
        # 水龍頭：從牆上的明管接出來
        k_ = M("舊鍍鉻")
        out += [rod("水龍頭水管", (0, 0.2795, 0.88), (0, 0.2795, 1.16), 0.0104, pv, 16), lathe("水龍頭", [(0, 0), (0.017, 0), (0.017, 0.03), (0.012, 0.034), (0.012, 0.05), (0, 0.05)], (0, 0.276, 1.16), k_, 20, tilt=(90, 0)), tube("水龍頭", [(0, 0.225, 1.16), (0, 0.13, 1.168), (0, 0.06, 1.164), (0, 0.04, 1.146), (0, 0.038, 1.125)], 0.0098, k_), rod("水龍頭把", (0, 0.226, 1.165), (0, 0.226, 1.19), 0.006, k_, 14)]
        out += [box("水龍頭把", (0, 0.226, 1.194), (0.062, 0.012, 0.009), k_, 14, r=0.003), tube("水龍頭軟管", [(0, 0.038, 1.14), (0.002, 0.037, 1.08), (0.012, 0.03, 1.0), (0.026, 0.02, 0.94)], 0.0115, plastic("#8f3a32", dirt=0.4))]
        # 左邊泡著碗盤（灰白色的泡沫水），右邊洗好的碗反扣
        water = surface("洗碗水", "#7b7664", rough=(0.03, 0.12), dirt=0.4, coat=0.3)
        out.append(new("洗碗水", [(-0.53, -0.21, 0.72), (-0.05, -0.21, 0.72), (-0.05, 0.17, 0.72), (-0.53, 0.17, 0.72)], [(0, 1, 2, 3)], water))
        out += kit.move(suds(0.225, 0.175, 420, 3, 0.012, (-0.27, -0.03)), (-0.27, -0.03, 0.72))
        for i, (x, y, z, t, a, b) in enumerate(((-0.42, -0.1, 0.688, 20, 24, 10), (-0.2, 0.05, 0.692, 70, -30, 14), (-0.36, 0.08, 0.684, 130, 18, -26))):
            out += kit.move(bowl(1.0), (x, y, z), t, (a, b))
        out += kit.move(dish(0.1), (-0.15, -0.12, 0.7), 40, (38, 12))
        for i in range(7):
            out += kit.move(bowl(1.0, ("#4a6a82", "#7d3a30")[i % 2]), (0.17 + 0.12 * (i % 3) + g.uniform(-0.01, 0.01), -0.12 + 0.13 * (i // 3) + g.uniform(-0.01, 0.01), 0.664 + 0.03 * (i // 3 == 2)), g.uniform(0, 360), (180 + g.uniform(-9, 9), g.uniform(-9, 9)))
        # 檯面上：洗碗精、鋼刷、泡爛的海綿
        out += kit.move(things.pump("#7d8f3f", 0.2), (0.0, 0.2, z1 + 0.0002), 25) + kit.move(things.sponge("#a08a3a"), (0.0, -0.2, z1 + 0.0002), 12)
        out.append(put(blob("鋼刷", 0.075, 0.06, 0.026, surface("鋼刷", "#83817a", rough=(0.35, 0.55), metal=1, dirt=0.4, grain=0.9, bump=0.003), 14, 0.2), (0.0, -0.1, z1 + 0.0002), 30))
        return [group("不鏽鋼水槽", solid(out))]
    return stamp("不鏽鋼水槽", f, at, turn)


def suds(rx, ry, n, seed, h, at=(0, 0)):
    """洗碗水上的泡沫：薄薄一層，厚的地方白、邊邊破成網子，再加幾顆透明的大泡泡。做成一顆一顆的會像倒了一盆小石頭，做成一塊一塊的會像保麗龍。
    at 是這盆水的中間在哪（跟之後併成一個的那個東西同一套座標）"""
    g, V, F = np.random.default_rng(seed), [], []

    def lace(N, _):
        o, q = N.add("ShaderNodeTexCoord").outputs["Object"], N.add("ShaderNodeSeparateXYZ")
        N.link(o, q.inputs[0])
        x, y = N.math("DIVIDE", N.math("SUBTRACT", q.outputs[0], at[0]), rx), N.math("DIVIDE", N.math("SUBTRACT", q.outputs[1], at[1]), ry)
        d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", x, x), N.math("MULTIPLY", y, y)))
        m = N.math("ADD", N.math("ADD", N.noise(o, 11.0, 2, 0.5, 0.9), N.math("MULTIPLY", N.math("SUBTRACT", N.noise(o, 60.0, 3, 0.6, 0.5), 0.5), 0.22)), N.ramp(d, 0.7, 1.0, 0.0, -0.4))
        cov, net = N.ramp(m, 0.43, 0.62), []
        for k, w in ((170.0, 0.13), (420.0, 0.2)):
            t = N.add("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", i_Scale=k)
            N.link(o, t.inputs["Vector"])
            net.append(N.ramp(t.outputs["Distance"], w * 0.35, w, 1.0, 0.0))
        thin = N.math("MULTIPLY", N.math("MAXIMUM", net[0], N.math("MULTIPLY", net[1], 0.6)), N.ramp(cov, 0.0, 0.4))
        return N.math("MAXIMUM", N.math("MULTIPLY", thin, 0.62), N.math("MULTIPLY", N.ramp(cov, 0.35, 1.0), N.math("ADD", 0.72, N.math("MULTIPLY", net[1], 0.23))))
    foam = surface(f"洗碗水的泡沫 {seed} {at}", "#c4c1b5", rough=(0.4, 0.6), dirt=0.2, grain=0.6, bump=0.0008, alpha=lace)
    out = [lathe("洗碗水的泡沫", [(1.0, 0), (0.5, 0.0001), (0, 0.0001)], (0, 0, 0.0009), foam, 48)]
    out[0].scale = (rx, ry, 1)
    for _ in range(n // 9):                                        # 透明的大泡泡，一小群一小群
        if not _ % 6:
            a, k = g.uniform(0, TAU), math.sqrt(g.random()) * 0.8
        r = h * (0.1 + 0.4 * g.random() ** 2.2)
        x, y, b = rx * k * math.cos(a) + g.normal(0, h * 0.9), ry * k * math.sin(a) + g.normal(0, h * 0.9), len(V)
        if (x / rx) ** 2 + (y / ry) ** 2 > 0.94:
            continue
        for j in range(5):
            q = j * math.pi / 2 / 5
            V += [(x + r * math.cos(q) * math.cos(TAU * i / 14), y + r * math.cos(q) * math.sin(TAU * i / 14), r * math.sin(q) * 0.85 + 0.0006) for i in range(14)]
        V.append((x, y, r * 0.85 + 0.0006))
        F += [(b + j * 14 + i, b + j * 14 + (i + 1) % 14, b + (j + 1) * 14 + (i + 1) % 14, b + (j + 1) * 14 + i) for j in range(4) for i in range(14)] + [(b + 56 + i, b + 56 + (i + 1) % 14, b + 70) for i in range(14)]
    return out + [new("洗碗水的大泡泡", V, F, things.drops("洗碗水的大泡泡", 0.96), True, sharp=180)]


@part("光溜溜的燈泡")
def barebulb(p, at, turn, k):
    """一顆省電燈泡直接鎖在瓷燈座上，電線沿著牆往上"""
    x, y, z = at
    wall = -1.75 if x < 0 else 1.75
    s = 1 if x < 0 else -1                                         # 從牆往屋裡的方向
    on_ = p.get("on", [])
    por, st, out = surface("瓷燈座", "#a8a18c", rough=(0.25, 0.45), dirt=0.6), M("舊鍍鉻"), []
    b = wall + s * 0.0005
    out += [slab("燈座木板", (wall + s * 0.007, y, z + 0.03), (0.013, 0.09, 0.12), surface("燈座木板", "#5d4a33", "ash_veneer", 0.2, keep=0.3, rough=(0.5, 0.7), dirt=0.6), 0.004, 0.002, face="x")]
    if abs(x - wall) > 0.08:
        out.append(desk.bent("燈座鐵臂", [(wall + s * 0.012, y, z + 0.055), (x, y, z + 0.055), (x, y, z + 0.024)], 0.006, M("鏽鐵"), 0.02))
    else:
        out.append(rod("燈座鐵臂", (wall + s * 0.012, y, z + 0.02), (x, y, z + 0.02), 0.008, por, 16))
    out += [lathe("瓷燈座", [(0, 0.03), (0.012, 0.03), (0.0205, 0.022), (0.0225, 0.0), (0.0215, -0.028), (0.0165, -0.03), (0, -0.03)], (x, y, z), por, 30), lathe("燈泡座", [(0, -0.026), (0.0132, -0.026), (0.0132, -0.044), (0.0155, -0.047), (0, -0.047)], (x, y, z), st, 24)]
    name, kk, w = ("水槽的燈泡", 3700, {"L2": 34.0, "L3": 30.0}) if x < 0 else ("廁所的燈泡", 2700, {"L3": 26.0})
    g = lit(name, kelvin(kk), {l: w[l] for l in on_})
    out += [lathe("光溜溜的燈泡", [(0.0135, -0.046), (0.0165, -0.053), (0.026, -0.069), (0.0305, -0.083), (0.0285, -0.098), (0.018, -0.111), (0, -0.1155)], (x, y, z), g, 30)]
    top = 3.046
    out += [kit.cable("燈泡電線", [(wall + s * 0.0045, y, z + 0.09), (wall + s * 0.004, y + 0.012, z + 0.35), (wall + s * 0.004, y - 0.008, (z + top) / 2 + 0.1), (wall + s * 0.004, y + 0.004, top)], 0.003, M("白線"), None, 0.002, 60, 5)]
    out += [box("電線夾", (wall + s * 0.004, y + 0.002, q), (0.008, 0.016, 0.006), M("黃白塑膠"), r=0.002) for q in (z + 0.3, z + 0.62)]
    return out


@part("大洗碗盆")
def tub(p, at, turn, k):
    """地上的大塑膠盆：灰灰的泡沫水裡泡著一堆碗"""
    c = p.get("color", "#9c3a30")

    def f():
        g, m = random.Random(4), plastic(c, dirt=0.45, low=0.35)
        out = [lathe("大洗碗盆", [(0, 0.006), (0.2, 0.004), (0.205, 0), (0.215, 0.004), (0.262, 0.178), (0.276, 0.184), (0.28, 0.19), (0.279, 0.196), (0.27, 0.199), (0.259, 0.196), (0.254, 0.182), (0.21, 0.012), (0, 0.01)], (0, 0, 0), m, 72)]
        z = 0.1                                                    # 水不要太滿：碗泡到只剩一角會像一堆碎片，要看得出是整個碗
        out.append(lathe("洗碗水", [(0.2322, z - 0.0002), (0.1, z), (0, z)], (0, 0, 0), surface("洗碗水", "#7b7664"), 56))
        out += kit.move(suds(0.215, 0.215, 760, 9, 0.013), (0, 0, z))
        out += kit.move(stackbowls(5, 1.0, 14, "#7d3a30"), (-0.085, -0.055, 0.021), 40, (9, -7))
        out += kit.move(bowl(1.0, "#4a6a82"), (0.1, -0.06, 0.05), 200, (27, 9))
        out += kit.move(suds(0.05, 0.05, 90, 5, 0.012, (-0.088, -0.05)), (-0.088, -0.05, 0.132))
        for i in range(3):                                         # 三個盤子靠著盆邊站著
            out += kit.move(dish(0.1), (0.074 - 0.006 * i, 0.158 - 0.015 * i, 0.1 - 0.002 * i), -24 + 5 * i, (57 - 3 * i, 2 * i - 2))
        out += sticks([((-0.17, -0.12, 0.225), (-0.055, -0.03, 0.128)), ((-0.155, -0.14, 0.219), (-0.06, -0.022, 0.129)), ((-0.018, -0.15, 0.22), (-0.1, -0.03, 0.128))])
        return [group("大洗碗盆", solid(out))]
    return stamp(("大洗碗盆", c), f, at, turn)


@part("沙拉油桶")
def oilcan(p, at, turn, k):
    """十八公升的鐵皮油桶：凹了、鏽了，標籤留白，油流下來黏著灰"""
    s = p.get("seed", 1)

    def f():
        w, h = 0.233, 0.348
        def label(N, v, c):
            q = sep(N)
            z = N.math("MULTIPLY", N.math("GREATER_THAN", q[2], 0.07), N.math("LESS_THAN", q[2], 0.28))
            c = N.mix(z, c, lin(("#a48f3f", "#9a6a35", "#8f8a5a")[s % 3]))
            c = N.mix(N.math("MULTIPLY", N.math("GREATER_THAN", q[2], 0.2), N.math("LESS_THAN", q[2], 0.235)), c, lin("#7f3a2c"))
            c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 7.5, 5, 0.7, 0.7), 0.54, 0.66), 0.85), c, lin("#5f3a20"))
            return N.mix(N.math("MULTIPLY", run(N, v, 0.02, 0.3, 0.52, 0.68), 0.6), c, lin("#4b3517"))
        m = surface(f"油桶鐵皮{s}", "#8f8d84", rough=(0.25, 0.5), metal=0.55, dirt=0.35, scratch=("Scratches002", 0.3, 0.45), extra=label)
        w1 = Wave(s + 60)
        ring = lambda z, c: [(x * (1 + c * w1(i / 40 + z * 2)), y * (1 + c * w1(i / 40 + 0.4 + z * 2)), z) for i, (x, y, _) in enumerate(traces.rr(w, w, 0.022, 0))]
        out = [loft("沙拉油桶", [ring(0.004, 0.0)] + [ring(z, 0.02) for z in np.linspace(0.02, h - 0.02, 9)] + [ring(h - 0.004, 0.0)], m, cap=(True, False), sharp=50)]
        st = surface("油桶蓋", "#83817a", rough=(0.3, 0.5), metal=0.9, dirt=0.6, spots=0.6)
        out += [loft("油桶邊", [[(x, y, z) for x, y, _ in traces.rr(w + d, w + d, 0.024, 0)] for d, z in ((0.004, z0), (0.006, z0 + 0.003), (0.004, z0 + 0.007), (-0.004, z0 + 0.007))], st, cap=(False, False), sharp=50) for z0 in (0.0, h - 0.007)]
        out += [slab("油桶蓋", (0, 0, h - 0.0065), (w - 0.004, w - 0.004, 0.003), st, 0.02, 0.0008), lathe("油桶口", [(0, 0.012), (0.018, 0.012), (0.02, 0.01), (0.02, 0.0)], (-0.07, -0.07, h - 0.005), plastic("#8f3a32", dirt=0.4), 24)]
        out += [desk.bent("油桶提把", [(0.0, -0.045, h - 0.006), (0.0, -0.045, h - 0.001), (0.0, 0.045, h - 0.001), (0.0, 0.045, h - 0.006)], 0.0024, st, 0.004)]
        return [group("沙拉油桶", solid(out))]
    return stamp(("沙拉油桶", s), f, at, turn)


@part("飲料冰箱")
def fridge(p, at, turn, k):
    """玻璃門飲料冰箱：上面燈箱留白，門上貼了幾張貼紙、玻璃起霧，裡面瓶瓶罐罐排得不滿"""
    on_ = p.get("on", [])

    def f():
        g = random.Random(15)
        wh = surface("冰箱白漆", "#b5b1a3", rough=(0.3, 0.5), dirt=0.4, spots=0.35, scratch=("Scratches002", 0.5, 0.35), extra=greasy(0.4))
        inn, fr = surface("冰箱裡面", "#bfc3bf", rough=(0.35, 0.5), dirt=0.2), surface("冰箱門框", "#6d6f6c", rough=(0.35, 0.55), metal=0.6, dirt=0.4)
        out = [box("飲料冰箱", (s * 0.29, 0.02, 0.9522), (0.02, 0.54, 1.8644), wh, r=0.003) for s in (-1, 1)] + [box("飲料冰箱", (0, 0.2815, 0.9522), (0.56, 0.016, 1.8644), wh, r=0.002), box("飲料冰箱", (0, 0.02, 1.892), (0.6, 0.54, 0.016), wh, r=0.003), box("飲料冰箱", (0, 0.02, 0.09), (0.56, 0.52, 0.14), wh, r=0.002), box("冰箱隔板", (0, 0.02, 1.6), (0.56, 0.5, 0.03), inn, r=0)]
        out += [box("冰箱裡面", (0, 0.2715, 0.88), (0.555, 0.004, 1.42), inn, r=0)] + [box("冰箱裡面", (s * 0.2785, 0.02, 0.88), (0.0025, 0.5, 1.42), inn, r=0) for s in (-1, 1)]
        out += [box("冰箱散熱縫", (0, -0.2525, 0.05 + 0.02 * i), (0.5, 0.004, 0.008), M("黑塑膠"), r=0.001) for i in range(4)] + [box("冰箱腳", (sx * 0.24, sy * 0.2, 0.01), (0.05, 0.05, 0.02), M("橡膠黑"), r=0.002) for sx in (-1, 1) for sy in (-1, 1)]
        # 裡面的燈：右邊直的一條
        out += [box("冰箱燈", (0.262, -0.215, 0.88), (0.014, 0.012, 1.3), lit("冰箱燈", kelvin(6300), {l: 13.0 for l in on_}), r=0)]
        wire = surface("冰箱層架", "#a3a6a3", rough=(0.35, 0.5), dirt=0.3)
        can = lambda c, b: [lathe("罐子", [(0, 0.004), (0.022, 0.0), (0.026, 0.002), (0.033, 0.012), (0.033, 0.106), (0.028, 0.118), (0.0265, 0.121), (0.025, 0.118), (0, 0.117)], (0, 0, 0), surface("罐子" + c, c, rough=(0.25, 0.42), metal=0.6, dirt=0.15), 28), lathe("罐子色帶", [(0.0332, 0.035), (0.0332, 0.075)], (0, 0, 0), surface("罐子帶" + b, b, rough=(0.3, 0.45)), 28)]
        pet = lambda c, b: [lathe("塑膠瓶", [(0, 0.004), (0.028, 0.0), (0.0315, 0.006), (0.0315, 0.135), (0.027, 0.158), (0.0135, 0.182), (0.0125, 0.192), (0, 0.193)], (0, 0, 0), surface("瓶裝飲料" + c, c, rough=(0.04, 0.12), coat=0.5), 28), lathe("瓶子標籤（留白）", [(0.0318, 0.05), (0.0318, 0.115)], (0, 0, 0), surface("瓶裝標籤" + b, b, rough=(0.35, 0.5), dirt=0.1), 28), lathe("瓶蓋", [(0, 0.205), (0.0135, 0.2045), (0.0145, 0.202), (0.0145, 0.188), (0, 0.188)], (0, 0, 0), plastic(b), 22)]
        stock = {1.28: [("pet", "#4a2f14", "#b9973f"), ("pet", "#54331a", "#6f8a4a"), ("pet", "#a3702c", "#a3563a")], 0.98: [("can", "#8f3a32", "#c4bda8"), ("can", "#5d7a5a", "#c1b58c"), ("can", "#b3a15c", "#7d3a30"), ("can", "#c1bcab", "#476a86")], 0.7: [("can", "#c4bda8", "#7f8f4a"), ("can", "#476a86", "#c1bcab")], 0.432: [("beer", "", "")], 0.175: [("beer", "", "")]}
        for z in stock:
            out += [rod("冰箱層架", (-0.27, y, z - 0.004), (0.25, y, z - 0.004), 0.0022, wire, 8) for y in np.linspace(-0.2, 0.25, 12)] + [rod("冰箱層架", (x, -0.205, z - 0.0085), (x, 0.255, z - 0.0085), 0.0032, wire, 8) for x in (-0.26, 0.0, 0.24)]
            for col in range(7):
                x, (kind, c, b) = -0.235 + 0.0755 * col, stock[z][(col // 2) % len(stock[z])]
                if x > 0.225:
                    continue
                first = g.choice((0, 0, 0, 1, 2)) if z < 1.2 else g.choice((0, 1, 1, 3))         # 前面的被拿走了
                for r in range(first, 5):
                    y = -0.165 + 0.078 * r
                    if r < first + 2:                              # 後面的看不到，不用做
                        out += [put(o, (x + g.uniform(-0.003, 0.003), y + g.uniform(-0.004, 0.004), z - 0.0016), g.uniform(0, 360)) for o in (beer() if kind == "beer" else can(c, b) if kind == "can" else pet(c, b))]
        # 門：框、玻璃（下面起霧）、把手
        y = -0.268
        out += [box("冰箱門框", (s * 0.278, y, 0.88), (0.04, 0.026, 1.45), fr, r=0.003) for s in (-1, 1)] + [box("冰箱門框", (0, y, z), (0.516, 0.0258, 0.04), fr, r=0.003) for z in (0.175, 1.585)]
        out.append(new("冰箱玻璃", [(-0.259, y, 0.194), (0.259, y, 0.194), (0.259, y, 1.566), (-0.259, y, 1.566)], [(0, 1, 2, 3)], rooms.glass("冰箱玻璃門", 0.24)))
        out += [desk.bent("冰箱把手", [(0.279, y - 0.012, 0.76), (0.279, y - 0.04, 0.76), (0.279, y - 0.04, 1.12), (0.279, y - 0.012, 1.12)], 0.0085, M("黑塑膠"), 0.012)]
        # 上面的燈箱：褪色的藍綠色塊，沒有字
        out += [box("冰箱燈箱", (0, -0.258, 1.745), (0.592, 0.03, 0.262), fr, r=0.004), card("冰箱燈箱（留白）", 0.56, 0.23, litscreen("冰箱燈箱畫面", header_art, {l: {"L1": 0.9, "L2": 1.5, "L3": 1.0}[l] for l in on_}), (0, -0.2738, 1.745))]
        return fuse("飲料冰箱", solid(out))
    return stamp("飲料冰箱", f, at, turn)


def header_art(w=560, h=230):
    """冰箱上的燈箱：曬褪色的漸層和幾個圓泡泡，中間一條白的留給字"""
    g = np.random.default_rng(8)
    X = np.linspace(0, 1, w)[None, :, None]
    a = np.ones((h, w, 3)) * (rgb("#6d9aa6") * (1 - X) + rgb("#8fb39a") * X)
    for _ in range(16):
        goods.disc(a, g.uniform(0, w), g.uniform(0, h), g.uniform(5, 24), rgb("#b9cfc9") * g.uniform(0.8, 1.0))
    patch(a, w * 0.14, h * 0.32, w * 0.86, h * 0.68, rgb("#cfd3c6"), 10)
    return soften(a, 3)


@part("神龕")
def shrine(p, at, turn, k):
    """牆上的小神桌：燻黑的紅漆木龕、金色退掉的邊、兩顆紅色電蠟燭、一個香爐、兩顆乾掉的橘子"""
    on_ = p.get("on", [])

    def f():
        red = surface("神龕紅漆", "#5e211a", "ash_veneer", 0.4, keep=0.2, rough=(0.25, 0.45), coat=0.2, dirt=0.5, extra=greasy(0.8, "#1c120c"))
        gold = surface("退色的金", "#8f7033", rough=(0.35, 0.55), metal=0.7, dirt=0.5)
        dk, out = surface("神龕裡面", "#3a1510", rough=(0.4, 0.6), dirt=0.5), []
        out += [box("神龕層板", (0, -0.0, -0.2), (0.6, 0.3, 0.022), red, r=0.003), box("神龕層板邊", (0, -0.1505, -0.2), (0.6, 0.004, 0.026), gold, r=0.001)] + [box("神龕托架", (x, 0.06, -0.255), (0.022, 0.16, 0.09), red, r=0.003) for x in (-0.24, 0.24)]
        z0, z1 = -0.189, 0.21
        out += [box("神龕", (s * 0.208, 0.03, (z0 + z1) / 2), (0.02, 0.21, z1 - z0), red, r=0.002) for s in (-1, 1)] + [box("神龕", (0, 0.131, (z0 + z1) / 2), (0.4, 0.008, z1 - z0), dk, r=0), box("神龕", (0, 0.02, z1 + 0.008), (0.46, 0.25, 0.018), red, r=0.004), box("神龕", (0, 0.03, z0 + 0.012), (0.396, 0.2, 0.024), red, r=0.002)]
        out += [box("神龕金邊", (0, -0.078, z1 - 0.02), (0.396, 0.006, 0.034), gold, r=0.002)] + [box("神龕金邊", (s * 0.19, -0.078, 0.0), (0.014, 0.006, 0.34), gold, r=0.002) for s in (-1, 1)]
        out += [tube("神龕雕花", [(x + 0.016 * math.cos(q), -0.081, z1 - 0.045 + 0.012 * math.sin(q)) for q in np.linspace(0, math.pi, 9)], 0.0025, gold) for x in np.linspace(-0.16, 0.16, 9)]
        # 裡面：一張紅紙，金色的字褪到看不出來
        out.append(card("神龕紅紙（留白）", 0.2, 0.3, inked("神龕紅紙", shrine_art, "#cfc4ae", (0.4, 0.6), 0.4), (0, 0.1262, 0.0)))
        glow_ = lit("紅色電蠟燭", (1.0, 0.09, 0.035), {l: {"L1": 5.0, "L2": 7.0, "L3": 8.0}[l] for l in on_})
        for s in (-1, 1):
            x = s * 0.255
            out += [lathe("電蠟燭", [(0, 0), (0.021, 0), (0.022, 0.004), (0.011, 0.01), (0.0085, 0.02), (0.0085, 0.05), (0.014, 0.055), (0.0135, 0.06), (0, 0.06)], (x, -0.1, -0.189), gold, 26), lathe("電蠟燭的光", [(0.0085, 0.06), (0.0125, 0.068), (0.0135, 0.08), (0.0085, 0.094), (0, 0.103)], (x, -0.1, -0.189), glow_, 22)]
        out += [lathe("香爐", [(0, 0.004), (0.028, 0.002), (0.03, 0.006), (0.024, 0.012), (0.038, 0.024), (0.043, 0.04), (0.041, 0.056), (0.044, 0.06), (0.04, 0.061), (0.037, 0.055), (0, 0.054)], (0, -0.1, -0.189), surface("香爐", "#6b5631", rough=(0.35, 0.55), metal=0.8, dirt=0.5), 36), lathe("香灰", [(0.0375, 0.0545), (0.02, 0.057), (0, 0.058)], (0, -0.1, -0.189), surface("香灰", "#8f8778", rough=(0.9, 1.0), grain=0.8, bump=0.001), 26)]
        g = random.Random(4)
        for i in range(9):                                         # 燒完的香腳
            a, r = g.uniform(0, TAU), 0.022 * math.sqrt(g.random())
            out.append(rod("香腳", (r * math.cos(a), -0.1 + r * math.sin(a), -0.135), (r * 1.5 * math.cos(a), -0.1 + r * 1.5 * math.sin(a), -0.135 + g.uniform(0.035, 0.07)), 0.0009, surface("香腳", "#7a2f27", rough=(0.6, 0.8)), 6))
        orange = surface("橘子", "#a8652a", rough=(0.35, 0.5), grain=0.6, bump=0.0006, dirt=0.3)
        out += [put(blob("橘子", 0.058, 0.056, 0.046, orange, i, 0.03, 26, 10, 2.1), (x, -0.095, -0.189), 40 * i) for i, x in enumerate((-0.12, 0.13))]
        out.append(kit.cable("電蠟燭的線", [(0.255, -0.085, -0.187), (0.27, 0.06, -0.186), (0.285, 0.145, -0.19), (0.29, 0.147, -0.4), (0.3, 0.1475, -0.62)], 0.0018, M("黑線"), None, 0.002, 50, 3))
        return fuse("神龕", solid(out))
    return stamp("神龕", f, at, turn)


def shrine_art(w=200, h=300):
    g, ink = random.Random(12), np.zeros((h, w), np.float32)
    a = np.ones((h, w, 3)) * rgb("#7a221a")
    for x0, y0, x1, y1 in ((6, 6, w - 6, 12), (6, h - 12, w - 6, h - 6), (6, 6, 12, h - 6), (w - 12, 6, w - 6, h - 6)):
        patch(a, x0, y0, x1, y1, rgb("#a07b38"))
    column(ink, 66, 34, 68, 3, 9, g, 1.16)
    for x in (24, 148):
        column(ink, x, 46, 26, 7, 3, g, 1.16)
    return soften(a * (1 - 0.6 * ink[..., None]) + 0.6 * ink[..., None] * rgb("#b08a42"), 1)


@part("廚餘桶")
def scraps(p, at, turn, k):
    """廚餘桶：綠色大桶，蓋子蓋歪了，桶邊流下來的湯汁乾掉"""
    def f():
        def spill(N, v, c):
            q = sep(N)
            c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", run(N, v, 0.03, 0.5, 0.5, 0.66), N.ramp(q[2], 0.1, 0.45)), 0.85), c, lin("#7d6438"))
            return N.mix(N.math("MULTIPLY", N.ramp(q[2], 0.0, 0.14, 1.0, 0.0), 0.6), c, lin("#1e1b14"))
        m = surface("廚餘桶", "#3f5a4a", rough=(0.35, 0.58), dirt=0.45, scratch=("Scratches002", 0.5, 0.35), extra=spill)
        out = [lathe("廚餘桶", [(0, 0.006), (0.138, 0.002), (0.144, 0.0), (0.148, 0.006), (0.168, 0.44), (0.174, 0.45), (0.176, 0.47), (0.172, 0.488), (0.166, 0.49), (0.163, 0.47), (0.142, 0.012), (0, 0.012)], (0, 0, 0), m, 60)]
        out += [lathe("廚餘桶圈", [(0.1655, 0.3), (0.171, 0.303), (0.171, 0.316), (0.166, 0.319)], (0, 0, 0), m, 60)]
        lid_ = [lathe("廚餘桶蓋", [(0.186, -0.014), (0.189, -0.012), (0.188, 0.004), (0.18, 0.009), (0.12, 0.016), (0.05, 0.02), (0, 0.02)], (0, 0, 0), m, 60), lathe("廚餘桶蓋", [(0.183, -0.014), (0.182, 0.002), (0.1, 0.012), (0, 0.015)], (0, 0, 0), m, 48), desk.bent("廚餘桶蓋提把", [(-0.05, 0, 0.014), (-0.05, 0, 0.042), (0.05, 0, 0.042), (0.05, 0, 0.014)], 0.007, m, 0.012)]
        out += kit.move(lid_, (0.012, -0.008, 0.503), 25, (3.5, 2.0))
        return [group("廚餘桶", solid(out))]
    return stamp("廚餘桶", f, at, turn)


# ---------- 廁所 ----------
def grimy(name="黃掉的馬桶瓷", k=1.0):
    """用了三十年的瓷：發黃、水垢、一條一條褐色的水痕，腳邊最髒"""
    def f(N, v, c):
        q = sep(N)
        p = N.add("ShaderNodeNewGeometry").outputs["Position"]
        c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(p, 5.0, 5, 0.66, 0.6), 0.36, 0.7), 0.5 * k), c, lin("#96783a"))
        c = N.mix(N.math("MULTIPLY", run(N, p, 0.014, 0.35, 0.52, 0.7), 0.6 * k), c, lin("#6b4a1d"))
        c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(q[2], 0.0, 0.16, 1.0, 0.0), N.ramp(N.noise(p, 14, 5, 0.7, 0.6), 0.3, 0.62)), 0.85 * k), c, lin("#2d2413"))
        return N.mix(N.math("MULTIPLY", N.ramp(N.noise(p, 70, 4, 0.72, 0.4), 0.58, 0.68), 0.45 * k), c, lin("#3b2f1a"))
    return surface(name, "#c2b795", rough=(0.08, 0.3), coat=0.4, dirt=0.35, extra=f)


def oval(w, d, y, z, n=72, sq=2.0, front=1.0):
    """馬桶的橢圓：前面（-y）比較尖。w、d 是半寬、半長"""
    out = []
    for i in range(n):
        q = TAU * i / n
        c, s = math.cos(q), math.sin(q)
        a, b = abs(c) ** (2 / sq) * math.copysign(1, c), abs(s) ** (2 / sq) * math.copysign(1, s)
        out.append((w * a, y + d * b * (front if b < 0 else 1.0), z))
    return out


@part("坐式馬桶")
def toilet(p, at, turn, k):
    """老馬桶：水箱、沒有蓋子只剩馬桶圈（裂了一道、螺絲鏽了），桶裡一圈水垢、水是黃的"""
    def f():
        m, out = grimy(), []
        # 底座和桶身外面
        rows = [oval(*r) for r in ((0.108, 0.205, 0.075, 0.0), (0.112, 0.212, 0.075, 0.006), (0.108, 0.208, 0.075, 0.03), (0.098, 0.19, 0.07, 0.08), (0.095, 0.185, 0.05, 0.14), (0.108, 0.196, 0.015, 0.21), (0.138, 0.212, -0.03, 0.28), (0.163, 0.223, -0.07, 0.335), (0.172, 0.227, -0.085, 0.366), (0.174, 0.229, -0.087, 0.38), (0.171, 0.226, -0.087, 0.3885), (0.16, 0.214, -0.088, 0.391))]
        out.append(loft("馬桶", rows, m, cap=(True, False), sharp=60))
        # 桶裡：一圈一圈往下
        def scale(N, v, c):
            q = sep(N)
            r = N.ramp(N.math("ABSOLUTE", N.math("SUBTRACT", q[2], 0.222)), 0.0, 0.04, 1.0, 0.0)
            c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", r, N.ramp(N.noise(v, 22, 5, 0.7, 0.5), 0.22, 0.6)), 0.92), c, lin("#4a3312"))
            ang = N.math("MULTIPLY", N.math("ARCTAN2", N.math("ADD", q[1], 0.09), q[0]), 0.35)
            x = N.add("ShaderNodeCombineXYZ")
            N.link(ang, x.inputs[0])
            N.link(N.math("MULTIPLY", q[2], 0.12), x.inputs[2])
            s = N.ramp(N.noise(x.outputs[0], 26, 4, 0.65), 0.5, 0.66)
            c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", s, N.ramp(q[2], 0.2, 0.37, 1.0, 0.35)), 0.85), c, lin("#6b4814"))
            return N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 9, 5, 0.66, 0.6), 0.34, 0.66), 0.6), c, lin("#94742f"))
        inn = surface("馬桶裡面", "#bcae86", rough=(0.06, 0.26), coat=0.4, dirt=0.3, extra=scale)
        rows = [oval(*r) for r in ((0.16, 0.214, -0.088, 0.391), (0.132, 0.178, -0.096, 0.3905), (0.126, 0.171, -0.097, 0.386), (0.127, 0.172, -0.097, 0.368), (0.121, 0.163, -0.098, 0.345), (0.104, 0.137, -0.1, 0.29), (0.083, 0.106, -0.096, 0.245), (0.066, 0.08, -0.088, 0.215), (0.056, 0.066, -0.08, 0.18), (0.044, 0.05, -0.068, 0.14))]
        out.append(loft("馬桶裡面", rows, inn, cap=(False, True), sharp=60))
        out.append(loft("馬桶裡的水", [oval(0.0672, 0.0815, -0.0885, 0.2175), oval(0.03, 0.036, -0.0885, 0.2176)], surface("馬桶裡的水", "#5d4a1c", rough=(0.015, 0.04), coat=0.6, glass=0.35, ior=1.33), cap=(False, True), sharp=180))
        # 馬桶圈：發黃的塑膠，前面裂了一道
        st = surface("馬桶圈", "#b9ab84", rough=(0.18, 0.4), coat=0.15, dirt=0.4, scratch=("Scratches002", 0.3, 0.4), smudge=("SurfaceImperfections016", 0.4, 0.4), extra=lambda N, v, c: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 9, 5, 0.68, 0.6), 0.4, 0.66), 0.6), c, lin("#7f6227")))
        ring = [(0.186, 0.236, 0.402), (0.19, 0.24, 0.407), (0.186, 0.236, 0.4145), (0.168, 0.218, 0.4185), (0.142, 0.19, 0.4175), (0.122, 0.166, 0.412), (0.118, 0.161, 0.405), (0.122, 0.165, 0.399), (0.18, 0.23, 0.399)]
        rows = [oval(w, d, -0.09, z) for w, d, z in ring]
        out.append(loft("馬桶圈", rows + rows[:1], st, cap=(False, False), sharp=60))
        ck = surface("馬桶圈裂縫", "#2a2012", rough=(0.8, 1.0))
        cr = [(0.062, -0.283, 0.4186), (0.058, -0.292, 0.4193), (0.0635, -0.301, 0.419), (0.06, -0.311, 0.4175), (0.066, -0.321, 0.4145)]
        out.append(tube("馬桶圈裂縫", cr, 0.0007, ck, smooth=False))
        out += [box("馬桶圈墊", (s * 0.11, -0.09 + dy, 0.3948), (0.028, 0.016, 0.0085), M("橡膠灰"), r=0.002) for s in (-1, 1) for dy in (-0.155, 0.12)]
        for s in (-1, 1):                                          # 蓋子早就不見了，只剩兩顆鏽掉的螺絲
            out += [lathe("馬桶蓋螺絲", [(0, 0.012), (0.009, 0.0115), (0.0115, 0.009), (0.0125, 0.0)], (s * 0.075, 0.128, 0.3915), M("鏽鐵"), 20), box("馬桶圈鉸鏈", (s * 0.075, 0.118, 0.4035), (0.03, 0.05, 0.011), st, r=0.003)]
        # 水箱：上寬下窄，蓋子歪了一點
        T = lambda w, d, z, c=0.03: [(x, y + 0.245, z) for x, y, _ in traces.rr(w, d, c, 0)]
        out.append(loft("馬桶水箱", [T(0.31, 0.13, 0.392), T(0.33, 0.145, 0.4), T(0.345, 0.155, 0.45), T(0.372, 0.166, 0.7), T(0.376, 0.168, 0.7375), T(0.36, 0.152, 0.7375)], m, cap=(True, True), sharp=60))
        out += kit.move([loft("馬桶水箱蓋", [[(x, y, z) for x, y, _ in traces.rr(w, d, 0.032, 0)] for w, d, z in ((0.384, 0.176, 0.0), (0.394, 0.186, 0.003), (0.398, 0.19, 0.012), (0.396, 0.188, 0.021), (0.384, 0.176, 0.0265), (0.3, 0.12, 0.0275))], m, cap=(True, True), sharp=60)], (0.004, 0.244, 0.7378), 1.6)
        out += [loft("馬桶頸", [[(x, y + 0.2, z) for x, y, _ in traces.rr(w, d, 0.04, 0)] for w, d, z in ((0.2, 0.16, 0.33), (0.24, 0.18, 0.37), (0.27, 0.18, 0.394))], m, cap=(False, True), sharp=60)]
        ch = M("舊鍍鉻")
        out += [lathe("沖水把手", [(0, 0), (0.017, 0), (0.018, 0.003), (0.012, 0.008), (0.007, 0.012), (0.007, 0.02), (0, 0.02)], (-0.13, 0.1625, 0.655), ch, 26, tilt=(90, 0)), rod("沖水把手", (-0.13, 0.145, 0.655), (-0.058, 0.139, 0.644), 0.0062, ch, 16, r2=0.0085)]
        # 進水：牆上的角閥、一條軟管
        out += [lathe("三角凡爾", [(0, 0), (0.02, 0), (0.021, 0.003), (0.012, 0.006), (0.0105, 0.045), (0, 0.045)], (-0.2, 0.3575, 0.2), ch, 24, tilt=(90, 0)), rod("三角凡爾", (-0.2, 0.32, 0.19), (-0.2, 0.32, 0.225), 0.0085, ch, 16), lathe("三角凡爾鈕", [(0, 0), (0.012, 0.0), (0.0135, 0.004), (0.0125, 0.016), (0, 0.017)], (-0.2, 0.309, 0.2), plastic("#4f6f8c"), 18, tilt=(90, 0)), tube("進水軟管", [(-0.2, 0.32, 0.222), (-0.198, 0.312, 0.29), (-0.172, 0.29, 0.35), (-0.13, 0.27, 0.375), (-0.125, 0.268, 0.4)], 0.0062, M("不鏽鋼"))]
        # 腳邊的白水泥填縫，黑了
        out.append(loft("馬桶填縫", [oval(0.118, 0.218, 0.075, 0.0006), oval(0.116, 0.216, 0.075, 0.006), oval(0.1085, 0.209, 0.075, 0.0085)], surface("馬桶填縫", "#4a4433", rough=(0.7, 0.95), grain=0.7, bump=0.001, dirt=0.6), cap=(False, False), sharp=180))
        return [group("坐式馬桶", solid(out))]
    return stamp("坐式馬桶", f, at, turn)


@part("小洗手台")
def handbasin(p, at, turn, k):
    """掛牆的小洗手台：瓷裂了一條、水龍頭滴水、排水孔一圈鏽，底下的水管包了膠帶"""
    def f():
        m, out = grimy("黃掉的洗手台瓷", 0.75), []
        R = lambda w, d, c, z, dy=0.0: [(x, y + dy, z) for x, y, _ in traces.rr(w, d, c, 0)]
        out.append(loft("小洗手台", [R(0.16, 0.14, 0.05, 0.665, 0.03), R(0.24, 0.2, 0.07, 0.68, 0.02), R(0.33, 0.28, 0.09, 0.73, 0.01), R(0.395, 0.325, 0.08, 0.785), R(0.415, 0.338, 0.06, 0.805), R(0.42, 0.34, 0.055, 0.82), R(0.416, 0.336, 0.053, 0.8275), R(0.4, 0.32, 0.05, 0.83)], m, cap=(True, False), sharp=60))
        top = fine(R(0.4, 0.32, 0.05, 0.83), 0.012)
        n = len(top)
        dirs = [math.atan2((y + 0.025) * 1.42, x) for x, y, _ in top]
        hole_ = [(0.165 * math.cos(q), -0.025 + 0.116 * math.sin(q), 0.8295) for q in dirs]
        out.append(new("小洗手台檯面", top + hole_, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], m, True, sharp=60))
        def ring_(N, v, c):
            q = sep(N)
            y = N.math("ADD", q[1], 0.02)
            d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", q[0], q[0]), N.math("MULTIPLY", y, y)))
            c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(d, 0.02, 0.075, 1.0, 0.0), N.ramp(N.noise(v, 24, 5, 0.7, 0.5), 0.24, 0.6)), 0.9), c, lin("#5a3a15"))
            drip = N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(N.math("ABSOLUTE", N.math("ADD", q[0], N.math("MULTIPLY", N.noise(v, 30, 2), 0.008))), 0.004, 0.016, 1.0, 0.0), N.ramp(q[1], -0.02, 0.03)), 0.85)       # 水龍頭一直滴，正下方一條鏽痕
            c = N.mix(drip, c, lin("#7a4a1a"))
            return N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 9, 5, 0.66, 0.6), 0.4, 0.7), 0.5), c, lin("#8a7340"))
        inn = surface("洗手台裡面", "#b9ae8c", rough=(0.08, 0.3), coat=0.35, dirt=0.35, extra=ring_)
        hb = [(x, y, 0.8295) for x, y, _ in hole_]
        sc = lambda s, z: [(x * s, -0.025 + (y + 0.025) * s, z) for x, y, _ in hb]
        out.append(loft("洗手台裡面", [hb, sc(0.985, 0.824), sc(0.95, 0.8), sc(0.86, 0.76), sc(0.64, 0.728), sc(0.3, 0.718), sc(0.16, 0.716)], inn, cap=(False, True), sharp=60))
        out += [lathe("洗手台排水孔", [(0, 0.0004), (0.016, 0.0006), (0.0195, 0.0022), (0.021, 0.0)], (0, -0.025, 0.7165), M("鏽鐵"), 28)] + [lathe("洗手台排水孔", [(0, 0), (0.0026, 0)], (0.009 * math.cos(q), -0.025 + 0.009 * math.sin(q), 0.7172), M("亮黑"), 10) for q in np.linspace(0, TAU, 5, endpoint=False)]
        out += kit.move(things.tap("十字"), (0, 0.13, 0.8295))
        out.append(lathe("水龍頭的鏽", [(0.0245, 0.0004), (0.034, 0.0004)], (0, 0.13, 0.8297), surface("水龍頭的鏽", "#5d3413", rough=(0.6, 0.9), alpha=lambda N, v: N.ramp(N.noise(v, 40, 4, 0.7), 0.4, 0.6, 0.0, 0.85)), 34))
        dr = things.drops("水滴")
        out.append(lathe("水龍頭那滴水", [(0, 0.0), (0.0028, 0.0022), (0.003, 0.0048), (0.0014, 0.0085), (0, 0.0105)], (0, 0.017, 0.8785), dr, 14))
        ck, gk = surface("洗手台裂縫", "#2c2316", rough=(0.8, 1.0)), random.Random(9)
        on_top = lambda k, q: (0.165 * k * math.cos(q), -0.025 + 0.116 * k * math.sin(q), 0.8303 if k >= 1 else float(np.interp(k, (0.3, 0.64, 0.86, 0.95, 0.985, 1.0), (0.718, 0.728, 0.76, 0.8, 0.824, 0.8295))) + 0.0005)
        for k0, k1, q, n in ((1.2, 0.7, 3.62, 30), (0.93, 0.74, 3.6, 14)):          # 從邊上一路裂進盆裡，中間分岔一條
            P = []
            for a in range(n):
                q += gk.gauss(0.006 if n > 20 else -0.02, 0.016)
                P.append(on_top(k0 + (k1 - k0) * a / (n - 1), q))
            out.append(tube("洗手台裂縫", P, 0.00035, ck, smooth=False))
        # 肥皂：泡爛、裂開的一塊
        out += [put(blob("泡爛的肥皂", 0.07, 0.045, 0.016, surface("泡爛的肥皂", "#a8a07a", rough=(0.25, 0.5), coat=0.2, dirt=0.4, grain=0.5, bump=0.0006), 5, 0.09, 30, 8, 2.8), (0.135, 0.122, 0.8297), 14), pool("肥皂水", 0.135, 0.105, 0.8297, 0.032, surface("肥皂水", "#a39c82", rough=(0.08, 0.25), alpha=lambda N, v: N.math("ADD", 0.55, 0.0)), 7, 0.0005, 1.4, 20)]
        pv = surface("水管灰", "#8d8f8a", rough=(0.4, 0.6), dirt=0.6)
        out += [rod("排水管", (0, -0.02, 0.672), (0, -0.02, 0.42), 0.0175, pv, 22), desk.bent("排水管", [(0, -0.02, 0.44), (0, -0.02, 0.33), (0, 0.075, 0.33), (0, 0.075, 0.03)], 0.0175, pv, 0.035), rod("排水管接頭", (0, -0.02, 0.41), (0, -0.02, 0.45), 0.0245, pv, 22), lathe("排水管地蓋", [(0.018, 0.012), (0.03, 0.01), (0.036, 0.0)], (0, 0.075, 0.0), pv, 26)]
        out += [lathe("包著的膠帶", [(0.0185, z), (0.0205, z + 0.001), (0.0208, z + 0.014), (0.0185, z + 0.015)], (0, -0.02, 0), surface("黑膠帶", "#1d1c1a", rough=(0.35, 0.55), dirt=0.4), 24, tilt=(t, 0)) for z, t in ((0.545, 0), (0.557, 3), (0.569, -2), (0.58, 1))]
        out += [lathe("三角凡爾", [(0, 0), (0.018, 0), (0.019, 0.003), (0.011, 0.006), (0.0095, 0.04), (0, 0.04)], (0.11, 0.1695, 0.48), M("舊鍍鉻"), 22, tilt=(90, 0)), tube("給水軟管", [(0.11, 0.135, 0.49), (0.108, 0.13, 0.56), (0.06, 0.122, 0.64), (0.0, 0.13, 0.7), (0.0, 0.13, 0.79)], 0.0058, M("不鏽鋼"))]
        return [group("小洗手台", solid(out))]
    return stamp("小洗手台", f, at, turn)


@part("生鏽的鏡子")
def mirror(p, at, turn, k):
    """沒有框的小鏡子：四邊水銀掉了、黑一圈，鏡面都是水漬"""
    (x, y, z), (t, w, h) = at, p["size"]

    glass_ = surface("鏡面", "#c9ccc9", rough=(0.02, 0.1), metal=1.0, dirt=0.05, extra=tarnish, smudge=("SurfaceImperfections014", 0.4, 0.7))
    out = [slab("生鏽的鏡子", (1.7455, y, z), (0.005, w, h), glass_, 0.004, 0.001, face="x")]
    out += [box("鏡子夾", (1.7435, y + s * w * 0.28, z + v * (h / 2 + 0.002)), (0.011, 0.02, 0.018), M("舊鍍鉻"), r=0.002) for s in (-1, 1) for v in (-1, 1)]
    return out


def tarnish(N, v, c):
    p = N.add("ShaderNodeNewGeometry").outputs["Position"]
    s = N.add("ShaderNodeSeparateXYZ")
    N.link(p, s.inputs[0])
    dy, dz = N.math("SUBTRACT", 0.15, N.math("ABSOLUTE", N.math("SUBTRACT", s.outputs[1], 5.12))), N.math("SUBTRACT", 0.21, N.math("ABSOLUTE", N.math("SUBTRACT", s.outputs[2], 1.42)))
    d = N.math("MINIMUM", dy, dz)
    n = N.math("MULTIPLY", N.noise(p, 30, 5, 0.72, 0.6), 0.05)
    c = N.mix(N.ramp(N.math("SUBTRACT", d, n), -0.02, 0.0, 1.0, 0.0), c, lin("#17130d"))
    return N.mix(N.math("MULTIPLY", N.ramp(N.noise(p, 90, 4, 0.7), 0.6, 0.68), 0.8), c, lin("#2a2116"))


@part("滿出來的垃圾桶")
def overflowing(p, at, turn, k):
    """廁所垃圾桶：沒有蓋子，衛生紙堆成小山，掉了好幾團在旁邊"""
    def f():
        g, out = random.Random(23), things.bin_("#6d6f5f", 0.23, 0.26, "垃圾袋", 0.98, 6, "紙")
        for i in range(22):                                        # 上面再堆：越高越靠中間
            z = 0.235 + 0.105 * (i / 22)
            R = 0.085 * (1 - 0.72 * i / 22)
            a = i * 2.4 + g.uniform(-0.4, 0.4)
            q = R * math.sqrt(g.uniform(0.3, 1))
            out += kit.move([wad(g.uniform(0.032, 0.044), 500 + i, M("衛生紙"), g.uniform(0.18, 0.26))], (q * math.cos(a), q * math.sin(a), z - 0.012), g.uniform(0, 360))
        w1 = Wave(12)                                              # 一條衛生紙從桶邊垂下來
        out.append(sheet("垂下來的衛生紙", lambda u, v: (-0.112 - 0.018 * math.sin(math.pi * min(1, v * 1.4)) - 0.004 * w1(u + v), (u - 0.5) * 0.09 + 0.01 * w1(v * 1.3), 0.285 - 0.19 * v + 0.004 * w1(u * 2)), 12, 24, M("衛生紙"), 0.0003))
        return [group("滿出來的垃圾桶", solid(out))]
    return stamp("滿出來的垃圾桶", f, at, turn)


@part("捲筒衛生紙")
def paperroll(p, at, turn, k):
    """牆上的捲筒：鐵絲架子鏽了，衛生紙剩一點點，尾巴拖下來"""
    def f():
        st, out = surface("鏽掉的紙架", "#7d6a55", rough=(0.4, 0.65), metal=0.7, dirt=0.4, spots=0.7), []
        R, w = 0.043, 0.1
        out += kit.move(things.roll(2 * R, w, 0.02, 1.0, False, 3), (-w / 2, -0.058, 0), 0, (0, 90))
        out += [slab("紙架座", (0, -0.003, 0.02), (0.05, 0.006, 0.07), st, 0.008, 0.002, face="y"), desk.bent("紙架", [(0.066, -0.004, 0.02), (0.066, -0.058, 0.0), (-0.066, -0.058, 0.0)], 0.0036, st, 0.01), rod("紙架", (0.066, -0.004, 0.02), (0.0, -0.004, 0.02), 0.0036, st, 12)]
        w1 = Wave(6)
        out.append(sheet("衛生紙尾", lambda u, v: ((u - 0.5) * 0.096, -0.058 - R - 0.0015 - 0.006 * w1(v * 0.8) * v, -0.19 * v + 0.012 * v * v * w1(u * 1.6 + 0.2)), 10, 26, M("衛生紙"), 0.0003))
        return [group("捲筒衛生紙", solid(out))]
    return stamp("捲筒衛生紙", f, (1.7497, at[1], at[2]), -90)


@part("排風扇")
def fan_(p, at, turn, k):
    q = dict(p, size=[0.3, 0.08, 0.3])
    return school.fan(q, (at[0], at[1] + 0.0045, at[2]), turn, k)


def notice_art(w=300, h=420):
    """廁所牆上的提醒：一個大圖示、幾行字，護貝過"""
    g, ink = random.Random(21), np.zeros((h, w), np.float32)
    a = np.ones((h, w, 3)) * rgb("#c9c5ae")
    patch(a, 0, 0, w, 84, rgb("#8f8234"))
    for i in range(4):
        kit.glyph(ink, 34 + i * 60, 16, 52, 7, g)
    x, y = w / 2, 170
    goods.disc(a, x, y, 62, rgb("#93322a"))
    goods.disc(a, x, y, 51, rgb("#c9c5ae"))
    patch(a, x - 18, y - 30, x + 18, y + 30, rgb("#4a463c"), 5)
    for t in np.linspace(-1, 1, 90):
        goods.disc(a, x + 38 * t, y + 38 * t, 5.5, rgb("#93322a"))
    for r in range(4):
        for i in range(g.randint(6, 8)):
            kit.glyph(ink, 28 + i * 31, 256 + r * 36, 25, 3, g)
    return soften(a * (1 - 0.85 * ink[..., None]) + 0.85 * ink[..., None] * rgb("#2c2822"), 1)


@part("廁所的注意事項（留白）")
def notice(p, at, turn, k):
    w, h = p["size"][1], p["size"][2]

    def f():
        m, w1 = aged("廁所的注意事項", notice_art, "#c6c0a6", (0.12, 0.3), 0.5), Wave(27)
        o = things.real(sheet("廁所的注意事項（留白）", lambda u, v: ((u - 0.5) * w, -0.0014 - 0.0012 * (1 + w1(u + v)) - 0.05 * max(0, u - v - 0.45) ** 2, (v - 0.5) * h), 14, 18, m, 0.0003))
        tp = surface("發黃膠帶", "#a88f56")
        return fuse("廁所的注意事項（留白）", [o] + [put(box("膠帶", (0, 0, 0), (0.055, 0.0004, 0.018), tp, r=0), (s * (w / 2 - 0.008), -0.0042, h / 2 - 0.008), 0, (0, s * 42)) for s in (-1, 1)])
    return stamp("廁所的注意事項", f, (0.5503, at[1], at[2]), 90, tilt=(0, 1.8))


@part("樓上的排水管")
def pipes(p, at, turn, k):
    """樓上馬桶的排水管：灰塑膠管吊在天花板下，接頭滲水、管子外面一條一條的水痕"""
    if p["size"][1] < 1:                                           # 尺寸表分成橫的、直的兩筆，管子是一整支，做一次就好
        return []
    m = surface("樓上排水管", "#a3a49a", rough=(0.4, 0.62), dirt=0.45, extra=lambda N, v, c: N.mix(N.math("MULTIPLY", run(N, N.add("ShaderNodeNewGeometry").outputs["Position"], 0.02, 0.6, 0.5, 0.68), 0.6), c, lin("#4a3a20")))
    x, z, r = 0.72, 2.78, 0.052
    out = [desk.bent("樓上的排水管", [(x, 4.715, z), (x, 6.43, z), (x, 6.43, 0.0)], r, m, 0.09)]
    ring_ = lambda a, b: rod("排水管接頭", a, b, r + 0.006, m, 30)
    out += [ring_((x, 5.2, z), (x, 5.29, z)), ring_((x, 6.24, z), (x, 6.31, z)), ring_((x, 6.43, 2.58), (x, 6.43, 2.66)), ring_((x, 6.43, 1.02), (x, 6.43, 1.1)), rod("排水管清潔口", (x + r - 0.01, 6.43, 0.62), (x + r + 0.022, 6.43, 0.62), 0.036, m, 26), lathe("排水管地上的水泥", [(0.052, 0.022), (0.068, 0.012), (0.09, 0.0)], (x, 6.43, 0.0), surface("馬桶填縫", "#4a4433"), 30)]
    out += [fu.ribbon("管夾", [(x + (r + 0.0012) * math.cos(q), y, z - (r + 0.0012) * math.sin(q)) for q in np.linspace(0, math.pi, 15)], [(0, 1, 0)] * 15, 0.024, 0.0016, M("鏽鐵")) for y in (4.98, 5.75)] + [rod("管夾吊桿", (x + s * (r + 0.001), y, z), (x + s * (r + 0.001), y, 3.049), 0.0032, M("鏽鐵"), 10) for y in (4.98, 5.75) for s in (-1, 1)]
    return out


# ---------- 門口 ----------
def sign_art(w=1750, h=250):
    """門口招牌：發黃的白底、上下兩條褪色的紅，左邊一塊紅的，中間留給字"""
    a = np.ones((h, w, 3)) * rgb("#d5cfbe")
    patch(a, 0, 0, w, h * 0.09, rgb("#93402f"))
    patch(a, 0, h * 0.91, w, h, rgb("#93402f"))
    patch(a, w * 0.015, h * 0.14, w * 0.115, h * 0.86, rgb("#93402f"), 14)
    for x in (0.885, 0.93):                                        # 右邊兩條直的小色塊（賣什麼）
        patch(a, w * x, h * 0.18, w * (x + 0.03), h * 0.82, rgb("#a5763a"), 8)
    return soften(a, 3)


@part("門口招牌（留白）")
def signboard(p, at, turn, k):
    """燈箱招牌：壓克力曬黃、下緣積了蟲屍和灰，鐵框流鏽水。晚上從裡面亮，有一段燈管比較暗"""
    (x, y, z), (w, d, h) = at, p["size"]
    f = y - d / 2
    fr = surface("招牌鐵框", "#77756b", rough=(0.4, 0.62), metal=0.5, dirt=0.5, spots=0.6)
    side = surface("招牌箱舊", "#8f8b7c", rough=(0.4, 0.6), dirt=0.6, spots=0.4, extra=greasy(0.6))
    out = [box("招牌箱", (x, y + 0.008, z), (w - 0.01, d - 0.018, h - 0.01), side, r=0.004)]
    out += [box("招牌框", (x, y, z + s * (h / 2 - 0.012)), (w, d, 0.024), fr, r=0.002) for s in (-1, 1)] + [box("招牌框", (x + s * (w / 2 - 0.012), y, z), (0.024, d - 0.002, h - 0.044), fr, r=0.002) for s in (-1, 1)]
    W, H = w - 0.048, h - 0.048
    day = aged("門口招牌", sign_art, "#d2cdc0", (0.22, 0.42), 0.36)
    out.append(card("門口招牌（留白）", W, H, day, (x, f + 0.012, z)))

    def tubeglow(N, v):
        q = N.add("ShaderNodeSeparateXYZ")
        N.link(N.add("ShaderNodeNewGeometry").outputs["Position"], q.inputs[0])
        s = N.ramp(N.math("ABSOLUTE", N.math("SUBTRACT", N.math("ABSOLUTE", N.math("SUBTRACT", q.outputs[2], z)), 0.1)), 0.0, 0.14, 1.12, 0.72)
        dead = N.ramp(N.math("ABSOLUTE", N.math("SUBTRACT", q.outputs[0], 1.18)), 0.42, 0.68, 0.42, 1.0)
        return N.math("MULTIPLY", s, dead)
    m = litscreen("門口招牌的光", sign_art, {"L2": 2.6})
    dimmer(m, tubeglow)
    o = card("門口招牌的光（留白）", W, H, m, (x, f + 0.0085, z))
    o["only"] = "L2"
    out.append(o)
    out += [box("招牌鐵架", (x + s * 1.2, y + 0.06, z + h / 2 + 0.06), (0.03, 0.03, 0.13), M("鏽鐵"), r=0.002) for s in (-1, 1)]
    return out


def dimmer(m, fn):
    """讓發光的面不要整片一樣亮"""
    e = next((n for n in m.node_tree.nodes if n.type == "EMISSION"), None) or next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    s = e.inputs["Strength"] if e.type == "EMISSION" else e.inputs["Emission Strength"]
    N = rooms.Flat(m.node_tree)
    a = s.links[0].from_socket if s.links else s.default_value
    N.link(N.math("MULTIPLY", a, fn(N, None)), s)


@part("拉下一截的鐵捲門")
def halfshutter(p, at, turn, k):
    w, d, h = p["size"]
    out = []
    for o in bank.shutter({"size": [w - 0.04, d, h]}, (at[0], at[1], 0), 0, 0):
        if o.name.startswith("鐵捲門軌道"):
            kit.bpy.data.objects.remove(o)
        else:
            o.location.z += at[2] - h / 2
            out.append(o)
    out[0].data.materials[0] = surface("舊鐵捲門", "#8a8c84", rough=(0.38, 0.6), metal=0.55, dirt=0.5, spots=0.5, scratch=("Scratches002", 0.6, 0.35), extra=lambda N, v, q: N.mix(N.math("MULTIPLY", run(N, N.add("ShaderNodeNewGeometry").outputs["Position"], 0.03, 0.8, 0.52, 0.72), 0.55), q, lin("#5b3d25")))
    return out


@part("瓦斯桶")
def gas(p, at, turn, k):
    """二十公斤的瓦斯桶：漆掉了一大片、鏽，上面一圈護欄和黑色調整器。靠門那一桶在用，旁邊那桶是備用的"""
    k = int(at[0] < -2.2)
    c = "#7c807b" if k == 0 else "#5d6f62"

    def f():
        m = surface("瓦斯桶漆" + c, c, rough=(0.4, 0.62), dirt=0.45, spots=0.4, scratch=("Scratches002", 0.5, 0.5), extra=lambda N, v, q: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 8, 5, 0.72, 0.7), 0.56, 0.66), 0.85), q, lin("#5e3a22")))
        out = [lathe("瓦斯桶", [(0.1, 0.05), (0.14, 0.066), (0.158, 0.1), (0.16, 0.13), (0.16, 0.5), (0.156, 0.545), (0.13, 0.592), (0.085, 0.618), (0.03, 0.626), (0, 0.627)], (0, 0, 0), m, 60), lathe("瓦斯桶腳", [(0.126, 0.066), (0.13, 0.05), (0.13, 0.002), (0.134, 0.0), (0.136, 0.003), (0.136, 0.07)], (0, 0, 0), m, 52), lathe("瓦斯桶焊縫", [(0.1602, 0.318), (0.1625, 0.322), (0.1625, 0.33), (0.1602, 0.334)], (0, 0, 0), m, 60)]
        n, V, F = 60, [], []                                       # 護欄：一圈鐵板，開兩個手把洞的位置往下凹
        for i in range(n + 1):
            q = 0.5 + (TAU - 1.0) * i / n
            zt = 0.755 - 0.05 * math.exp(-((i - n / 2) / 7) ** 2)
            for r_, z_ in ((0.1, 0.607), (0.1, zt), (0.1035, zt), (0.1035, 0.6)):
                V.append((r_ * math.sin(q), -r_ * math.cos(q), z_))
        F = [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(n) for j in range(4)]
        out.append(new("瓦斯桶護欄", V, F, m, True, sharp=40))
        br = surface("瓦斯閥銅", "#8a6f3a", rough=(0.3, 0.5), metal=1, dirt=0.45)
        out += [lathe("瓦斯閥", [(0, 0), (0.022, 0), (0.022, 0.02), (0.014, 0.026), (0.014, 0.07), (0, 0.07)], (0, 0, 0.624), br, 24), lathe("瓦斯閥鈕", [(0, 0), (0.024, 0), (0.027, 0.004), (0.026, 0.014), (0, 0.016)], (0, 0, 0.695), plastic("#8f2f28"), 26), rod("瓦斯閥口", (0, 0, 0.665), (0, -0.045, 0.665), 0.012, br, 18)]
        if k == 0:
            out += [lathe("瓦斯調整器", [(0, -0.018), (0.036, -0.018), (0.04, -0.012), (0.04, 0.008), (0.03, 0.016), (0, 0.018)], (0, -0.075, 0.665), M("深灰塑膠"), 32), rod("瓦斯調整器口", (0, -0.1, 0.665), (0.0, -0.135, 0.66), 0.009, br, 16)]
        return [group("瓦斯桶", solid(out))]
    return stamp(("瓦斯桶", c), f, at, turn)


@part("一籃空瓶")
def empties(p, at, turn, k):
    """塑膠籃裝滿空玻璃瓶，標籤留白，疊兩籃"""
    def f():
        g, m, out = random.Random(3), plastic("#8a6a2f", dirt=0.5, low=0.3), []
        w, d, h = 0.46, 0.33, 0.258
        out += traces.pan("空瓶籃", w, d, h * 0.36, 0.02, m, m, 0.004)
        out += [box("空瓶籃邊", (0, s * (d / 2 - 0.007), h - 0.024), (w, 0.014, 0.046), m, r=0.003) for s in (-1, 1)] + [box("空瓶籃邊", (s * (w / 2 - 0.007), 0, h - 0.0242), (0.014, d - 0.028, 0.0456), m, r=0.003) for s in (-1, 1)]
        out += [box("空瓶籃柱", (x, s * (d / 2 - 0.008), h * 0.6), (0.016, 0.012, h * 0.56), m, r=0.002) for s in (-1, 1) for x in np.linspace(-w / 2 + 0.012, w / 2 - 0.012, 7)] + [box("空瓶籃柱", (s * (w / 2 - 0.008), y, h * 0.6), (0.012, 0.016, h * 0.56), m, r=0.002) for s in (-1, 1) for y in (-0.075, 0.0, 0.075)]
        for i in range(6):
            for j in range(4):
                if (i, j) != (4, 1):
                    out += [put(o, (-0.185 + 0.074 * i, -0.111 + 0.074 * j, 0.0045), g.uniform(0, 360)) for o in beer()]
        return [group("一籃空瓶", solid(out))]
    return stamp("一籃空瓶", f, at, turn)


# ---------- 尺寸表沒寫的小東西 ----------
def butt(seed=1):
    """踩熄的煙蒂：濾嘴、一截燒過的紙、散出來的灰"""
    g = random.Random(seed)
    L = 0.012 + 0.006 * g.random()
    return [group("煙蒂", solid([rod("煙蒂濾嘴", (0, 0, 0.0036), (0.022, 0, 0.0034), 0.0036, surface("煙蒂濾嘴", "#9a7240", rough=(0.6, 0.8), dirt=0.4), 12), rod("煙蒂", (0.022, 0, 0.0034), (0.022 + L, 0.002 * g.uniform(-1, 1), 0.003), 0.0034, surface("煙蒂紙", "#b5ac98", rough=(0.7, 0.9), dirt=0.5), 12, r2=0.0028), rod("煙蒂灰", (0.022 + L, 0, 0.003), (0.026 + L, 0.001, 0.0026), 0.0027, surface("煙灰", "#26231f", rough=(0.9, 1.0)), 10, r2=0.001)]))]


def stain(name, color, k=0.8, scale=7.0, edge=0.5):
    """地上、牆上的一片髒：邊緣散掉、裡面不均勻"""
    def fade(N, v):
        q = N.add("ShaderNodeSeparateXYZ")
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], q.inputs[0])
        a, b = N.math("SUBTRACT", N.math("MULTIPLY", q.outputs[0], 2.0), 1.0), N.math("SUBTRACT", N.math("MULTIPLY", q.outputs[1], 2.0), 1.0)
        d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", a, a), N.math("MULTIPLY", b, b)))
        n = N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], scale, 5, 0.66, 0.6)
        return N.math("MULTIPLY", N.ramp(N.math("ADD", d, N.math("MULTIPLY", N.math("SUBTRACT", n, 0.5), 1.5)), edge, 1.0, 1.0, 0.0), N.math("MULTIPLY", N.ramp(n, 0.2, 0.7, 0.5, 1.0), k))
    return surface(name, color, rough=(0.35, 0.65), dirt=0.3, alpha=fade)


def spotq(name, at, w, d, mat, turn=0, face="z"):
    """一片貼著地（z）或牆的髒"""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    P = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    if face == "z":
        V = [(at[0] + a * c - b * s, at[1] + a * s + b * c, at[2]) for a, b in P]
    elif face == "+x":
        V = [(at[0], at[1] + a, at[2] + b) for a, b in P]
    elif face == "-x":
        V = [(at[0], at[1] - a, at[2] + b) for a, b in P]
    else:
        V = [(at[0] + a, at[1], at[2] + b) for a, b in P]
    return new(name, V, [(0, 1, 2, 3)], mat, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])


def footprints(name, P, color="#1f1b13", k=0.4):
    """濕鞋踩出來的印子：前掌和後跟兩塊，花紋糊掉一半。不要一格一格排得很整齊，會像印上去的字"""
    def sole(N, v):
        q = N.add("ShaderNodeSeparateXYZ")
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], q.inputs[0])
        p = N.add("ShaderNodeNewGeometry").outputs["Position"]
        n = N.noise(p, 34, 5, 0.72, 0.5)
        rib = N.math("SINE", N.math("ADD", N.math("MULTIPLY", q.outputs[1], 95.0), N.math("MULTIPLY", N.noise(p, 12, 2), 7.0)))
        edge = N.ramp(N.math("ADD", N.math("ABSOLUTE", N.math("SUBTRACT", N.math("MULTIPLY", q.outputs[0], 2.0), 1.0)), N.math("MULTIPLY", n, 0.5)), 0.75, 1.15, 1.0, 0.0)
        return N.math("MULTIPLY", N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(rib, -0.6, 0.5, 0.35, 1.0), N.ramp(n, 0.36, 0.62)), edge), k)
    m, V, F, UV = surface(name, color, rough=(0.3, 0.6), alpha=sole), [], [], []
    for x, y, z, t, side in P:
        c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
        for lo, hi, half in ((-0.13, -0.065, 0.031), (-0.03, 0.135, 0.045)):
            k0, n = len(V), 12
            for i in range(n + 1):
                a = i / n
                v, h = lo + (hi - lo) * a, half * (0.35 + 0.65 * math.sin(math.pi * (0.12 + 0.76 * a)) ** 0.6)
                for e in (-1, 1):
                    u = e * h + side * 0.006 * math.cos(v * 12)
                    V.append((x + u * c - v * s, y + u * s + v * c, z))
                    UV.append(((e + 1) / 2, (v + 0.13) / 0.265))
            F += [(k0 + 2 * i, k0 + 2 * i + 1, k0 + 2 * i + 3, k0 + 2 * i + 2) for i in range(n)]
    return new(name, V, F, m, uv=UV)


def flatbox():
    """老闆腳下墊的紙箱：拆開攤平的一大片。四片箱蓋從中間切開、摺過的地方一條線、邊上還黏著半條膠帶，踩久了中間黑掉。
    只做一片咖啡色、加大片的深淺，會像一塊上過漆的木板"""
    L, W, H, top = 0.52, 0.32, 0.35, 0.0068                        # 箱子的長、寬、高。攤平之後兩面牆並排，上下各兩片箱蓋
    x0, x1, x2, g = -(L + W) / 2, -(L + W) / 2 + L, (L + W) / 2, random.Random(4)
    w2 = Wave(15)

    def grime(N, v, c):
        q, p = sep(N), N.add("ShaderNodeNewGeometry").outputs["Position"]
        x, y = N.math("DIVIDE", q[0], 0.4), N.math("DIVIDE", q[1], 0.25)
        d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", x, x), N.math("MULTIPLY", y, y)))
        n = N.math("MULTIPLY", N.math("SUBTRACT", N.noise(p, 12.0, 5, 0.7, 0.1), 0.5), 1.9)
        c = N.mix(N.math("MULTIPLY", N.ramp(N.math("ADD", d, n), 0.2, 1.25, 1.0, 0.0), 0.62), c, lin("#33291b"))
        c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(p, 16.0, 2, 0.4, 0.2), 0.6, 0.66), 0.45), c, lin("#4c3a22"))
        return N.mix(N.math("MULTIPLY", N.ramp(N.noise(p, 130.0, 3, 0.6), 0.56, 0.7), 0.35), c, lin("#2a2118"))
    m = surface("攤平的紙箱", "#a88c64", "Cardboard004", 0.5, keep=0.35, detail=0.8, rough=(0.72, 0.92), bump=0.0008, dirt=0.25, extra=grime)

    def piece(xa, xb, ya, yb, curl, lift=0.0):
        """一片：ya 那邊是摺線，yb 那邊是外面。curl 外緣翹多高，lift 靠右下的角再多翹一點"""
        def f(u, v):
            x, y = xa + (xb - xa) * u, ya + (yb - ya) * v
            e = 0.004 * w2(x * 3 + y) * (v > 0.96)
            return x, y + e, top - 0.0025 + 0.0005 * w2(x * 2 + y * 3) + curl * v ** 3 * (0.6 + 0.4 * w2(u * 1.3 + xa)) + lift * max(0.0, u + v - 1.35) ** 2
        return things.real(sheet("攤平的紙箱", f, 26, 12, m, 0.005))
    out = [piece(x0, x2, -H / 2, H / 2, 0.0)]
    for y, s_ in ((-H / 2, -1), (H / 2, 1)):
        out += [put(piece(x0 + 0.003, x1 - 0.004, y, y + s_ * W / 2, 0.007), (0, 0, 0), g.uniform(-0.5, 0.5)), put(piece(x1 + 0.004, x2 - 0.003, y, y + s_ * W / 2, 0.01, 0.05 if s_ > 0 else 0.0), (0, 0, 0), g.uniform(-0.6, 0.6))]
    cr, tp = surface("紙箱的摺線", "#5f4a2e", rough=(0.8, 0.95), alpha=lambda N, v: N.ramp(N.noise(v, 40, 3), 0.3, 0.65, 0.05, 0.5)), surface("踩髒的膠帶", "#8a6a42", rough=(0.2, 0.4), dirt=0.5, coat=0.3)
    out += [box("紙箱的摺線", (0, y, top + 0.0009), (L + W - 0.01, 0.0032, 0.0004), cr, r=0) for y in (-H / 2, H / 2)] + [box("紙箱的摺線", (x1, 0, top + 0.0009), (0.0032, H, 0.0004), cr, r=0)]
    out += [things.real(sheet("踩髒的膠帶", lambda u, v, xa=xa, xb=xb: (xa + (xb - xa) * u, H / 2 + W / 2 - 0.026 + 0.022 * v + 0.0015 * w2(u * 9 + v), top + 0.0085 + 0.003 * w2(u * 2)), 30, 2, tp, 0.0003)) for xa, xb in ((x0 + 0.004, x1 - 0.03),)]

    def print_():
        a_, q = np.zeros((300, 560)), random.Random(6)
        for i in range(4):
            kit.glyph(a_, 20 + i * 100, 20, 84, 12, q)
        for i in range(8):
            kit.glyph(a_, 24 + i * 50, 136, 38, 5, q)
        for x in (450, 505):                                       # 兩個朝上的箭頭
            for j in range(26):
                a_[20 + j, x - j // 1 + 0:x + j + 1] = 1
            a_[46:104, x - 9:x + 10] = 1
        a_[112:118, 424:540] = 1
        a_[200:204, 20:540] = 1
        return np.repeat(a_[..., None], 3, 2)

    def worn(N, v):
        t = N.add("ShaderNodeTexImage", image=goods.picture("紙箱上的印刷", print_()))
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], t.inputs[0])
        return N.math("MULTIPLY", t.outputs[0], N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 26, 4, 0.65), 0.45, 0.68, 0.82, 0.15))
    z = top + 0.0012
    ink = surface("紙箱上的印刷", "#33303a", rough=(0.7, 0.9), alpha=worn)
    out.append(new("紙箱上的印刷", [(0.06, 0.14, z), (-0.38, 0.14, z), (-0.38, -0.1, z), (0.06, -0.1, z)], [(0, 1, 2, 3)], ink, uv=[(0, 0), (1, 0), (1, 1), (0, 1)]))
    out.append(footprints("紙箱上的鞋印", [(-0.12, 0.0, z + 0.0003, 186, 1), (0.05, 0.03, z + 0.0003, 172, -1), (0.2, -0.02, z + 0.0003, 201, 1), (-0.27, -0.03, z + 0.0003, 160, -1), (0.34, 0.06, z + 0.0003, 250, 1)], "#231b11", 0.5))
    return out


def bagfilm():
    """紅白塑膠袋的膜：幾乎不吃光，一半彈回來、一半透過去，後面亮就整片亮起來。做成不透光的會像印了條紋的紙板，或一件圍裙"""
    name = "紅白塑膠袋的膜"
    if name in kit.MATS:
        return kit.MATS[name]
    import bpy
    m = kit.MATS[name] = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    N = kit.Nodes(m.node_tree)
    co, q = N.add("ShaderNodeTexCoord"), N.add("ShaderNodeSeparateXYZ")
    N.link(co.outputs["UV"], q.inputs[0])
    red = N.math("GREATER_THAN", N.math("FRACT", N.math("ADD", N.math("MULTIPLY", q.outputs[0], 11.0), 0.3)), 0.58)
    seal = N.math("MULTIPLY", N.math("GREATER_THAN", q.outputs[1], 0.958), N.math("LESS_THAN", q.outputs[1], 0.968))      # 袋底燙起來的那條線
    c = N.mix(N.math("MULTIPLY", seal, 0.35), N.mix(red, (0.86, 0.835, 0.765), (0.58, 0.055, 0.04)), (0.5, 0.47, 0.42))
    d, t, g, x = N.add("ShaderNodeBsdfDiffuse"), N.add("ShaderNodeBsdfTranslucent"), N.add("ShaderNodeBsdfGlossy", i_Roughness=0.2), N.add("ShaderNodeBsdfTransparent")
    bump = N.add("ShaderNodeBump", i_Strength=0.6, i_Distance=0.0006)
    N.link(N.noise(co.outputs["Object"], 120.0, 3, 0.6, 1.4), bump.inputs["Height"])
    for n in (d, t, g):
        N.link(bump.outputs[0], n.inputs["Normal"])
    N.link(c, d.inputs[0])
    N.link(c, t.inputs[0])
    body, thin, out = N.add("ShaderNodeMixShader", i_0=0.6), N.add("ShaderNodeMixShader"), N.add("ShaderNodeMixShader")
    N.link(d.outputs[0], body.inputs[1])
    N.link(t.outputs[0], body.inputs[2])
    N.link(N.ramp(red, 0.0, 1.0, 0.24, 0.1), thin.inputs[0])       # 沒印到的地方看得到一點後面
    N.link(body.outputs[0], thin.inputs[1])
    N.link(x.outputs[0], thin.inputs[2])
    f = N.add("ShaderNodeFresnel", i_IOR=1.5)
    N.link(bump.outputs[0], f.inputs["Normal"])
    N.link(N.math("MULTIPLY", f.outputs[0], 1.3, True), out.inputs[0])
    N.link(thin.outputs[0], out.inputs[1])
    N.link(g.outputs[0], out.inputs[2])
    N.link(out.outputs[0], N.add("ShaderNodeOutputMaterial").inputs[0])
    return m


def hung(at, turn=0, seed=1, W=0.105, H=0.36, bags=3):
    """掛在鉤子上的一疊紅白塑膠袋。一個袋子是前後兩片膜：兩個提把一起套在鉤子上，袋口擠在一起往下垂，看得到後面那片的裡面；
    鉤子附近是一束一束的摺子，越往下越散開，還有新袋子折過的印子。袋口開成一個平底的三角形、下緣筆直的話，看起來就是圍裙"""
    g, mat, out = np.random.default_rng(seed), bagfilm(), []
    n, rows = 40, 110
    tri = lambda v: 1 - 4 * np.abs(v - np.floor(v) - 0.5)          # 有稜有角的摺子
    z, c = np.linspace(0, H, rows + 1), np.linspace(0, 1, n + 1)
    wide = 0.009 + (W - 0.009) * (1 - np.exp(-(z / 0.085) ** 1.35))
    wave = lambda lo, hi: (g.uniform(lo, hi), g.uniform(lo, hi), g.uniform(0, TAU))
    fold = [(k, g.uniform(0, 1), g.uniform(-0.6, 0.6)) for k in (2.3, 3.7, 5.9)]
    slow = [wave(-3.2, 3.2) for _ in range(4)]
    for i in range(bags):
        own, sharp = [wave(-5, 5) for _ in range(3)], [(a := g.uniform(0, math.pi), g.uniform(9, 26), g.uniform(0, TAU), g.choice((-1, 1))) for _ in range(9)]
        dx, dz, lean, long = g.uniform(-0.004, 0.004), g.uniform(-0.004, 0.002), g.uniform(-1.4, 1.4), g.uniform(0.975, 1.02)
        for face in (-1, 1):
            zm, zc, hw = (0.142, 0.092, 0.03) if face < 0 else (0.112, 0.074, 0.024)
            hole = np.where(z < zc, hw * np.clip((z - 0.01) / (zc - 0.01), 0, 1) ** 1.3, hw * np.sqrt(np.clip(1 - ((z - zc) / (zm - zc)) ** 2, 0, 1)))
            V, T, I = [], [], np.zeros((rows + 1, 2, n + 1), int)
            for j in range(rows + 1):
                for k, side in enumerate((-1, 1)):
                    for u in range(n + 1):
                        if k and not u and hole[j] <= 0:
                            I[j, k, u] = I[j, 0, 0]
                            continue
                        I[j, k, u] = len(V)
                        x = side * (hole[j] + (wide[j] - hole[j]) * c[u])
                        V.append((x, z[j]))
                        T.append((0.5 + 0.5 * x / wide[j], z[j] / H))
            V = np.array(V)
            x, d = V[:, 0], V[:, 1]
            a = x / np.interp(d, z, wide)
            A = 0.0058 * np.exp(-d / 0.075) + 0.0016 * np.exp(-d / 0.35)
            y = sum(A / len(fold) * 1.6 * tri(k * a + p + t * d / H) for k, p, t in fold)
            y += 0.0075 * np.clip(d / 0.2, 0.15, 1) * sum(np.sin(p * a + q * d / H * 2 + r) for p, q, r in slow) / 4
            y += 0.0016 * sum(np.sin(p * a * 1.6 + q * d / H * 3 + r) for p, q, r in own) / 3
            for q, k, r, sg in sharp:                              # 塑膠膜捏過的硬摺痕
                y += sg * 0.0011 * np.clip(d / 0.1, 0.2, 1) * (1 - np.abs(np.sin((x * math.cos(q) + d * math.sin(q)) * k * 2.2 + r + 0.7 * np.sin(d * 31 + x * 17 + r)))) ** 7
            y += 0.0028 * np.exp(-np.abs(d - 0.245 - 0.02 * x) / 0.006) * (1 if i % 2 else -1) + 0.0016 * np.exp(-np.abs(a - 0.04) / 0.03) * np.clip((d - 0.14) / 0.05, 0, 1)
            full = 0.0011 + 0.0065 * np.sin(np.pi * np.clip(d / H, 0, 1)) ** 0.8 * (1 - a * a) + 0.012 * np.exp(-((d - zm) / 0.035) ** 2) * np.clip(1 - (a / 0.62) ** 2, 0, 1)
            y = y + face * full * (1.0 if i in (0, bags - 1) else 0.45) + 0.0042 * i
            hem = 0.0022 * np.sin(a * 4.3 + i) + 0.0035 * a * a
            low = -d * long - hem * np.clip(d / H, 0, 1) ** 6 + dz
            F = [(I[j, k, u], I[j, k, u + 1], I[j + 1, k, u + 1], I[j + 1, k, u]) for j in range(rows) for k in (0, 1) for u in range(n)]
            F = [f for f in F if len(set(f)) == 4]
            o = new("紅白塑膠袋", np.stack([x + dx * np.clip(d / 0.1, 0, 1), y, low], 1), [tuple(int(v) for v in f) for f in F], mat, True, uv=np.array(T), sharp=180)
            out += kit.move([o], (0, 0, 0), 0, (0, lean))
    out.append(tube("塑膠袋掛鉤", [(0, 0.006, 0.03), (0, -0.016, 0.0285), (0, -0.026, 0.012), (0, -0.018, -0.004), (0, 0.004, -0.006), (0, 0.022, -0.002)], 0.0018, M("舊鍍鉻")))
    return kit.move(fuse("一串塑膠袋", out), at, turn)


def loose71(S):
    """開關、插座、每一條線的兩頭、瓦斯管、地上的垃圾、牆上磨髒的地方。沒有這些，再髒的店看起來也像新的"""
    g, out = random.Random(71), []
    wx, L = 1.7498, "L1,L2"

    def only(obs, l):
        for o in obs:
            o["only"] = l
        return obs
    # 燈管的線：天花板明管從配電箱拉到每支燈
    grey = "#8d8873"
    cz = lambda pts, boxes=(): ceil_pipe(pts, boxes, grey)
    out += cz([(-1.72, 0.48), (-1.3, 0.48), (-1.3, 0.56), (0.3, 0.56), (0.3, 0.74)], [(-1.3, 0.56)]) + cz([(-1.3, 0.56), (-1.3, 2.44), (0.1, 2.44), (0.1, 2.69)], [(-1.3, 2.44)])
    out += cz([(-1.3, 2.44), (-1.3, 4.527)]) + cz([(-1.3, 4.793), (-1.3, 5.62), (-1.235, 5.62)]) + cz([(1.15, 4.715), (1.15, 4.89)])
    # 開關、插座
    out += stamp("雙開關", lambda: fu.switchplate(2), (-1.7497, 4.18, 1.3), 90) + stamp("單開關", lambda: fu.switchplate(1), (0.449, 4.92, 1.32), 90 + 180) + stamp("廁所門邊開關", lambda: fu.switchplate(1), (1.43, 4.6095, 1.22), 0)
    out += traces.conduit([(-1.748, 4.18, 1.34), (-1.748, 4.18, 3.046)], (1, 0), color=grey)
    for at, t in (((1.7497, 4.28, 1.32), -90), ((0.449, 5.86, 0.36), -90), ((-0.86, 6.4997, 0.42), 0), ((-1.7497, 0.98, 1.3), 90)):
        out += stamp("插座", fu.outlet, at, t)
    dark, white = M("黑線"), M("白線")
    plug = lambda at, t: stamp("插頭", lambda: [group("插頭", [slab("插頭", (0, -0.018, 0), (0.026, 0.026, 0.024), M("黑塑膠"), 0.007, 0.003)])], at, t)
    out += plug((1.7425, 4.304, 1.32), -90)                        # 壁扇自己帶了線和插座
    out += [kit.cable("電視電線", [(1.36, 4.594, 2.26), (1.46, 4.6, 2.05), (1.6, 4.604, 1.9), (1.7, 4.6, 1.74), (1.7385, 4.52, 1.58), (1.738, 4.36, 1.46), (1.735, 4.304, 1.35)], 0.0034, dark, None, 0.0012, 5, 6)]
    # 冰箱、神明燈的線
    out += [kit.cable("冰箱電線", [(0.419, 6.38, 0.14), (0.436, 6.3, 0.03), (0.438, 6.02, 0.02), (0.438, 5.9, 0.12), (0.434, 5.884, 0.334)], 0.0042, dark, None, 0.004, 80, 7)] + plug((0.4425, 5.884, 0.36), -90)
    out += [kit.cable("神明燈電線", [(-0.22, 6.4925, 1.69), (-0.212, 6.4895, 1.5), (-0.214, 6.4945, 1.2), (-0.222, 6.4945, 0.96), (-0.262, 6.4945, 0.77), (-0.36, 6.4945, 0.61), (-0.52, 6.4945, 0.495), (-0.7, 6.4945, 0.44), (-0.826, 6.485, 0.43)], 0.0018, dark, None, 0.003, 70, 8)] + plug((-0.836, 6.4925, 0.42), 0)
    # 攤車燈泡的線：沿著上面的架子到插座
    out += [kit.cable("攤車燈電線", [(-1.18, 0.5, 1.9705), (-1.18, 0.56, 1.968), (-0.8, 0.6, 1.966), (-0.4, 0.56, 1.968), (-0.4, 0.5, 1.9705)], 0.0032, dark, None, 0.002, 60, 9), kit.cable("攤車燈電線", [(-1.18, 0.56, 1.968), (-1.5, 0.75, 1.962), (-1.66, 0.862, 1.9), (-1.72, 0.92, 1.72), (-1.742, 0.95, 1.5), (-1.735, 0.956, 1.33)], 0.0032, dark, None, 0.003, 70, 10)] + plug((-1.7425, 0.956, 1.3), 90)
    # 瓦斯管：外面兩桶 → 沿著門邊進來 → 湯鍋爐和攤車
    hose = plastic("#a3562a", dirt=0.45)
    out += [tube("瓦斯管", kit.through([(-2.08, -0.555, 0.66), (-2.06, -0.62, 0.5), (-1.95, -0.52, 0.12), (-1.8, -0.3, 0.012), (-1.7, -0.05, 0.012), (-1.715, 0.5, 0.0105), (-1.71, 0.9, 0.0105), (-1.6, 0.98, 0.05), (-1.5, 0.995, 0.19)], 10), 0.0088, hose, smooth=False), tube("瓦斯管", kit.through([(-1.715, 0.62, 0.0105), (-1.712, 0.71, 0.09), (-1.7, 0.715, 0.4), (-1.664, 0.705, 0.52)], 10), 0.0088, hose, smooth=False), lathe("瓦斯三通", [(0, -0.014), (0.013, -0.014), (0.013, 0.014), (0, 0.014)], (-1.715, 0.61, 0.013), M("舊鍍鉻"), 18, tilt=(90, 0))]
    # 攤車：側面掛一串塑膠袋、橫桿上夾著點菜單、零錢盒、一捲收據紙、小計算機
    out += hung((0.16, 0.915, 1.6), 180, 4)
    wire = M("舊鍍鉻")                                             # 粗鐵絲繞柱子兩圈，往旁邊伸出來，彎成掛塑膠袋的鉤子
    out += [tube("綁鉤子的鐵絲", [(0.045 + a, 0.88 + b, z + 0.0015 * c) for a, b, c in ((-0.0148, -0.0148, 0), (0.0148, -0.0148, 1), (0.0148, 0.0148, 0), (-0.0148, 0.0148, -1))], 0.0014, wire, smooth=False, cyclic=True) for z in (1.6275, 1.6315)]
    out.append(tube("綁鉤子的鐵絲", [(0.0598, 0.89, 1.6295), (0.1, 0.8895, 1.6335), (0.145, 0.889, 1.634), (0.1585, 0.894, 1.633), (0.16, 0.909, 1.63)], 0.0018, wire))
    w1 = Wave(9)
    out += only([things.real(sheet("夾著的點菜單", lambda u, v, x=x, a=a: (x + (u - 0.5) * 0.055, 0.1306 + (0.002 + 0.004 * w1(u + v + a)) * v, 1.318 - 0.125 * v), 6, 10, desk.paper("橫線", "#c9c1a6", 20 + a), 0.00015)) for a, x in enumerate((-1.3, -1.22, -1.08))], L)
    peg = surface("木夾子", "#8f6f45", "ash_veneer", 0.2, keep=0.4, rough=(0.5, 0.75), dirt=0.45)
    out += only([put(box("木夾子", (0, 0, 0), (0.0095, 0.006, 0.055), peg, r=0.001), (x + 0.004, y, 1.325), 0, (t, 0)) for x in (-1.3, -1.22, -1.08) for y, t in ((0.1345, 5), (0.1065, -5))] + [rod("木夾子的彈簧", (x - 0.003, 0.1205, 1.331), (x + 0.011, 0.1205, 1.331), 0.0042, M("舊鍍鉻"), 14) for x in (-1.3, -1.22, -1.08)], L)
    pink = plastic("#8f3a45", dirt=0.45)
    out += kit.move([group("零錢盒", solid(traces.pan("零錢盒", 0.2, 0.13, 0.05, 0.02, pink, pink, 0.002) + [lathe("硬幣", [(0, 0.002), (0.0125, 0.002), (0.013, 0.0015), (0.013, 0)], (g.uniform(-0.08, 0.08), g.uniform(-0.045, 0.045), 0.0045 + 0.002 * (i % 5)), M(("舊鍍鉻", "不鏽鋼")[i % 2]), 22, tilt=(g.uniform(-14, 14), g.uniform(-14, 14))) for i in range(34)]))], (-0.155, 0.45, 0.8555), 6)
    # 桌上：醬油滴、碗底印、筷套、衛生紙
    for x, y, r, s in ((1.02, 3.24, 0.036, 3), (1.46, 3.13, 0.032, 5), (1.0, 1.9, 0.036, 6), (-1.32, 3.12, 0.034, 8), (1.36, -1.62, 0.036, 9)):
        out += traces.cupring(x, y, 0.7503, r, s, "#4a3418", 0.45)
    soy = SOY()
    out += [pool("滴到桌上的醬", x, y, 0.7502, r, soy, i, 0.0005, 1.3, 30 * i) for i, (x, y, r) in enumerate(((1.21, 3.4, 0.004), (1.228, 3.408, 0.0022), (1.05, 3.27, 0.003), (1.24, 1.71, 0.0045), (1.25, 1.735, 0.002), (-1.0, 3.34, 0.004), (1.13, -1.62, 0.004)))]
    slv = desk.paper(None, "#b9ab8d", 4)
    out += only([put(box("筷套", (0, 0, 0), (0.024, 0.16, 0.0006), slv, r=0), (x, y, 0.7508), t, (0, 1.2)) for x, y, t in ((1.24, 3.1, 34), (0.99, 1.62, -50))], L)
    out += only(kit.move([wad(0.029, 31, M("衛生紙"), 0.17)], (1.27, 1.93, 0.7502), 0), L)
    out += only(kit.move(saucer(), (1.3, 3.5, 0.7502), 20), L)
    out += only(kit.move([wad(0.032, 33, M("衛生紙"), 0.19)], (1.04, 3.42, 0.7502), 40), "L3")
    # 地上：衛生紙團、筷套、牙籤、菜渣、飯粒
    for i, (x, y, l) in enumerate(((1.35, 2.98, None), (0.86, 3.62, None), (-0.98, 3.46, "L2,L3"), (1.42, 1.62, None), (0.74, 2.1, "L3"), (-0.9, 2.86, "L3"), (0.9, -1.5, "L2,L3"), (1.32, -2.06, None))):
        q = kit.move([wad(g.uniform(0.025, 0.036), 40 + i, M("衛生紙"), g.uniform(0.14, 0.2))], (x, y, 0.0002), g.uniform(0, 360))
        out += only(q, l) if l else q
    out += [put(box("地上的筷套", (0, 0, 0), (0.024, 0.15, 0.0006), slv, r=0), (x, y, 0.0012), t, (0, 0.6)) for x, y, t in ((1.5, 3.32, 70), (0.98, 2.66, 15), (-1.4, 2.98, 120), (1.18, 1.72, 48))]
    out.append(bits("地上的菜渣", [(x + g.gauss(0, 0.12), y + g.gauss(0, 0.12), 0.0016, g.uniform(0.004, 0.012), g.uniform(0.003, 0.006), 0.002) for x, y in ((-0.6, 1.1), (-1.1, 1.0), (1.2, 3.4), (1.15, 1.9), (-1.2, 3.2), (-0.9, 1.5)) for _ in range(16)], surface("地上的菜渣", "#5d5a34", rough=(0.5, 0.8), dirt=0.5), 4))
    # 攤車後面老闆站的地方：壓扁的紙箱，踩黑了、吸了油
    out += kit.move(flatbox(), (-0.62, 1.31, 0), 3)
    # 牆上：手摸黑的開關邊、椅背磨髒、舊膠帶痕、貼過又撕掉的紙
    dirty, rub = stain("牆上的手印", "#4a3a22", 0.5, 9.0, 0.35), stain("椅背磨髒", "#5a4b33", 0.3, 5.0, 0.25)
    out += [spotq("牆上的手印", (-1.7488, 4.18, 1.27), 0.26, 0.34, dirty, face="+x"), spotq("牆上的手印", (0.4482, 4.92, 1.28), 0.24, 0.32, dirty, face="-x"), spotq("牆上的手印", (1.43, 4.6085, 1.18), 0.22, 0.32, dirty, face="-y"), spotq("椅背磨髒", (1.7486, 3.3, 0.95), 1.6, 0.5, rub, face="-x"), spotq("椅背磨髒", (1.7486, 1.8, 0.95), 1.1, 0.5, rub, face="-x"), spotq("椅背磨髒", (-1.7486, 3.25, 0.95), 1.2, 0.5, rub, face="+x")]
    out += stamp("撕掉的膠帶", lambda: traces.ghost(0.16, 0.22, 5), (-1.749, 3.72, 1.92), 90) + stamp("撕掉的膠帶", lambda: traces.ghost(0.16, 0.22, 5), (1.749, 1.1, 1.62), -90)
    # 黏蠅紙：從天花板垂下來，黏了幾隻
    amber = surface("黏蠅紙", "#8a6420", rough=(0.12, 0.3), coat=0.4, dirt=0.3)
    F = [(0.62, 1.95), ]
    for x, y in F:
        out += [things.real(sheet("黏蠅紙", lambda u, v, x=x, y=y: (x + (u - 0.5) * 0.042 * math.cos(v * 7.0), y + (u - 0.5) * 0.042 * math.sin(v * 7.0), 3.0 - 0.62 * v), 4, 60, amber, 0.0003)), rod("黏蠅紙線", (x, y, 3.0), (x, y, 3.05), 0.0006, M("白線"), 6), rod("黏蠅紙筒", (x, y, 2.345), (x, y, 2.385), 0.0125, M("紙箱"), 18)]
        fly = surface("死蒼蠅", "#15130f", rough=(0.3, 0.6))
        for i in range(12):
            v = g.uniform(0.1, 0.95)
            q, e = v * 7.0, g.uniform(-0.017, 0.017)
            out.append(put(blob("死蒼蠅", 0.0062, 0.0036, 0.003, fly, i, 0.05, 10, 5), (x + e * math.cos(q) - 0.0012 * math.sin(q), y + e * math.sin(q) + 0.0012 * math.cos(q), 3.0 - 0.62 * v), math.degrees(q), (90, g.uniform(0, 180))))
    out += backroom(g) + privy(g) + outside(g)
    return solid(out)


def ceil_pipe(pts, boxes=(), color="#8d8873", z=3.05, r=0.0105):
    """天花板下面的明管：貼著天花板走，每 70 公分一個管夾、轉角一個分線盒"""
    m, st = surface("明管 " + color, color, rough=(0.42, 0.6), dirt=0.45, spots=0.3), M("舊鍍鉻")
    q = z - r - 0.002
    out = [desk.bent("明管", [(x, y, q) for x, y in pts], r, m, 0.045)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d = math.hypot(x1 - x0, y1 - y0)
        for i in range(int(d / 0.7) + (d > 0.3)):
            t = min(0.9, (0.2 + 0.7 * i) / d)
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            u = ((y0 - y1) / d, (x1 - x0) / d)
            out.append(fu.ribbon("管夾", [(x + u[0] * a, y + u[1] * a, z - 0.001 - b) for a, b in ((-r - 0.016, 0), (-r - 0.002, 0), (-r - 0.0014, r + 0.002), (0, 2 * r + 0.0035), (r + 0.0014, r + 0.002), (r + 0.002, 0), (r + 0.016, 0))], [((x1 - x0) / d, (y1 - y0) / d, 0)] * 7, 0.015, 0.0014, st))
    out += [box("分線盒", (x, y, z - 0.019), (0.088, 0.088, 0.037), m, r=0.006) for x, y in boxes]
    return [group("天花板明管", solid(out))]


def backroom(g):
    """後面：牆上掛的菜刀架、水管、地上的水、抽油煙的油垢、靠牆的拖板"""
    out = []
    # 水管：從後牆接到水槽水龍頭
    pv = surface("水管灰", "#8d8f8a", rough=(0.4, 0.6), dirt=0.6)
    out += [desk.bent("牆上的水管", [(-1.7394, 5.36, 0.91), (-1.7394, 5.36, 0.885), (-1.7394, 6.06, 0.885), (-1.7394, 6.06, 0.0)], 0.0104, pv, 0.02)] + [fu.ribbon("管夾", [(-1.7485 + b, 6.06 + a, z) for a, b in ((-0.026, 0), (-0.0125, 0), (-0.0125, 0.0212), (0.0125, 0.0212), (0.0125, 0), (0.026, 0))], [(0, 0, 1)] * 6, 0.014, 0.0014, M("舊鍍鉻")) for z in (0.7,)]
    # 牆上：吊著的湯杓、漏杓、剪刀
    st = tin("湯杓", 0.3)
    out.append(rod("掛廚具的桿子", (-0.92, 6.44, 1.74), (-0.36, 6.44, 1.74), 0.0055, st, 14))
    out += [rod("掛廚具的桿座", (x, 6.5, 1.74), (x, 6.44, 1.74), 0.0045, st, 12) for x in (-0.9, -0.38)]
    for i, (x, L, r) in enumerate(((-0.83, 0.33, 0.048), (-0.68, 0.28, 0.036), (-0.5, 0.36, 0.055))):
        out += [tube("廚具掛鉤", [(x, 6.44, 1.7255), (x, 6.4325, 1.733), (x, 6.4325, 1.744), (x, 6.44, 1.748), (x, 6.4475, 1.742), (x, 6.445, 1.70)], 0.0022, st), rod("掛著的湯杓", (x, 6.445, 1.705), (x + 0.004, 6.446, 1.74 - L), 0.0042, st, 12), put(lathe("掛著的湯杓頭", [(r, 0.0), (r * 0.94, -r * 0.35), (r * 0.7, -r * 0.62), (r * 0.35, -r * 0.76), (0, -r * 0.8), (0, -r * 0.8 + 0.001), (r * 0.36, -r * 0.74), (r * 0.72, -r * 0.6), (r * 0.965, -r * 0.33), (r * 1.02, 0.0005)], (0, 0, 0), st, 32), (x + 0.004, 6.446 - r * 0.2, 1.74 - L - r * 0.93), 0, (72, 0))]
    # 後面角落：兩箱紙碗
    out += kit.move(ow.carton(0.33, 0.26, 0.24, 9), (0.27, 5.188, 0), 3) + kit.move(ow.carton(0.3, 0.24, 0.2, 14), (0.272, 5.186, 0.2405), -4)   # 夾在凳子和冰箱門中間：再往裡面，冰箱門打開會撞到
    # 油垢往下流：碗架和湯鍋後面的牆
    gr = stain("油垢", "#3d2a12", 0.75, 6.0, 0.4)
    out += [spotq("油垢", (-1.7484, 1.24, 1.25), 0.9, 1.0, gr, face="+x"), spotq("油垢", (-1.7484, 0.62, 1.55), 0.9, 0.9, gr, face="+x")]
    out += [spotq("地上的油", (-0.95, 1.95, 0.0005), 1.2, 0.9, stain("地上的油", "#17120b", 0.7, 5.0, 0.35)), spotq("地上的油", (-1.05, 1.1, 0.0006), 1.1, 0.7, stain("地上的油", "#17120b"))]
    return out


def privy(g):
    """廁所：地上的煙蒂、濕掉的衛生紙、鞋印、紙板，牆上的塗鴉和掛鉤"""
    out, z = [], 0.0004
    for i, (x, y) in enumerate(((0.98, 5.62), (0.9, 5.78), (1.02, 5.86), (1.36, 5.7), (0.84, 5.44), (1.4, 6.02), (0.78, 5.92))):
        out += stamp(("煙蒂", i % 3), lambda: butt(i % 3), (x, y, z), g.uniform(0, 360))
    # 濕掉踩爛的衛生紙：貼在地上，半透明
    for i, (x, y, r) in enumerate(((0.94, 5.32, 0.055), (1.33, 5.56, 0.045), (0.82, 5.7, 0.05), (1.44, 5.74, 0.04))):
        out += soggy(x, y, r, 80 + i)
    for i, (x, y) in enumerate(((1.42, 5.66), (1.38, 5.93), (1.62, 5.62), (0.9, 6.1))):
        out += kit.move([wad(g.uniform(0.027, 0.037), 90 + i, M("衛生紙"), g.uniform(0.15, 0.2))], (x, y, 0.0002), g.uniform(0, 360))
    out.append(footprints("廁所鞋印", [(0.96, 4.95, 0.0007, 6, 1), (1.12, 5.12, 0.0007, -4, -1), (0.98, 5.38, 0.0007, 8, 1), (1.17, 5.5, 0.0007, 2, -1), (1.05, 5.7, 0.0007, -10, 1), (1.3, 5.3, 0.0007, 172, 1), (0.86, 5.17, 0.0007, 186, -1)], "#17140d", 0.42))
    # 地上的黃漬、牆角的黑
    out += [spotq("馬桶邊的黃漬", (1.18, 5.72, 0.0003), 0.6, 0.42, stain("馬桶邊的黃漬", "#5d4312", 0.8, 9.0, 0.4)), spotq("地上的黑垢", (0.72, 5.0, 0.0003), 0.5, 0.6, stain("地上的黑垢", "#14120c", 0.75, 8.0, 0.35)), spotq("地上的黑垢", (1.6, 5.2, 0.0003), 0.42, 0.6, stain("地上的黑垢", "#14120c"))]
    # 地排：鏽掉的蓋子、一團頭髮和衛生紙屑
    r_ = M("鏽鐵")
    out += [slab("地排", (0.98, 5.02, 0.0016), (0.11, 0.11, 0.003), r_, 0.004, 0.001)] + [box("地排孔", (0.945 + 0.0175 * i, 5.02, 0.0033), (0.007, 0.076, 0.0004), M("亮黑"), r=0) for i in range(5)]
    # 門後面、牆上的東西：掛鉤、奇異筆塗鴉、磁磚裂縫
    out += [slab("牆上掛鉤", (1.7475, 4.86, 1.62), (0.005, 0.03, 0.05), M("鏽鐵"), 0.006, 0.001, face="x"), tube("牆上掛鉤", [(1.744, 4.86, 1.612), (1.722, 4.86, 1.606), (1.714, 4.86, 1.62), (1.716, 4.86, 1.632)], 0.0028, M("鏽鐵"))]
    pen = surface("奇異筆", "#1c2030", rough=(0.4, 0.6), alpha=lambda N, v: N.ramp(N.noise(v, 60, 3), 0.25, 0.5, 0.5, 0.9))
    for k_, (y, z_, w, n) in enumerate(((5.98, 1.28, 0.05, 4), (6.12, 1.06, 0.035, 5))):
        for i in range(n):
            q, P = random.Random(k_ * 10 + i), []
            for _ in range(q.randint(3, 5)):
                a, b = q.random(), q.random()
                P.append((0.5506, y + i * w * 1.15 + w * a * 0.9, z_ + w * b + 0.004 * i))
            out.append(tube("牆上塗鴉", P, 0.0013, pen))
    # 磁磚：裂了兩塊、補過水泥
    ck = surface("磁磚裂縫", "#1d1a13", rough=(0.8, 1.0))
    out += [tube("磁磚裂縫", [(1.7494, 5.42 + a, 0.62 + b) for a, b in ((0, 0), (0.03, 0.05), (0.024, 0.09), (0.06, 0.15), (0.052, 0.2))], 0.0008, ck, smooth=False), tube("磁磚裂縫", [(1.7494, 5.474, 0.77), (1.7494, 5.52, 0.79), (1.7494, 5.55, 0.774)], 0.0007, ck, smooth=False), tube("磁磚裂縫", [(1.18 + a, 6.4994, 1.22 + b) for a, b in ((0, 0), (0.04, 0.03), (0.036, 0.08), (0.09, 0.12))], 0.0008, ck, smooth=False)]
    return out


def outside(g):
    """騎樓：地上的煙蒂和水漬、門口一塊踩髒的紙板、柱子邊的垃圾袋、招牌的電線"""
    out = []
    for i, (x, y) in enumerate(((0.62, -2.1), (0.74, -1.5), (1.5, -2.3), (-0.5, -2.5), (0.3, -1.1), (-1.3, -1.9), (1.62, -1.32))):
        out += stamp(("煙蒂", i % 3), lambda: butt(i % 3), (x, y, 0.0004), g.uniform(0, 360))
    grime = stain("騎樓的油漬", "#1a150d", 0.65, 5.0, 0.35)
    out += [spotq("騎樓的油漬", (-0.8, -0.56, 0.0005), 1.9, 0.86, grime), spotq("騎樓的油漬", (1.1, -1.75, 0.0005), 1.3, 1.2, grime), spotq("騎樓的油漬", (-2.32, -0.75, 0.0005), 1.1, 0.8, grime)]
    out += kit.move(ow.carton(0.4, 0.3, 0.26, 21), (2.52, -0.72, 0), 8)
    # 招牌的電線：從燈箱後面走到門楣的管子
    out += traces.conduit([(1.55, -0.122, 3.13), (1.55, -0.122, 3.39)], (0, -1), color="#8d8873") + [box("招牌接線盒", (1.55, -0.1365, 3.1), (0.08, 0.032, 0.08), surface("明管 #8d8873", "#8d8873", rough=(0.42, 0.6), dirt=0.45, spots=0.3), r=0.004)]
    return out


DO["SET71"]["最後"] = [loose71]
SHELL = {"SET71": eatery_shell}
SKY = {"SET71": {"L1": dict(az=196, el=57), "L2": dict(sky=(0.30, 0.34, 0.6), power=0.06, sunp=0), "L3": dict(sky=(0.36, 0.38, 0.5), power=0.02, sunp=0)}}
