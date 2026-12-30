"""店面篇：店到店取貨小店。門口、寄件台、報到機、櫃檯、四排包裹架、後面收貨的地方、騎樓和對面的街。
尺寸和位置都從 specs/sets.js 來，這裡只決定長什麼樣。店名、招牌、海報、螢幕都是空白的，字後製再貼。"""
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
import rooms
import things
import traces
from bank import brushed, extrude
from common import spot
from goods import card, fuse, litscreen, on, screen_art, solid
from kit import box, group, kelvin, lathe, loft, new, put, rod, slab, surface, tube
from rooms import lit, place, stamp
from things import M, TAU, Wave, plastic, sheet

DO = {"SET41": {}}


def part(*names):
    def w(f):
        for n in names:
            DO["SET41"][n] = f
        return f
    return w


# ---------- 材質 ----------
ORANGE = "#ab5634"


def orange(name="橘色美耐板"):
    """這種店的橘色。只用顏色，不放任何標誌"""
    return surface(name, ORANGE, "Plastic004", 0.6, detail=0.25, rough=(0.26, 0.5), bump=0.0001, dirt=0.34, low=0.6, spots=0.2, smudge=("Fingerprints006", 0.7, 0.5), scratch=("Scratches002", 0.8, 0.4))


def white(name="白色美耐板"):
    return surface(name, "#c6c2b7", "Plastic004", 0.6, detail=0.25, rough=(0.3, 0.46), bump=0.0001, dirt=0.2, low=0.3, smudge=("Fingerprints006", 0.5, 0.4), scratch=("SurfaceImperfections005", 0.7, 0.35))


# ---------- 外殼 ----------
def parcel_shell(S):
    wall = rooms.paint("取貨店牆", "#c8c4b9", dirt=0.24, scuff=0.45, drip=0.08, damp=0.1)
    face = rooms.tiles("取貨店門面磚", "#9a9284", 0.45, 0.225, gap=0.004, grout="#6b6559", vary=0.08, rough=(0.2, 0.36), shift=0.5, dirt=0.45, drip=0.4)
    alu = surface("門面鋁框", "#8f8f8a", rough=(0.3, 0.44), metal=0.95, dirt=0.2, smudge=("Fingerprints006", 0.6, 0.35))
    gl = rooms.glass("門面玻璃", 0.04)
    dfr = surface("後門框漆", "#6f6d66", rough=(0.36, 0.5), dirt=0.3, low=0.4)

    def walls(w):
        return {"店面": (wall, face, alu), "最後面的牆": (face, wall, dfr), "左邊的牆": (wall, wall, None), "右邊的牆": (wall, wall, None)}[w["name"]]

    def hole(w, h):
        n, into = h.get("name") or "", (0, 1, 0)
        if n == "玻璃門框":
            return dict(frame=dict(mat=alu, wide=0.045, deep=0.1), portal=(0.1, into))
        if n == "後門框":
            return dict(frame=dict(mat=dfr, wide=0.05, deep=0.14, sill=surface("門檻石", "#6f6b62", "Granite001A", 0.5, rough=(0.2, 0.4), dirt=0.4)))
        return dict(make=lambda flat, line, t, h: bank.shopglass(flat, line, t, h, alu, gl), portal=(0.1, into))
    out = rooms.shell(S, dict(
        floor={"shop": rooms.tiles("取貨店地磚", "#a59f91", 0.6, 0.6, gap=0.0025, grout="#6f695d", vary=0.04, rough=(0.14, 0.32), tilt=0.004, dirt=0.5, stain="#5f584a", face=("Marble014", 1.7, 0.35)),
               "arcade": rooms.tiles("取貨店騎樓地磚", "#87796a", 0.25, 0.25, gap=0.004, grout="#5a5348", vary=0.13, rough=(0.35, 0.6), dirt=0.65, stain="#4a4234", bump=0.0014, odd=("#7d766c", 0.05))},
        ceil={"shop": rooms.paint("取貨店天花板", "#bdbab0", dirt=0.3, scuff=0, drip=0.0, stain="#8a7f66"), "arcade": rooms.paint("騎樓天花板", "#bdb8aa", dirt=0.5, scuff=0, stain="#7d7052")},
        wall=walls, hole=hole, doors={"玻璃門": bank.glassdoor, "後門": office.firedoor}, stretch={"arcade": ((-20, 20), (-3.3, -0.12))}))
    st = surface("門檻石", "#6f6b62", "Granite001A", 0.5, rough=(0.2, 0.4), dirt=0.4)
    out += [box("樓板", (0, 4.2, -0.06), (4.2, 8.8, 0.1), surface("樓板", "#3f3d39", rough=(0.8, 1.0)), r=0), box("門檻石", (0, -0.06, -0.0045), (4.04, 0.128, 0.01), st, r=0.001)]
    sk = surface("取貨店踢腳", "#6b665b", "Granite001A", 0.6, keep=0.2, rough=(0.2, 0.36), dirt=0.45)
    out += [box("踢腳", (s * 1.894, 4.2, 0.05), (0.012, 8.4, 0.1), sk, r=0.002) for s in (-1, 1)] + [box("踢腳", (x, 8.394, 0.05), (w, 0.012, 0.1), sk, r=0.002) for x, w in ((-0.55, 2.7), (1.78, 0.24))]
    return out


DO["SET41"]["不用做"] = ("對面的騎樓", "對面的店面（留白）", "對面的招牌（留白）", "對面的樓上")


# ---------- 外面的街 ----------
@part("外面")
def street(S):
    """騎樓隔壁兩家、柱子、馬路、對面一排透天店面、路燈"""
    out, st = [], bank.brushed()
    side = rooms.tiles("隔壁外牆磚", "#8f8272", 0.2, 0.2, gap=0.004, grout="#5f584d", vary=0.09, rough=(0.25, 0.45), dirt=0.5, drip=0.4)
    for s in (-1, 1):                                              # 隔壁：一家拉下鐵門，一家是透天的住家大門
        out += [box("隔壁的牆", (s * 2.36, -0.06, 1.7), (0.68, 0.12, 3.4), side, r=0), box("隔壁的牆", (s * 4.5, -0.05, 3.05), (3.6, 0.1, 0.7), side, r=0), box("隔壁的牆", (s * 13.2, -0.06, 1.7), (13.8, 0.12, 3.4), side, r=0)]
        got = bank.shutter({"size": [3.44, 0.03, 2.7]}, (s * 4.5, -0.05, 0), 0, 0)
        out += got
    road = surface("柏油", "#4b4b4a", "Asphalt031", 2.2, keep=0.3, detail=1.0, rough=(0.75, 0.95), bump=0.003, dirt=0.45)
    out.append(new("馬路", [(-40, -14.6, -0.12), (40, -14.6, -0.12), (40, -3.3, -0.12), (-40, -3.3, -0.12)], [(0, 1, 2, 3)], road))
    curb, wh = surface("路緣石", "#8d897e", rough=(0.7, 0.9), dirt=0.55), surface("標線", "#b7b4a8", rough=(0.6, 0.8), dirt=0.5)
    out += [box("路緣石", (0, y, -0.06), (80, 0.14, 0.122), curb, r=0.012) for y in (-3.32, -14.55)]
    out += [box("停車格", (x, -4.6, -0.1192), (0.06, 1.9, 0.0016), wh, r=0) for x in (-2.1, -1.29, -0.47, 0.35, 1.17, 1.99, 2.81)] + [box("停車格", (0.355, -5.58, -0.1191), (4.98, 0.06, 0.0016), wh, r=0)]
    out += [box("雙黃線", (0, -9.0 + s * 0.12, -0.1192), (80, 0.1, 0.0016), surface("黃標線", "#a8873f", rough=(0.6, 0.8), dirt=0.45), r=0) for s in (-1, 1)]
    far, x = [], -20.0
    for i, (w, f, c) in enumerate(((4.4, 3, "#867a6d"), (4.6, 4, "#8d8b82"), (4.2, 3, "#9a8d7c"), (4.8, 4, "#7a6f66"), (4.4, 3, "#a0988a"), (4.2, 5, "#80827c"), (4.6, 3, "#8d8577"), (5.0, 4, "#77716a"), (4.4, 3, "#91887b"))):
        far += bank.shophouse(x + w / 2, w - 0.04, f, c, i + 13)
        x += w
    for i, (sx, c, h) in enumerate(((-9.3, "#1f2124", None), (-6.0, "#a8a498", None), (-5.1, "#7d8284", "#4a4f55"), (-1.4, "#6b1f1c", None), (0.6, "#1f2124", None), (1.5, "#23323f", None), (4.9, "#8a8d8b", None), (8.1, "#7d8284", None))):
        far += stamp(("機車", c, h), lambda: bank.scooter(c, i + 1, h), (sx, -13.6, -0.12), 180 + (i * 7) % 9 - 4, tilt=(0, (i * 5) % 5 - 2))
    far += rooms.tree((-3.6, -13.9, 4.9), (4.4, 3.8, 3.6), 15, 6000, 0.075) + rooms.tree((6.6, -13.9, 5.0), (4.6, 4.0, 3.8), 18, 6000, 0.075)
    pole = surface("電線桿", "#7d7a72", rough=(0.7, 0.9), dirt=0.5)
    for px in (-7.4, 3.2):
        far += [rod("電線桿", (px, -14.6, -0.1), (px, -14.6, 9.4), 0.15, pole, 20, r2=0.1), tube("路燈桿", [(px, -14.5, 6.6), (px, -13.6, 7.4), (px, -12.4, 7.6)], 0.035, M("鐵灰")), slab("路燈", (px, -12.2, 7.58), (0.2, 0.55, 0.09), M("鐵灰"), 0.05, 0.01), new("路燈的光", [(px - 0.08, -12.42, 7.528), (px + 0.08, -12.42, 7.528), (px + 0.08, -11.98, 7.528), (px - 0.08, -11.98, 7.528)], [(3, 2, 1, 0)], lit("路燈的光", kelvin(3400), {"L2": 60.0, "L3": 420.0}))]
    far += [tube("電線", [(-7.4 + 10.6 * t, -14.6 + 0.1 * i, z - 0.4 * 4 * t * (1 - t)) for t in np.linspace(0, 1, 9)], 0.012, M("黑線")) for i, z in enumerate((8.9, 8.5, 7.9))]
    for o in far:                                                  # 這家店的馬路窄一點，對面整排往前挪
        o.location.y += 0.6
    # 我們這一側的路燈
    out += [rod("電線桿", (-6.4, -4.0, -0.1), (-6.4, -4.0, 8.6), 0.14, pole, 20, r2=0.1), slab("路燈", (-5.8, -4.7, 6.9), (0.5, 0.2, 0.09), M("鐵灰"), 0.05, 0.01), new("路燈的光", [(-6.0, -4.78, 6.85), (-5.6, -4.78, 6.85), (-5.6, -4.62, 6.85), (-6.0, -4.62, 6.85)], [(3, 2, 1, 0)], lit("路燈的光", kelvin(3400), {"L2": 60.0, "L3": 420.0}))]
    # 騎樓天花板的燈、鐵捲門的軌道（白天收在上面，兩邊的軌道還是看得到）
    out += [slab("騎樓燈", (x, -1.7, 3.37), (0.3, 0.3, 0.06), M("白塑膠"), 0.14, 0.01) for x in (-5.0, 0.0, 5.0)] + [lathe("騎樓燈的光", [(0, 0), (0.12, 0), (0.12, 0.004), (0, 0.004)], (x, -1.7, 3.334), lit("騎樓燈的光", kelvin(4300), {"L2": 14.0, "L3": 14.0}), 28) for x in (-5.0, 0.0, 5.0)]
    out += [box("鐵捲門軌道", (s * 1.95, -0.14, 1.2), (0.06, 0.07, 2.4), M("鋁"), r=0.003) for s in (-1, 1)]
    return out + far


