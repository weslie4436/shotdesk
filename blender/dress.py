"""更衣室：衣桿和衣服、化妝台、置物櫃、鞋子、包包。位置和大小從 specs/studio.js 來。"""
import math
import random

import numpy as np

import cloth
import hall
import kit
from hall import part
from kit import box, cable, glow, group, kelvin, lathe, loft, put, rod, slab, surface, tube


def mats():
    S = surface
    M = {
        "米牆": S("米牆", "#c9c3b6", "painted_plaster_wall", 1.7, detail=0.4, rough=(0.62, 0.85), bump=0.0014, dirt=0.07, low=0.35),
        "木地板": S("木地板", "#8a6d50", "laminate_floor_02", 1.9, keep=0.45, rough=(0.3, 0.5), bump=0.0005, dirt=0.12, smudge=("SurfaceImperfections016", 1.6, 0.35), scratch=("Scratches002", 0.9, 0.3)),
        "輕鋼架": S("輕鋼架", "#d2cfc6", "OfficeCeiling001", 1.2, keep=0.6, rough=(0.8, 0.95), bump=0.004, dirt=0.08),
        "櫃漆": S("櫃漆", "#aaa698", "Plastic004", 0.4, detail=0.35, rough=(0.34, 0.5), bump=0.00018, dirt=0.13, low=0.55, smudge=("Fingerprints006", 0.6, 0.35), scratch=("Scratches002", 0.8, 0.3), soft=0.0011, spots=0.12),
        "櫃內": S("櫃內", "#2a2a29", rough=(0.7, 0.9)),
        "美耐板": S("美耐板", "#cfcbc0", "Plastic004", 0.4, detail=0.3, rough=(0.28, 0.44), bump=0.0001, dirt=0.1, smudge=("Fingerprints003", 0.5, 0.4), scratch=("SurfaceImperfections005", 0.5, 0.25), spots=0.12),
        "白烤漆": S("白烤漆", "#c3c0b7", rough=(0.35, 0.5), dirt=0.15, low=0.4),
        "黑皮": S("黑皮", "#201f20", "Leather011", 0.35, detail=0.35, rough=(0.34, 0.52), bump=0.0009, smudge=("Fingerprints006", 0.35, 0.25), soft=0.004),
        "鏡面": S("鏡面", "#dfe3e2", rough=(0.01, 0.03), metal=1, smudge=("Fingerprints003", 0.5, 0.12)),
        "西裝布": None,
        "襯衣": None,
        "內裡": S("內裡", "#3a3338", rough=(0.4, 0.55), uv=True),
        "釦子": S("釦子", "#1a1a1b", rough=(0.25, 0.4)),
        "白釦": S("白釦", "#cfccc2", rough=(0.2, 0.35)),
        "木衣架": S("木衣架", "#8b6038", "oak_veneer_01", 0.5, keep=0.3, rough=(0.28, 0.42), coat=0.25),
        "黑衣架": S("黑衣架", "#202022", rough=(0.4, 0.55)),
        "白膠鞋": S("白膠鞋", "#cbc7bc", rough=(0.45, 0.6), dirt=0.3),
        "膠邊的線": S("膠邊的線", "#6f6a62", rough=(0.5, 0.65), dirt=0.2),
        "帆布": S("帆布", "#cfcabd", "cotton_jersey", 0.18, rough=(0.85, 0.95), bump=0.0006, dirt=0.25, spec=0.2),
        "鞋裡": S("鞋裡", "#8d857a", rough=(0.8, 0.95)),
        "黑漆皮": S("黑漆皮", "#141314", rough=(0.16, 0.28), coat=0.5, smudge=("Fingerprints003", 0.18, 0.25)),
        "棕皮": S("棕皮", "#6f4a30", "Leather011", 0.3, detail=0.5, rough=(0.38, 0.56), bump=0.0008, dirt=0.15),
        "絎縫": S("絎縫", "#8a6a6c", "Fabric048", 0.32, detail=0.8, rough=(0.55, 0.75), bump=0.004, sheen=0.2),
        "金": S("金", "#b08d4f", rough=(0.2, 0.32), metal=1),
        "薄塑膠": S("薄塑膠", "#d8d6cf", rough=(0.2, 0.4), soft=0.003),
        "水箱": S("水箱", "#a8b8bb", rough=(0.12, 0.25), glass=0.5, ior=1.3),
    }
    return M


def room(S, M, H):
    """更衣室的地板、牆、天花板、門洞的框"""
    sd, r, gap = S["side"], S["room"], S["gap"]
    x0, x1, y0, y1, h = *sd["x"], *sd["y"], sd["h"]
    g0, g1, gh, hx = *gap["y"], gap["h"], r["x"][0]
    out = [kit.new("更衣室地板", [(x0, y0, 0), (hx - 0.075, y0, 0), (hx - 0.075, y1, 0), (x0, y1, 0)], [(0, 1, 2, 3)], M["木地板"])]
    out.append(kit.new("門洞的地", [(hx - 0.075, g0, 0), (hx, g0, 0), (hx, g1, 0), (hx - 0.075, g1, 0)], [(0, 1, 2, 3)], kit.MATS["棚地板"]))
    out.append(box("門檻壓條", (hx - 0.075, (g0 + g1) / 2, 0.002), (0.04, g1 - g0, 0.004), H["鐵灰"], r=0.0015))
    out.append(kit.new("更衣室天花板", [(x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)], [(3, 2, 1, 0)], M["輕鋼架"]))
    w = M["米牆"]
    def wall(a, b, lo=0.0, hi=h):
        out.append(kit.new("更衣室牆", [(*a, lo), (*b, lo), (*b, hi), (*a, hi)], [(0, 1, 2, 3)], w))
    wall((x0, y0), (x1, y0))
    wall((x0, y1), (x1, y1))
    wall((x0, y0), (x0, y1))
    wall((x1, y0), (x1, g0))
    wall((x1, g1), (x1, y1))
    wall((x1, g0), (x1, g1), gh, h)
    j = H["門框漆"]
    m, t = (x1 + hx) / 2, hx - x1
    for y, s in ((g0, 1), (g1, -1)):                                 # 門洞兩側和上面的框
        out.append(box("門洞的框", (m, y + s * 0.006, (gh - 0.0123) / 2), (t + 0.012, 0.012, gh - 0.0123), j, r=0.002))
        for xx, sx in ((x1, -1), (hx, 1)):
            if sx < 0:
                out.append(box("門洞的框", (xx + sx * 0.006, y - s * 0.024, gh / 2), (0.012, 0.06, gh - 0.0006), j, r=0.002))
    out.append(box("門洞的框", (m, (g0 + g1) / 2, gh - 0.006), (t + 0.012, g1 - g0, 0.012), j, r=0.002))
    out.append(box("門洞的框", (x1 - 0.006, (g0 + g1) / 2, gh + 0.03), (0.012, g1 - g0 + 0.108, 0.06), j, r=0.002))
    k, tt, sk = 0.08, 0.008, M["白烤漆"]
    for a, s in (((x0 + x1) / 2, y0 + tt / 2, k / 2), (x1 - x0, tt, k)), (((x0 + x1) / 2, y1 - tt / 2, k / 2), (x1 - x0, tt, k)), ((x0 + tt / 2, (y0 + y1) / 2, k / 2), (tt, y1 - y0, k)), ((x1 - tt / 2, (y0 + g0 - 0.05) / 2, k / 2), (tt, g0 - 0.05 - y0, k)), ((x1 - tt / 2, (g1 + 0.05 + y1) / 2, k / 2), (tt, y1 - g1 - 0.05, k)):
        out.append(box("更衣室踢腳板", a, s, sk, r=0.002))
    out += wall_socket(x0 + 0.005, 0.68, 0.34, H)
    out.append(box("線槽", (x0 + 0.01, 0.62, 0.34 + (h - 0.34) / 2 + 0.06), (0.018, 0.024, h - 0.5), H["白塑膠"], r=0.003))
    out += hall.switch((x1 - 0.006, 0.1 - 0.13, 1.2), H["白塑膠"])
    for i, x in enumerate((-4.35, -3.75)):                           # 牆上的無痕掛鉤和膠帶痕
        out.append(slab("掛鉤", (x, y1 - 0.004, 1.86 - 0.02 * i), (0.03, 0.006, 0.05), H["白塑膠"], 0.008, 0.002, face="y"))
        out.append(tube("掛鉤", [(x, y1 - 0.006, 1.85 - 0.02 * i), (x, y1 - 0.022, 1.836 - 0.02 * i), (x, y1 - 0.026, 1.85 - 0.02 * i)], 0.003, H["白塑膠"]))
    return out


