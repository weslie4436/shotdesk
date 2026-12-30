"""更衣室：化妝台、衣桿和空衣架、置物櫃、紙箱、抽屜櫃、鞋子、包包。位置和大小從 specs/studio.js 來。

布只留一件：今天要穿的外套，「穿上之前」那組空景要用。其他掛著的衣服 2026-12-30 拿掉了，電腦做的布近看會假。"""
import math
import random

import numpy as np
from mathutils import Matrix, Vector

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
        "內裡": S("內裡", "#3a3338", rough=(0.4, 0.55), uv=True),
        "釦子": S("釦子", "#1a1a1b", rough=(0.25, 0.4)),
        "木衣架": S("木衣架", "#8b6038", "oak_veneer_01", 0.5, keep=0.3, rough=(0.28, 0.42), coat=0.25),
        "黑衣架": S("黑衣架", "#202022", rough=(0.4, 0.55)),
        "白膠鞋": S("白膠鞋", "#cbc7bc", rough=(0.45, 0.6), dirt=0.3),
        "膠邊的線": S("膠邊的線", "#6f6a62", rough=(0.5, 0.65), dirt=0.2),
        "白皮": S("白皮", "#cfcbc1", "Leather011", 0.22, detail=0.06, rough=(0.36, 0.52), bump=0.00012, dirt=0.28, smudge=("Fingerprints006", 0.3, 0.2)),
        "鞋裡": S("鞋裡", "#8d857a", rough=(0.8, 0.95)),
        "黑漆皮": S("黑漆皮", "#141314", rough=(0.16, 0.28), coat=0.5, smudge=("Fingerprints003", 0.18, 0.25)),
        "棕皮": S("棕皮", "#6f4a30", "Leather011", 0.3, detail=0.5, rough=(0.38, 0.56), bump=0.0008, dirt=0.15),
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
    return [slab("鏡子背板", (x - 0.0075, y, z), (d - 0.003, w, h), M["白烤漆"], 0.012, 0.002, face="x"), slab("鏡子", (x + d / 2 - 0.004, y, z), (0.005, w - 0.012, h - 0.012), M["鏡面"], 0.008, 0.0016, face="x")]


@part("鏡子旁的燈泡")
def bulb(p, S, M):
    (_, y, z), (_, w, _) = p["at"], p["size"]
    L = next(q for q in S["lights"] if q["name"] == "鏡子旁的燈泡")
    x0 = S["side"]["x"][0]
    base = lathe("燈泡座", [(0, 0), (0.026, 0), (0.026, 0.006), (0.021, 0.012), (0.0185, 0.022), (0, 0.022)], (x0, y, z), M["白烤漆"], 28, tilt=(0, 90))
    r = w / 2
    prof = [(0.0125, 0.0), (0.0135, 0.006)] + [(r * math.sin(q), 0.03 - r * math.cos(q) + 0.0045) for q in np.linspace(math.radians(28), math.pi, 18)]
    prof[-1] = (0, prof[-1][1])
    if p.get("dead"):                                           # 有一顆燒掉了，還沒換
        return [base, lathe("燈泡", prof, (x0 + 0.02, y, z), surface("燒掉的燈泡", "#b9b3a6", rough=(0.12, 0.24), dirt=0.25), 28, tilt=(0, 90), sharp=180)]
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
    top = hall.Stack((w, d - 0.003), 6, 17, 0.009, 3.0).z(-0.07, 0.13)
    put(c[0], (x + math.cos(a) * -0.07 - math.sin(a) * 0.13, y + math.sin(a) * -0.07 + math.cos(a) * 0.13, z - h / 2 + top + 0.0006), p.get("turn", 0) + 6)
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


def place(p, obs, dz=0.0):
    """衣服的原點在領口高度，掛到衣桿上"""
    (x, y, z), (_, _, h) = p["at"], p["size"]
    g = group(p["name"], obs)
    return [put(g, (x, y, z + h / 2 + dz), p.get("turn", 0))]