@part("騎樓的柱子")
def columns(p, at, turn, k):
    w, d, h = p["size"]
    m = rooms.tiles("騎樓柱磚", "#9a8f7e", 0.2, 0.2, gap=0.004, grout="#6a6356", vary=0.09, rough=(0.2, 0.4), dirt=0.5, drip=0.3)
    out = [box("騎樓的柱子", at, (w, d, h), m, r=0.008)]
    for i, (z, a, c) in enumerate(((1.5, 0.21, "#c9b99a"), (1.32, 0.15, "#b3bdc0"), (1.62, 0.12, "#cfc9b6"))[:2 + k]):       # 柱子上貼的小廣告，被撕過
        out += [put(o, (at[0] + (i - 0.8) * 0.13, at[1] + d / 2 + 0.002, z), 180, (0, (3, -5, 8)[i])) for o in fu.pinned(a, a * 1.35, "橫線", 50 + i + k, c, pins=False)]
    return out


@part("騎樓外緣的樑")
def archbeam(p, at, turn, k):
    return [box("騎樓外緣的樑", at, (38, p["size"][1], p["size"][2]), rooms.paint("騎樓樑漆", "#aca592", dirt=0.45, scuff=0, drip=0.5), r=0.008)]


@part("停在騎樓外的機車")
def scooters(p, at, turn, k):
    return bank.scooters(p, at, turn, (k * 3 + 1) % 7 - (4 if at[0] > 0 else 0))


@part("門口招牌（留白）")
def signboard(p, at, turn, k):
    """燈箱招牌：橘色壓克力面、中間一塊白的留給字，鋁框。晚上從裡面亮"""
    (x, y, z), (w, d, h) = at, p["size"]
    a, f, c = M("鋁"), y - d / 2, orange("招牌橘")
    out = [box("招牌箱", (x, y + 0.01, z), (w - 0.01, d - 0.02, h - 0.01), surface("招牌箱側面", "#a9a69c", rough=(0.4, 0.55), dirt=0.4), r=0.004)]
    out += [box("招牌框", (x, y, z + s * (h / 2 - 0.012)), (w, d, 0.024), a, r=0.003) for s in (-1, 1)] + [box("招牌框", (x + s * (w / 2 - 0.012), y, z), (0.024, d - 0.002, h - 0.044), a, r=0.003) for s in (-1, 1)]
    P = lambda x0, x1, z0, z1, q: [(x0, q, z0), (x1, q, z0), (x1, q, z1), (x0, q, z1)]
    A, B = (x - w / 2 + 0.024, x + w / 2 - 0.024, z - h / 2 + 0.024, z + h / 2 - 0.024), (x - 0.95, x + 0.95, z - 0.15, z + 0.15)
    out += [new("招牌面", P(*A, f + 0.012), [(0, 1, 2, 3)], c), new("招牌留白", P(*B, f + 0.0105), [(0, 1, 2, 3)], surface("招牌白", "#cfccc2", rough=(0.3, 0.45), dirt=0.2))]
    dim = lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 2.0, 2), 0.3, 0.7, 0.82, 1.05)
    for o in (new("招牌面的光", P(*A, f + 0.009), [(0, 1, 2, 3)], lit("招牌橘的光", kit.lin("#d0602c"), {"L2": 2.2}, dim)), new("招牌留白的光", P(*B, f + 0.0075), [(0, 1, 2, 3)], lit("招牌白的光", (1, 0.97, 0.92), {"L2": 1.5}, dim))):
        o["only"] = "L2"
        out.append(o)
    return out


@part("拉到一半的鐵捲門")
def halfshutter(p, at, turn, k):
    w, d, h = p["size"]
    out = []
    for o in bank.shutter({"size": [w - 0.04, d, h]}, (at[0], at[1], 0), 0, 0):
        if o.name.startswith("鐵捲門軌道"):                        # 兩邊的軌道白天就在，外面那段已經做了
            kit.bpy.data.objects.remove(o)
        else:
            o.location.z += at[2] - h / 2
            out.append(o)
    return out


# ---------- 櫃檯 ----------
@part("取貨櫃檯")
def counter(p, at, turn, k):
    """客人那面三片橘色板子，檯面白的，邊角被箱子撞缺；店員那面是一格一格的開放櫃"""
    def f():
        w, o, dk = white(), orange(), surface("櫃檯黑腳", "#2a2927", rough=(0.5, 0.7), dirt=0.45)
        n = [box("櫃檯底座", (0, 0.0, 0.04), (2.78, 0.5, 0.08), dk, r=0.002)]
        n += [box("櫃檯前板", (-1.42 + 0.947 * (i + 0.5), -0.268, 0.488), (0.944, 0.03, 0.8), o, r=0.002) for i in range(3)]
        n += [box("櫃檯側板", (s * 1.41, 0.0, 0.49), (0.02, 0.5, 0.82), w, r=0.0015) for s in (-1, 1)] + [box("櫃檯隔板", (x, 0.02, 0.49), (0.018, 0.46, 0.8), w, r=0.0015) for x in (-0.47, 0.47)]
        n += [box("櫃檯背板", (0, -0.243, 0.49), (2.8, 0.012, 0.8), w, r=0), box("櫃檯底板", (0, 0.0, 0.09), (2.8, 0.49, 0.018), w, r=0.001)] + [box("櫃檯層板", (x, 0.03, 0.5), (0.92, 0.42, 0.018), w, r=0.0015) for x in (-0.94, 0.0, 0.94)]
        n += [slab("取貨櫃檯", (0, 0, 0.915), (2.88, 0.64, 0.035), white("取貨檯面"), 0.02, 0.006, seg=6)]
        n += [box("檯面邊條", (0, -0.3195, 0.915), (2.8, 0.003, 0.03), surface("檯面邊條", "#8d8a80", rough=(0.4, 0.55), dirt=0.4), r=0.001)]
        n += cablehole(-0.72, 0.24, 0.9325)
        return [group("取貨櫃檯", solid(n))]
    out = stamp("取貨櫃檯", f, at, turn)
    q = lambda x, y, z: spot(at, turn, x, y, z)
    # 店員那面的格子裡：標籤紙捲、膠帶、寄件袋、別人退的包裹、水壺、抽取式衛生紙
    for i, (x, y, z) in enumerate(((-1.2, 0.08, 0.1), (-1.08, 0.1, 0.1), (-1.19, 0.09, 0.182), (-0.98, 0.07, 0.1), (-1.25, 0.1, 0.51), (-1.13, 0.08, 0.51))):
        out += stamp(("標籤紙捲", i % 2), lambda: labelroll(i % 2), q(x, y, z), i * 40)
    for i, (x, z, n) in enumerate(((-0.72, 0.1, 3), (-0.75, 0.51, 2))):
        out += [o for j in range(n) for o in stamp("膠帶捲橫", lambda: taperoll(), q(x + 0.006 * j, 0.06, z + 0.05 * j), 13 * j)]
    for i, (j, x, y, z, t) in enumerate(((4, -0.2, 0.05, 0.1, 4), (11, -0.18, 0.06, 0.131, -9), (3, 0.16, 0.06, 0.1, 86), (9, -0.24, 0.06, 0.51, 3), (10, 0.18, 0.05, 0.51, 12), (13, 1.1, 0.06, 0.1, -5), (0, 0.76, 0.05, 0.1, 7), (6, 0.76, 0.05, 0.172, -8))):
        key, mk, _ = goods.bag(j)
        out += stamp(key, mk, q(x, y, z), turn + t)
    out += stamp("面紙盒", lambda: desk.tissue(), q(0.7, 0.1, 0.51), 176) + stamp("店員水壺", lambda: desk.flask("#5d6f6a"), q(1.24, 0.1, 0.51), 40) + stamp(("零食袋", "#a3472f"), lambda: desk.snack("#a3472f"), q(1.02, 0.08, 0.512), 70)
    return out


def cablehole(x, y, z=0.0):
    """檯面上的出線孔：一圈黑塑膠，中間是洞。線一定要鑽進去，不可以在檯面上突然斷掉"""
    return [lathe("出線孔", [(0.03, -0.0003), (0.03, 0.0019), (0.022, 0.0019), (0.0215, 0.0007)], (x, y, z), M("黑塑膠"), 32), lathe("出線孔裡面", [(0.0218, 0.0007), (0, 0.0007)], (x, y, z), surface("出線孔裡面", "#060606", rough=(0.9, 1.0)), 32)]


def labelroll(s=0):
    """一捲空白標籤紙，躺著或立著"""
    pp = surface("標籤紙捲", "#cbc8be", "Paper001", 0.1, rough=(0.45, 0.6), dirt=0.08)
    prof = [(0.02, 0.0), (0.045, 0.0)] + [(0.046 + 0.0002 * (i % 2), 0.002 + 0.0045 * i) for i in range(17)] + [(0.045, 0.078), (0.02, 0.078), (0.02, 0.0)]
    return [group("標籤紙捲", [lathe("標籤紙捲", prof, (0, 0, 0), pp, 48), lathe("紙捲芯", [(0.02, 0.0005), (0.0185, 0.0005), (0.0185, 0.0775), (0.02, 0.0775)], (0, 0, 0), M("紙芯"), 32)])]


def taperoll(w=0.048, color="#a9845a"):
    """一捲封箱膠帶，躺著"""
    t = surface("膠帶 " + color, color, rough=(0.1, 0.22), dirt=0.12, coat=0.3)
    return [group("膠帶捲", [lathe("膠帶捲", [(0.0385, 0), (0.054, 0), (0.0545, 0.001), (0.0545, w - 0.001), (0.054, w), (0.0385, w), (0.0385, 0)], (0, 0, 0), t, 56), lathe("膠帶芯", [(0.0384, 0.0004), (0.0355, 0.0004), (0.0355, w - 0.0004), (0.0384, w - 0.0004)], (0, 0, 0), M("紙芯"), 44)])]


@part("收銀螢幕")
def pos(p, at, turn, k):
    """觸控收銀機：螢幕往後仰、矮矮的底座，線從背後鑽進檯面的出線孔"""
    def f():
        bk, dg = M("黑塑膠"), M("深灰塑膠")
        out = [card("收銀畫面", 0.336, 0.206, litscreen("收銀畫面", lambda: screen_art("收銀", 3, 520, 320), on(p, 1.5)), (0, -0.0318, 0.268), 0, (-14, 0))]
        out += [slab("收銀螢幕", (0, -0.013, 0.27), (0.372, 0.034, 0.246), bk, 0.012, 0.005, face="y", tilt=(-14, 0)), slab("收銀螢幕後面", (0, 0.022, 0.262), (0.22, 0.045, 0.15), dg, 0.03, 0.012, face="y", tilt=(-14, 0))]
        out += [loft("收銀機腳", [[(math.copysign(abs(math.cos(q)) ** 0.5, math.cos(q)) * a, y + math.copysign(abs(math.sin(q)) ** 0.5, math.sin(q)) * b, z) for q in np.linspace(0, TAU, 32, endpoint=False)] for z, a, b, y in ((0.0, 0.11, 0.1, 0.03), (0.012, 0.11, 0.1, 0.03), (0.022, 0.1, 0.088, 0.032), (0.03, 0.045, 0.03, 0.05), (0.12, 0.035, 0.018, 0.052), (0.2, 0.05, 0.018, 0.045))], dg, sharp=50)]
        out += [box("收銀機燈號", (0.165, -0.0545, 0.158), (0.008, 0.001, 0.002), surface("螢幕燈號", "#5a8f6a", rough=(0.3, 0.5)), r=0), tube("收銀機線", [(0.02, 0.055, 0.052), (0.034, 0.1, 0.034), (0.052, 0.138, 0.0085), (0.064, 0.156, 0.0062), (0.07, 0.168, 0.0012), (0.071, 0.17, -0.012)], 0.0032, M("黑線"))]
        out += cablehole(0.07, 0.172)
        return fuse("收銀螢幕", out)
    return stamp("收銀螢幕", f, at, turn)