def wall_socket(x, y, z, H):
    """朝 +x 的插座，插著充電頭"""
    out = [box("插座", (x, y, z), (0.008, 0.07, 0.12), H["黃白塑膠"], r=0.002)]
    for dz in (0.027, -0.027):
        for dy in (-0.0065, 0.0065):
            out.append(box("插孔", (x + 0.0042, y + dy, z + dz + 0.004), (0.001, 0.0022, 0.008), H["黑塑膠"], r=0))
    out.append(slab("充電頭", (x + 0.02, y, z + 0.027), (0.032, 0.036, 0.04), H["白塑膠"], 0.006, 0.003, face="x"))
    return out


# ---------- 化妝台 ----------
@part("化妝台")
def vanity(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    out = [box("化妝台", (x, y, z), (w, d, h), M["美耐板"], r=0.002), box("化妝台封邊", (x + w / 2 - 0.0008, y, z), (0.003, d - 0.004, h - 0.003), M["白烤漆"], r=0.0008)]
    x0 = S["side"]["x"][0]
    for s in (-1, 1):                                           # 靠牆那邊是 L 形鐵架
        yy = y + s * (d / 2 - 0.12)
        out.append(box("化妝台支架", (x0 + 0.14, yy, z - h / 2 - 0.005), (0.28, 0.03, 0.005), M["白烤漆"], r=0.001))
        out.append(box("化妝台支架", (x0 + 0.004, yy, z - h / 2 - 0.11), (0.005, 0.03, 0.22), M["白烤漆"], r=0.001))
    g = random.Random(3)                                        # 髮夾、髮圈、棉花棒
    top = z + h / 2
    for i in range(3):
        a = g.uniform(0, 6.28)
        cx, cy = x + 0.07 + g.uniform(-0.03, 0.05), y + 0.33 + g.uniform(-0.04, 0.05)
        out.append(tube("髮夾", [(cx + 0.024 * math.cos(a), cy + 0.024 * math.sin(a), top + 0.0012), (cx - 0.024 * math.cos(a), cy - 0.024 * math.sin(a), top + 0.0012), (cx - 0.024 * math.cos(a) + 0.003, cy - 0.024 * math.sin(a) + 0.003, top + 0.0012), (cx + 0.02 * math.cos(a) + 0.003, cy + 0.02 * math.sin(a) + 0.003, top + 0.0012)], 0.0007, M["黑衣架"]))
    q = np.linspace(0, 2 * math.pi, 14, endpoint=False)
    out.append(tube("髮圈", [(x + 0.13 + 0.024 * math.cos(a) * (1 + 0.1 * math.sin(3 * a)), y - 0.02 + 0.21 + 0.021 * math.sin(a), top + 0.004) for a in q], 0.0035, surface("髮圈", "#4b2f38", rough=(0.8, 0.95)), cyclic=True))
    return out


@part("化妝台腳")
def vanity_leg(p, S, M):
    (x, y, _), (w, d, h) = p["at"], p["size"]
    return [box("化妝台腳", p["at"], (w, d, h), M["白烤漆"], r=0.003), rod("化妝台腳墊", (x, y, 0), (x, y, 0.01), 0.018, M["黑衣架"])]


@part("鏡子")
def mirror(p, S, M):
    (x, y, z), (d, w, h) = p["at"], p["size"]
    return [slab("鏡子背板", (x - 0.004, y, z), (d - 0.01, w, h), M["白烤漆"], 0.012, 0.002, face="x"), slab("鏡子", (x + d / 2 - 0.004, y, z), (0.005, w - 0.012, h - 0.012), M["鏡面"], 0.008, 0.0016, face="x")]


@part("鏡子旁的燈泡")
def bulb(p, S, M):
    (_, y, z), (_, w, _) = p["at"], p["size"]
    L = next(q for q in S["lights"] if q["name"] == "鏡子旁的燈泡")
    x0 = S["side"]["x"][0]
    base = lathe("燈泡座", [(0, 0), (0.026, 0), (0.026, 0.006), (0.021, 0.012), (0.0185, 0.022), (0, 0.022)], (x0, y, z), M["白烤漆"], 28, tilt=(0, 90))
    r = w / 2
    prof = [(0.0125, 0.0), (0.0135, 0.006)] + [(r * math.sin(q), 0.03 - r * math.cos(q) + 0.0045) for q in np.linspace(math.radians(28), math.pi, 18)]
    prof[-1] = (0, prof[-1][1])
    g = lathe("燈泡", prof, (x0 + 0.02, y, z), glow("燈泡", kelvin(L["kelvin"]), 1.0), 28, tilt=(0, 90), sharp=180)
    g["glow"] = "燈泡"
    return [base, g]


# ---------- 圓凳 ----------
@part("圓凳")
def stool(p, S, M):
    (x, y, z), (w, _, h) = p["at"], p["size"]
    r = w / 2
    prof = [(0, -h / 2 + 0.004), (r - 0.012, -h / 2), (r - 0.004, -h / 2 + 0.006), (r - 0.001, -h / 2 + 0.016), (r + 0.002, 0.0), (r, h / 2 - 0.018), (r - 0.007, h / 2 - 0.006), (r * 0.86, h / 2 + 0.002), (r * 0.6, h / 2 + 0.003), (r * 0.3, h / 2 - 0.002), (0, h / 2 - 0.003)]
    out = [lathe("圓凳", prof, (x, y, z), M["黑皮"], 72, sharp=180)]
    out.append(lathe("圓凳滾邊", [(r - 0.001, h / 2 - 0.02), (r + 0.0035, h / 2 - 0.0175), (r + 0.002, h / 2 - 0.013), (r - 0.004, h / 2 - 0.0125)], (x, y, z), M["黑皮"], 72, sharp=180))
    out.append(rod("圓凳底座", (x, y, z - h / 2 - 0.022), (x, y, z - h / 2), 0.075, M["黑衣架"], 40))
    out.append(rod("圓凳拉桿", (x + 0.03, y - 0.02, z - h / 2 - 0.014), (x + 0.15, y - 0.08, z - h / 2 - 0.022), 0.004, hall_m("鍍鉻")))
    out.append(rod("圓凳拉桿", (x + 0.14, y - 0.075, z - h / 2 - 0.021), (x + 0.17, y - 0.09, z - h / 2 - 0.023), 0.007, M["黑衣架"]))
    return out


def hall_m(n):
    return kit.MATS[n]


@part("圓凳的柱子")
def stool_pole(p, S, M):
    (x, y, z), (w, _, h) = p["at"], p["size"]
    k = hall_m("鍍鉻")
    return [rod("圓凳的柱子", (x, y, z - h / 2), (x, y, z + 0.02), w / 2, k, 32), rod("圓凳的柱子", (x, y, z), (x, y, z + h / 2 + 0.01), w / 2 - 0.009, k, 32), rod("圓凳的柱子", (x, y, z + 0.014), (x, y, z + 0.026), w / 2 + 0.003, M["黑衣架"], 32)]


@part("圓凳的底盤")
def stool_base(p, S, M):
    (x, y, _), (w, _, _) = p["at"], p["size"]
    r = w / 2
    return [lathe("圓凳的底盤", [(0, 0.004), (r - 0.004, 0.003), (r, 0.006), (r - 0.001, 0.011), (r * 0.82, 0.018), (r * 0.42, 0.026), (0.045, 0.036), (0.032, 0.05), (0, 0.05)], (x, y, 0), hall_m("鍍鉻"), 72, sharp=50), lathe("圓凳的底盤", [(0, 0), (r - 0.002, 0), (r - 0.002, 0.005), (0, 0.005)], (x, y, 0), M["黑衣架"], 60)]


# ---------- 化妝台上的東西 ----------
@part("化妝包")
def pouch(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    lo = z - h / 2
    rows = []
    for t, kx, ky in ((0.0, 0.9, 0.93), (0.06, 1.0, 0.99), (0.3, 1.08, 1.02), (0.6, 0.98, 1.0), (0.82, 0.62, 0.96), (0.95, 0.24, 0.92), (1.0, 0.12, 0.9)):
        rows.append([(math.copysign(abs(math.cos(q)) ** 0.6, math.cos(q)) * w / 2 * kx, math.copysign(abs(math.sin(q)) ** 0.5, math.sin(q)) * d / 2 * ky, t * h * (0.93 + 0.07 * abs(math.sin(q)))) for q in np.linspace(0, 2 * math.pi, 40, endpoint=False)])
    out = [loft("化妝包", rows, M["絎縫"], sharp=180)]
    out.append(tube("化妝包拉鍊", [(0, -d * 0.43, h * 0.99), (0, -d * 0.2, h * 0.965), (0, d * 0.2, h * 0.965), (0, d * 0.43, h * 0.99)], 0.0032, M["金"]))
    out.append(slab("化妝包拉鍊頭", (0.006, -d * 0.36, h * 0.985), (0.009, 0.026, 0.0022), M["金"], 0.004, 0.0006, turn=24))
    return [put(group("化妝包", out), (x, y, lo), p.get("turn", 0))]


@part("刷具筒")
def brushes(p, S, M):
    (x, y, z), (w, _, h) = p["at"], p["size"]
    lo, r = z - h / 2, w / 2
    out = [lathe("刷具筒", [(0, 0.004), (r * 0.95, 0), (r, 0.004), (r, h * 0.82), (r - 0.0025, h * 0.82), (r - 0.0025, 0.006), (0, 0.006)], (x, y, lo), M["黑衣架"], 40)]
    g = random.Random(12)
    hair = surface("刷毛", "#4a3426", rough=(0.85, 0.95))
    hair2 = surface("淺刷毛", "#b7a48c", rough=(0.85, 0.95))
    for i in range(7):
        a, t = i * 0.9 + g.uniform(-0.2, 0.2), g.uniform(0.18, 0.3)
        base = np.array((x + 0.02 * math.cos(a), y + 0.02 * math.sin(a), lo + 0.01))
        d = np.array((math.cos(a) * t, math.sin(a) * t, 1.0))
        d /= np.linalg.norm(d)
        L = g.uniform(0.13, 0.165)
        P = lambda s: tuple(base + d * s)
        out.append(rod("刷子", P(0), P(L), 0.0032, M["木衣架"] if i % 2 else M["黑衣架"], 14))
        out.append(rod("刷子", P(L), P(L + 0.02), 0.0042, M["金"] if i % 3 else hall_m("鍍鉻"), 16, 0.005))
        R = g.choice((0.006, 0.009, 0.013))
        b = lathe("刷毛", [(0.0046, 0), (R, R * 1.1), (R * 1.02, R * 1.9), (R * 0.7, R * 2.7), (0, R * 3.0)], (0, 0, 0), hair if i % 3 else hair2, 18)
        b.matrix_world = kit.Matrix.Translation(P(L + 0.019)) @ kit.Vector(d).to_track_quat("Z", "Y").to_matrix().to_4x4()
        out.append(b)
    return [group("刷具筒", out)]


@part("粉盒")
def compact(p, S, M):
    (x, y, z), (w, _, h) = p["at"], p["size"]
    r, lo = w / 2, z - h / 2
    return [lathe("粉盒", [(0, 0), (r - 0.002, 0), (r, 0.002), (r, h * 0.48), (r - 0.0008, h * 0.5), (r, h * 0.53), (r - 0.0005, h - 0.0025), (r - 0.004, h), (0, h + 0.0004)], (x, y, lo), M["黑漆皮"], 48, sharp=50), box("粉盒扣", (x + r, y, z), (0.003, 0.012, 0.005), M["金"], r=0.0006)]


@part("口紅")
def lipstick(p, S, M):
    (x, y, z), (w, d, _) = p["at"], p["size"]
    r = w / 2 * 0.92
    out = [rod("口紅", (0, -d / 2, 0), (0, d * 0.02, 0), r, M["黑漆皮"], 28), rod("口紅", (0, d * 0.02, 0), (0, d * 0.06, 0), r * 1.03, M["金"], 28), rod("口紅", (0, d * 0.06, 0), (0, d / 2, 0), r, M["黑漆皮"], 28)]
    return [put(group("口紅", out), (x, y, z - w / 2 + r + 0.0002), p.get("turn", 0))]


@part("充電中的手機")
def charging(p, S, M):
    (x, y, z), (_, d, h), t = p["at"], p["size"], p.get("turn", 0)
    a = math.radians(t)
    q = (x - math.sin(a) * (d / 2), y + math.cos(a) * (d / 2))
    f = (-math.sin(a), math.cos(a))
    x0 = S["side"]["x"][0]
    c = hall_m("白塑膠")
    top = z - h / 2 + 0.0024
    out = [hall.phone("充電中的手機", p["at"], p["size"], kit.MATS, t)]
    out.append(rod("充電線頭", (q[0], q[1], z), (q[0] + f[0] * 0.024, q[1] + f[1] * 0.024, z), 0.0034, c, 16))
    out.append(cable("充電線", [(q[0] + f[0] * 0.022, q[1] + f[1] * 0.022, z), (q[0] + f[0] * 0.07 + 0.01, q[1] + f[1] * 0.07, top), (x + 0.03, y + 0.27, top), (x - 0.06, y + 0.42, top), (x - 0.02, y + 0.6, top), (x - 0.12, y + 0.78, top), (x - 0.2, y + 0.835, top + 0.004), (x - 0.235, y + 0.86, top - 0.12), (x0 + 0.05, 0.69, 0.4), (x0 + 0.04, 0.68, 0.367)], 0.0017, c, wob=0.012, n=3, seed=71))
    return out


@part("保溫瓶")
def thermos(p, S, M):
    (x, y, z), (w, _, h) = p["at"], p["size"]
    r, lo = w / 2, z - h / 2
    body = surface("保溫瓶漆", "#5f7a78", rough=(0.3, 0.45), scratch=("Scratches002", 0.3, 0.3), smudge=("Fingerprints006", 0.2, 0.3))
    return [lathe("保溫瓶", [(0, 0), (r - 0.003, 0), (r, 0.004), (r, h * 0.72), (r * 0.9, h * 0.78), (0, h * 0.78)], (x, y, lo), body, 44), lathe("保溫瓶蓋", [(0, 0), (r * 0.86, 0), (r * 0.86, 0.004), (r * 0.82, h * 0.2), (r * 0.76, h * 0.22), (0, h * 0.22)], (x, y, lo + h * 0.78), hall_m("鍍鉻"), 44)]


@part("稿子")
def script(p, S, M):
    (x, y, z), (w, d, h) = p["at"], p["size"]
    out = hall.sheets("稿子", (x, y, z - h / 2), (w, d - 0.003), 6, hall.paper_mat(kit.MATS), p.get("turn", 0), 17, curl=0.009, loose=3.0)
    a = math.radians(p.get("turn", 0))
    c = [tube("迴紋針", [(0.004, 0, 0), (0.004, 0.024, 0), (-0.002, 0.024, 0), (-0.002, 0.004, 0), (0.002, 0.004, 0), (0.002, 0.018, 0)], 0.0005, hall_m("鍍鉻"))]
    put(c[0], (x + math.cos(a) * -0.07 - math.sin(a) * 0.13, y + math.sin(a) * -0.07 + math.cos(a) * 0.13, z - h / 2 + 0.0058), p.get("turn", 0) + 6)
    return out + c


@part("便當袋")
def lunch(p, S, M):
    """透明塑膠袋裝著紙便當盒"""
    (x, y, z), (w, d, h) = p["at"], p["size"]
    lo = z - h / 2
    card = surface("便當紙盒", "#b99a72", "Paper001", 0.3, detail=0.5, rough=(0.6, 0.8), dirt=0.1)
    out = [slab("便當盒", (x, y, lo + 0.035), (w * 0.72, d * 0.78, 0.055), card, 0.008, 0.002), slab("便當盒", (x, y, lo + 0.066), (w * 0.75, d * 0.81, 0.008), card, 0.01, 0.003), box("橡皮筋", (x, y, lo + 0.037), (w * 0.77, 0.003, 0.072), hall_m("紅"), r=0.001)]
    g = random.Random(5)
    rows = []
    n = 48
    for k, (t, s) in enumerate(((0.0, 0.9), (0.02, 1.0), (0.3, 1.02), (0.5, 0.95), (0.72, 0.66), (0.9, 0.42), (1.05, 0.34))):
        ph = g.uniform(0, 6)
        rows.append([(x + math.copysign(abs(math.cos(q)) ** 0.5, math.cos(q)) * w / 2 * s * (1 + 0.04 * k * 0.3 * math.sin(5 * q + ph)), y + math.copysign(abs(math.sin(q)) ** 0.5, math.sin(q)) * d / 2 * s * (1 + 0.05 * k * 0.3 * math.sin(7 * q + ph)), lo + t * h * 0.9) for q in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    film = surface("塑膠袋", "#e6e6e2", rough=(0.1, 0.22), alpha=lambda N, v: N.ramp(N.noise(v, 30, 3), 0.3, 0.7, 0.25, 0.6), soft=0.006)
    out.append(loft("便當袋", rows, film, cap=(False, False), sharp=180))
    return out


@part("便當袋的提把")
def lunch_grip(p, S, M):
    (x, y, z), (_, d, h) = p["at"], p["size"]
    film = kit.MATS.get("塑膠袋") or M["薄塑膠"]
    return [tube("便當袋的提把", [(x + s * 0.02, y - d / 2, z - h / 2 - 0.05), (x + s * 0.02, y - d * 0.35, z + h * 0.3), (x + s * 0.024, y, z + h * 0.42), (x + s * 0.02, y + d * 0.35, z + h * 0.3), (x + s * 0.02, y + d / 2, z - h / 2 - 0.05)], 0.006, film) for s in (-1, 1)]


# ---------- 衣桿和衣服 ----------
@part("衣桿")
def rail(p, S, M):
    (x, y, z), (w, d, _) = p["at"], p["size"]
    k = hall_m("黑烤漆")
    r = d / 2 * 0.82
    return [rod("衣桿", (x - w / 2 - 0.03, y, z), (x + w / 2 + 0.03, y, z), r, hall_m("鍍鉻"), 28)] + [rod("衣桿頭", (x + s * (w / 2 + 0.028), y, z), (x + s * (w / 2 + 0.05), y, z), r + 0.003, k, 28) for s in (-1, 1)]


@part("衣桿的腳")
def rail_leg(p, S, M):
    (x, y, _), (w, _, h) = p["at"], p["size"]
    k = hall_m("黑烤漆")
    return [rod("衣桿的腳", (x, y, 0.05), (x, y, h * 0.52), w / 2 * 0.95, k, 24), rod("衣桿的腳", (x, y, h * 0.5), (x, y, h + 0.012), w / 2 * 0.78, hall_m("鍍鉻"), 24), rod("衣桿的腳", (x, y, h * 0.5), (x, y, h * 0.545), w / 2 * 1.25, k, 24), slab("衣桿旋鈕", (x + (0.022 if x > -4 else -0.022), y, h * 0.52), (0.018, 0.022, 0.022), k, 0.01, 0.003, face="x")]


@part("衣桿的底")
def rail_foot(p, S, M):
    (x, y, _), (_, d, _) = p["at"], p["size"]
    k = hall_m("黑烤漆")
    out = [rod("衣桿的底", (x, y - d / 2 + 0.02, 0.05), (x, y + d / 2 - 0.02, 0.05), 0.014, k, 24)]
    for s in (-1, 1):
        yy = y + s * (d / 2 - 0.035)
        out.append(rod("衣桿輪子", (x, yy, 0.05), (x, yy, 0.03), 0.006, hall_m("鐵灰"), 14))
        out.append(rod("衣桿輪子", (x - 0.009, yy + 0.012, 0.0205), (x + 0.009, yy + 0.012, 0.0205), 0.0205, k, 24, r_edge=0.003))
    return out


def fabric(name, color, tex="poly_wool_herringbone", size=0.22, bump=0.0005, sheen=0.1, detail=0.8, rough=(0.78, 0.92)):
    return surface("布 " + name, color, tex, size, detail=detail, rough=rough, bump=bump, uv=True, sheen=sheen, spec=0.25)


def coats(p, S, M):
    """同一種衣服照出現的順序給不同的樣子"""
    k = p["name"]
    return [q for q in S["parts"] if q["name"] == k].index(p)


def place(p, obs, dz=0.0):
    """衣服的原點在領口高度，掛到衣桿上"""
    (x, y, z), (_, _, h) = p["at"], p["size"]
    g = group(p["name"], obs)
    return [put(g, (x, y, z + h / 2 + dz), p.get("turn", 0))]


def top_of(p):
    """衣架勾子要多長：衣桿中心比領口高多少"""
    rail_z = next(q for q in cloth.SPEC["parts"] if q["name"] == "衣桿")["at"][2]
    return rail_z - (p["at"][2] + p["size"][2] / 2)


def blazer(p, S, M, key, color, seed, hang_mat, buttons=2, lining=None, **kw):
    f = fabric(key, color)
    W = p["size"][1] / 0.42
    J = cloth.Top("blazer" + key, L=p["size"][2], sw=0.182 * W, cw=0.17 * W, ww=0.153 * W, hw=0.177 * W, seed=seed, half=0.042, puff=0.8, **kw)
    d = J.p["vd"]
    o = [J.mesh("外套", f, inner=M["內裡"]), *J.lapel("外套", f), J.strip("外套", "f", -0.004, 0.02, d, J.p["L"] - 0.004, f, 0.0018)]
    for i in range(buttons):
        o.append(J.button("外套", "f", 0.009, d + 0.022 + i * 0.095, 0.0105, M["釦子"]))
    for s in (-1, 1):
        o.append(J.strip("外套", "f", s * 0.055, s * 0.14, J.p["L"] * 0.63, J.p["L"] * 0.63 + 0.045, f, 0.003, n=4, m=6))
    o += J.cuffs("外套", f, 0.02, 0.0004, M["釦子"])
    o += cloth.hanger("衣架", hang_mat, hall_m("鍍鉻"), top=top_of(p))
    return place(p, o)


@part("上鏡外套")
def show_jackets(p, S, M):
    i = coats(p, S, M)
    key, color, seed = (("酒紅", "#5a2a30", 3), ("淺灰米", "#a0978a", 8), ("墨黑", "#25262b", 14))[i % 3]
    return blazer(p, S, M, key, p.get("color", color), seed, M["黑衣架"] if i else M["木衣架"], buttons=1 + i % 2)


@part("今天要穿的外套（穿上之前才掛著）")
def today(p, S, M):
    """跟「空衣架（身上這套的）」是同一支衣架，所以這裡只做衣服"""
    f = fabric("今天", p.get("color", "#2f3a50"))
    J = cloth.Top("today", L=p["size"][2], sw=0.182, cw=0.17, ww=0.153, hw=0.177, seed=5, half=0.042, puff=0.8)
    d = J.p["vd"]
    o = [J.mesh("今天的外套", f, inner=M["內裡"]), *J.lapel("今天的外套", f), J.strip("今天的外套", "f", -0.004, 0.02, d, J.p["L"] - 0.004, f, 0.0018)]
    o += [J.button("今天的外套", "f", 0.009, d + 0.022 + i * 0.095, 0.0105, M["釦子"]) for i in range(2)]
    o += [J.strip("今天的外套", "f", s * 0.055, s * 0.14, J.p["L"] * 0.63, J.p["L"] * 0.63 + 0.045, f, 0.003, n=4, m=6) for s in (-1, 1)]
    o += J.cuffs("今天的外套", f, 0.02, 0.0004, M["釦子"])
    return place(p, o)


@part("空衣架（身上這套的）")
def bare(p, S, M):
    (x, y, z), t = p["at"], p.get("turn", 0)
    jacket = next((q for q in S["parts"] if q.get("extra")), None)
    top = jacket["at"][2] + jacket["size"][2] / 2 if jacket else z + 0.05
    rail_z = next(q for q in S["parts"] if q["name"] == "衣桿")["at"][2]
    return [put(group("空衣架", cloth.hanger("空衣架", M["木衣架"], hall_m("鍍鉻"), top=rail_z - top)), (x, y, top), t + 5)]


@part("襯衫")
def shirts(p, S, M):
    i = coats(p, S, M)
    key, color, seed = (("白", "#cfccc6", 21), ("淺藍", "#9fb0bf", 27))[i % 2]
    f = fabric("襯衫" + key, p.get("color", color), "cotton_jersey", 0.12, 0.0002, 0.05, 0.5, (0.7, 0.85))
    J = cloth.Top("shirt" + key, L=p["size"][2], sw=0.176, nw=0.06, cw=0.166, ww=0.156, hw=0.168, sl=0.55, cuff=0.03, arm=0.046, vd=0.0, pad=False, seed=seed, half=0.036, mass=0.13, bend=0.12, tension=10, loose=0.05, puff=0.35)
    o = [J.mesh("襯衫", f, 0.0012)]
    o.append(J.strip("襯衫", "f", -0.013, 0.013, 0.03, J.p["L"] - 0.004, f, 0.0008, 0.0012))
    o += [J.button("襯衫", "f", 0, 0.05 + k * 0.085, 0.0052, M["白釦"], 0.0025) for k in range(7)]
    def front(s):                                               # 領尖比後面長
        for k in np.linspace(0, 0.92, 7):
            yield J.at("f", s * (0.003 + 0.057 * k), 0.002)[0], (-0.12 * (1 - k), s * (0.42 + 0.58 * k), -1 + 0.68 * k), 0.07 - 0.028 * k ** 0.6, 0.006 + 0.022 * k ** 0.7
    o.append(J.collar("襯衫", f, front, 0.042, 0.029, 0.0016))
    o += J.cuffs("襯衫", f, 0.055, 0.0016, M["白釦"])
    o += cloth.hanger("衣架", M["黑衣架"], hall_m("鍍鉻"), top=top_of(p))
    return place(p, o)


@part("上鏡的褲子")
def trousers(p, S, M):
    L, w = p["size"][2] - 0.03, p["size"][1] / 2
    f = fabric("褲子", p.get("color", "#2b2c30"))
    V, F, uv = cloth.hang("pants", lambda v: (w * 1.08 + 0.02 * min(1, v / 0.2)) * (1 - 0.16 * max(0, v - 0.3) / 0.65), L, legs=2, seed=31, frames=50, half=0.03, mass=0.25, bend=0.9, loose=0.03, puff=0.15)
    o = [cloth.cloth("褲子", V, F, uv, f)]
    o.append(cloth.waist("褲頭", V, f, 0.034))
    o += cloth.hanger("褲架", M["黑衣架"], hall_m("鍍鉻"), top=top_of(p), clips=w * 0.82)
    return place(p, o)


@part("上鏡的裙子")
def skirt(p, S, M):
    L, w = p["size"][2] - 0.02, p["size"][1] / 2
    f = fabric("裙子", p.get("color", "#4a4448"))
    V, F, uv = cloth.hang("skirt", lambda v: w * (0.92 + 0.2 * min(1, v / 0.2) - 0.06 * max(0, v - 0.25)), L, legs=1, seed=37, frames=50, half=0.03, mass=0.22, bend=0.6, loose=0.04, puff=0.2)
    o = [cloth.cloth("裙子", V, F, uv, f)]
    o.append(cloth.waist("裙頭", V, f, 0.03))
    o += cloth.hanger("裙架", M["黑衣架"], hall_m("鍍鉻"), top=top_of(p), clips=w * 0.78)
    return place(p, o)


@part("她自己的大衣")
def coat(p, S, M):
    W = p["size"][1] / 0.46
    f = fabric("大衣", p.get("color", "#a08a6c"), "Fabric030", 0.3, 0.0012, 0.16, 0.8, (0.85, 0.95))
    J = cloth.Top("coat", L=p["size"][2], sw=0.198 * W, nw=0.072, cw=0.192 * W, ww=0.185 * W, wz=0.45, hw=0.215 * W, sl=0.6, cuff=0.046, arm=0.06, vd=0.24, ua=0.26, seed=41, half=0.09, mass=0.4, bend=2.0, tension=20, loose=0.03, puff=1.1, damp=6, frames=80)
    d = J.p["vd"]
    o = [J.mesh("大衣", f, 0.0035, inner=M["內裡"]), *J.lapel("大衣", f, 0.095, 0.38), J.strip("大衣", "f", -0.006, 0.05, d, J.p["L"] - 0.005, f, 0.003, 0.003)]
    o += [J.button("大衣", "f", 0.028, d + 0.03 + i * 0.13, 0.0135, M["釦子"], 0.0075) for i in range(3)]
    o += [J.strip("大衣", "f", s * 0.075, s * 0.165, 0.56, 0.615, f, 0.0045, 0.0035, n=5, m=6) for s in (-1, 1)]
    o += J.cuffs("大衣", f, 0.03, 0.0012)
    o += cloth.hanger("衣架", M["木衣架"], hall_m("鍍鉻"), top=top_of(p), w=0.18)
    return place(p, o)


# ---------- 鞋子和包包 ----------
def shoe(name, L, W, up, sole, lining, heel=0.0, plat=0.012, top=0.045, opening=0.62, toe=0.5, collar=0.0, stripe=None):
    """鞋子：t 從腳跟 0 到鞋尖 1。heel 跟高，plat 底多厚，opening 開口到哪裡，toe 鞋頭多圓（1 圓、0 尖）"""
    N, K = 56, 30
    t = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0, 1, N))                # 兩頭密一點，鞋頭和腳跟才圓
    def bend(t):
        return 0.012 * np.sin(np.pi * np.clip((t - 0.1) / 0.9, 0, 1))   # 往內側彎一點
    def wide(t):
        mid = np.interp(t, np.linspace(0, 1, 41), np.convolve(np.pad(np.interp(np.linspace(0, 1, 41), [0, 0.25, 0.45, 0.7, 1], [0.68, 0.69, 0.74, 1.0, 1.0]), 4, "edge"), np.ones(9) / 9, "valid"))
        back = np.sqrt(np.clip(1 - np.clip((0.16 - t) / 0.16, 0, 1) ** 2, 0, 1))
        s = np.clip((t - 0.66) / 0.34, 0, 1)
        return W / 2 * mid * back * np.clip(1 - s ** (1.45 + 0.95 * toe), 0, 1) ** (0.85 - 0.3 * toe)
    def rise(t):                                                        # 鞋底離地多高：高跟的弧度，鞋尖微微翹
        return heel * np.where(t < 0.62, np.cos(np.clip((t - 0.12) / 0.5, 0, 1) * np.pi) * 0.5 + 0.5, 0) + 0.005 * np.clip((t - 0.82) / 0.18, 0, 1) ** 2
    mid, wid, base = bend(t), np.maximum(wide(t), 0.0004), rise(t)
    high = top * np.interp(t, [0, 0.08, 0.3, opening, opening + 0.12, 0.85, 0.95, 1], [1.12 + collar, 1.1 + collar, 0.78 + collar * 0.8, 0.62 + collar * 0.7, 0.86 if collar else 0.68, 0.6, 0.47, 0.22])
    rows = []
    for i in range(N):
        ring = []
        for j in range(K):
            q = math.pi * j / (K - 1)                                   # 0 右邊底、pi 左邊底，中間是鞋面
            c, s = math.cos(q), math.sin(q)
            ex = 0.55 if t[i] < opening else 0.8
            ring.append((mid[i] + wid[i] * math.copysign(abs(c) ** ex, c), t[i] * L - L / 2, base[i] + plat + high[i] * abs(s) ** (0.5 if t[i] < opening else 0.75)))
        rows.append(ring)
    V = [q for r in rows for q in r]
    F = []
    for i in range(N - 1):
        for j in range(K - 1):
            c = abs((j + 0.5) / (K - 1) - 0.5)
            a = 0.5 * (t[i] + t[i + 1])
            hole = 0.31 * math.sin(math.pi * min(1, max(0, (a - 0.02) / (opening - 0.02)))) ** 0.45 if 0.02 < a < opening else 0
            if c < hole:
                continue
            F.append((i * K + j, i * K + j + 1, (i + 1) * K + j + 1, (i + 1) * K + j))
    o = kit.new(name, V, F, up, True, sharp=180)
    o.data.materials.append(lining)
    sub = o.modifiers.new("s", "SUBSURF")
    sub.levels = sub.render_levels = 1
    so = o.modifiers.new("t", "SOLIDIFY")
    so.thickness, so.offset, so.material_offset = 0.0024, -1, 1
    out = [o]
    # 鞋底：輪廓走一圈，往外長一點點，上下的邊磨圓
    tt = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0, 1, 400))
    line = np.concatenate([np.stack([bend(tt) + wide(tt), tt * L - L / 2], 1), np.stack([bend(tt) - wide(tt), tt * L - L / 2], 1)[::-1][1:-1]])
    far = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([line, line[:1]]), axis=0), axis=1))))
    n = 144
    at = np.linspace(0, far[-1], n, endpoint=False)
    line = np.stack([np.interp(at, far, np.append(line[:, k], line[0, k])) for k in (0, 1)], 1)
    for _ in range(2):
        line = line * 0.5 + (np.roll(line, 1, 0) + np.roll(line, -1, 0)) * 0.25
    way = np.roll(line, -1, 0) - np.roll(line, 1, 0)
    way = np.stack([way[:, 1], -way[:, 0]], 1) / np.linalg.norm(way, axis=1, keepdims=True)
    lo = rise(np.clip((line[:, 1] + L / 2) / L, 0, 1))
    grow, lip = (0.0012, 0.0) if heel else (0.0042, 0.007)
    tall = plat + lip
    prof = [(-0.0016, 0.0003), (0.0, 0.0018), (0.0004, tall * 0.55), (0.0004, tall * 0.62), (0.0002, tall - 0.0022), (-0.0018, tall)] if plat > 0.008 else [(-0.0006, 0.0003), (0.0, 0.0012), (0.0, tall - 0.001), (-0.0006, tall)]
    rings = [[(*(line[j] + way[j] * (grow + g)), lo[j] + z) for j in range(n)] for g, z in prof]
    b = loft(name + "的底", rings, sole, cap=(True, True), sharp=50)
    if stripe and plat > 0.008:                                         # 膠邊上那條線
        b.data.materials.append(stripe)
        for f in b.data.polygons:
            if 2 * n <= f.index < 3 * n:
                f.material_index = 1
    out.append(b)
    ins = [[(mid[i] + k * wid[i] * 0.93, t[i] * L - L / 2, base[i] + plat + (0.0035 if heel else 0.0075)) for k in (-1, 1)] for i in range(2, N - 2)]
    V = [q for r in ins for q in r]
    out.append(kit.new(name + "的鞋墊", V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(ins) - 1)], lining, True, sharp=180))
    if heel:
        rings = []
        for h, k, y in ((1.0, 1.0, 0.0), (0.72, 0.62, -0.002), (0.4, 0.42, 0.001), (0.0, 0.36, 0.004)):
            rings.append([(0.019 * k * math.cos(q) * 1.15, -L / 2 + 0.03 + y + 0.024 * k * math.sin(q), max(0.0002, h * (heel + 0.002))) for q in np.linspace(0, 2 * math.pi, 28, endpoint=False)])
        out.append(loft(name + "的跟", rings, up, sharp=60))
    return out