def film():
    """霧面塑膠：西裝套那種。後面的東西看得到但霧霧的，有捲起來收過的摺線和細細的皺"""
    if "西裝套塑膠" in kit.MATS:
        return kit.MATS["西裝套塑膠"]
    m = kit.bpy.data.materials.new("西裝套塑膠")
    m.use_nodes = True
    m.node_tree.nodes.clear()
    kit.MATS["西裝套塑膠"] = m
    N = kit.Nodes(m.node_tree)
    uv = N.add("ShaderNodeTexCoord").outputs["UV"]
    q = N.add("ShaderNodeSeparateXYZ")
    N.link(uv, q.inputs[0])
    h = 0.0
    for scale, deep, seed in ((9.0, 0.0016, 0.0), (23.0, 0.0006, 4.0)):      # 揉過的塑膠膜：一塊一塊小平面，中間是尖尖的摺線
        k = N.add("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", i_Scale=scale)
        w = N.add("ShaderNodeVectorMath", operation="ADD")
        N.link(uv, w.inputs[0])
        n = N.add("ShaderNodeTexNoise", i_Scale=scale * 0.6, i_Detail=2)
        N.link(uv, n.inputs["Vector"])
        g = N.add("ShaderNodeVectorMath", operation="SCALE")
        N.link(n.outputs["Color"], g.inputs[0])
        g.inputs["Scale"].default_value = 0.9 / scale
        N.link(g.outputs[0], w.inputs[1])
        N.link(w.outputs[0], k.inputs["Vector"])
        only = N.ramp(N.noise(uv, 3.0 + seed, 2), 0.42, 0.62)               # 不是整片都皺
        h = N.math("ADD", h, N.math("MULTIPLY", N.math("MULTIPLY", N.ramp(k.outputs["Distance"], 0.0, 0.16, 0.0, 1.0), only), deep))
    for axis, at in ((0, 0.13), (0, 0.392), (1, -0.19), (1, -0.385), (1, -0.58)):      # 摺起來賣的，拆開還有印子
        d = N.math("ABSOLUTE", N.math("SUBTRACT", q.outputs[axis], at))
        h = N.math("ADD", h, N.ramp(d, 0.0, 0.007, 0.0016, 0.0))
    bn = N.add("ShaderNodeBump", i_Strength=1.0, i_Distance=1.0)
    N.link(h, bn.inputs["Height"])
    face = N.add("ShaderNodeLayerWeight", i_Blend=0.5).outputs["Facing"]           # 0 正對著看，1 斜著看：越斜越不透明、越亮
    c = N.mix(1.0, kit.lin("#e4e4de"), N.ramp(N.noise(uv, 5, 4, 0.6), 0.3, 0.7, 0.9, 1.0), "MULTIPLY")
    last = None
    # 霧面塑膠反光不多，光大半是穿過去散開的：後面是深色就深，後面是牆就白。反光給太多，整片變成灰灰的板子
    for kind, much in (("ShaderNodeBsdfDiffuse", 0), ("ShaderNodeBsdfTranslucent", 0.79), ("ShaderNodeBsdfTransparent", N.ramp(face, 0.1, 0.95, 0.62, 0.34)), ("ShaderNodeBsdfGlossy", N.ramp(face, 0.3, 1.0, 0.06, 0.26))):
        s = N.add(kind)
        if "Normal" in s.inputs:
            N.link(bn.outputs[0], s.inputs["Normal"])
        if kind.endswith(("Diffuse", "Translucent")):
            N.link(c, s.inputs[0])
        elif kind.endswith("Glossy"):
            s.inputs["Roughness"].default_value = 0.2
        if last is not None:
            mx = N.add("ShaderNodeMixShader")
            if isinstance(much, (int, float)):
                mx.inputs[0].default_value = much
            else:
                N.link(much, mx.inputs[0])
            N.link(last, mx.inputs[1])
            N.link(s.outputs[0], mx.inputs[2])
            s = mx
        last = s.outputs[0]
    N.link(last, N.add("ShaderNodeOutputMaterial").inputs[0])
    return m


def wrapped(V, W, low, n=81, m=125, gap=0.004):
    """一片薄膜繃在 V 這堆點外面，四邊縫起來：碰到裡面的東西就貼著，沒碰到的地方拉直。這是還沒放手之前的樣子。
    傳回 (前後兩片各多凸, 裡面那件自己多凸、沒東西的地方是 0, 每一直行的上緣多高)。W 半寬、low 下緣多深，原點在領口"""
    ys = np.linspace(-W, W, n)
    peak = np.array([max(V[np.abs(V[:, 1] - y) < 0.011, 2], default=-9.0) + 0.012 for y in ys])
    peak[[0, -1]] = -0.15
    hull = []                                                    # 上緣：從領子拉到兩邊的肩膀，中間不會凹下去
    for q in zip(ys, peak):
        while len(hull) > 1 and (hull[-1][1] - hull[-2][1]) * (q[0] - hull[-2][0]) <= (q[1] - hull[-2][1]) * (hull[-1][0] - hull[-2][0]):
            hull.pop()
        hull.append(q)
    top = np.interp(ys, *zip(*hull))
    fat = np.zeros((2, m, n))
    j = np.clip(np.rint((V[:, 1] / W + 1) / 2 * (n - 1)).astype(int), 0, n - 1)
    i = np.clip(np.rint((top[j] - V[:, 2]) / (top[j] + low) * (m - 1)).astype(int), 0, m - 1)
    np.maximum.at(fat, ((V[:, 0] > 0).astype(int), i, j), np.abs(V[:, 0]) + gap)
    near = lambda q: np.stack([q[:, :-2, 1:-1], q[:, 2:, 1:-1], q[:, 1:-1, :-2], q[:, 1:-1, 2:]])
    wide = lambda q: np.pad(q, ((0, 0), (1, 1), (1, 1)), mode="edge")
    for _ in range(3):
        fat = np.maximum(fat, near(wide(fat)).max(0))
    for _ in range(4):
        fat = np.where(fat > 0, near(wide(fat)).mean(0) * 0.6 + fat * 0.4, 0)
    fat[:, [0, -1]] = fat[:, :, [0, -1]] = 0
    t = fat.copy()
    for _ in range(5000):
        t[:, 1:-1, 1:-1] = np.maximum(fat[:, 1:-1, 1:-1], near(t).mean(0))
    return t, fat, top


def lump(fat, top, W, low):
    """裡面那件變成一塊包得起來的實心東西，罩在外面的塑膠才不會穿進去"""
    _, m, n = fat.shape
    both = (fat[0] > 0) | (fat[1] > 0)
    x = np.where(both, np.maximum(fat, 0.004), 0)
    ys = np.linspace(-W, W, n)
    no, V, F = {}, [], []

    def dot(s, i, j):
        if (s, i, j) not in no:
            no[s, i, j] = len(V)
            V.append(((-1, 1)[s] * x[s, i, j], ys[j], top[j] - (top[j] + low) * i / (m - 1)))
        return no[s, i, j]
    cell = both[:-1, :-1] & both[1:, :-1] & both[:-1, 1:] & both[1:, 1:]
    for i, j in zip(*np.nonzero(cell)):
        for s in (0, 1):
            F.append([dot(s, i, j), dot(s, i, j + 1), dot(s, i + 1, j + 1), dot(s, i + 1, j)][::1 if s else -1])
        for di, dj, a, b in ((-1, 0, (i, j), (i, j + 1)), (1, 0, (i + 1, j), (i + 1, j + 1)), (0, -1, (i, j), (i + 1, j)), (0, 1, (i, j + 1), (i + 1, j + 1))):
            q = (i + di, j + dj)
            if not (0 <= q[0] < m - 1 and 0 <= q[1] < n - 1 and cell[q]):
                F.append([dot(0, *a), dot(0, *b), dot(1, *b), dot(1, *a)])
    return V, F


