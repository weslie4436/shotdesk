"""棚：背景板、主播台、椅子、燈、機器、門。位置和大小都從 specs/studio.js 來，這裡只決定「長什麼樣」。"""
import math
import random

import numpy as np

import kit
from kit import box, cable, coil, glow, group, kelvin, lathe, loft, put, rod, slab, surface, tube

DO = {}


def part(*names):
    def w(f):
        for n in names:
            DO[n] = f
        return f
    return w


def mats():
    """棚裡用的材質。顏色故意都不鮮豔，也沒有一塊是全新的"""
    S = surface
    pw = ("SurfaceImperfections014", 1.6, 0.35)
    M = {
        "漆牆": S("漆牆", "#b4b3ad", "painted_plaster_wall", 1.9, detail=0.55, rough=(0.62, 0.85), bump=0.0016, dirt=0.1, low=0.4),
        "天花板": S("天花板", "#1d1d1f", "painted_plaster_wall", 1.9, rough=(0.8, 0.95), bump=0.004),
        "踢腳板": S("踢腳板", "#2c2c2d", rough=(0.4, 0.55), smudge=pw, dust=0.3),
        "藍灰板": S("藍灰板", "#6a7077", "Plastic004", 0.35, detail=0.5, rough=(0.42, 0.6), bump=0.00025, dirt=0.1, low=0.25, smudge=("Fingerprints006", 0.9, 0.22), scratch=("Scratches005", 1.3, 0.25)),
        "布面板": S("布面板", "#a1968a", "Fabric036", 0.5, detail=1.0, rough=(0.85, 0.95), bump=0.0011, dirt=0.1, low=0.2, sheen=0.15, spec=0.3),
        "板芯": S("板芯", "#a98c66", "plywood", 0.8, keep=0.5, rough=(0.7, 0.85)),
        "生木條": S("生木條", "#c4a273", "plywood", 0.9, keep=0.35, rough=(0.65, 0.85), dirt=0.15, turn=(math.pi / 2, 0, 0)),
        "橡木條": S("橡木條", "#b0854f", "oak_veneer_01", 0.8, keep=0.35, rough=(0.38, 0.55), smudge=("Fingerprints006", 0.7, 0.2)),
        "桌面": S("桌面", "#a98a66", "ash_veneer", 1.1, keep=0.3, rough=(0.3, 0.46), smudge=("Fingerprints003", 0.55, 0.42), scratch=("SurfaceImperfections005", 0.62, 0.35), extra=desk_marks, turn=(0, 0, math.pi / 2)),
        "封邊": S("封邊", "#957a59", "ash_veneer", 0.6, keep=0.2, rough=(0.4, 0.55), dirt=0.2),
        "黑烤漆": S("黑烤漆", "#1f1f21", "Plastic012A", 0.12, detail=0.3, rough=(0.38, 0.55), bump=0.00012, smudge=("Fingerprints006", 0.5, 0.25), dust=0.22),
        "黑塑膠": S("黑塑膠", "#1b1b1c", "Plastic012A", 0.1, detail=0.35, rough=(0.45, 0.62), bump=0.00022, smudge=("Fingerprints006", 0.4, 0.2), dust=0.28),
        "亮黑": S("亮黑", "#0b0b0c", rough=(0.05, 0.1), smudge=("Fingerprints003", 0.3, 0.3), spec=0.5),
        "深灰塑膠": S("深灰塑膠", "#3b3c3e", "Plastic012A", 0.1, detail=0.3, rough=(0.45, 0.6), bump=0.0002, dust=0.18),
        "白塑膠": S("白塑膠", "#cfccc4", rough=(0.35, 0.5), dirt=0.12, smudge=("Fingerprints006", 0.35, 0.2)),
        "黃白塑膠": S("黃白塑膠", "#c9c2ae", rough=(0.4, 0.55), dirt=0.2),
        "鍍鉻": S("鍍鉻", "#b9babc", rough=(0.12, 0.28), metal=1, smudge=("Fingerprints006", 0.3, 0.3)),
        "鐵灰": S("鐵灰", "#6d6f71", rough=(0.35, 0.5), metal=1, scratch=("Scratches002", 0.5, 0.35)),
        "黑線": S("黑線", "#151516", rough=(0.45, 0.6), dust=0.2),
        "灰線": S("灰線", "#6a6a68", rough=(0.5, 0.65)),
        "橘線": S("橘線", "#a4522a", rough=(0.5, 0.65), dirt=0.2),
        "坐墊布": S("坐墊布", "#2e3033", "Fabric039", 0.35, rough=(0.85, 0.95), bump=0.0009, spots=0.3, sheen=0.25, spec=0.2),
        "椅背網": S("椅背網", "#232427", rough=(0.6, 0.75), alpha=mesh_holes, spec=0.3),
        "大力膠": S("大力膠", "#1a1a1a", "Fabric039", 0.12, detail=0.5, rough=(0.55, 0.75), bump=0.0003),
        "白膠帶": S("白膠帶", "#c9c3b2", rough=(0.6, 0.8), dirt=0.3),
        "黃膠帶": S("黃膠帶", "#b99a3a", rough=(0.55, 0.75), dirt=0.3),
        "紙": S("紙", "#d9d6cd", "Paper001", 0.3, detail=0.6, rough=(0.75, 0.9), bump=0.0002),
        "門漆": S("門漆", "#9c9a92", "Plastic004", 0.5, detail=0.4, rough=(0.38, 0.55), bump=0.0002, dirt=0.12, low=0.5, smudge=("Fingerprints006", 0.8, 0.28), soft=0.0006),
        "門框漆": S("門框漆", "#8b8a84", rough=(0.4, 0.55), dirt=0.2, low=0.4),
        "拉門": S("拉門", "#bab4a8", "Plastic004", 0.6, detail=0.4, rough=(0.4, 0.56), bump=0.00022, dirt=0.1, low=0.5, smudge=("Fingerprints006", 0.8, 0.3)),
        "寶特瓶": S("寶特瓶", "#eef4f5", rough=(0.03, 0.08), glass=1.0, ior=1.3, smudge=("Fingerprints003", 0.15, 0.12)),
        "水": S("水", "#f4fafa", rough=(0.0, 0.0), glass=1.0, ior=1.33),
        "瓶標": S("瓶標", "#8fb0bd", rough=(0.3, 0.45), dirt=0.1),
        "瓶蓋": S("瓶蓋", "#d8dcdc", rough=(0.35, 0.5)),
        "釉": S("釉", "#26303c", rough=(0.12, 0.22), coat=0.4, smudge=("Fingerprints003", 0.12, 0.2)),
        "垃圾袋": S("垃圾袋", "#c9cac7", rough=(0.25, 0.45), soft=0.002),
        "紅": S("紅", "#8e2420", rough=(0.35, 0.5)),
        "布黑": S("布黑", "#161617", "Fabric039", 0.3, rough=(0.85, 0.95), bump=0.0008, soft=0.01, spec=0.2),
    }
    return M


def desk_marks(N, vec, c):
    """桌面中間手常放的地方顏色淡一點，前緣磨到"""
    sep = N.add("ShaderNodeSeparateXYZ")
    co = N.add("ShaderNodeTexCoord")
    N.link(co.outputs["Object"], sep.inputs[0])
    y = N.ramp(sep.outputs[1], -0.36, -0.2, 1, 0)
    n = N.ramp(N.noise(co.outputs["Object"], 14, 5, 0.65, 0.8), 0.45, 0.7)
    c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", y, n), 0.45), c, (0.42, 0.34, 0.25))
    grime = N.ramp(N.pic(co.outputs["Object"], kit.image("SurfaceImperfections016", "Roughness"), 0.95, 0.4, 0.9), 0.35, 0.75)
    c = N.mix(N.math("MULTIPLY", grime, 0.22), c, (0.17, 0.125, 0.08))
    s = N.ramp(N.pic(co.outputs["Object"], kit.image("Scratches002", "Opacity"), 0.7, 0.2, 0.4), 0.2, 0.7)
    c = N.mix(N.math("MULTIPLY", s, 0.4), c, (0.58, 0.49, 0.38))
    # 杯子和水瓶留下的圈，擦不掉的那種。水瓶底下那圈是剛滴下來的水
    broken = N.ramp(N.noise(co.outputs["Object"], 38, 3, 0.6), 0.36, 0.6)
    for x, v, r, w, dark, gap in ((0.462, 0.131, 0.0335, 0.0022, 0.75, 0.25), (0.335, 0.035, 0.036, 0.0011, 0.5, 1.0), (0.372, 0.018, 0.036, 0.0010, 0.36, 1.0), (-0.565, -0.075, 0.041, 0.0013, 0.5, 1.0), (0.02, -0.215, 0.034, 0.0010, 0.3, 1.0)):
        dx, dy = N.math("SUBTRACT", sep.outputs[0], x), N.math("SUBTRACT", sep.outputs[1], v)
        away = N.math("ABSOLUTE", N.math("SUBTRACT", N.math("SQRT", N.math("ADD", N.math("MULTIPLY", dx, dx), N.math("MULTIPLY", dy, dy))), r))
        band = N.ramp(away, w * 0.4, w, 1, 0)
        keep = N.math("ADD", N.math("MULTIPLY", broken, gap), 1 - gap)
        c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", band, keep), dark), c, (0.13, 0.085, 0.05))
    return c


def mesh_holes(N, vec):
    """椅背是透氣網：近看有洞，遠看是半透明的黑"""
    co = N.add("ShaderNodeTexCoord")
    sep = N.add("ShaderNodeSeparateXYZ")
    N.link(co.outputs["UV"], sep.inputs[0])
    k = 2 * math.pi / 0.0036
    a = N.math("SINE", N.math("MULTIPLY", N.math("ADD", sep.outputs[0], sep.outputs[1]), k))
    b = N.math("SINE", N.math("MULTIPLY", N.math("SUBTRACT", sep.outputs[0], sep.outputs[1]), k))
    hole = N.ramp(N.math("MULTIPLY", a, b), 0.28, 0.5, 1, 0)
    cam = N.add("ShaderNodeCameraData")
    far = N.ramp(cam.outputs["View Distance"], 0.7, 1.6)           # 離遠了洞比畫素還小，硬算會變成水波紋
    g = N.add("ShaderNodeMix", data_type="FLOAT")
    for i, v in ((0, far), (2, hole)):
        N.link(v, g.inputs[i])
    g.inputs[3].default_value = 0.74
    return g.outputs[0]