@part("掃描槍")
def scanner(p, at, turn, k):
    """條碼掃描槍插在立架上，捲捲的線"""
    def f():
        g, bk = plastic("#54575a"), M("黑塑膠")
        ell = lambda y, z, a, b, tilt=0.0, n=28: [(math.copysign(abs(math.cos(q)) ** 0.62, math.cos(q)) * a, y + math.sin(tilt) * math.copysign(abs(math.sin(q)) ** 0.62, math.sin(q)) * b, z + math.cos(tilt) * math.copysign(abs(math.sin(q)) ** 0.62, math.sin(q)) * b) for q in np.linspace(0, TAU, n, endpoint=False)]
        out = [loft("掃描槍", [ell(-0.092, 0.178, 0.033, 0.021), ell(-0.086, 0.178, 0.036, 0.024), ell(-0.05, 0.18, 0.031, 0.024), ell(0.0, 0.184, 0.026, 0.024), ell(0.034, 0.184, 0.024, 0.022), ell(0.05, 0.18, 0.016, 0.014)], g, sharp=50)]
        out += [loft("掃描槍握把", [[(math.copysign(abs(math.cos(q)) ** 0.7, math.cos(q)) * a, y + math.sin(q) * b, z) for q in np.linspace(0, TAU, 28, endpoint=False)] for z, y, a, b in ((0.176, 0.014, 0.018, 0.024), (0.14, 0.02, 0.0155, 0.02), (0.09, 0.03, 0.0165, 0.021), (0.052, 0.036, 0.0175, 0.022), (0.046, 0.036, 0.014, 0.018))], bk, sharp=50)]
        out += [slab("掃描窗", (0, -0.0925, 0.178), (0.054, 0.003, 0.03), surface("掃描窗", "#2a0c0c", rough=(0.05, 0.1), coat=0.5), 0.008, 0.001, face="y"), slab("掃描槍扳機", (0, -0.006, 0.146), (0.012, 0.012, 0.028), plastic("#9a8a3a"), 0.004, 0.003, face="y")]
        out += [lathe("掃描槍座", [(0, 0), (0.052, 0), (0.054, 0.004), (0.048, 0.014), (0.016, 0.022), (0, 0.022)], (0, 0.012, 0), bk, 40), tube("掃描槍架", [(0, 0.012, 0.018), (0, 0.004, 0.06), (0, -0.012, 0.11), (0, -0.026, 0.148)], 0.0072, bk), slab("掃描槍托", (0, -0.03, 0.152), (0.05, 0.062, 0.008), bk, 0.012, 0.003)]
        # 捲線的尾巴拉直，繞過收銀機的底座，鑽進收銀機後面那個出線孔（位置是照店裡這兩台的擺法算的）
        T = np.linspace(0, 1, 170)
        r = lambda t: 0.0055 * min(1, (1 - t) * 12)
        coil = [(0.0 + 0.05 * t + r(t) * math.cos(TAU * 17 * t), 0.04 + 0.13 * t, 0.045 - 0.04 * min(1, t * 2.4) + 0.001 + r(t) + r(t) * math.sin(TAU * 17 * t)) for t in T]
        tail = [(0.075, 0.186), (0.11, 0.206), (0.19, 0.24), (0.28, 0.252), (0.37, 0.241), (0.425, 0.219)]
        out.append(tube("掃描槍線", coil[:-1] + [(x, y, 0.0022) for x, y in tail] + [(0.4405, 0.2075, 0.0042), (0.4495, 0.2005, 0.001), (0.4505, 0.1995, -0.012)], 0.0019, M("黑線"), res=3))
        return [group("掃描槍", solid(out))]
    return stamp("掃描槍", f, at, turn)


@part("標籤機")
def labeler(p, at, turn, k):
    """印標籤的機器：正面一道出紙口，吐出一張剛印好的"""
    def f():
        a, b = plastic("#4a4d50"), plastic("#8b8c88")
        prof = [(-0.12, 0.0), (0.12, 0.0), (0.12, 0.13), (0.1, 0.165), (0.03, 0.176), (-0.05, 0.168), (-0.1, 0.13), (-0.12, 0.11)]
        out = [extrude("標籤機", prof, 0.2, a, 0.008), box("標籤機縫", (0, 0.002, 0.094), (0.2024, 0.238, 0.002), M("黑塑膠"), r=0), box("標籤機側板", (0.1006, 0.02, 0.05), (0.002, 0.17, 0.07), b, r=0.001), box("標籤機側板", (-0.1006, 0.02, 0.05), (0.002, 0.17, 0.07), b, r=0.001)]
        out += [box("出紙口", (0, -0.1202, 0.087), (0.124, 0.004, 0.008), M("亮黑"), r=0.001), slab("標籤機面板", (0.062, -0.112, 0.138), (0.05, 0.004, 0.02), b, 0.005, 0.001, face="y", tilt=(-38, 0)), box("標籤機燈號", (0.05, -0.1145, 0.1385), (0.006, 0.002, 0.004), lit("標籤機燈號", (0.15, 1.0, 0.35), rooms.on(["L1", "L2"], 3.0)), r=0, tilt=(-38, 0))]
        w = Wave(3)
        out.append(sheet("印好的標籤", lambda u, v: ((u - 0.5) * 0.1, -0.12 - 0.125 * v, 0.0865 - 0.068 * v ** 1.6 + 0.0016 * w(u * 0.7 + v)), 12, 20, goods.labelmat(5), 0.0002, uv=lambda u, v: (u, v)))
        return fuse("標籤機", out)
    return stamp("標籤機", f, at, turn)


@part("膠帶台")
def dispenser(p, at, turn, k):
    """重的膠帶切割台：灰底座、一捲膠帶、鋸齒刀片，扯出來一小截黏在刀口"""
    def f():
        a = plastic("#3d4144")
        out = [extrude("膠帶台", [(-0.1, 0.0), (0.1, 0.0), (0.1, 0.03), (0.085, 0.062), (0.06, 0.066), (0.052, 0.03), (0.0, 0.03), (-0.012, 0.05), (-0.062, 0.058), (-0.088, 0.072), (-0.1, 0.066)], 0.066, a, 0.004)]
        t = surface("膠帶 #a9845a", "#a9845a", rough=(0.1, 0.22), dirt=0.12, coat=0.3)
        ring = lambda n, pr, m: put(lathe(n, pr, (0, 0, 0), m, 56), (0, 0.03, 0.088), 0, (0, 90))
        out += [ring("膠帶台的膠帶", [(0.0385, -0.024), (0.053, -0.024), (0.053, 0.024), (0.0385, 0.024), (0.0385, -0.024)], t), ring("膠帶芯", [(0.0384, -0.0236), (0.035, -0.0236), (0.035, 0.0236), (0.0384, 0.0236)], M("紙芯")), ring("膠帶輪", [(0.0, -0.026), (0.034, -0.026), (0.034, 0.026), (0, 0.026)], plastic("#8b8c88"))]
        out += [box("膠帶台側板", (s * 0.0305, 0.045, 0.06), (0.004, 0.07, 0.06), a, r=0.002) for s in (-1, 1)]
        out.append(sheet("拉出來的膠帶", lambda u, v: ((u - 0.5) * 0.046, 0.022 - 0.12 * v, 0.1405 - 0.0665 * v + 0.001 * math.sin(9 * v)), 4, 14, t, 0.0002))
        out += [box("膠帶刀片", (0, -0.0985, 0.0725), (0.054, 0.003, 0.012), M("不鏽鋼"), r=0.0004, tilt=(24, 0))] + [box("膠帶刀齒", (-0.0255 + 0.003 * i, -0.0998, 0.0795), (0.0019, 0.0014, 0.0035), M("不鏽鋼"), r=0, tilt=(24, 45)) for i in range(18)]
        return [group("膠帶台", solid(out))]
    return stamp("膠帶台", f, at, turn)


@part("櫃檯上的筆")
def pen(p, at, turn, k):
    return stamp(("筆", "#22262e"), lambda: [group("筆", desk.pen("#22262e"))], (at[0], at[1], at[2] - 0.006), turn)


def tinted(tone):
    """灰模的深淺換成寄件袋的顏色"""
    return "#2b2c2e" if tone < 0.38 else "#77797b" if tone < 0.55 else "牛皮" if tone < 0.71 else "#b9b6ae"


@part("櫃檯上待上架的包裹", "自助寄件籃裡的包裹")
def loosebag(p, at, turn, k):
    (w, d, h), t = p["size"], p.get("tone", 0.5)
    s = int(abs(at[0] * 97 + at[1] * 31 + at[2] * 13)) % 17
    return stamp(("散的寄件袋", w, d, h, t), lambda: goods.mailer(w + 0.03, d + 0.05, h * 0.82, tinted(t), s + 21, soft=0.7), (at[0], at[1], at[2] - h / 2), turn)


@part("櫃檯上的立牌（留白）")
def standee(p, at, turn, k):
    return bank.standee(p, at, turn, k)


@part("收零錢的盤子")
def cointray(p, at, turn, k):
    """找零錢的塑膠盤：一根一根的軟膠刺，上面三個銅板"""
    w, d, h = p["size"]
    m = surface("零錢盤", "#40565c", rough=(0.36, 0.52), dirt=0.35, scratch=("Scratches002", 0.3, 0.4))
    out = [slab("零錢盤", (0, 0, 0.003), (w, d, 0.006), m, 0.016, 0.002)] + [box("零錢盤邊", (0, s * (d / 2 - 0.005), 0.0085), (w - 0.026, 0.008, 0.013), m, r=0.003) for s in (-1, 1)] + [box("零錢盤邊", (s * (w / 2 - 0.005), 0, 0.0085), (0.008, d - 0.026, 0.013), m, r=0.003) for s in (-1, 1)]
    out += [rod("零錢盤膠刺", (x, y, 0.005), (x, y, 0.0105), 0.0016, m, 8, r2=0.0011) for x in np.linspace(-w / 2 + 0.018, w / 2 - 0.018, 17) for y in np.linspace(-d / 2 + 0.018, d / 2 - 0.018, 11)]
    q = [put(o, (x, y, 0.0107)) for x, y, r, c in ((-0.03, 0.01, 0.013, "#7f7d76"), (0.005, -0.022, 0.011, "#86847c"), (0.038, 0.016, 0.01, "#7a5a34")) for o in [bank.coin(r, c, int(r * 900))]]
    return [put(group("收零錢的盤子", out + q), (at[0], at[1], at[2] - h / 2), turn)]


@part("塑膠圓凳")
def stools(p, at, turn, k):
    c = "#44617c" if "店員" in p["name"] else "#96342c"
    return stamp(("圓凳", c), lambda: goods.roundstool(c), at, turn)