@part("今天要穿的外套，還在套子裡（穿上之前才掛著）")
def today(p, S, M):
    """外套裝在霧面的塑膠西裝套裡：看得出裡面有一件深色的，看不清楚是哪一件，所以她穿哪一套都對得上。
    套子是真的罩上去、放手讓它垂下來的，不是照形狀捏的。捏出來的邊太直、太飽，看起來像燙衣板。
    跟「空衣架（身上這套的）」是同一支衣架，衣架不在這裡做。原點在領口高度。"""
    W, H = p["size"][1] / 2, p["size"][2]
    f = fabric("今天", "#23262c")
    J = cloth.Top("today", L=0.7, sw=0.182, cw=0.17, ww=0.153, hw=0.177, seed=5, half=0.042, puff=0.8)
    o = [J.mesh("套子裡的外套", f, inner=M["內裡"]), *J.lapel("套子裡的外套", f)]
    kit.bpy.context.view_layer.update()
    dep, V = kit.bpy.context.evaluated_depsgraph_get(), []
    for q in o:
        me = q.evaluated_get(dep).data
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        V.append(co.reshape(-1, 3) @ np.array(q.matrix_world.to_3x3()).T + np.array(q.matrix_world.translation))
    V = np.concatenate(V)
    out, fat, top = wrapped(V, W, H)
    m, n = 92, 63                                                # 套子每一格大約 8.5 公釐

    def bulge(s, a, b):
        """還沒放手的時候，這一點離中間多遠"""
        i, j = a * (out.shape[1] - 1), b * (out.shape[2] - 1)
        r, c = min(int(i), out.shape[1] - 2), min(int(j), out.shape[2] - 2)
        i, j, q = i - r, j - c, out[s]
        return float((q[r, c] * (1 - i) + q[r + 1, c] * i) * (1 - j) + (q[r, c + 1] * (1 - i) + q[r + 1, c + 1] * i) * j)
    P, uv, no = [], [], {}
    for s in (0, 1):
        for i in range(m):
            for j in range(n):
                k = (0 if i == 0 or j in (0, n - 1) else s, i, j)               # 上面和兩邊是縫在一起的，前後共用。下面開口
                if k in no:
                    continue
                no[k] = len(P)
                a, b = i / (m - 1), j / (n - 1)
                y, z0 = -W + 2 * W * b, float(np.interp(b * 80, range(81), top))
                x = 0 if i == 0 or j in (0, n - 1) else (-1, 1)[s] * (bulge(s, a, b) + 0.004)
                P.append((x, y, z0 - (z0 + H) * a))
                uv.append((b * 2 * W, -a * H))
    at = lambda s, i, j: no[(0 if i == 0 or j in (0, n - 1) else s, i, j)]
    F = [[at(s, i, j), at(s, i, j + 1), at(s, i + 1, j + 1), at(s, i + 1, j)][::1 if s else -1] for s in (0, 1) for i in range(m - 1) for j in range(n - 1)]
    pin = [no[0, 0, j] for j in range(n) if abs(P[no[0, 0, j]][1]) < 0.03]
    Q = cloth.fall("西裝套", P, F, pin, lump(fat, top, W, H), seed=4, gust=0.6, bend=0.05, loose=0.0)
    fm = film()
    skin = kit.new("西裝套", Q, F, fm, True, uv=np.array(uv), sharp=180)
    sub = skin.modifiers.new("s", "SUBSURF")
    sub.levels = sub.render_levels = 1
    o.append(skin)
    band, zipc = surface("西裝套滾邊", "#a5a59e", rough=(0.35, 0.5), dirt=0.15), hall_m("鐵灰")
    ring = [(i, 0) for i in range(m - 1, 0, -1)] + [(0, j) for j in range(n - 1)] + [(i, n - 1) for i in range(m)]
    o.append(tube("西裝套滾邊", [tuple(Q[at(0, *k)]) for k in ring], 0.0015, band))
    # 拉鍊：正面中間一條，拉到底，拉頭在上面
    c = n // 2
    mid = []
    for i in range(3, m - 1):
        across = Vector(Q[at(0, i, c + 1)] - Q[at(0, i, c - 1)]).normalized()
        nor = across.cross(Vector(Q[at(0, i + 1, c)] - Q[at(0, i - 1, c)]).normalized())
        nor = nor if nor.x < 0 else -nor
        mid.append((Vector(Q[at(0, i, c)]) + nor * 0.0016, across, nor))
    k = len(mid)
    o += [kit.new("西裝套拉鍊", [tuple(q + a * dy) for q, a, _ in mid for dy in (-0.009, 0.009)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(k - 1)], band, True, sharp=180),
          tube("西裝套拉鍊", [tuple(q + v * 0.001) for q, _, v in mid], 0.0014, zipc)]
    q, _, v = mid[2]
    q = q + v * 0.003
    o += [box("西裝套拉頭", (q.x, q.y, q.z - 0.006), (0.004, 0.008, 0.012), hall_m("鍍鉻"), r=0.001), slab("西裝套拉頭", (q.x - 0.002, q.y + 0.001, q.z - 0.024), (0.0012, 0.007, 0.026), hall_m("鍍鉻"), 0.003, 0.0003, face="x", tilt=(0, 4))]
    return place(p, o)