@part("上鏡高跟鞋")
def heels(p, S, M):
    (x, y, _), (w, d, _), t = p["at"], p["size"], p.get("turn", 0)
    out = []
    for s in (-1, 1):
        o = shoe("高跟鞋", d, 0.078, M["黑漆皮"], M["黑衣架"], M["鞋裡"], heel=0.062, plat=0.004, top=0.05, opening=0.72, toe=0.35)
        g = group("高跟鞋", o)
        if s < 0:
            g.scale = (-1, 1, 1)
        a = math.radians(t)
        q = s * w * 0.27
        put(g, (x + q * math.cos(a) - 0.012 * s * math.sin(a), y + q * math.sin(a) + 0.014 * s, 0), t + s * 5 + 180)
        out.append(g)
    return out


@part("她自己的布鞋")
def sneakers(p, S, M):
    (x, y, _), (w, d, _), t = p["at"], p["size"], p.get("turn", 0)
    out = []
    lace = surface("鞋帶", "#c9c5ba", rough=(0.85, 0.95), dirt=0.2)
    for s in (-1, 1):
        o = shoe("布鞋", d, 0.094, M["帆布"], M["白膠鞋"], M["鞋裡"], heel=0.0, plat=0.02, top=0.058, opening=0.6, toe=0.95, collar=0.12, stripe=M["膠邊的線"])
        rows = []                                               # 鞋舌
        for i in range(8):
            k = i / 7
            rows.append([(0.022 * (1 - 0.25 * k) * u, d * (0.12 - 0.17 * k), 0.066 + 0.03 * k + 0.012 * k ** 3 - 0.006 * u * u) for u in np.linspace(-1, 1, 7)])
        tg = loft("布鞋的舌", rows, M["帆布"], cap=(False, False), sharp=180, wrap=False)
        so = tg.modifiers.new("t", "SOLIDIFY")
        so.thickness = 0.003
        o.append(tg)
        for i in range(5):                                      # 鞋帶
            k = i / 4
            yy, zz, ww = d * (0.115 - 0.15 * k), 0.0705 + 0.022 * k, 0.021 + 0.004 * k
            o.append(tube("鞋帶", [(-ww - 0.004, yy, zz - 0.008), (-ww * 0.5, yy - 0.003 * (i % 2), zz + 0.0025), (ww * 0.5, yy + 0.003 * (i % 2), zz + 0.0025), (ww + 0.004, yy, zz - 0.008)], 0.0024, lace))
        for u in (-1, 1):
            o.append(tube("鞋帶", [(0, d * -0.035, 0.097), (u * 0.025, d * -0.05, 0.1), (u * 0.04, d * -0.01, 0.084), (u * 0.018, d * 0.01, 0.09), (u * 0.046, d * 0.05, 0.05)], 0.0022, lace))
        g = group("布鞋", o)
        if s < 0:
            g.scale = (-1, 1, 1)
        a = math.radians(t)
        q = s * w * 0.26
        put(g, (x + q * math.cos(a), y + q * math.sin(a) + 0.02 * s, 0), t + (4 if s > 0 else -9) + 180)
        out.append(g)
    return out