def fake_print(name="背面透出來的字", w=1680, h=2376, strength=0.1, seed=5):
    """稿子背面朝上，正面印的字淡淡透過來。一格一格都是亂畫的筆劃：近看像隔著一張紙看到的字，但不是真的字，模型沒有東西可以照抄"""
    if name in kit.bpy.data.images:
        return kit.bpy.data.images[name]
    g = random.Random(seed)
    ink = np.zeros((h, w), dtype=np.float32)
    k = 35                                                      # 一個字 4.4 公釐，筆劃不到半公釐。這張圖一公釐八個點
    y = 208
    while y < h - 260:
        x, end = 192, (w - 192 if g.random() < 0.7 else w * g.uniform(0.3, 0.8))
        while x < end - k:
            if g.random() > 0.07:
                kit.glyph(ink, x, y, k, 3, g)
            x += k + 2                                          # 沒畫的那一格是標點
        y += 72 if g.random() < 0.82 else 128
    for _ in range(12):                                         # 隔著紙，邊邊是糊的
        ink = (ink * 2 + np.roll(ink, 1, 0) + np.roll(ink, -1, 0) + np.roll(ink, 1, 1) + np.roll(ink, -1, 1)) / 6
    a = 1 - strength * ink / np.percentile(ink[ink > 0.02], 97)
    im = kit.bpy.data.images.new(name, w, h, float_buffer=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(a, 0, 1)[..., None]
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def paper_mat(M):
    if "透字紙" not in kit.MATS:
        im = fake_print()
        def extra(N, vec, c):
            co = N.add("ShaderNodeTexCoord")
            t = N.add("ShaderNodeTexImage", image=im)
            N.link(co.outputs["UV"], t.inputs[0])
            return N.mix(1.0, c, t.outputs[0], "MULTIPLY")
        surface("透字紙", "#dbd8d0", rough=(0.75, 0.9), extra=extra, uv=True, grain=0.12)
    return kit.MATS["透字紙"]


class Stack:
    """一疊紙有多高：每張歪一點點、邊角翹起來。高低是一張一張往上加的，底下的紙不會從上面那張穿出來"""

    def __init__(self, size, n, seed=3, curl=0.006, loose=2.2):
        g = random.Random(seed)
        self.size, self.n = size, n
        self.up = [[curl * g.uniform(0.25, 1) / n for _ in range(3)] for _ in range(n)]
        self.off = [(g.uniform(-1, 1) * 0.004 * loose, g.uniform(-1, 1) * 0.004 * loose, math.radians(g.uniform(-1, 1) * loose)) for _ in range(n)]

    def z(self, x, y, k=None):
        """這疊紙中間算起 (x, y) 的地方，第 k 張（不寫就是最上面）離桌面多高"""
        u, v = x / self.size[0] + 0.5, y / self.size[1] + 0.5
        q = (max(0, u + v - 1.35) ** 2 * 5, max(0, u - v - 0.35) ** 2 * 5, 0.125 * (1 + math.sin(math.pi * u) * math.sin(math.pi * v * 1.3)))
        k = self.n - 1 if k is None else k
        return 0.0004 + 0.0007 * k + sum(c * w for up in self.up[:k + 1] for c, w in zip(up, q))

    def at(self, u, v, k):
        """第 k 張紙上 (u, v) 那一點，在這疊紙裡的位置"""
        x, y, (dx, dy, a) = (u - 0.5) * self.size[0], (v - 0.5) * self.size[1], self.off[k]
        x, y = dx + x * math.cos(a) - y * math.sin(a), dy + x * math.sin(a) + y * math.cos(a)
        return x, y, self.z(x, y, k)

    def rest(self, x, y, turn, lo, hi, r):
        """一支筆擱在上面：從 (x, y) 朝 turn 這個方向，前後 lo～hi 公尺長、半徑 r。回傳那一點的高度和前後翹幾度。
        東西放在不平的地方是靠兩個點撐著，重心落在兩點中間"""
        a, (w, d) = math.radians(turn), self.size
        P = []
        for i in range(61):
            s = lo + (hi - lo) * i / 60
            px, py = x - s * math.sin(a), y + s * math.cos(a)
            P.append((s, self.z(px, py) if abs(px) < w / 2 and abs(py) < d / 2 else 0.0))
        m, best = (lo + hi) / 2, None
        for i, (s0, z0) in enumerate(P):
            for s1, z1 in P[i + 1:]:
                if s0 <= m <= s1:
                    t = (z1 - z0) / (s1 - s0)
                    if all(z0 + t * (s - s0) >= z - 1e-6 for s, z in P):
                        q = (z0 + t * (m - s0), z0 - t * s0, t)
                        best = q if best is None or q[0] < best[0] else best
        return best[1] + r / math.cos(math.atan(best[2])), math.degrees(math.atan(best[2]))


def sheets(name, at, size, n, mat, turn=0, seed=3, curl=0.006, loose=2.2):
    """一疊紙，擺在 at"""
    st, out, C, R = Stack(size, n, seed, curl, loose), [], 12, 16
    for k in range(n):
        uv = [(j / C, i / R) for i in range(R + 1) for j in range(C + 1)]
        F = [(i * (C + 1) + j, i * (C + 1) + j + 1, (i + 1) * (C + 1) + j + 1, (i + 1) * (C + 1) + j) for i in range(R) for j in range(C)]
        ob = kit.new(name, [st.at(u, v, k) for u, v in uv], F, mat, True, uv=np.array([(1 - u, v) for u, v in uv]), sharp=180)
        so = ob.modifiers.new("t", "SOLIDIFY")
        so.thickness = 0.00012
        out.append(put(ob, at, turn))
    return out


# ---------- 房間 ----------
def room(S, M):
    """地板、牆、天花板、踢腳板，還有牆上的線槽和插座"""
    r, _, gap = S["room"], S.get("side"), S.get("gap")
    x0, x1, y0, y1, h = *r["x"], *r["y"], r["h"]
    out = []
    fl = surface("棚地板", "#77756f", "concrete_floor_worn_001", 2.4, detail=0.75, rough=(0.26, 0.5), bump=0.0006, dirt=0.16, smudge=("SurfaceImperfections016", 2.1, 0.35), scratch=("Scratches002", 1.1, 0.3), extra=floor_wear)
    out.append(kit.new("地板", [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [(0, 1, 2, 3)], fl))
    seam = surface("地板接縫", "#4d4c48", rough=(0.35, 0.5))
    for x in (-1.75, 0.05, 1.85):
        out.append(box("地板接縫", (x, (y0 + y1) / 2, 0.0002), (0.003, y1 - y0, 0.0006), seam, r=0))
    w, ce = M["漆牆"], M["天花板"]
    out.append(kit.new("天花板", [(x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)], [(3, 2, 1, 0)], ce))
    def wall(a, b, lo=0, hi=h):
        out.append(kit.new("牆", [(*a, lo), (*b, lo), (*b, hi), (*a, hi)], [(0, 1, 2, 3)], w))
    wall((x0, y1), (x1, y1))
    wall((x1, y0), (x0, y0))
    wall((x1, y1), (x1, y0))
    if gap:
        g0, g1 = gap["y"]
        wall((x0, y0), (x0, g0))
        wall((x0, g1), (x0, y1))
        wall((x0, g0), (x0, g1), gap["h"], h)
    else:
        wall((x0, y0), (x0, y1))
    k, t = 0.08, 0.008                                              # 踢腳板
    sk = M["踢腳板"]
    door = next((p for p in S["parts"] if p["name"] == "門"), None)
    out.append(box("踢腳板", (0, y1 - t / 2, k / 2), (x1 - x0, t, k), sk, r=0.002))
    out.append(box("踢腳板", (0, y0 + t / 2, k / 2), (x1 - x0, t, k), sk, r=0.002))
    if door:
        a, b = door["at"][1] - door["size"][1] / 2 - 0.06, door["at"][1] + door["size"][1] / 2 + 0.06
        out.append(box("踢腳板", (x1 - t / 2, (y0 + a) / 2, k / 2), (t, a - y0, k), sk, r=0.002))
        out.append(box("踢腳板", (x1 - t / 2, (b + y1) / 2, k / 2), (t, y1 - b, k), sk, r=0.002))
    if gap:
        out.append(box("踢腳板", (x0 + t / 2, (y0 + g0) / 2, k / 2), (t, g0 - y0, k), sk, r=0.002))
        out.append(box("踢腳板", (x0 + t / 2, (g1 + y1) / 2, k / 2), (t, y1 - g1, k), sk, r=0.002))
    # 牆上的線槽、插座、開關
    wp, yp = M["白塑膠"], M["黃白塑膠"]
    out.append(box("線槽", (x1 - 0.012, (y0 + y1) / 2 + 1.0, 2.62), (0.022, y1 - y0 - 2.4, 0.04), wp, r=0.003))
    out.append(box("線槽", (x1 - 0.012, -1.2, 1.49), (0.022, 0.03, 2.2195), wp, r=0.003))      # 從插座上面接到橫的那條
    for x, y, z, f in sockets(S).values():
        out += socket((x, y, z), f, yp, M["黑塑膠"])
    out += switch((x1 - 0.006, -2.44, 1.18), wp)
    out.append(coil("掛著的線", (1.15, y0 + 0.05, 1.64), 0.15, 0.0045, 9, M["黑線"]))
    out.append(coil("掛著的線", (0.78, y0 + 0.05, 1.638), 0.13, 0.0036, 8, M["灰線"], seed=6))
    ends = [o.data.splines[0].points[-1].co for o in out[-2:]]
    for i, x in enumerate((1.15, 0.78)):
        out.append(rod("掛勾", (x, y0, 1.625), (x, y0 + 0.075, 1.625), 0.004, M["鐵灰"]))
        ex, ey, ez, _ = ends[i]                                 # 垂下來那一頭的接頭
        out.append(group("線的接頭", [rod("線的接頭", (ex, ey, ez + 0.006), (ex, ey, ez - 0.036), (0.0085, 0.007)[i], M["黑塑膠"]), rod("線的接頭", (ex, ey, ez - 0.035), (ex, ey, ez - 0.058), (0.0072, 0.0052)[i], M["鍍鉻"])]))
    out += ceiling(S, M)
    out += tapes(S, M)
    return out


def floor_wear(N, vec, c):
    """椅子輪子滾來滾去的地方顏色不一樣，走道也踩得比較髒"""
    co = N.add("ShaderNodeTexCoord")
    ob = co.outputs["Object"]
    sep = N.add("ShaderNodeSeparateXYZ")
    N.link(ob, sep.inputs[0])
    d = N.math("SQRT", N.math("ADD", N.math("POWER", sep.outputs[0], 2), N.math("POWER", N.math("SUBTRACT", sep.outputs[1], 0.15), 2)))
    ring = N.ramp(d, 0.25, 0.95, 1, 0)
    st = N.ramp(N.noise(ob, 7, 5, 0.7, 2.2), 0.45, 0.62)
    c = N.mix(N.math("MULTIPLY", N.math("MULTIPLY", ring, st), 0.5), c, (0.075, 0.072, 0.066))
    lane = N.ramp(N.noise(ob, 1.1, 4, 0.6, 0.4), 0.42, 0.68)
    c = N.mix(N.math("MULTIPLY", lane, 0.22), c, (0.09, 0.085, 0.076))
    sc = N.ramp(N.pic(ob, kit.image("Scratches005", "Opacity"), 1.6, 0.6, 1.1), 0.2, 0.7)
    c = N.mix(N.math("MULTIPLY", sc, 0.3), c, (0.36, 0.35, 0.33))
    sp = N.ramp(N.pic(ob, kit.image("SurfaceImperfections007", "Opacity"), 1.3, 0.2, 0.2), 0.3, 0.7)
    return N.mix(N.math("MULTIPLY", sp, 0.35), c, (0.42, 0.41, 0.38))


def sockets(S):
    """棚裡四個牆上插座的位置，還有朝哪一面"""
    x1, y0 = S["room"]["x"][1], S["room"]["y"][0]
    return {"右牆": (x1 - 0.005, -1.2, 0.32, "x"), "右牆裡面": (x1 - 0.005, 0.9, 0.32, "x"), "後牆": (1.9, y0 + 0.005, 0.32, "y"), "後牆左邊": (-0.6, y0 + 0.005, 0.32, "y")}


def plug(S, which, up, mat, side=1):
    """插在牆上插座的插頭。回傳插頭，還有線從地上爬到插頭要經過的點。up：插上面那一孔，線從旁邊繞過下面的插頭，side 是繞哪一邊"""
    x, y, z, face = sockets(S)[which]
    z += 0.027 if up else -0.027
    n, s = ((-1, 0), (0, 1)) if face == "x" else ((0, 1), (1, 0))       # n：離開牆的方向，s：沿著牆的方向
    c = (x + n[0] * 0.018, y + n[1] * 0.018, z)
    o = 0.024 * side if up else 0.0
    at = lambda far, zz, q: (c[0] + n[0] * far + s[0] * q, c[1] + n[1] * far + s[1] * q, zz)
    return box("牆上的插頭", c, (0.027, 0.028, 0.032) if face == "x" else (0.028, 0.027, 0.032), mat, r=0.004), [at(0.02, 0.012, o), at(0.006, 0.06, o), at(0.002, 0.16, o), at(0.002, z - 0.035, o), at(0.002, z - 0.022, o * 0.5), at(0.002, z - 0.01, 0)]


def lead(name, path, r, mat, head=(), tail=(), wob=0.022, seed=1):
    """一條從頭接到尾的線：地上那一段自己亂彎（path 只有 x、y），兩頭照給的點接上去"""
    g, z, P = random.Random(seed), r + 0.0006, [tuple(q) for q in head]
    for a, b in zip(path[:-1], path[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        n = max(1, round(L / 0.17))
        for i in range(n):
            o = g.uniform(-wob, wob) if i else 0.0
            P.append((a[0] + dx * i / n - dy / L * o, a[1] + dy * i / n + dx / L * o, z))
    P.append((path[-1][0], path[-1][1], z))
    return tube(name, P + [tuple(q) for q in tail], r, mat)


def socket(at, face, mat, dark):
    """台灣的牆上插座：直的面板，兩組三孔"""
    s = (0.008, 0.07, 0.12) if face == "x" else (0.07, 0.008, 0.12)
    out = [box("插座", at, s, mat, r=0.002)]
    sgn = -1 if face == "x" else 1
    for dz in (0.027, -0.027):
        for dy in (-0.0065, 0.0065):
            q = (at[0] + sgn * 0.0042, at[1] + dy, at[2] + dz + 0.004) if face == "x" else (at[0] + dy, at[1] + sgn * 0.0042, at[2] + dz + 0.004)
            out.append(box("插孔", q, (0.001, 0.0022, 0.008) if face == "x" else (0.0022, 0.001, 0.008), dark, r=0))
        q = (at[0] + sgn * 0.0042, at[1], at[2] + dz - 0.008) if face == "x" else (at[0], at[1] + sgn * 0.0042, at[2] + dz - 0.008)
        out.append(box("插孔", q, (0.001, 0.005, 0.005) if face == "x" else (0.005, 0.001, 0.005), dark, r=0))
    return out


def switch(at, mat, face="x"):
    s = (0.009, 0.12, 0.075) if face == "x" else (0.12, 0.009, 0.075)
    out = [box("開關", at, s, mat, r=0.002)]
    for d in (-0.034, 0, 0.034):
        q = (at[0] - 0.005, at[1] + d, at[2]) if face == "x" else (at[0] + d, at[1] - 0.005, at[2])
        out.append(box("開關", q, (0.005, 0.028, 0.05) if face == "x" else (0.028, 0.005, 0.05), mat, r=0.0015, tilt=(0, 4) if face == "x" else (4, 0)))
    return out


def ceiling(S, M):
    """天花板漆黑，管線露在外面"""
    r = S["room"]
    x0, x1, y0, y1, h = *r["x"], *r["y"], r["h"]
    pipe = surface("黑漆管", "#232325", rough=(0.5, 0.7), dirt=0.2, spots=0.3)
    out = []
    for y, rr in ((-0.35, 0.0125), (-0.42, 0.0125), (-2.7, 0.0125)):
        out.append(rod("管線", (x0, y, h - 0.03), (x1, y, h - 0.03), rr, pipe))
        for x in np.arange(x0 + 0.4, x1, 1.1):
            out.append(box("管夾", (float(x), y, h - 0.022), (0.02, 0.045, 0.034), pipe))
    out.append(rod("灑水管", (0.95, y0, h - 0.09), (0.95, y1, h - 0.09), 0.021, pipe))
    for y in (-2.9, -0.4):
        out.append(rod("灑水頭", (0.95, y, h - 0.1), (0.95, y, h - 0.157), 0.009, pipe))
        out.append(lathe("灑水頭", [(0, 0), (0.004, 0), (0.004, 0.012), (0.016, 0.014), (0.016, 0.016), (0, 0.016)], (0.95, y, h - 0.172), M["鍍鉻"], 16))
    duct = [(-1.75 + 0.11 * math.cos(q), 0, h - 0.14 + 0.11 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
    rings = []
    for y in np.arange(y0, y1 + 0.001, 0.12):                          # 螺旋風管
        for dy, k in ((0, 1.0), (0.012, 1.035), (0.024, 1.0)):
            rings.append([((p[0] + 1.75) * k - 1.75, float(y) + dy, (p[2] - h + 0.14) * k + h - 0.14) for p in duct])
    out.append(loft("風管", rings, surface("風管", "#2a2a2c", rough=(0.45, 0.6), metal=0.6, spots=0.3), cap=(False, False)))
    out.append(box("接線盒", (1.6, -2.7, h - 0.03), (0.11, 0.11, 0.05), pipe, r=0.004))
    out.append(lathe("偵煙器", [(0, 0), (0.03, 0), (0.05, 0.02), (0.052, 0.045), (0, 0.045)], (0.2, -1.3, h - 0.045), M["白塑膠"], 32))
    return out


def tapes(S, M):
    """地上的定位膠帶、壓線的大力膠"""
    out = []
    def tape(x, y, L, w, turn, mat, on=0):                        # on=1：壓在另一條上面。貼在同一個高度，交叉那一塊會全黑
        out.append(box("地上的膠帶", (x, y, 0.0005 + on * 0.0008), (L, w, 0.0007), M[mat], turn=turn, r=0.0002, seg=1))
    seat = next(m for m in S["marks"] if m["id"] == "seat")["at"]
    tape(seat[0] - 0.33, seat[1] + 0.36, 0.13, 0.024, 4, "黃膠帶")
    tape(seat[0] - 0.385, seat[1] + 0.31, 0.12, 0.024, 92, "黃膠帶", 1)
    tape(0.62, -1.38, 0.15, 0.024, 13, "白膠帶")
    tape(0.6, -1.32, 0.11, 0.024, 101, "白膠帶", 1)
    for p in [q for q in S["parts"] if q["name"] == "地上的線"]:
        a = math.radians(p.get("turn", 0))
        for d in (-0.62, 0.38):
            L = p["size"][1] * d / 1.24
            tape(p["at"][0] - math.sin(a) * L, p["at"][1] + math.cos(a) * L, 0.2, 0.05, p.get("turn", 0) + 4 * d, "大力膠")
    return out


# ---------- 背景 ----------
@part("背景板左", "背景板右", "背景板中")
def backdrop(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    mat = M["布面板"] if p["name"].endswith("中") else M["藍灰板"]
    n = 1 if p["name"].endswith("中") else 2
    out = []
    for i in range(n):                                          # 兩片拼的，中間有縫
        ww = w / n - 0.0025
        out.append(box(p["name"], (x - w / 2 + w / n * (i + 0.5), y, z + 0.006), (ww, d - 0.004, h - 0.012), mat, r=0.003))
        if n == 2:
            for zz in (0.28, 1.3, 2.32):                        # 補過土的螺絲孔，看得出來一點點
                for xx in (-ww / 2 + 0.05, ww / 2 - 0.05):
                    out.append(lathe("螺絲孔", [(0, 0), (0.0055, 0), (0.005, 0.0006), (0, 0.0008)], (x - w / 2 + w / n * (i + 0.5) + xx, y - d / 2 + 0.0022, zz), M["藍灰板"], 14, tilt=(90, 0)))
    out.append(box("板子的邊", (x, y + 0.004, z), (w - 0.012, d - 0.014, h - 0.004), M["板芯"], r=0.001))
    for s in (-1, 1):                                           # 後面撐著的角材
        out.append(box("撐板子的角材", (x + s * (w / 2 - 0.08), y + d / 2 + 0.018, z - 0.05), (0.045, 0.03, h - 0.1), M["生木條"]))
    return out


@part("背景板露出的木條")
def stud(p, S, M):
    out = [box(p["name"], p["at"], p["size"], M["生木條"], r=0.002)]
    x, y, z = p["at"]
    for zz in (0.32, 1.28, 2.3):
        out.append(lathe("螺絲", [(0, 0), (0.0045, 0), (0.004, 0.001), (0.0015, 0.0008), (0, 0.0004)], (x, y - p["size"][1] / 2 - 0.0003, zz), M["鐵灰"], 14, tilt=(90, 0)))
    bar = next(q for q in S["parts"] if q["name"] == "燈桿" and q["at"][1] > 0)["at"]      # 背光的電：從燈桿下來，沿著木條到地上，插到右牆
    pl, up = plug(S, "右牆裡面", True, M["黑塑膠"])
    out += [pl, lead("背景板後面的線", [(x + 0.12, y - 0.06), (x + 0.3, y - 0.24), (x + 0.5, y - 0.6)], 0.0042, M["黑線"], tail=up, seed=4, head=[
        (x + 0.2, bar[1], bar[2] - 0.02), (x + 0.17, bar[1] + 0.12, bar[2] - 0.1), (x + 0.08, y - 0.03, 2.56), (x + 0.05, y + 0.03, 2.35), (x + 0.066, y + 0.02, 1.8), (x + 0.05, y + 0.025, 1.4), (x + 0.066, y + 0.005, 0.9), (x + 0.07, y - 0.01, 0.4), (x + 0.085, y - 0.03, 0.06)])]
    return out


@part("中間板的直條")
def slat(p, S, M):
    return [box(p["name"], p["at"], p["size"], M["橡木條"], r=0.003)]


@part("背景螢幕（留白，字後製貼）")
def screen(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    out = [slab("背景螢幕", (x, y + 0.006, z), (w, d - 0.012, h), M["黑塑膠"], 0.008, 0.004, face="y")]
    out.append(slab("背景螢幕邊框", (x, y - d / 2 + 0.006, z), (w, 0.012, h), M["亮黑"], 0.008, 0.002, face="y"))
    m = 0.011
    def dim(N, vec):                                            # 背光不會完全均勻，邊邊暗一點
        n = N.ramp(N.noise(vec, 2.2, 2), 0.3, 0.7, 0.93, 1.03)
        s = N.add("ShaderNodeSeparateXYZ")
        N.link(vec, s.inputs[0])
        ex = N.ramp(N.math("ABSOLUTE", s.outputs[0]), w * 0.36, w * 0.5, 1, 0.86)
        ez = N.ramp(N.math("ABSOLUTE", s.outputs[2]), h * 0.34, h * 0.5, 1, 0.86)
        return N.math("MULTIPLY", n, N.math("MULTIPLY", ex, ez))
    lit = kit.new("背景螢幕畫面", [(-w / 2 + m, 0, -h / 2 + m + 0.004), (w / 2 - m, 0, -h / 2 + m + 0.004), (w / 2 - m, 0, h / 2 - m), (-w / 2 + m, 0, h / 2 - m)], [(0, 1, 2, 3)], glow("螢幕光", kelvin(6900), 1.0, dim=dim, glass=True))
    put(lit, (x, y - d / 2 - 0.0006, z))
    lit["glow"] = "螢幕"
    out.append(lit)
    gl = kit.new("背景螢幕玻璃", [(-w / 2 + m, 0, -h / 2 + m), (w / 2 - m, 0, -h / 2 + m), (w / 2 - m, 0, h / 2 - m), (-w / 2 + m, 0, h / 2 - m)], [(0, 1, 2, 3)], M["亮黑"])
    put(gl, (x, y - d / 2 - 0.0002, z))
    out.append(gl)
    b = next(q for q in S["parts"] if q["name"].startswith("背景板") and abs(q["at"][0] - x) < q["size"][0] / 2)
    out += wires((x, y, z - h / 2 + 0.02), b["at"][1] - b["size"][1] / 2 + 0.002, b["at"][0] - b["size"][0] / 2, b["at"][0] + b["size"][0] / 2, M)
    return out


def wires(at, face, left, right, M):
    """螢幕的電線和訊號線：從螢幕背後靠到背景板上，貼著板子往下，兩段膠帶壓著，到地上以後一條從板子中間的縫、一條繞過板子右邊，收到後面去。
    face：板子的正面在哪（y），left、right：板子左右兩邊（x）"""
    (x, y, top), tape, out = at, (0.95, 0.52), []
    for name, dx, r, sway, mat, floor, tail in (
            ("螢幕的電線", 0.12, 0.0036, 0.011, M["黑線"], [(x + 0.21, face - 0.045), (x + 0.5, face - 0.03), (right - 0.05, face - 0.042), (right + 0.014, face - 0.02)], [(right + 0.015, face + 0.03), (right + 0.012, face + 0.066), (right - 0.03, face + 0.07)]),
            ("螢幕的訊號線", 0.06, 0.0032, -0.008, M["灰線"], [(x - 0.03, face - 0.05), (x - 0.42, face - 0.035), (left + 0.1, face - 0.044), (left + 0.01, face - 0.024)], [(left - 0.01, face), (left - 0.01, face + 0.03), (left - 0.016, face + 0.07), (left - 0.1, face + 0.086), (left - 0.5, face + 0.086)])):
        on = face - r - 0.0004                                      # 線的中心離板子多遠：剛好貼著
        P = [(x + dx, y, top), (x + dx, (y + face) / 2, top - 0.06), (x + dx, on, top - 0.13), (x + dx, on, top - 0.17)]
        for v in np.arange(tape[0], 0.05, -0.0717):                    # 膠帶那裡不會跑，中間鬆鬆的彎一點
            a = (tape[0] - v) / (tape[0] - tape[1])
            P.append((x + dx + sway * math.sin(math.pi * a) * (1 if a <= 1 else 0.8), on, float(v)))
        P += [(x + dx, on - 0.004, 0.03), (x + dx + (0.02 if dx > 0.1 else -0.02), on - 0.022, r + 0.0006)]
        out.append(lead(name, floor, r, mat, head=P, tail=[(*q, r + 0.0006) for q in tail], wob=0.008, seed=8))
    for v in tape:
        a, V, C, R = math.radians(3), [], 40, 4
        for j in range(R + 1):
            for i in range(C + 1):
                u, t = (i / C - 0.5) * 0.13, (j / R - 0.5) * 0.045
                up = max(0.0078 * math.exp(-((u - c) / 0.0075) ** 2) for c in (-0.03, 0.03))      # 有線的地方鼓起來
                V.append((x + 0.09 + u * math.cos(a) - t * math.sin(a), face - 0.0006 - up, v + u * math.sin(a) + t * math.cos(a)))
        out.append(kit.new("壓線的膠帶", V, [(j * (C + 1) + i, j * (C + 1) + i + 1, (j + 1) * (C + 1) + i + 1, (j + 1) * (C + 1) + i) for j in range(R) for i in range(C)], M["大力膠"], True, sharp=180))
    return out


# ---------- 主播台 ----------
@part("主播桌面")
def desk_top(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    out = [box(p["name"], p["at"], (w - 0.003, d - 0.003, h), M["桌面"], r=0.0018)]
    out.append(box("桌面封邊", (x, y, z - 0.0012), (w, d, h - 0.0028), M["封邊"], r=0.0015))
    gx, gy = x + w / 2 - 0.13, y + d / 2 - 0.075                       # 走線孔
    out.append(lathe("走線孔", [(0.0, 0.0005), (0.022, 0.0005), (0.023, 0.002), (0.031, 0.0022), (0.0325, 0.0)], (gx, gy, z + h / 2), M["黑塑膠"], 40))
    out.append(cable("桌上的線", [(gx, gy, z + h / 2 - 0.05), (gx - 0.004, gy - 0.004, z + h / 2 + 0.012), (gx - 0.05, gy + 0.01, z + h / 2 + 0.004), (gx - 0.2, gy + 0.045, z + h / 2 + 0.003), (gx - 0.34, gy + 0.03, z + h / 2 + 0.003)], 0.0021, M["黑線"], wob=0.006, n=3, seed=3))
    return out


@part("主播桌腳")
def desk_leg(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    out = [box(p["name"], (x, y, z + 0.006), (w, d, h - 0.012), M["黑烤漆"], r=0.0022)]
    out.append(lathe("調整腳", [(0, 0), (0.017, 0), (0.018, 0.004), (0.01, 0.007), (0.006, 0.014), (0, 0.014)], (x, y, 0), M["黑塑膠"], 24))
    return out


@part("桌腳的地桿", "桌面下的橫樑")
def desk_bar(p, S, M):
    return [box(p["name"], p["at"], p["size"], M["黑烤漆"], r=0.002)]


@part("桌下的延長線")
def strip(p, S, M):
    """延長線：四個插座、開關、插著兩個變壓器"""
    (x, y, z), (w, d, h), t = p["at"], p["size"], p.get("turn", 0)
    ca, sa = math.cos(math.radians(t)), math.sin(math.radians(t))
    here = lambda X, Y, Z: ((X - x) * ca + (Y - y) * sa, (Y - y) * ca - (X - x) * sa, Z - z)      # 棚裡的位置換成延長線自己的位置
    leg = here(*next(q for q in S["parts"] if q["name"] == "順著桌腳的線")["at"])
    out = [slab("延長線", (0, 0, 0), (w, d, h - 0.006), M["白塑膠"], 0.012, 0.006)]
    lamp = glow("開關燈", (1.0, 0.16, 0.05), 1.6)
    n = 4
    for i in range(n):
        cx = -w / 2 + 0.045 + i * 0.062
        out.append(slab("延長線插座", (cx, 0, h / 2 - 0.004), (0.044, 0.044, 0.003), M["黃白塑膠"], 0.006, 0.001))
        for dx in (-0.0065, 0.0065):
            out.append(box("插孔", (cx + dx, 0.005, h / 2 - 0.0022), (0.0024, 0.008, 0.001), M["黑塑膠"], r=0))
        out.append(box("插孔", (cx, -0.008, h / 2 - 0.0022), (0.005, 0.005, 0.001), M["黑塑膠"], r=0))
    sw = box("延長線開關", (w / 2 - 0.026, 0, h / 2 - 0.002), (0.018, 0.026, 0.008), lamp, r=0.001, tilt=(0, 6))
    sw["glow"] = "一直"
    out.append(sw)
    for i, (a, b) in enumerate(((0, 0.045), (2, 0.036))):              # 插著的變壓器和插頭
        cx = -w / 2 + 0.045 + a * 0.062
        out.append(slab("插頭", (cx, 0.002, h / 2 + b / 2 - 0.002), (0.034, 0.042, b), M["黑塑膠"], 0.006, 0.003))
        fl, o = -h / 2 + 0.0026, i * 0.016
        out.append(tube("插頭的線", [(cx, -0.018, h / 2 + b * 0.6), (cx - 0.006, -0.055, h / 2 + b * 0.5), (cx - 0.008, -0.085, 0.0), (cx + 0.02, -0.112 + o, fl), (cx + 0.07, -0.122 + o, fl), (w / 2 - 0.03, -0.085 + o, fl), (w / 2 + 0.03 - o, -0.04, fl), (w / 2 + 0.045 - o, 0.02, fl), (leg[0] - 0.004, leg[1] - 0.03, fl + 0.006), (leg[0] - 0.002 + o * 0.2, leg[1] - 0.004, 0.03), (leg[0] - 0.002 + o * 0.3, leg[1], 0.09), (leg[0] - 0.002 + o * 0.3, leg[1], 0.13)], 0.0022, M["黑線"]))
    pl, up = plug(S, "右牆裡面", False, M["白塑膠"])
    fl = -h / 2 + 0.0044
    out.append(tube("延長線的線", [(w / 2, 0, 0), (w / 2 + 0.06, 0.005, -0.012), (w / 2 + 0.2, -0.05, fl), (w / 2 + 0.4, 0.06, fl), (w / 2 + 0.75, 0.02, fl), (w / 2 + 1.0, 0.25, fl), (w / 2 + 1.6, 0.36, fl), here(2.42, 0.5, 0.0044), here(2.6, 0.78, 0.0044)] + [here(*q) for q in up], 0.0038, M["白塑膠"]))
    ob = group("桌下的延長線", [o for o in out if o is not sw])
    put(ob, (x, y, z), t)
    put(sw, (x + ca * (w / 2 - 0.026), y + sa * (w / 2 - 0.026), z + h / 2 - 0.002), t)
    return [ob, sw, pl]


@part("順著桌腳的線")
def leg_cable(p, S, M):
    (x, y, z), (_, _, h) = p["at"], p["size"]
    lo, hi = z - h / 2, z + h / 2
    out = []
    for k, (r, mat) in enumerate(((0.0035, "黑線"), (0.0026, "黑線"), (0.0024, "灰線"))):
        d = (k - 1) * 0.006
        out.append(cable("順著桌腳的線", [(x - 0.09 + d, y + 0.01, hi + 0.01), (x + d, y + 0.004 * k, hi - 0.05), (x + d * 0.6, y, z), (x + d, y + 0.003 * k, lo + 0.08), (x - 0.03 - 0.02 * k, y - 0.03, lo - 0.012), (x - 0.12, y - 0.09 - 0.02 * k, 0.006)], r, M[mat], wob=0.004, n=3, seed=11 + k))
    for zz in (hi - 0.12, z + 0.02, lo + 0.13):
        out.append(box("束帶", (x - 0.001, y - 0.002, zz), (0.022, 0.014, 0.012), M["黑塑膠"], r=0.004))
    return out


@part("稿紙")
def script(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    lo = z - h / 2
    out = sheets("稿紙", (x, y, lo), (w, d - 0.003), 7, paper_mat(M), p.get("turn", 0), 3)
    pen = [rod("原子筆", (0, 0, 0), (0, 0.118, 0), 0.0046, surface("筆身", "#24272c", rough=(0.25, 0.35)), 16), rod("原子筆", (0, 0.118, 0), (0, 0.13, 0), 0.0036, M["鍍鉻"], 16, 0.001), rod("原子筆", (0, -0.012, 0), (0, 0, 0), 0.003, M["鍍鉻"], 16), box("筆夾", (0, 0.018, 0.0056), (0.0028, 0.038, 0.0012), M["鍍鉻"], r=0.0004)]
    g = group("原子筆", pen)
    a, px, py = math.radians(p.get("turn", 0)), 0.0725, -0.0277
    zz, up = Stack((w, d - 0.003), 7, 3).rest(px, py, -21, -0.012, 0.13, 0.0046)
    put(g, (x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a), lo + zz), p.get("turn", 0) - 21, tilt=(up, 0))
    return out + [g]


@part("水瓶")
def bottle(p, S, M):
    (x, y, z), (w, _, h) = p["at"], p["size"]
    r, lo = w / 2, z - h / 2
    prof = [(0, 0.004), (r * 0.55, 0.002), (r * 0.86, 0.0), (r, 0.008)]
    for i in range(5):                                          # 一圈一圈的凹槽
        a = 0.02 + i * 0.013
        prof += [(r, a), (r * 0.955, a + 0.004), (r, a + 0.008)]
    prof += [(r, 0.088), (r * 0.985, 0.09), (r * 0.985, 0.136), (r, 0.138), (r * 0.97, 0.15), (r * 0.8, 0.168), (r * 0.52, 0.182), (0.0128, 0.19), (0.0128, h - 0.012)]
    out = [lathe("水瓶", prof, (x, y, lo), M["寶特瓶"], 48, sharp=180)]
    inner = [(0, 0.005)] + [(q[0] - 0.0012, max(0.0055, q[1])) for q in prof[2:] if q[1] < 0.137] + [(r * 0.95, 0.137), (0, 0.137)]
    out.append(lathe("瓶裡的水", inner, (x, y, lo), M["水"], 48, sharp=60))
    out.append(lathe("瓶身的標籤（留白）", [(r * 0.99 + 0.0004, 0.0905), (r * 0.99 + 0.0006, 0.1355)], (x, y, lo), M["瓶標"], 48))
    cap = [(0, 0), (0.0148, 0), (0.0152, 0.002), (0.0152, 0.013), (0.0138, 0.0148), (0, 0.0148)]
    out.append(lathe("瓶蓋", cap, (x, y, lo + h - 0.0148), M["瓶蓋"], 36))
    return out


def mug(name, x, y, lo, w, h, mat, turn=0):
    r = w / 2
    prof = [(0, 0.006), (r * 0.82, 0.004), (r * 0.86, 0), (r * 0.95, 0.006), (r, 0.02), (r, h - 0.003), (r - 0.0015, h), (r - 0.004, h - 0.002), (r - 0.0045, 0.02), (r * 0.8, 0.0095), (0, 0.0095)]
    out = [lathe(name, prof, (0, 0, 0), mat, 48)]
    P = [(r - 0.002, 0, h * 0.8), (r + 0.016, 0, h * 0.83), (r + 0.027, 0, h * 0.66), (r + 0.026, 0, h * 0.42), (r + 0.013, 0, h * 0.24), (r - 0.002, 0, h * 0.2)]
    out.append(tube(name, P, 0.0048, mat))
    return put(group(name, out), (x, y, lo), turn)


@part("馬克杯")
def mug_part(p, S, M):
    (x, y, z), (w, _, h) = p["at"], p["size"]
    out = [mug("馬克杯", x, y, z - h / 2, w, h, M["釉"], 142)]
    tea = surface("茶", "#3a2413", rough=(0.02, 0.05), spec=0.5)
    out.append(lathe("杯裡的茶", [(w / 2 - 0.0046, 0), (0, 0)], (x, y, z - h / 2 + 0.052), tea, 40))
    return out


def phone(name, at, size, M, turn, face_up=True):
    (x, y, z), (w, d, h) = at, size
    out = [slab(name, (0, 0, 0), (w, d, h), M["深灰塑膠"], 0.0105, 0.0022, seg=10), slab(name, (0, 0, h / 2 - 0.0003), (w - 0.004, d - 0.004, 0.0011), M["亮黑"], 0.0095, 0.0005, seg=10)]
    return put(group(name, out), (x, y, z), turn)


@part("手機")
def phone_part(p, S, M):
    return [phone("手機", p["at"], p["size"], M, p.get("turn", 0))]


# ---------- 椅子 ----------
def chair(S, M, at, yaw, height=165):
    """辦公椅：網背、布坐墊、五爪。朝向是 +y 轉 yaw 度，跟灰模同一套算法"""
    s = S.get("seat", {"min": 0.42, "max": 0.54})
    z = min(s["max"], max(s["min"], height / 100 * 0.247 + 0.055))
    out = []
    # 坐墊：前緣往下彎，中間坐久了有點凹
    W, D, T = 0.48, 0.46, 0.07
    n, rows = 132, []
    for sc, zz in ((0.0, 0.066), (0.35, 0.065), (0.62, 0.066), (0.8, 0.068), (0.87, 0.0675), (0.91, 0.066), (0.945, 0.0628), (0.97, 0.058), (0.99, 0.0515), (1.0, 0.044), (1.003, 0.035), (1.0, 0.026), (0.985, 0.012), (0.95, 0.003), (0.8, 0.0), (0.0, 0.0)):
        ring = []
        for i in range(n):
            q = 2 * math.pi * i / n
            q += 0.17 * math.sin(4 * q)                          # 四個圓角那裡點密一點，不然邊緣看得出一折一折
            c, si = math.cos(q), math.sin(q)
            a, b = math.copysign(abs(c) ** 0.52, c) * W / 2 * sc, math.copysign(abs(si) ** 0.52, si) * D / 2 * sc
            drop = 0.022 * max(0, b / (D / 2)) ** 3
            ring.append((a, b - 0.02, zz - drop - T))
        rows.append(ring)
    out.append(loft("椅子坐墊", rows, M["坐墊布"], cap=(True, True), sharp=180))
    out.append(slab("椅子底殼", (0, -0.02, -T - 0.008), (0.43, 0.41, 0.02), M["黑塑膠"], 0.09, 0.008))
    out.append(slab("椅子機構", (0, -0.03, -T - 0.042), (0.17, 0.22, 0.05), M["黑塑膠"], 0.025, 0.008))
    out.append(rod("椅子拉桿", (0.06, 0.02, -T - 0.045), (0.235, 0.03, -T - 0.05), 0.0045, M["黑塑膠"]))
    out.append(slab("椅子拉桿", (0.25, 0.03, -T - 0.05), (0.05, 0.022, 0.008), M["黑塑膠"], 0.008, 0.003))
    # 椅背：外框、網、後面的脊柱
    bw, bh, z0 = 0.44, 0.52, 0.10
    def back(u, v):                                             # u -1~1 左右，v 0~1 由下往上
        side = 0.045 * abs(u) ** 2.2
        lum = 0.028 * math.sin(math.pi * min(1, v * 1.25)) - 0.055 * max(0, v - 0.45) ** 1.5
        k = 1 - 0.1 * max(0, v - 0.55) - 0.08 * max(0, 0.25 - v) / 0.25
        return (u * bw / 2 * k, -0.285 + side + lum, z0 + v * bh)
    C, R = 14, 18
    V, uv = [], []
    for i in range(R + 1):
        for j in range(C + 1):
            v = 0.012 + 0.932 * i / R
            k = max(0.0, (v - 0.8) / 0.15, (0.14 - v) / 0.135)        # 跟外框一樣的圓角
            u = (-1 + 2 * j / C) * (0.8 + 0.2 * math.sqrt(max(0.0, 1 - k * k)))
            V.append(back(u, v))
            uv.append((u * bw / 2, v * bh))
    F = [(i * (C + 1) + j, i * (C + 1) + j + 1, (i + 1) * (C + 1) + j + 1, (i + 1) * (C + 1) + j) for i in range(R) for j in range(C)]
    net = kit.new("椅背網", V, F, M["椅背網"], True, uv=np.array(uv), sharp=180)
    c, ring = 0.2, []
    for a, b, q0 in ((1 - c, 1 - c, 0), (-1 + c, 1 - c, 90), (-1 + c, c * 0.7, 180), (1 - c, c * 0.7, 270)):
        for i in range(7):
            q = math.radians(q0 + 15 * i)
            ring.append(back(a + c * math.cos(q), min(1, max(0, b + c * 0.75 * math.sin(q) * (1 if q0 < 180 else 0.9)))))
    out.append(tube("椅背外框", ring, 0.0115, M["黑塑膠"], cyclic=True))
    lum = [back(-0.95 + 1.9 * i / 12, 0.4) for i in range(13)]
    rows = []
    for q in lum:
        rows.append([(q[0], q[1] - 0.012 + dy, q[2] + dz) for dy, dz in ((0, -0.028), (0.007, -0.026), (0.007, 0.026), (0, 0.028), (-0.005, 0.02), (-0.005, -0.02))])
    out.append(loft("椅背腰靠", rows, M["黑塑膠"]))
    spine = [(0, -0.1, -T - 0.045), (0, -0.23, -T - 0.05), (0, -0.315, -T + 0.03), (0, -0.33, 0.12), (0, -0.318, 0.31), (0, -0.312, 0.44)]
    rows = []
    for i in range(len(spine)):
        a, b = spine[max(0, i - 1)], spine[min(len(spine) - 1, i + 1)]
        t = np.array(b) - np.array(a)
        t = t / np.linalg.norm(t)
        nrm = np.cross(t, (1, 0, 0))
        w = (0.05, 0.048, 0.043, 0.036, 0.03, 0.026)[i]
        rows.append([tuple(np.array(spine[i]) + np.array((1, 0, 0)) * w * cx + nrm * 0.013 * cy) for cx, cy in ((-1, -0.6), (-0.8, -1), (0.8, -1), (1, -0.6), (1, 0.6), (0.8, 1), (-0.8, 1), (-1, 0.6))])
    ob = loft("椅背支架", rows, M["黑塑膠"])
    sub = ob.modifiers.new("s", "SUBSURF")
    sub.levels = sub.render_levels = 2
    out.append(ob)
    # 氣壓棒、五爪、輪子（高度從地面算，所以這裡減掉椅面高）
    out.append(rod("椅子氣壓棒", (0, 0, 0.09 - z), (0, 0, 0.25 - z), 0.026, M["黑塑膠"]))
    out.append(rod("椅子氣壓棒", (0, 0, 0.25 - z), (0, 0, -T - 0.05), 0.014, M["鍍鉻"]))
    out.append(lathe("椅子五爪", [(0, 0), (0.045, 0), (0.05, 0.012), (0.046, 0.05), (0.034, 0.062), (0, 0.062)], (0, 0, 0.066 - z), M["黑塑膠"], 32))
    g = random.Random(4)
    for i in range(5):
        a = math.radians(i * 72 + 36)
        d = np.array((-math.sin(a), math.cos(a), 0))
        e = np.array((math.cos(a), math.sin(a), 0))
        rows = []
        for t, w, top, bot in ((0.03, 0.027, 0.124, 0.078), (0.11, 0.024, 0.117, 0.076), (0.2, 0.02, 0.1, 0.071), (0.27, 0.0175, 0.086, 0.066), (0.292, 0.012, 0.08, 0.067)):
            rows.append([tuple(d * t + e * w * cx + np.array((0, 0, (bot if cy < 0 else top - 0.007 * abs(cx) ** 2) - z))) for cx, cy in ((-1, -1), (-1, 1), (-0.55, 1), (0, 1), (0.55, 1), (1, 1), (1, -1))])
        out.append(loft("椅子五爪", rows, M["黑塑膠"], sharp=50))
        c, yy = d * 0.28, g.uniform(0, 360)
        q = math.radians(yy)
        f, r = np.array((-math.sin(q), math.cos(q), 0)), np.array((math.cos(q), math.sin(q), 0))
        out.append(rod("椅子輪子", tuple(c + (0, 0, 0.066 - z)), tuple(c + (0, 0, 0.045 - z)), 0.0055, M["鐵灰"]))
        m = c + f * 0.014
        for s in (-1, 1):
            out.append(rod("椅子輪子", tuple(m + r * s * 0.006 + (0, 0, 0.025 - z)), tuple(m + r * s * 0.022 + (0, 0, 0.025 - z)), 0.025, M["黑塑膠"], 28, r_edge=0.004))
        out.append(rod("椅子輪子", tuple(m - r * 0.024 + (0, 0, 0.025 - z)), tuple(m + r * 0.024 + (0, 0, 0.025 - z)), 0.006, M["深灰塑膠"], 14))
    ob = group("辦公椅", out)
    put(ob, (at[0], at[1], z), yaw)
    put(net, (at[0], at[1], z), yaw)
    return [ob, net]


# ---------- 機器和燈 ----------
def stand(name, x, y, h, M, yaw=20, R=0.42):
    """燈架：三節、三隻腳，中間有旋鈕"""
    m = M["黑烤漆"]
    out = [rod(name, (x, y, 0.12), (x, y, h * 0.42), 0.0175, m), rod(name, (x, y, h * 0.4), (x, y, h * 0.74), 0.014, m), rod(name, (x, y, h * 0.7), (x, y, h), 0.011, M["鍍鉻"])]
    for zz, r in ((h * 0.42, 0.022), (h * 0.74, 0.019)):
        out.append(rod(name, (x, y, zz - 0.03), (x, y, zz + 0.012), r, M["黑塑膠"]))
        a = math.radians(yaw + 60)
        out.append(rod(name, (x, y, zz - 0.01), (x + 0.05 * math.cos(a), y + 0.05 * math.sin(a), zz - 0.01), 0.006, m))
        out.append(slab(name, (x + 0.06 * math.cos(a), y + 0.06 * math.sin(a), zz - 0.01), (0.026, 0.012, 0.026), M["黑塑膠"], 0.008, 0.003, turn=yaw + 60, face="y"))
    out.append(rod(name, (x, y, 0.5), (x, y, 0.55), 0.024, M["黑塑膠"]))
    out.append(rod(name, (x, y, 0.13), (x, y, 0.17), 0.024, M["黑塑膠"]))
    for i in range(3):
        a = math.radians(yaw + i * 120)
        e = (x + R * math.cos(a), y + R * math.sin(a), 0.014)
        out.append(rod(name, (x + 0.02 * math.cos(a), y + 0.02 * math.sin(a), 0.525), e, 0.009, m))
        out.append(rod(name, (x + 0.02 * math.cos(a), y + 0.02 * math.sin(a), 0.15), (x + R * 0.55 * math.cos(a), y + R * 0.55 * math.sin(a), 0.525 - (0.511) * 0.55 * R / (R - 0.02) * 0.97), 0.006, m))
        out.append(rod(name, (e[0] - 0.012 * math.cos(a), e[1] - 0.012 * math.sin(a), 0.022), (e[0] + 0.02 * math.cos(a), e[1] + 0.02 * math.sin(a), 0.012), 0.0125, M["黑塑膠"]))
    return out


def sandbag(x, y, turn, M):
    """壓腳的沙包"""
    out = []
    for s in (-1, 1):
        rows = []
        for i in range(9):
            t = i / 8 * 2 - 1
            k = max(0.12, (1 - abs(t) ** 3) ** 0.5)
            rows.append([(s * 0.075 + 0.07 * k * math.cos(q), t * 0.14, max(0.004, 0.045 + 0.045 * k * math.sin(q))) for q in np.linspace(0, 2 * math.pi, 16, endpoint=False)])
        out.append(loft("沙包", rows, M["布黑"], sharp=180))
    out.append(box("沙包", (0, 0, 0.082), (0.06, 0.05, 0.004), M["布黑"], r=0.001))
    return put(group("沙包", out), (x, y, 0), turn)


@part("燈架")
def light_stand(p, S, M):
    x, y, _ = p["at"]
    left = x < 0
    out = stand("燈架", x, y, p["size"][2] - 0.28, M, yaw=80 if left else 100)
    out.append(sandbag(x - 0.05 if left else x + 0.02, y + 0.24, 8 if left else -10, M))
    return [group("燈架", out)]


def aim(at, to):
    """看向某一點：回傳轉幾度、抬頭低頭幾度（正面是 +y）"""
    d = [to[i] - at[i] for i in range(3)]
    return math.degrees(math.atan2(-d[0], d[1])), math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))


@part("主燈板", "補燈板")
def panel(p, S, M):
    """平板柔光燈。正面照著主播，背面是散熱片、電源盒和垂下來的線"""
    (x, y, z), (w, d, h) = p["at"], p["size"]
    key = p["name"] == "主燈板"
    L = next(q for q in S["lights"] if q["name"] == ("主燈" if key else "補燈"))
    turn, pitch = aim(p["at"], L["aim"])
    body = [slab(p["name"], (0, 0, 0), (w, d * 0.8, h), M["黑烤漆"], 0.012, 0.004, face="y")]
    for s in (-1, 1):
        body.append(box(p["name"], (s * (w / 2 - 0.008), d * 0.42, 0), (0.016, 0.014, h), M["黑烤漆"]))
        body.append(box(p["name"], (0, d * 0.42, s * (h / 2 - 0.008)), (w - 0.0325, 0.014, 0.016), M["黑烤漆"]))
    for i in range(13):                                         # 散熱片
        body.append(box(p["name"], (-w * 0.3 + w * 0.6 * i / 12, -d * 0.52, 0.02), (0.004, 0.022, h * 0.62), M["黑烤漆"], r=0.0008, seg=1))
    body.append(box(p["name"], (0, -d * 0.72, -h * 0.33), (w * 0.36, 0.045, 0.09), M["深灰塑膠"], r=0.004))
    for i in range(2):
        body.append(rod(p["name"], (-0.04 + 0.08 * i, -d * 0.72 - 0.022, -h * 0.33), (-0.04 + 0.08 * i, -d * 0.72 - 0.036, -h * 0.33), 0.011, M["黑塑膠"]))
    body.append(box("燈背後的標籤（留白）", (0.06, -d * 0.4 - 0.001, h * 0.36), (0.09, 0.0016, 0.03), M["白塑膠"], r=0.0003, seg=1))
    face = kit.new(p["name"] + "發光面", [(-w / 2 + 0.016, 0, -h / 2 + 0.016), (w / 2 - 0.016, 0, -h / 2 + 0.016), (w / 2 - 0.016, 0, h / 2 - 0.016), (-w / 2 + 0.016, 0, h / 2 - 0.016)], [(0, 1, 2, 3)], glow(p["name"], kelvin(L["kelvin"]), 1.0))
    if face.data.polygons[0].normal.y < 0:
        face.data.flip_normals()
    face["glow"] = "主燈" if key else "補燈"
    g = group(p["name"], body)
    for o, dy in ((g, 0), (face, d * 0.41)):
        o.rotation_euler = (math.radians(pitch), 0, math.radians(turn))
        o.location = (x, y, z)
        if dy:
            kit.bpy.context.view_layer.update()
            o.location = o.matrix_world @ kit.Vector((0, dy, 0))
    # 掛在燈架上的 U 形架和電線
    a = math.radians(turn)
    r = (math.cos(a), math.sin(a))
    f = (-math.sin(a), math.cos(a))
    b = z - h / 2 - 0.05
    k = w / 2 + 0.018
    yo = [tube("燈的吊架", [(x + r[0] * k, y + r[1] * k, z), (x + r[0] * k, y + r[1] * k, b), (x - r[0] * k, y - r[1] * k, b), (x - r[0] * k, y - r[1] * k, z)], 0.008, M["黑烤漆"], smooth=False)]
    for s in (-1, 1):
        yo.append(rod("燈的吊架", (x + s * r[0] * (k - 0.02), y + s * r[1] * (k - 0.02), z), (x + s * r[0] * (k + 0.035), y + s * r[1] * (k + 0.035), z), 0.014, M["黑塑膠"]))
    yo.append(rod("燈的吊架", (x, y, b - 0.09), (x, y, b + 0.01), 0.016, M["黑塑膠"]))
    q = (x - f[0] * 0.05, y - f[1] * 0.05)
    pl, up = plug(S, "後牆左邊" if key else "右牆", True, M["黑塑膠"], -1)
    floor = [(x + 0.08, y - 0.16), (x - 0.4, y - 0.75), (-2.58, -3.2), (-2.6, -4.3), (-2.3, -4.5), (-0.8, -4.5)] if key else [(x + 0.17, y - 0.06), (x + 0.4, y + 0.18), (x + 0.6, y + 0.65)]
    yo += [pl, lead("燈的電線", floor, 0.0042, M["黑線"], tail=up, wob=0.018, seed=21 if key else 22, head=[
        (q[0], q[1], z - h * 0.35), (q[0] - f[0] * 0.05, q[1] - f[1] * 0.05, z - h * 0.75), (x + 0.02, y - 0.02, z - h * 1.4), (x + 0.03, y + 0.01, z * 0.62), (x - 0.02, y + 0.015, z * 0.42), (x + 0.03, y, z * 0.24), (x + 0.02, y - 0.03, 0.16), (x + 0.05, y - 0.06, 0.03)])]
    return [g, face, group("燈的吊架", yo)]


JOINT = ((-1.4, -1.95), (-1.26, -1.88))                             # 回傳螢幕的電線、訊號線，跟地上那兩條接在一起的地方


@part("回傳螢幕")
def monitor(p, S, M):
    """工作人員看的回傳螢幕，正面對著主播。手機側拍會拍到它的背面"""
    (x, y, z), (w, _, h), t = p["at"], p["size"], p.get("turn", 0)
    out = [slab("回傳螢幕", (0, 0.012, 0), (w, 0.02, h), M["黑塑膠"], 0.008, 0.003, face="y")]
    rows = []                                                   # 背面鼓起來的殼
    for k, (sx, sz, yy) in enumerate(((0.985, 0.975, 0.004), (0.96, 0.93, -0.008), (0.86, 0.78, -0.024), (0.7, 0.62, -0.034), (0.66, 0.57, -0.036))):
        ring = []
        for i in range(40):
            q = 2 * math.pi * i / 40
            c, s = math.cos(q), math.sin(q)
            ring.append((math.copysign(abs(c) ** 0.3, c) * w / 2 * sx, yy, math.copysign(abs(s) ** 0.3, s) * h / 2 * sz - 0.004 * k))
        rows.append(ring)
    out.append(loft("回傳螢幕背殼", rows, M["黑塑膠"], sharp=50))
    for i in range(16):                                         # 散熱孔
        out.append(box("散熱孔", (-0.12 + i * 0.016, -0.0352, h * 0.19), (0.0055, 0.004, 0.03), M["亮黑"], r=0.001, seg=1))
    out.append(slab("螢幕支架座", (0, -0.043, -0.01), (0.115, 0.014, 0.115), M["黑烤漆"], 0.008, 0.002, face="y"))
    for sx in (-1, 1):
        for sz in (-1, 1):
            out.append(rod("螺絲", (sx * 0.0375, -0.049, -0.01 + sz * 0.0375), (sx * 0.0375, -0.054, -0.01 + sz * 0.0375), 0.0048, M["鐵灰"], 16))
    out.append(box("螢幕貼紙（留白）", (0.135, -0.0368, -0.058), (0.05, 0.0012, 0.026), M["黃白塑膠"], r=0.0004, seg=1, tilt=(0, -4)))
    out.append(box("貼上去的膠帶", (-0.125, -0.0368, 0.068), (0.1, 0.0012, 0.024), M["白膠帶"], r=0.0003, seg=1, tilt=(0, 5)))
    ca, sa = math.cos(math.radians(t)), math.sin(math.radians(t))
    for i, xx in enumerate((-0.05, 0.03)):
        (X, Y), r = JOINT[i], (0.0036, 0.0028)[i]
        e = ((X - x) * ca + (Y - y) * sa, (Y - y) * ca - (X - x) * sa)
        out.append(box("螢幕插頭", (xx, -0.036, -h * 0.32), (0.018, 0.02, 0.026), M["黑塑膠"], r=0.002))
        out.append(tube("螢幕的線", [(xx, -0.04, -h * 0.36), (xx - 0.004, -0.05, -h * 0.55), (0.014 + 0.008 * i, -0.045, -0.4), (0.0 + 0.016 * i, -0.04, -0.52), (0.02 - 0.01 * i, -0.044, -0.68), (0.03 + 0.05 * i, -0.1, -0.88), (0.06 + 0.07 * i, -0.2, -z + 0.056), (0.09 + 0.08 * i, -0.26, -z + r + 0.001), (e[0] * 0.7 + 0.03, e[1] * 0.7 - 0.06, -z + r + 0.001), (*e, -z + 0.009)], r, M["灰線" if i else "黑線"]))
    g = put(group("回傳螢幕", out), (x, y, z), t)
    lit = kit.new("回傳螢幕畫面", [(-w / 2 + 0.01, 0, -h / 2 + 0.012), (w / 2 - 0.01, 0, -h / 2 + 0.012), (w / 2 - 0.01, 0, h / 2 - 0.01), (-w / 2 + 0.01, 0, h / 2 - 0.01)], [(3, 2, 1, 0)], glow("小螢幕光", kelvin(6900), 1.0, glass=True))
    a = math.radians(t)
    put(lit, (x - math.sin(a) * 0.0232, y + math.cos(a) * 0.0232, z), t)
    lit["glow"] = "小螢幕"
    return [g, lit]


@part("回傳螢幕架")
def mon_pole(p, S, M):
    (x, y, _), (w, d, h) = p["at"], p["size"]
    return [box(p["name"], p["at"], (w * 0.8, d * 0.6, h), M["黑烤漆"], turn=-28, r=0.003), box("理線夾", (x, y - 0.03, 0.5), (0.05, 0.02, 0.03), M["黑塑膠"], turn=-28)]


@part("回傳螢幕底座")
def mon_base(p, S, M):
    (x, y, _), (w, d, _) = p["at"], p["size"]
    out = [slab(p["name"], (x, y, 0.034), (w, d, 0.012), M["黑烤漆"], 0.03, 0.003, turn=-28)]
    a = math.radians(-28)
    for sx in (-1, 1):
        for sy in (-1, 1):
            u, v = sx * (w / 2 - 0.04), sy * (d / 2 - 0.04)
            c = (x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a), 0.017)
            out.append(rod("底座輪子", (c[0] - 0.009, c[1], c[2]), (c[0] + 0.009, c[1], c[2]), 0.017, M["深灰塑膠"], 20, r_edge=0.003))
    return out


@part("攝影機")
def camera(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    k, pl = M["深灰塑膠"], M["黑塑膠"]
    out = [box("攝影機", (0, -0.03, 0), (w * 0.62, d * 0.62, h * 0.66), k, r=0.012), box("攝影機", (0.0, -0.17, 0.0), (w * 0.5, 0.09, h * 0.5), pl, r=0.006)]
    out.append(rod("鏡頭", (0, 0.09, 0), (0, 0.17, 0), 0.044, pl, 36))
    out.append(rod("鏡頭", (0, 0.13, 0), (0, 0.15, 0), 0.047, k, 36))
    out.append(box("遮光罩", (0, 0.19, 0), (0.12, 0.05, 0.095), pl, r=0.006))
    out.append(rod("鏡片", (0, 0.2155, 0), (0, 0.2165, 0), 0.034, M["亮黑"], 36))
    out.append(tube("提把", [(0, 0.1, h * 0.33), (0, 0.1, h * 0.5), (0, 0.06, h * 0.56), (0, -0.09, h * 0.55), (0, -0.13, h * 0.5), (0, -0.13, h * 0.33)], 0.012, pl))
    out.append(rod("收音麥克風", (0.045, 0.02, h * 0.6), (0.045, 0.2, h * 0.6), 0.0105, M["布黑"], 18))
    out.append(slab("側邊螢幕", (-w * 0.42, 0.03, 0.03), (0.012, 0.1, 0.07), pl, 0.005, 0.002, face="x"))
    tl = glow("錄影燈", (1.0, 0.05, 0.03), 4.0)
    g = put(group("攝影機", out), (x, y, z), 2)
    lamp = kit.lathe("錄影燈", [(0, 0), (0.0045, 0), (0.004, 0.002), (0, 0.003)], (x + 0.0465, y + 0.1016, z + h * 0.27), tl, 16, tilt=(-90, 0))
    lamp["glow"] = "錄影"
    return [g, lamp]


@part("讀稿機")
def prompter(p, S, M):
    (x, y, z), (w, _, h) = p["at"], p["size"]
    pl, gl = M["黑塑膠"], surface("斜玻璃", "#3a4144", rough=(0.02, 0.05), glass=0.75, ior=1.5)
    out = [box("讀稿機", (0, 0.02, -h / 2 - 0.012), (w * 0.86, 0.27, 0.022), pl, r=0.004)]
    out.append(box("讀稿機玻璃", (0, 0.015, 0.005), (w * 0.8, 0.003, h * 1.3), gl, r=0.0005, seg=1, tilt=(45, 0)))
    for s in (-1, 1):
        out.append(kit.new("讀稿機遮布", [(s * w * 0.42, 0.12, -h / 2), (s * w * 0.42, -0.14, -h / 2), (s * w * 0.42, -0.14, h * 0.5), (s * w * 0.42, -0.02, h * 0.5)], [(0, 1, 2, 3)], M["布黑"]))
    out.append(kit.new("讀稿機遮布", [(-w * 0.42, -0.14, h * 0.5), (w * 0.42, -0.14, h * 0.5), (w * 0.42, -0.02, h * 0.5), (-w * 0.42, -0.02, h * 0.5)], [(0, 1, 2, 3)], M["布黑"]))
    for s in (-1, 1):
        out.append(rod("讀稿機支架", (s * 0.05, -0.3, -h / 2 - 0.03), (s * 0.05, 0.1, -h / 2 - 0.03), 0.0075, M["黑烤漆"]))
    return [put(group("讀稿機", out), (x, y, z), 2)]


@part("攝影機腳架")
def tripod(p, S, M):
    (x, y, z), (_, _, h) = p["at"], p["size"]
    top = z + h / 2
    m = M["黑烤漆"]
    out = [box("雲台", (x, y, top - 0.05), (0.09, 0.13, 0.07), M["深灰塑膠"], r=0.01), rod("雲台把手", (x + 0.05, y - 0.05, top - 0.05), (x + 0.16, y - 0.4, top - 0.18), 0.009, m), rod("雲台把手", (x + 0.13, y - 0.31, top - 0.145), (x + 0.165, y - 0.415, top - 0.185), 0.0145, M["黑塑膠"]), rod("雲台", (x, y, top - 0.16), (x, y, top - 0.08), 0.045, m, 32)]
    for i in range(3):
        a = math.radians(90 + 120 * i)
        c, s = math.cos(a), math.sin(a)
        A, B = (x + 0.05 * c, y + 0.05 * s, top - 0.14), (x + 0.46 * c, y + 0.46 * s, 0.0169)
        P = lambda t, o=0.0: (A[0] + (B[0] - A[0]) * t - s * o, A[1] + (B[1] - A[1]) * t + c * o, A[2] + (B[2] - A[2]) * t)
        for o in (-0.018, 0.018):
            out.append(rod("腳架腿", P(0, o), P(0.55, o), 0.0095, m))
        out.append(rod("腳架腿", P(0.45), P(1), 0.0095, M["鐵灰"]))
        out.append(rod("腳架腿", P(0.52), P(0.57), 0.024, M["黑塑膠"]))
        out.append(rod("腳架腳", P(0.985), P(1.01), 0.02, M["黑塑膠"]))
        out.append(rod("腳架中撐", (x, y, 0.33), P(0.66), 0.006, m))
    return [group("攝影機腳架", out)]


@part("折疊椅")
def folding(p, S, M):
    """收起來靠著牆的鐵椅"""
    (x, y, z), (_, d, h) = p["at"], p["size"]
    m = surface("鐵椅漆", "#6e726f", rough=(0.35, 0.5), dirt=0.2, spots=0.2)
    out = []
    for s in (-1, 1):
        out.append(tube("折疊椅", [(0.03, s * d / 2, -h / 2), (0.0, s * d / 2, -h * 0.1), (-0.03, s * d / 2, h * 0.35), (-0.035, s * (d / 2 - 0.02), h / 2)], 0.011, m))
        out.append(tube("折疊椅", [(-0.03, s * (d / 2 - 0.03), -h / 2), (0.005, s * (d / 2 - 0.03), -h * 0.05), (0.03, s * (d / 2 - 0.03), h * 0.2)], 0.0105, m))
    out.append(slab("折疊椅", (0.012, 0, -0.02), (0.022, d - 0.07, 0.36), M["黑塑膠"], 0.03, 0.006, face="x", tilt=(0, 4)))
    out.append(slab("折疊椅", (-0.034, 0, h * 0.38), (0.02, d - 0.03, 0.17), M["黑塑膠"], 0.03, 0.006, face="x", tilt=(0, -4)))
    return [put(group("折疊椅", out), (x, y, z), p.get("turn", 0))]


def bin_(name, x, y, w, h, mat, bag, seed=5):
    r = w / 2
    g = random.Random(seed)
    out = [lathe(name, [(0, 0.004), (r * 0.76, 0), (r * 0.78, 0.004), (r * 0.97, h - 0.01), (r, h - 0.006), (r, h), (r * 0.965, h - 0.001), (r * 0.76, 0.01), (0, 0.01)], (x, y, 0), mat, 48)]
    n = 60
    rows = []
    for k, (rr, zz, am) in enumerate(((r * 0.9, h - 0.09, 0.006), (r * 0.95, h - 0.03, 0.003), (r * 0.975, h + 0.002, 0.0015), (r * 1.02, h + 0.004, 0.0015), (r * 1.03, h - 0.02, 0.004), (r * 1.02, h - 0.055, 0.007))):
        ph = [g.uniform(0, 6.3) for _ in range(3)]
        rows.append([(x + (rr + am * (math.sin(i * 0.94 + ph[0]) + 0.6 * math.sin(i * 1.7 + ph[1]))) * math.cos(2 * math.pi * i / n), y + (rr + am * (math.sin(i * 0.94 + ph[0]) + 0.6 * math.sin(i * 1.7 + ph[1]))) * math.sin(2 * math.pi * i / n), zz + (0.008 * math.sin(i * 0.5 + ph[2]) if k == 5 else 0)) for i in range(n)])
    out.append(loft(name + "的袋子", rows, bag, cap=(False, False), sharp=180))
    return out


@part("垃圾桶")
def bin_hall(p, S, M):
    (x, y, _), (w, _, h) = p["at"], p["size"]
    out = bin_("垃圾桶", x, y, w, h, M["深灰塑膠"], M["垃圾袋"])
    g = random.Random(9)
    for i in range(5):                                          # 揉掉的紙
        V = kit.new("揉掉的紙", *ball(0.032, g), M["紙"], True, sharp=20)
        put(V, (x + g.uniform(-0.05, 0.05), y + g.uniform(-0.05, 0.05), h - 0.1 + 0.018 * i), g.uniform(0, 360), (g.uniform(0, 90), 0))
        out.append(V)
    return [group("垃圾桶", out)]


def ball(r, g, rough=0.35):
    """皺皺的一團"""
    n, m = 9, 14
    V, F = [], []
    for i in range(n + 1):
        for j in range(m):
            a, b = math.pi * i / n, 2 * math.pi * j / m
            k = r * (1 + g.uniform(-rough, rough) * 0.6)
            V.append((k * math.sin(a) * math.cos(b), k * math.sin(a) * math.sin(b), k * math.cos(a)))
    F = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n) for j in range(m)]
    return V, F


@part("工作人員的桌子")
def crew_desk(p, S, M):
    m = surface("白桌板", "#bdb8ad", "Plastic004", 0.4, detail=0.3, rough=(0.35, 0.5), bump=0.0001, dirt=0.12, smudge=("Fingerprints006", 0.7, 0.3))
    (x, y, z), _ = p["at"], p["size"]
    out = [box(p["name"], p["at"], p["size"], m, r=0.002)]
    lo = z + p["size"][2] / 2
    out.append(slab("鍵盤", (x + 0.02, y + 0.12, lo + 0.009), (0.44, 0.13, 0.018), M["黑塑膠"], 0.008, 0.003, turn=3))
    out.append(slab("滑鼠", (x + 0.34, y + 0.12, lo + 0.014), (0.06, 0.105, 0.028), M["黑塑膠"], 0.028, 0.012, turn=-8))
    out += sheets("工作人員的紙", (x - 0.4, y + 0.08, lo), (0.21, 0.297), 4, M["紙"], 14, 8)
    return out


@part("工作人員的螢幕")
def crew_monitor(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    out = [slab(p["name"], p["at"], (w, d * 0.6, h), M["黑塑膠"], 0.008, 0.003, face="y"), box("螢幕腳", (x, y - 0.02, z - h / 2 - 0.02), (0.05, 0.03, 0.12), M["黑塑膠"]), slab("螢幕腳", (x, y, 0.727), (0.22, 0.16, 0.012), M["黑塑膠"], 0.03, 0.003)]
    lit = kit.new("工作人員的螢幕畫面", [(x - w / 2 + 0.01, y + d * 0.3 + 0.0006, z - h / 2 + 0.012), (x + w / 2 - 0.01, y + d * 0.3 + 0.0006, z - h / 2 + 0.012), (x + w / 2 - 0.01, y + d * 0.3 + 0.0006, z + h / 2 - 0.01), (x - w / 2 + 0.01, y + d * 0.3 + 0.0006, z + h / 2 - 0.01)], [(3, 2, 1, 0)], glow("小螢幕光", kelvin(6900), 1.0, glass=True))
    lit["glow"] = "小螢幕"
    return out + [lit]


@part("桌腳")
def crew_leg(p, S, M):
    (x, y, z), (_, d, h) = p["at"], p["size"]
    m = M["鐵灰"]
    return [box("桌腳", (x, y - d / 2 + 0.02, z), (0.04, 0.03, h), m), box("桌腳", (x, y + d / 2 - 0.02, z), (0.04, 0.03, h), m), box("桌腳", (x, y, h - 0.03), (0.03, d, 0.03), m), box("桌腳", (x, y, 0.08), (0.025, d - 0.06, 0.025), m)]


# ---------- 門 ----------
@part("門")
def door(p, S, M):
    (x, y, z), (d, w, h) = p["at"], p["size"]
    wall = S["room"]["x"][1]
    out = [box("門", (x, y, z), (d * 0.8, w - 0.008, h - 0.012), M["門漆"], r=0.002)]
    f = 0.055
    for s in (-1, 1):
        out.append(box("門框", (wall - 0.02, y + s * (w / 2 + f / 2), h / 2 + 0.0038), (0.075, f, h + 0.0077), M["門框漆"], r=0.003))      # 跟上面那根對接。疊在同一個平面會互相擋光，變成黑塊
    out.append(box("門框", (wall - 0.02, y, h + f / 2 + 0.008), (0.075, w + 2 * f, f), M["門框漆"], r=0.003))
    out.append(box("踢板", (x - d * 0.4 - 0.001, y, 0.13), (0.0016, w - 0.06, 0.2), M["鐵灰"], r=0.0004, seg=1))
    fx = x - d * 0.4
    out.append(box("關門器", (fx - 0.025, y - w * 0.18, h - 0.07), (0.045, 0.2, 0.05), M["鐵灰"], r=0.006))
    out.append(tube("關門器", [(fx - 0.04, y - w * 0.12, h - 0.045), (fx - 0.12, y + w * 0.05, h - 0.03), (fx - 0.02, y + w * 0.2, h + 0.03)], 0.006, M["鐵灰"], smooth=False))
    out.append(box("門上的牌子（留白）", (fx - 0.0012, y - 0.02, 1.52), (0.0018, 0.2, 0.075), M["白塑膠"], r=0.0004, seg=1))
    for zz in (0.25, 1.05, 1.85):
        out.append(rod("門鉸鏈", (fx - 0.006, y - w / 2 - 0.002, zz - 0.045), (fx - 0.006, y - w / 2 - 0.002, zz + 0.045), 0.0065, M["鐵灰"]))
    return out


@part("門把")
def handle(p, S, M):
    (x, y, z), (d, w, _) = p["at"], p["size"]
    fx = x + d / 2 + 0.005                                      # 門板比尺寸表薄一點，把手要貼到門板
    k = M["鍍鉻"]
    return [slab("門把", (fx - 0.004, y + w / 2 - 0.01, z - 0.03), (0.007, 0.042, 0.17), k, 0.012, 0.002, face="x"), rod("門把", (fx - 0.005, y + w / 2 - 0.01, z), (fx - 0.05, y + w / 2 - 0.01, z), 0.0095, k), rod("門把", (fx - 0.045, y + w / 2 - 0.002, z), (fx - 0.045, y - w / 2, z), 0.0095, k), rod("鑰匙孔", (fx - 0.007, y + w / 2 - 0.01, z - 0.08), (fx - 0.0115, y + w / 2 - 0.01, z - 0.08), 0.009, M["鐵灰"])]


@part("地上的線")
def floor_cable(p, S, M):
    (x, y, _), (_, L, _), a = p["at"], p["size"], math.radians(p.get("turn", 0))
    q = lambda t, o=0.0: (x - math.sin(a) * t * L + math.cos(a) * o, y + math.cos(a) * t * L + math.sin(a) * o, 0)
    cx, cy, cz = next(k for k in S["parts"] if k["name"] == "攝影機")["at"]
    off = lambda d, e: [(cx + d, cy - 0.2, cz - 0.02), (cx + d * 1.4, cy - 0.29, cz - 0.13), (cx + d, cy - 0.19, cz * 0.6), (cx + d * 1.3, cy - 0.12, cz * 0.36), (cx + d, cy - 0.09, 0.14), (cx + d + e * 0.3, cy - 0.08, 0.02)]      # 從機器後面順著腳架中間下來
    if x < 0:                                                   # 左邊：訊號線接回傳螢幕；橘色延長線從後牆過來，給螢幕電
        pl, up = plug(S, "後牆左邊", False, M["橘線"])
        a_, b_ = JOINT
        out = [lead("地上的線", [(cx - 0.09, cy - 0.05), (cx - 0.26, cy + 0.2), (cx - 0.5, cy + 0.48), q(-0.5, 0.012)[:2], q(-0.1, -0.008)[:2], q(0.32, 0.014)[:2], (-0.92, -2.08), (-1.12, -1.95)], 0.0052, M["黑線"], head=off(-0.02, -0.09), tail=[(*b_, 0.009)], seed=51),
               lead("地上的線", [(-0.58, -4.46), (-0.5, -4.15), (-0.37, -3.72), q(-0.5, -0.02)[:2], q(-0.1, -0.046)[:2], q(0.32, -0.02)[:2], (-0.99, -2.15), (-1.22, -2.03)], 0.0036, M["橘線"], head=up[::-1], tail=[(*a_, 0.009)], seed=53), pl]
        for (X, Y), (dx, dy), mat in ((a_, (-0.85, 0.5), "橘線"), (b_, (-0.9, 0.4), "黑塑膠")):
            out.append(rod("線的接頭", (X - dx * 0.02, Y - dy * 0.02, 0.0098), (X + dx * 0.022, Y + dy * 0.022, 0.0098), 0.0095, M[mat]))
    else:                                                       # 右邊：攝影機的電插右牆；訊號線進牆上的線槽
        pl, up = plug(S, "右牆", False, M["黑塑膠"])
        sx, sy, _, _ = sockets(S)["右牆"]
        out = [lead("地上的線", [(cx + 0.07, cy - 0.02), (cx + 0.18, cy + 0.32), (cx + 0.27, cy + 0.86), q(-0.62, 0.06)[:2], q(-0.5)[:2], q(-0.17, 0.02)[:2], q(0.17, -0.012)[:2], q(0.32)[:2], (1.94, -0.84), (2.26, -0.82), (2.54, -1.02)], 0.0052, M["黑線"], head=off(0.035, 0.07), tail=up, seed=52),
               lead("地上的線", [(cx + 0.03, cy), (cx + 0.1, cy + 0.36), (cx + 0.19, cy + 0.88), q(-0.62, 0.015)[:2], q(-0.5, -0.03)[:2], q(-0.17, -0.02)[:2], q(0.17, -0.05)[:2], q(0.32, -0.03)[:2], (1.93, -0.77), (2.3, -0.74), (2.6, -0.9)], 0.0036, M["灰線"], head=off(0.01, 0.03), tail=[(sx - 0.016, sy + 0.08, 0.02), (sx - 0.002, sy + 0.05, 0.12), (sx - 0.0002, sy + 0.05, 0.3), (sx - 0.002, sy + 0.035, 0.44), (sx - 0.004, sy + 0.01, 0.48)], seed=54), pl]
    return out


@part("燈桿")
def pipe(p, S, M):
    (x, y, z), (L, d, _) = p["at"], p["size"]
    r, h = d / 2, S["room"]["h"]
    m = M["黑烤漆"]
    out = [rod("燈桿", (x - L / 2, y, z), (x + L / 2, y, z), r, m, 28)]
    for xx in np.linspace(x - L / 2 + 0.35, x + L / 2 - 0.35, 4):
        xx = float(xx)
        out.append(rod("吊桿", (xx, y, z + r), (xx, y, h), 0.005, M["鐵灰"], 12))
        out.append(lathe("吊桿座", [(0, 0), (0.03, 0), (0.03, 0.004), (0, 0.004)], (xx, y, h - 0.004), m, 24))
        out.append(slab("管夾", (xx, y, z), (0.036, d + 0.018, d + 0.018), M["深灰塑膠"], 0.03, 0.002, face="x"))
    g = random.Random(int(abs(y) * 10))
    P = []
    n = 26
    for i in range(n + 1):                                      # 順著桿子綁的電線，一段一段垂下來
        t = i / n
        P.append((x - L / 2 + L * t, y - r - 0.004 + g.uniform(-0.004, 0.004), z - r * 0.6 - (0.018 + g.uniform(0, 0.03)) * abs(math.sin(math.pi * t * 6.5))))
    wall = [(x + L / 2 + 0.05, y - 0.012, z - 0.1), (S["room"]["x"][1] - 0.014, y - 0.012, 2.632)]      # 右邊那一頭進牆上的線槽
    out.append(tube("燈桿上的線", P + wall, 0.0045, M["黑線"]))
    P = [(q[0], y + r * 0.7, z - r * 0.3 - (0.012 + g.uniform(0, 0.02)) * abs(math.sin(math.pi * (q[0] + 0.3) * 1.3))) for q in P]
    out.append(tube("燈桿上的線", P + [(q[0], y + 0.012, q[2]) for q in wall], 0.0035, M["黑線"]))
    for i in range(7):
        xx = x - L / 2 + L * (i + 0.5) / 6.5
        if xx < x + L / 2:
            out.append(rod("束帶", (xx, y, z), (xx + 0.012, y, z), r + 0.0045, M["黑塑膠"], 20))
    return [group("燈桿", out)]


@part("背光")
def spot(p, S, M):
    """吊在桿子上的小聚光燈，四片遮光葉"""
    (x, y, z), (w, _, _) = p["at"], p["size"]
    L = next(q for q in S["lights"] if q["name"].startswith("背光"))
    pole = next(q for q in S["parts"] if q["name"] == "燈桿" and abs(q["at"][1] - y) < 0.3)["at"][2]
    turn, pitch = aim((x, y, z - 0.03), (L["aim"][0], L["aim"][1], L["aim"][2]))
    m = M["黑烤漆"]
    n = 28
    rows = [[(w * 0.42 * k * math.cos(q), yy, w * 0.42 * k * math.sin(q)) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)] for yy, k in ((-0.115, 0.55), (-0.11, 0.8), (-0.06, 0.92), (0.05, 0.96), (0.055, 1.08), (0.085, 1.08), (0.086, 0.94), (0.07, 0.9))]
    body = [loft("背光", rows, m, sharp=30)]
    for i in range(6):
        body.append(rod("背光", (0, -0.1 + i * 0.012, 0), (0, -0.095 + i * 0.012, 0), w * 0.42, m, 28))
    for i, (sx, sz) in enumerate(((0, 1), (0, -1), (1, 0), (-1, 0))):
        a, L2 = w * 0.36, 0.085
        o = 0.05
        V = [(sx * a + sz * a, 0.088, sz * a + sx * a), (sx * a - sz * a, 0.088, sz * a - sx * a), (sx * (a + o) - sz * a * 0.8, 0.088 + L2, sz * (a + o) - sx * a * 0.8), (sx * (a + o) + sz * a * 0.8, 0.088 + L2, sz * (a + o) + sx * a * 0.8)]
        leaf = kit.new("遮光葉", V, [(0, 1, 2, 3)], kit.surface("遮光葉", "#121213", rough=(0.62, 0.8), spec=0.3))
        so = leaf.modifiers.new("t", "SOLIDIFY")
        so.thickness = 0.0012
        body.append(leaf)
    g = group("背光", body)

    def ahead(N, vec):                                          # 聚光燈往前最亮，斜到葉子張開的角度就幾乎沒有光。四面八方一樣亮的話，黑葉子也會被照成白的
        g = N.add("ShaderNodeNewGeometry")
        c = N.add("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        N.link(g.outputs["Normal"], c.inputs[0])
        N.link(g.outputs["Incoming"], c.inputs[1])
        return N.ramp(c.outputs["Value"], 0.75, 0.91, 0.005, 1.0)

    lens = lathe("背光鏡片", [(w * 0.37, 0), (w * 0.2, 0.006), (0, 0.009)], (0, 0, 0), glow("背光", kelvin(L["kelvin"]), 1.0, dim=ahead), 32)
    lens.data.transform(kit.Matrix.Rotation(-math.pi / 2, 4, "X"))
    lens.data.transform(kit.Matrix.Translation((0, 0.072, 0)))
    lens["glow"] = "背光"
    for o in (g, lens):
        o.location = (x, y, z - 0.03)
        o.rotation_euler = (math.radians(pitch), 0, math.radians(turn))
    k = w / 2 + 0.012
    a = math.radians(turn)
    r = (math.cos(a) * k, math.sin(a) * k)
    yo = [tube("背光吊架", [(x + r[0], y + r[1], z - 0.03), (x + r[0], y + r[1], z + 0.075), (x - r[0], y - r[1], z + 0.075), (x - r[0], y - r[1], z - 0.03)], 0.0065, m, smooth=False), box("背光夾具", (x, y, pole - 0.02), (0.05, 0.075, 0.09), M["深灰塑膠"], r=0.006), rod("背光夾具", (x, y - 0.03, pole - 0.03), (x, y - 0.085, pole - 0.03), 0.006, M["鐵灰"])]
    for q in (-1, 1):                                           # 燈身兩邊的轉軸和旋鈕，不然燈像飄在架子中間
        at = lambda d: (x + q * math.cos(a) * d, y + q * math.sin(a) * d, z - 0.03)
        yo += [rod("背光吊架", at(w * 0.38), at(k + 0.006), 0.0075, m), rod("背光旋鈕", at(k + 0.005), at(k + 0.023), 0.015, M["黑塑膠"])]
    yo.append(cable("背光的線", [(x, y + 0.02, z - 0.02), (x + 0.03, y + 0.1, z - 0.05), (x + 0.1, y + 0.05, z + 0.04), (x + 0.17, y + 0.02, pole)], 0.004, M["黑線"], wob=0.01, seed=61))
    return [g, lens, group("背光吊架", yo)]


@part("日光燈")
def tube_light(p, S, M):
    (x, y, _), (w, d, _) = p["at"], p["size"]
    L = next(q for q in S["lights"] if q["name"] == "日光燈")
    top = S["room"]["h"]
    wm = surface("白鐵皮", "#c4c2ba", rough=(0.35, 0.5), dirt=0.2, soft=0.0008)
    out = [box("日光燈座", (x, y, top - 0.022), (w, 0.06, 0.042), wm, r=0.003)]
    for s in (-1, 1):
        out.append(kit.new("日光燈反射板", [(x - w / 2, y + s * 0.028, top - 0.035), (x + w / 2, y + s * 0.028, top - 0.035), (x + w / 2, y + s * d / 2, top - 0.012), (x - w / 2, y + s * d / 2, top - 0.012)], [(0, 1, 2, 3)], wm))
    c = kelvin(L["kelvin"])
    green = tuple(v * k for v, k in zip(c, (0.93, 1.07, 0.9)))        # 帶一點綠
    lit = []
    for s in (-1, 1):
        def dim(N, vec):                                        # 燈管兩端會黑
            sp = N.add("ShaderNodeSeparateXYZ")
            N.link(vec, sp.inputs[0])
            return N.ramp(N.math("ABSOLUTE", sp.outputs[2]), w / 2 - 0.09, w / 2 - 0.02, 1.0, 0.35)
        t = lathe("日光燈管", [(0.013, -w / 2 + 0.03), (0.013, w / 2 - 0.03)], (0, 0, 0), glow("日光燈管", green, 1.0, dim=dim), 20)
        t.rotation_euler = (0, math.pi / 2, 0)
        t.location = (x, y + s * 0.034, top - 0.056)
        t["glow"] = "日光燈"
        lit.append(t)
        for q in (-1, 1):
            out.append(rod("燈管頭", (x + q * (w / 2 - 0.036), y + s * 0.034, top - 0.056), (x + q * (w / 2 - 0.018), y + s * 0.034, top - 0.056), 0.0136, M["鐵灰"], 20))
            out.append(box("燈腳座", (x + q * (w / 2 - 0.012), y + s * 0.034, top - 0.05), (0.014, 0.03, 0.045), M["白塑膠"], r=0.003))
    return [group("日光燈座", out), *lit]


# ---------- 更衣室的拉門 ----------
@part("更衣室拉門")
def slide(p, S, M):
    (x, y, z), (d, w, h) = p["at"], p["size"]
    out = [box("更衣室拉門", (x, y, z + 0.008), (d, w, h - 0.016), M["拉門"], r=0.0022)]
    f = x + d / 2
    hy = y + (w / 2 - 0.07) * (1 if y > 0 else 1)
    out.append(rod("拉門把手", (f + 0.032, hy, 0.86), (f + 0.032, hy, 1.24), 0.0095, M["黑烤漆"]))
    for zz in (0.9, 1.2):
        out.append(rod("拉門把手", (f, hy, zz), (f + 0.032, hy, zz), 0.007, M["黑烤漆"]))
    for s in (-1, 1):                                           # 吊輪
        yy = y + s * (w / 2 - 0.16)
        out.append(box("拉門吊片", (f + 0.003, yy, z + h / 2 - 0.02), (0.005, 0.038, 0.2), M["黑烤漆"], r=0.0008))
        out.append(rod("拉門吊輪", (f - 0.0105, yy, z + h / 2 + 0.062), (f + 0.02, yy, z + h / 2 + 0.062), 0.036, M["黑塑膠"], 32))
        for dz in (-0.07, -0.03):
            out.append(rod("螺絲", (f + 0.005, yy, z + h / 2 - 0.02 + dz), (f + 0.0095, yy, z + h / 2 - 0.02 + dz), 0.007, M["鐵灰"], 6))
    return [group("更衣室拉門", out)]


@part("拉門的軌道")
def track(p, S, M):
    (x, y, z), (_, w, _) = p["at"], p["size"]
    out = [box("拉門的軌道", (x + 0.006, y, z - 0.004), (0.008, w, 0.042), M["黑烤漆"], r=0.001)]
    for t in np.linspace(-0.47, 0.47, 5):
        yy = y + w * float(t)
        out.append(rod("軌道座", (S["room"]["x"][0], yy, z - 0.004), (x + 0.004, yy, z - 0.004), 0.011, M["黑烤漆"]))
        out.append(rod("螺絲", (x + 0.01, yy, z - 0.004), (x + 0.016, yy, z - 0.004), 0.009, M["鐵灰"], 6))
    for s in (-1, 1):
        out.append(box("軌道擋塊", (x + 0.015, y + s * (w / 2 - 0.03), z + 0.012), (0.024, 0.03, 0.045), M["黑烤漆"], r=0.003))
    return [group("拉門的軌道", out)]