@part("空衣架（身上這套的）")
def bare(p, S, M):
    (x, y, z), t = p["at"], p.get("turn", 0)
    jacket = next((q for q in S["parts"] if q.get("extra")), None)
    top = jacket["at"][2] + jacket["size"][2] / 2 if jacket else z + 0.05
    rail_z = next(q for q in S["parts"] if q["name"] == "衣桿")["at"][2]
    return [put(group("空衣架", cloth.hanger("空衣架", M["木衣架"], hall_m("鍍鉻"), top=rail_z - top, w=0.156)), (x, y, top), t)]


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


@part("她自己的球鞋")
def sneakers(p, S, M):
    (x, y, _), (w, d, _), t = p["at"], p["size"], p.get("turn", 0)
    out = []
    lace = surface("鞋帶", "#c9c5ba", rough=(0.85, 0.95), dirt=0.2)
    for s in (-1, 1):
        o = shoe("球鞋", d, 0.094, M["白皮"], M["白膠鞋"], M["鞋裡"], heel=0.0, plat=0.02, top=0.058, opening=0.6, toe=0.95, collar=0.12, stripe=M["膠邊的線"])
        rows = []                                               # 鞋舌
        for i in range(8):
            k = i / 7
            rows.append([(0.022 * (1 - 0.25 * k) * u, d * (0.12 - 0.17 * k), 0.066 + 0.03 * k + 0.012 * k ** 3 - 0.006 * u * u) for u in np.linspace(-1, 1, 7)])
        tg = loft("球鞋的舌", rows, M["白皮"], cap=(False, False), sharp=180, wrap=False)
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
        q = s * w * 0.34                                         # 一隻連膠邊快 11 公分寬，靠太近兩隻會長在一起
        put(g, (x + q * math.cos(a), y + q * math.sin(a) + 0.035 * s, 0), t + (7 if s > 0 else -12) + 180)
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
    from things import real
    import desk
    q = desk.page("包包裡的稿子", 0.2, 0.28, desk.paper("課本", "#d6d2c6", 5), 5, 0.02)
    q.matrix_world = Matrix.Translation((-0.03, 0.006, H * 0.86)) @ Matrix.Rotation(math.radians(-9), 4, "Y") @ Matrix.Rotation(math.radians(82), 4, "X") @ Matrix.Rotation(math.radians(90), 4, "Z") @ q.matrix_world
    o.append(real(q))
    for b in desk.pet(0.4, 4):
        b.matrix_world = Matrix.Translation((0.075, 0.004, H * 0.42)) @ Matrix.Rotation(math.radians(9), 4, "Y") @ b.matrix_world
        o.append(real(b))
    return [put(group("包包", o), (x, y, 0.002), t)]


# ---------- 置物櫃 ----------
AJAR = 16                                                        # 右下那扇沒關好，開幾度