@part("她自己的包包")
def bag(p, S, M):
    """托特包：軟的，上緣往內塌一點，兩條提把一條立著一條倒下來"""
    (x, y, _), (w, d, h), t = p["at"], p["size"], p.get("turn", 0)
    n, rows = 56, []
    H = h * 0.86
    g = random.Random(8)
    ph = [g.uniform(0, 6) for _ in range(4)]
    for k, (v, sx, sy) in enumerate(((0.0, 0.9, 0.86), (0.02, 0.95, 0.97), (0.15, 0.99, 1.06), (0.4, 1.0, 1.0), (0.65, 0.99, 0.8), (0.85, 0.985, 0.62), (1.0, 0.98, 0.5))):
        ring = []
        for q in np.linspace(0, 2 * math.pi, n, endpoint=False):
            c, s = math.cos(q), math.sin(q)
            wob = 0.006 * v * (math.sin(3 * q + ph[0]) + 0.6 * math.sin(5 * q + ph[1] + 3 * v))
            ring.append((math.copysign(abs(c) ** 0.42, c) * w / 2 * sx, math.copysign(abs(s) ** 0.55, s) * d / 2 * sy + wob, v * H - 0.012 * v * abs(s) ** 2 * (1 if s > 0 else 0.4)))
        rows.append(ring)
    o = [loft("包包", rows, M["棕皮"], cap=(True, False), sharp=180)]
    o[0].data.materials.append(M["內裡"])
    sub = o[0].modifiers.new("s", "SUBSURF")
    sub.levels = sub.render_levels = 1
    so = o[0].modifiers.new("t", "SOLIDIFY")
    so.thickness, so.offset, so.material_offset = 0.0026, -1, 1
    for s in (-1, 1):
        yy = s * d * 0.27
        fall = -0.055 if s < 0 else 0.012
        P = [(-w * 0.24, yy * 1.35, H * 0.72), (-w * 0.235, yy * 1.12, H * 0.98), (-w * 0.19, yy + fall * 0.5, H + 0.07), (-w * 0.06, yy + fall, H + 0.105 - abs(fall) * 0.4), (w * 0.06, yy + fall, H + 0.105 - abs(fall) * 0.4), (w * 0.19, yy + fall * 0.5, H + 0.07), (w * 0.235, yy * 1.12, H * 0.98), (w * 0.24, yy * 1.35, H * 0.72)]
        o.append(tube("包包提把", P, 0.0062, M["棕皮"]))
        for u in (-1, 1):
            o.append(box("包包皮片", (u * w * 0.24, yy * 1.5, H * 0.7), (0.026, 0.004, 0.06), M["棕皮"], r=0.0015))
            o.append(rod("包包鉚釘", (u * w * 0.24, yy * 1.5 + s * 0.001, H * 0.66), (u * w * 0.24, yy * 1.5 + s * 0.004, H * 0.66), 0.0042, M["金"], 16))
    sc = surface("絲巾", "#8d9aa6", "cotton_jersey", 0.1, rough=(0.6, 0.8), soft=0.01)
    rows = [[(0.05 + 0.055 * math.cos(q) + 0.01 * math.sin(3 * q + k), 0.028 * math.sin(q) + 0.004 * math.cos(4 * q + k), H * (0.9 + 0.13 * k / 4) - 0.05 * (k / 4) ** 3) for q in np.linspace(0, 2 * math.pi, 22, endpoint=False)] for k in range(5)]
    o.append(loft("包包裡的東西", rows, sc, sharp=180))
    return [put(group("包包", o), (x, y, 0.002), t)]