@part("櫃檯上方的吊牌（留白）")
def hanging(p, at, turn, k):
    """櫃檯上面吊著的燈箱：橘框白面，兩支吊桿"""
    (x, y, z), (w, d, h) = at, p["size"]
    g = lit("吊牌燈箱", (1.0, 0.97, 0.93), {"L1": 0.85, "L2": 0.6}, lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 3.0, 2), 0.3, 0.7, 0.88, 1.04))
    out = [box("吊牌箱", (0, 0, 0), (w, d - 0.008, h), orange("吊牌橘"), r=0.006)] + [box("吊牌面（留白）", (0, s * (d / 2 - 0.003), 0), (w - 0.05, 0.004, h - 0.05), g, r=0.001) for s in (-1, 1)]
    out += [rod("吊牌吊桿", (s * w * 0.38, 0, h / 2 - 0.005), (s * w * 0.38, 0, 2.95 - z), 0.005, M("鋁"), 14) for s in (-1, 1)] + [lathe("吊桿座", [(0, 0), (0.024, 0), (0.026, 0.004), (0.008, 0.02), (0, 0.02)][::-1], (s * w * 0.38, 0, 2.93 - z), M("白塑膠"), 24) for s in (-1, 1)]
    return [put(group("櫃檯上方的吊牌（留白）", out), at, turn + 0.6)]


# ---------- 包裹架 ----------
LEVEL = (0.12, 0.55, 0.98, 1.41, 1.84)


def parcelrack():
    """免螺絲鐵架：白灰色立柱上一排孔、鐵層板前緣往下摺，貼著一條標籤（空白）"""
    s, pl, k = surface("鐵架白漆", "#aeaca3", "Plastic012A", 0.14, detail=0.25, rough=(0.36, 0.54), bump=0.00012, dirt=0.3, low=0.35, scratch=("Scratches002", 0.6, 0.4)), surface("鐵層板", "#a3a198", rough=(0.36, 0.52), metal=0.15, dirt=0.35, scratch=("Scratches002", 0.5, 0.5), smudge=("Fingerprints006", 0.6, 0.3)), M("橡膠黑")
    strip, tag, g, out, W, D, H = surface("層板標籤條", "#c9c6bb", rough=(0.25, 0.42), dirt=0.2), desk.paper(None, "#cdc7b2", 3), random.Random(5), [], 0.93, 0.45, 2.1
    for x in (-1, 1):
        for y in (-1, 1):
            X, Y = x * W / 2, y * D / 2
            out += [box("架子立柱", (X - x * 0.001, Y - y * 0.018, H / 2), (0.002, 0.034, H), s, r=0), box("架子立柱", (X - x * 0.018, Y - y * 0.001, H / 2), (0.034, 0.002, H), s, r=0), box("架子腳", (X - x * 0.017, Y - y * 0.017, 0.004), (0.042, 0.042, 0.008), k, r=0.001)]
            out += [slab("架子孔", (X - x * 0.018, Y + y * 0.0002, z), (0.009, 0.0008, 0.02), k, 0.004, 0.0001, face="y", seg=3) for z in np.arange(0.05, H, 0.05)]
    for z in LEVEL:
        out += [box("層板", (0, 0, z + 0.0138), (W - 0.006, D - 0.006, 0.0024), pl, r=0)] + [box("層板前緣", (0, y * (D / 2 - 0.003), z), (W - 0.072, 0.0024, 0.03), pl, r=0.0004) for y in (-1, 1)] + [box("層板前緣", (x * (W / 2 - 0.003), 0, z), (0.0024, D - 0.072, 0.03), pl, r=0.0004) for x in (-1, 1)]
        out.append(box("層板標籤條", (0, -D / 2 + 0.0008, z), (W - 0.09, 0.0012, 0.024), strip, r=0))
        out += [box("層板標籤（留白）", (x + g.uniform(-0.03, 0.03), -D / 2 - 0.0002, z + g.uniform(-0.001, 0.001)), (0.05, 0.0006, 0.019), tag, r=0, tilt=(0, g.uniform(-2, 2))) for x in (-0.3, 0.02, 0.31)]
    return [group("包裹鐵架", out)]


@part("包裹鐵架")
def racks(p, at, turn, k):
    return stamp("包裹鐵架", parcelrack, at, turn)


def shelfful(seed):
    """一座架子上放了什麼：[(做分身用的 key, 怎麼做, (x, y, z), 轉, 倒)]。有的整疊、有的立著、有的是箱子，也有剛被領走的空格"""
    g, out = random.Random(seed * 37 + 11), []
    W, D = 0.9, 0.42
    for n, z0 in enumerate(LEVEL):
        z0, top, x = z0 + 0.0152, 0.385 if n < 4 else 0.62, -W / 2 + g.uniform(0.0, 0.03)
        while W / 2 - x > 0.17:
            free, r = W / 2 - x, g.random()
            if r < 0.13:                                           # 空的
                x += g.uniform(0.08, 0.2)
                continue
            if r < 0.40:                                           # 箱子，上面再疊一件
                fit = [i for i, (w, d, h) in enumerate(goods.CASE) if w <= free + 0.01 and d <= D and h <= top]
                if not fit:
                    break
                i = g.choice(fit)
                key, mk, (w, d, h) = goods.case(i)
                y, t = -D / 2 + d / 2 + g.uniform(-0.02, 0.05), g.uniform(-5, 5) + 180 * (g.random() < 0.2)
                y = min(y, D / 2 - d / 2 + 0.01)
                out.append((key, mk, (x + w / 2, y, z0), t, (0, 0)))
                z, w0 = z0 + h + 0.006, w
                if top - h > 0.13 and g.random() < 0.75:
                    more = [i for i in range(len(goods.BAG)) if goods.SIZE[i][0] <= w0 + 0.06 and goods.SIZE[i][2] < top - h - 0.02]
                    for i in g.sample(more, min(len(more), g.randint(1, 3))):
                        key, mk, (bw, bd, bh) = goods.bag(i)
                        if z + bh > z0 + top:
                            break
                        out.append((key, mk, (x + w0 / 2 + g.uniform(-0.02, 0.02), y + g.uniform(-0.02, 0.02), z), g.uniform(-14, 14) + 180 * g.randrange(2), (0, 0)))
                        z += bh * 0.92
                x += w0 + g.uniform(0.006, 0.03)
            elif r < 0.62:                                         # 立著，標籤朝外，一件靠一件
                fit = [i for i in range(len(goods.BAG)) if goods.SIZE[i][0] <= free + 0.01 and goods.SIZE[i][1] <= top - 0.015 and goods.SIZE[i][2] < 0.08]
                if not fit:
                    break
                y, wide, lean = D / 2 - 0.02, 0, g.uniform(6, 13)
                row = []
                while y > -D / 2 + 0.09 and len(row) < 6:
                    i = g.choice(fit)
                    key, mk, (bw, bd, bh) = goods.bag(i)
                    wide = max(wide, bw)
                    row.append((key, mk, bw, bd, y, bh))
                    y -= bh * 0.86 + 0.004
                back = D / 2 - 0.02
                for key, mk, bw, bd, y, bh in row:
                    a = math.radians(90 - lean)
                    out.append((key, mk, (x + wide / 2 + g.uniform(-0.012, 0.012), y - 0.06 + bd / 2 * math.cos(a), z0 + bd / 2 * math.sin(a) + 0.001), g.uniform(-3, 3), (90 - lean, 0)))
                x += wide + g.uniform(0.004, 0.02)
            else:                                                  # 一疊袋子，大的在下面
                fit = [i for i in range(len(goods.BAG)) if min(goods.SIZE[i][:2]) <= free + 0.02]
                pick = sorted(g.sample(fit, min(len(fit), g.randint(2, 7))), key=lambda i: -goods.SIZE[i][0] * goods.SIZE[i][1] * g.uniform(0.75, 1.25))
                z, wide = z0, 0
                for i in pick:
                    key, mk, (bw, bd, bh) = goods.bag(i)
                    if z + bh > z0 + top:
                        continue
                    t = 90 if bw > free or (bd <= free and g.random() < 0.25) else 0
                    fw, fd = (bd, bw) if t else (bw, bd)
                    if fw > free + 0.03:
                        continue
                    wide = max(wide, fw)
                    out.append((key, mk, [x + fw / 2, max(-D / 2 + fd / 2 - 0.02, -0.02) + g.uniform(-0.015, 0.02), z], t + g.uniform(-7, 7) + 180 * g.randrange(2), (g.uniform(-1.2, 1.2), g.uniform(-1.2, 1.2))))
                    z += bh * 0.9
                x += (wide or 0.12) + g.uniform(0.004, 0.025)
    return out


@part("架上的包裹")
def shelfparcels(p, at, turn, k):
    out = []
    for key, mk, (x, y, z), t, tilt in shelfful(p.get("seed", 0) + k):
        out += stamp(key, mk, spot(at, turn, x, y, z), turn + t, tilt=tilt)
    return out


@part("貨架編號牌（留白）")
def racknumber(p, at, turn, k):
    w, d, h = p["size"]
    out = [slab("貨架編號牌", (0, 0, 0), (w, 0.005, h), surface("編號牌白", "#cac7bc", rough=(0.25, 0.4), dirt=0.2), 0.012, 0.001, face="y"), box("編號牌橘條", (0, -0.0028, h / 2 - 0.022), (w - 0.004, 0.0008, 0.036), orange(), r=0)]
    out += [rod("編號牌鉤", (s * (w / 2 - 0.02), 0.002, h / 2 - 0.012), (s * (w / 2 - 0.02), 0.012, h / 2 + 0.02), 0.0014, M("舊鍍鉻"), 8) for s in (-1, 1)]
    return [put(group("貨架編號牌（留白）", out), at, turn, (0, (-1.5, 1.0)[at[0] > 0]))]


# ---------- 寄件區 ----------
@part("寄件台")
def packtable(p, at, turn, k):
    """包東西的桌子：白檯面被刀片割過，黑鐵腳，下層放攤平的紙箱"""
    def f():
        st, w = M("黑烤漆"), white("寄件檯面")
        out = [slab("寄件台", (0, 0, 0.885), (1.3, 0.5, 0.03), w, 0.012, 0.003)] + [box("寄件台腳", (x * 0.61, y * 0.21, 0.435), (0.04, 0.04, 0.87), st, r=0.003) for x in (-1, 1) for y in (-1, 1)]
        out += [box("寄件台橫料", (0, y * 0.21, 0.85), (1.18, 0.03, 0.04), st, r=0.002) for y in (-1, 1)] + [box("寄件台橫料", (x * 0.61, 0, z), (0.03, 0.38, 0.04), st, r=0.002) for x in (-1, 1) for z in (0.85, 0.2)]
        out += [box("寄件台下層", (0, 0.02, 0.225), (1.18, 0.42, 0.018), surface("寄件台層板", "#8d8576", "plywood", 0.8, keep=0.35, rough=(0.6, 0.8), dirt=0.4), r=0.002)]
        # 攤平還沒摺的紙箱一疊
        g = random.Random(4)
        for i in range(11):
            out.append(put(box("攤平的紙箱", (0, 0, 0), (0.6 - 0.02 * (i % 3), 0.32 - 0.015 * (i % 4), 0.0058), M("紙箱"), r=0.0006), (0.2 + g.uniform(-0.012, 0.012), 0.03 + g.uniform(-0.012, 0.012), 0.238 + 0.0066 * i), g.uniform(-2.5, 2.5)))
        return [group("寄件台", out)]
    out = stamp("寄件台", f, at, turn)
    q = lambda x, y, z: spot(at, turn, x, y, z)
    key, mk, _ = goods.case(1)
    out += stamp(key, mk, q(-0.42, 0.04, 0.2355), turn + 8) + stamp("美工刀", knife, q(-0.02, -0.1, 0.9005), turn + 24)
    return out