@part("置物櫃")
def locker(p, S, M):
    """四個門的鐵櫃，背貼後牆，門朝房間裡面（-y）開，門前面不擺東西。
    先照「正面朝 -x」做，最後整座轉過去。右下那格真的是空的，門沒關好，看得到裡面。"""
    (x, y, mid), (w, d, h) = p["at"], p["size"]
    m, dk = M["櫃漆"], M["櫃內"]
    x0, lo, deep = -d / 2, 0.06, d - 0.024                       # 正面、底座多高、殼多深
    out = [box("置物櫃", (0.012, w / 4, (lo + h) / 2), (deep, w / 2, h - lo), m, r=0.003), box("置物櫃", (0.012, -w / 4, (mid + h) / 2), (deep, w / 2, h - mid), m, r=0.003),
           box("置物櫃底", (0.01, 0, lo / 2), (d - 0.04, w - 0.02, lo), dk, r=0.002),
           box("置物櫃裡", (x0 + 0.0235, 0, (mid + h - 0.046) / 2), (0.004, w - 0.024, h - 0.044 - mid), dk, r=0), box("置物櫃裡", (x0 + 0.0235, w / 4 - 0.007, (0.075 + mid - 0.001) / 2), (0.004, w / 2 - 0.01, mid - 0.076), dk, r=0)]
    out += [box("置物櫃側板", (0.012, -w / 2 + 0.0008, (lo + mid) / 2), (deep, 0.0016, mid - lo - 0.0004), m, r=0.0004), box("置物櫃背板", (d / 2 - 0.0016, -w / 4, (lo + mid) / 2), (0.002, w / 2 - 0.004, mid - lo - 0.004), m, r=0.0004),
            box("置物櫃底板", (0.01, -w / 4 - 0.0006, lo + 0.001), (deep - 0.006, w / 2 - 0.0036, 0.002), m, r=0.0004)]
    for s in (-1, 1):                                           # 正面的外框
        out.append(box("置物櫃框", (x0 + 0.016, s * (w / 2 - 0.008), h / 2 + 0.03), (0.016, 0.016, h - 0.0926), m, r=0.0015))
    for zz in (0.068, h - 0.008):
        out.append(box("置物櫃框", (x0 + 0.016, 0, zz), (0.016, w, 0.016), m, r=0.0015))
    dw, gap = (w - 0.032) / 2, 0.004
    wd = dw - gap
    for i, s in enumerate((-1, 1)):                              # 從正面看，-1 是右邊、1 是左邊
        for k, (a, b) in enumerate(((0.076, mid - gap / 2), (mid + gap / 2, h - 0.016))):
            cy, cz, hh = s * (dw / 2 + gap / 4), (a + b) / 2, b - a
            o = [slab("櫃門", (x0 + 0.008, cy, cz), (0.016, wd, hh), m, 0.004, 0.0016, face="x")]
            for q in range(4):                                  # 通風孔：往外翻的百葉
                for base in (cz + hh / 2 - 0.09, cz - hh / 2 + 0.13):
                    zz = base - q * 0.016
                    if k == 1 and base > cz:                      # 上排的門這裡是名牌
                        zz -= 0.09
                    o.append(box("通風孔", (x0 - 0.0002, cy, zz - 0.0035), (0.002, 0.1, 0.0035), dk, r=0))
                    o.append(box("通風孔", (x0 - 0.0022, cy, zz + 0.0008), (0.005, 0.104, 0.0022), m, r=0.0007, tilt=(0, 32)))
            hy, hinge = cy - s * (wd / 2 - 0.035), cy + s * (wd / 2 + 0.001)      # 把手靠中間，鉸鏈在外側
            o.append(slab("櫃門把手", (x0 - 0.001, hy, cz + 0.02), (0.006, 0.034, 0.1), hall_m("鍍鉻"), 0.006, 0.0015, face="x"))
            o.append(slab("櫃門把手", (x0 - 0.0035, hy, cz + 0.024), (0.004, 0.022, 0.05), dk, 0.004, 0.0005, face="x"))
            o.append(rod("櫃門鎖", (x0 - 0.002, hy, cz - 0.016), (x0 - 0.0085, hy, cz - 0.016), 0.0085, hall_m("鍍鉻"), 28))
            o.append(box("鎖孔", (x0 - 0.0088, hy, cz - 0.016), (0.001, 0.0014, 0.007), dk, r=0))
            for zz in (a + 0.09, b - 0.09):
                o.append(rod("櫃門鉸鏈", (x0 + 0.003, hinge, zz - 0.02), (x0 + 0.003, hinge, zz + 0.02), 0.003, hall_m("鐵灰"), 12))
            if i == 0 and k == 1:                                  # 有一把鑰匙插著，掛一塊牌子
                kx = x0 - 0.016
                o.append(box("鑰匙", (kx, hy, cz - 0.016), (0.015, 0.0016, 0.007), hall_m("鍍鉻"), r=0.0003, seg=1))
                o.append(slab("鑰匙", (kx - 0.012, hy, cz - 0.016), (0.016, 0.0018, 0.018), hall_m("鍍鉻"), 0.007, 0.0004, face="y"))
                o.append(slab("鑰匙牌（留白）", (kx - 0.014, hy + 0.002, cz - 0.056), (0.024, 0.0028, 0.04), hall_m("紅"), 0.006, 0.0008, face="y", tilt=(0, 6)))
                o.append(tube("鑰匙圈", [(kx - 0.015, hy, cz - 0.022), (kx - 0.022, hy + 0.003, cz - 0.031), (kx - 0.015, hy + 0.002, cz - 0.04), (kx - 0.008, hy - 0.001, cz - 0.031)], 0.0007, hall_m("鍍鉻"), cyclic=True))
            if i == 1 and k == 0:                                  # 舊貼紙撕掉的痕跡
                o.append(slab("貼紙殘膠", (x0 - 0.0005, cy + 0.03, cz + 0.16), (0.0006, 0.07, 0.045), surface("殘膠", "#c2bca9", rough=(0.7, 0.9), alpha=lambda N, v: N.ramp(N.noise(v, 60, 4, 0.7), 0.42, 0.6), soft=0.001), 0.004, 0.0001, face="x"))
            if i == 0 and k == 0:                                  # 沒關好的那扇，繞著鉸鏈往外轉
                o.append(box("鎖舌", (x0 + 0.012, hy - s * 0.026, cz - 0.016), (0.003, 0.03, 0.016), hall_m("鍍鉻"), r=0.0006))
                g = group("櫃門", o)
                g.matrix_world = Matrix.Translation((x0, hinge, 0)) @ Matrix.Rotation(math.radians(AJAR), 4, "Z") @ Matrix.Translation((-x0, -hinge, 0))
                o = [g]
            out += o
    import clutter
    import desk
    from things import real
    for q in clutter.slippers("#4d5f6d", 3) + desk.pet(0.85, 6):  # 裡面：一雙塑膠拖鞋、一瓶水
        away = (x0 + 0.17, -w / 4, lo + 0.0025) if q.name.startswith("拖鞋") else (x0 + 0.33, -0.05, lo + 0.0025)
        q.matrix_world = Matrix.Translation(away) @ Matrix.Rotation(math.radians(90), 4, "Z") @ q.matrix_world
        out.append(real(q) if q.type != "MESH" or q.modifiers else q)
    return [put(group("置物櫃", out), (x, y, 0), 90)]


@part("置物櫃的門縫")
def locker_gap(p, S, M):
    return []                                                    # 門縫在置物櫃裡就做好了，是真的縫