# ---------- 置物櫃 ----------
@part("置物櫃")
def locker(p, S, M):
    """四個門的鐵櫃，正面朝 -x"""
    (x, y, _), (d, w, h) = p["at"], p["size"]
    m, dk = M["櫃漆"], M["櫃內"]
    x0 = x - d / 2                                              # 正面
    out = [box("置物櫃", (x + 0.012, y, h / 2 + 0.03), (d - 0.024, w, h - 0.06), m, r=0.003), box("置物櫃底", (x + 0.01, y, 0.03), (d - 0.04, w - 0.02, 0.06), dk, r=0.002), box("置物櫃裡", (x0 + 0.0235, y, h / 2 + 0.03), (0.004, w - 0.024, h - 0.09), dk, r=0)]
    for s in (-1, 1):                                           # 正面的外框
        out.append(box("置物櫃框", (x0 + 0.016, y + s * (w / 2 - 0.008), h / 2 + 0.03), (0.016, 0.016, h - 0.0926), m, r=0.0015))
    for zz in (0.068, h - 0.008):
        out.append(box("置物櫃框", (x0 + 0.016, y, zz), (0.016, w, 0.016), m, r=0.0015))
    mid = p["at"][2]
    dw, gap = (w - 0.032) / 2, 0.004
    rows = ((0.076, mid - gap / 2), (mid + gap / 2, h - 0.016))
    for i, s in enumerate((-1, 1)):
        for k, (a, b) in enumerate(rows):
            cy, cz, hh = y + s * (dw / 2 + gap / 4), (a + b) / 2, b - a
            wd = dw - gap
            o = [slab("櫃門", (x0 + 0.008, cy, cz), (0.016, wd, hh), m, 0.004, 0.0016, face="x", tilt=(0, 0))]
            for q in range(4):                                  # 通風孔：往外翻的百葉
                for base in (cz + hh / 2 - 0.09, cz - hh / 2 + 0.13):
                    zz = base - q * 0.016
                    if k == 1 and base > cz:                      # 上排的門這裡是名牌
                        zz -= 0.09
                    o.append(box("通風孔", (x0 - 0.0002, cy, zz - 0.0035), (0.002, 0.1, 0.0035), dk, r=0))
                    o.append(box("通風孔", (x0 - 0.0022, cy, zz + 0.0008), (0.005, 0.104, 0.0022), m, r=0.0007, tilt=(0, 32)))
            hy = cy - s * (wd / 2 - 0.035)                         # 把手靠中間那一側
            o.append(slab("櫃門把手", (x0 - 0.001, hy, cz + 0.02), (0.006, 0.034, 0.1), hall_m("鍍鉻"), 0.006, 0.0015, face="x"))
            o.append(slab("櫃門把手", (x0 - 0.0035, hy, cz + 0.024), (0.004, 0.022, 0.05), dk, 0.004, 0.0005, face="x"))
            o.append(rod("櫃門鎖", (x0 - 0.002, hy, cz - 0.016), (x0 - 0.0085, hy, cz - 0.016), 0.0085, hall_m("鍍鉻"), 28))
            o.append(box("鎖孔", (x0 - 0.0088, hy, cz - 0.016), (0.001, 0.0014, 0.007), dk, r=0))
            for zz in (a + 0.09, b - 0.09):
                o.append(rod("櫃門鉸鏈", (x0 + 0.003, cy + s * (wd / 2 + 0.001), zz - 0.02), (x0 + 0.003, cy + s * (wd / 2 + 0.001), zz + 0.02), 0.003, hall_m("鐵灰"), 12))
            if i == 0 and k == 1:                                  # 有一把鑰匙插著，掛一塊牌子
                kx = x0 - 0.016
                o.append(box("鑰匙", (kx, hy, cz - 0.016), (0.015, 0.0016, 0.007), hall_m("鍍鉻"), r=0.0003, seg=1))
                o.append(slab("鑰匙", (kx - 0.012, hy, cz - 0.016), (0.016, 0.0018, 0.018), hall_m("鍍鉻"), 0.007, 0.0004, face="y"))
                o.append(slab("鑰匙牌（留白）", (kx - 0.014, hy + 0.002, cz - 0.056), (0.024, 0.0028, 0.04), hall_m("紅"), 0.006, 0.0008, face="y", tilt=(0, 6)))
                o.append(tube("鑰匙圈", [(kx - 0.015, hy, cz - 0.022), (kx - 0.022, hy + 0.003, cz - 0.031), (kx - 0.015, hy + 0.002, cz - 0.04), (kx - 0.008, hy - 0.001, cz - 0.031)], 0.0007, hall_m("鍍鉻"), cyclic=True))
            if i == 1 and k == 0:                                  # 舊貼紙撕掉的痕跡
                o.append(slab("貼紙殘膠", (x0 - 0.0005, cy + 0.03, cz + 0.16), (0.0006, 0.07, 0.045), surface("殘膠", "#c2bca9", rough=(0.7, 0.9), alpha=lambda N, v: N.ramp(N.noise(v, 60, 4, 0.7), 0.42, 0.6), soft=0.001), 0.004, 0.0001, face="x"))
            out += o
    return [group("置物櫃", out)]


