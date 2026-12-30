"""店面篇：連鎖咖啡店。一字型吧台、糕點櫃、長桌、靠牆皮長椅、皮椅角落、窗邊吧台，加一間很小的員工休息室。
尺寸和位置都從 specs/sets.js 來，這裡只決定長什麼樣。沒有店名、沒有商標、沒有招牌色，菜單和招牌都留白，字後製再貼。"""
import math
import random

import numpy as np

import bank
import clutter as cl
import common
import desk
import furniture as fu
import goods
import kit
import office
import officeware as ow
import parcel
import rooms
import things
import traces
from bank import brushed, extrude
from common import spot
from goods import card, disc, fuse, inked, litscreen, on, patch, rgb, screen_art, soften, solid
from kit import box, group, kelvin, lathe, loft, new, put, rod, slab, surface, tube
from officeware import cushion, stand
from rooms import lit, place, stamp
from things import M, TAU, Wave, plastic, sheet

DO = {"SET51": {}}


def part(*names):
    def w(f):
        for n in names:
            DO["SET51"][n] = f
        return f
    return w


# ---------- 材質 ----------
def walnut(up=True):
    """深色木頭：吧台前板、畫框、層板"""
    return surface("咖啡店胡桃木" + ("直" if up else ""), "#54392a", "oak_veneer_01", 1.0, keep=0.1, detail=0.95, rough=(0.3, 0.48), bump=0.0001, dirt=0.18, low=0.4, smudge=("Fingerprints006", 0.7, 0.35), scratch=("Scratches002" if up else "SurfaceImperfections005", 0.8, 0.3), turn=(math.pi / 2, 0, 0) if up else 0.0)


def oak(up=False):
    """桌面、椅子的木頭：擦過很多次，亮亮霧霧不均勻"""
    return surface("咖啡店橡木" + ("直" if up else ""), "#8b6643", "oak_veneer_01", 0.9, keep=0.2, detail=0.9, rough=(0.26, 0.46), bump=0.0001, dirt=0.2, low=0.2, smudge=("SurfaceImperfections016", 0.7, 0.4), scratch=("Scratches002" if up else "SurfaceImperfections005", 0.6, 0.35), turn=(math.pi / 2, 0, 0) if up else 0.0)


def stone():
    """吧台檯面：深色石頭"""
    return surface("咖啡店檯面石", "#4b4640", "Granite002A", 0.45, detail=0.35, rough=(0.1, 0.26), dirt=0.14, smudge=("SurfaceImperfections016", 0.8, 0.35))


def black():
    return M("黑烤漆")


def hide():
    """皮：坐久了有點亮、邊邊磨淺"""
    return ow.leather("#5c3d29")


# ---------- 外殼 ----------
def staffdoor(w, h, leaf):
    """員工休息室的門：刷深灰、下面一塊不鏽鋼踢板、一塊空白門牌"""
    m = surface("休息室門漆", "#4a4a45", "Plastic012A", 0.14, detail=0.25, rough=(0.34, 0.5), bump=0.00012, dirt=0.25, low=0.4, smudge=("Fingerprints006", 0.6, 0.4), scratch=("Scratches002", 0.6, 0.4))
    out = [box("休息室的門", (w / 2, 0, h / 2), (w, 0.038, h), m, r=0.002)]
    for s in (-1, 1):
        out += office.lever(w - 0.065, 1.0, s) + [box("踢板", (w / 2, s * 0.0196, 0.13), (w - 0.06, 0.0012, 0.2), brushed(), r=0.0003), slab("門牌（留白）", (w / 2, s * 0.0205, 1.52), (0.2, 0.003, 0.075), surface("門牌", "#b9b5a9", rough=(0.35, 0.5), dirt=0.2), 0.006, 0.0008, face="y")]
    out += [rod("鉸鏈", (0.0, 0.022, z - 0.05), (0.0, 0.022, z + 0.05), 0.0068, brushed(), 14) for z in (0.25, h / 2, h - 0.25)]
    return [group("休息室的門", solid(out))]


def cafe_shell(S):
    wall = rooms.paint("咖啡店牆", "#8d8270", dirt=0.1, scuff=0.35, bump=0.0022)
    dark = rooms.paint("咖啡店深牆", "#3d3b37", dirt=0.28, scuff=0.45, stain="#5a5348")
    brick = rooms.tiles("咖啡店文化磚", "#84705f", 0.215, 0.065, gap=0.01, grout="#8f8678", vary=0.2, rough=(0.62, 0.86), tilt=0.02, shift=0.5, dirt=0.35, odd=("#5f4a3d", 0.2), bump=0.004)
    white = rooms.tiles("吧台白磚", "#bfb9aa", 0.2, 0.075, gap=0.003, grout="#77726a", vary=0.05, rough=(0.05, 0.15), tilt=0.014, shift=0.5, dirt=0.2, bump=0.0012)
    back = rooms.paint("休息室牆", "#bdb9ac", dirt=0.4, scuff=0.6, drip=0.08)
    face = rooms.tiles("咖啡店門面石", "#4d4943", 0.6, 0.3, gap=0.004, grout="#302d29", vary=0.07, rough=(0.16, 0.32), dirt=0.35, drip=0.3, face=("Granite001A", 0.8, 0.6))
    alu = surface("門面鋁框", "#26272a", rough=(0.32, 0.48), metal=0.4, dirt=0.3, smudge=("Fingerprints006", 0.6, 0.35), scratch=("Scratches002", 0.5, 0.3))
    gl = rooms.glass("門面玻璃", 0.035)
    fr = surface("休息室門框漆", "#3f3e3a", rough=(0.36, 0.5), dirt=0.3, low=0.4)

    def walls(w):
        return {"店面": (dark, face, alu), "左邊的牆": (wall, face, None), "右邊的牆": (face, brick, None), "吧台後面的牆": (face, white, None), "休息室前面的牆": (back, dark, None), "休息室旁邊的牆": (white, back, fr)}[w["name"]]

    def hole(w, h):
        n = h.get("name") or ""
        if n == "玻璃門框":
            return dict(frame=dict(mat=alu, wide=0.045, deep=0.1), portal=(0.1, (0, 1, 0)))
        if n == "休息室門框":
            return dict(frame=dict(mat=fr, wide=0.05, deep=0.135))
        return dict(make=lambda flat, line, t, h: bank.shopglass(flat, line, t, h, alu, gl, band=False), portal=(0.1, (0, 1, 0)))
    plank = surface("咖啡店木地板", "#6c5d4e", "laminate_floor_02", 1.7, keep=0.08, detail=1.0, rough=(0.24, 0.46), bump=0.0005, dirt=0.3, smudge=("SurfaceImperfections016", 1.3, 0.4), scratch=("Scratches002", 1.1, 0.4))
    out = rooms.shell(S, dict(
        floor={"seat": plank, "bar": rooms.tiles("吧台地磚", "#5d574e", 0.2, 0.2, gap=0.005, grout="#36322c", vary=0.1, rough=(0.3, 0.55), dirt=0.6, bump=0.0012), "staff": rooms.tiles("休息室地磚", "#8e887a", 0.3, 0.3, gap=0.003, grout="#5f594e", vary=0.06, rough=(0.25, 0.5), dirt=0.6, bump=0.0009),
               "walk": rooms.tiles("人行道磚", "#7d6a5c", 0.2, 0.1, gap=0.005, grout="#514a40", vary=0.16, rough=(0.6, 0.85), shift=0.5, dirt=0.65, stain="#40382e", bump=0.002, odd=("#6d6a63", 0.12))},
        ceil={"seat": rooms.paint("咖啡店天花板", "#2f2d2a", dirt=0.08, scuff=0), "bar": rooms.paint("咖啡店天花板", "#2f2d2a"), "staff": rooms.boards("輕鋼架天花板")},
        wall=walls, hole=hole, doors={"玻璃門": bank.glassdoor, "左邊的玻璃門": bank.glassdoor, "右邊的玻璃門": bank.glassdoor, "休息室的門": staffdoor}, stretch={"walk": ((-20, 20), (-3.4, -0.12))}))
    q = lambda n, P, m: new(n, P, [(0, 1, 2, 3)], m)
    out += [box("樓板", (0, 4.1, -0.06), (9.2, 8.6, 0.1), surface("樓板", "#3f3d39", rough=(0.8, 1.0)), r=0), box("門檻石", (0, -0.06, -0.0045), (9.04, 0.128, 0.01), surface("門檻石", "#55514a", "Granite001A", 0.5, rough=(0.2, 0.4), dirt=0.4), r=0.001)]
    # 休息室是白牆；吧台那一段右邊的牆是白磚
    out += [q("休息室牆", [(-4.399, 5.92, 0), (-4.399, 8.2, 0), (-4.399, 8.2, 2.5), (-4.399, 5.92, 2.5)], back), q("休息室牆", [(-4.4, 8.199, 0), (-2.52, 8.199, 0), (-2.52, 8.199, 2.5), (-4.4, 8.199, 2.5)][::-1], back), q("吧台白磚牆", [(4.399, 5.52, 0), (4.399, 8.2, 0), (4.399, 8.2, 3.1), (4.399, 5.52, 3.1)][::-1], white)]
    # 踢腳、牆板
    sk, w = surface("咖啡店踢腳", "#2d2b28", rough=(0.4, 0.6), dirt=0.4), walnut()
    out += [box("踢腳", (4.394, 2.76, 0.05), (0.012, 5.52, 0.1), sk, r=0.002), box("踢腳", (-3.4, 5.794, 0.05), (2.0, 0.012, 0.1), sk, r=0.002), box("踢腳", (-2.394, 7.7, 0.05), (0.012, 1.0, 0.1), sk, r=0.002)]
    out += [box("牆板", (-4.391, 0.29 * (i + 0.5), 0.61), (0.018, 0.286, 1.2), w, r=0.0015) for i in range(20)] + [box("牆板頂", (-4.386, 2.9, 1.222), (0.034, 5.8, 0.03), w, r=0.003), box("牆板底", (-4.386, 2.9, 0.04), (0.03, 5.8, 0.08), sk, r=0.002)]
    # 門面上半截和左右鄰居
    out += [box("門面上面", (0, -0.08, 7.6), (9.04, 0.16, 9.0), face, r=0)] + [box("隔壁的牆", (s * 9.6, -0.1, 6.0), (10.1, 0.2, 12.0), rooms.tiles("隔壁外牆磚", "#8f8272", 0.2, 0.2, gap=0.004, grout="#5f584d", vary=0.09, rough=(0.25, 0.45), dirt=0.5, drip=0.4), r=0) for s in (-1, 1)]
    return out


DO["SET51"]["不用做"] = ("對面的店面（留白）", "對面的招牌（留白）", "對面的樓上", "行道樹的樹幹", "行道樹的葉子", "排班螢幕的畫面（留白）")