@part("名牌（留白，字後製貼）")
def plate(p, S, M):
    """插在上排櫃門的牌子，朝 -y"""
    (x, y, z), (w, _, h) = p["at"], p["size"]
    out, k = [box("名牌", (x, y, z), (w, 0.0014, h), surface("名牌紙", "#dcd8cc", rough=(0.55, 0.7), dirt=0.15), r=0.0002, seg=1)], hall_m("鍍鉻")
    for s in (-1, 1):
        out.append(box("名牌框", (x, y - 0.0012, z + s * (h / 2 + 0.001)), (w + 0.01, 0.0032, 0.005), k, r=0.0006))
        out.append(box("名牌框", (x + s * (w / 2 + 0.002), y - 0.0012, z), (0.005, 0.0032, h + 0.006), k, r=0.0006))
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
    out.append(tube("掛燙機衣架", [(x, y - 0.16, hi - 0.049), (x, y - 0.06, hi - 0.014), (x, y, hi - 0.007), (x, y + 0.06, hi - 0.014), (x, y + 0.16, hi - 0.049)], 0.007, wp))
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


# ---------- 不靠布的東西：紙箱、鞋盒、抽屜、牆上的紙。規矩在 AGENTS.md「場景要像真的」 ----------
def on(p, obs, lift=0.0):
    """別的檔做好的道具，照尺寸表的位置擺。道具的原點在底部中間"""
    from things import real
    (x, y, z), (_, _, h) = p["at"], p["size"]
    return [put(group(p["name"], [real(o) if o.type != "MESH" or o.modifiers else o for o in obs]), (x, y, z - h / 2 + lift), p.get("turn", 0))]


@part("空衣架")
def spare(p, S, M):
    (x, y, _), t = p["at"], p.get("turn", 0)
    rail_z = next(q for q in S["parts"] if q["name"] == "衣桿")["at"][2]
    i = [q for q in S["parts"] if q["name"] == "空衣架"].index(p)
    if i in (1, 3):                                             # 洗衣店給的鐵絲衣架，有點凹
        w, k = hall_m("鍍鉻"), 0.052
        e = 0.006 * i                                           # 用久了，下面那條有點彎
        P = [(0.0012, 0.0004, 0.011), (0.0008, 0.0035, -0.001), (0, 0.02, -0.0095), (0, 0.1, -0.044), (0, 0.188, -0.0795), (0, 0.2055, -0.0915), (0, 0.194, -0.1), (0, 0.06, -0.0985), (0, -0.05, -0.099 - e), (0, -0.194, -0.0995), (0, -0.2055, -0.091), (0, -0.188, -0.0785), (0, -0.1, -0.0425), (0, -0.02, -0.0095), (-0.0008, -0.0035, -0.001), (-0.0012, -0.0004, 0.011)]
        turn = [(0.0025 * math.cos(q), 0.0025 * math.sin(q), 0.001 + 0.0027 * q / (2 * math.pi)) for q in np.linspace(0, 2 * math.pi * 5.5, 90)]       # 兩頭在脖子上繞五圈
        o = [tube("鐵絲衣架", kit.through(P, 8), 0.0012, w, smooth=False), tube("鐵絲衣架", turn, 0.0011, w, smooth=False), tube("鐵絲衣架", [(0, 0, -0.002), (0.0014, 0, 0.012), (0, 0, k - 0.024)] + [(0, 0.0195 * math.sin(q), k + 0.0107 - 0.0195 * math.cos(q)) for q in np.linspace(math.radians(40), math.radians(265), 12)], 0.0012, w)]
        if i == 1:                                              # 洗衣店的紙標
            o.append(slab("洗衣店的紙標（留白）", (0.0016, 0.0, -0.03), (0.0004, 0.05, 0.028), surface("紙標", "#c9b79a", "Paper001", 0.1, rough=(0.7, 0.9)), 0.003, 0.0001, face="x", tilt=(0, 5)))
        return [put(group("空衣架", o), (x, y, rail_z - k), t)]
    return [put(group("空衣架", cloth.hanger("空衣架", M["黑衣架"] if i % 2 == 0 and i else M["木衣架"], hall_m("鍍鉻"), top=0.055)), (x, y, rail_z - 0.055), t)]


def plain(g):
    """這間的燈偏黃，紙箱用一般的顏色會變橘的，換成灰一點、髒一點的"""
    m = surface("更衣室的紙箱", "#8b7f6d", "Cardboard004", 0.5, keep=0.2, detail=0.9, rough=(0.78, 0.92), bump=0.001, dirt=0.3, smudge=("Smear002", 0.35, 0.3))
    for o in g:
        for i, was in enumerate(o.data.materials):
            if was and was.name.startswith("紙箱"):
                o.data.materials[i] = m
    return g


@part("紙箱")
def boxes(p, S, M):
    import officeware
    i = [q for q in S["parts"] if q["name"] == "紙箱"].index(p)
    return on(p, plain(officeware.carton(*p["size"], seed=4 + i * 3, used=0.9)))


@part("櫃子上的紙箱")
def box_up(p, S, M):
    import officeware
    return on(p, plain(officeware.carton(*p["size"], seed=11, used=0.8, label=False)))


@part("鞋盒")
def shoebox(p, S, M):
    """盒身和蓋子兩件，蓋子大一點點。沒有字"""
    w, d, h = p["size"]
    i = [q for q in S["parts"] if q["name"] == "鞋盒"].index(p)
    a, b = (("#b7b1a2", "#c6c0b2"), ("#2c2f33", "#34383d"))[i % 2]
    k = lambda n, c: surface(n + c, c, "Paper001", 0.25, detail=0.5, rough=(0.45, 0.65), dirt=0.2, scratch=("Scratches002", 0.4, 0.2))
    return on(p, [box("鞋盒", (0, 0, (h - 0.006) / 2), (w - 0.006, d - 0.006, h - 0.006), k("鞋盒", a), r=0.0012), box("鞋盒蓋", (0.001, 0, h - 0.02), (w, d, 0.04), k("鞋盒蓋", b), r=0.0014, turn=0.6), box("鞋盒標籤（留白）", (w / 2 + 0.0007, 0.01, h - 0.021), (0.0004, 0.07, 0.03), surface("鞋盒標籤", "#d2cec4", "Paper001", 0.1, rough=(0.6, 0.8)), r=0)])