@part("置物櫃的門縫")
def locker_gap(p, S, M):
    return []                                                    # 門縫在置物櫃裡就做好了，是真的縫


@part("名牌（留白，字後製貼）")
def plate(p, S, M):
    (x, y, z), (_, w, h) = p["at"], p["size"]
    card = surface("名牌紙", "#dcd8cc", rough=(0.55, 0.7), dirt=0.15)
    out = [box("名牌", (x, y, z), (0.0014, w, h), card, r=0.0002, seg=1)]
    k = hall_m("鍍鉻")
    for s in (-1, 1):
        out.append(box("名牌框", (x - 0.0012, y, z + s * (h / 2 + 0.001)), (0.0032, w + 0.01, 0.005), k, r=0.0006))
        out.append(box("名牌框", (x - 0.0012, y + s * (w / 2 + 0.002), z), (0.0032, 0.005, h + 0.006), k, r=0.0006))
    return out


# ---------- 牆角的東西 ----------
@part("掛燙機")
def steamer(p, S, M):
    (x, y, _), (w, d, _) = p["at"], p["size"]
    wp, bl = hall_m("白塑膠"), surface("掛燙機藍", "#5f7f8a", rough=(0.3, 0.45), dirt=0.1)
    out = [slab("掛燙機", (x, y, 0.075), (w, d, 0.11), wp, 0.07, 0.02), slab("掛燙機水箱", (x - 0.01, y + 0.01, 0.175), (w * 0.72, d * 0.74, 0.12), M["水箱"], 0.055, 0.02), slab("掛燙機", (x - 0.01, y + 0.01, 0.24), (w * 0.5, d * 0.5, 0.018), wp, 0.04, 0.006)]
    out.append(rod("掛燙機旋鈕", (x + w / 2 - 0.02, y - 0.03, 0.085), (x + w / 2 + 0.012, y - 0.03, 0.085), 0.024, bl, 32))
    for s in (-1, 1):
        for u in (-1, 1):
            out.append(rod("掛燙機輪子", (x + s * w * 0.34 - 0.008, y + u * d * 0.36, 0.016), (x + s * w * 0.34 + 0.008, y + u * d * 0.36, 0.016), 0.016, hall_m("深灰塑膠"), 20))
    return out