@part("外面")
def street(S):
    """人行道、行道樹、馬路、對面一排店面、路燈"""
    out = []
    road = surface("柏油", "#4b4b4a", "Asphalt031", 2.2, keep=0.3, detail=1.0, rough=(0.75, 0.95), bump=0.003, dirt=0.45)
    out.append(new("馬路", [(-40, -15.4, -0.12), (40, -15.4, -0.12), (40, -3.4, -0.12), (-40, -3.4, -0.12)], [(0, 1, 2, 3)], road))
    curb, wh = surface("路緣石", "#8d897e", rough=(0.7, 0.9), dirt=0.55), surface("標線", "#b7b4a8", rough=(0.6, 0.8), dirt=0.5)
    out += [box("路緣石", (0, y, -0.06), (80, 0.14, 0.122), curb, r=0.012) for y in (-3.42, -15.15)]
    out += [box("停車格", (x, -4.62, -0.1192), (0.06, 1.95, 0.0016), wh, r=0) for x in np.arange(-2.82, 3.2, 0.84)] + [box("停車格", (0.12, -5.62, -0.1191), (5.94, 0.06, 0.0016), wh, r=0)]
    out += [box("雙黃線", (0, -9.2 + s * 0.12, -0.1192), (80, 0.1, 0.0016), surface("黃標線", "#a8873f", rough=(0.6, 0.8), dirt=0.45), r=0) for s in (-1, 1)]
    pit = surface("樹穴的土", "#3c3126", rough=(0.9, 1.0), dirt=0.4, grain=4.0)
    for i, x in enumerate((-3.4, 1.2, 5.8, -8.0)):
        out += rooms.tree((x, -2.6, 4.5), (2.9, 2.6, 2.6), 21 + i, 4200, 0.075, trunk=False) + trunk((x, -2.6), 31 + i) + [box("樹穴", (x, -2.6, 0.003), (0.9, 0.9, 0.012), pit, r=0.004)] + [box("樹穴邊", (x + a * 0.47, -2.6 + b * 0.47, 0.012), (0.06 if a else 1.0, 0.06 if b else 0.879, 0.03), curb, r=0.004) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    far, x = [], -20.2
    for i, (w, f, c) in enumerate(((4.4, 4, "#8d8577"), (4.6, 3, "#7f7468"), (4.4, 5, "#96897a"), (4.6, 4, "#83857f"), (4.2, 3, "#a0988a"), (4.8, 4, "#7a6f66"), (4.4, 3, "#91887b"), (4.6, 5, "#86796c"), (4.4, 4, "#8f8c82"))):
        far += bank.shophouse(x + w / 2, w - 0.04, f, c, i + 22)
        x += w
    for i, (sx, c, h) in enumerate(((-8.8, "#7d8284", None), (-7.9, "#1f2124", None), (-3.9, "#23323f", None), (-2.9, "#a8a498", "#4a4f55"), (2.4, "#6b1f1c", None), (6.2, "#1f2124", None), (7.1, "#8a8d8b", None))):
        far += stamp(("機車", c, h), lambda: bank.scooter(c, i + 1, h), (sx, -13.6, -0.12), 180 + (i * 7) % 9 - 4, tilt=(0, (i * 5) % 5 - 2))
    pole = surface("電線桿", "#7d7a72", rough=(0.7, 0.9), dirt=0.5)
    for px in (-5.6, 4.4):
        far += [tube("路燈桿", [(px, -14.5, 0), (px, -14.5, 6.6), (px, -13.6, 7.4), (px, -12.4, 7.6)], 0.05, M("鐵灰")), slab("路燈", (px, -12.2, 7.58), (0.2, 0.55, 0.09), M("鐵灰"), 0.05, 0.01), new("路燈的光", [(px - 0.08, -12.42, 7.528), (px + 0.08, -12.42, 7.528), (px + 0.08, -11.98, 7.528), (px - 0.08, -11.98, 7.528)], [(3, 2, 1, 0)], lit("路燈的光", kelvin(3400), {"L2": 60.0, "L3": 300.0}))]
    for o in far:
        o.location.y += 0.3
    out += [tube("路燈桿", [(-6.2, -3.0, 0), (-6.2, -3.0, 6.4), (-6.2, -3.8, 7.2), (-6.2, -4.8, 7.4)], 0.05, M("鐵灰")), slab("路燈", (-6.2, -5.0, 7.38), (0.2, 0.55, 0.09), M("鐵灰"), 0.05, 0.01), new("路燈的光", [(-6.28, -5.22, 7.328), (-6.12, -5.22, 7.328), (-6.12, -4.78, 7.328), (-6.28, -4.78, 7.328)], [(3, 2, 1, 0)], lit("路燈的光", kelvin(3400), {"L2": 60.0, "L3": 300.0}))]
    return out + far


def trunk(at, seed):
    """行道樹的樹幹：細細的、有點歪，旁邊三根木樁撐著，用橡皮帶綁起來"""
    x, y = at
    g, a = random.Random(seed), Wave(seed, lo=1, hi=6)
    bark, w = surface("行道樹皮", "#4d4338", "concrete_floor_worn_001", 0.35, keep=0.2, detail=1.0, rough=(0.85, 1.0), bump=0.006, dirt=0.5, grain=3.0), surface("樹的木樁", "#7b6750", "oak_veneer_01", 0.5, rough=(0.75, 0.95), dirt=0.45)
    bx, by, rings = g.uniform(-0.1, 0.1), g.uniform(-0.06, 0.06), []
    for z in np.linspace(-0.05, 4.7, 24):
        t = z / 4.7
        r = (0.088 - 0.045 * t) * (1 + 0.5 * math.exp(-max(z, 0) * 9))
        rings.append([(x + bx * math.sin(t * 3.0) + r * (1 + 0.1 * a(q / TAU + t)) * math.cos(q), y + by * math.sin(t * 2.4) + r * (1 + 0.1 * a(q / TAU + 0.4 + t)) * math.sin(q), z) for q in np.linspace(0, TAU, 22, endpoint=False)])
    out = [loft("樹幹", rings, bark)]
    for i in range(5):                                             # 往上分的樹枝，伸進葉子裡
        q = TAU * i / 5 + g.random()
        out.append(rod("樹枝", (x + bx * 0.6, y, 3.0 + 0.24 * i), (x + 0.95 * math.cos(q), y + 0.85 * math.sin(q), 4.3 + 0.2 * i), 0.034, bark, 12, r2=0.014))
    for i in range(3):
        q = TAU * i / 3 + 0.5
        out.append(rod("樹的木樁", (x + 0.36 * math.cos(q), y + 0.36 * math.sin(q), 0), (x + 0.075 * math.cos(q), y + 0.075 * math.sin(q), 1.52), 0.024, w, 14))
    return out + [lathe("綁樹的帶子", [(0.1, 1.34), (0.128, 1.345), (0.124, 1.4), (0.1, 1.405)], (x + bx * 0.25, y, 0), M("橡膠黑"), 28)]


@part("機車")
def scooters(p, at, turn, k):
    return bank.scooters(p, at, turn, (k * 3 + 2) % 7)


@part("門口招牌（留白）")
def fascia(p, at, turn, k):
    """門口上面一整條黑鐵板，中間一塊白的發光字板留給字"""
    (x, y, z), (w, d, h) = at, p["size"]
    m = surface("招牌黑鐵板", "#232322", "Plastic012A", 0.14, detail=0.25, rough=(0.36, 0.5), bump=0.00012, dirt=0.35)
    out = [box("招牌底板", (x - w / 2 + w / 6 * (i + 0.5), y, z), (w / 6 - 0.004, d, h), m, r=0.003) for i in range(6)]
    out += [slab("招牌字板（留白）", (x, y - d / 2 - 0.02, z), (1.9, 0.04, 0.2), lit("招牌字板", (1.0, 0.95, 0.88), {"L1": 0.5, "L2": 5.0, "L3": 0.35}), 0.02, 0.004, face="y")]
    return out


@part("A字立牌（留白）")
def aframe(p, at, turn, k):
    """人行道上的 A 字立牌：木框、黑板面，空白"""
    def f():
        w, b, out = oak(True), board_mat(), []
        for s in (-1, 1):
            o = [box("立牌框", (x * 0.255, 0, 0.5), (0.045, 0.024, 1.0), w, r=0.003) for x in (-1, 1)] + [box("立牌框", (0, 0, z), (0.465, 0.022, 0.05), w, r=0.003) for z in (0.13, 0.975)] + [box("立牌面（留白）", (0, 0, 0.552), (0.466, 0.012, 0.8), b, r=0)]
            out.append(put(group("立牌", o), (0, 0.02 + s * 0.17, 0), 0, (-s * -9.5 * -1, 0)))
        return [group("A字立牌（留白）", out + [rod("立牌鏈", (x * 0.24, -0.09, 0.42), (x * 0.24, 0.13, 0.42), 0.003, M("舊鍍鉻"), 8) for x in (-1, 1)])]
    return stamp("A字立牌", f, at, turn)


def board_mat():
    """黑板：擦過很多次，留著白白的粉筆灰"""
    def chalk(N, v, c):
        n = N.ramp(N.noise(v, 2.4, 5, 0.7, 1.4), 0.4, 0.75)
        s = N.pic(v, kit.image("Smear004", "Roughness"), 0.8, 0.31, 0.5)
        return N.mix(N.math("ADD", N.math("MULTIPLY", n, 0.05), N.math("MULTIPLY", s, 0.07)), c, (0.6, 0.58, 0.54))
    return surface("粉筆黑板", "#2b2c2a", rough=(0.55, 0.75), dirt=0.2, extra=chalk)


# ---------- 吧台 ----------
def slats(name, w, z0, z1, y, step=0.032, deep=0.011):
    """直條的木頭格柵，一根一根半圓的。面朝 -y"""
    n = int(round(w / step))

    def f(u, v):
        x = u * n
        return (u - 0.5) * w, y - deep * math.sqrt(max(0.0, 1 - (2 * (x % 1.0) - 1) ** 2)) * (0.0 if u in (0.0, 1.0) else 1), z0 + (z1 - z0) * v
    return sheet(name, f, n * 8, 1, walnut(), uv=lambda u, v: (u, v))


def barbody(w, high, ledge):
    """吧台的一段：木格柵前板、石頭檯面、黑色踢腳；店員那面是不鏽鋼冰箱門和開放層架"""
    st, dk, k = brushed(), surface("吧台裡面", "#3b3a37", rough=(0.45, 0.65), dirt=0.35), surface("吧台踢腳", "#1f1e1d", rough=(0.4, 0.6), dirt=0.5)
    out = [slats("木格柵", w - 0.004, 0.085, high - 0.004, -0.309), box("吧台前板", (0, -0.293, high / 2 + 0.03), (w, 0.03, high - 0.07), walnut(), r=0.001), box("吧台踢腳", (0, -0.268, 0.042), (w - 0.02, 0.02, 0.084), k, r=0.001)]
    out += [box("吧台檯面", (0, 0.035 if ledge else 0, 0.9), (w, 0.63 if ledge else 0.7, 0.04), stone(), r=0.004)]
    if ledge:
        out += [box("取餐檯", (0, -0.25, 1.0), (w + 0.004, 0.2, 0.04), oak(), r=0.005), box("取餐檯後板", (0, -0.166, 0.95), (w, 0.012, 0.06), walnut(False), r=0.001)]
    out += [box("吧台側板", (s * (w / 2 - 0.009), 0.02, 0.48), (0.018, 0.58, 0.79), dk, r=0.001) for s in (-1, 1)] + [box("吧台底", (0, 0.03, 0.1), (w - 0.036, 0.55, 0.02), dk, r=0), box("吧台後踢腳", (0, 0.24, 0.045), (w - 0.04, 0.02, 0.09), k, r=0)]
    n = max(2, int(w / 0.62))
    cw = (w - 0.036) / n
    for i in range(n):                                              # 店員那面：冰箱門、一格開放的
        x = -w / 2 + 0.018 + cw * (i + 0.5)
        out.append(box("吧台隔板", (x + cw / 2, 0.03, 0.49), (0.014, 0.55, 0.76), dk, r=0))
        if i % 3 == 1:
            out += [box("吧台層板", (x, 0.03, 0.47), (cw - 0.014, 0.52, 0.016), dk, r=0.001)]
        else:
            out += [slab("冰箱門", (x, 0.312, 0.49), (cw - 0.012, 0.026, 0.74), st, 0.006, 0.003, face="y"), box("冰箱門把", (x, 0.332, 0.83), (cw - 0.1, 0.016, 0.022), M("鐵灰"), r=0.004), box("冰箱門膠條", (x, 0.298, 0.49), (cw - 0.02, 0.004, 0.752), M("橡膠黑"), r=0)]
    return out


@part("咖啡吧檯")
def coffeebar(p, at, turn, k):
    out = stamp("咖啡吧檯", lambda: [group("咖啡吧檯", solid(barbody(2.65, 0.98, True)))], at, turn)
    q = lambda x, y, z: spot(at, turn, x, y, z)
    # 開放那格：一疊杯子、紙袋
    for i, x in enumerate((-0.86, -0.75, 0.44, 0.56, 0.68)):
        out += stamp(("杯子疊", 0.26), lambda: cupstack(0.26), q(x - 0.05, 0.12, 0.11 if i % 2 else 0.479), i * 50)
    # 檯面上：奶泡鋼杯、小量杯、夾子、滴到的牛奶
    out += [o for i, (x, y, t) in enumerate(((0.36, 0.14, 200), (0.44, 0.02, 160), (-0.12, 0.2, 90))) for o in stamp("奶泡鋼杯", jug, q(x, y, 0.9205), t)]
    out += stamp("粉渣盒", knockbox, q(-0.02, 0.12, 0.9205), 4)
    return out


@part("點餐櫃檯")
def orderbar(p, at, turn, k):
    out = stamp("點餐櫃檯", lambda: [group("點餐櫃檯", solid(barbody(1.8, 0.88, False)))], at, turn)
    q = lambda x, y, z: spot(at, turn, x, y, z)
    out += [o for i in range(2) for o in stamp(("紙袋疊", i), lambda: bagstack(8 + 3 * i, i), q(-0.13 + 0.2 * i, 0.1, 0.111 if i else 0.48), 4 - 9 * i)]
    return out


def bagstack(n=9, seed=1):
    """一疊還沒打開的牛皮紙袋"""
    g, m = random.Random(seed), goods.kraft()
    return [group("紙袋疊", [put(box("紙袋疊", (0, 0, 0), (0.2, 0.31, 0.0032), m, r=0.0004), (g.uniform(-0.004, 0.004), g.uniform(-0.005, 0.005), 0.0018 + 0.0036 * i), g.uniform(-1.5, 1.5)) for i in range(n)])]


def jug(h=0.115, r=0.045):
    """打奶泡的鋼杯：尖尖的嘴、一個把手"""
    st = surface("鋼杯", "#a5a6a7", rough=(0.16, 0.32), metal=1, dirt=0.15, smudge=("Fingerprints003", 0.15, 0.3))
    n = 44

    def ring(z, a, lip):
        out = []
        for q in np.linspace(0, TAU, n, endpoint=False):
            e = max(0.0, math.cos(q + math.pi / 2)) ** 14 * lip      # 嘴在 -y
            out.append(((a + e) * math.cos(q), (a + e) * math.sin(q), z + e * 0.25))
        return out
    rows = [ring(0.0, r * 0.9, 0), ring(0.003, r, 0), ring(h * 0.45, r * 1.02, 0), ring(h * 0.72, r * 0.86, 0.004), ring(h * 0.97, r * 0.9, 0.016), ring(h, r * 0.91, 0.018), ring(h * 0.97, r * 0.88, 0.015), ring(h * 0.6, r * 0.86, 0.0), ring(0.006, r * 0.95, 0)]
    out = [loft("奶泡鋼杯", rows, st, sharp=60), lathe("鋼杯裡的牛奶", [(r * 0.86, h * 0.5), (0, h * 0.5)], (0, 0, 0), surface("牛奶", "#d8d0c0", rough=(0.2, 0.35)), 36), tube("鋼杯把手", [(0, r * 0.86, h * 0.9), (0, r * 1.55, h * 0.88), (0, r * 1.75, h * 0.6), (0, r * 1.5, h * 0.25), (0, r * 0.98, h * 0.18)], 0.0036, st)]
    return [group("奶泡鋼杯", solid(out))]


def knockbox():
    """敲咖啡渣的盒子"""
    b, g = M("黑塑膠"), surface("咖啡渣", "#1d120b", rough=(0.8, 1.0), grain=5.0)
    out = traces.pan("粉渣盒", 0.15, 0.13, 0.1, 0.03, b, b, 0.004) + [rod("敲渣橫桿", (-0.07, 0, 0.09), (0.07, 0, 0.09), 0.009, M("橡膠黑"), 18), slab("咖啡渣", (0, 0, 0.056), (0.138, 0.118, 0.01), g, 0.03, 0.003)]
    return [group("粉渣盒", solid(out))]


@part("後吧檯")
def backbar(p, at, turn, k):
    """靠牆的不鏽鋼工作檯：水槽那格挖空，下面是櫃門和冰箱門，檯面後緣往上摺一截"""
    def f():
        st, dk, k_, w = brushed(), surface("吧台裡面", "#3b3a37", rough=(0.45, 0.65), dirt=0.35), surface("吧台踢腳", "#1f1e1d", rough=(0.4, 0.6), dirt=0.5), walnut()
        a, b, c, d = 0.29 - 0.21, 0.29 + 0.21, -0.02 - 0.16, -0.02 + 0.16      # 水槽的洞
        out = [box("後吧檯檯面", ((-3.12 + a) / 2, 0, 0.88), (a + 3.12, 0.65, 0.04), st, r=0.003), box("後吧檯檯面", ((3.12 + b) / 2, 0, 0.88), (3.12 - b, 0.65, 0.04), st, r=0.003), box("後吧檯檯面", (0.29, (-0.325 + c) / 2, 0.88), (b - a, c + 0.325, 0.04), st, r=0.003), box("後吧檯檯面", (0.29, (0.325 + d) / 2, 0.88), (b - a, 0.325 - d, 0.04), st, r=0.003)]
        out += [box("後吧檯擋水", (0, 0.318, 0.94), (6.24, 0.012, 0.1), st, r=0.002), box("後吧檯櫃身", (0, 0.03, 0.475), (6.2, 0.56, 0.77), dk, r=0), box("後吧檯踢腳", (0, -0.2, 0.045), (6.2, 0.02, 0.09), k_, r=0)]
        for i in range(7):
            x = -2.7 + 0.9 * i
            if i in (1, 5, 6):                                    # 冰箱門
                out += [slab("冰箱門", (x + s * 0.222, -0.266, 0.47), (0.436, 0.028, 0.74), st, 0.008, 0.003, face="y") for s in (-1, 1)] + [box("冰箱門把", (x + s * 0.05, -0.288, 0.6), (0.022, 0.018, 0.3), M("鐵灰"), r=0.004) for s in (-1, 1)]
            else:
                out += [box("後吧檯櫃門", (x + s * 0.222, -0.263, 0.47), (0.438, 0.02, 0.744), w, r=0.0015) for s in (-1, 1)] + [rod("櫃門把", (x + s * 0.03, -0.29, 0.6), (x + s * 0.03, -0.29, 0.76), 0.005, black(), 12) for s in (-1, 1)] + [rod("櫃門把", (x + s * 0.03, -0.272, z), (x + s * 0.03, -0.29, z), 0.004, black(), 10) for s in (-1, 1) for z in (0.62, 0.74)]
        out += [put(o, (0.29, -0.02, 0.73)) for o in traces.pan("水槽", 0.42, 0.32, 0.168, 0.05, st, st, 0.002)] + [lathe("水槽落水頭", [(0.036, 0.7375), (0.03, 0.7378), (0.026, 0.735), (0, 0.735)], (0.29, -0.02, 0), M("鍍鉻"), 28)]
        return [group("後吧檯", solid(out))]
    return stamp("後吧檯", f, at, turn)


@part("水槽")
def faucet(p, at, turn, k):
    """高高彎下來的水龍頭，旁邊一罐洗碗精、一塊海綿"""
    def f():
        c = M("鍍鉻")
        return [group("吧台水龍頭", solid([lathe("水龍頭座", [(0, 0), (0.026, 0), (0.026, 0.006), (0.017, 0.012), (0.016, 0.075), (0, 0.075)], (0, 0.215, 0), c, 28), tube("水龍頭", [(0, 0.215, 0.07), (0, 0.215, 0.27), (0, 0.18, 0.335), (0, 0.11, 0.345), (0, 0.055, 0.3), (0, 0.05, 0.245)], 0.0115, c), rod("水龍頭嘴", (0, 0.05, 0.25), (0, 0.05, 0.215), 0.0145, c, 20), rod("水龍頭把手", (0.014, 0.215, 0.05), (0.075, 0.2, 0.078), 0.006, c, 14)]))]
    q = lambda x, y: spot(at, turn, x, y, 0.0005)
    return stamp("吧台水龍頭", f, at, turn) + stamp("洗碗精", lambda: things.pump("#7a8f5a", 0.19), q(0.3, 0.2), 20) + stamp("吧台海綿", lambda: things.sponge("#b7a13f"), q(-0.3, 0.17), 14)


@part("糕點櫃")
def pastrycase(p, at, turn, k):
    """玻璃糕點櫃：木格柵底座、三層、每層前緣一條燈，價格卡空白"""
    def f():
        b, st, gl = black(), brushed(), rooms.glass("糕點櫃玻璃", 0.05)
        out = [slats("木格柵", 1.396, 0.085, 0.43, -0.349), box("糕點櫃底座", (0, 0.01, 0.24), (1.4, 0.7, 0.4), walnut(), r=0.001), box("糕點櫃踢腳", (0, -0.31, 0.042), (1.38, 0.02, 0.084), surface("吧台踢腳", "#1f1e1d"), r=0.001), box("糕點櫃底盤", (0, 0, 0.468), (1.4, 0.72, 0.04), st, r=0.003)]
        out += [box("糕點櫃頂", (0, 0, 1.29), (1.4, 0.72, 0.04), b, r=0.003)] + [box("糕點櫃柱", (x * 0.691, y * 0.351, 0.88), (0.018, 0.018, 0.8), b, r=0.002) for x in (-1, 1) for y in (-1, 1)]
        out += [new("糕點櫃玻璃", [(-0.68, -0.352, 0.49), (0.68, -0.352, 0.49), (0.68, -0.352, 1.27), (-0.68, -0.352, 1.27)], [(0, 1, 2, 3)], gl)] + [new("糕點櫃玻璃", [(x * 0.691, -0.34, 0.49), (x * 0.691, 0.34, 0.49), (x * 0.691, 0.34, 1.27), (x * 0.691, -0.34, 1.27)], [(0, 1, 2, 3)], gl) for x in (-1, 1)]
        for z, y, d in ((0.74, 0.04, 0.5), (1.01, 0.08, 0.42)):    # 玻璃層板，前緣一條鋁條
            out += [box("糕點櫃層板", (0, y, z), (1.345, d, 0.008), gl, r=0), box("層板鋁條", (0, y - d / 2, z), (1.345, 0.012, 0.014), M("鋁"), r=0.001), box("層板撐桿", (0, y + d / 2, z - 0.008), (1.345, 0.012, 0.01), st, r=0.001)]
        out += [box("糕點櫃後門", (s * 0.34, 0.335 + 0.008 * s, 0.88), (0.69, 0.006, 0.78), surface("糕點櫃後門", "#8f9293", rough=(0.12, 0.25), metal=0.9, dirt=0.15), r=0) for s in (-1, 1)] + [box("後門把手", (s * 0.06, 0.35, 0.88), (0.02, 0.01, 0.14), b, r=0.002) for s in (-1, 1)]
        return [group("糕點櫃", solid(out))]
    out = stamp("糕點櫃", f, at, turn)
    g = lit("糕點櫃的燈", kelvin(3300), on(p, 13.0))
    out += [put(box("糕點櫃的燈", (0, 0, 0), (1.32, 0.009, 0.005), g, r=0), spot(at, turn, 0, y, z), turn) for y, z in ((-0.325, 1.2665), (-0.196, 0.7318), (-0.118, 1.0018))]
    # 櫃子上面：空白小立牌、一小盆植物
    return out + [put(o, spot(at, turn, -0.42, -0.12, 1.3105), turn + 6) for o in tentcard(0.1, 0.07, 3)] + place("potted_plant_04", spot(at, turn, 0.46, 0.06, 1.31), 70, 0.6)


def tentcard(w=0.1, h=0.07, seed=1, color="#cfcabd"):
    """摺成人字的空白小卡"""
    m = desk.paper(None, color, seed)
    return [new("小立牌（留白）", [(-w / 2, -0.018, 0), (w / 2, -0.018, 0), (w / 2, 0, h), (-w / 2, 0, h), (-w / 2, 0.018, 0), (w / 2, 0.018, 0)], [(0, 1, 2, 3), (3, 2, 5, 4)], m)]


# ---------- 麵包蛋糕 ----------
def crumb(name, a, b, c, scale=26, rough=(0.55, 0.8), bump=0.0016, coat=0.0, low=0.0, high=0.05):
    """烤過的麵包：高的地方烤得深、凹的地方淺，表面細細的坑。a 淺、b 深、c 斑點"""
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = rooms.blank_mat(name)
    v = N.add("ShaderNodeTexCoord").outputs["Object"]
    z = N.add("ShaderNodeSeparateXYZ")
    N.link(v, z.inputs[0])
    n = N.noise(v, scale, 5, 0.6, 0.6)
    up = N.ramp(N.math("ADD", z.outputs[2], N.math("MULTIPLY", N.math("SUBTRACT", N.noise(v, 14, 3), 0.5), 0.05)), low, high)
    col = N.mix(up, kit.lin(a), kit.lin(b))
    col = N.mix(N.math("MULTIPLY", N.ramp(n, 0.52, 0.7), 0.55), col, kit.lin(c))
    N.shade(col, N.ramp(n, 0.3, 0.7, *rough), height=n, bump=bump, coat=(coat, 0.2))
    return m


def croissant(seed=1):
    """可頌：彎彎的，一圈一圈的層次，兩頭尖"""
    m = crumb("可頌", "#b98546", "#7a4519", "#5a2f12", 40, (0.32, 0.5), 0.0008, 0.12, 0.0, 0.05)
    g, a = random.Random(seed), Wave(seed)
    rings, n = [], 26
    T = np.linspace(-1, 1, 92)
    for t in T:
        q, r = t * 1.12, 0.036 * max(0.0, 1 - abs(t) ** 2.4) ** 0.62 + 0.003
        s = (abs(t) * 4.6 + 0.35) % 1.0
        r *= 1.0 + 0.17 * (1 - s) ** 1.5 * (1 if abs(t) < 0.94 else 0)    # 一層壓一層
        cx, cy = 0.074 * math.sin(q), 0.074 * (1 - math.cos(q)) - 0.02
        dx, dy = math.sin(q), -math.cos(q)
        rings.append([(cx + dx * r * math.cos(w) * 1.06, cy + dy * r * math.cos(w) * 1.06, 0.03 * 0 + r * 0.86 + r * 0.92 * math.sin(w) * (1.0 if math.sin(w) > 0 else 0.82) + 0.0012 * a(t + w * 0.16)) for w in np.linspace(0, TAU, n, endpoint=False)])
    return [loft("可頌", rings, m, sharp=70)]


def muffin(c="#6d4527", chip="#24140c", seed=1):
    """瑪芬：紙杯、鼓起來裂開的頂、巧克力豆"""
    g, a, b = random.Random(seed), Wave(seed, lo=1, hi=4), Wave(seed + 3, lo=3, hi=9)
    top = crumb("瑪芬" + c, c, "#4a2c17", "#2e1a0e", 30, (0.6, 0.85), 0.003, 0, 0.05, 0.09)
    cup = surface("瑪芬紙杯", "#a8805a", "Paper001", 0.1, rough=(0.6, 0.8), dirt=0.2)
    pl = [[((0.027 + (0.036 - 0.027) * z / 0.045 + 0.0011 * (i % 2)) * math.cos(TAU * i / 60), (0.027 + (0.036 - 0.027) * z / 0.045 + 0.0011 * (i % 2)) * math.sin(TAU * i / 60), z) for i in range(60)] for z in (0, 0.045)]
    dome = sheet("瑪芬頂", lambda u, v: ((0.045 * math.sin(v * 1.75) * (1 + 0.05 * a(u) + 0.03 * b(u * 2 + v))) * math.cos(TAU * u), (0.045 * math.sin(v * 1.75) * (1 + 0.05 * a(u) + 0.03 * b(u * 2 + v))) * math.sin(TAU * u), 0.046 + 0.034 * math.cos(v * 1.75) * (1 + 0.06 * b(u + v * 2))), 48, 18, top)
    out = [loft("瑪芬杯", pl, cup, smooth=False), dome]
    for _ in range(11):
        q, r = g.uniform(0, TAU), 0.036 * math.sqrt(g.random())
        z = 0.046 + 0.034 * math.sqrt(max(0.05, 1 - (r / 0.045) ** 2))
        out.append(slab("巧克力豆", (r * math.cos(q), r * math.sin(q), z), (0.008, 0.007, 0.006), surface("巧克力豆", chip, rough=(0.3, 0.5)), 0.003, 0.002, turn=g.uniform(0, 180)))
    return [group("瑪芬", solid(out))]


def bagel(c="#b07a40", seed=1):
    """貝果"""
    m, a, b = crumb("貝果" + c, c, "#7f4b1f", "#c9a066", 18, (0.28, 0.42), 0.0006, 0.2, 0.0, 0.045), Wave(seed, lo=1, hi=3), Wave(seed + 2, lo=1, hi=4)
    return [sheet("貝果", lambda u, v: ((0.033 + 0.0215 * (1 + 0.06 * a(u)) * math.cos(TAU * v)) * math.cos(TAU * u), (0.033 + 0.0215 * (1 + 0.06 * a(u)) * math.cos(TAU * v)) * math.sin(TAU * u), 0.0185 + 0.0185 * math.sin(TAU * v) * (1 + 0.05 * b(u))), 48, 22, m)]


def cookie(c="#a87443", seed=1):
    """餅乾：裂紋、巧克力塊"""
    g, a = random.Random(seed), Wave(seed, lo=2, hi=7)
    m = crumb("餅乾" + c, c, "#8a5a2f", "#6d4422", 34, (0.65, 0.88), 0.0022, 0, 0.0, 0.018)
    out = [sheet("餅乾", lambda u, v: (0.043 * v * (1 + 0.03 * a(u)) * math.cos(TAU * u), 0.043 * v * (1 + 0.03 * a(u)) * math.sin(TAU * u), 0.012 * (1 - v ** 5) + 0.0014 * a(u * 2 + v * 1.5) * v), 44, 14, m)]
    for _ in range(9):
        q, r = g.uniform(0, TAU), 0.034 * math.sqrt(g.random())
        out.append(slab("巧克力塊", (r * math.cos(q), r * math.sin(q), 0.0115), (0.011, 0.009, 0.006), surface("巧克力豆", "#24140c", rough=(0.3, 0.5)), 0.003, 0.0015, turn=g.uniform(0, 180)))
    return [group("餅乾", solid(out))]


CAKE = (("#c9a56c", "#d9cdb4", "#e0d6c2"), ("#4a2b1c", "#d8cbb2", "#2c1810"), ("#c79a4d", "#c2a05f", "#a8742f"), ("#7f8a4a", "#d8d0b4", "#7a8646"))


def slice_(i=0, L=0.115, W=0.062, H=0.062):
    """切片蛋糕：一層蛋糕一層奶油，頂上抹一層，後面圓邊"""
    sp, cr, tp = CAKE[i % 4]
    s = crumb("蛋糕體" + sp, sp, sp, "#%02x%02x%02x" % tuple(int(v * 0.72 * 255) for v in rgb(sp)), 60, (0.7, 0.9), 0.0018)
    c, t = surface("奶油" + cr, cr, rough=(0.3, 0.5), soft=0.002), surface("蛋糕頂" + tp, tp, rough=(0.25, 0.45), soft=0.002, spots=0.2)
    A = math.atan2(W / 2, L)

    def wedge(name, z0, z1, m, e=0.0):
        P = [(0, e * 0.4)] + [(( -W / 2 + W * u) * (1 + e / W * 0), L * (1 + 0.0) * math.cos((u - 0.5) * 2 * A * 0.9) + e * 0) for u in np.linspace(0, 1, 9)]
        P = [(x, y - L * 0.55) for x, y in P]
        return loft(name, [[(x, y, z) for x, y in P] for z in (z0, z1)], m, smooth=False)
    out, z = [], 0.0
    for n in range(3):
        out.append(wedge("蛋糕體", z, z + H * 0.24, s))
        z += H * 0.24
        out.append(wedge("奶油", z, z + H * 0.055, c))
        z += H * 0.055
    out.append(wedge("蛋糕頂", z, z + H * 0.07, t))
    z += H * 0.07
    out += [lathe("奶油花", [(0, 0), (0.0095, 0), (0.0105, 0.003), (0.008, 0.008), (0.0035, 0.0135), (0, 0.016)], (0, L * 0.24, z), c, 14)] + ([slab("草莓", (0.001, L * 0.24, z + 0.018), (0.014, 0.014, 0.016), surface("草莓", "#8f2a22", rough=(0.2, 0.35), spots=0.3), 0.006, 0.005)] if i % 2 == 0 else [])
    return [group("切片蛋糕", solid(out))]


def sandwich(i=0):
    """三角形包裝的三明治：吐司、蛋、生菜、火腿，外面一層透明盒"""
    br, cr = crumb("吐司", "#d2bd96", "#d2bd96", "#b89b6d", 70, (0.75, 0.92), 0.0016), surface("吐司邊", "#8a5a30", rough=(0.7, 0.9), dirt=0.2)
    fill = [surface("夾餡" + c, c, rough=(0.45, 0.7), dirt=0.3) for c in (("#c9a63f", "#5f7f3a", "#b9736a"), ("#c9c0a4", "#6f8a3f", "#a8553f"))[i % 2]]
    L, T = 0.13, 0.062

    def tri(x0, x1, m, e=0.0):                                       # 斜邊朝 -y 直立
        P = [(-L / 2 + e, 0.0), (L / 2 - e, 0.0), (0, L / 2 - e)]
        return [loft("三明治", [[(a, x, b * 1.0 + 0.004) for a, b in P] for x in (x0, x1)], m, smooth=False)]
    out, y = [], -T / 2
    for t, m, e in ((0.011, br, 0), (0.005, fill[1], -0.002), (0.007, fill[0], 0.001), (0.011, br, 0), (0.005, fill[2], -0.001), (0.006, fill[1], -0.002), (0.011, br, 0)):
        out += tri(y, y + t, m, e)
        y += t
    P = [(-L / 2 - 0.006, 0.0), (L / 2 + 0.006, 0.0), (0, L / 2 + 0.008)]
    shell = loft("三明治盒", [[(a, x, b) for a, b in P] for x in (-T / 2 - 0.004, y + 0.006)], M("透明塑膠"), smooth=False)
    lab = box("三明治貼紙（留白）", (0, -T / 2 - 0.0048, 0.026), (0.052, 0.0006, 0.03), desk.paper(None, "#c9c2ae", 4), r=0)
    return [put(group("三明治", solid(out + [shell, lab])), (0, 0, 0), 0)]


def tray(w=0.24, d=0.3, wood=True):
    m = oak() if wood else M("黑塑膠")
    return [group("麵包托盤", [slab("麵包托盤", (0, 0, 0.006), (w, d, 0.012), m, 0.012, 0.002)])]


@part("櫃裡的麵包")
def pastries(p, at, turn, k):
    """三層：下面蛋糕、中間麵包、上面三明治和餅乾。有的賣掉了，留下空的位子"""
    out, g = [], random.Random(5)
    q = lambda x, y, z: spot(at, turn, x, y, z)
    tag = lambda x, y, z: [put(o, q(x, y, z), turn + g.uniform(-5, 5)) for o in tentcard(0.056, 0.034, 5, "#c9c4b6")]
    pl = lambda: [lathe("蛋糕底盤", [(0, 0.003), (0.05, 0.003), (0.054, 0), (0.09, 0.004), (0.093, 0.009), (0.091, 0.0095), (0.055, 0.005), (0, 0.005)], (0, 0, 0), surface("白瓷盤", "#c9c4b8", rough=(0.08, 0.18), coat=0.3, dirt=0.06), 48)]
    for i, (x, n, t) in enumerate(((-0.55, 2, 0), (-0.33, 3, 1), (-0.1, 1, 2), (0.14, 3, 3), (0.36, 2, 1), (0.57, 2, 0))):       # 下層
        out += [o for a in range(n) for o in stamp(("切片蛋糕", t), lambda: slice_(t), q(x + 0.004 * a, 0.2 - 0.135 * a, 0.494 + 0.006), turn + 90 + g.uniform(-6, 6))] + stamp(("麵包托盤", 0.17), lambda: tray(0.17, 0.44, False), q(x, 0.06, 0.4885), turn) + tag(x, -0.24, 0.489)
    for i, (x, kd) in enumerate(((-0.52, "可頌"), (-0.26, "貝果"), (0.0, "瑪芬"), (0.26, "可頌"), (0.52, "貝果"))):               # 中層
        out += stamp(("麵包托盤", 0.24), lambda: tray(0.235, 0.36), q(x, 0.06, 0.7445), turn)
        spots_ = [(-0.055, 0.12), (0.058, 0.115), (-0.052, 0.005), (0.056, 0.0), (0.0, -0.09)] if kd != "瑪芬" else [(-0.06, 0.13), (0.03, 0.13), (-0.06, 0.03), (0.035, 0.02), (-0.055, -0.07)]
        for j, (a, b) in enumerate(spots_[:(3, 5, 4, 5, 2)[i]]):
            mk = {"可頌": lambda: croissant(j % 3), "貝果": lambda: bagel(("#b07a40", "#8f5a2c")[i % 2], j % 2), "瑪芬": lambda: muffin(("#6d4527", "#4a2b1a")[j % 2], seed=j % 2)}[kd]
            out += stamp((kd, i % 2, j % 3 if kd == "可頌" else j % 2), mk, q(x + a, 0.06 + b, 0.7565), turn + (g.uniform(-30, 30) if kd == "可頌" else g.uniform(0, 360)))
        out += tag(x + 0.02, -0.17, 0.745)
    for i, x in enumerate((-0.54, -0.38, -0.22)):                                                                              # 上層：三明治、餅乾
        out += [o for a in range((2, 3, 1)[i]) for o in stamp(("三明治", i % 2), lambda: sandwich(i), q(x, 0.19 - 0.075 * a, 1.0145), turn + g.uniform(-4, 4))]
    for i, x in enumerate((0.1, 0.33, 0.55)):
        out += stamp(("麵包托盤", 0.2), lambda: tray(0.2, 0.3), q(x, 0.08, 1.0145), turn)
        for j in range((7, 4, 6)[i]):
            out += stamp(("餅乾", i % 2, j % 3), lambda: cookie(("#a87443", "#5d3a22")[i % 2], j % 3), q(x + (-0.046, 0.046)[j % 2] + g.uniform(-0.006, 0.006), 0.15 - 0.075 * ((j // 2) % 3) + g.uniform(-0.005, 0.005), 1.0265 + 0.013 * (j // 6)), g.uniform(0, 360), tilt=(g.uniform(-3, 3), g.uniform(-3, 3)))
    for x in (-0.46, -0.24, 0.1, 0.33, 0.55):
        out += tag(x, -0.1, 1.0145)
    return out


# ---------- 機器 ----------
def beans():
    """一層咖啡豆"""
    if "咖啡豆" in kit.MATS:
        return kit.MATS["咖啡豆"]
    m, N = rooms.blank_mat("咖啡豆")
    v = N.add("ShaderNodeTexCoord").outputs["Object"]
    vo = N.add("ShaderNodeTexVoronoi", i_Scale=150.0)
    N.link(v, vo.inputs["Vector"])
    d = vo.outputs["Distance"]
    c = N.mix(N.ramp(d, 0.1, 0.6), kit.lin("#4a2a17"), kit.lin("#120904"))
    N.shade(c, 0.34, height=N.math("SUBTRACT", 1.0, d), bump=0.006, coat=(0.1, 0.2))
    return m


@part("義式咖啡機")
def espresso(p, at, turn, k):
    """連鎖店用的全自動咖啡機：上面兩個豆槽、中間出咖啡的嘴、一邊一支蒸氣棒、下面滴水盤。正面朝 -y（店員那邊），客人看到的是背板"""
    def f():
        st, b, c, smoke = surface("咖啡機鋼板", "#a6a7a6", rough=(0.24, 0.38), metal=1, dirt=0.06, smudge=("Fingerprints006", 0.6, 0.25), detail=0.4), surface("咖啡機黑", "#1d1d1e", rough=(0.22, 0.4), dirt=0.12, coat=0.2, smudge=("Fingerprints006", 0.5, 0.45)), M("鍍鉻"), rooms.glass("豆槽", 0.12, (0.5, 0.45, 0.4))
        W = 0.72
        out = [extrude("咖啡機身", [(0.24, 0.05), (0.24, 0.47), (0.2, 0.5), (-0.2, 0.5), (-0.262, 0.485), (-0.27, 0.40), (-0.24, 0.365), (-0.06, 0.35), (-0.045, 0.05)], W, st, 0.006)]
        out += [extrude("咖啡機側板", [(0.25, 0.04), (0.25, 0.475), (0.21, 0.51), (-0.21, 0.51), (-0.27, 0.492), (-0.28, 0.395), (-0.245, 0.355), (-0.09, 0.34), (-0.075, 0.13), (-0.25, 0.1), (-0.25, 0.04)], 0.026, b, 0.005)]
        out[-1].location.x += W / 2 + 0.013
        o = extrude("咖啡機側板", [(0.25, 0.04), (0.25, 0.475), (0.21, 0.51), (-0.21, 0.51), (-0.27, 0.492), (-0.28, 0.395), (-0.245, 0.355), (-0.09, 0.34), (-0.075, 0.13), (-0.25, 0.1), (-0.25, 0.04)], 0.026, b, 0.005)
        o.location.x -= W / 2 + 0.013
        out += [o, slab("滴水盤", (0, -0.15, 0.062), (W - 0.004, 0.21, 0.06), st, 0.012, 0.004), box("滴水盤網", (0, -0.15, 0.0935), (W - 0.05, 0.17, 0.003), M("亮黑"), r=0)] + [box("滴水盤網條", (-W / 2 + 0.04 + (W - 0.08) * i / 30, -0.15, 0.096), (0.006, 0.17, 0.003), c, r=0.0008) for i in range(31)]
        out += [rod("咖啡機腳", (x * 0.31, y, 0), (x * 0.31, y, 0.045), 0.018, b, 20) for x in (-1, 1) for y in (-0.2, 0.2)]
        # 出咖啡的頭、螢幕、按鈕
        out += [slab("出咖啡的頭", (0, -0.12, 0.325), (0.13, 0.12, 0.1), b, 0.02, 0.008)] + [tube("出咖啡的嘴", [(s * 0.022, -0.13, 0.285), (s * 0.022, -0.135, 0.255), (s * 0.02, -0.135, 0.238)], 0.007, c) for s in (-1, 1)]
        out += [slab("咖啡機螢幕框", (0, -0.2705, 0.443), (0.3, 0.012, 0.078), M("亮黑"), 0.008, 0.002, face="y", tilt=(-4, 0))] + [lathe("咖啡機旋鈕", [(0.02, 0), (0.02, 0.016), (0.017, 0.02), (0, 0.02)], (s * 0.26, -0.268, 0.443), b, 28, tilt=(90, 0)) for s in (-1, 1)]
        for s in (-1, 1):                                          # 蒸氣棒
            out += [rod("蒸氣棒座", (s * 0.29, -0.16, 0.372), (s * 0.29, -0.16, 0.345), 0.018, c, 22), tube("蒸氣棒", [(s * 0.29, -0.16, 0.35), (s * 0.295, -0.2, 0.31), (s * 0.3, -0.235, 0.22), (s * 0.3, -0.225, 0.125)], 0.0052, c), tube("蒸氣棒套", [(s * 0.2985, -0.229, 0.262), (s * 0.2995, -0.234, 0.225)], 0.0095, M("橡膠黑"))]
        # 上面：兩個豆槽、放杯子的矮欄杆
        for s in (-1, 1):
            r = lambda z, e: [(s * 0.21 + a * e, 0.03 + d_ * e, z) for a, d_ in ((-0.085, -0.13), (0.085, -0.13), (0.085, 0.13), (-0.085, 0.13))]
            out += [loft("豆槽", [r(0.505, 0.78), r(0.53, 0.98), r(0.625, 1.0)], smoke, cap=(False, False), smooth=False), loft("豆槽裡的豆子", [r(0.508, 0.76), r(0.53, 0.95), r(0.585 + 0.01 * s, 0.965)], beans(), smooth=False), slab("豆槽蓋", (s * 0.21, 0.03, 0.632), (0.182, 0.272, 0.016), b, 0.014, 0.004)]
        # 背板（客人這面）：散熱孔、一塊空白的牌子
        out += [box("背板", (0, 0.2425, 0.27), (W - 0.03, 0.004, 0.36), st, r=0.001), slab("背板牌子（留白）", (0, 0.2465, 0.345), (0.3, 0.004, 0.07), b, 0.01, 0.001, face="y")] + [box("散熱孔", (-0.2 + 0.02 * i, 0.2452, 0.16), (0.008, 0.002, 0.07), M("亮黑"), r=0) for i in range(21)] + [tube("咖啡機水管", [(0.3, 0.24, 0.1), (0.31, 0.27, 0.06), (0.32, 0.28, 0.004)], 0.007, M("灰線"))]
        return [group("義式咖啡機", solid(out))]
    out = stamp("義式咖啡機", f, at, turn)
    s = litscreen("咖啡機畫面", lambda: screen_art("點單", 9, 560, 130), {"L1": 1.5, "L2": 1.5})
    out.append(put(card("咖啡機畫面（留白）", 0.28, 0.062, s), spot(at, turn, 0, -0.2775, 0.443), turn, (-4, 0)))
    for i in range(5):                                             # 中間放幾個小杯子
        out += stamp("濃縮小杯", lambda: [group("濃縮小杯", solid(desk.mug("#cfcabd", 0.056, 0.03, level=0, seed=2)))], spot(at, turn, (-0.08, 0.0, 0.08, -0.045, 0.045)[i], (-0.06, -0.07, -0.05, 0.03, 0.02)[i], 0.5005), i * 77 + k * 30)
    return out


@part("磨豆機")
def grinder(p, at, turn, k):
    def f():
        b, st, sm = surface("咖啡機黑", "#1d1d1e", rough=(0.22, 0.4), dirt=0.12, coat=0.2), M("不鏽鋼"), rooms.glass("豆槽", 0.12, (0.5, 0.45, 0.4))
        ring = lambda z, a, d, y=0: [(math.copysign(abs(math.cos(q)) ** 0.5, math.cos(q)) * a, y + math.copysign(abs(math.sin(q)) ** 0.5, math.sin(q)) * d, z) for q in np.linspace(0, TAU, 40, endpoint=False)]
        out = [loft("磨豆機", [ring(0, 0.09, 0.14), ring(0.02, 0.095, 0.15), ring(0.03, 0.088, 0.13, 0.015), ring(0.18, 0.078, 0.09, 0.04), ring(0.31, 0.082, 0.1, 0.035), ring(0.335, 0.07, 0.085, 0.035)], b, sharp=50)]
        out += [lathe("豆槽", [(0.034, 0.335), (0.045, 0.345), (0.083, 0.42), (0.085, 0.53)], (0, 0.03, 0), sm, 44), lathe("豆槽裡的豆子", [(0, 0.34), (0.04, 0.345), (0.079, 0.42), (0.08, 0.475), (0.04, 0.49), (0, 0.487)], (0, 0.03, 0), beans(), 40), lathe("豆槽蓋", [(0, 0.532), (0.088, 0.53), (0.088, 0.54), (0.06, 0.546), (0, 0.547)], (0, 0.03, 0), b, 40)]
        out += [slab("磨豆機出粉口", (0, -0.075, 0.235), (0.05, 0.07, 0.05), b, 0.012, 0.005), tube("磨豆機把手架", [(-0.032, -0.05, 0.16), (-0.032, -0.12, 0.158), (0.032, -0.12, 0.158), (0.032, -0.05, 0.16)], 0.004, st), slab("磨豆機旋鈕", (0, -0.061, 0.295), (0.04, 0.012, 0.022), st, 0.006, 0.002, face="y")]
        return [group("磨豆機", solid(out))]
    return stamp("磨豆機", f, at, turn)


@part("收銀螢幕")
def register(p, at, turn, k):
    out = parcel.pos({**p, "on": ["L1", "L2"]} if k == 0 and at[0] > 1.6 else p, at, turn, k)
    return out


@part("刷卡機")
def cardreader(p, at, turn, k):
    def f():
        b, g = plastic("#3a3c3f"), plastic("#8f918c")
        out = [slab("刷卡機", (0, 0, 0.024), (0.08, 0.165, 0.034), b, 0.012, 0.006, tilt=(4, 0)), box("刷卡機螢幕", (0, 0.035, 0.0455), (0.056, 0.05, 0.001), lit("刷卡機螢幕", (0.8, 0.95, 1.0), {"L1": 0.9, "L2": 0.9}), r=0, tilt=(4, 0))]
        out += [slab("刷卡機按鍵", (-0.02 + 0.02 * (i % 3), -0.012 - 0.015 * (i // 3), 0.0425 - 0.001 * (i // 3)), (0.014, 0.009, 0.003), g, 0.002, 0.0008) for i in range(12)]
        return [group("刷卡機", solid(out))]
    return stamp("刷卡機", f, (at[0], at[1], 0.9205), turn + 180 * 0)


@part("小費和悠遊卡的盤子")
def cardpad(p, at, turn, k):
    """感應票卡的黑色板子，旁邊兩個銅板"""
    out = stamp("感應板", lambda: [group("感應板", [slab("感應板", (0, 0, 0.008), (0.115, 0.13, 0.016), M("黑塑膠"), 0.012, 0.004), slab("感應板面（留白）", (0, 0, 0.0165), (0.09, 0.1, 0.0012), plastic("#4d6570"), 0.01, 0.0004), box("感應板燈", (0, 0.056, 0.0166), (0.03, 0.004, 0.001), lit("感應板燈", (0.2, 0.9, 1.0), {"L1": 2.0, "L2": 2.0}), r=0)])], (at[0], at[1], 0.9205), turn)
    return out + [put(o, (at[0] + 0.1 + 0.012 * i, at[1] - 0.02 + 0.03 * i, 0.9207)) for i in range(2) for o in [bank.coin((0.013, 0.011)[i], ("#7f7d76", "#86847c")[i], 40 + i)]]


@part("櫃檯上的立牌（留白）")
def standee(p, at, turn, k):
    return bank.standee(p, at, turn, k)


# ---------- 杯子 ----------
def togo(kind="熱", seed=1, lid="#2a2a2a"):
    """外帶杯，杯身空白。熱的：白紙杯、牛皮杯套、蓋子；冰的：透明杯、吸管"""
    a, b, h = 0.029, 0.0425, 0.118
    k = lambda t: a + (b - a) * t
    if kind == "熱":
        pp = surface("外帶杯紙", "#cdc9be", "Paper001", 0.15, detail=0.3, rough=(0.4, 0.58), dirt=0.07)
        sl = surface("牛皮杯套", "#a17f56", "Cardboard004", 0.12, detail=0.6, rough=(0.75, 0.9), dirt=0.1)
        ld = surface("杯蓋 " + lid, lid, rough=(0.3, 0.45), dirt=0.08)
        out = [lathe("外帶杯", [(0, 0.005), (a - 0.001, 0.005), (a, 0), (k(0.98), h - 0.002), (b + 0.0014, h), (b, h + 0.001)], (0, 0, 0), pp, 52, sharp=60), lathe("杯套", [(k(0.26) + 0.0003, h * 0.26), (k(0.26) + 0.0016, h * 0.262), (k(0.74) + 0.0016, h * 0.738), (k(0.74) + 0.0003, h * 0.74)], (0, 0, 0), sl, 52), box("杯套接縫", (0, k(0.5) + 0.0018, h * 0.5), (0.012, 0.0008, h * 0.47), sl, r=0, tilt=(-6.5, 0))]
        out += [lathe("杯蓋", [(b + 0.0012, h - 0.007), (b + 0.0032, h - 0.006), (b + 0.0034, h + 0.0015), (b + 0.0008, h + 0.003), (b - 0.002, h + 0.011), (b - 0.004, h + 0.0125), (b - 0.007, h + 0.011), (b - 0.009, h + 0.007), (0, h + 0.0072)], (0, 0, 0), ld, 52, sharp=50), slab("杯蓋喝的洞", (0, -b + 0.0055, h + 0.0124), (0.011, 0.005, 0.0006), M("亮黑"), 0.002, 0.0002)]
        return [group("外帶杯", solid(out))]
    cl_, ice = M("透明塑膠"), surface("冰咖啡", "#7d5636", rough=(0.05, 0.14), coat=0.3, extra=lambda N, v, c: N.mix(N.ramp(N.add("ShaderNodeSeparateXYZ", ) and N.noise(v, 22, 3, 0.5, 0.8), 0.35, 0.7), c, kit.lin("#b99468")))
    out = [lathe("冰咖啡杯", [(0, 0.003), (a - 0.002, 0.003), (a, 0), (k(0.99), h - 0.001), (b + 0.0018, h), (b + 0.0004, h + 0.0012)], (0, 0, 0), cl_, 48, sharp=60), lathe("冰咖啡", [(0, 0.0045), (a - 0.0022, 0.0045), (k(0.7) - 0.0022, h * 0.7), (0, h * 0.7)], (0, 0, 0), ice, 40), lathe("冰咖啡蓋", [(b + 0.002, h - 0.004), (b + 0.003, h + 0.002), (b - 0.003, h + 0.004), (b - 0.006, h + 0.002), (0.005, h + 0.002)], (0, 0, 0), cl_, 48), tube("吸管", [(0.004, 0, h * 0.2), (-0.002, 0, h + 0.002), (-0.011, 0, h + 0.075)], 0.0031, M("黑塑膠"))]
    g = random.Random(seed)
    out += [slab("冰塊", (g.uniform(-0.018, 0.018), g.uniform(-0.018, 0.018), h * 0.7 + 0.003), (0.02, 0.018, 0.016), M("透明塑膠"), 0.004, 0.003, turn=g.uniform(0, 90), tilt=(g.uniform(-25, 25), g.uniform(-25, 25))) for _ in range(4)]
    return [group("外帶杯", solid(out))]


@part("外帶杯")
def togos(p, at, turn, k):
    kd = "冰" if p.get("tone") == 0.6 or (abs(at[0] - 3.24) < 0.01) else "熱"
    lid = "#c9c5ba" if int(abs(at[0] * 100)) % 3 == 0 else "#2a2a2a"
    return stamp(("外帶杯", kd, lid), lambda: togo(kd, 3, lid), at, turn + int(abs(at[1]) * 170) % 60)


def cupstack(h=0.5, r=0.0425):
    """倒過來疊的紙杯：一圈一圈的杯口"""
    pp = surface("外帶杯紙", "#cdc9be", "Paper001", 0.15, detail=0.3, rough=(0.4, 0.58), dirt=0.07)
    prof, n = [(0.0, 0.0), (r - 0.004, 0.0)], int((h - 0.11) / 0.011)
    for i in range(n):
        z = 0.011 * i
        prof += [(r + 0.0014, z + 0.0006), (r + 0.0016, z + 0.0022), (r + 0.0002, z + 0.0032), (r - 0.0012, z + 0.0106)]
    z = 0.011 * n
    prof += [(r + 0.0014, z + 0.0006), (r + 0.0016, z + 0.0022), (r, z + 0.0032), (0.029, z + 0.118), (0.0275, z + 0.1185), (0.027, z + 0.113), (0, z + 0.113)]
    return [lathe("杯子疊", prof, (0, 0, 0), pp, 40, sharp=50)]


@part("疊起來的外帶杯")
def stacks(p, at, turn, k):
    out, g = [], random.Random(int(abs(at[0]) * 50))
    low = 0.62 if at[2] > 1.3 else 1.0
    for x, y, h in ((-0.21, 0, 0.52), (-0.1, 0.02, 0.4), (0.01, 0, 0.58), (0.12, 0.02, 0.34), (0.23, 0, 0.46)):
        h = round(h * low, 2)
        out += stamp(("杯子疊", h), lambda: cupstack(h), spot(at, turn, x, y, 0.0005), g.uniform(0, 360), tilt=(g.uniform(-0.8, 0.8), g.uniform(-0.8, 0.8)))
    return out


@part("杯蓋和吸管盒")
def lidbox(p, at, turn, k):
    """分格盒：杯蓋一疊、吸管一束、攪拌棒"""
    def f():
        b, w = surface("分格盒", "#2a2928", rough=(0.35, 0.5), dirt=0.2), surface("杯蓋 #2a2a2a", "#2a2a2a", rough=(0.3, 0.45), dirt=0.08)
        W, D, H = p["size"]
        out = [box("分格盒", (0, 0, 0.0045), (W - 0.002, D - 0.002, 0.008), b, r=0.001)] + [box("分格盒", (0, s * (D / 2 - 0.003), H * 0.36), (W, 0.006, H * 0.72), b, r=0.001) for s in (-1, 1)] + [box("分格盒", (x, 0, H * 0.36), (0.006, D - 0.012, H * 0.72), b, r=0.001) for x in (-W / 2 + 0.003, -0.05, 0.06, W / 2 - 0.003)]
        out += [lathe("杯蓋疊", [(0, 0.01)] + [(0.0445 + 0.0012 * (i % 2), 0.01 + 0.0042 * i) for i in range(30)] + [(0.036, 0.142), (0, 0.137)], (-0.11, 0, 0), w, 40)]
        g = random.Random(3)
        out += [rod("吸管", (0.005 + g.uniform(-0.03, 0.03), g.uniform(-0.05, 0.05), 0.01), (0.005 + g.uniform(-0.042, 0.042), g.uniform(-0.06, 0.06), 0.2 + g.uniform(-0.006, 0.006)), 0.003, M("黑塑膠"), 8) for _ in range(26)]
        out += [rod("攪拌棒", (0.115 + g.uniform(-0.03, 0.03), g.uniform(-0.05, 0.05), 0.01), (0.115 + g.uniform(-0.045, 0.045), g.uniform(-0.06, 0.06), 0.165 + g.uniform(-0.006, 0.006)), 0.0022, oak(True), 6) for _ in range(22)]
        return [group("杯蓋和吸管盒", out)]
    return stamp("杯蓋和吸管盒", f, (at[0], at[1], at[2] - p["size"][2] / 2 + 0.0005), turn)


# ---------- 後面那排機器 ----------
@part("烤箱")
def oven(p, at, turn, k):
    """快速烤箱：鋼殼、黑玻璃門、橫把手、上面一條按鍵"""
    def f():
        st, b = surface("烤箱鋼板", "#8f9090", rough=(0.24, 0.42), metal=1, dirt=0.25, smudge=("Fingerprints006", 0.5, 0.5), scratch=("Scratches002", 0.5, 0.35)), M("亮黑")
        out = [slab("烤箱", (0, 0, 0.29), (0.56, 0.6, 0.54), st, 0.03, 0.01), slab("烤箱門", (0, -0.305, 0.235), (0.5, 0.03, 0.36), st, 0.02, 0.006, face="y"), slab("烤箱門玻璃", (0, -0.3215, 0.225), (0.36, 0.004, 0.2), b, 0.015, 0.001, face="y")]
        out += [rod("烤箱把手", (-0.21, -0.352, 0.375), (0.21, -0.352, 0.375), 0.0125, st, 22)] + [rod("烤箱把手", (s * 0.18, -0.315, 0.375), (s * 0.18, -0.352, 0.375), 0.008, st, 14) for s in (-1, 1)]
        out += [slab("烤箱面板", (0, -0.302, 0.492), (0.5, 0.012, 0.09), b, 0.012, 0.003, face="y"), box("烤箱畫面", (0.0, -0.3088, 0.497), (0.13, 0.001, 0.05), lit("烤箱畫面", (0.75, 0.9, 1.0), {"L1": 1.0, "L2": 1.0}), r=0)] + [lathe("烤箱按鈕", [(0.011, 0), (0.011, 0.003), (0.008, 0.004), (0, 0.004)], (x, -0.3082, 0.495), st, 20, tilt=(90, 0)) for x in (-0.18, -0.13, 0.13, 0.18)]
        out += [rod("烤箱腳", (x * 0.23, y * 0.25, 0), (x * 0.23, y * 0.25, 0.022), 0.018, M("橡膠黑"), 16) for x in (-1, 1) for y in (-1, 1)] + [box("烤箱散熱孔", (0.2805, -0.1 + 0.02 * i, 0.42), (0.002, 0.008, 0.12), b, r=0) for i in range(12)]
        return [group("烤箱", solid(out))]
    return stamp("烤箱", f, at, turn)


@part("保溫咖啡桶")
def urn(p, at, turn, k):
    """保溫咖啡桶：鋼桶、黑頭黑座、出水嘴、一條看得到剩多少的玻璃管"""
    def f():
        st, b = surface("保溫桶鋼", "#a3a4a4", rough=(0.18, 0.34), metal=1, dirt=0.15, smudge=("Fingerprints006", 0.4, 0.45)), M("黑塑膠")
        out = [lathe("保溫桶", [(0, 0.05), (0.1, 0.05), (0.106, 0.056), (0.106, 0.075), (0.112, 0.08), (0.112, 0.46), (0.106, 0.475), (0.1, 0.48)], (0, 0, 0), st, 56), lathe("保溫桶蓋", [(0.106, 0.476), (0.114, 0.482), (0.114, 0.53), (0.1, 0.556), (0.04, 0.566), (0, 0.566)], (0, 0, 0), b, 48), slab("保溫桶座", (0, -0.03, 0.025), (0.22, 0.28, 0.05), b, 0.04, 0.008)]
        out += [slab("保溫桶把手", (0, 0, 0.577), (0.03, 0.15, 0.018), b, 0.01, 0.006), slab("保溫桶出水座", (0, -0.12, 0.13), (0.05, 0.05, 0.07), b, 0.012, 0.006), rod("保溫桶出水嘴", (0, -0.142, 0.12), (0, -0.142, 0.085), 0.009, b, 18), slab("保溫桶壓柄", (0, -0.15, 0.175), (0.028, 0.05, 0.01), M("紅塑膠"), 0.006, 0.003, tilt=(20, 0))]
        out += [rod("保溫桶液位管", (0, -0.1155, 0.2), (0, -0.1155, 0.42), 0.0052, surface("液位管", "#3a2214", rough=(0.05, 0.12), coat=0.5), 14), box("保溫桶貼紙（留白）", (0.045, -0.1035, 0.36), (0.05, 0.0008, 0.034), desk.paper(None, "#c9c4b2", 5), r=0, turn=24)]
        return [group("保溫咖啡桶", solid(out))]
    return stamp("保溫咖啡桶", f, at, turn + (4 if k else -3))


@part("果汁機")
def blender(p, at, turn, k):
    """冰沙機：黑座、方方的透明杯、黑蓋"""
    def f():
        b, cl_ = M("黑塑膠"), rooms.glass("冰沙杯", 0.12, (0.9, 0.93, 0.93))
        R = lambda z, a: [(math.copysign(abs(math.cos(q)) ** 0.45, math.cos(q)) * a, math.copysign(abs(math.sin(q)) ** 0.45, math.sin(q)) * a, z) for q in np.linspace(0, TAU, 40, endpoint=False)]
        out = [loft("冰沙機座", [R(0, 0.1), R(0.02, 0.104), R(0.15, 0.092), R(0.195, 0.074), R(0.2, 0.068)], b, sharp=50), lathe("冰沙機旋鈕", [(0.021, 0), (0.021, 0.014), (0.017, 0.018), (0, 0.018)], (0, -0.0985, 0.085), M("鐵灰"), 28, tilt=(82, 0))]
        out += [loft("冰沙杯", [R(0.206, 0.05), R(0.24, 0.056), R(0.44, 0.075), R(0.468, 0.078)], cl_, cap=(False, False), sharp=50), loft("冰沙杯底", [R(0.2, 0.05), R(0.212, 0.052)], b), lathe("冰沙刀", [(0, 0.215), (0.012, 0.215), (0.012, 0.23), (0, 0.234)], (0, 0, 0), M("不鏽鋼"), 16)]
        out += [loft("冰沙杯蓋", [R(0.462, 0.08), R(0.482, 0.081), R(0.492, 0.06), R(0.512, 0.05)], M("橡膠黑"), sharp=50), tube("冰沙杯把", [(0.0, 0.07, 0.44), (0.0, 0.12, 0.43), (0.0, 0.118, 0.3), (0.0, 0.062, 0.275)], 0.011, b)]
        return [group("果汁機", solid(out))]
    return stamp("果汁機", f, at, turn + (12 if k else -8))


SYRUP = ("#6a3a16", "#3a1f10", "#8f6a2c", "#a9853f", "#4d2712", "#c2ab78")


def syrup(c):
    """糖漿瓶：有顏色的瓶子、空白標籤、壓頭"""
    g, l, b = surface("糖漿 " + c, c, rough=(0.04, 0.1), coat=0.6, dirt=0.05), desk.paper(None, "#c5bda6", 6), M("黑塑膠")
    return [group("糖漿瓶", solid([lathe("糖漿瓶", [(0, 0.002), (0.034, 0.002), (0.0375, 0.006), (0.0375, 0.165), (0.034, 0.185), (0.016, 0.215), (0.0145, 0.245), (0.0165, 0.248), (0.0165, 0.256), (0, 0.256)], (0, 0, 0), g, 40), lathe("糖漿標籤（留白）", [(0.0378, 0.045), (0.0381, 0.046), (0.0381, 0.135), (0.0378, 0.136)], (0, 0, 0), l, 40), lathe("糖漿壓頭", [(0.017, 0.25), (0.018, 0.252), (0.018, 0.272), (0.008, 0.276), (0.0055, 0.278), (0.0055, 0.31), (0, 0.31)], (0, 0, 0), b, 24), slab("糖漿壓頭", (0, -0.012, 0.316), (0.018, 0.052, 0.013), b, 0.006, 0.004), rod("糖漿嘴", (0, -0.034, 0.316), (0, -0.046, 0.302), 0.0036, b, 10)]))]


@part("糖漿瓶", "層架上的糖漿")
def syrups(p, at, turn, k):
    g, out = random.Random(int(at[2] * 100)), []
    for i, x in enumerate((-0.24, -0.145, -0.05, 0.045, 0.14, 0.235)):
        c = SYRUP[(i + int(at[2] * 10)) % 6]
        out += stamp(("糖漿瓶", c), lambda: syrup(c), spot(at, turn, x + g.uniform(-0.006, 0.006), g.uniform(-0.012, 0.012), 0.0005), turn + g.uniform(-28, 28))
    return out


@part("保鮮盒")
def foodbox(p, at, turn, k):
    """半透明的保鮮盒，蓋子一圈扣，貼一小張空白日期貼"""
    w, d, h = p["size"]
    b = surface("保鮮盒", "#a9aeb0", rough=(0.25, 0.42), dirt=0.15, coat=0.1)
    out = traces.pan("保鮮盒", w, d, h - 0.012, 0.025, b, b, 0.002) + [slab("保鮮盒蓋", (0, 0, h - 0.007), (w + 0.006, d + 0.006, 0.014), plastic("#5d7280"), 0.028, 0.004), box("日期貼（留白）", (w * 0.24, -d / 2 - 0.0006, h * 0.5), (0.05, 0.0008, 0.03), desk.paper(None, "#c9bd7c", 8), r=0, tilt=(0, 3))]
    return [put(group("保鮮盒", solid(out)), (at[0], at[1], at[2] - h / 2 + 0.0005), turn)]


@part("牆上的層架")
def shelf(p, at, turn, k):
    w, d, h = p["size"]
    return [box("牆上的層架", at, (w, d, h), oak(), r=0.003)] + [box("層架鐵件", (at[0] + x, at[1] + d / 2 - 0.004, at[2] - 0.075), (0.03, 0.006, 0.15), black(), r=0.001) for x in (-1.4, -0.45, 0.5, 1.4)] + [box("層架鐵件", (at[0] + x, at[1], at[2] - h / 2 - 0.003), (0.03, d - 0.01, 0.006), black(), r=0.001) for x in (-1.4, -0.45, 0.5, 1.4)]


BAGS = ("#3d3a36", "#6f4a34", "#8f7f62", "#4d5a50", "#7a3d30", "#a59a82")


def beanbag(c="#3d3a36", h=0.23, seed=1):
    """一包咖啡豆：立著、上面摺一折、兩側凹進去，一塊空白標籤"""
    a, m = Wave(seed), surface("豆袋 " + c, c, "Paper001", 0.2, detail=0.3, rough=(0.38, 0.6), bump=0.0004, dirt=0.12, soft=0.006)
    rows = []
    for z, w, d, k in ((0.0, 0.092, 0.058, 0), (0.004, 0.098, 0.064, 0.05), (0.06, 0.1, 0.068, 0.25), (0.13, 0.099, 0.062, 0.45), (0.18, 0.098, 0.04, 0.6), (h - 0.028, 0.098, 0.012, 0.2), (h, 0.097, 0.0065, 0)):
        R = []
        for q in np.linspace(0, 1, 40, endpoint=False):
            s = q * 4
            i, f = int(s), s - int(s)
            x, y = ((-0.5 + f, -0.5), (0.5, -0.5 + f), (0.5 - f, 0.5), (-0.5, 0.5 - f))[i]
            pinch = k * 0.012 * math.sin(math.pi * f) if i % 2 else 0
            R.append((x * w - math.copysign(pinch, x) + 0.0018 * a(q * 3 + z * 9), y * d * (1 + 0.05 * a(q * 2 + z * 6)), z))
        rows.append(R)
    out = [loft("豆袋", rows, m, sharp=50), box("豆袋封條", (0, -0.0052, h - 0.014), (0.108, 0.0022, 0.009), surface("豆袋封條", "#b7a27a", rough=(0.3, 0.45), metal=0.3), r=0.0005), box("豆袋標籤（留白）", (0, -0.0338, 0.1), (0.062, 0.0008, 0.075), desk.paper(None, "#cfc8b6", 9), r=0, tilt=(-2.2, 0))]
    return [group("豆袋", solid(out))]


@part("層架上的咖啡豆")
def shelfbeans(p, at, turn, k):
    z = at[2] - p["size"][2] / 2 + 0.0005
    return [o for i in range(5) for o in stamp(("豆袋", BAGS[i % 3]), lambda: beanbag(BAGS[i % 3], seed=i % 3 + 1), (at[0] - 0.2 + 0.104 * i, at[1] + (0.01 if i % 2 else -0.006), z), turn + (i * 37) % 11 - 5)]


def menu_art(seed=1, w=490, h=310):
    """菜單板（留白）：深色底、幾排淡淡的線、兩三個杯子的圖，看得出是菜單但是沒有字"""
    g = np.random.default_rng(seed + 60)
    a = np.ones((h, w, 3)) * np.array([0.17, 0.155, 0.14])
    li, gd = np.array([0.72, 0.68, 0.6]), np.array([0.66, 0.5, 0.3])
    patch(a, w * 0.06, h * 0.08, w * (0.06 + 0.25 + 0.1 * g.random()), h * 0.135, gd, 3)
    if seed % 2:                                                    # 左邊一排字，右邊一張杯子的圖
        for i in range(8):
            y = h * (0.24 + 0.088 * i)
            patch(a, w * 0.06, y, w * (0.06 + 0.2 + 0.14 * g.random()), y + 7, li * 0.85)
            patch(a, w * 0.5, y, w * 0.56, y + 7, li * 0.7)
        patch(a, w * 0.64, h * 0.08, w * 0.95, h * 0.92, np.array([0.42, 0.33, 0.25]), 8)
        c = np.array([0.8, 0.76, 0.68])
        for t in np.linspace(0, 1, 90):
            patch(a, w * (0.795 - 0.055 - 0.022 * t), h * (0.8 - 0.42 * t), w * (0.795 + 0.055 + 0.022 * t), h * (0.8 - 0.42 * t) + 3, c if t < 0.8 else np.array([0.55, 0.38, 0.25]))
    else:
        for c in range(3):
            x = w * (0.06 + 0.31 * c)
            disc(a, x + w * 0.12, h * 0.36, h * 0.13, np.array([[0.55, 0.38, 0.24], [0.72, 0.6, 0.44], [0.46, 0.5, 0.36]][(c + seed) % 3]))
            disc(a, x + w * 0.12, h * 0.36, h * 0.09, np.array([[0.72, 0.56, 0.38], [0.55, 0.36, 0.22], [0.62, 0.64, 0.5]][(c + seed) % 3]))
            for i in range(5):
                y = h * (0.56 + 0.08 * i)
                patch(a, x, y, x + w * (0.12 + 0.07 * g.random()), y + 6, li * 0.8)
                patch(a, x + w * 0.21, y, x + w * 0.25, y + 6, li * 0.65)
    return soften(a)


@part("菜單燈箱（留白）")
def menus(p, at, turn, k):
    w, d, h = p["size"]
    s = litscreen("菜單 %d" % k, lambda: menu_art(k + 1), {"L1": 1.9, "L2": 1.7, "L3": 0.0})
    out = [box("菜單框", (0, 0.012, 0), (w, d - 0.024, h), black(), r=0.004), card("菜單（留白）", w - 0.034, h - 0.034, s, (0, -d / 2 + 0.0225, 0))] + [box("菜單邊", (0, -d / 2 + 0.018, z * (h / 2 - 0.009)), (w, 0.012, 0.018), black(), r=0.002) for z in (-1, 1)] + [box("菜單邊", (x * (w / 2 - 0.009), -d / 2 + 0.018, 0), (0.018, 0.012, h - 0.036), black(), r=0.002) for x in (-1, 1)]
    return [put(o, at, turn) for o in fuse("菜單燈箱（留白）", out)]


@part("吧台裡的防滑墊")
def barmat(p, at, turn, k):
    """吧台裡一長條有洞的橡膠墊"""
    w, d, h = p["size"]
    if "洞洞墊" not in kit.MATS:
        m, N = rooms.blank_mat("洞洞墊")
        N.uv()
        f = lambda c, s: N.math("SUBTRACT", N.math("FRACT", N.math("MULTIPLY", c, s)), 0.5)
        a, b = f(N.x, 26.0), f(N.y, 26.0)
        q = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", a, a), N.math("MULTIPLY", b, b)))
        e = N.ramp(q, 0.3, 0.36)
        N.shade(N.mix(e, (0.004, 0.004, 0.004), kit.lin("#262524")), N.ramp(N.noise(N.pos, 7, 4), 0.3, 0.7, 0.5, 0.8), height=e, bump=0.008)
    return [box("防滑墊", (at[0], at[1], h / 2), (w, d, h), kit.MATS["洞洞墊"], turn, r=0.004)]


# ---------- 座位區 ----------
@part("窗邊長吧台")
def windowbar(p, at, turn, k):
    def f():
        b = black()
        out = [slab("窗邊長吧台", (0, 0, 1.02), (3.4, 0.42, 0.045), oak(), 0.012, 0.004)]
        for x in (-1.6, 0, 1.6):
            out += [box("吧台腳", (x, y, 0.5), (0.04, 0.03, 0.995), b, r=0.002) for y in (-0.12, 0.14)] + [box("吧台腳", (x, 0.01, 0.985), (0.04, 0.24, 0.02), b, r=0.002), box("吧台腳", (x, 0.01, 0.012), (0.05, 0.32, 0.012), b, r=0.002)]
        out += [box("吧台線槽", (0, 0.12, 0.975), (3.1, 0.06, 0.035), b, r=0.002)] + [slab("吧台插座", (x, 0.151, 0.975), (0.075, 0.004, 0.03), M("白塑膠"), 0.004, 0.001, face="y") for x in (-0.8, 0.8)]
        return [group("窗邊長吧台", solid(out))]
    return stamp("窗邊長吧台", f, at, turn)


@part("高腳凳")
def barstool(p, at, turn, k):
    """高腳凳：圓木頭坐面、四支黑鐵腳、一圈腳踏，踩到掉漆"""
    def f():
        b, w = black(), oak()
        out = [lathe("高腳凳坐面", [(0, 0.72), (0.155, 0.718), (0.168, 0.724), (0.1705, 0.736), (0.168, 0.747), (0.158, 0.7525), (0.1, 0.7475), (0, 0.744)], (0, 0, 0), w, 64), lathe("高腳凳鐵盤", [(0, 0.71), (0.11, 0.71), (0.11, 0.719), (0, 0.719)], (0, 0, 0), b, 40)]
        for i in range(4):
            q = math.radians(45 + 90 * i)
            c, s = math.cos(q), math.sin(q)
            out += [tube("高腳凳腳", [(0.09 * c, 0.09 * s, 0.712), (0.13 * c, 0.13 * s, 0.68), (0.205 * c, 0.205 * s, 0.012)], 0.0105, b, smooth=False), lathe("凳腳套", [(0, 0), (0.014, 0), (0.014, 0.022), (0, 0.022)], (0.207 * c, 0.207 * s, 0), M("橡膠黑"), 16)]
        out.append(tube("高腳凳腳踏", [(0.177 * math.cos(q), 0.177 * math.sin(q), 0.26) for q in np.linspace(0, TAU, 40, endpoint=False)], 0.0085, M("舊鍍鉻"), cyclic=True))
        return [group("高腳凳", solid(out))]
    return stamp("高腳凳", f, at, turn)


@part("筆電")
def laptop(p, at, turn, k):
    """打開的筆電：灰鋁殼，沒有標誌。人坐在 -y"""
    def f():
        al, bk = surface("筆電鋁", "#8d8f92", rough=(0.3, 0.42), metal=0.9, dirt=0.12, smudge=("Fingerprints006", 0.35, 0.4)), M("黑塑膠")
        s = litscreen("筆電畫面", lambda: laptop_art(), on(p, 2.0))
        out = [card("筆電畫面（留白）", 0.29, 0.182, s, (0, 0.1378, 0.118), 0, (-14, 0)), slab("筆電", (0, 0, 0.0085), (0.32, 0.22, 0.013), al, 0.012, 0.003), slab("筆電螢幕", (0, 0.1405, 0.1165), (0.32, 0.006, 0.212), al, 0.012, 0.002, face="y", tilt=(-14, 0)), slab("筆電螢幕黑邊", (0, 0.1386, 0.1172), (0.308, 0.002, 0.2), M("亮黑"), 0.008, 0.0005, face="y", tilt=(-14, 0))]
        out += [slab("筆電鍵盤底", (0, 0.03, 0.0151), (0.28, 0.105, 0.0008), bk, 0.004, 0.0002)] + [box("筆電鍵", (-0.1305 + 0.0201 * c, 0.073 - 0.0195 * r, 0.0163), (0.0172, 0.0165, 0.0016), bk, r=0.0004, seg=1) for r in range(5) for c in range(14) if not (r == 4 and 3 < c < 9)] + [box("筆電空白鍵", (-0.0099, -0.005, 0.0163), (0.098, 0.0165, 0.0016), bk, r=0.0004), slab("筆電觸控板", (0, -0.063, 0.0152), (0.11, 0.07, 0.0006), al, 0.006, 0.0002)]
        return fuse("筆電", out)
    return stamp("筆電", f, at, turn)


def laptop_art(w=480, h=300):
    """一份報告的樣子：白頁、灰線、一塊圖"""
    g = np.random.default_rng(4)
    a = np.ones((h, w, 3)) * np.array([0.82, 0.84, 0.86])
    patch(a, 0, 0, w, h * 0.09, np.array([0.55, 0.6, 0.64]))
    patch(a, w * 0.2, h * 0.14, w * 0.8, h, np.ones(3) * 0.97)
    for y in range(int(h * 0.2), int(h * 0.94), 11):
        if not h * 0.44 < y < h * 0.68:
            patch(a, w * 0.25, y, w * (0.55 + 0.2 * g.random()), y + 4, np.ones(3) * 0.72)
    patch(a, w * 0.25, h * 0.45, w * 0.75, h * 0.66, np.array([0.7, 0.75, 0.78]), 4)
    return soften(a)


@part("揉掉的餐巾紙")
def napkin(p, at, turn, k):
    m = traces.thinpaper("餐巾紙", "#c4b08c", 0.4)
    return [put(things.paperball("揉掉的餐巾紙", 0.03, m, 4), (at[0], at[1], 1.0435 + 0.022), turn)]


@part("窗上的海報（留白）")
def winposter(p, at, turn, k):
    w, _, h = p["size"]
    return [put(o, (at[0], 0.012, at[2]), 0) for o in goods.poster(w, h, "廣告", "#7a5238", 31, True)] + [put(o, (at[0], 0.006, at[2]), 180) for o in goods.poster(w, h, "廣告", "#7a5238", 31, False)]


@part("木頭長桌")
def longtable(p, at, turn, k):
    """長桌：厚木板三條拼的，黑鐵腳，中間一塊插座"""
    def f():
        b, w = black(), oak()
        out = [box("木頭長桌", (0, -0.292 + 0.2925 * i, 0.725), (2.2, 0.291, 0.05), w, r=0.003) for i in range(3)]
        for x in (-1, 1):
            out += [box("長桌腳", (x * 1.0, y * 0.36, 0.35), (0.06, 0.06, 0.7), b, r=0.003) for y in (-1, 1)] + [box("長桌腳", (x * 1.0, 0, z), (0.05, 0.66, 0.04), b, r=0.003) for z in (0.68, 0.1)]
        out += [box("長桌橫料", (0, y * 0.33, 0.68), (1.94, 0.03, 0.04), b, r=0.002) for y in (-1, 1)] + [slab("桌上插座", (0, 0, 0.7535), (0.3, 0.12, 0.007), b, 0.008, 0.002)] + [slab("桌上插座孔", (x, 0, 0.7575), (0.062, 0.038, 0.002), M("深灰塑膠"), 0.006, 0.0006) for x in (-0.09, 0, 0.09)]
        return [group("木頭長桌", solid(out))]
    return stamp("木頭長桌", f, at, turn)


@part("木頭椅")
def woodchair(p, at, turn, k):
    """木頭椅：坐面挖出屁股的弧、背板彎的、四支圓腳往外張"""
    def f():
        w = surface("咖啡店椅子木", "#6b4a31", "oak_veneer_01", 0.7, keep=0.12, detail=0.9, rough=(0.28, 0.46), bump=0.0001, dirt=0.2, low=0.35, smudge=("SurfaceImperfections016", 0.5, 0.35), scratch=("Scratches002", 0.5, 0.35))

        def top(u, v):
            x, y = (u - 0.5) * 2, (v - 0.5) * 2
            r = 1 - 0.09 * (abs(x) ** 6 * abs(y) ** 6)
            wide = 0.215 - 0.012 * (y + 1) / 2
            return x * wide * r, y * 0.21 * r, 0.4525 - 0.011 * math.exp(-((abs(x) - 0.42) ** 2 * 5 + (y - 0.15) ** 2 * 2.6)) + 0.004 * max(0, y) ** 4 - 0.006 * max(0, -y) ** 5
        out = [sheet("木頭椅坐面", top, 28, 28, w)]
        so = out[0].modifiers.new("t", "SOLIDIFY")
        so.thickness, so.offset = 0.026, -1
        be = out[0].modifiers.new("b", "BEVEL")
        be.width, be.segments, be.limit_method = 0.006, 3, "ANGLE"
        for s in (-1, 1):
            out += [rod("木頭椅前腳", (s * 0.195, -0.185, 0), (s * 0.165, -0.15, 0.43), 0.0125, w, 20, r2=0.0165), rod("木頭椅後腳", (s * 0.195, 0.225, 0), (s * 0.172, 0.175, 0.435), 0.0125, w, 20, r2=0.0165), tube("木頭椅背柱", [(s * 0.172, 0.176, 0.42), (s * 0.176, 0.19, 0.55), (s * 0.181, 0.214, 0.7), (s * 0.182, 0.232, 0.79)], 0.0125, w)]
            out += [rod("木頭椅橫桿", (s * 0.184, -0.17, 0.16), (s * 0.186, 0.205, 0.19), 0.009, w, 14)]
        out += [rod("木頭椅橫桿", (-0.186, 0.02, 0.175), (0.186, 0.02, 0.175), 0.009, w, 14)]
        bend = lambda u, y0: y0 + 0.032 * (1 - (2 * u - 1) ** 2)
        for z0, z1, y0 in ((0.665, 0.8, 0.208), (0.565, 0.605, 0.184)):
            o = sheet("木頭椅背板", lambda u, v: ((u - 0.5) * 0.4, bend(u, y0) + 0.02 * v, z0 + (z1 - z0) * v + (0.008 * (1 - (2 * u - 1) ** 2) if v > 0.5 else 0)), 24, 4, w)
            so = o.modifiers.new("t", "SOLIDIFY")
            so.thickness, so.offset = 0.015, 0
            be = o.modifiers.new("b", "BEVEL")
            be.width, be.segments, be.limit_method = 0.004, 2, "ANGLE"
            out.append(o)
        out += [lathe("椅腳墊", [(0, 0), (0.012, 0), (0.012, 0.004), (0, 0.004)], (s * 0.195, y, 0), M("橡膠黑"), 14) for s in (-1, 1) for y in (-0.185, 0.225)]
        return [group("木頭椅", solid(out))]
    return stamp("木頭椅", f, at, turn)


@part("蛋糕盤")
def cakeplate(p, at, turn, k):
    """白盤子、吃了幾口的蛋糕、一支叉子、一點碎屑"""
    def f():
        w, g = surface("白瓷盤", "#c9c4b8", rough=(0.08, 0.18), coat=0.3, dirt=0.06), random.Random(2)
        out = [lathe("蛋糕盤", [(0, 0.004), (0.052, 0.004), (0.055, 0), (0.06, 0.001), (0.09, 0.011), (0.095, 0.015), (0.0935, 0.0162), (0.062, 0.006), (0, 0.0058)], (0, 0, 0), w, 56)]
        out += [put(o, (0.008, 0.012, 0.006), 24) for o in slice_(1, 0.085, 0.056, 0.056)]
        st = M("不鏽鋼")
        out += [rod("叉子柄", (0.052, -0.05, 0.0165), (0.1, 0.05, 0.0215), 0.0022, st, 10), slab("叉子頭", (0.043, -0.068, 0.0125), (0.018, 0.034, 0.0018), st, 0.007, 0.0006, turn=-24, tilt=(8, 0))]
        out += [slab("蛋糕屑", (-0.03 + g.uniform(-0.03, 0.03), -0.03 + g.uniform(-0.03, 0.03), 0.0075), (0.004, 0.003, 0.003), surface("蛋糕屑", "#4a2b1c", rough=(0.8, 1.0)), 0.001, 0.001, turn=g.uniform(0, 90)) for _ in range(12)]
        return [group("蛋糕盤", solid(out))]
    return stamp("蛋糕盤", f, (at[0], at[1], at[2] + 0.0003), turn)


@part("長桌上的筆記本")
def notebook(p, at, turn, k):
    w, d, h = p["size"]
    return stamp("筆記本", lambda: [group("筆記本", desk.book(w, d, h, "#2f3437", 4, True) + [put(group("筆", desk.pen("#7a3d30")), (0.02, -0.02, h + 0.0006), 30)])], (at[0], at[1], at[2] - h / 2 + 0.0004), turn)


@part("靠牆皮長椅")
def banquette(p, at, turn, k):
    """靠牆的皮長椅：木頭底座、三段皮坐墊、一條一條直縫的靠背、木頭頂板"""
    def f():
        m, w, out = hide(), walnut(False), []
        out += [box("皮長椅底座", (0, -0.0, 0.17), (3.38, 0.46, 0.34), walnut(), r=0.002), box("皮長椅踢腳", (0, -0.2, 0.04), (3.36, 0.08, 0.08), surface("吧台踢腳", "#1f1e1d"), r=0.001), box("皮長椅底板", (0, -0.02, 0.33), (3.4, 0.5, 0.02), w, r=0.002)]
        for i in range(3):
            x = (i - 1) * 1.133
            out.append(stand(cushion("皮長椅坐墊", 1.128, 0.52, 0.115, m, e=0.14, rr=0.036, bulge=0.012, dip=(0.012, 0.02, 0.008)[i], seed=31 + i, wave=0.003, piping=0.003, worn=7), (x, -0.025, 0.34)))
        n = 24                                                       # 靠背：直條的縫，一條一條鼓起來
        for i in range(n):
            s = 3.39 / n
            a = Wave(60 + i, lo=0.5, hi=2)
            out.append(sheet("皮長椅靠背", lambda u, v: (-1.695 + s * (i + u), 0.262 - 0.03 * v * 0 - (0.052 + 0.0035 * a(v)) * math.sqrt(max(0.0, 1 - (2 * u - 1) ** 2)) ** 0.7 * min(1, 9 * min(v, 1 - v) + 0.0) ** 0.5 + 0.02 * v, 0.445 + 0.505 * v), 12, 14, m))
        out += [box("皮長椅頂板", (0, 0.24, 0.968), (3.446, 0.1, 0.03), w, r=0.004), box("皮長椅背板", (0, 0.272, 0.7), (3.4, 0.02, 0.52), w, r=0.001)] + [box("皮長椅側板", (s * 1.71, 0.0, 0.49), (0.02, 0.56, 0.96), walnut(), r=0.003) for s in (-1, 1)]
        return [group("靠牆皮長椅", solid(out))]
    return stamp("靠牆皮長椅", f, at, turn)


@part("小方桌")
def cafetable(p, at, turn, k):
    """小方桌：木面、黑鐵柱、方底盤"""
    def f():
        b = black()
        return [group("小方桌", solid([slab("小方桌", (0, 0, 0.7145), (0.6, 0.6, 0.03), oak(), 0.012, 0.004), box("小方桌托", (0, 0, 0.695), (0.32, 0.32, 0.008), b, r=0.002), rod("小方桌柱", (0, 0, 0.02), (0, 0, 0.692), 0.029, b, 28), slab("小方桌底", (0, 0, 0.0095), (0.42, 0.42, 0.013), b, 0.02, 0.004), lathe("小方桌柱座", [(0.055, 0.016), (0.052, 0.022), (0.03, 0.026), (0.03, 0.03)], (0, 0, 0), b, 32)]))]
    return stamp("小方桌", f, at, turn + (1.4, -2.0, 0.8)[k % 3])


ART = (("#c2b49a", "#7a5a3f", "#4a5a50", "#b98a5a"), ("#b9ae9a", "#3f4a4a", "#a8643f", "#d0c2a4"))


@part("牆上的木框畫（留白）")
def frames(p, at, turn, k):
    """木框裡一張抽象的畫：幾塊顏色，沒有字"""
    _, w, h = p["size"]
    n = 0 if w > 0.7 else 1

    def art():
        W, H = int(520 * w), int(520 * h)
        g, a = np.random.default_rng(n + 5), np.ones((H, W, 3)) * rgb(ART[n][0])
        for i, c in enumerate(ART[n][1:]):
            disc(a, W * g.uniform(0.25, 0.75), H * g.uniform(0.3, 0.7), min(W, H) * g.uniform(0.18, 0.34), rgb(c))
        patch(a, 0, int(H * (0.7 + 0.08 * n)), W, H, rgb(ART[n][1]) * 0.8 + 0.12)
        q = g.random((H, W))
        a *= (0.93 + 0.14 * soften(q[..., None], 3))
        return a
    m = inked("掛畫 %d" % n, art, "#d9d4c8", (0.6, 0.8), 0.1)
    out = [card("畫（留白）", w - 0.07, h - 0.07, m, (0, -0.006, 0)), box("畫框背板", (0, 0.004, 0), (w - 0.02, 0.012, h - 0.02), M("紙箱"), r=0)]
    out += [box("畫框", (0, -0.002, s * (h / 2 - 0.016)), (w, 0.026, 0.032), walnut(False), r=0.002) for s in (-1, 1)] + [box("畫框", (s * (w / 2 - 0.016), -0.002, 0), (0.032, 0.026, h - 0.064), walnut(), r=0.002) for s in (-1, 1)]
    out.append(new("畫框玻璃", [(-w / 2 + 0.03, -0.009, -h / 2 + 0.03), (w / 2 - 0.03, -0.009, -h / 2 + 0.03), (w / 2 - 0.03, -0.009, h / 2 - 0.03), (-w / 2 + 0.03, -0.009, h / 2 - 0.03)], [(0, 1, 2, 3)], rooms.glass("畫框玻璃", 0.03)))
    return [put(o, (-4.386, at[1], at[2]), 90, (0, (0.8, -0.6)[n])) for o in fuse("牆上的木框畫（留白）", out)]


@part("咖啡色皮椅")
def clubchair(p, at, turn, k):
    """單人皮椅：厚扶手、圓靠背，坐墊凹了一塊，四支木頭腳"""
    def f():
        m, w = hide(), walnut()
        out = [stand(cushion("皮椅底座", 0.68, 0.68, 0.2, m, e=0.2, rr=0.03, bulge=0, seed=3, wave=0.002, flat=True), (0, 0, 0.13))]
        for s in (-1, 1):
            out.append(stand(cushion("皮椅扶手", 0.13, 0.7, 0.36, m, e=0.34, rr=0.056, bulge=0.012, seed=5 + s, wave=0.004, flat=True, piping=0.003), (s * 0.298, -0.005, 0.24)))
            out += [rod("皮椅腳", (s * 0.29, y, 0), (s * 0.28, y * 0.96, 0.135), 0.014, w, 20, r2=0.022) for y in (-0.29, 0.29)]
        out.append(stand(cushion("皮椅靠背", 0.72, 0.17, 0.55, m, e=0.36, rr=0.07, bulge=0.012, seed=9, wave=0.004, flat=True, piping=0.003), (0, 0.275, 0.27), -7))
        out.append(stand(cushion("皮椅背墊", 0.47, 0.4, 0.13, m, e=0.24, rr=0.052, bulge=0.03, dip=0.01, seed=12, wave=0.006, piping=0.003, worn=7), (0, 0.215, 0.6), 80))
        out.append(stand(cushion("皮椅坐墊", 0.474, 0.56, 0.135, m, e=0.2, rr=0.045, bulge=0.018, dip=0.03, seed=14, wave=0.006, piping=0.003, worn=10), (0, -0.07, 0.315)))
        return [group("咖啡色皮椅", solid(out))]
    return stamp("咖啡色皮椅", f, at, turn)


@part("矮圓桌")
def lowtable(p, at, turn, k):
    def f():
        b = black()
        return [group("矮圓桌", solid([lathe("矮圓桌", [(0, 0.486), (0.256, 0.486), (0.26, 0.49), (0.26, 0.511), (0.256, 0.515), (0, 0.515)], (0, 0, 0), oak(), 72), rod("矮圓桌柱", (0, 0, 0.018), (0, 0, 0.486), 0.024, b, 24), lathe("矮圓桌底", [(0, 0), (0.178, 0), (0.18, 0.004), (0.176, 0.011), (0.04, 0.02), (0.026, 0.04)], (0, 0, 0), b, 56), lathe("矮圓桌托", [(0.026, 0.46), (0.09, 0.482), (0.09, 0.486), (0, 0.486)], (0, 0, 0), b, 32)]))]
    return stamp("矮圓桌", f, at, turn)


@part("商品架")
def merch(p, at, turn, k):
    """賣杯子和豆子的架子：黑鐵框、木層板，每層前面夾空白價格卡"""
    def f():
        b, w = black(), oak()
        out = [box("商品架框", (x * 0.735, y * 0.165, 0.95), (0.025, 0.025, 1.9), b, r=0.002) for x in (-1, 1) for y in (-1, 1)] + [box("商品架框", (0, y * 0.165, z), (1.445, 0.02, 0.02), b, r=0.002) for y in (-1, 1) for z in (0.012, 1.89)] + [box("商品架框", (x * 0.735, 0, z), (0.02, 0.305, 0.02), b, r=0.002) for x in (-1, 1) for z in (0.012, 1.89)]
        out += [box("商品架層板", (0, 0, z), (1.445, 0.35, 0.03), w, r=0.002) for z in (0.12, 0.55, 0.95, 1.33, 1.7)] + [box("商品架背板", (0, 0.172, 0.95), (1.445, 0.008, 1.86), walnut(), r=0)]
        g = random.Random(4)
        out += [box("價格卡（留白）", (x + g.uniform(-0.02, 0.02), -0.1762, z), (0.055, 0.0008, 0.026), desk.paper(None, "#c9c4b6", 5), r=0, tilt=(0, g.uniform(-2, 2))) for z in (0.55, 0.95, 1.33) for x in (-0.56, -0.24, 0.1, 0.42)]
        return [group("商品架", out)]
    return stamp("商品架", f, at, turn)


def tumbler(c="#4d5a50", h=0.2, steel=False):
    """隨行杯（留白）"""
    m = surface("隨行杯 " + c, c, rough=(0.16, 0.34), metal=0.9 if steel else 0.1, dirt=0.06, coat=0.2, smudge=("Fingerprints006", 0.3, 0.3))
    b = M("黑塑膠")
    return [group("隨行杯", [lathe("隨行杯", [(0, 0.002), (0.029, 0), (0.031, 0.003), (0.0375, h - 0.03), (0.0375, h - 0.026)], (0, 0, 0), m, 44), lathe("隨行杯蓋", [(0.0385, h - 0.027), (0.0392, h - 0.024), (0.0392, h - 0.01), (0.034, h - 0.002), (0.012, h), (0, h)], (0, 0, 0), b, 40), slab("隨行杯扣", (0, -0.018, h + 0.004), (0.014, 0.03, 0.008), b, 0.004, 0.002)])]


def giftbox(c="#8f7f62", w=0.22, d=0.17, h=0.27):
    """禮盒（留白）：紙盒、一圈腰封"""
    m, n = (surface("禮盒 " + x, x, "Paper001", 0.2, detail=0.3, rough=(0.4, 0.6), dirt=0.08) for x in (c, "#c9c2b0"))
    return [group("禮盒", [box("禮盒", (0, 0, h / 2), (w, d, h), m, r=0.002), box("禮盒腰封", (0, 0, h * 0.52), (w + 0.0012, d + 0.0012, h * 0.34), n, r=0.0004), box("禮盒蓋縫", (0, 0, h * 0.86), (w + 0.0006, d + 0.0006, 0.0014), M("鐵灰"), r=0)])]


@part("架上的杯子和咖啡豆")
def merchgoods(p, at, turn, k):
    out, g = [], random.Random(9)
    q = lambda x, y, z: spot(at, turn, x, y, z)
    for i, (x, w, h, c) in enumerate(((-0.55, 0.22, 0.28, "#6f4a34"), (-0.2, 0.24, 0.25, "#8f7f62"), (0.2, 0.22, 0.28, "#4d5a50"), (0.54, 0.24, 0.24, "#7a6a55"))):
        out += stamp(("禮盒", c), lambda: giftbox(c, w, 0.18, h), q(x, 0.02, 0.1355), turn + g.uniform(-4, 4))
    for i, x in enumerate((-0.62, -0.51, -0.35, -0.24, -0.07, 0.04, 0.22, 0.33, 0.5, 0.61)):
        c = BAGS[(i // 2) % 6]
        for y in ((0.0, 0.075) if i % 3 else (0.03,)):
            out += stamp(("豆袋", c), lambda: beanbag(c, seed=i % 4), q(x, y - 0.04, 0.5655), turn + g.uniform(-6, 6))
    for i, (x, c) in enumerate(((-0.6, "#c4bfb2"), (-0.47, "#c4bfb2"), (-0.3, "#5f6f68"), (-0.17, "#5f6f68"), (0.02, "#a8684a"), (0.15, "#c4bfb2"), (0.34, "#3f4447"), (0.47, "#3f4447"), (0.61, "#a8684a"))):
        for y in ((-0.06, 0.06) if i % 2 else (-0.05,)):
            out += stamp(("商品馬克杯", c), lambda: [group("馬克杯", solid(desk.mug(c, 0.1, 0.043, level=0, seed=i)))], q(x, y, 0.9655), g.uniform(-60, 60) + 180)
    for i, (x, c, s) in enumerate(((-0.6, "#3d4a44", 0), (-0.49, "#9a9b9b", 1), (-0.36, "#3d4a44", 0), (-0.2, "#8a4a35", 0), (-0.08, "#9a9b9b", 1), (0.08, "#b9b2a2", 0), (0.2, "#b9b2a2", 0), (0.36, "#2f3133", 0), (0.48, "#8a4a35", 0), (0.6, "#9a9b9b", 1))):
        out += stamp(("隨行杯", c, i % 2), lambda: tumbler(c, 0.215 if i % 2 else 0.19, bool(s)), q(x, g.uniform(-0.03, 0.04), 1.3455), g.uniform(0, 360))
    for x, w, h, c in ((-0.5, 0.2, 0.12, "#7a6a55"), (-0.1, 0.24, 0.12, "#6f4a34"), (0.4, 0.3, 0.14, "#8f7f62")):
        out += stamp(("禮盒", c, w), lambda: giftbox(c, w, 0.18, h), q(x, 0.0, 1.7155), turn + g.uniform(-6, 6))
    return out


@part("自助台")
def condiment(p, at, turn, k):
    """自助台：木格柵櫃子、石頭檯面、兩個丟垃圾的洞"""
    def f():
        dk = M("亮黑")
        out = [slats("木格柵", 1.096, 0.085, 0.895, -0.225), box("自助台", (0, 0.003, 0.49), (1.1, 0.45, 0.81), walnut(), r=0.001), box("自助台踢腳", (0, -0.19, 0.042), (1.08, 0.02, 0.084), surface("吧台踢腳", "#1f1e1d"), r=0), slab("自助台檯面", (0, 0, 0.92), (1.14, 0.5, 0.04), stone(), 0.008, 0.003)]
        for x in (-0.3, 0.3):
            out += [slab("垃圾口框", (x, -0.2405, 0.66), (0.32, 0.012, 0.18), brushed(), 0.012, 0.002, face="y"), slab("垃圾口", (x, -0.247, 0.66), (0.29, 0.004, 0.15), dk, 0.01, 0.001, face="y")]
        return [group("自助台", solid(out))]
    return stamp("自助台", f, at, turn)


@part("自助台上的東西")
def condiments(p, at, turn, k):
    """餐巾紙、糖包、攪拌棒、一壺牛奶、可可粉罐，撒出來一點糖"""
    q = lambda x, y, z=0.0005: spot(at, turn, x, y, z)

    def napkins():
        b, n = black(), traces.thinpaper("餐巾紙", "#c4b08c", 0.4)
        return [group("餐巾紙架", solid([box("餐巾紙架", (0, 0, 0.004), (0.14, 0.14, 0.008), b, r=0.001)] + [box("餐巾紙架", (s * 0.067, 0, 0.05), (0.004, 0.13, 0.095), b, r=0.001) for s in (-1, 1)] + [put(box("餐巾紙", (0, 0, 0), (0.122, 0.122, 0.0016), n, r=0), ((i % 3 - 1) * 0.001, (i % 4 - 1.5) * 0.001, 0.009 + 0.0021 * i), (i * 37) % 5 - 2) for i in range(34)]))]

    def jar(r, h, c, fill):
        gl, st = rooms.glass("糖罐玻璃", 0.08), M("不鏽鋼")
        return [group("調味罐", solid([lathe("調味罐", [(0, 0.004), (r - 0.003, 0.002), (r, 0.006), (r, h * 0.78)], (0, 0, 0), gl, 40), lathe("調味罐裡", [(0, 0.005), (r - 0.003, 0.005), (r - 0.003, h * fill), (0, h * fill + 0.004)], (0, 0, 0), surface("調味粉 " + c, c, rough=(0.8, 1.0), grain=3.0), 32), lathe("調味罐蓋", [(r + 0.001, h * 0.76), (r + 0.0014, h * 0.9), (r * 0.8, h * 0.98), (0, h)], (0, 0, 0), st, 40)]))]

    def packets():
        g, out = random.Random(3), traces.pan("糖包盒", 0.19, 0.13, 0.06, 0.012, oak(), oak(), 0.004)
        cs = [surface("糖包 " + c, c, "Paper001", 0.1, rough=(0.45, 0.65)) for c in ("#c9c2b0", "#a88a5f", "#c9c2b0", "#7f8f78")]
        out += [put(box("糖包", (0, 0, 0), (0.011, 0.062, 0.0045), cs[i % 4], r=0.0015), (-0.08 + 0.0105 * i, g.uniform(-0.02, 0.02), 0.052 + g.uniform(-0.004, 0.008)), g.uniform(-8, 8), (g.uniform(60, 80), 0)) for i in range(16)]
        return [group("糖包盒", solid(out))]
    out = stamp("餐巾紙架", napkins, q(-0.4, 0.06), turn + 3) + stamp("調味罐可可", lambda: jar(0.043, 0.17, "#3a2013", 0.55), q(-0.22, 0.08), 0) + stamp("調味罐糖", lambda: jar(0.038, 0.15, "#c9bfa6", 0.62), q(-0.07, 0.09), 0) + stamp("糖包盒", packets, q(0.14, 0.06), turn - 3)
    out += stamp("牛奶保溫壺", lambda: [group("牛奶保溫壺", solid([lathe("牛奶保溫壺", [(0, 0), (0.066, 0), (0.07, 0.006), (0.07, 0.19), (0.055, 0.225), (0.045, 0.235)], (0, 0, 0), brushed(), 48), lathe("保溫壺蓋", [(0.046, 0.23), (0.05, 0.236), (0.05, 0.262), (0.036, 0.272), (0, 0.272)], (0, 0, 0), M("黑塑膠"), 36), slab("保溫壺嘴", (0, -0.055, 0.25), (0.036, 0.034, 0.02), M("黑塑膠"), 0.008, 0.005), tube("保溫壺把", [(0, 0.05, 0.245), (0, 0.105, 0.235), (0, 0.108, 0.11), (0, 0.07, 0.07)], 0.009, M("黑塑膠"))]))], q(0.4, 0.06), turn + 25)
    return out


@part("自助台上面的黑板（留白）")
def chalkboard(p, at, turn, k):
    w, _, h = p["size"]
    out = [box("黑板（留白）", (0, 0, 0), (w - 0.05, 0.014, h - 0.05), board_mat(), r=0)] + [box("黑板框", (0, -0.002, s * (h / 2 - 0.02)), (w, 0.024, 0.04), oak(), r=0.003) for s in (-1, 1)] + [box("黑板框", (s * (w / 2 - 0.02), -0.002, 0), (0.04, 0.024, h - 0.08), oak(True), r=0.003) for s in (-1, 1)]
    return [put(group("黑板（留白）", out), (at[0], 5.785, at[2]), 0, (0, 0.5))]


# ---------- 天花板的東西 ----------
@part("吊燈")
def pendant(p, at, turn, k):
    """黑鐵吊燈：裡面刷白，燈泡從下面看得到"""
    def f():
        b, wh = surface("吊燈黑", "#201f1e", rough=(0.35, 0.5), metal=0.3, dirt=0.25), surface("吊燈裡面", "#c9c2ae", rough=(0.4, 0.55), dirt=0.15)
        out = [lathe("吊燈", [(0.131, 0.0), (0.128, 0.03), (0.108, 0.085), (0.07, 0.13), (0.034, 0.155), (0.022, 0.175), (0.018, 0.2), (0, 0.2)], (0, 0, 0), b, 56), lathe("吊燈裡面", [(0.1295, 0.0005), (0.1262, 0.03), (0.106, 0.083), (0.068, 0.127), (0.02, 0.15)], (0, 0, 0), wh, 56), lathe("燈頭", [(0.016, 0.15), (0.016, 0.105), (0, 0.105)], (0, 0, 0), M("黑塑膠"), 22), rod("吊燈線", (0, 0, 0.2), (0, 0, 3.098 - at[2]), 0.0028, M("黑線"), 10), lathe("吊燈吸盤", [(0, 0), (0.045, 0), (0.05, 0.004), (0.05, 0.022), (0, 0.022)], (0, 0, 3.077 - at[2]), b, 32)]
        return [group("吊燈", solid(out))]
    g = lit("吊燈燈泡", kelvin(2850), {"L1": 62.0, "L2": 115.0})
    return stamp(("吊燈", at[2]), f, at, turn) + stamp("吊燈燈泡", lambda: [lathe("吊燈燈泡", [(0, 0.028), (0.014, 0.0305), (0.025, 0.0395), (0.03, 0.053), (0.0275, 0.068), (0.019, 0.083), (0.0145, 0.096), (0.0145, 0.104)], (0, 0, 0), g, 32)], at, turn)


AIM = {(-3.0, 3.3): ((-4.38, 2.55, 1.7), (-3.42, 2.2, 0.73), (-4.38, 3.95, 1.75), (-3.42, 4.4, 0.73)), (2.6, 2.6): ((3.62, 1.05, 0.45), (3.34, 1.82, 0.5), (3.85, 2.95, 0.4), (4.3, 4.3, 1.1)), (1.0, 7.0): ((-0.1, 8.0, 1.2), (0.42, 5.95, 0.95), (1.55, 7.9, 0.95), (2.05, 5.95, 0.95))}


@part("軌道燈")
def track(p, at, turn, k):
    """天花板的軌道，四顆圓筒投射燈，各照各的"""
    b = surface("吊燈黑", "#201f1e", rough=(0.35, 0.5), metal=0.3, dirt=0.25)
    out = [put(box("軌道", (0, 0, 0), (2.0, 0.035, 0.03), b, r=0.002), at, turn)] + [rod("軌道吊桿", spot(at, turn, x, 0, 0.012), spot(at, turn, x, 0, 3.099 - at[2]), 0.004, b, 10) for x in (-0.9, 0.9)]
    g, power = lit("投射燈的光", kelvin(3000), on(p, 26.0)), rooms.on(p.get("on", []), 105.0, **({"L2": 160.0} if "L2" in p.get("on", []) else {}))
    for i, x in enumerate((-0.75, -0.25, 0.25, 0.75)):
        c = spot(at, turn, x, 0, -0.1)
        t = AIM[(round(at[0], 2), round(at[1], 2))][i]
        d = np.array(t) - np.array(c)
        d /= np.linalg.norm(d)
        yaw, down = math.degrees(math.atan2(d[1], d[0])), math.degrees(math.acos(-d[2]))

        def can():
            return [group("投射燈", [lathe("投射燈", [(0.0, 0.07), (0.03, 0.07), (0.0365, 0.064), (0.0365, -0.07), (0.033, -0.07), (0.031, -0.05), (0, -0.05)], (0, 0, 0), b, 36)])]
        out += stamp("投射燈", can, c, yaw + 90, tilt=(down, 0)) + stamp("投射燈的光", lambda: [lathe("投射燈的光", [(0.029, -0.0505), (0, -0.0505)], (0, 0, 0), g, 28)], c, yaw + 90, tilt=(down, 0))
        out += [rod("投射燈架", (c[0], c[1], at[2] - 0.012), c, 0.006, b, 12)]
        out.append(rooms.beam("投射燈光束", tuple(np.array(c) + d * 0.085), t, power, 3000, 38, 0.7, 0.028))
    return out


@part("天花板的風管")
def duct(p, at, turn, k):
    """露在外面的圓風管：鍍鋅鐵皮，一圈一圈的螺旋縫，幾個出風口"""
    (x, y, z), w = at, p["size"][0]
    m = surface("鍍鋅風管", "#6f7071", rough=(0.36, 0.56), metal=0.85, dirt=0.35, spots=0.3)
    n, prof = int(w / 0.11), []
    for i in range(n):
        a = i * w / n
        prof += [(0.178, a + 0.004), (0.178, a + w / n - 0.008), (0.1825, a + w / n - 0.004), (0.1825, a + w / n)]
    o = lathe("天花板的風管", [(0, 0), *prof, (0, w)], (0, 0, 0), m, 40, sharp=30)
    out = [put(o, (x - w / 2, y, z), 0, (0, 90))]
    for i in range(5):
        q = x - w / 2 + w * (i + 0.5) / 5
        out += [tube("風管吊環", [(q, y + 0.187 * math.cos(a), z + 0.187 * math.sin(a)) for a in np.linspace(0, TAU, 28, endpoint=False)], 0.004, M("鐵灰"), cyclic=True)] + ([rod("風管吊桿", (q, y, z + 0.187), (q, y, 3.099), 0.004, M("鐵灰"), 8)] if z + 0.19 < 3.09 else [])
        if i % 2 == 0:
            out += [box("風管出風口", (q + 0.5, y - 0.128, z - 0.128), (0.4, 0.13, 0.012), black(), r=0.002, tilt=(-45 + 90, 0))] + [box("風管出風口葉片", (q + 0.5, y - 0.136 + 0.0 * j, z - 0.136 + 0.0 * j), (0.37, 0.1, 0.004), M("鐵灰"), r=0.001, tilt=(45, 0)) for j in range(1)]
    return out


@part("監視器")
def domecam(p, at, turn, k):
    out = bank.dome(p, at, turn, k)
    for o in out:
        o.location.z += 3.098 - 2.838
    return out


# ---------- 員工休息室 ----------
@part("員工置物櫃")
def stafflockers(p, at, turn, k):
    return stamp("員工置物櫃", lambda: fu.lockers(5, 0.9, 0.43, 1.8, ("#7f8a86", "#7f8a86", "#8a8f86"), 3, 3), at, turn)


@part("置物櫃上的紙箱")
def lockerbox(p, at, turn, k):
    w, d, h = p["size"]
    return stamp("置物櫃上的紙箱", lambda: ow.carton(w, d, h, 6), (at[0], at[1], at[2] - h / 2 + 0.0005), turn)


@part("疊起來的紙箱")
def cartons(p, at, turn, k):
    out, z = [], 0.001
    for i, (w, d, h, x, t) in enumerate(((0.46, 0.36, 0.34, 0, 0), (0.42, 0.34, 0.3, 0.02, 5), (0.38, 0.32, 0.26, -0.02, -6))):
        out += stamp(("休息室紙箱", i), lambda: ow.carton(w, d, h, 11 + i, used=0.9), spot(at, turn, x, 0.0, z), turn + t)
        z += h + 0.0045
    return out


@part("紙箱上的一捆杯蓋")
def lidsleeve(p, at, turn, k):
    """塑膠袋裝的一條一條杯蓋"""
    def f():
        w = surface("杯蓋白", "#c9c6bc", rough=(0.35, 0.5), dirt=0.06)
        out = [put(lathe("一條杯蓋", [(0, 0)] + [(0.0445 + 0.0013 * (i % 2), 0.0042 * i) for i in range(64)] + [(0, 0.268)], (0, 0, 0), w, 34), (-0.134, -0.07 + 0.094 * j if j < 3 else -0.02, 0.046 if j < 3 else 0.122), 0, (0, 90)) for j in range(3)]
        return [group("一捆杯蓋", out)]
    return stamp("一捆杯蓋", f, (at[0], at[1], at[2] - p["size"][2] / 2 + 0.004), turn)


@part("微波爐上的抽取式面紙")
def tissue(p, at, turn, k):
    return stamp("休息室面紙", lambda: desk.tissue("#8a8f9a"), (at[0], at[1], at[2] - p["size"][2] / 2), turn + 180)


@part("掛牆小桌")
def walldesk(p, at, turn, k):
    w, d, h = p["size"]
    return [slab("掛牆小桌", at, (w, d, h), surface("休息室桌板", "#9a8f7c", "ash_veneer", 0.8, keep=0.2, rough=(0.35, 0.55), dirt=0.3, scratch=("SurfaceImperfections005", 0.5, 0.4)), 0.02, 0.003)] + [box("掛牆小桌封邊", (at[0], at[1] + d / 2 + 0.0006, at[2]), (w - 0.04, 0.0014, h - 0.006), surface("封邊條", "#5d564a", rough=(0.4, 0.55)), r=0)]


@part("掛牆小桌的托架")
def bracket(p, at, turn, k):
    x, y, z = at
    out = []
    for s in (-0.28, 0.28):
        out += [box("小桌托架", (x + s, 5.924, 0.6), (0.03, 0.006, 0.22), M("鐵灰"), r=0.001), box("小桌托架", (x + s, 6.06, 0.709), (0.03, 0.26, 0.006), M("鐵灰"), r=0.001), rod("小桌托架撐", (x + s, 5.93, 0.52), (x + s, 6.16, 0.704), 0.006, M("鐵灰"), 12)]
    return out


@part("保險箱")
def safe(p, at, turn, k):
    """小保險箱：灰鐵、圓鈕、把手（數字留白）"""
    def f():
        g, c = surface("保險箱漆", "#4b4f50", "Plastic012A", 0.14, detail=0.3, rough=(0.4, 0.58), bump=0.00015, dirt=0.3, scratch=("Scratches002", 0.4, 0.5)), M("舊鍍鉻")
        out = [box("保險箱", (0, 0.006, 0.21), (0.38, 0.348, 0.42), g, r=0.006), box("保險箱門", (0, -0.174, 0.21), (0.34, 0.016, 0.38), g, r=0.004), lathe("保險箱轉盤", [(0.036, 0), (0.036, 0.008), (0.03, 0.012), (0.018, 0.024), (0, 0.024)], (-0.03, -0.182, 0.25), c, 40, tilt=(90, 0)), rod("保險箱把手", (0.08, -0.182, 0.24), (0.08, -0.205, 0.24), 0.01, c, 18), rod("保險箱把手", (0.08, -0.205, 0.24), (0.08, -0.205, 0.17), 0.008, c, 18)]
        out += [rod("保險箱鉸鏈", (-0.176, -0.184, z - 0.03), (-0.176, -0.184, z + 0.03), 0.006, g, 14) for z in (0.09, 0.33)]
        return [group("保險箱", solid(out))]
    return stamp("保險箱", f, at, turn)


@part("排班用的螢幕")
def rota(p, at, turn, k):
    """舊螢幕，畫面是一格一格的班表（沒有字）"""
    def f():
        s = litscreen("班表畫面", lambda: screen_art("班表", 3, 460, 280), {"L1": 1.7, "L2": 1.7, "L3": 1.5})
        out = [card("班表畫面（留白）", 0.385, 0.234, s, (0, -0.0262, 0.0)), slab("排班螢幕", (0, 0, 0), (0.42, 0.05, 0.275), M("黑塑膠"), 0.012, 0.006, face="y"), slab("排班螢幕後面", (0, 0.03, 0.0), (0.26, 0.04, 0.17), M("深灰塑膠"), 0.03, 0.012, face="y")]
        return fuse("排班螢幕", out)
    return stamp("排班螢幕", f, at, turn + 180)


@part("排班螢幕的腳")
def rotafoot(p, at, turn, k):
    x, y = at[0], at[1]
    b = M("黑塑膠")
    out = [slab("排班螢幕座", (x, y, 0.7545), (0.2, 0.15, 0.012), b, 0.03, 0.004), slab("排班螢幕柱", (x, y - 0.02, 0.8), (0.05, 0.022, 0.09), b, 0.008, 0.004)]
    return out + stamp("休息室滑鼠", lambda: [group("滑鼠", solid(desk.mouse()))], (x - 0.18, y + 0.16, 0.7478), 170)


@part("公佈欄（留白）")
def corkboard(p, at, turn, k):
    """軟木公佈欄：圖釘釘著幾張空白的單子、一張便條、一張小卡"""
    (x, _, z), (w, _, h) = at, p["size"]
    cork = surface("軟木", "#8f6a45", "Cardboard004", 0.2, detail=0.5, rough=(0.8, 0.95), bump=0.0008, dirt=0.25, grain=3.0)
    out = [box("公佈欄（留白）", (0, 0, 0), (w - 0.03, 0.012, h - 0.03), cork, r=0)] + [box("公佈欄框", (0, -0.002, s * (h / 2 - 0.009)), (w, 0.02, 0.018), M("鋁"), r=0.002) for s in (-1, 1)] + [box("公佈欄框", (s * (w / 2 - 0.009), -0.002, 0), (0.018, 0.02, h - 0.036), M("鋁"), r=0.002) for s in (-1, 1)]
    out = [put(o, (x, 5.931, z), 180, (0, 0.7)) for o in [group("公佈欄（留白）", out)]]
    for i, (a, b, pw, ph, c, kd) in enumerate(((-0.29, 0.06, 0.21, 0.297, "#d0ccbf", "表格"), (-0.05, 0.1, 0.148, 0.21, "#c9cdb0", "橫線"), (0.16, 0.03, 0.21, 0.297, "#d0ccbf", "橫線"), (0.36, 0.14, 0.09, 0.13, "#c9a98a", None), (-0.02, -0.15, 0.075, 0.075, "#c9b75c", None), (0.35, -0.12, 0.105, 0.148, "#d0ccbf", "橫線"))):
        out += [put(o, (x - a, 5.9385, z + b), 180, (0, (3, -2, 1, 5, -6, 2)[i])) for o in fu.pinned(pw, ph, kd, 60 + i, c, pins=True)]
    return out


@part("摺疊小桌")
def foldtable(p, at, turn, k):
    return parcel.foldtable(p, at, turn, k)


@part("塑膠圓凳")
def stools(p, at, turn, k):
    return stamp("休息室圓凳", lambda: goods.roundstool("#44617c"), at, turn)


@part("牆上貼的班表（留白）")
def rosterpaper(p, at, turn, k):
    _, w, h = p["size"]
    return [put(o, (-4.397, at[1], at[2]), 90, (0, -1.2)) for o in fu.pinned(w, h, "表格", 71, "#d0ccbf", pins=False, tape=True)]


@part("燈管")
def tubes(p, at, turn, k):
    """休息室只有一支燈管，偏綠偏白，跟外面的黃光差很多"""
    return rooms.tube_lamp(at, turn, p.get("on", []), k=6000, twin=False, hood=False, name="燈管", power=27.0)


# ---------- 尺寸表沒寫的小東西 ----------
def loose51(S):
    """灑水頭和水管、開關、插座、喇叭、玻璃上的指紋和小貼紙、桌上的水圈、地上的發票"""
    out = []
    # 天花板：消防水管（紅的刷黑了）、灑水頭
    b = surface("水管黑", "#2a2826", rough=(0.45, 0.6), dirt=0.3)
    out += [rod("消防水管", (-4.3, y, 3.02), (4.3, y, 3.02), 0.021, b, 18) for y in (1.5, 6.6)] + [rod("消防水管", (3.9, 0.2, 3.03), (3.9, 8.0, 3.03), 0.03, b, 20)]
    for x in (-2.9, 0.1, 3.1):
        for y in (1.5, 6.6):
            out += [rod("灑水頭管", (x, y, 3.02), (x, y, 2.94), 0.01, b, 12)] + stamp("灑水頭", office.sprinkler, (x, y, 2.94))
    # 喇叭
    out += [o for x, y in ((-1.6, 4.0), (1.4, 1.2)) for o in stamp("吸頂喇叭", lambda: [group("吸頂喇叭", [lathe("吸頂喇叭", [(0, 0), (0.085, 0), (0.09, -0.004), (0.09, -0.02), (0.082, -0.024), (0.08, -0.018), (0, -0.018)][::-1], (0, 0, 0), surface("喇叭網", "#2f2e2c", rough=(0.5, 0.7), dirt=0.2), 44)])], (x, y, 3.098))]
    # 開關、插座
    out += stamp("開關板", lambda: fu.switchplate(4), (-2.394, 6.2, 1.25), 90) + stamp("插座板", fu.outlet, (-2.394, 7.5, 1.1), 90) + [o for x in (0.45, 1.98, 3.02) for o in stamp("插座板", fu.outlet, (x, 8.196, 1.12), 0)] + stamp("插座板", fu.outlet, (-4.396, 7.3, 0.34), 90) + stamp("插座板", fu.outlet, (-3.05, 5.924, 0.95), 180) + stamp("插座板", fu.outlet, (4.396, 1.35, 0.34), -90)
    # 門口：橡膠刮泥墊；玻璃門上兩張小貼紙（留白）
    out += bank.mat({"size": [1.3, 0.8, 0.012]}, (1.3, 0.62, 0.006), 0, 0)
    out += [put(o, (x, -0.0505 + 0.0, z), 0) for x, z, w, h, k_ in ((0.78, 1.42, 0.12, 0.12, "注意"),) for o in goods.poster(w, h, k_, "#5f6f68", 27, False)]
    # 桌上：杯墊、水圈
    ring = surface("水圈", "#3d2a1c", rough=(0.1, 0.25), coat=0.2)
    for x, y, z, r in ((-0.31, 2.58, 0.7502, 0.031), (-3.47, 3.24, 0.7302, 0.04), (3.33, 1.86, 0.5153, 0.03), (-2.7, 0.33, 1.0428, 0.031), (-3.36, 4.5, 0.7302, 0.03)):
        out.append(lathe("水圈", [(r, 0), (r + 0.0016, 0.0003), (r + 0.0034, 0)], (x, y, z), ring, 44))
    # 發票、餐巾紙掉在桌上地上
    out += stamp("發票", lambda: [desk.page("發票（留白）", 0.057, 0.12, desk.paper("橫線", "#d0cdc2", 3), 7, 0.012)], (-0.72, 1.62, 0.7506), 62) + stamp("發票", lambda: [], (1.02, 5.62, 0.9207), 95) + stamp("發票", lambda: [], (0.92, 1.9, 0.0012), 140)
    out += [put(things.paperball("揉掉的餐巾紙", 0.024, traces.thinpaper("餐巾紙", "#c4b08c", 0.4), 7), (-0.64, 2.2, 0.77), 40)]
    # 休息室牆上、收銀機底下的線
    out += [kit.cable("休息室的線", [(-3.3, 5.96, 0.82), (-3.2, 5.94, 0.86), (-3.05, 5.935, 0.92)], 0.003, M("黑線"), None, 0.01, 5, 51), kit.cable("收銀機的線", [(2.1, 6.14, 0.93), (2.2, 6.2, 0.925), (2.3, 6.22, 0.7)], 0.003, M("黑線"), None, 0.01, 5, 52)]
    return out


DO["SET51"]["最後"] = [loose51]

SHELL = {"SET51": cafe_shell}
SKY = {"SET51": {"L1": dict(az=214, el=52), "L2": dict(sky=(0.30, 0.34, 0.6), power=0.06, sunp=0), "L3": dict(sky=(0.36, 0.38, 0.5), power=0.02, sunp=0)}}
