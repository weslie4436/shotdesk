"""有人在用的東西：掃具、瓶瓶罐罐、書包、外套、紙、盆栽、文具、杯子。學校、銀行、辦公室共用。
每一件都做在原點（底貼著地、背靠 +y），擺到哪裡、轉幾度由 rooms.stamp 決定，同一件用很多次不會變慢。"""
import math
import random

import bpy
import numpy as np
from mathutils import Vector

import kit
import rooms
from kit import box, group, lathe, loft, new, put, rod, slab, surface, tube

TAU = 2 * math.pi


# ---------- 材質 ----------
def M(name):
    """常用的材質。第一次用到才做"""
    if name in kit.MATS:
        return kit.MATS[name]
    S = surface
    pf = ("Fingerprints006", 0.5, 0.25)
    B = {
        "鍍鉻": lambda n: S(n, "#b9babc", rough=(0.1, 0.26), metal=1, smudge=("Fingerprints006", 0.3, 0.35), spots=0.15),
        "舊鍍鉻": lambda n: S(n, "#a9a8a4", rough=(0.16, 0.42), metal=1, smudge=("SurfaceImperfections016", 0.25, 0.5), dirt=0.35, spots=0.35),
        "不鏽鋼": lambda n: S(n, "#a6a7a7", rough=(0.24, 0.4), metal=1, scratch=("Scratches002", 0.4, 0.3), smudge=("SurfaceImperfections016", 0.6, 0.3), dirt=0.12),
        "鐵灰": lambda n: S(n, "#6d6f71", rough=(0.35, 0.5), metal=1, scratch=("Scratches002", 0.5, 0.35)),
        "鏽鐵": lambda n: S(n, "#6b4a35", rough=(0.7, 0.9), dirt=0.6, spots=0.3),
        "黑塑膠": lambda n: S(n, "#1b1b1c", "Plastic012A", 0.1, detail=0.35, rough=(0.45, 0.62), bump=0.00022, smudge=("Fingerprints006", 0.4, 0.2), spots=0.3),
        "深灰塑膠": lambda n: S(n, "#3b3c3e", "Plastic012A", 0.1, detail=0.3, rough=(0.45, 0.6), bump=0.0002, spots=0.15),
        "淺灰塑膠": lambda n: S(n, "#a7a8a4", "Plastic012A", 0.1, detail=0.25, rough=(0.4, 0.58), bump=0.00018, dirt=0.15, smudge=pf),
        "白塑膠": lambda n: S(n, "#cfccc4", rough=(0.33, 0.5), dirt=0.14, smudge=("Fingerprints006", 0.35, 0.25)),
        "黃白塑膠": lambda n: S(n, "#c6bda5", rough=(0.4, 0.55), dirt=0.25),
        "黑烤漆": lambda n: S(n, "#1f1f21", "Plastic012A", 0.12, detail=0.3, rough=(0.38, 0.55), bump=0.00012, smudge=pf, spots=0.25),
        "白烤漆": lambda n: S(n, "#c3c0b7", rough=(0.35, 0.5), dirt=0.15, low=0.3, smudge=pf),
        "亮黑": lambda n: S(n, "#0b0b0c", rough=(0.05, 0.1), smudge=("Fingerprints003", 0.3, 0.3)),
        "素燒盆": lambda n: S(n, "#8a5c43", rough=(0.62, 0.82), dirt=0.35, low=0.3, spots=0.3, bump=0.0004),
        "紅塑膠": lambda n: S(n, "#9c2f28", rough=(0.32, 0.5), dirt=0.2, scratch=("Scratches002", 0.4, 0.3)),
        "藍塑膠": lambda n: S(n, "#2f5f8f", rough=(0.32, 0.5), dirt=0.2, scratch=("Scratches002", 0.4, 0.35)),
        "綠塑膠": lambda n: S(n, "#3c7a5c", rough=(0.32, 0.5), dirt=0.2, scratch=("Scratches002", 0.4, 0.35)),
        "黃塑膠": lambda n: S(n, "#c9a23a", rough=(0.35, 0.5), dirt=0.2, scratch=("Scratches002", 0.4, 0.3)),
        "粉紅塑膠": lambda n: S(n, "#c58088", rough=(0.35, 0.5), dirt=0.2, scratch=("Scratches002", 0.4, 0.3)),
        "磁": lambda n: S(n, "#d9d8d0", rough=(0.05, 0.14), dirt=0.12, smudge=("SurfaceImperfections014", 0.5, 0.25), coat=0.3),
        "舊磁": lambda n: S(n, "#cfcbbd", rough=(0.07, 0.2), dirt=0.3, smudge=("SurfaceImperfections016", 0.5, 0.35), coat=0.3, low=0.3),
        "棉線": lambda n: S(n, "#a39d8c", rough=(0.9, 1.0), dirt=0.55, spec=0.1, grain=0.6),
        "濕棉線": lambda n: S(n, "#6f6a5c", rough=(0.5, 0.75), dirt=0.6, spec=0.35, grain=0.6),
        "木柄": lambda n: S(n, "#b18a58", "ash_veneer", 0.5, keep=0.35, rough=(0.45, 0.62), dirt=0.3, turn=(math.pi / 2, 0, 0)),
        "鋁": lambda n: S(n, "#b4b5b3", rough=(0.3, 0.45), metal=1, dirt=0.15, scratch=("Scratches002", 0.4, 0.3)),
        "橡膠黑": lambda n: S(n, "#1d1d1d", rough=(0.55, 0.75), dirt=0.2, spots=0.4),
        "橡膠灰": lambda n: S(n, "#4a4a49", rough=(0.6, 0.8), dirt=0.3, spots=0.4),
        "紙": lambda n: S(n, "#d9d6cd", "Paper001", 0.3, detail=0.6, rough=(0.75, 0.9), bump=0.0002),
        "衛生紙": lambda n: S(n, "#dedbd3", "Paper001", 0.12, detail=0.7, rough=(0.9, 1.0), bump=0.0006, spec=0.1),
        "紙芯": lambda n: S(n, "#a98d68", "Paper001", 0.2, rough=(0.8, 0.95)),
        "紙箱": lambda n: S(n, "#a18765", "Cardboard004", 0.5, keep=0.25, detail=0.8, rough=(0.75, 0.9), bump=0.0008, dirt=0.15),
        "封箱膠帶": lambda n: S(n, "#b08a52", rough=(0.18, 0.35), dirt=0.15, soft=0.002),
        "垃圾袋": lambda n: S(n, "#c9cac7", rough=(0.25, 0.45), soft=0.002),
        "黑垃圾袋": lambda n: S(n, "#17181a", rough=(0.2, 0.4), soft=0.004),
        "黃膠帶": lambda n: S(n, "#b99a3a", rough=(0.55, 0.75), dirt=0.3),
        "白膠帶": lambda n: S(n, "#c9c3b2", rough=(0.6, 0.8), dirt=0.3),
        "透明塑膠": lambda n: S(n, "#eef4f5", rough=(0.03, 0.1), glass=1.0, ior=1.25, smudge=("Fingerprints003", 0.15, 0.15)),
        "水": lambda n: S(n, "#f4fafa", rough=(0.0, 0.0), glass=1.0, ior=1.33),
        "黑線": lambda n: S(n, "#151516", rough=(0.45, 0.6), spots=0.2),
        "灰線": lambda n: S(n, "#6a6a68", rough=(0.5, 0.65)),
        "白線": lambda n: S(n, "#c2bfb5", rough=(0.45, 0.6), dirt=0.25),
        "黑布": lambda n: S(n, "#19191b", "Fabric039", 0.3, rough=(0.85, 0.95), bump=0.0008, soft=0.006, spec=0.2),
        "釉": lambda n: S(n, "#26303c", rough=(0.12, 0.22), coat=0.4, smudge=("Fingerprints003", 0.12, 0.2)),
        "白釉": lambda n: S(n, "#d6d2c7", rough=(0.1, 0.2), coat=0.4, dirt=0.1, smudge=("Fingerprints003", 0.12, 0.2)),
        "茶": lambda n: S(n, "#3a2413", rough=(0.02, 0.05)),
        "咖啡": lambda n: S(n, "#1c0f08", rough=(0.02, 0.05)),
    }
    return B[name](name)