def knife():
    """美工刀"""
    a, s = plastic("#a5532c"), M("不鏽鋼")
    return [group("美工刀", [slab("美工刀", (0, 0, 0.006), (0.021, 0.125, 0.011), a, 0.008, 0.003), box("美工刀片", (0, -0.075, 0.0062), (0.009, 0.034, 0.0006), s, r=0), box("美工刀鈕", (0, -0.012, 0.0128), (0.01, 0.018, 0.004), M("黑塑膠"), r=0.0015)])]


@part("自助寄件機")
def selfprint(p, at, turn, k):
    """自己掃碼印單子的機器：下面一台印表機，上面一片平板"""
    def f():
        a, bk = plastic("#b9b6ac"), M("黑塑膠")
        out = [card("寄件畫面", 0.232, 0.3, litscreen("寄件畫面", lambda: screen_art("寄件", 5), on(p, 1.7)), (0, 0.0058, 0.372), 0, (-12, 0)), slab("寄件平板", (0, 0.022, 0.372), (0.262, 0.018, 0.336), bk, 0.016, 0.004, face="y", tilt=(-12, 0))]
        out += [slab("寄件印表機", (0, 0, 0.1), (0.34, 0.26, 0.2), a, 0.02, 0.01), box("印表機縫", (0, -0.002, 0.132), (0.342, 0.262, 0.0025), M("鐵灰"), r=0), box("印表機出紙口", (0, -0.1305, 0.09), (0.13, 0.003, 0.008), M("亮黑"), r=0.001)]
        out += [box("平板支架", (0, 0.075, 0.24), (0.06, 0.02, 0.2), bk, r=0.004, tilt=(-6, 0)), slab("掃碼窗", (0.11, -0.1305, 0.05), (0.05, 0.004, 0.03), M("亮黑"), 0.006, 0.001, face="y")]
        w = Wave(8)
        out.append(sheet("印好的寄件單", lambda u, v: ((u - 0.5) * 0.1, -0.13 - 0.07 * v, 0.0895 - 0.055 * v ** 2 + 0.0012 * w(u + v)), 10, 14, goods.labelmat(2), 0.0002))
        return fuse("自助寄件機", out)
    return stamp("自助寄件機", f, at, turn)


@part("一疊寄件袋")
def bagpile(p, at, turn, k):
    """一疊還沒用的寄件袋：扁扁的、滑滑的，疊得歪歪的"""
    def f():
        (w, d, h), g, m, a = p["size"], random.Random(3), goods.film("#77797b", crease=0.0008), Wave(5)
        out = [put(box("寄件袋疊", (0, 0, 0), (w - 0.004, d - 0.004, 0.0035), m, r=0.0008), (g.uniform(-0.006, 0.006), g.uniform(-0.006, 0.006), 0.002 + 0.0042 * i), g.uniform(-2.5, 2.5)) for i in range(5)]
        out.append(sheet("寄件袋最上面", lambda u, v: ((u - 0.5) * w, (v - 0.5) * d, 0.0236 + 0.0022 * (1 + a(u * 1.4 + v)) + 0.02 * max(0, u + v - 1.6) ** 1.5), 30, 26, m, 0.0003))
        return [group("一疊寄件袋", solid(out))]
    return stamp("一疊寄件袋", f, (at[0], at[1], at[2] - p["size"][2] / 2), turn)


@part("寄件台上的奇異筆")
def marker(p, at, turn, k):
    def f():
        b, c = plastic("#c3bfb2"), M("黑塑膠")
        return [put(group("奇異筆", [lathe("奇異筆", [(0, 0), (0.0062, 0.0005), (0.0066, 0.004), (0.0066, 0.085), (0.0058, 0.088)], (0, 0, 0), b, 24), lathe("奇異筆蓋", [(0.0058, 0.087), (0.0074, 0.087), (0.0076, 0.09), (0.007, 0.137), (0.0045, 0.14), (0, 0.14)], (0, 0, 0), c, 24)]), (0, -0.07, 0.0074), 0, (-90, 0))]
    return stamp("奇異筆", f, (at[0], at[1], 0.9002), turn)


def bubble():
    """氣泡紙：一顆一顆的小泡泡，半透明、白白的"""
    name = "氣泡紙"
    if name in kit.MATS:
        return kit.MATS[name]
    m, N = rooms.blank_mat(name)
    s = N.add("ShaderNodeSeparateXYZ")
    N.link(N.add("ShaderNodeTexCoord").outputs["UV"], s.inputs[0])
    u, v = N.math("MULTIPLY", s.outputs[0], 90.0), N.math("MULTIPLY", s.outputs[1], 72.0)
    row = N.math("MULTIPLY", N.math("MODULO", N.math("FLOOR", v), 2), 0.5)
    fu_, fv = N.math("SUBTRACT", N.math("FRACT", N.math("ADD", u, row)), 0.5), N.math("SUBTRACT", N.math("FRACT", v), 0.5)
    d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", fu_, fu_), N.math("MULTIPLY", fv, fv)))
    h = N.math("SQRT", N.math("MAXIMUM", 0.0, N.math("SUBTRACT", 0.17, N.math("MULTIPLY", d, d))))
    c = N.mix(N.ramp(d, 0.3, 0.44), lin_("#c9d0d0"), lin_("#a9b1b2"))
    N.shade(c, 0.16, height=h, bump=0.008, coat=(0.4, 0.05))
    return m


def lin_(c):
    return kit.lin(c)


@part("氣泡紙捲")
def bubbleroll(p, at, turn, k):
    """站著的一大捲氣泡紙，最外面那層鬆開一截"""
    def f():
        (w, _, h), a = p["size"], Wave(6, lo=1, hi=4)
        r = w / 2 - 0.012
        body = sheet("氣泡紙捲", lambda u, v: ((r + 0.004 * a(u) + 0.004 * math.sin(9 * v)) * math.cos(TAU * u), (r + 0.004 * a(u) + 0.004 * math.sin(9 * v)) * math.sin(TAU * u), v * h), 90, 12, bubble())
        tail = sheet("氣泡紙尾巴", lambda u, v: ((r + 0.008 + 0.055 * u * u) * math.cos(0.9 * u - 1.9), (r + 0.008 + 0.055 * u * u) * math.sin(0.9 * u - 1.9), 0.004 + v * (h - 0.01)), 22, 12, bubble(), 0.003, uv=lambda u, v: (u * 0.16, v))
        ends = [(r * q + (0.0012 if i % 2 else 0), h - 0.003 - 0.004 * (i % 2)) for i, q in enumerate(np.linspace(0.27, 1.0, 26))]
        top = lathe("氣泡紙捲頭", [(0.036, h - 0.02), *ends, (r, h - 0.02)], (0, 0, 0), surface("氣泡紙側面", "#b3baba", rough=(0.25, 0.45), dirt=0.2), 60)
        return fuse("氣泡紙捲", [body, tail, top, lathe("氣泡紙芯", [(0.036, h - 0.03), (0.036, h + 0.002), (0.032, h + 0.002), (0.032, h - 0.2)], (0, 0, 0), M("紙芯"), 32)])
    return stamp("氣泡紙捲", f, (at[0], at[1], 0.001), 200)


@part("立著的紙箱板")
def cartonboards(p, at, turn, k):
    """攤平的紙箱靠在牆上，大小不一"""
    (x, y, _), out, g = at, [], random.Random(8)
    for i in range(6):
        h, d = 0.84 - 0.09 * (i % 3), 0.6 - 0.05 * ((i * 2) % 3)
        o = box("立著的紙箱板", (0, 0, 0), (0.0062, d, h), M("紙箱"), r=0.0006)
        out.append(put(o, (x - 0.034 + 0.0125 * i + 0.012, y + g.uniform(-0.05, 0.05), h / 2 + 0.002), 0, (g.uniform(-1, 1) * (i > 3) * 2, -3.2 - 0.55 * i)))
    return out


@part("寄件步驟海報（留白）")
def steps(p, at, turn, k):
    _, d, h = p["size"]
    return stamp(("海報", d, h), lambda: goods.poster(d, h, "步驟" if h > d else "價目", ORANGE, 3 + int(d * 10)), (-1.8995, at[1], at[2]), 90, tilt=(0, 0.6 if h > d else -0.9))


@part("報到機的說明（留白）")
def howto(p, at, turn, k):
    _, d, h = p["size"]
    return stamp("報到機說明", lambda: goods.poster(d, h, "步驟", ORANGE, 9), (1.8995, at[1], at[2]), -90, tilt=(0, -0.5))


@part("報到機")
def kiosk(p, at, turn, k):
    """站著按的機器：領包裹先在這裡輸入，吐一張號碼紙。正面朝 -y"""
    def f():
        a, o, bk = surface("報到機殼", "#bdbab0", rough=(0.3, 0.46), dirt=0.2, low=0.35, smudge=("Fingerprints006", 0.5, 0.45), scratch=("Scratches002", 0.6, 0.3)), orange("報到機橘"), M("黑塑膠")
        t = (-9, 0)
        out = [card("報到畫面", 0.35, 0.452, litscreen("報到畫面", lambda: screen_art("報到", 2, 360, 465), on(p, 1.9)), (0, -0.0715, 1.342), 0, t)]
        out += [slab("報到機螢幕框", (0, -0.0465, 1.341), (0.392, 0.045, 0.5), M("亮黑"), 0.016, 0.005, face="y", tilt=t), slab("報到機頭", (0, 0.012, 1.335), (0.44, 0.09, 0.568), a, 0.03, 0.012, face="y", tilt=t)]
        out += [extrude("報到機身", [(-0.11, 0.055), (0.19, 0.055), (0.19, 1.02), (0.12, 1.1), (-0.05, 1.075), (-0.115, 1.0)], 0.4, a, 0.01), box("報到機橘條", (0, -0.1118, 0.46), (0.36, 0.004, 0.62), o, r=0.002), slab("報到機底座", (0, 0.02, 0.0275), (0.46, 0.44, 0.055), M("深灰塑膠"), 0.03, 0.008)]
        out += [slab("報到機出紙口", (-0.06, -0.116, 0.92), (0.13, 0.012, 0.046), bk, 0.01, 0.004, face="y"), box("報到機出紙縫", (-0.06, -0.1225, 0.925), (0.084, 0.002, 0.005), M("亮黑"), r=0), slab("報到機掃碼", (0.125, -0.13, 0.835), (0.085, 0.05, 0.1), bk, 0.012, 0.006), slab("報到機掃碼窗", (0.125, -0.1555, 0.84), (0.062, 0.003, 0.05), surface("掃描窗", "#2a0c0c", rough=(0.05, 0.1), coat=0.5), 0.008, 0.001, face="y")]
        out += [lathe("報到機鎖", [(0.01, 0), (0.01, 0.004), (0.004, 0.005), (0, 0.003)], (0.15, -0.1138, 0.7), M("鍍鉻"), 20, tilt=(90, 0)), box("報到機貼紙（留白）", (0.1, -0.1143, 0.3), (0.11, 0.0008, 0.07), desk.paper(None, "#cfc9b6", 7), r=0, tilt=(0, 1.5))]
        out.append(fu.ribbon("號碼紙（留白）", [(-0.06, -0.12, 0.925), (-0.059, -0.15, 0.922), (-0.058, -0.168, 0.898), (-0.056, -0.172, 0.862)], (1, 0, 0), 0.057, 0.0003, desk.paper(None, "#d3d0c6", 2), res=8))
        return fuse("報到機", out)
    return stamp("報到機", f, at, turn)


