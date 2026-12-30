"""店面篇共用的東西：包裹、寄件標籤、塑膠籃、圓凳、空白海報、亮著的小螢幕。三家店都從這裡拿。
標籤上的條碼和方塊都是亂數排的，掃不出東西；沒有字、沒有店名、沒有商標，字後製才貼。
每一件都做在原點，底貼著桌面，正面朝 -y，擺到哪裡由 rooms.stamp 決定。"""
import json
import math
import random

import bpy
import numpy as np

import desk
import kit
import officeware as ow
import rooms
import things
import traces
from kit import Nodes, box, group, lathe, lin, loft, new, put, rod, slab, surface, tube
from rooms import join
from things import M, TAU, Wave, plastic, sheet


def solid(obs):
    """曲線和修飾都算進去，才能併成一個"""
    return [things.real(o) if o.type != "MESH" or o.modifiers else o for o in obs]


def fuse(name, obs):
    """併成一個，貼圖的位置留著。kit.group 會把貼圖位置丟掉，標籤、海報、螢幕要用這個；有貼圖的要排前面，Blender 才會留"""
    obs = solid(obs)
    return [join(name, sorted(obs, key=lambda o: not o.data.uv_layers))]


# ---------- 圖：標籤、海報、螢幕 ----------
def picture(key, a):
    """一張圖。a 是 (高, 寬, 3)，0 到 1，照螢幕上看到的顏色"""
    if key in bpy.data.images:
        return bpy.data.images[key]
    h, w = a.shape[:2]
    im = bpy.data.images.new(key, w, h)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(a[::-1], 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def rgb(c):
    return np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def soften(a, n=1):
    """糊一點點，邊邊才不會像電腦畫的"""
    k = np.array([1, 2, 1]) / 4
    for _ in range(n):
        for ax in (0, 1):
            a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 1, mode="edge"), k, "valid"), ax, a)
    return a


def disc(a, x, y, r, c):
    Y, X = np.ogrid[:a.shape[0], :a.shape[1]]
    a[(X - x) ** 2 + (Y - y) ** 2 < r * r] = c


def patch(a, x0, y0, x1, y1, c, r=0):
    """圓角的色塊"""
    x0, y0, x1, y1 = (int(v) for v in (x0, y0, x1, y1))
    if not r:
        a[y0:y1, x0:x1] = c
        return
    Y, X = np.ogrid[y0:y1, x0:x1]
    dx, dy = np.maximum(np.maximum(x0 + r - X, X - (x1 - 1 - r)), 0), np.maximum(np.maximum(y0 + r - Y, Y - (y1 - 1 - r)), 0)
    a[y0:y1, x0:x1][dx * dx + dy * dy <= r * r] = c


def lines(a, x0, x1, y0, y1, step, t, c, g, lo=0.45):
    """灰灰的幾條線，看得出這裡有字，但是沒有字"""
    for y in range(int(y0), int(y1), int(step)):
        a[y:y + t, int(x0):int(x0 + (x1 - x0) * g.uniform(lo, 1.0))] = c


def label_art(seed):
    """寄件標籤：上面一條長條碼、一個粗框（取件碼，留白）、一塊方塊碼、幾條灰線。條碼是亂數，掃不出東西"""
    g = np.random.default_rng(seed + 400)
    a = np.ones((600, 400))

    def bars(x0, x1, y0, y1):
        x = x0
        while x < x1:
            n = int(g.integers(2, 7))
            a[y0:y1, x:min(x + n, x1)] = 0.1
            x += n + int(g.integers(2, 7))
    bars(38, 362, 34, 112)
    a[122:128, 120:280] = 0.55
    for x0, y0, x1, y1 in ((24, 146, 376, 152), (24, 256, 376, 262), (24, 146, 30, 262), (370, 146, 376, 262)):
        a[y0:y1, x0:x1] = 0.12
    a[146:262, 214:217] = 0.2
    n, s = 23, 6
    q = (g.random((n, n)) > 0.52) * 1.0
    for y, x in ((0, 0), (0, n - 7), (n - 7, 0)):                  # 三個角的框框
        q[y:y + 7, x:x + 7] = 0
        q[y + 1:y + 6, x + 1:x + 6] = 1
        q[y + 2:y + 5, x + 2:x + 5] = 0
    a[286:286 + n * s, 34:34 + n * s] = np.kron(q, np.ones((s, s))) * 0.88 + 0.1
    for y in range(292, 424, 20):
        a[y:y + 6, 200:200 + int(170 * g.uniform(0.4, 1.0))] = 0.5
    a[444:447, 24:376] = 0.25
    for y in range(462, 500, 18):
        a[y:y + 5, 30:30 + int(330 * g.uniform(0.5, 1.0))] = 0.55
    bars(60, 340, 516, 570)
    return soften(a)[..., None].repeat(3, 2)