def cloth_mat(name, color, tex="cotton_jersey", size=0.2, sheen=0.1, dirt=0.15, bump=0.0006, detail=0.8, rough=(0.82, 0.96), **kw):
    return surface("布 " + name, color, tex, size, detail=detail, rough=rough, bump=bump, sheen=sheen, spec=0.2, dirt=dirt, **kw)


def plastic(color, rough=(0.33, 0.5), dirt=0.18, **kw):
    return surface("塑膠 " + color, color, rough=rough, dirt=dirt, smudge=("Fingerprints006", 0.4, 0.25), scratch=("Scratches002", 0.5, 0.25), **kw)


# ---------- 小工具 ----------
def strands(name, paths, r, mat, res=1, order=3, curve=3):
    """很多條線一次做成一個東西（拖把的布條、流蘇、刷毛）"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = r, res, curve
    for P in paths:
        sp = cu.splines.new("NURBS")
        sp.points.add(len(P) - 1)
        for p, q in zip(sp.points, P):
            p.co = (*q[:3], 1)
            p.radius = q[3] if len(q) > 3 else 1
        sp.order_u, sp.use_endpoint_u = min(order, len(P)), True
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(mat)
    return ob


def sheet(name, f, nu, nv, mat, thick=0.0, uv=None, smooth=True, inner=None):
    """用函數 f(u, v)→(x, y, z) 做一片面（布、紙、葉子），u v 都是 0 到 1"""
    V = [f(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    T = [(i / nu, j / nv) if uv is None else uv(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    F = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    ob = new(name, V, F, mat, smooth, uv=np.array(T), sharp=180)
    if thick:
        so = ob.modifiers.new("t", "SOLIDIFY")
        so.thickness, so.offset = thick, 0
        if inner:
            ob.data.materials.append(inner)
            so.material_offset = 1
    return ob


class Wave:
    """一條自己會皺的曲線：好幾個頻率疊起來，每個 seed 不一樣"""

    def __init__(self, seed, n=5, lo=1.0, hi=7.0):
        g = random.Random(seed)
        self.k = [(g.uniform(lo, hi), g.uniform(0, TAU), 1 / (1 + i * 0.6)) for i in range(n)]
        self.s = sum(w for _, _, w in self.k)

    def __call__(self, t):
        return sum(w * math.sin(TAU * f * t + p) for f, p, w in self.k) / self.s


def crumple(name, r, mat, seed=1, squash=0.8, n=3):
    """揉掉的紙、皺皺的一團"""
    import bmesh
    g = np.random.default_rng(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=n, radius=1.0)
    P = np.array([v.co[:] for v in bm.verts])
    D = np.zeros(len(P))
    for _ in range(26):                                          # 一刀一刀切平，邊角才會尖尖的
        d = g.standard_normal(3)
        d /= np.linalg.norm(d)
        h = g.uniform(0.62, 0.96)
        over = P @ d - h
        D = np.where(over > 0, over, 0)
        P = P - D[:, None] * d * 1.15
    P += g.normal(0, 0.012, P.shape)
    for v, p in zip(bm.verts, P):
        v.co = (p[0] * r, p[1] * r, (p[2] * squash + squash * 0.86) * r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    kit.fix(ob, True, 28)
    return ob


# ---------- 掃具 ----------
def mop(kind="站", L=1.28, wet=False, handle="木柄", seed=1, n=170):
    """布條拖把。kind：站＝布條朝下攤在地上；晾＝倒過來，布條在上面垂下來；掛＝柄在上面，布條離地垂著"""
    g = random.Random(seed)
    mat = M("濕棉線" if wet else "棉線")
    paths = []
    for i in range(n):
        a = g.uniform(0, TAU)
        c, s = math.cos(a), math.sin(a)
        e = g.uniform(0.75, 1.12)
        k = lambda q: g.uniform(-q, q)
        rr = g.uniform(0.004, 0.03)
        if kind == "站":
            R = 0.09 + 0.10 * e * g.uniform(0.5, 1.15)
            P = [(c * rr, s * rr * 0.6, 0.235), (c * (rr + 0.03), s * (rr + 0.03) * 0.7, 0.225), (c * 0.07 * e + k(0.012), s * 0.07 * e + k(0.012), 0.13), (c * 0.092 * e + k(0.016), s * 0.092 * e + k(0.016), 0.042), (c * R + k(0.02), s * R + k(0.02), 0.008 + g.random() * 0.022), (c * (R + 0.05) + k(0.045), s * (R + 0.05) + k(0.045), 0.006 + g.random() * 0.012)]
        elif kind == "掛":
            P = [(c * rr, s * rr * 0.6, 0.31), (c * (rr + 0.022), s * (rr + 0.022) * 0.7, 0.29), (c * 0.062 * e + k(0.012), s * 0.05 * e + k(0.012), 0.18), (c * 0.07 * e + k(0.018), s * 0.056 * e + k(0.018), 0.08), (c * 0.066 * e + k(0.024), s * 0.052 * e + k(0.024), 0.02 * e + k(0.03))]
        else:
            top = L
            hang = 0.30 * e
            P = [(c * rr, s * rr * 0.6, top), (c * (rr + 0.015), s * (rr + 0.015), top + 0.045 * e), (c * (0.055 + 0.03 * e) + k(0.012), s * (0.05 + 0.03 * e) + k(0.012), top + 0.03 * e), (c * (0.07 + 0.03 * e) + k(0.014), s * (0.065 + 0.03 * e) + k(0.014), top - hang * 0.4), (c * (0.062 + 0.03 * e) + k(0.018), s * (0.058 + 0.03 * e) + k(0.018), top - hang)]
        paths.append(P)
    out = [strands("拖把布條", paths, 0.0041, mat)]
    base = {"站": 0.225, "掛": 0.3, "晾": 0.0}[kind]
    h = M(handle)
    if kind == "晾":
        out += [rod("拖把柄", (0, 0, 0.0), (0, 0, L - 0.03), 0.0125, h, 18), rod("拖把頭", (0, 0, L - 0.07), (0, 0, L + 0.012), 0.022, M("鐵灰"), 18)]
    else:
        out += [rod("拖把柄", (0, 0, base), (0, 0, L), 0.0125, h, 18), rod("拖把頭", (0, 0, base - 0.008), (0, 0, base + 0.07), 0.022, M("鐵灰"), 18, r2=0.015)]
        out.append(tube("拖把吊繩", [(0, 0.006, L - 0.02), (0.012, 0.01, L + 0.02), (0.0, 0.012, L + 0.06), (-0.012, 0.01, L + 0.02), (0, 0.006, L - 0.02)], 0.0014, M("白線")))
    return out


def bucket(color="#2f6f9c", w=0.28, h=0.27, handle=True, water=0.0, up=False):
    """塑膠水桶：兩道加強的圈、鐵絲提把倒向一邊"""
    m = plastic(color, dirt=0.3)
    R, r = w / 2, w / 2 * 0.76
    k = lambda t: r + (R - r) * t
    prof = [(0, 0.006), (r * 0.9, 0.004), (r * 0.94, 0), (r, 0.004), (k(0.55), h * 0.55), (k(0.62) + 0.003, h * 0.6), (k(0.64) + 0.003, h * 0.64), (k(0.66), h * 0.66), (k(0.9), h * 0.9), (R * 0.985, h - 0.012), (R + 0.006, h - 0.011), (R + 0.007, h - 0.002), (R, h), (R - 0.004, h - 0.003), (k(0.5) - 0.004, h * 0.5), (r - 0.004, 0.01), (0, 0.01)]
    out = [lathe("水桶", prof, (0, 0, 0), m, 56, sharp=50)]
    if handle:
        P = [(R + 0.004, 0, h - 0.03)] + [((R + 0.012) * math.cos(q), -(R * 0.93) * math.sin(q) if up is False else 0.0, h - 0.03 + (0.03 * math.sin(q) if up is False else (R + 0.03) * math.sin(q))) for q in np.linspace(0.1, math.pi - 0.1, 15)] + [(-R - 0.004, 0, h - 0.03)]
        out.append(tube("水桶提把", P, 0.0022, M("舊鍍鉻")))
        out += [box("水桶耳", (s * (R + 0.004), 0, h - 0.03), (0.012, 0.03, 0.036), m, r=0.004) for s in (-1, 1)]
    if water:
        out.append(lathe("桶裡的水", [(k(water) - 0.005, 0), (0, 0)], (0, 0, h * water), surface("髒水", "#5e5a4c", rough=(0.02, 0.06), dirt=0.3), 48))
    return out


def ladle(color="#c9a23a"):
    """水瓢"""
    m = plastic(color)
    out = [lathe("水瓢", [(0, 0.003), (0.052, 0), (0.058, 0.004), (0.082, 0.085), (0.085, 0.088), (0.0835, 0.09), (0.08, 0.087), (0.056, 0.007), (0, 0.006)], (0, 0, 0), m, 44, sharp=50)]
    out.append(loft("水瓢柄", [[(0.078 + t * 0.16, w * a, 0.078 + 0.012 * t + h * b) for a, b in ((-1, 0), (-0.8, 1), (0.8, 1), (1, 0), (0.6, -0.4), (-0.6, -0.4))] for t, w, h in ((0, 0.018, 0.006), (0.3, 0.013, 0.007), (0.9, 0.014, 0.006), (1.0, 0.009, 0.004))], m))
    return out


def longpan(color="#5b7f8f", L=0.78):
    """學校那種長柄畚箕"""
    m = plastic(color, dirt=0.4)
    w, d, h = 0.29, 0.25, 0.105
    V = [(-w / 2, -d / 2, 0.002), (w / 2, -d / 2, 0.002), (w / 2 * 0.86, d / 2, 0.004), (-w / 2 * 0.86, d / 2, 0.004), (-w / 2, -d / 2, 0.012), (w / 2, -d / 2, 0.012), (w / 2 * 0.86, d / 2, h), (-w / 2 * 0.86, d / 2, h)]
    ob = new("畚箕", V, [(0, 1, 2, 3), (1, 5, 6, 2), (3, 2, 6, 7), (0, 3, 7, 4)], m)
    so = ob.modifiers.new("t", "SOLIDIFY")
    so.thickness = 0.0035
    be = ob.modifiers.new("b", "BEVEL")
    be.width, be.segments = 0.004, 2
    out = [ob, box("畚箕", (0, d / 2 - 0.03, h - 0.004), (w * 0.82, 0.06, 0.004), m, r=0.0015), rod("畚箕柄", (0, d / 2 - 0.02, h - 0.02), (0, d / 2 + 0.03, h + L), 0.0105, M("鋁"), 18), rod("畚箕柄", (0, d / 2 + 0.021, h + L - 0.13), (0, d / 2 + 0.031, h + L + 0.012), 0.0135, m, 18)]
    return out


def broom(color="#b5493c", L=1.2, seed=3, loop=False):
    """塑膠掃把：一排軟毛，用久了往一邊歪。loop：柄的頂端綁一圈繩子，掛在鉤子上"""
    g = random.Random(seed)
    m = plastic(color, dirt=0.25)
    out = [loft("掃把頭", [[(x * w, y * d, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for w, d, z in ((0.135, 0.024, 0.105), (0.14, 0.026, 0.12), (0.12, 0.024, 0.15), (0.03, 0.017, 0.185), (0.017, 0.016, 0.22))], m, sharp=40), rod("掃把柄", (0, 0, 0.2), (0, 0, L), 0.0115, M("木柄"), 18)]
    paths = []
    for i in range(46):
        for j in range(5):
            x, y = (i / 45 - 0.5) * 0.265, (j / 4 - 0.5) * 0.036
            f = 1 + 0.32 * abs(i / 45 - 0.5) * 2
            sw = 0.022 + g.uniform(-0.006, 0.006)
            paths.append([(x, y, 0.108), (x * (1 + (f - 1) * 0.4) + sw * 0.25, y * 1.2, 0.06), (x * f + sw + g.uniform(-0.006, 0.006), y * 1.6 + g.uniform(-0.006, 0.006), 0.004 + g.random() * 0.01)])
    out.append(strands("掃把毛", paths, 0.0022, surface("掃把毛" + color, color, rough=(0.6, 0.8), dirt=0.5), res=0))
    if loop:
        out.append(tube("掃把吊繩", [(0.004, 0.004, L - 0.03), (0.014, 0.01, L + 0.02), (0.006, 0.016, L + 0.072), (-0.006, 0.016, L + 0.072), (-0.014, 0.01, L + 0.02), (-0.004, 0.004, L - 0.03)], 0.0017, plastic("#a5443c")))
    return out


def toilet_brush():
    m, w = M("白塑膠"), surface("刷毛白", "#c5c2b6", rough=(0.8, 0.95), dirt=0.35)
    g = random.Random(4)
    paths = []
    for i in range(420):
        a, z = g.uniform(0, TAU), g.uniform(0.02, 0.1)
        r = 0.042 * math.sin(math.pi * min(1, (z - 0.01) / 0.09)) ** 0.5
        paths.append([(0, 0, z), (r * math.cos(a), r * math.sin(a), z + g.uniform(-0.006, 0.006))])
    out = [strands("馬桶刷毛", paths, 0.0007, w, res=0, order=2), rod("馬桶刷", (0, 0, 0.02), (0, 0, 0.4), 0.0075, m, 16), rod("馬桶刷", (0, 0, 0.32), (0, 0, 0.42), 0.0115, m, 18)]
    out.append(lathe("馬桶刷座", [(0, 0.003), (0.055, 0), (0.06, 0.005), (0.052, 0.1), (0.055, 0.14), (0.0525, 0.14), (0.049, 0.1), (0.056, 0.008), (0, 0.006)], (0, 0, 0), m, 40))
    return out


def squeegee(L=0.5):
    out = [box("刮水器", (0, 0, 0.03), (0.42, 0.018, 0.03), M("鋁"), r=0.004), box("刮水器膠條", (0, 0, 0.008), (0.43, 0.006, 0.022), M("橡膠黑"), r=0.001), rod("刮水器柄", (0, 0, 0.04), (0, 0, 1.15), 0.011, M("鋁"), 16), rod("刮水器柄", (0, 0, 1.03), (0, 0, 1.17), 0.0135, M("藍塑膠"), 16)]
    return out


def coil_hose(color="#3c7a5c", R=0.2, turns=5, r=0.009, seed=5, tail=None):
    """一圈一圈放在地上的水管"""
    g = random.Random(seed)
    P = []
    for t in range(turns):
        k, ox, oy = R * g.uniform(0.82, 1.1), g.uniform(-0.03, 0.03), g.uniform(-0.03, 0.03)
        for i in range(14):
            a = TAU * i / 14
            P.append((ox + k * math.cos(a), oy + k * math.sin(a) * 0.9, r + min(t, 3) * r * 1.5 + g.uniform(0, 0.006)))
    for q in tail or [(R * 1.4, 0.05, r), (R * 2.0, 0.12, r), (R * 2.3, 0.02, r)]:
        P.append(q)
    return [tube("水管", P, r, plastic(color, rough=(0.25, 0.45), dirt=0.3), res=5)]


def roll(w=0.11, h=0.095, core=0.021, used=1.0, tail=True, seed=1):
    """一捲衛生紙，站著放"""
    R = core + (w / 2 - core) * used
    out = [lathe("衛生紙", [(core, 0.001), (R - 0.004, 0.0), (R, 0.004), (R, h - 0.004), (R - 0.004, h), (core, h - 0.001), (core, 0.001)], (0, 0, 0), M("衛生紙"), 44, sharp=50), lathe("紙芯", [(core, 0.0005), (core, h - 0.0005), (core - 0.0012, h - 0.0005), (core - 0.0012, 0.0005)], (0, 0, 0), M("紙芯"), 32)]
    if tail:
        w1 = Wave(seed)
        out.append(sheet("衛生紙尾", lambda u, v: (R * math.cos(0.4) + 0.001 + 0.008 * v * v + 0.004 * w1(u + v), R * math.sin(0.4) - v * 0.055, 0.004 + u * (h - 0.008)), 10, 10, M("衛生紙"), 0.0003))
    return out


def rubber_gloves(color="#c98a8f"):
    """搭在水槽邊的橡膠手套：兩隻疊在一起，手指垂下來"""
    m = surface("橡膠手套" + color, color, rough=(0.3, 0.5), dirt=0.3, soft=0.004)
    out = []
    for k, (ox, tw) in enumerate(((-0.05, -8), (0.055, 12))):
        w = Wave(11 + k)
        parts = [loft("手套", [[(ox + 0.055 * sc * math.cos(q) * (1 + 0.12 * w(q / TAU + v)), 0.012 + 0.016 * math.sin(q) * op + bend, z) for q in np.linspace(0, TAU, 20, endpoint=False)] for v, (z, sc, op, bend) in enumerate(((0.05, 1.05, 1.3, 0.02), (0.02, 1.0, 1.0, 0.03), (-0.02, 0.92, 0.7, 0.034), (-0.08, 0.86, 0.75, 0.03), (-0.14, 0.95, 0.8, 0.026), (-0.18, 0.8, 0.7, 0.024)))], m, sharp=180, cap=(False, True))]
        for i in range(4):
            x = ox + (i - 1.5) * 0.024
            parts.append(tube("手套手指", [(x, 0.036, -0.165), (x + (i - 1.5) * 0.003, 0.036, -0.2), (x + (i - 1.5) * 0.007 + 0.006 * w(i * 0.3), 0.034, -0.235 - 0.012 * (1 - abs(i - 1.5) / 1.5))], 0.0105, m))
        parts.append(tube("手套手指", [(ox + 0.04, 0.036, -0.09), (ox + 0.068, 0.036, -0.12), (ox + 0.078, 0.034, -0.155)], 0.0115, m))
        g = group("橡膠手套", parts)
        put(g, (0, 0, 0), 0, (0, tw * 0.4))
        out.append(g)
    return out


# ---------- 洗手、衛浴 ----------
def tap(style="押"):
    """公共廁所的水龍頭：短短的，上面一個按鈕或十字把手。+y 是牆，水往 -y 出"""
    k = M("舊鍍鉻")
    out = [lathe("水龍頭", [(0, 0), (0.024, 0), (0.025, 0.004), (0.0165, 0.01), (0.0155, 0.07), (0.018, 0.078), (0.018, 0.1), (0.014, 0.106), (0, 0.106)], (0, 0, 0), k, 32)]
    out.append(tube("水龍頭", [(0, 0, 0.082), (0, -0.045, 0.094), (0, -0.09, 0.093), (0, -0.112, 0.078), (0, -0.113, 0.06)], 0.0105, k))
    if style == "押":
        out.append(lathe("水龍頭鈕", [(0, 0), (0.0165, 0), (0.0205, 0.004), (0.0205, 0.018), (0.016, 0.023), (0, 0.024)], (0, 0, 0.106), k, 32))
    else:
        out.append(rod("水龍頭把", (0, 0, 0.106), (0, 0, 0.118), 0.007, k, 16))
        for a in range(4):
            q = a * math.pi / 2 + 0.35
            out.append(rod("水龍頭把", (0, 0, 0.12), (0.03 * math.cos(q), 0.03 * math.sin(q), 0.123), 0.0052, k, 14, r2=0.0068))
    return out


BASIN = lambda deep=0.14: ((1.0, 0.0), (1.004, 0.006), (0.99, 0.012), (0.95, 0.013), (0.9, 0.008), (0.86, -0.006), (0.8, -0.05), (0.66, -deep * 0.82), (0.42, -deep), (0.12, -deep * 1.03), (0.05, -deep * 1.04))


def basin(w=0.42, d=0.4, deep=0.14):
    """嵌進檯面的橢圓洗手盆，上緣凸出來一圈。原點在檯面高度"""
    rows, n = [], 64
    for kx, z in BASIN(deep):
        rows.append([(math.cos(q) * w / 2 * kx, math.sin(q) * d / 2 * kx, z) for q in np.linspace(0, TAU, n, endpoint=False)])
    out = [loft("洗手盆", rows, M("舊磁"), cap=(False, True), sharp=60)]
    out.append(lathe("排水孔", [(0, 0.001), (0.02, 0.001), (0.023, 0.003), (0.0235, 0), (0, -0.001)], (0, 0, -deep * 1.03), M("舊鍍鉻"), 32))
    out.append(lathe("溢水孔", [(0, 0), (0.009, 0), (0.0095, 0.002), (0.006, 0.0022), (0, 0.0005)], (0, d / 2 * 0.77, -0.055), M("舊鍍鉻"), 24, tilt=(68, 0)))
    return out


def wetbasin(seed=1, front=-0.232, w=0.42, d=0.4):
    """用過的洗手盆：檯面和盆裡的水珠、水龍頭旁邊一灘水、溢水孔往下的黃漬、排水孔一圈髒、盆邊發霉的矽利康。
    座標跟 basin 一樣。乾乾淨淨、一滴水都沒有的洗手台，一放大就是電腦做的。front 檯面前緣在哪"""
    g, R = random.Random(seed), BASIN()

    def on(q, s):                                               # 盆面上的一點：q 哪個方向，s 從盆邊（0）到盆底（10）
        i = min(int(s), len(R) - 2)
        k, z = (R[i][j] + (R[i + 1][j] - R[i][j]) * (s - i) for j in (0, 1))
        return Vector((math.cos(q) * w / 2 * k, math.sin(q) * d / 2 * k, z))

    def up(q, s):                                               # 那一點朝哪裡（朝盆裡、朝上）
        n = (on(q + 0.02, s) - on(q - 0.02, s)).cross(on(q, min(s + 0.02, 9.98)) - on(q, s - 0.02))
        n.normalize()
        return -n if n.z < 0 else n

    def skin(q0, q1, s0, s1, nq, ns, mat, lift=0.0005):
        P = [(q0 + (q1 - q0) * i / nq, s0 + (s1 - s0) * j / ns) for j in range(ns + 1) for i in range(nq + 1)]
        F = [(j * (nq + 1) + i, j * (nq + 1) + i + 1, (j + 1) * (nq + 1) + i + 1, (j + 1) * (nq + 1) + i) for j in range(ns) for i in range(nq)]
        return new("水垢", [on(*p) + up(*p) * lift for p in P], F, mat, True, [(i / nq, j / ns) for j in range(ns + 1) for i in range(nq + 1)], 180)

    def uv(N):
        q = N.add("ShaderNodeSeparateXYZ")
        N.link(N.add("ShaderNodeTexCoord").outputs["UV"], q.inputs[0])
        return q.outputs[0], q.outputs[1]

    def streak(N, v):                                           # 一條一條往下流
        x, y = uv(N)
        c = N.add("ShaderNodeCombineXYZ")
        N.link(N.math("MULTIPLY", x, 7.0), c.inputs[0])
        N.link(N.math("MULTIPLY", y, 0.9), c.inputs[1])
        side = N.ramp(N.math("ABSOLUTE", N.math("SUBTRACT", N.math("MULTIPLY", x, 2.0), 1.0)), 0.15, 1.0, 1.0, 0.0)
        return N.math("MULTIPLY", N.math("MULTIPLY", side, N.ramp(y, 0.0, 0.12)), N.ramp(N.noise(c.outputs[0], 1.0, 4, 0.6), 0.34, 0.7, 0.05, 0.55))

    def scum(N, v):                                             # 越靠近排水孔越髒
        x, y = uv(N)
        return N.math("MULTIPLY", N.ramp(y, 0.0, 0.85), N.ramp(N.noise(v, 34.0, 4, 0.65), 0.34, 0.66, 0.08, 0.6))
    mold = lambda N, v, c: N.mix(N.math("MULTIPLY", N.ramp(N.noise(v, 46.0, 4, 0.7), 0.5, 0.64), 0.8), c, (0.035, 0.034, 0.03))
    ring = [[(math.cos(q) * (w / 2 + e), math.sin(q) * (d / 2 + e), z) for q in np.linspace(0, TAU, 64, endpoint=False)] for e, z in ((-0.001, 0.0034), (0.0014, 0.0028), (0.0038, 0.0012), (0.0048, -0.0002))]
    out = [loft("矽利康", ring, surface("矽利康", "#948f82", rough=(0.32, 0.5), dirt=0.3, extra=mold), cap=(False, False), sharp=180)]
    out += [skin(math.pi / 2 - 0.2, math.pi / 2 + 0.2, 6.25, 8.9, 14, 16, surface("黃水垢", "#7d6138", rough=(0.35, 0.6), alpha=streak)),
            skin(0, TAU, 7.6, 9.0, 72, 8, surface("盆底水垢", "#6b5b40", rough=(0.4, 0.65), alpha=scum))]
    # 水：檯面上靠近盆子的多、越遠越少；盆邊、盆裡也有；水龍頭旁邊積一灘
    P = []
    while len(P) < 74:
        q, e = g.uniform(0, TAU), 1.05 + 0.75 * g.random() ** 2
        x, y = math.cos(q) * w / 2 * e, math.sin(q) * d / 2 * e
        if front + 0.012 < y < 0.285 and math.hypot(x, y - 0.245) > 0.042 and abs(x) < 0.325:
            P.append(((x, y, -0.0002), (0, 0, 1), 0.0011 + 0.0036 * g.random() ** 2.4, 0))
    for _ in range(34):
        q, s = g.uniform(0, TAU), g.choice((g.uniform(2.2, 3.8), g.uniform(5.2, 8.6), g.uniform(6.0, 8.8)))
        P.append((on(q, s), up(q, s), 0.0010 + 0.0024 * g.random() ** 2, g.uniform(0.2, 1.6) if s > 5 else 0))
    out.append(beads(P, seed))
    s = g.choice((-1, 1))
    out += [film(x, y, -0.0002, r, seed * 7 + i) for i, (x, y, r) in enumerate(((0.075 * s, 0.258, 0.026), (-0.085 * s, 0.25, 0.013), (g.uniform(-0.2, 0.2), -0.217, 0.0085), (0.262 * s, g.uniform(-0.1, 0.12), 0.03), (0.292 * s, 0.17, 0.012), (-0.255 * s, g.uniform(-0.12, 0.1), 0.017)))]
    return out


def lobes(seed, ks=(1, 2, 3, 5)):
    """繞一圈會接回來的高低起伏（Wave 繞一圈接不起來，會多一個缺口）"""
    g = random.Random(seed)
    a = [(k, g.uniform(0, TAU), g.uniform(0.5, 1) / k ** 0.6) for k in ks]
    s = sum(h for _, _, h in a)
    return lambda t: sum(h * math.cos(TAU * k * t + p) for k, p, h in a) / s


def beads(P, seed=1, name="水珠"):
    """一顆一顆的水。P 是 [(在哪, 那個面朝哪, 半徑, 往下拖多長)]。扁扁的，邊不是正圓"""
    g, V, F, n = random.Random(seed), [], [], 14
    for c, m, r, run in P:
        m = Vector(m).normalized()
        dn = Vector((0, 0, -1)) - m * m.dot(Vector((0, 0, -1)))
        dn = dn.normalized() if dn.length > 0.05 else m.orthogonal().normalized()
        side, w, b = m.cross(dn), lobes(g.random(), (2, 3)), len(V)
        for k, h in ((1.0, 0.0), (0.94, 0.34), (0.76, 0.68), (0.44, 0.93), (0.02, 1.0)):
            for i in range(n):
                q = TAU * i / n
                e = r * k * (1 + 0.16 * w(i / n))
                a = math.sin(q)
                V.append(Vector(c) + side * (math.cos(q) * e) + dn * (a * e * (1 + (run if a > 0 else 0))) + m * (h * max(0.0005, r * 0.36)))
        F += [(b + j * n + i, b + j * n + (i + 1) % n, b + (j + 1) * n + (i + 1) % n, b + (j + 1) * n + i) for j in range(4) for i in range(n)] + [tuple(b + 4 * n + i for i in range(n))]
    return new(name, V, F, drops(), True, None, 180)


def film(x, y, z, r, seed=1):
    """檯面上薄薄一灘水，邊歪歪的"""
    w, n = lobes(seed), 72
    rows = [[(x + math.cos(q) * r * k * (1 + 0.34 * w(q / TAU)) * 1.35, y + math.sin(q) * r * k * (1 + 0.34 * w(q / TAU)), z + h) for q in np.linspace(0, TAU, n, endpoint=False)] for k, h in ((1.0, 0.0), (0.985, 0.0004), (0.95, 0.0007), (0.8, 0.0009), (0.3, 0.0009))]
    return loft("一灘水", rows, drops("濕掉的檯面", 0.77), cap=(False, True), sharp=180)


def trap(color="#b9b6aa", h=0.62):
    """洗手台底下的 U 型彎和水管。原點在盆底"""
    m = surface("水管塑膠", color, rough=(0.4, 0.55), dirt=0.45, low=0.4)
    out = [rod("排水管", (0, 0, -0.02), (0, 0, -0.16), 0.019, m, 24), tube("排水管", [(0, 0, -0.15), (0, 0, -0.24), (0, 0.035, -0.275), (0, 0.075, -0.24), (0, 0.08, -0.19), (0, 0.12, -0.165), (0, 0.24, -0.165)], 0.0185, m)]
    out += [rod("排水管接頭", (0, 0, -0.17), (0, 0, -0.135), 0.0265, m, 24), rod("排水管接頭", (0, 0.2, -0.165), (0, 0.235, -0.165), 0.0265, m, 24), lathe("牆蓋", [(0.02, 0), (0.042, 0), (0.036, 0.01), (0.02, 0.012)], (0, 0.235, -0.165), M("舊鍍鉻"), 30, tilt=(90, 0))]
    for x in (0.09,):
        out += [tube("給水軟管", [(x - 0.09, 0.14, 0.02), (x - 0.06, 0.15, -0.1), (x, 0.2, -0.22), (x, 0.235, -0.26)], 0.0055, M("不鏽鋼")), lathe("三角凡爾", [(0, 0), (0.013, 0), (0.013, 0.05), (0, 0.05)], (x, 0.245, -0.26), M("舊鍍鉻"), 20, tilt=(90, 0))]
    return out


def urinal():
    """掛牆小便斗：背靠 +y。底下的橢圓鬥口往前伸，上面一個感應沖水盒"""
    m = M("舊磁")
    rows, n = [], 48
    # 由上往下一圈一圈：寬、前面伸多遠、後面貼牆
    for z, w, fr, k in ((1.17, 0.27, 0.10, 0.5), (1.185, 0.29, 0.13, 0.5), (1.17, 0.325, 0.17, 0.55), (1.05, 0.335, 0.2, 0.6), (0.85, 0.34, 0.24, 0.65), (0.68, 0.35, 0.31, 0.75), (0.6, 0.355, 0.335, 0.8), (0.52, 0.34, 0.325, 0.8), (0.42, 0.27, 0.24, 0.8), (0.36, 0.17, 0.14, 0.8), (0.34, 0.1, 0.08, 0.8)):
        ring = []
        for q in np.linspace(0, TAU, n, endpoint=False):
            c, s = math.cos(q), math.sin(q)
            x = math.copysign(abs(c) ** k, c) * w / 2
            y = 0.17 - (fr * abs(s) ** (k * 0.9) if s < 0 else 0)
            ring.append((x, y, z))
        rows.append(ring)
    body = loft("小便斗", rows, m, sharp=50)
    sub = body.modifiers.new("s", "SUBSURF")
    sub.levels = sub.render_levels = 1
    cut = loft("小便斗挖空", [[(math.cos(q) * w / 2, y0 + math.sin(q) * dy, z) for q in np.linspace(0, TAU, 40, endpoint=False)] for z, w, y0, dy in ((1.09, 0.17, -0.02, 0.05), (1.04, 0.23, -0.03, 0.12), (0.85, 0.25, -0.05, 0.145), (0.68, 0.27, -0.06, 0.17), (0.56, 0.25, -0.03, 0.14), (0.47, 0.16, 0.0, 0.08), (0.44, 0.07, 0.01, 0.03))], m, sharp=50)
    bo = body.modifiers.new("cut", "BOOLEAN")
    bo.operation, bo.object, bo.solver = "DIFFERENCE", cut, "EXACT"
    dep = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(body.evaluated_get(dep), depsgraph=dep)
    body.modifiers.clear()
    body.data = me
    bpy.data.objects.remove(cut)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(50))
    out = [body]
    out += [slab("小便斗濾蓋", (0, -0.01, 0.462), (0.1, 0.07, 0.008), M("白塑膠"), 0.03, 0.003)]
    out.append(lathe("芳香球", [(0, 0), (0.016, 0.002), (0.019, 0.009), (0.015, 0.016), (0, 0.018)], (0.02, -0.02, 0.468), surface("芳香球", "#6d9ab5", rough=(0.4, 0.6)), 24))
    out += [slab("小便斗感應盒", (0, 0.155, 1.32), (0.125, 0.028, 0.125), M("不鏽鋼"), 0.008, 0.003, face="y"), slab("小便斗感應窗", (0, 0.1395, 1.335), (0.034, 0.003, 0.022), M("亮黑"), 0.004, 0.0008, face="y"), rod("沖水管", (0, 0.145, 1.18), (0, 0.145, 1.265), 0.0125, M("舊鍍鉻"), 20)]
    return out


def splitter():
    """小便斗中間的隔板"""
    m = surface("隔板", "#9fb0a8", "Plastic004", 0.4, detail=0.35, rough=(0.28, 0.42), bump=0.0001, dirt=0.18, smudge=("Fingerprints006", 0.6, 0.35))
    return [slab("小便斗隔板", (0, 0, 1.12), (0.4, 0.018, 0.86), m, 0.05, 0.002, face="y")] + [box("隔板角鐵", (0, 0.0, z), (0.0, 0.0, 0.0), m) for z in ()]


def squat():
    """蹲式馬桶：陶瓷，嵌在地上，前面一個蓋頭。+y 是蓋頭那邊"""
    m = M("舊磁")
    rows, n = [], 56
    for k, z in ((1.0, 0.0), (1.0, 0.045), (0.985, 0.052), (0.8, 0.05), (0.74, 0.036), (0.7, -0.05), (0.5, -0.14), (0.2, -0.17)):
        rows.append([(math.copysign(abs(math.cos(q)) ** 0.7, math.cos(q)) * 0.14 * (k if k > 0.8 else k * 0.86), math.copysign(abs(math.sin(q)) ** 0.8, math.sin(q)) * 0.3 * (k if k > 0.8 else k * 1.06), z) for q in np.linspace(0, TAU, n, endpoint=False)])
    out = [loft("蹲式馬桶", rows, m, cap=(False, True), sharp=50)]
    hood = []
    for t in np.linspace(0, 1, 9):
        a = t * math.pi / 2
        hood.append([(math.cos(q) * 0.115 * math.cos(a * 0.5), 0.2 + 0.1 * math.sin(a) - 0.035, 0.05 + 0.16 * abs(math.sin(q)) * math.cos(a)) for q in np.linspace(0, math.pi, 21)])
    out.append(loft("馬桶蓋頭", hood, m, cap=(False, False), wrap=False, sharp=60))
    so = out[-1].modifiers.new("t", "SOLIDIFY")
    so.thickness = 0.014
    out.append(rod("沖水管", (0, 0.33, 0.1), (0, 0.33, 1.9), 0.016, M("舊鍍鉻"), 20))
    out.append(lathe("沖水把手", [(0, 0), (0.02, 0), (0.024, 0.01), (0.02, 0.045), (0, 0.05)], (0, 0.33, 0.72), M("舊鍍鉻"), 28))
    out.append(rod("沖水把手", (0, 0.31, 0.745), (0, 0.24, 0.735), 0.0065, M("舊鍍鉻"), 14))
    return out


def soap_net():
    """網袋裝的肥皂，吊在水龍頭上"""
    net = surface("紅網", "#b2452e", rough=(0.5, 0.7), alpha=lambda N, v: N.ramp(N.math("MULTIPLY", N.math("ABSOLUTE", N.math("SINE", N.math("MULTIPLY", sep(N, v)[0], 700))), N.math("ABSOLUTE", N.math("SINE", N.math("MULTIPLY", sep(N, v)[1], 700)))), 0.12, 0.24, 1, 0))
    soap = surface("肥皂", "#c9b487", rough=(0.35, 0.55), dirt=0.3, spec=0.5)
    out = [slab("肥皂", (0, 0, -0.115), (0.075, 0.034, 0.05), soap, 0.02, 0.014, face="y", tilt=(0, 16))]
    rows = []
    w = Wave(3)
    for t, r in ((0, 0.003), (0.35, 0.006), (0.55, 0.026), (0.75, 0.045), (0.92, 0.04), (1.0, 0.014)):
        rows.append([(r * math.cos(q) * (1 + 0.1 * w(q / TAU + t)), r * 0.62 * math.sin(q), -0.155 * t) for q in np.linspace(0, TAU, 26, endpoint=False)])
    out.append(loft("肥皂網袋", rows, net, cap=(False, True), sharp=180))
    out.append(tube("網袋的繩子", [(0, 0, -0.01), (0.004, 0.004, 0.02), (0.012, 0.016, 0.028), (0.0, 0.03, 0.026), (-0.01, 0.016, 0.028), (-0.004, 0.004, 0.02), (0, 0, -0.01)], 0.0016, surface("紅繩", "#a33d2a", rough=(0.7, 0.9))))
    return out


def sep(N, v):
    s = N.add("ShaderNodeSeparateXYZ")
    N.link(v, s.inputs[0])
    return s.outputs


def sponge(color="#b7a13f"):
    return [slab("菜瓜布", (0, 0, 0.011), (0.075, 0.115, 0.022), surface("海綿" + color, color, rough=(0.9, 1.0), dirt=0.4, grain=2.5), 0.008, 0.004), slab("菜瓜布", (0, 0, 0.026), (0.076, 0.114, 0.009), surface("菜瓜布綠", "#3f5b41", rough=(0.9, 1.0), dirt=0.4, grain=3.0), 0.008, 0.003)]


def pump(color="#c98b6a", h=0.17, blank=True):
    """按壓的洗手乳"""
    body = surface("洗手乳瓶" + color, color, rough=(0.12, 0.25), coat=0.2, dirt=0.15, smudge=("Fingerprints003", 0.15, 0.3))
    k = M("白塑膠")
    r = 0.034
    out = [lathe("洗手乳", [(0, 0), (r - 0.004, 0), (r, 0.004), (r, h * 0.55), (r * 0.9, h * 0.64), (0.014, h * 0.7), (0.014, h * 0.74), (0, h * 0.74)], (0, 0, 0), body, 40), lathe("洗手乳壓頭", [(0, 0), (0.0165, 0), (0.0165, h * 0.1), (0.0125, h * 0.12), (0.006, h * 0.12), (0.006, h * 0.22), (0.0125, h * 0.225), (0.0125, h * 0.275), (0, h * 0.28)], (0, 0, h * 0.72), k, 28), rod("洗手乳壓頭", (0, 0, h * 0.965), (0, -0.045, h * 0.94), 0.0055, k, 14, r2=0.0035)]
    out.append(lathe("洗手乳標籤", [(r + 0.0004, h * 0.12), (r + 0.0005, h * 0.5)], (0, 0, 0), surface("標籤白", "#c9c6bc", rough=(0.35, 0.5), dirt=0.15), 40))
    return out


# ---------- 垃圾、紙 ----------
def paperball(name, r, mat, seed=1, squash=0.8):
    """揉成一團的紙：一片一片的小平面，中間夾著往裡凹的摺痕。crumple 是遠看用的，近看會像石頭"""
    import bmesh
    g = np.random.default_rng(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    P = np.array([v.co[:] for v in bm.verts])
    q = g.standard_normal((46, 3))                               # 每一個小平面的中心；離第一近和第二近差不多遠的地方就是摺痕
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    q *= g.uniform(0.9, 1.1, (46, 1))
    d = np.sort(np.linalg.norm(P[:, None] - q[None], axis=2), axis=1)
    near = np.argmin(np.linalg.norm(P[:, None] - q[None], axis=2), axis=1)
    push = g.uniform(-0.17, 0.12, 46)[near] * np.clip((d[:, 1] - d[:, 0]) / 0.16, 0, 1)
    crease = -0.10 * np.exp(-((d[:, 1] - d[:, 0]) / 0.045) ** 2) * g.uniform(0.3, 1.0, 46)[near]
    big = sum(0.09 * np.sin(P @ g.uniform(-3, 3, 3) + g.uniform(0, 6)) for _ in range(4))
    P = P * (0.95 + push + crease + big)[:, None] + g.normal(0, 0.004, P.shape)
    for v, c in zip(bm.verts, P):
        v.co = (c[0] * r, c[1] * r, (c[2] * squash + squash * 0.86) * r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    kit.fix(ob, True, 24)
    return ob


def binbag(w, h, mat, seed=5, tuck=0.16):
    """套在桶子裡的袋子：裡面貼著桶壁往下，皺摺只往中間鼓；翻出來的那一截只往外鼓，不會穿出桶子"""
    r, g = w / 2, random.Random(seed)
    n, fold = 150, [(g.randrange(9, 15), g.uniform(0, TAU), 1.0), (g.randrange(19, 27), g.uniform(0, TAU), 0.55), (g.randrange(37, 50), g.uniform(0, TAU), 0.28)]
    inner = lambda z: r * (0.76 + (0.965 - 0.76) * max(0.0, z) / h)
    outer = lambda z: r * (0.78 + (1.0 - 0.78) * max(0.0, z) / h)

    def crease(a, z):
        """0 到 1，摺子是尖的。越往下越亂"""
        s = sum(k * (1 - abs(math.sin(a * f / 2 + p + (h - z) * 3.0 * math.sin(p)))) ** 2.2 for f, p, k in fold)
        return s / 1.83
    rows = []
    for k in range(9):                                           # 裡面，從底下往上
        z = h - tuck * (1 - k / 8)
        am = 0.004 + 0.02 * (1 - k / 8)
        rows.append([((inner(z) - 0.0035 - am * crease(TAU * i / n, z)), TAU * i / n, z) for i in range(n)])
    rows.append([(r * 0.972, TAU * i / n, h + 0.0022 + 0.0008 * crease(TAU * i / n, h)) for i in range(n)])
    rows.append([(r * 0.994, TAU * i / n, h + 0.0030 + 0.0008 * crease(TAU * i / n, h)) for i in range(n)])
    rows.append([(r + 0.0026, TAU * i / n, h + 0.0012) for i in range(n)])                     # 繞過桶口外面那個角
    rows.append([(r + 0.0034, TAU * i / n, h - 0.006) for i in range(n)])
    hem = [0.056 + 0.012 * math.sin(3 * TAU * i / n + g.random() * 0.2) + 0.008 * math.sin(7 * TAU * i / n + 1.3) for i in range(n)]
    for k in range(2, 8):                                        # 翻到外面
        rows.append([(outer(h - hem[i] * k / 7) + 0.002 + (0.001 + 0.0085 * k / 7) * crease(TAU * i / n, h - hem[i] * k / 7), TAU * i / n, h - hem[i] * k / 7) for i in range(n)])
    return loft("垃圾桶的袋子", [[(q * math.cos(a), q * math.sin(a), z) for q, a, z in row] for row in rows], mat, cap=(False, False), sharp=180)


def bin_(color="#3f4b4e", w=0.36, h=0.58, bag="垃圾袋", full=0.8, seed=5, trash="紙"):
    """有套袋子的垃圾桶，裡面真的有垃圾：紙團、壓扁的紙杯、零食袋"""
    import desk
    g, r = random.Random(seed), w / 2
    m = plastic(color, dirt=0.35, low=0.3)
    out = [lathe("垃圾桶", [(0, 0.004), (r * 0.76, 0), (r * 0.78, 0.004), (r * 0.97, h - 0.01), (r, h - 0.006), (r, h), (r * 0.965, h - 0.001), (r * 0.76, 0.01), (0, 0.01)], (0, 0, 0), m, 64), binbag(w, h, M(bag), seed)]
    z0, R = h * full - 0.075, r * (0.76 + 0.205 * full) - 0.03
    out.append(lathe("垃圾底", [(R, -0.012), (R * 0.6, 0.004), (0, 0.0)], (0, 0, z0), M("紙"), 30))
    mats = [M("衛生紙"), M("衛生紙"), M("紙"), surface("牛皮紙袋", "#a98a5f", "Paper001", 0.2, rough=(0.7, 0.9), bump=0.0006)]
    for i in range(13 if trash else 0):
        k = g.uniform(0.026, 0.044) * min(1.0, w / 0.3)
        a, q = i * 2.4 + g.uniform(-0.3, 0.3), (R - k) * math.sqrt((i + 0.5) / 13)
        o = paperball("垃圾", k, mats[g.randrange(len(mats))], seed * 100 + i, g.uniform(0.65, 0.95))
        out.append(put(o, (q * math.cos(a), q * math.sin(a), z0 + g.uniform(-0.012, 0.02) + 0.02 * (1 - q / R)), g.uniform(0, 360), (g.uniform(-40, 40), g.uniform(-40, 40))))
    if trash and w > 0.3:
        cup = group("丟掉的紙杯", [real(o) if o.modifiers else o for o in desk.papercup(0.0, seed)])
        out.append(put(cup, (0.0, -0.01, z0 + 0.066), g.uniform(0, 360), (62, 0)))
        bagp = group("零食袋", [real(o) if o.modifiers else o for o in desk.snack("#8f4a38", 0.10, 0.13, seed)])
        out.append(put(bagp, (-0.03, 0.03, z0 + 0.052), g.uniform(0, 360), (16, -12)))
    return out


def litter(n=1, r=0.03, seed=1, mat="衛生紙"):
    return [paperball("揉掉的衛生紙", r, M(mat), seed, 0.7)]


# ---------- 盆栽 ----------
CELLS = {"LeafSet023": (2, 3), "LeafSet024": (3, 3), "LeafSet004": (3, 2)}


def leafcard(P, d, up, w, L, cell, grid, curl=0.25, n=4):
    """一片葉子：從 P 沿著 d 長出去，中間凹一點、葉尖往下彎"""
    d, up = Vector(d).normalized(), Vector(up)
    s = d.cross(up).normalized()
    u2 = s.cross(d).normalized()
    V, uv = [], []
    cx, cy = cell
    for j in range(n + 1):
        t = j / n
        c = Vector(P) + d * (L * t * (1 - 0.12 * curl * t)) - u2 * (curl * L * 0.55 * t * t)
        for i in range(3):
            k = i - 1
            V.append(tuple(c + s * (k * w / 2) + u2 * (abs(k) * w * 0.12)))
            uv.append(((cx + 0.04 + 0.92 * i / 2) / grid[0], (cy + 0.04 + 0.92 * t) / grid[1]))
    F = [(j * 3 + i, j * 3 + i + 1, (j + 1) * 3 + i + 1, (j + 1) * 3 + i) for j in range(n) for i in range(2)]
    return V, F, uv


def leaves(name, items, mat):
    V, F, uv = [], [], []
    for v, f, t in items:
        b = len(V)
        V += v
        uv += t
        F += [tuple(b + i for i in q) for q in f]
    return new(name, V, F, mat, True, uv=np.array(uv), sharp=180)


def pothos(jar="瓶", seed=1, n=11, trail=3, size=0.085):
    """黃金葛插在水裡：玻璃罐、保特瓶都有人這樣養"""
    g = random.Random(seed)
    mat = rooms.leafmat("黃金葛", "LeafSet023", (0.38, 0.50, 0.31), 0.25)
    stem = surface("葉梗", "#6d8a45", rough=(0.4, 0.6))
    out, items, stems = [], [], []
    if jar == "瓶":
        h, r = 0.14, 0.036
        out.append(lathe("玻璃罐", [(0, 0.004), (r - 0.003, 0), (r, 0.006), (r, h * 0.72), (r * 0.66, h * 0.86), (r * 0.66, h), (r * 0.6, h), (r * 0.6, h * 0.86), (r - 0.003, h * 0.7), (r - 0.003, 0.007), (0, 0.007)], (0, 0, 0), M("透明塑膠"), 40, sharp=50))
        out.append(lathe("罐裡的水", [(0, 0.008), (r - 0.0045, 0.008), (r - 0.0045, h * 0.6), (0, h * 0.6)], (0, 0, 0), M("水"), 36))
    else:
        h, r = 0.11, 0.06
        out.append(lathe("花盆", [(0, 0), (r * 0.74, 0), (r * 0.76, 0.003), (r, h - 0.016), (r + 0.004, h - 0.015), (r + 0.004, h), (r - 0.004, h), (r * 0.72, 0.01), (0, 0.01)], (0, 0, 0), M(jar), 40, sharp=50))
        out.append(lathe("土", [(r - 0.006, h - 0.016), (r * 0.4, h - 0.01), (0, h - 0.012)], (0, 0, 0), surface("土", "#33281d", rough=(0.9, 1.0), dirt=0.4, grain=4.0), 30))
    for i in range(n):
        a = i * 2.4 + g.uniform(-0.3, 0.3)
        c, s = math.cos(a), math.sin(a)
        if i < trail:                                            # 垂下來的那幾條
            L = g.uniform(0.18, 0.4)
            P = [(0.004 * c, 0.004 * s, h * 0.35), (0.014 * c, 0.014 * s, h), (0.05 * c, 0.05 * s, h + 0.05), (0.1 * c, 0.1 * s, h + 0.02), (0.115 * c + 0.02 * s, 0.115 * s, h - L * 0.45), (0.12 * c + 0.03 * s, 0.12 * s, h - L)]
            stems.append(P)
            for t in range(3, 6):
                q = P[t]
                b = a + g.uniform(-1.2, 1.2)
                items.append(leafcard(q, (math.cos(b), math.sin(b), 0.1), (0, 0, 1), size * g.uniform(0.75, 1.0), size * g.uniform(0.95, 1.25), (g.randrange(2), g.randrange(3)), CELLS["LeafSet023"], g.uniform(0.3, 0.7)))
        else:
            z = h + g.uniform(0.04, 0.16)
            r2 = g.uniform(0.03, 0.09)
            stems.append([(0.004 * c, 0.004 * s, h * 0.3), (0.012 * c, 0.012 * s, h), (r2 * 0.6 * c, r2 * 0.6 * s, (h + z) / 2 + 0.02), (r2 * c, r2 * s, z)])
            items.append(leafcard((r2 * c, r2 * s, z), (c, s, g.uniform(-0.1, 0.5)), (0, 0, 1), size * g.uniform(0.8, 1.15), size * g.uniform(1.0, 1.35), (g.randrange(2), g.randrange(3)), CELLS["LeafSet023"], g.uniform(0.2, 0.55)))
    out.append(strands("葉梗", stems, 0.0017, stem, curve=4))
    out.append(leaves("黃金葛葉", items, mat))
    return out


# ---------- 衣服 ----------
def real(o):
    """把修飾（圓滑、厚度）算進去，變成單純的面"""
    dep = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dep), depsgraph=dep)
    n = bpy.data.objects.new(o.name, me)
    n.matrix_world = o.matrix_world.copy()
    bpy.context.scene.collection.objects.link(n)
    bpy.data.objects.remove(o)
    return n


def drops(name="水珠", clear=0.86):
    """水珠、薄薄的水：看得穿、會反光，不算折射（折射在這麼小的東西上只會變成黑點）。clear 底下看起來剩幾成亮：石頭、水泥濕了會變深"""
    if name in kit.MATS:
        return kit.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    kit.MATS[name] = m
    N = kit.Nodes(t)
    o, a, g, x, f = N.add("ShaderNodeOutputMaterial"), N.add("ShaderNodeBsdfTransparent"), N.add("ShaderNodeBsdfGlossy"), N.add("ShaderNodeMixShader"), N.add("ShaderNodeFresnel", i_IOR=1.45)
    a.inputs[0].default_value, g.inputs["Roughness"].default_value = (clear, clear + 0.01, clear, 1), 0.01
    N.link(N.ramp(N.add("ShaderNodeNewGeometry").outputs["Backfacing"], 0.0, 1.0, 1.45, 1 / 1.45), f.inputs["IOR"])      # 薄薄一層水沒有裡外之分：面剛好朝下的那幾顆會變成全反射，看起來像黑墨水
    N.link(N.math("MULTIPLY", f.outputs[0], 1.5, True), x.inputs[0])
    N.link(a.outputs[0], x.inputs[1])
    N.link(g.outputs[0], x.inputs[2])
    N.link(x.outputs[0], o.inputs[0])
    return m