@part("自助寄件架")
def droprack(p, at, turn, k):
    """丟包裹的架子：白鐵架兩層，各一個大籃子，上面一塊空白的牌子"""
    def f():
        s = surface("鐵架白漆", "#aeaca3", "Plastic012A", 0.14, detail=0.25, rough=(0.36, 0.54), bump=0.00012, dirt=0.3, low=0.35, scratch=("Scratches002", 0.6, 0.4))
        out = [box("寄件架柱", (x * 0.42, y * 0.19, 0.5), (0.03, 0.03, 1.0), s, r=0.003) for x in (-1, 1) for y in (-1, 1)] + [box("寄件架層板", (0, 0, z), (0.86, 0.404, 0.02), s, r=0.002) for z in (0.14, 0.62)]
        out += [box("寄件架橫料", (0, y * 0.19, 0.985), (0.81, 0.028, 0.028), s, r=0.003) for y in (-1, 1)]
        out += [slab("寄件架牌子（留白）", (0, 0.2, 1.1), (0.88, 0.008, 0.24), surface("編號牌白", "#cac7bc", rough=(0.25, 0.4), dirt=0.2), 0.012, 0.002, face="y"), box("寄件架牌子橘條", (0, 0.1954, 1.195), (0.876, 0.0008, 0.044), orange(), r=0)]
        return [group("自助寄件架", out)]
    out = stamp("自助寄件架", f, at, turn)
    out += stamp("收納籃大", lambda: goods.wirebasket(0.62, 0.38, 0.27), spot(at, turn, 0.0, 0.0, 0.1505), turn + 1.5) + stamp("收納籃大", lambda: [], spot(at, turn, -0.01, 0.0, 0.6305), turn - 1)
    for i, x, y, z, t in ((9, -0.1, 0.0, 0.16, 6), (10, 0.12, 0.02, 0.2, -30), (2, -0.02, 0.0, 0.24, 80)):
        key, mk, _ = goods.bag(i)
        out += stamp(key, mk, spot(at, turn, x, y, z), turn + t)
    return out


@part("叫號螢幕（留白）")
def numbertv(p, at, turn, k):
    """櫃檯旁吊著的螢幕：輪到幾號（號碼後製貼）"""
    def f():
        bk = M("黑塑膠")
        out = [card("叫號畫面（留白）", 0.566, 0.306, litscreen("叫號畫面", lambda: screen_art("叫號", 4, 566, 306), on(p, 1.6)), (0, -0.0305, 0), 0), slab("叫號螢幕", (0, 0, 0), (0.6, 0.06, 0.34), bk, 0.01, 0.005, face="y"), box("叫號螢幕掛架", (0, 0.034, 0.02), (0.2, 0.012, 0.16), M("鐵灰"), r=0.002)]
        out += [rod("叫號螢幕吊桿", (0, 0.044, 0.04), (0, 0.044, 2.95 - at[2]), 0.014, M("鐵灰"), 20), box("叫號螢幕吊座", (0, 0.044, 2.944 - at[2]), (0.12, 0.12, 0.01), M("鐵灰"), r=0.002), tube("叫號螢幕線", [(0.05, 0.03, -0.06), (0.04, 0.055, 0.1), (0.022, 0.06, 0.3), (0.018, 0.058, 2.94 - at[2])], 0.003, M("黑線"))]
        return fuse("叫號螢幕", out)
    return stamp("叫號螢幕", f, at, turn, tilt=(6, 0))


# ---------- 零食架 ----------
WRAP = ("#9a3f2e", "#c19a45", "#5f7f5a", "#476a86", "#a8627a", "#c4b27a", "#7a4a2f", "#d0c5a8")


def packet(c="#9a3f2e", c2="#d0c5a8", w=0.13, h=0.17, d=0.04, seed=1):
    """立著的零食袋（留白）：上下封邊、鼓鼓的，只有色塊"""
    a, b = Wave(seed), Wave(seed + 4)
    m, n = (surface("零食包 " + q, q, rough=(0.16, 0.34), soft=0.004, dirt=0.06) for q in (c, c2))

    def f(u, v, s, k=0.0):
        e = min(1, 5 * min(u, 1 - u)) ** 0.6 * min(1, 4.5 * min(v, 1 - v)) ** 0.7
        return (u - 0.5) * w * (1 - 0.05 * math.sin(math.pi * v)), s * ((d / 2) * e * (1 + 0.16 * a(u * 1.3 + v)) + 0.0012 * b(u * 4 + v * 3) * e + 0.0006 + k), v * h
    out = [sheet("零食包", lambda u, v, s=s: f(u if s < 0 else 1 - u, v, s), 26, 30, m) for s in (-1, 1)]
    out.append(sheet("零食包色塊", lambda u, v: f(0.12 + 0.76 * u, 0.42 + 0.3 * v, -1, 0.0006), 20, 14, n))
    return [group("零食包", solid(out))]


def boxsnack(c="#476a86", c2="#d0c5a8", w=0.07, d=0.045, h=0.15):
    """盒裝餅乾（留白）"""
    m, n = (surface("餅乾盒 " + q, q, "Paper001", 0.2, detail=0.3, rough=(0.25, 0.42), dirt=0.08) for q in (c, c2))
    return [group("餅乾盒", [box("餅乾盒", (0, 0, h / 2), (w, d, h), m, r=0.0012), box("餅乾盒色塊", (0, -d / 2 - 0.0003, h * 0.6), (w - 0.012, 0.0006, h * 0.36), n, r=0)])]


def can(c="#7d8b8f", c2="#c9c3b2"):
    """鋁罐飲料（留白）"""
    al = surface("鋁罐", "#b9babb", rough=(0.18, 0.3), metal=1)
    q = [surface("罐子 " + x, x, rough=(0.16, 0.3), metal=0.35, dirt=0.05) for x in (c, c2)]
    return [group("鋁罐", [lathe("鋁罐", [(0, 0.003), (0.022, 0.003), (0.0255, 0), (0.028, 0.002), (0.033, 0.012), (0.033, 0.0125)], (0, 0, 0), al, 36), lathe("鋁罐身", [(0.0331, 0.012), (0.0331, 0.104)], (0, 0, 0), q[0], 36), lathe("鋁罐色塊", [(0.0333, 0.045), (0.0333, 0.078)], (0, 0, 0), q[1], 36), lathe("鋁罐頂", [(0.0331, 0.104), (0.03, 0.113), (0.0268, 0.118), (0.0258, 0.1215), (0.0248, 0.119), (0.0235, 0.1165), (0, 0.1165)], (0, 0, 0), al, 36), slab("鋁罐拉環", (0, 0.004, 0.1185), (0.015, 0.022, 0.0012), al, 0.007, 0.0004)])]


@part("零食架")
def snackrack(p, at, turn, k):
    """門口的小零食架：三層鐵網，賣餅乾和飲料，每排前面夾一張空白價格卡"""
    def f():
        s = surface("零食架漆", "#b1aea4", "Plastic012A", 0.14, detail=0.2, rough=(0.36, 0.52), dirt=0.3, low=0.3)
        out = [box("零食架側板", (x * 0.44, 0, 0.62), (0.02, 0.34, 1.24), s, r=0.003) for x in (-1, 1)] + [box("零食架背板", (0, 0.162, 0.66), (0.86, 0.006, 1.14), s, r=0.001)] + [box("零食架層板", (0, -0.002, z), (0.859, 0.326, 0.014), s, r=0.002) for z in (0.1, 0.48, 0.86)]
        out += [box("零食架檔條", (0, -0.166, z + 0.018), (0.858, 0.003, 0.04), s, r=0.001) for z in (0.1, 0.48, 0.86)] + [box("價格卡（留白）", (x, -0.1682, z + 0.02), (0.06, 0.0008, 0.03), desk.paper(None, "#cfc9b6", 7), r=0) for z in (0.1, 0.48, 0.86) for x in (-0.32, -0.11, 0.11, 0.32)]
        out += [box("零食架頂牌（留白）", (0, 0.155, 1.31), (0.86, 0.008, 0.14), orange(), r=0.002)]
        return [group("零食架", out)]
    out, g = stamp("零食架", f, at, turn), random.Random(12)
    q = lambda x, y, z: spot(at, turn, x, y, z)
    for r, z in enumerate((0.1075, 0.4875, 0.8675)):
        for j, x in enumerate((-0.32, -0.107, 0.107, 0.32)):
            n, c, c2 = g.randint(1, 5), WRAP[(r * 4 + j * 3) % 8], WRAP[(r * 3 + j + 4) % 8]
            for i in range(n):
                y = 0.12 - 0.052 * (n - 1 - i) if (r + j) % 3 else 0.11 - 0.07 * (n - 1 - i)
                y = 0.12 - 0.054 * i
                if (r + j) % 3 == 0:
                    for e in (-0.05, 0.05):
                        out += stamp(("零食罐", c, c2), lambda: can(c, c2), q(x + e, 0.1 - 0.07 * i, z), g.uniform(0, 360)) if i < 4 else []
                elif (r + j) % 3 == 1:
                    out += stamp(("零食包", c, c2), lambda: packet(c, c2, seed=r * 4 + j), q(x + g.uniform(-0.008, 0.008), y, z), turn + g.uniform(-7, 7), tilt=(g.uniform(-9, -3), 0))
                else:
                    for e in (-0.048, 0.048):
                        out += stamp(("餅乾盒", c, c2), lambda: boxsnack(c, c2), q(x + e, y, z), turn + g.uniform(-4, 4))
    return out


# ---------- 牆、地、天花板 ----------
@part("牆上的橘色色帶")
def band(p, at, turn, k):
    w, d, h = p["size"]
    s = 1 if at[0] > 0 else -1
    return [box("牆上的橘色色帶", (s * 1.8988, at[1], at[2]), (0.0022, d, h), rooms.paint("橘色牆漆", ORANGE, dirt=0.14, scuff=0), r=0)]


@part("地上的排隊貼紙（留白）")
def floorline(p, at, turn, k):
    """貼在地上的排隊線：被踩到邊邊翻起來、磨掉一塊"""
    w, d, _ = p["size"]
    m = surface("地貼橘", "#a8542f", rough=(0.35, 0.6), dirt=0.6, spots=0.6, scratch=("Scratches002", 0.35, 0.7))
    return [box("地上的排隊貼紙", (at[0], at[1], 0.0007), (w, d, 0.0014), m, turn + (k * 2 - 1) * 1.2, r=0.0003)]


@part("門口的刮泥墊")
def mat(p, at, turn, k):
    return bank.mat(p, at, turn, k)


@part("地上的包裹")
def floorparcels(p, at, turn, k):
    out = stamp("地上的大箱", lambda: goods.parcelbox(0.5, 0.4, 0.4, 11), at, turn)
    key, mk, _ = goods.bag(9)
    return out + stamp(key, mk, spot(at, turn, 0.02, 0.0, 0.407), turn + 94) + stamp(("包裹紙箱", 3), goods.case(3)[1], spot(at, turn, -0.05, 0.02, 0.51), turn - 18)