def inked(name, art, base="#d9d7d0", rough=(0.42, 0.6), dirt=0.08, coat=0.0, soft=0.0):
    """印了東西的紙、貼紙：圖照 UV 貼。art 是函數，第一次用到才畫"""
    if name in kit.MATS:
        return kit.MATS[name]

    def ink(N, vec, c):
        t = N.add("ShaderNodeTexImage", image=picture(name, art()))
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], t.inputs[0])
        return N.mix(1.0, c, t.outputs[0], "MULTIPLY")
    return surface(name, base, "Paper001", 0.3, detail=0.25, rough=rough, bump=0.00006, dirt=dirt, extra=ink, coat=coat, soft=soft)


def labelmat(seed=0):
    return inked("寄件標籤 %d" % (seed % 6), lambda: label_art(seed % 6), "#d4d2cb")


SQ = np.array([(0, 0), (1, 0), (1, 1), (0, 1)])


def card(name, w, h, mat, at=(0, 0, 0), turn=0, tilt=(0, 0)):
    """一張平平的圖，朝 -y，中心在 at"""
    o = new(name, [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [(0, 1, 2, 3)], mat, uv=SQ)
    return put(o, at, turn, tilt)


# ---------- 海報（留白） ----------
def poster_art(kind, main="#c4572b", seed=1, w=480, h=680):
    """沒有字的海報。步驟：四格小圖；廣告：一大塊顏色和圓；價目：一格一格；注意：一個大圓"""
    g = np.random.default_rng(seed)
    a = np.ones((h, w, 3)) * rgb("#e6e2d8")
    m, dk, lt = rgb(main), np.array([0.45, 0.43, 0.4]), np.array([0.78, 0.76, 0.71])
    if kind == "步驟":
        patch(a, 0, 0, w, h * 0.17, m)
        patch(a, w * 0.14, h * 0.065, w * 0.86, h * 0.105, m * 0.55 + 0.45)
        n = 4 if h > w else 3
        for i in range(n):
            y0 = h * (0.2 + 0.78 * i / n)
            y1 = y0 + h * 0.78 / n * 0.88
            patch(a, w * 0.06, y0, w * 0.94, y1, np.array([0.95, 0.94, 0.91]), 12)
            r = (y1 - y0) * 0.33
            x, y = w * 0.06 + r * 1.6, (y0 + y1) / 2
            disc(a, x, y, r, m * 0.75 + 0.22)
            k = i % 4                                              # 圓圈裡的小圖：箱子、手機、單子、勾勾
            if k == 0:
                patch(a, x - r * 0.5, y - r * 0.35, x + r * 0.5, y + r * 0.45, np.ones(3) * 0.93)
                patch(a, x - r * 0.07, y - r * 0.35, x + r * 0.07, y + r * 0.05, m)
            elif k == 1:
                patch(a, x - r * 0.3, y - r * 0.55, x + r * 0.3, y + r * 0.55, np.ones(3) * 0.93, 4)
                patch(a, x - r * 0.21, y - r * 0.4, x + r * 0.21, y + r * 0.32, m * 0.8 + 0.1)
            elif k == 2:
                patch(a, x - r * 0.38, y - r * 0.5, x + r * 0.38, y + r * 0.5, np.ones(3) * 0.93)
                lines(a, x - r * 0.28, x + r * 0.28, y - r * 0.32, y + r * 0.4, max(3, r * 0.2), 2, dk + 0.2, g)
            else:
                for t in np.linspace(0, 1, 60):
                    disc(a, x - r * 0.4 + r * 0.3 * t, y + r * 0.35 * t, r * 0.09, np.ones(3) * 0.95)
                    disc(a, x - r * 0.1 + r * 0.55 * t, y + r * 0.35 - r * 0.75 * t, r * 0.09, np.ones(3) * 0.95)
            lines(a, x + r * 1.5, w * 0.88, y0 + (y1 - y0) * 0.28, y1 - (y1 - y0) * 0.18, max(8, (y1 - y0) * 0.22), max(3, int((y1 - y0) * 0.06)), dk + 0.18, g)
    elif kind == "廣告":
        Y = np.linspace(0, 1, h)[:, None, None]
        a[:] = m * (1 - Y * 0.35) + 0.1 * Y
        disc(a, w * g.uniform(0.3, 0.7), h * 0.42, w * 0.33, m * 0.45 + 0.5)
        disc(a, w * g.uniform(0.35, 0.65), h * 0.45, w * 0.22, m * 0.25 + 0.72)
        patch(a, w * 0.1, h * 0.76, w * 0.9, h * 0.84, np.array([0.93, 0.91, 0.86]), 10)
        patch(a, w * 0.2, h * 0.88, w * 0.8, h * 0.915, m * 0.5 + 0.42, 8)
    elif kind == "價目":
        patch(a, 0, 0, w, h * 0.13, m)
        for i in range(7):
            y = h * (0.18 + 0.112 * i)
            patch(a, w * 0.06, y + h * 0.09, w * 0.94, y + h * 0.093, lt)
            patch(a, w * 0.08, y + h * 0.03, w * (0.3 + 0.2 * g.random()), y + h * 0.052, dk + 0.15)
            patch(a, w * 0.72, y + h * 0.026, w * 0.9, y + h * 0.056, m * 0.7 + 0.2)
    elif kind == "注意":
        disc(a, w / 2, h * 0.36, w * 0.3, m)
        disc(a, w / 2, h * 0.36, w * 0.25, np.array([0.93, 0.92, 0.88]))
        patch(a, w * 0.44, h * 0.24, w * 0.56, h * 0.42, dk, 6)
        disc(a, w / 2, h * 0.465, w * 0.05, dk)
        lines(a, w * 0.14, w * 0.86, h * 0.68, h * 0.92, h * 0.065, max(4, int(h * 0.018)), dk + 0.15, g, 0.6)
    return soften(a)


def poster(w, h, kind="步驟", main="#c4572b", seed=1, tape=True, near=False):
    """貼在牆上的海報（留白），背貼牆、朝 -y：護貝過，有點反光，四個角膠帶，其中一角翹起來。
    near 是會拍特寫的：貼住的角壓平，不然紙角會從膠帶穿出來（遠遠看不到）"""
    pw, ph = (480, int(480 * h / w)) if h > w else (int(480 * w / h), 480)
    m = inked(f"海報 {kind}{main}{seed}{pw}x{ph}", lambda: poster_art(kind, main, seed, pw, ph), "#d6d3ca", (0.2, 0.36), 0.1, 0.15, 0.003)
    c = random.Random(seed)
    k = [c.uniform(0.0, 0.35) * (0.1 if near else 1) for _ in range(4)]
    k[seed % 4] = 1.0

    def f(u, v):
        e = sum(q * max(0, s) ** 2 for q, s in zip(k, (u + v - 1.72, u - v - 0.72, v - u - 0.72, 0.28 - u - v)))
        return (u - 0.5) * w, -0.0016 - 0.09 * e, (v - 0.5) * h
    out = [sheet("海報（留白）", f, 26, 30, m, 0.0004)]
    if tape:
        t = surface("透明膠帶", "#cdbf95", rough=(0.12, 0.25), dirt=0.2)
        for i, (x, z) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
            if k[i] < 0.9:
                out.append(box("膠帶", (x * (w / 2 - 0.004), -0.0024, z * (h / 2 - 0.004)), (0.04, 0.0006, 0.016), t, r=0, tilt=(0, -x * z * 42)))
    return fuse("海報（留白）", out)


# ---------- 亮著的螢幕（沒有字） ----------
def screen_art(kind, seed=1, w=360, h=480, main="#c4572b"):
    g = np.random.default_rng(seed)
    m, a = rgb(main), np.ones((h, w, 3)) * np.array([0.93, 0.94, 0.95])
    gr = np.array([0.74, 0.76, 0.78])
    if kind == "報到":                                             # 上面一條橘的、三顆大按鈕，按鈕上只有小圖
        patch(a, 0, 0, w, h * 0.14, m)
        patch(a, w * 0.3, h * 0.05, w * 0.7, h * 0.09, m * 0.5 + 0.5, 6)
        for i in range(3):
            y = h * (0.2 + 0.245 * i)
            patch(a, w * 0.08, y, w * 0.92, y + h * 0.2, m if i == 0 else m * 0.35 + 0.62, 16)
            disc(a, w * 0.24, y + h * 0.1, h * 0.055, np.ones(3) * 0.97)
            patch(a, w * 0.42, y + h * 0.075, w * 0.8, y + h * 0.125, np.ones(3) * (0.97 if i == 0 else 0.88), 6)
    elif kind == "收銀":
        patch(a, 0, 0, w, h * 0.09, m * 0.9)
        for i in range(9):
            y = h * (0.13 + 0.07 * i)
            patch(a, w * 0.03, y, w * 0.46, y + h * 0.045, np.ones(3) * (0.84 if i % 2 else 0.9))
        for i in range(12):
            x, y = w * (0.51 + 0.16 * (i % 3)), h * (0.13 + 0.155 * (i // 3))
            patch(a, x, y, x + w * 0.14, y + h * 0.13, (np.array([0.62, 0.72, 0.78]), m * 0.4 + 0.55, np.array([0.8, 0.8, 0.74]), gr)[int(g.integers(0, 4))], 6)
        patch(a, w * 0.51, h * 0.79, w * 0.97, h * 0.93, m, 8)
        patch(a, w * 0.03, h * 0.79, w * 0.46, h * 0.93, np.ones(3) * 0.8, 8)
    elif kind == "叫號":                                           # 一大格（現在的號碼，留白），右邊一排小格
        a[:] = np.array([0.12, 0.13, 0.15])
        patch(a, 0, 0, w, h * 0.15, m)
        patch(a, w * 0.04, h * 0.22, w * 0.6, h * 0.93, np.array([0.93, 0.92, 0.88]), 10)
        for i in range(4):
            patch(a, w * 0.65, h * (0.22 + 0.182 * i), w * 0.96, h * (0.22 + 0.182 * i + 0.15), np.array([0.5, 0.5, 0.5]) + 0.1 * (i == 0), 6)
    elif kind == "寄件":
        patch(a, 0, 0, w, h * 0.12, m)
        patch(a, w * 0.14, h * 0.2, w * 0.86, h * 0.56, np.ones(3) * 0.99, 10)
        patch(a, w * 0.2, h * 0.26, w * 0.8, h * 0.33, np.ones(3) * 0.86, 6)
        patch(a, w * 0.2, h * 0.4, w * 0.8, h * 0.5, m, 10)
        for i in range(9):
            x, y = w * (0.2 + 0.21 * (i % 3)), h * (0.61 + 0.115 * (i // 3))
            patch(a, x, y, x + w * 0.18, y + h * 0.095, np.ones(3) * 0.86, 6)
    elif kind == "班表":                                           # 一格一格的班表：淡淡的色塊
        patch(a, 0, 0, w, h * 0.12, np.array([0.33, 0.42, 0.38]))
        for r in range(7):
            for c in range(6):
                q = (np.ones(3) * 0.9, np.array([0.72, 0.82, 0.74]), np.array([0.9, 0.82, 0.66]), np.ones(3) * 0.9, np.array([0.76, 0.8, 0.88]))[int(g.integers(0, 5))]
                patch(a, w * (0.03 + 0.158 * c), h * (0.16 + 0.118 * r), w * (0.03 + 0.158 * c + 0.145), h * (0.16 + 0.118 * r + 0.1), q, 3)
    elif kind == "點單":
        a[:] = np.array([0.95, 0.94, 0.91])
        patch(a, 0, 0, w * 0.17, h, np.array([0.3, 0.36, 0.32]))
        for i in range(6):
            patch(a, w * 0.03, h * (0.06 + 0.15 * i), w * 0.14, h * (0.06 + 0.15 * i + 0.1), np.array([0.42, 0.5, 0.45]) + 0.2 * (i == 1), 6)
        for i in range(12):
            x, y = w * (0.2 + 0.2 * (i % 4)), h * (0.06 + 0.29 * (i // 4))
            patch(a, x, y, x + w * 0.18, y + h * 0.26, np.ones(3), 8)
            disc(a, x + w * 0.09, y + h * 0.1, min(w, h) * 0.065, (np.array([0.62, 0.46, 0.32]), np.array([0.82, 0.72, 0.56]), np.array([0.5, 0.58, 0.44]), np.array([0.75, 0.55, 0.45]))[int(g.integers(0, 4))])
            patch(a, x + w * 0.03, y + h * 0.2, x + w * 0.15, y + h * 0.225, np.ones(3) * 0.78)
    return soften(a)


def litscreen(name, art, power):
    """亮著的螢幕，顏色照圖。power 是 {時段: 多亮}，沒寫的時段是黑的，會反光"""
    if name in kit.MATS:
        return kit.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    kit.MATS[name] = m
    N = Nodes(m.node_tree)
    t = N.add("ShaderNodeTexImage", image=picture(name, art()))
    N.link(N.add("ShaderNodeTexCoord").outputs["UV"], t.inputs[0])
    e, v = N.add("ShaderNodeEmission"), N.add("ShaderNodeValue")
    v.name = "power"
    N.link(t.outputs[0], e.inputs[0])
    N.link(v.outputs[0], e.inputs[1])
    off = N.add("ShaderNodeBsdfPrincipled", i_Roughness=0.09)
    off.inputs["Base Color"].default_value = (0.006, 0.006, 0.007, 1)
    add, out = N.add("ShaderNodeAddShader"), N.add("ShaderNodeOutputMaterial")
    N.link(e.outputs[0], add.inputs[0])
    N.link(off.outputs[0], add.inputs[1])
    N.link(add.outputs[0], out.inputs[0])
    m["lit"] = json.dumps({l: float(power.get(l, 0)) for l in rooms.LIGHTS})
    return m


def on(p, power):
    """尺寸表裡 on 寫的時段才亮"""
    return {l: power for l in p.get("on", [])}


# ---------- 包裹 ----------
def film(color, rough=(0.24, 0.4), crease=0.0016):
    """不透光的塑膠寄件袋：一點點亮，表面一條一條細皺"""
    name = "寄件袋 " + color
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = rooms.blank_mat(name)
    k = N.add("ShaderNodeVectorMath", operation="ADD")
    r = N.add("ShaderNodeObjectInfo").outputs["Random"]
    N.link(N.add("ShaderNodeTexCoord").outputs["Object"], k.inputs[0])
    N.link(N.xyz(N.math("MULTIPLY", r, 7.1), N.math("MULTIPLY", r, 3.3), 0.0), k.inputs[1])
    v = k.outputs[0]
    ridge = lambda s, w, p: N.math("POWER", N.math("SUBTRACT", 1.0, N.math("ABSOLUTE", N.math("SUBTRACT", N.math("MULTIPLY", N.noise(v, s, 2, 0.5, w), 2.0), 1.0))), p)
    h = N.math("ADD", N.math("MULTIPLY", ridge(9, 1.6, 9.0), 1.0), N.math("MULTIPLY", ridge(24, 1.2, 7.0), 0.4))
    c = N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 3.0, 4, 0.6), 0.4, 0.7), 0.35), lin(color), tuple(q * 0.62 for q in lin(color)))
    c = N.mix(N.math("MULTIPLY", N.ramp(h, 0.7, 1.2), 0.25), c, tuple(min(1, q * 1.5 + 0.05) for q in lin(color)))      # 摺痕上磨白了
    N.shade(c, N.ramp(N.noise(v, 6, 3), 0.3, 0.7, *rough), height=h, bump=crease)
    return m


def kraft():
    return surface("牛皮紙袋", "#a98a5f", "Paper001", 0.2, rough=(0.7, 0.9), bump=0.0006)


def mailer(w=0.3, d=0.36, h=0.08, color="#2b2c2e", seed=1, label=True, soft=1.0):
    """塑膠寄件袋：裡面有東西把它撐起來，四邊封口是扁的，從東西的邊到封口拉出一條一條皺摺。躺著，封口在 +y。
    color 寫「牛皮」就是紙的泡泡信封；soft 0 是裡面裝盒子、1 是裝衣服"""
    g = random.Random(seed)
    a, b, c = Wave(seed, lo=0.6, hi=2.4), Wave(seed + 5, 6, 5.0, 19.0), Wave(seed + 9, 4, 0.3, 1.3)
    m = kraft() if color == "牛皮" else film(color)
    fw, fd = g.uniform(0.70, 0.84), g.uniform(0.64, 0.80)
    e = 0.008                                                      # 封邊多寬
    W, D = w - 2 * e, d - 2 * e
    cw, cd = W * fw, D * fd
    cx, cy = g.uniform(-0.3, 0.3) * (W - cw), -g.uniform(0.1, 0.45) * (D - cd)
    seam = min(h * 0.36, 0.024)

    def where(x, y):
        """離裡面的東西多遠：0 還在東西上，1 到封口"""
        rx = (W / 2 - (cx + cw / 2)) if x > cx else (cx - cw / 2 + W / 2)
        ry = (D / 2 - (cy + cd / 2)) if y > cy else (cy - cd / 2 + D / 2)
        return min(1.0, math.hypot(max(0.0, abs(x - cx) - cw / 2) / rx, max(0.0, abs(y - cy) - cd / 2) / ry))

    def edge(x, y):
        q = math.atan2(y * w, x * d) / TAU
        return seam * (0.72 + 0.34 * a(q * 2)) * (1 - 0.45 * max(0, abs(x) / (w / 2) + abs(y) / (d / 2) - 1.45) / 0.55)

    def top(x, y):
        t, s0 = where(x, y), edge(x, y)
        if t >= 1:
            return s0 + 0.0005
        s = 1 - t
        body = s ** 1.12 * (1 - soft) + math.sin(math.pi / 2 * s) ** 0.85 * soft
        q = math.atan2(y - cy, x - cx) / TAU
        fold = (0.5 + 0.5 * b(q)) ** 2
        dome = 1 - soft * 0.2 * (min(1, abs(x - cx) / (cw / 2)) ** 2 + min(1, abs(y - cy) / (cd / 2)) ** 2) * (t == 0)
        z = s0 + (h - s0) * body * (dome if t == 0 else 1 - soft * 0.2 * 1.0 * min(1, (min(1, abs(x - cx) / (cw / 2)) ** 2 + min(1, abs(y - cy) / (cd / 2)) ** 2)))
        z -= 0.16 * h * fold * math.sin(math.pi * min(1, t * 1.02)) ** 0.8
        z += h * 0.05 * soft * c(x / w * 1.3 + y / d) * (1 - t) + 0.0012 * a((x - y) * 5) * (1 - t)
        return max(z, 0.0012)

    def bottom(x, y):
        t = where(x, y)
        return max(0.0, edge(x, y) * t * t - 0.0004) if t < 1 else edge(x, y) - 0.0002
    n = max(30, int(w / 0.0052)), max(34, int(d / 0.0052))
    P = lambda u, v: ((u - 0.5) * w, (v - 0.5) * d)
    out = [sheet("寄件袋", lambda u, v: (*P(u, v), top(*P(u, v))), n[0], n[1], m), sheet("寄件袋", lambda u, v: (*P(1 - u, v), bottom(*P(1 - u, v))), 24, 26, m)]
    # 撕開黏起來的那一截：比袋子短一點，邊邊看得到一條線
    fl = d * 0.13

    def flap(u, v):
        x, y = (u - 0.5) * (w - 0.004), d / 2 - fl + fl * v
        return x, y, top(x, y) + 0.0012 + 0.0016 * (1 - v) * (0.5 + 0.5 * a(u * 3))
    out.append(sheet("寄件袋封口", flap, 40, 8, m, 0.0003))
    if label:
        k = min(1.0, cw / 0.13, cd / 0.19)
        r, lx, ly = math.radians(g.choice((0, 0, 90, 180)) + g.uniform(-9, 9)), cx + g.uniform(-0.02, 0.02), cy + g.uniform(-0.02, 0.02)

        def stick(u, v):
            q, s = (u - 0.5) * 0.1 * k, (v - 0.5) * 0.15 * k
            x, y = lx + q * math.cos(r) - s * math.sin(r), ly + q * math.sin(r) + s * math.cos(r)
            return x, y, top(x, y) + 0.0009
        out.append(sheet("寄件標籤", stick, 20, 26, labelmat(seed), 0.0))
    return fuse("寄件袋", out)


def parcelbox(w=0.3, d=0.24, h=0.18, seed=1, front=True):
    """寄件的紙箱：舊箱子拿來再用，膠帶貼得不整齊，貼一張標籤"""
    g = random.Random(seed)
    out = ow.carton(w, d, h, seed=seed, tape=True, label=False, used=g.uniform(0.3, 1.1))
    k = min(1.0, (w - 0.02) / 0.15, (d - 0.02) / 0.1)
    t = surface("封箱膠帶透明", "#a88a5e", rough=(0.1, 0.24), dirt=0.1, soft=0.002)
    if g.random() < 0.55:                                          # 多繞一圈
        x = g.uniform(-0.28, 0.28) * w
        out += [box("封箱膠帶", (x, 0, h + 0.0049), (0.048, d + 0.004, 0.0006), t, r=0, turn=g.uniform(-2, 2)), box("封箱膠帶", (x, -d / 2 - 0.0032, h / 2), (0.048, 0.0006, h), t, r=0, tilt=(0, g.uniform(-2, 2)))]
    lab = lambda: new("寄件標籤", [(-0.05 * k, -0.075 * k, 0), (0.05 * k, -0.075 * k, 0), (0.05 * k, 0.075 * k, 0), (-0.05 * k, 0.075 * k, 0)], [(0, 1, 2, 3)], labelmat(seed), uv=SQ)
    out.append(put(lab(), (g.uniform(-0.12, 0.12) * w, g.uniform(-0.06, 0.06) * d, h + 0.0056), 90 * g.choice((1, 3)) + g.uniform(-6, 6)))
    if front and h > 0.12:
        q = min(k, (h - 0.02) / 0.15 if w < h * 1.4 else (h - 0.02) / 0.1)
        o = new("寄件標籤", [(-0.05 * q, 0, -0.075 * q), (0.05 * q, 0, -0.075 * q), (0.05 * q, 0, 0.075 * q), (-0.05 * q, 0, 0.075 * q)], [(0, 1, 2, 3)], labelmat(seed + 3), uv=SQ)
        out.append(put(o, (g.uniform(-0.2, 0.2) * w, -d / 2 - 0.0048, h * 0.5), 0, (0, (90 if w >= h * 1.4 else 0) + g.uniform(-4, 4))))
    return fuse("包裹紙箱", out)


# 袋子的顏色：黑的最多，再來灰的、白的，偶爾粉的、米色、牛皮紙信封
BAG = ("#1c1d1f", "#77797b", "#1c1d1f", "#b9b6ae", "牛皮", "#5d5f62", "#1f2022", "#b98a90", "#c4bfb2", "#3d4450", "#8a8c8d", "牛皮", "#26282b", "#a7a49b")
SIZE = ((0.30, 0.36, 0.075), (0.25, 0.33, 0.05), (0.34, 0.38, 0.11), (0.22, 0.29, 0.035), (0.23, 0.28, 0.028), (0.32, 0.34, 0.09), (0.28, 0.34, 0.06), (0.24, 0.3, 0.05), (0.27, 0.32, 0.07), (0.36, 0.37, 0.12), (0.2, 0.26, 0.04), (0.18, 0.24, 0.022), (0.33, 0.37, 0.08), (0.26, 0.3, 0.055))
CASE = ((0.32, 0.25, 0.16), (0.25, 0.2, 0.13), (0.36, 0.28, 0.22), (0.21, 0.17, 0.1), (0.29, 0.26, 0.28), (0.4, 0.3, 0.18), (0.24, 0.3, 0.09), (0.3, 0.22, 0.24))


def bag(i):
    """第 i 種袋子：(做分身用的 key, 怎麼做, 大小)"""
    i %= len(BAG)
    return ("寄件袋", i), lambda: mailer(*SIZE[i], BAG[i], i + 1, soft=(1.0, 0.35, 0.8)[i % 3]), SIZE[i]


def case(i):
    i %= len(CASE)
    return ("包裹紙箱", i), lambda: parcelbox(*CASE[i], seed=i + 1), CASE[i]


# ---------- 籃子、凳子 ----------
def crate(color="#4b6480", w=0.6, d=0.4, h=0.32, seed=1):
    """物流用的塑膠籃：外面一條一條的肋、兩頭有提手洞、上緣一圈厚邊，疊起來不會掉"""
    m = plastic(color, dirt=0.4, low=0.0)
    dk = surface("籃子裡面 " + color, color, rough=(0.45, 0.65), dirt=0.55)
    out = traces.pan("物流籃", w - 0.034, d - 0.034, h - 0.014, 0.02, m, dk, 0.0035)
    out += [box("物流籃邊", (0, s * (d / 2 - 0.0085), h - 0.016), (w - 0.002, 0.017, 0.032), m, r=0.004) for s in (-1, 1)] + [box("物流籃邊", (s * (w / 2 - 0.0085), 0, h - 0.0162), (0.017, d - 0.03, 0.0318), m, r=0.004) for s in (-1, 1)]
    out += [box("物流籃肋", (x, s * (d / 2 - 0.0115), (h - 0.03) / 2), (0.006, 0.013, h - 0.034), m, r=0.0015) for s in (-1, 1) for x in np.linspace(-w / 2 + 0.03, w / 2 - 0.03, 9)]
    out += [box("物流籃肋", (s * (w / 2 - 0.0115), y, (h - 0.03) / 2), (0.013, 0.006, h - 0.034), m, r=0.0015) for s in (-1, 1) for y in (-0.165, -0.095, 0.095, 0.165)]
    out += [box("物流籃肋", (0, s * (d / 2 - 0.0125), z), (w - 0.04, 0.011, 0.006), m, r=0.0015) for s in (-1, 1) for z in (0.02, h * 0.46)] + [box("物流籃肋", (s * (w / 2 - 0.0125), 0, z), (0.011, d - 0.04, 0.006), m, r=0.0015) for s in (-1, 1) for z in (0.02, h * 0.46)]
    out += [slab("提手洞", (s * (w / 2 - 0.0162), 0, h * 0.72), (0.0016, 0.125, 0.036), M("亮黑"), 0.014, 0.0004, face="x") for s in (-1, 1)] + [slab("提手洞", (0, s * (d / 2 - 0.0162), h * 0.72), (0.125, 0.0016, 0.036), M("亮黑"), 0.014, 0.0004, face="y") for s in (-1, 1)]
    out.append(put(box("籃子標籤（留白）", (0, 0, 0), (0.105, 0.0008, 0.075), desk.paper(None, "#cfc9b6", 7), r=0), (-0.16, -d / 2 + 0.0035, h * 0.24), 0, (0, seed % 3 - 1)))
    return [group("物流籃", solid(out))]


def roundstool(color="#9c2f28", h=0.455, r=0.15):
    """塑膠圓凳：圓椅面有一圈一圈的紋路、中間一個洞，四支往外張的腳，腳和腳中間拱起來"""
    m = plastic(color, dirt=0.35, low=0.35)
    out = [lathe("塑膠圓凳", [(0.013, h - 0.022), (0.0135, h - 0.004), (0.017, h - 0.0012), (0.05, h - 0.0012), (0.052, h - 0.003), (0.055, h - 0.003), (0.057, h - 0.0012), (0.092, h - 0.001), (0.094, h - 0.0028), (0.097, h - 0.0028), (0.099, h - 0.001), (r * 0.9, h), (r * 0.965, h - 0.003), (r * 0.99, h - 0.012), (r, h - 0.05), (r * 0.985, h - 0.05), (r * 0.965, h - 0.014), (r * 0.9, h - 0.006), (0.02, h - 0.007), (0.018, h - 0.022)], (0, 0, 0), m, 72)]
    n, rows = 26, []
    R = lambda z: r * (0.985 + 0.2 * (1 - z / (h - 0.045)))
    for k in range(4):                                             # 一支腳：外面一片弧，兩邊往裡摺
        c = TAU * (k + 0.5) / 4
        for side, t in ((0, 0.0), (1, 0.0035)):
            V, F, m2 = [], [], 14
            for j in range(m2 + 1):
                z = (h - 0.045) * (1 - j / m2)
                half = 0.24 + 0.51 * max(0.0, 1 - j / m2 * 1.9) ** 2.2
                for i in range(n + 1):
                    s = -1 + 2 * i / n
                    q = c + s * half
                    e = max(0.0, abs(s) - 0.84) / 0.16
                    rr = R(z) - t - 0.02 * e * (j / m2) ** 0.4
                    V.append((rr * math.cos(q), rr * math.sin(q), z))
            for j in range(m2):
                for i in range(n):
                    f = (j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1)
                    F.append(f if side == 0 else f[::-1])
            rows.append(new("塑膠圓凳腳", V, F, m, True, sharp=60))
        q = R(0) - 0.004
        out.append(box("塑膠圓凳腳墊", (q * math.cos(c), q * math.sin(c), 0.004), (0.01, 0.06, 0.008), m, math.degrees(c), r=0.002))
    return [group("塑膠圓凳", solid(out + rows))]


def wirebasket(w=0.6, d=0.38, h=0.27, color="#b9b6ad"):
    """可以疊的白色塑膠收納籃：一格一格的洞"""
    m = plastic(color, dirt=0.3)
    out = [box("收納籃邊", (0, s * (d / 2 - 0.006), h - 0.01), (w, 0.012, 0.02), m, r=0.004) for s in (-1, 1)] + [box("收納籃邊", (s * (w / 2 - 0.006), 0, h - 0.0102), (0.012, d - 0.02, 0.0198), m, r=0.004) for s in (-1, 1)] + [slab("收納籃底", (0, 0, 0.004), (w - 0.04, d - 0.04, 0.008), m, 0.02, 0.002)]
    k = lambda z: 1 - 0.05 * (1 - z / h)
    for z in np.linspace(0.02, h - 0.045, 6):
        out += [box("收納籃條", (0, s * (d / 2 - 0.008) * k(z), z), ((w - 0.02) * k(z), 0.0035, 0.007), m, r=0.001) for s in (-1, 1)] + [box("收納籃條", (s * (w / 2 - 0.008) * k(z), 0, z), (0.0035, (d - 0.02) * k(z), 0.007), m, r=0.001) for s in (-1, 1)]
    for x in np.linspace(-w / 2 + 0.02, w / 2 - 0.02, 21):
        out += [rod("收納籃條", (x * k(0), s * (d / 2 - 0.008) * k(0), 0.004), (x, s * (d / 2 - 0.008), h - 0.012), 0.0026, m, 6) for s in (-1, 1)]
    for y in np.linspace(-d / 2 + 0.02, d / 2 - 0.02, 13):
        out += [rod("收納籃條", (s * (w / 2 - 0.008) * k(0), y * k(0), 0.004), (s * (w / 2 - 0.008), y, h - 0.012), 0.0026, m, 6) for s in (-1, 1)]
    return [group("收納籃", solid(out))]