@part("掛燙機的桿子")
def steamer_pole(p, S, M):
    (x, y, z), (_, _, h) = p["at"], p["size"]
    lo, hi = z - h / 2, z + h / 2
    k, wp = hall_m("鍍鉻"), hall_m("白塑膠")
    out = [rod("掛燙機的桿子", (x, y + s * 0.018, lo), (x, y + s * 0.018, hi - 0.03), 0.0075, k, 20) for s in (-1, 1)]
    out += [box("掛燙機桿扣", (x, y, zz), (0.026, 0.066, 0.03), wp, r=0.006) for zz in (lo + 0.35, lo + 0.75, hi - 0.03)]
    out.append(tube("掛燙機衣架", [(x, y - 0.16, hi - 0.03), (x, y - 0.06, hi + 0.005), (x, y, hi + 0.012), (x, y + 0.06, hi + 0.005), (x, y + 0.16, hi - 0.03)], 0.007, wp))
    hx, hy, hz = x + 0.055, y - 0.03, hi - 0.09                     # 噴頭掛在桿子上，水管垂下來
    out.append(slab("掛燙機噴頭", (hx, hy, hz), (0.035, 0.12, 0.05), wp, 0.02, 0.008, face="x", tilt=(0, 12)))
    out.append(rod("掛燙機噴頭", (hx - 0.004, hy, hz - 0.02), (hx - 0.01, hy, hz - 0.14), 0.0145, wp, 24))
    out.append(tube("掛燙機水管", [(hx - 0.01, hy, hz - 0.14), (hx + 0.0, hy - 0.01, hz - 0.3), (hx + 0.09, hy - 0.05, hz - 0.62), (hx + 0.12, hy - 0.06, hz - 0.95), (hx + 0.05, hy - 0.02, hz - 1.12), (x + 0.03, y + 0.02, lo + 0.12), (x + 0.03, y + 0.03, lo + 0.06)], 0.0105, surface("水管", "#a9adac", rough=(0.5, 0.65))))
    return out