# 籃子裡的包裹：第幾種、左右、前後、多高、轉幾度、倒幾度。一件一件放進去量過，不碰籃子壁、剛好落在下面那件上。隨手寫的會從籃子壁穿出來
INSIDE = (((7, -0.135, 0, 0.004, 3, 0, 0), (13, 0.13, 0, 0.004, -3, 0, 0), (8, -0.115, 0, 0.056, -4, 1, 2), (4, 0.105, 0, 0.109, 86, 1, -2), (13, 0.11, 0, 0.145, 5, 2, -3), (1, -0.115, 0, 0.181, -2, 1, 3), (8, 0.03, 0, 0.228, 7, -3, 4)),
          ((13, -0.13, 0, 0.004, -3, 0, 0), (7, 0.13, 0, 0.008, 3, 0, 0), (1, 0.12, 0, 0.061, 2, 1, -2), (3, -0.135, 0, 0.062, -5, 1, 2), (8, 0.08, 0, 0.115, -6, 2, -2), (11, -0.13, 0, 0.187, 80, 3, 5), (4, -0.09, 0, 0.211, 12, -2, 6)))


@part("物流籃")
def crates(p, at, turn, k):
    z = at[2] if len(at) > 2 else 0
    c = "#a25a2d" if p.get("tone", 0.42) > 0.5 else "#46607d"
    out = stamp(("物流籃", c), lambda: goods.crate(c, seed=2), at, turn)
    if z > 0.6 or (z > 0.3 and at[0] > -1.2):                     # 最上面那個裡面還有幾件
        for i, x, y, h, t, a, b in INSIDE[int(z > 0.6)]:
            key, mk, _ = goods.bag(i)
            out += stamp(key, mk, spot(at, turn, x, y, h), turn + t, tilt=(a, b))
    return out


@part("手推車")
def handtruck(p, at, turn, k):
    return place("hand_truck", (at[0], at[1], 0), turn, 1.0)


@part("摺疊小桌")
def foldtable(p, at, turn, k):
    """員工吃飯的摺疊桌：木紋貼皮、鋁邊、細鐵管腳"""
    def f():
        st, t = M("舊鍍鉻"), surface("摺疊桌面", "#a08a68", "oak_veneer_01", 0.8, keep=0.2, detail=0.8, rough=(0.3, 0.48), dirt=0.3, smudge=("SurfaceImperfections016", 0.5, 0.35), scratch=("SurfaceImperfections005", 0.5, 0.4))
        out = [slab("摺疊桌", (0, 0, 0.702), (0.596, 0.416, 0.02), t, 0.03, 0.002), slab("摺疊桌邊", (0, 0, 0.7), (0.6, 0.42, 0.017), M("鋁"), 0.032, 0.003)]
        for s in (-1, 1):
            out += [desk.bent("摺疊桌腳", [(s * 0.25, -0.175, 0.012), (s * 0.27, -0.175, 0.685), (s * 0.27, 0.175, 0.685), (s * 0.25, 0.175, 0.012)], 0.0095, st, 0.04), rod("摺疊桌橫桿", (s * 0.258, -0.175, 0.24), (s * 0.258, 0.175, 0.24), 0.007, st, 14)] + [lathe("桌腳套", [(0, 0), (0.0125, 0), (0.0125, 0.03), (0.0095, 0.032)], (s * 0.25, y * 0.175, 0), M("橡膠黑"), 18) for y in (-1, 1)]
        return [group("摺疊桌", solid(out))]
    return stamp("摺疊桌", f, at, turn)


@part("手機充電")
def phone(p, at, turn, k):
    """桌上的手機。充電線不在這裡畫：要接到牆上的插座，畫在最後那一批散落的東西裡"""
    return stamp("插著線的手機", lambda: [group("手機", cl.phone_flat(False) + [box("手機線頭", (0, 0.084, 0.0045), (0.011, 0.02, 0.006), M("白塑膠"), r=0.0015)])], at, turn)


@part("配電箱")
def fusebox(p, at, turn, k):
    """牆上的電箱：灰鐵門、鎖、一張褪色的黃三角貼紙，明管往上走"""
    def f():
        a = surface("電箱漆", "#8f918b", "Plastic012A", 0.14, detail=0.25, rough=(0.36, 0.54), bump=0.00012, dirt=0.35, scratch=("Scratches002", 0.5, 0.4))
        out = [box("配電箱", (0, 0.005, 0), (0.36, 0.09, 0.5), a, r=0.004), slab("配電箱門", (0, -0.0425, 0), (0.33, 0.01, 0.47), a, 0.006, 0.0025, face="y"), slab("配電箱把手", (0.135, -0.05, 0.0), (0.022, 0.008, 0.07), M("黑塑膠"), 0.008, 0.003, face="y"), lathe("配電箱鎖", [(0.009, 0), (0.009, 0.004), (0.004, 0.005), (0, 0.003)], (0.135, -0.048, -0.06), M("鍍鉻"), 20, tilt=(90, 0))]
        out.append(new("警示貼紙（留白）", [(-0.045, -0.0482, 0.05), (0.045, -0.0482, 0.05), (0, -0.0482, 0.128)], [(0, 1, 2)], surface("警示貼紙", "#b99a35", rough=(0.35, 0.55), dirt=0.35, scratch=("Scratches002", 0.25, 0.4))))
        out += [rod("配電箱鉸鏈", (-0.168, -0.046, z - 0.025), (-0.168, -0.046, z + 0.025), 0.004, M("鐵灰"), 12) for z in (-0.17, 0.17)]
        return [group("配電箱", out)]
    x, z = at[0], at[2]
    return stamp("配電箱", f, at, turn) + traces.conduit([(x - 0.08, 8.398, z + 0.25), (x - 0.08, 8.398, 2.945)], (0, -1)) + traces.conduit([(x + 0.06, 8.398, z + 0.25), (x + 0.06, 8.398, 2.945)], (0, -1), r=0.0135) + traces.conduit([(x + 0.0, 8.398, z - 0.25), (x + 0.0, 8.398, 0.36)], (0, -1), [(x + 0.0, 8.398, 0.33)])


@part("掛著的寫字板（留白）")
def board(p, at, turn, k):
    return stamp("掛著的板夾", lambda: traces.clipboard(seed=5), (at[0], 8.3985, at[2]), 0, tilt=(0, -1.8))


@part("鑰匙掛鉤")
def keyrail(p, at, turn, k):
    """一條木頭掛鉤，掛兩串鑰匙"""
    def f():
        w, st = surface("掛鉤木", "#7d5f42", "ash_veneer", 0.4, keep=0.3, rough=(0.4, 0.6), dirt=0.25), M("舊鍍鉻")
        out = [box("鑰匙掛鉤", (0, -0.008, 0), (0.3, 0.016, 0.055), w, r=0.003)]
        for i in range(5):
            x = -0.12 + 0.06 * i
            out.append(tube("掛鉤", [(x, -0.016, 0.004), (x, -0.032, 0.002), (x, -0.038, -0.01), (x, -0.034, -0.02), (x, -0.026, -0.02)], 0.0016, st))
        for x, c in ((-0.06, "#5d7a8c"), (0.06, "#a3472f")):
            out += [tube("鑰匙圈", [(x + 0.012 * math.sin(a), -0.034, -0.029 + 0.012 * math.cos(a)) for a in np.linspace(0, TAU, 14, endpoint=False)], 0.0008, st, cyclic=True), slab("鑰匙牌（留白）", (x + 0.006, -0.036, -0.062), (0.022, 0.003, 0.04), plastic(c), 0.006, 0.001, face="y", tilt=(0, 7))]
            for q in (-10, 14):
                out += [put(group("鑰匙", [lathe("鑰匙頭", [(0.0035, 0), (0.0105, 0), (0.0105, 0.0018), (0.0035, 0.0018), (0.0035, 0)], (0, 0, -0.012), M("鍍鉻"), 24, tilt=(90, 0)), box("鑰匙身", (0, -0.0009, -0.037), (0.006, 0.0018, 0.032), M("鍍鉻"), r=0.0004)]), (x - 0.004, -0.031, -0.04), 0, (0, q))]
        return [group("鑰匙掛鉤", solid(out))]
    return stamp("鑰匙掛鉤", f, (at[0], 8.3995, at[2]), 0)


@part("天花板的樑")
def beam(p, at, turn, k):
    w, d, h = p["size"]
    return [box("天花板的樑", (at[0], at[1], 2.95 - h / 2 + 0.001), (w, d, h), rooms.paint("取貨店牆", "#c8c4b9"), r=0.004)]


@part("燈管")
def tubes(p, at, turn, k):
    """一支一支的層板燈，直接鎖在天花板上。有一支換過，顏色比較黃"""
    warm = "貨架）" in p["name"] and k == 1
    return rooms.tube_lamp(at, turn, p.get("on", []), k=4300 if warm else 5900, twin=False, hood=False, name="燈管", power=19.0 if warm else 23.0)


@part("監視器")
def domecam(p, at, turn, k):
    out = bank.dome(p, at, turn, k)
    for o in out:
        o.location.z += 2.948 - 2.838
    return out


@part("分離式冷氣")
def aircon(p, at, turn, k):
    """開著，排水管沿著牆往下走"""
    out = common.DO["分離式冷氣"](p, at, turn, k)
    m = surface("冷氣管槽", "#c3bfb2", rough=(0.4, 0.55), dirt=0.3)
    return out + [box("冷氣管槽", (-1.875, at[1] + 0.62, 2.42), (0.05, 0.075, 0.075), m, r=0.004), box("冷氣管槽", (-1.875, at[1] + 0.62, 2.72), (0.05, 0.075, 0.46), m, r=0.004)]