@part("塑膠抽屜櫃")
def drawers(p, S, M):
    """賣場那種三層塑膠抽屜：白框、半透明的抽屜，看得到裡面有東西。正面朝 -y"""
    from things import plastic
    w, d, h = p["size"]
    fr, n, t = plastic("#c9c6bb", (0.35, 0.52), 0.28), 4, 0.014
    fog = surface("霧面抽屜", "#c3c9c6", rough=(0.32, 0.5), soft=0.004, dirt=0.18, smudge=("Fingerprints006", 0.35, 0.25), scratch=("Scratches002", 0.5, 0.3), alpha=lambda N, v: N.ramp(N.noise(v, 3, 2), 0.2, 0.8, 0.74, 0.86))
    o = [box("抽屜櫃側板", (s * (w / 2 - t / 2), 0, h / 2 + 0.01), (t, d, h - 0.02), fr, r=0.003) for s in (-1, 1)] + [box("抽屜櫃背板", (0, d / 2 - 0.004, h / 2 + 0.01), (w - 0.02, 0.005, h - 0.03), fr, r=0.001)]
    o += [slab("抽屜櫃頂", (0, 0, h - 0.008), (w + 0.006, d + 0.006, 0.016), fr, 0.012, 0.004), slab("抽屜櫃底", (0, 0, 0.018), (w, d, 0.014), fr, 0.008, 0.002)]
    o += [rod("抽屜櫃腳", (sx * (w / 2 - 0.03), sy * (d / 2 - 0.03), 0), (sx * (w / 2 - 0.03), sy * (d / 2 - 0.03), 0.014), 0.014, M["黑衣架"], 16) for sx in (-1, 1) for sy in (-1, 1)]
    g, hh = random.Random(6), (h - 0.05) / n
    stuff = ("#7d3b3a", "#c8c2b2", "#3e4a58", "#b0a58d", "#5f6f63", "#d3cfc4", "#8a6a4c")
    for i in range(n):
        z0, out_ = 0.028 + i * hh, (0.0, 0.026, 0.0, 0.006)[i]                # 有一層沒推到底
        y0 = -d / 2 - out_
        o.append(slab("抽屜面", (0, y0 + 0.006, z0 + hh / 2), (w - 2 * t - 0.006, 0.006, hh - 0.008), fog, 0.008, 0.0015, face="y"))
        o.append(box("抽屜面的邊", (0, y0 + 0.001, z0 + hh - 0.012), (w - 2 * t - 0.004, 0.012, 0.01), fr, r=0.002))
        o.append(slab("抽屜把手", (0, y0 - 0.004, z0 + hh * 0.62), (0.11, 0.014, 0.022), fr, 0.008, 0.003, face="y"))
        o.append(box("抽屜底", (0, y0 + 0.17, z0 + 0.006), (w - 2 * t - 0.012, 0.32, 0.004), fog, r=0.001))
        x = -w / 2 + 0.03
        while x < w / 2 - 0.07:                                 # 裡面塞的盒子、罐子
            ww, k = g.uniform(0.035, 0.09), g.uniform(0.4, 0.82) * (hh - 0.02)
            o.append(box("抽屜裡的東西", (x + ww / 2, y0 + 0.05 + g.uniform(0, 0.03), z0 + 0.008 + k / 2), (ww - 0.004, 0.06, k), plastic(g.choice(stuff)), r=0.004, turn=g.uniform(-6, 6)))
            x += ww + g.uniform(0, 0.02)
    o.append(box("抽屜標籤（留白）", (-0.1, -d / 2 - 0.0002, 0.028 + 2 * hh + hh * 0.3), (0.06, 0.0006, 0.022), surface("抽屜標籤", "#cfc9b4", "Paper001", 0.1, rough=(0.6, 0.8)), r=0, tilt=(0, 4)))
    return on(p, o)


@part("桌上的小電扇")
def smallfan(p, S, M):
    import officeware
    return on(p, officeware.deskfan())


@part("吹風機")
def dryer(p, S, M):
    """躺著的吹風機：機身、風嘴、把手，線垂到櫃子後面"""
    m, k = surface("吹風機", "#2b2a2e", rough=(0.24, 0.4), coat=0.2, smudge=("Fingerprints006", 0.3, 0.3)), M["黑衣架"]
    o = [lathe("吹風機身", [(0, -0.09), (0.03, -0.088), (0.037, -0.075), (0.039, -0.03), (0.035, 0.03), (0.027, 0.07), (0.0245, 0.085), (0.0235, 0.084), (0.0235, 0.02), (0, 0.02)], (0, 0, 0.04), m, 36, tilt=(-90, 0), sharp=40),
         loft("吹風嘴", [[(math.cos(q) * a, y, 0.04 + math.sin(q) * b) for q in np.linspace(0, 2 * math.pi, 28, endpoint=False)] for y, a, b in ((0.078, 0.026, 0.026), (0.1, 0.03, 0.018), (0.128, 0.036, 0.008))], k, cap=(False, False), sharp=60)]
    o.append(loft("吹風機把手", [[(math.cos(q) * 0.0135 + x, y + math.sin(q) * 0.0165, z) for q in np.linspace(0, 2 * math.pi, 22, endpoint=False)] for x, y, z in ((-0.02, -0.03, 0.03), (-0.06, -0.036, 0.022), (-0.105, -0.044, 0.018), (-0.125, -0.047, 0.018))], m, sharp=50))
    o.append(slab("吹風機開關", (-0.075, -0.054, 0.024), (0.03, 0.004, 0.012), surface("開關紅", "#8f3029", rough=(0.3, 0.45)), 0.003, 0.001, face="y"))
    o += [lathe("吹風機後網", [(0.032, 0), (0.03, 0.003), (0, 0.004)], (0, -0.0885, 0.04), k, 28, tilt=(90, 0))]
    o.append(tube("吹風機的線", [(-0.125, -0.047, 0.018), (-0.16, -0.045, 0.012), (-0.17, 0.02, 0.004), (-0.12, 0.09, 0.004), (-0.05, 0.13, 0.004), (0.03, 0.17, 0.006), (0.05, 0.22, -0.05), (0.05, 0.225, -0.3)], 0.0032, M["黑衣架"]))
    return on(p, o)