@part("雨傘")
def umbrella(p, S, M):
    (x, y, _), (_, _, h) = p["at"], p["size"]
    wall = S["side"]["x"][1]
    a, b = np.array((x - 0.06, y, 0.0)), np.array((wall - 0.03, y - 0.02, h))
    P = lambda t: tuple(a + (b - a) * t)
    out = [rod("雨傘", P(0), P(0.08), 0.004, hall_m("鍍鉻"), 12)]
    rings = []
    d = kit.Vector(tuple(b - a)).to_track_quat("Z", "Y").to_matrix()
    for t, r in ((0.05, 0.007), (0.2, 0.017), (0.45, 0.024), (0.65, 0.025), (0.74, 0.02), (0.77, 0.012)):
        rings.append([tuple(kit.Vector(P(t)) + d @ kit.Vector((r * (1 + 0.16 * math.cos(8 * q + 6 * t)) * math.cos(q), r * (1 + 0.16 * math.cos(8 * q + 6 * t)) * math.sin(q), 0))) for q in np.linspace(0, 2 * math.pi, 48, endpoint=False)])
    out.append(loft("雨傘", rings, hall_m("布黑"), sharp=60))
    out.append(rod("雨傘把", P(0.76), P(1.0), 0.0115, M["黑衣架"], 24))
    return out


@part("更衣室垃圾桶")
def bin_side(p, S, M):
    (x, y, _), (w, _, h) = p["at"], p["size"]
    return hall.bin_("更衣室垃圾桶", x, y, w, h, hall_m("白塑膠"), hall_m("垃圾袋"), 13)


@part("更衣室的燈")
def lamp(p, S, M):
    (x, y, _), (w, d, _) = p["at"], p["size"]
    L = next(q for q in S["lights"] if q["name"] == "更衣室的燈")
    top = S["side"]["h"]
    f = 0.014
    out = [box("更衣室的燈框", (x, y, top - 0.018), (w, d, 0.034), M["白烤漆"], r=0.002)]
    g = kit.new("更衣室的燈", [(x - w / 2 + f, y - d / 2 + f, top - 0.0356), (x + w / 2 - f, y - d / 2 + f, top - 0.0356), (x + w / 2 - f, y + d / 2 - f, top - 0.0356), (x - w / 2 + f, y + d / 2 - f, top - 0.0356)], [(3, 2, 1, 0)], glow("更衣室的燈", kelvin(L["kelvin"]), 1.0))
    g["glow"] = "更衣室"
    return out + [g]