# ---------- 尺寸表沒寫的小東西 ----------
def loose41(S):
    """開關、插座、明管、便條、線、玻璃上的貼紙、地上掉的膠帶和標籤背紙"""
    out = []
    # 天花板：明管一路接到每支燈
    m, y0 = surface("明管 #97958a", "#97958a", rough=(0.42, 0.6), dirt=0.45, spots=0.3), 0.2
    for x in (-0.36, 0.36):
        out.append(rod("天花板明管", (x, 1.5 if x > 0 else 0.6, 2.936), (x, 3.9, 2.936), 0.0105, m, 12))
        out.append(rod("天花板明管", (x, 4.2, 2.936), (x, 8.38, 2.936), 0.0105, m, 12))
        out += [box("管夾", (x, y, 2.937), (0.05, 0.016, 0.003), M("舊鍍鉻"), r=0.0005) for y in (0.9, 1.9, 2.9, 4.6, 5.6, 6.6, 7.6)]
    for y, xs in ((1.5, (-0.75, 0.75)), (5.1, (-0.96, 0.96)), (6.75, (-0.96, 0.96))):
        for x in xs:
            c = 0.36 if x > 0 else -0.36
            out += [rod("天花板明管", (c, y, 2.936), (x * 0.97, y, 2.936), 0.0105, m, 12), box("分線盒", (c, y, 2.934), (0.085, 0.085, 0.03), m, r=0.004)]
    out += stamp("煙霧偵測器", lambda: [lathe("煙霧偵測器", [(0, 0), (0.05, 0), (0.052, -0.008), (0.044, -0.028), (0.03, -0.036), (0, -0.038)][::-1], (0, 0, 0), M("白塑膠"), 36)], (0.0, 2.3, 2.948)) + stamp("煙霧偵測器", lambda: [], (0.05, 6.0, 2.948))
    # 牆上：開關、插座、分享器
    out += stamp("開關板", lambda: fu.switchplate(4), (1.896, 0.34, 1.28), -90) + stamp("插座板", fu.outlet, (1.896, 1.62, 0.34), -90) + stamp("插座板", fu.outlet, (-1.896, 1.2, 1.12), 90) + stamp("插座板", fu.outlet, (-1.896, 3.3, 0.34), 90) + stamp("插座板", fu.outlet, (0.42, 8.396, 1.05), 0)
    out += stamp("分享器", router, (-1.898, 3.14, 2.2), 90)
    # 櫃檯邊：便條、貼在前板上的空白告示、線
    out += stamp("便條紙", lambda: [put(o, (0.09, -0.0174, -0.1405), 0, (0, 3)) for o in desk.sticky(1, 2)], common.spot((-0.94, 3.1, 0.9325), 152, 0, -0.013, 0.27), 152, tilt=(-14, 0))     # 貼在收銀螢幕下緣
    out += [put(o, (-1.3, 2.7355, 0.62), 0, (0, -1.2)) for o in fu.pinned(0.21, 0.297, "橫線", 8, "#d0ccbf", pins=False, tape=True)] + [put(o, (0.46, 2.7355, 0.66), 0, (0, 2.0)) for o in fu.pinned(0.148, 0.21, "橫線", 5, "#d3c78f", pins=False, tape=True)]
    out += [kit.cable("櫃檯後的線", [(-1.18, 3.26, 0.9), (-1.2, 3.38, 0.6), (-1.1, 3.4, 0.05), (-1.6, 3.35, 0.012), (-1.89, 3.3, 0.3)], 0.0034, M("黑線"), None, 0.02, 7, 41), kit.cable("報到機的線", [(1.84, 1.3, 0.1), (1.88, 1.42, 0.012), (1.885, 1.6, 0.2), (1.885, 1.62, 0.33)], 0.0034, M("白線"), None, 0.01, 6, 42)]
    # 玻璃上：空白的圓貼紙、營業時間（留白）、一張活動海報
    out += [put(o, (-1.42, -0.052, 1.52), 0) for o in goods.poster(0.42, 0.594, "廣告", "#a8613c", 21, True)] + [put(o, (-0.42, -0.052, 1.58), 0, (0, 1.0)) for o in goods.poster(0.297, 0.42, "注意", "#5f7480", 22, True)] + [put(o, (1.61, -0.052, 1.46), 0) for o in goods.poster(0.21, 0.297, "價目", ORANGE, 23, True)]
    # 地上掉的：標籤背紙、一截膠帶、一張號碼紙
    bk = surface("標籤背紙", "#b9a873", rough=(0.25, 0.4), dirt=0.15)
    for i, (x, y, t) in enumerate(((-1.16, 1.86, 30), (-1.02, 1.2, 104), (-1.2, 4.1, 60), (0.9, 7.5, 15))):
        out += stamp(("標籤背紙", i % 2), lambda: [desk.page("標籤背紙", 0.1, 0.035, bk, 3 + i % 2, 0.014)], (x, y, 0.001), t)
    out += stamp("號碼紙掉地上", lambda: [desk.page("號碼紙", 0.057, 0.09, desk.paper(None, "#d0cdc2", 3), 7, 0.01)], (0.9, 1.72, 0.001), 35)
    # 小桌上的手機插著充電：線從桌子後緣垂下去，再貼著牆爬到插座上的充電頭
    out += [tube("充電線", kit.through([(0.0322, 8.2041, 0.716), (0.05, 8.206, 0.7148), (0.066, 8.236, 0.7142), (0.05, 8.29, 0.7142), (0.052, 8.345, 0.7145), (0.056, 8.3655, 0.7125), (0.0585, 8.3695, 0.7), (0.068, 8.3795, 0.65), (0.1, 8.3885, 0.6), (0.17, 8.3925, 0.565), (0.25, 8.3935, 0.6), (0.33, 8.3935, 0.72), (0.39, 8.3935, 0.87), (0.424, 8.39, 0.965), (0.431, 8.379, 0.998), (0.432, 8.374, 1.014)]), 0.0017, M("白線"), smooth=False), slab("充電頭", (0.432, 8.3735, 1.037), (0.034, 0.026, 0.046), M("白塑膠"), 0.006, 0.003, face="y")]
    out += worntop()                                             # 背紙要用上面做好的分身，所以放最後
    return out


def worntop(z=0.9325):
    """櫃檯的檯面用久了：貼著的護貝告示、以前那張撕掉剩的膠、美工刀劃的細線、手磨髒的一片、撕一半的標籤、背紙、橡皮筋、杯底的一圈。
    全部是平的，手和包裹照樣放得上去。一大片乾淨的白檯面，近看就是電腦做的"""
    g, flat = random.Random(41), lambda l, x, y, t: [put(o, (x, y, z), t, (-90, 0)) for o in l]

    def fade(top, scale, lo=0.3, hi=0.68, strip=False):         # 中間深、邊緣慢慢沒有，裡面斑斑駁駁。strip：一條膠帶的形狀，邊緣咬得參差不齊
        def f(N, v):
            q = N.add("ShaderNodeSeparateXYZ")
            N.link(N.add("ShaderNodeTexCoord").outputs["UV"], q.inputs[0])
            a, b = (N.math("ABSOLUTE", N.math("SUBTRACT", N.math("MULTIPLY", q.outputs[i], 2.0), 1.0)) for i in (0, 1))
            if strip:
                bite = N.math("MULTIPLY", N.noise(v, 260.0, 3, 0.6), 0.55)
                e = N.math("MULTIPLY", N.ramp(N.math("ADD", a, bite), 1.0, 1.32, 1.0, 0.0), N.ramp(N.math("ADD", b, bite), 0.85, 1.3, 1.0, 0.0))
            else:
                e = N.ramp(N.math("SQRT", N.math("ADD", N.math("MULTIPLY", a, a), N.math("MULTIPLY", b, b))), 0.25, 1.0, 1.0, 0.0)
            return N.math("MULTIPLY", e, N.ramp(N.noise(v, scale, 5, 0.65), lo, hi, 0.06 if strip else 0.0, top))
        return f

    def patch(name, x, y, w, d, t, mat, up=0.0001):
        return put(new(name, [(-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (w / 2, d / 2, 0), (-w / 2, d / 2, 0)], [(0, 1, 2, 3)], mat, uv=goods.SQ), (x, y, z + up), t)
    grime = surface("檯面手垢", "#5f5747", rough=(0.4, 0.6), alpha=fade(0.34, 15.0))
    out = [patch("檯面手垢", x, y, w, d, t, grime, 0.0001) for x, y, w, d, t in ((-0.33, 2.87, 0.62, 0.24, 4), (-0.42, 3.2, 0.7, 0.26, -6), (0.24, 3.02, 0.6, 0.4, 20), (-1.0, 2.9, 0.6, 0.3, 0))]
    glue = surface("檯面殘膠", "#75694f", rough=(0.7, 0.95), alpha=fade(0.46, 70.0, 0.34, 0.66, True))
    for x, y, w, t in ((-0.402, 3.262, 0.06, 44), (-0.176, 3.243, 0.05, -40), (-0.417, 2.962, 0.055, -47), (-0.19, 2.95, 0.044, 3), (0.12, 2.86, 0.05, 86)):
        out.append(patch("檯面殘膠", x, y, w, 0.017, t, glue, 0.0002))
    out += [o for x, y, t, s, w in ((-0.398, 3.258, 40, 5, 0.03), (0.1, 3.1, 10, 9, 0.026)) for o in flat([traces.scrap(0, 0, 0, s, w)], x, y, t)]
    # 美工刀劃過的：細細的、兩頭收尖、大多同一個方向
    cut, V, F = surface("檯面刀痕", "#6f685a", rough=(0.5, 0.7), alpha=lambda N, v: N.ramp(N.noise(v, 70.0, 3), 0.34, 0.6, 0.12, 0.8)), [], []
    for _ in range(38):
        x, y, L, a, w, c = g.uniform(-0.62, 0.3), g.uniform(2.84, 3.28), 0.02 + 0.15 * g.random() ** 1.8, math.radians(g.gauss(12, 24)), g.uniform(0.0003, 0.0007), g.uniform(-0.03, 0.03)
        b = len(V)
        for i in range(7):
            s = i / 6
            u, k, h = (s - 0.5) * L, c * L * math.sin(math.pi * s), w / 2 * min(1.0, 5 * s + 0.12, 5 * (1 - s) + 0.12)
            V += [(x + u * math.cos(a) - (k + e * h) * math.sin(a), y + u * math.sin(a) + (k + e * h) * math.cos(a), z + 0.0003) for e in (-1, 1)]
        F += [(b + 2 * i, b + 2 * i + 1, b + 2 * i + 3, b + 2 * i + 2) for i in range(6)]
    out.append(new("檯面刀痕", V, F, cut))
    # 貼在檯面上給客人看的（留白），右下角翹起來
    out += flat(goods.poster(0.148, 0.21, "注意", "#a8613c", 27, True, True), -0.286, 3.128, -5)
    # 印壞的標籤：貼上去又撕，只撕掉一半
    w, h, n = 0.075, 0.1125, 34
    low = [0.42 + 0.075 * math.sin(i * 0.41) + 0.03 * math.sin(i * 1.3 + 1) + g.uniform(-0.016, 0.016) for i in range(n)]
    rag = [(i / (n - 1), low[i]) for i in range(n)]
    V = [((u - 0.5) * w, (v - 0.5) * h, 0.0004) for u, v in rag] + [((u - 0.5) * w, 0.5 * h, 0.0004 + 0.009 * max(0, u - 0.72) ** 2 * 12) for u, _ in rag]
    out.append(put(new("撕一半的標籤", V, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], goods.labelmat(3), uv=[*rag, *((u, 1.0) for u, _ in rag)]), (-0.135, 3.005, z), 21))
    out += stamp(("標籤背紙", 1), lambda: [], (-0.455, 2.985, z), 64)
    out += traces.cupring(-0.5, 3.262, z + 0.0002, 0.036, 6, "#3a2a1a", 0.5)
    r = things.lobes(8, (2, 3))
    out.append(tube("橡皮筋", [(-0.43 + 0.021 * (1 + 0.3 * r(i / 24)) * math.cos(TAU * i / 24), 3.135 + 0.014 * (1 + 0.3 * r(i / 24)) * math.sin(TAU * i / 24), z + 0.0009) for i in range(24)], 0.0009, surface("橡皮筋", "#a8824a", rough=(0.5, 0.65)), cyclic=True))
    return out


def router():
    """牆上的分享器，三支天線，一顆綠燈"""
    a = plastic("#b9b6ac")
    out = [slab("分享器", (0, -0.018, 0), (0.2, 0.03, 0.12), a, 0.016, 0.006, face="y")] + [rod("分享器天線", (x, -0.018, 0.058), (x + 0.01 * s, -0.022, 0.2), 0.005, a, 14, r2=0.004) for x, s in ((-0.08, -1), (0, 0), (0.08, 1))]
    out += [box("分享器燈", (-0.06 + 0.02 * i, -0.0335, -0.03), (0.005, 0.0012, 0.003), lit("分享器燈", (0.2, 1.0, 0.4), rooms.on(["L1", "L2", "L3"], 5.0)), r=0) for i in range(4)] + [tube("分享器線", [(0.05, -0.012, -0.06), (0.055, -0.01, -0.2), (0.04, -0.008, -0.5)], 0.0026, M("灰線"))]
    return [group("分享器", solid(out))]


DO["SET41"]["最後"] = [loose41]

SHELL = {"SET41": parcel_shell}
SKY = {"SET41": {"L1": dict(az=196, el=57), "L2": dict(sky=(0.30, 0.34, 0.6), power=0.06, sunp=0), "L3": dict(sky=(0.36, 0.38, 0.5), power=0.02, sunp=0)}}