@part("貼在牆上的紙（留白）")
def wallpaper(p, S, M):
    import furniture
    (x, y, z), (w, _, h) = p["at"], p["size"]
    i = [q for q in S["parts"] if q["name"] == p["name"]].index(p)
    g = furniture.pinned(w, h, ("表格", "課本")[i % 2], 5 + i, pins=False, tape=True)
    return [put(o, (x, y, z), 0, (0, (1.6, -2.4)[i % 2])) for o in g]


@part("撕掉海報的痕跡")
def ghost(p, S, M):
    """以前貼過海報：那一塊牆比較白，四個角還有膠帶"""
    (x, y, z), (w, _, h) = p["at"], p["size"]
    pale = surface("比較白的牆", "#e6dfcf", rough=(0.62, 0.85), alpha=lambda N, v: N.ramp(N.noise(v, 9, 3, 0.6), 0.25, 0.75, 0.32, 0.5))
    t = surface("舊膠帶", "#a8946a", rough=(0.35, 0.55), dirt=0.4, alpha=lambda N, v: N.ramp(N.noise(v, 70, 4, 0.7), 0.35, 0.6, 0.35, 0.95))
    o = [box("海報痕", (x, y + 0.0004, z), (w, 0.0006, h), pale, r=0)]
    for sx, sz, a, L in ((-1, 1, 38, 0.05), (1, 1, -44, 0.036), (-1, -1, -47, 0.042), (1, -1, 40, 0.022)):
        o.append(box("舊膠帶", (x + sx * (w / 2 - 0.006), y - 0.0004, z + sz * (h / 2 - 0.004)), (L, 0.0006, 0.019), t, r=0, tilt=(0, a)))
    return o


@part("安全帽")
def helmet(p, S, M):
    import traces
    return on(p, traces.helmet("#4a5058", "#2b3036", 2))


@part("化妝箱")
def traincase(p, S, M):
    """跑現場那種鋁邊化妝箱：黑面、鋁條、包角、提把、兩個扣。蓋著"""
    w, d, h = p["size"]
    al, bk = hall_m("鍍鉻"), surface("化妝箱面", "#1d1d20", "Plastic012A", 0.12, detail=0.4, rough=(0.4, 0.58), bump=0.0003, dirt=0.15, scratch=("Scratches002", 0.5, 0.4), smudge=("Fingerprints006", 0.4, 0.25))
    s_ = surface("鋁邊", "#a9aaa8", rough=(0.28, 0.42), metal=1, scratch=("Scratches002", 0.3, 0.4), dirt=0.2)
    o = [box("化妝箱", (0, 0, h / 2), (w - 0.006, d - 0.006, h - 0.004), bk, r=0.003)]
    cut = h * 0.62
    for z in (0.006, cut - 0.004, cut + 0.005, h - 0.006):
        o += [box("鋁邊", (sx * (w / 2 - 0.003), 0, z), (0.008, d, 0.009), s_, r=0.0015) for sx in (-1, 1)] + [box("鋁邊", (0, sy * (d / 2 - 0.003), z), (w, 0.008, 0.009), s_, r=0.0015) for sy in (-1, 1)]
    o += [box("鋁邊", (sx * (w / 2 - 0.004), sy * (d / 2 - 0.004), h / 2), (0.011, 0.011, h - 0.004), s_, r=0.0018) for sx in (-1, 1) for sy in (-1, 1)]
    for y in (-0.07, 0.07):                                     # 扣在正面（朝 +x）
        o += [slab("化妝箱扣", (w / 2 + 0.002, y, cut + 0.006), (0.005, 0.026, 0.036), al, 0.003, 0.001, face="x"), slab("化妝箱扣", (w / 2 + 0.005, y, cut - 0.012), (0.004, 0.02, 0.022), al, 0.003, 0.001, face="x")]
    o += [tube("化妝箱提把", [(0, -0.055, h - 0.002), (0, -0.054, h + 0.012), (0.004, -0.04, h + 0.021), (0.004, 0.04, h + 0.021), (0, 0.054, h + 0.012), (0, 0.055, h - 0.002)], 0.006, bk)]
    return on(p, o)


@part("面紙盒")
def tissues(p, S, M):
    import desk
    return on(p, desk.tissue("#7f9389", True, 3))


@part("紙杯")
def cup(p, S, M):
    import desk
    return on(p, desk.papercup(0.35, 2))


@part("化妝台下的延長線")
def strip(p, S, M):
    import desk
    return on(p, desk.sock_strip(0.32, 5, (0, 2, 3), 4))
