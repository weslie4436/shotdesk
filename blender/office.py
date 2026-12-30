"""辦公室篇：小型辦公室。電梯間、門面和會客、倉庫、辦公區、主管室，整個連在一起。
尺寸和位置都從 specs/sets.js 來，這裡只決定長什麼樣。公司名稱、門牌、公告都是空白的，字後製再貼。"""
import math
import random

import numpy as np

import bank
import common
import desk
import furniture as fu
import kit
import rooms
import things
import traces
from bank import brushed
from kit import box, group, kelvin, lathe, new, put, rod, slab, surface, tube
from rooms import lit, stamp
from things import M, plastic

DO = {"SET31": {}}


def part(*names):
    def w(f):
        for n in names:
            DO["SET31"][n] = f
        return f
    return w


def oak(turn=True):
    """淺色木皮：櫃檯、門、書櫃"""
    return surface("公司木皮" + ("直" if turn else ""), "#9c8160", "oak_veneer_01", 1.0, keep=0.2, detail=0.8, rough=(0.3, 0.46), bump=0.0001, dirt=0.14, low=0.3, smudge=("Fingerprints006", 0.7, 0.35), scratch=("SurfaceImperfections005", 0.8, 0.22), turn=(math.pi / 2, 0, 0) if turn else 0.0)


# ---------- 門 ----------
def lever(x, z, s, t=0.019, d=-1):
    """水平把手：圓座加一根橫桿。s 門的哪一面，d 桿子往哪邊"""
    st = brushed()
    return [lathe("門把座", [(0, 0), (0.026, 0), (0.027, 0.003), (0.024, 0.008), (0.01, 0.009), (0.01, 0.045), (0, 0.045)], (x, s * t, z), st, 32, tilt=(-90 * s, 0)), tube("門把", [(x, s * (t + 0.04), z), (x + d * 0.02, s * (t + 0.05), z), (x + d * 0.12, s * (t + 0.05), z)], 0.0085, st), lathe("鎖孔", [(0, 0), (0.024, 0), (0.025, 0.003), (0.01, 0.006), (0, 0.005)], (x, s * t, z - 0.09), st, 28, tilt=(-90 * s, 0))]


def glassleaf(w, h, leaf):
    """公司的玻璃門：整片強化玻璃、上下夾具、一支長把手、腰部霧面貼紙"""
    gl, st = kit.MATS["公司玻璃"], brushed()
    out = [new("玻璃門", [(0.01, 0, 0.01), (w, 0, 0.01), (w, 0, h), (0.01, 0, h)], [(0, 1, 2, 3)], gl), new("霧面貼紙", [(0.01, 0.004, 0.98), (w, 0.004, 0.98), (w, 0.004, 1.1), (0.01, 0.004, 1.1)], [(0, 1, 2, 3)], rooms.glass("霧面貼紙", 0.62))]
    out += [box("玻璃門夾", (w / 2 + 0.005, 0, z), (w - 0.012, 0.03, 0.1), st, r=0.003) for z in (0.055, h - 0.05)]
    out += [box("玻璃門邊", (x, 0, h / 2), (0.004, 0.011, h - 0.2), surface("玻璃邊", "#6f8f86", rough=(0.1, 0.2), dirt=0.1), r=0) for x in (0.01, w)]
    for s in (-1, 1):
        out.append(rod("玻璃門把手", (w - 0.09, s * 0.055, 0.72), (w - 0.09, s * 0.055, 1.42), 0.0145, st, 26))
        out += [rod("玻璃門把手", (w - 0.09, 0, z), (w - 0.09, s * 0.055, z), 0.009, st, 14) for z in (0.8, 1.34)]
    return [group("玻璃門", out)]


def firedoor(w, h, leaf):
    """安全門：灰綠色鐵門、門弓器、水平鎖、腳踢過的刮痕"""
    m = surface("安全門漆", "#7d8a80", "Plastic004", 0.6, detail=0.3, rough=(0.32, 0.5), bump=0.0002, dirt=0.25, low=0.6, smudge=("Fingerprints006", 0.7, 0.4), scratch=("Scratches002", 0.7, 0.45))
    out = [box("安全門", (w / 2, 0, h / 2), (w, 0.045, h), m, r=0.003)]
    for s in (-1, 1):
        out += lever(w - 0.07, 1.02, s, 0.0225) + [box("安全門踢腳板", (w / 2, s * 0.0232, 0.13), (w - 0.04, 0.0014, 0.22), brushed(), r=0.0004)]
        out += [box("門弓器", (0.2, s * 0.05, h - 0.09), (0.24, 0.05, 0.06), M("鋁"), r=0.006), tube("門弓器", [(0.24, s * 0.06, h - 0.055), (0.42, s * 0.14, h - 0.045), (0.2, s * 0.07, h + 0.01)], 0.006, M("鐵灰"), smooth=False)] if s == (leaf.get("side") or 1) else []
    out += [rod("鉸鏈", (0.0, 0.026, z - 0.055), (0.0, 0.026, z + 0.055), 0.008, brushed(), 16) for z in (0.25, h / 2, h - 0.25)]
    return [group("安全門", out)]


def flushdoor(w, h, leaf):
    """木皮平板門：倉庫、主管室"""
    m = oak()
    out = [box("木門", (w / 2, 0, h / 2), (w, 0.038, h), m, r=0.002)]
    for s in (-1, 1):
        out += lever(w - 0.065, 1.0, s)
    out += [rod("鉸鏈", (0.0, 0.022, z - 0.05), (0.0, 0.022, z + 0.05), 0.0068, brushed(), 14) for z in (0.25, h / 2, h - 0.25)]
    return [group("木門", out)]


# ---------- 外殼 ----------
def office_shell(S):
    wall = rooms.paint("公司牆", "#c8c4b8", dirt=0.2, scuff=0.42, drip=0.0, damp=0.0)
    hallw = rooms.paint("電梯間牆", "#bfb8a6", dirt=0.25, scuff=0.4, drip=0.05)
    stone = rooms.tiles("電梯石材", "#8d8272", 0.6, 0.3, gap=0.003, grout="#6a6153", vary=0.05, rough=(0.1, 0.22), tilt=0.003, dirt=0.2, face=("Marble014", 1.4, 0.6))
    logo = surface("公司名稱牆", "#5f6d69", "painted_plaster_wall", 2.0, detail=0.4, rough=(0.6, 0.8), dirt=0.15, low=0.15)
    st, alu = brushed(), surface("公司鋁框", "#7f807c", rough=(0.32, 0.46), metal=0.9, dirt=0.15, smudge=("Fingerprints006", 0.6, 0.35))
    win = surface("公司鋁窗", "#8b8d89", rough=(0.34, 0.5), metal=0.85, dirt=0.28, spots=0.2)
    gl, wgl = rooms.glass("公司玻璃", 0.022), rooms.glass("公司窗玻璃", 0.045)
    car = surface("電梯內壁", "#b3b3ae", rough=(0.3, 0.42), metal=1.0, dirt=0.08, low=0.15, smudge=("Fingerprints003", 0.45, 0.16), scratch=("Scratches002", 0.45, 0.16))
    dfr = surface("公司門框", "#6f6a5e", rough=(0.36, 0.5), dirt=0.2, low=0.3)
    raw = rooms.paint("倉庫牆", "#bdb8a8", dirt=0.4, scuff=0.7, drip=0.2)
    out_wall = rooms.paint("大樓外牆", "#9a9284", dirt=0.4, scuff=0, drip=0.5)

    def walls(w):
        n = w["name"]
        return {"電梯這面牆": (stone, st, st), "電梯裡的側牆": (car, car, None), "電梯裡的後牆": (car, car, None), "電梯間的左牆": (hallw, hallw, dfr), "電梯間的右牆": (hallw, hallw, None), "公司門口這面牆": (wall, hallw, alu),
                "倉庫旁邊的牆": (wall, raw, dfr), "公司名稱牆（留白）": (wall, logo, None), "倉庫後面的牆": (wall, raw, None), "左邊的牆": (wall, wall, None), "右邊的牆": (out_wall, wall, win), "最裡面的牆": (out_wall, wall, win), "主管室的玻璃隔間": (wall, wall, alu), "主管室的側牆": (wall, wall, alu)}.get(n, (wall, wall, alu))

    def hole(w, h):
        n = h.get("name") or ""
        if n == "電梯門框":
            return dict(frame=dict(mat=st, wide=0.07, deep=0.165, sill=surface("電梯門檻", "#7d7d79", rough=(0.3, 0.45), metal=0.9, dirt=0.4)))
        if n in ("安全門框", "倉庫門框", "主管室門框"):
            return dict(frame=dict(mat=dfr, wide=0.05, deep={"安全門框": 0.15, "倉庫門框": 0.13}.get(n, 0.1)))
        if n == "玻璃門框":
            return dict(frame=dict(mat=alu, wide=0.05, deep=0.13))
        if n == "主管室玻璃框":
            return dict(make=lambda flat, line, t, h: bank.shopglass(flat, line, t, h, alu, gl, band=False, f=0.045))
        if n == "":
            into = (0, -1, 0) if isinstance(w["x"], list) else (-1, 0, 0)
            return dict(window=dict(frame=win, gl=wgl, slid={0: 0.55} if h["span"][0] == 7 else {}, latch=M("舊鍍鉻"), side=-1), portal=(0.12, into))
        return {}
    grid = rooms.boards("輕鋼架天花板")
    out = rooms.shell(S, dict(
        floor={"lift": rooms.tiles("電梯間地磚", "#8f8676", 0.6, 0.6, gap=0.002, grout="#625b4e", vary=0.04, rough=(0.08, 0.22), tilt=0.003, dirt=0.35, face=("Granite001A", 0.8, 0.5)), "car": surface("電梯地板", "#4a4a47", "Granite001A", 0.5, keep=0.2, rough=(0.3, 0.5), dirt=0.45, scratch=("SurfaceImperfections005", 0.6, 0.6)),
               "front": rooms.tiles("門面地磚", "#a39a88", 0.6, 0.6, gap=0.002, grout="#756d5f", vary=0.035, rough=(0.12, 0.28), tilt=0.003, dirt=0.35, face=("Marble014", 1.7, 0.35)),
               "store": surface("倉庫地板", "#77746b", "concrete_floor_worn_001", 2.2, keep=0.35, detail=0.9, rough=(0.45, 0.75), dirt=0.45),
               "work": rooms.tiles("辦公室塑膠地磚", "#7f7d75", 0.4572, 0.4572, gap=0.0012, grout="#55534d", vary=0.05, rough=(0.2, 0.42), tilt=0.0016, dirt=0.5, stain="#5c564a", face=("Marble014", 0.9, 0.4), bump=0.0004)},
        ceil={"lift": rooms.paint("電梯間天花板", "#c9c6bb", dirt=0.25, scuff=0), "car": brushed(), "front": grid, "store": rooms.paint("倉庫天花板", "#b9b5a8", dirt=0.45, scuff=0, stain="#7d7052"), "work": grid},
        wall=walls, hole=hole, doors={"玻璃門": glassleaf, "安全門": firedoor, "倉庫門": flushdoor, "主管室的門": flushdoor}, stretch={"主管室的側牆": (10.19, 13.4), "電梯間的左牆": (0, 2.75), "電梯間的右牆": (0, 2.75)}))
    # 地板底下墊一塊暗的，門口的接縫補石頭門檻，光才不會從縫裡漏進來
    out += [box("樓板", (0, 5.95, -0.06), (9.0, 15.4, 0.1), surface("樓板", "#3f3d39", rough=(0.8, 1.0)), r=0), box("門檻石", (0.2, 2.76, -0.0045), (2.72, 0.126, 0.01), surface("門檻石", "#6f6b62", "Granite001A", 0.5, rough=(0.2, 0.4), dirt=0.4), r=0.001), box("門檻壓條", (-1.45, 6.45, 0.003), (1.46, 0.1, 0.006), M("鋁"), r=0.002), box("門檻壓條", (-2.15, 5.785, 0.003), (0.1, 0.87, 0.006), M("鋁"), r=0.002)]
    # 踢腳線、窗台、天花板收邊
    sk, sill = surface("塑膠踢腳", "#54524b", rough=(0.4, 0.58), dirt=0.35, low=0.2), surface("窗台石", "#a39c8c", "Granite001A", 0.6, keep=0.2, detail=0.7, rough=(0.25, 0.45), dirt=0.3)
    L = [((-4.194, 9.95), (0.012, 6.9)), ((4.194, 4.61), (0.012, 3.58)), ((4.194, 9.95), (0.012, 6.9)), ((0, 13.394), (8.4, 0.012)), ((1.74, 6.394), (4.92, 0.012)), ((1.74, 6.506), (4.92, 0.012)), ((-3.15, 6.506), (2.1, 0.012)), ((-2.094, 4.06), (0.012, 2.4)), ((2.92, 2.826), (2.6, 0.012)), ((-1.68, 2.826), (0.9, 0.012)), ((2.194, 1.35), (0.012, 2.7)), ((3.02, 10.104), (2.36, 0.012)), ((0.844, 11.9), (0.012, 3.0))]
    out += [box("塑膠踢腳", (x, y, 0.045), (w, d, 0.09), sk, r=0.002) for (x, y), (w, d) in L]
    out += [box("窗台", (x, y, 0.89), (w, d, 0.03), sill, r=0.004) for (x, y), (w, d) in (((4.14, 8.35), (0.14, 2.76)), ((4.14, 11.92), (0.14, 2.42)), ((-1.65, 13.34), (4.16, 0.14)), ((2.62, 13.34), (2.62, 0.14)))]
    tr = M("鋁")
    for x0, x1, y0, y1 in ((-2.1, 4.2, 2.82, 6.4), (-4.2, 4.2, 6.5, 13.4)):
        out += [box("天花板收邊", ((x0 + x1) / 2, y, 2.693), (x1 - x0, 0.02, 0.014), tr, r=0.002) for y in (y0 + 0.01, y1 - 0.01)] + [box("天花板收邊", (x, (y0 + y1) / 2, 2.693), (0.02, y1 - y0, 0.014), tr, r=0.002) for x in (x0 + 0.01, x1 - 0.01)]
    # 電梯車廂：踢腳、門檻的溝、後牆的橫飾條
    out += [box("車廂踢腳", (-1.3, -1.525, 0.05), (1.3, 0.012, 0.1), M("鐵灰"), r=0.002)] + [box("車廂飾條", (-1.3, -1.5275, z), (1.34, 0.004, 0.012), M("鍍鉻"), r=0.001) for z in (0.8, 1.7)]
    out += [box("電梯門檻溝", (x, y, 0.0125), (0.94, 0.008, 0.002), M("黑塑膠"), r=0) for x in (-1.3, 1.2) for y in (-0.055, -0.085)]
    return out


DO["SET31"]["不用做"] = ("白板框", "窗外的大樓", "窗外的大樓窗戶")


@part("外面")
def office_out(S):
    """窗外：七樓高看出去，兩邊是別棟大樓，遠一點還有一排，下面是矮房子的屋頂"""
    g, out = random.Random(17), []
    lit_ = lit("別棟的窗", kelvin(4300), {"L2": 1.5, "L3": 0.8}, lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 0.9, 3, 0.7), 0.35, 0.65, 0.35, 1.0))
    warm = lit("別棟的窗暖", kelvin(3000), {"L2": 1.1, "L3": 0.5})
    dark = surface("別棟暗窗", "#2b3238", rough=(0.1, 0.25), spec=0.25, dirt=0.25)
    al = surface("別棟窗框", "#8d8d88", rough=(0.4, 0.6), metal=0.5, dirt=0.4)

    def tower(name, axis, at, face, w, d, z0, h, color, bay, floor, share, stripe=False):
        """一棟樓：外牆貼磁磚，一格一格的窗，有幾格亮著。axis 朝 -x 或 -y"""
        m = rooms.tiles("別棟磁磚" + color, color, 0.25, 0.08, gap=0.006, grout="#7d776b", vary=0.1, rough=(0.35, 0.6), shift=0.5, dirt=0.45, drip=0.5)
        P = (lambda u, n, z: (face - n, at + u, z)) if axis == "x" else (lambda u, n, z: (at + u, face - n, z))
        S3 = (lambda a, b, c: (b, a, c)) if axis == "x" else (lambda a, b, c: (a, b, c))
        o = [box(name, P(0, -d / 2, z0 + h / 2), S3(w, d, h), m, r=0)]
        n = int(w // bay)
        for f in range(int(h // floor)):
            z = z0 + floor * f + 0.95
            if stripe:
                o.append(box(name + "帶", P(0, 0.03, z - 0.5), S3(w + 0.03, 0.08, 0.5), surface("別棟腰帶", "#7a7468", rough=(0.5, 0.7), dirt=0.4), r=0))
            for i in range(n):
                u, r = (i - (n - 1) / 2) * bay, g.random()
                k = dark if r > share else lit_ if r > share * 0.35 else warm
                o += [box("窗外的大樓窗戶", P(u, 0.012, z + 0.65), S3(bay - 0.75, 0.03, 1.3), k, r=0), box("別棟窗框", P(u, 0.03, z + 0.65), S3(0.05, 0.05, 1.3), al, r=0)] + [box("別棟窗框", P(u, 0.032, z + q), S3(bay - 0.68, 0.05, 0.05), al, r=0) for q in (0.0, 1.3)]
                if g.random() < 0.22:
                    o.append(rod("冷氣排水管", P(u + bay * 0.3 + 0.32, 0.058 + 0.003 * f, z - 0.6), P(u + bay * 0.3 + 0.32, 0.058 + 0.003 * f, max(z0, z - 9.0)), 0.025, surface("雨水管", "#8d8a80", rough=(0.5, 0.7), dirt=0.5), 8))
                    o.append(box("室外機", P(u + bay * 0.3, 0.22, z - 0.35), S3(0.8, 0.32, 0.6), surface("室外機", "#b5b2a6", rough=(0.45, 0.65), dirt=0.45), r=0.01))
        # 屋頂：女兒牆、樓梯間、不鏽鋼水塔、水管
        top, eq = z0 + h, surface("屋頂雜物", "#8f8a7d", rough=(0.6, 0.8), dirt=0.5)
        o += [box("女兒牆", P(0, -0.1, top + 0.5), S3(w, 0.2, 1.0), m, r=0), box("樓梯間", P(-w * 0.22, -d * 0.45, top + 1.5), S3(3.4, 3.2, 3.0), eq, r=0)]
        for q in (0.12, 0.27):
            x, y, z = P(w * q, -d * 0.35, top)
            o += [box("水塔架", (x, y, z + 0.7), (1.3, 1.3, 1.4), eq, r=0), lathe("水塔", [(0, 0), (0.62, 0), (0.66, 0.12), (0.66, 1.45), (0.5, 1.72), (0.14, 1.8), (0, 1.82)], (x, y, z + 1.4), M("不鏽鋼"), 24)]
        o += [rod("外牆水管", P(w / 2 - 0.35, 0.07, z0), P(w / 2 - 0.35, 0.07, top + 0.6), 0.05, surface("雨水管", "#8d8a80", rough=(0.5, 0.7), dirt=0.5), 10)]
        return o
    out += tower("窗外的大樓", "x", 8.4, 13.0, 15.0, 9, -20, 34, "#8f8878", 2.15, 3.2, 0.42)
    out += tower("窗外的大樓", "y", -2.4, 23.0, 8.0, 8, -20, 29, "#a39a8a", 2.0, 3.2, 0.42, True)
    out += tower("遠處的大樓", "y", 6.5, 38.0, 13.0, 9, -20, 40, "#7f8588", 2.4, 3.4, 0.35)
    out += tower("遠處的大樓", "y", -14.0, 34.0, 11.0, 9, -20, 24, "#948a7d", 2.2, 3.2, 0.35)
    out += tower("遠處的大樓", "x", 26.0, 27.0, 14.0, 9, -20, 25, "#9a917f", 2.2, 3.2, 0.35)
    out += tower("遠處的大樓", "y", 21.5, 33.0, 9.0, 8, -20, 27.5, "#8a7f70", 2.1, 3.2, 0.35) + tower("遠處的大樓", "y", 33.0, 46.0, 14.0, 9, -20, 34, "#7d8386", 2.4, 3.4, 0.35)
    out += [rooms.veil((4.62, 10.0, 1.6), 7.6, 3.4, 90, ["L3"], 0.12), rooms.veil((0, 13.82, 1.6), 9.4, 3.4, 0, ["L3"], 0.12)]
    out.append(new("遠處的地", [(-90, -40, -20), (120, -40, -20), (120, 150, -20), (-90, 150, -20)], [(0, 1, 2, 3)], surface("遠處的地", "#5f5d57", rough=(0.8, 1.0), dirt=0.4)))
    for i in range(16):                                          # 下面的矮房子：鐵皮屋頂、水塔
        x, y, w, d, h = g.uniform(-22, 30), g.uniform(16, 34), g.uniform(5, 10), g.uniform(5, 9), g.uniform(8, 14)
        if (x < 13 and y < 24 and abs(x + 2.4) < 6) or (x > 12 and y < 17):
            continue
        out += [box("矮房子", (x, y, -20 + h / 2), (w, d, h), surface("矮房子牆", "#948c7e", rough=(0.7, 0.9), dirt=0.5), r=0), box("鐵皮屋頂", (x, y, -20 + h + 0.8), (w * 0.9, d * 0.9, 0.12), surface("鐵皮屋頂" + str(i % 3), ("#5f7567", "#7d5a4c", "#7f8488")[i % 3], rough=(0.5, 0.7), metal=0.2, dirt=0.5), r=0, tilt=(3, 0)), lathe("水塔", [(0, 0), (0.55, 0), (0.6, 0.2), (0.6, 1.2), (0.45, 1.45), (0, 1.55)], (x + w * 0.2, y - d * 0.2, -20 + h + 0.9), brushed(), 20)]
    return out


# ---------- 電梯間 ----------
@part("右邊的電梯門", "左邊的電梯門")
def liftdoor(p, at, turn, k):
    """關著的電梯門：兩片髮絲不鏽鋼，中間一條縫、摸過的手印"""
    m = kit.MATS["電梯內壁"]
    return [box("電梯門關著", (at[0] + s * 0.2405, at[1], 1.052), (0.4785, 0.03, 2.098), m, r=0.002) for s in (-1, 1)] + [box("電梯門縫", (at[0], at[1] - 0.004, 1.052), (0.004, 0.02, 2.09), M("橡膠黑"), r=0)]


@part("電梯按鈕")
def callbutton(p, at, turn, k):
    def f():
        st = brushed()
        out = [slab("電梯按鈕板", (0, -0.002, 1.1), (0.12, 0.012, 0.32), st, 0.008, 0.002, face="y")]
        for z, on in ((1.16, True), (1.05, False)):
            g = lit("電梯按鈕光", (1.0, 0.52, 0.16), rooms.on(["L1", "L2", "L3"], 4.0)) if on else surface("電梯按鈕環", "#8d8b85", rough=(0.3, 0.45), metal=0.4)
            out += [lathe("電梯按鈕", [(0.0235, 0), (0.0235, 0.004), (0.019, 0.0045), (0.019, 0)], (0, -0.008, z), g, 40, tilt=(90, 0)), lathe("電梯按鈕", [(0, 0), (0.0185, 0), (0.0185, 0.005), (0.0165, 0.0065), (0, 0.0065)], (0, -0.008, z), st, 36, tilt=(90, 0))]
        out += [lathe("螺絲", [(0, 0), (0.004, 0), (0.0035, 0.0015), (0, 0.0015)], (0, -0.008, z), M("鍍鉻"), 14, tilt=(90, 0)) for z in (0.965, 1.235)]
        return [group("電梯按鈕", out)]
    return stamp("電梯按鈕", f, at, turn)


@part("樓層顯示（留白）")
def floorsign(p, at, turn, k):
    w, d, h = p["size"]
    g = lit("樓層顯示的光", (1.0, 0.25, 0.1), rooms.on(["L1", "L2", "L3"], 0.10))
    return [slab("樓層顯示（留白）", at, (w, d, h), brushed(), 0.012, 0.003, face="y"), slab("樓層顯示（留白）", (at[0], at[1] + d / 2, at[2]), (w - 0.05, 0.004, h - 0.04), M("亮黑"), 0.006, 0.001, face="y"), box("樓層顯示的光", (at[0], at[1] + d / 2 + 0.0024, at[2]), (0.1, 0.0006, 0.05), g, r=0)]


@part("電梯裡的扶手")
def handrail(p, at, turn, k):
    w = p["size"][0]
    x, y, z = at
    return [rod("電梯裡的扶手", (x - w / 2, y, z), (x + w / 2, y, z), 0.017, brushed(), 28)] + [tube("扶手座", [(x + s * w * 0.36, y, z), (x + s * w * 0.36, y - 0.035, z - 0.012), (x + s * w * 0.36, y - 0.058, z - 0.012)], 0.008, brushed()) for s in (-1, 1)] + [lathe("扶手頭", [(0, -0.004), (0.017, 0), (0.014, 0.01), (0, 0.012)], (x + s * w / 2, y, z), brushed(), 24, tilt=(0, 90 * s)) for s in (-1, 1)]


@part("電梯裡的燈")
def liftlamp(p, at, turn, k):
    g = lit("電梯裡的燈", kelvin(4600), rooms.on(["L1", "L2", "L3"], 9.0), lambda N, v: N.ramp(N.noise(N.add("ShaderNodeNewGeometry").outputs["Position"], 3.0, 2), 0.3, 0.7, 0.85, 1.05))
    (w, d, _), z = p["size"], 2.344
    return [box("電梯裡的燈", (at[0] + sx * w * 0.255, at[1] + sy * d * 0.255, z), (w * 0.47, d * 0.47, 0.008), g, r=0.001) for sx in (-1, 1) for sy in (-1, 1)] + [box("電梯燈框", (at[0], at[1], z - 0.004), (w, 0.02, 0.012), brushed(), r=0.002), box("電梯燈框", (at[0], at[1], z - 0.004), (0.02, d, 0.0118), brushed(), r=0.002)] + [box("電梯燈框", (at[0] + sx * w / 2, at[1], z - 0.004), (0.025, d + 0.03, 0.013), brushed(), r=0.002) for sx in (-1, 1)] + [box("電梯燈框", (at[0], at[1] + sy * d / 2, z - 0.004), (w, 0.025, 0.0128), brushed(), r=0.002) for sy in (-1, 1)]


@part("電梯裡的按鈕面板")
def carpanel(p, at, turn, k):
    """電梯裡的一整排樓層鈕，沒有數字"""
    d, w, h = p["size"]
    st, out = brushed(), []
    out.append(slab("電梯裡的按鈕面板", (0, 0, 0), (w, d * 0.5, h), st, 0.006, 0.002, face="y"))
    out.append(slab("樓層小窗", (0, -d * 0.26, h / 2 - 0.09), (w - 0.06, 0.003, 0.07), M("亮黑"), 0.004, 0.001, face="y"))
    for i in range(12):
        x, z = (-0.035, 0.035)[i % 2], h / 2 - 0.2 - (i // 2) * 0.07
        out += [lathe("樓層鈕", [(0.017, 0), (0.017, 0.003), (0.014, 0.0034), (0, 0.0034)], (x, -d * 0.25, z), lit("亮著的樓層鈕", (1.0, 0.52, 0.16), rooms.on(["L1", "L2", "L3"], 3.0)) if i == 5 else surface("樓層鈕", "#b7b4aa", rough=(0.3, 0.45), dirt=0.2), 30, tilt=(90, 0))]
    return [put(group("電梯裡的按鈕面板", out), at, -90)]


@part("消防栓箱")
def hydrant(p, at, turn, k):
    """嵌在牆上的消防栓箱：不鏽鋼門、上面一顆紅燈、警鈴、按鈕"""
    def f():
        rd = surface("消防紅", "#8f2620", "Plastic004", 0.5, detail=0.25, rough=(0.28, 0.44), dirt=0.2, low=0.3, scratch=("Scratches002", 0.6, 0.35))
        out = [box("消防栓箱", (0, 0, 0.75), (0.75, 0.22, 1.3), rd, r=0.006), slab("消防栓箱門", (0, -0.113, 0.62), (0.69, 0.01, 0.92), rd, 0.008, 0.003, face="y"), slab("消防栓箱上門", (0, -0.113, 1.24), (0.69, 0.01, 0.26), rd, 0.008, 0.003, face="y")]
        out += [slab("消防栓箱把手", (0.27, -0.12, 0.66), (0.045, 0.008, 0.11), M("鍍鉻"), 0.008, 0.002, face="y"), slab("消防栓箱把手", (0.27, -0.126, 0.665), (0.028, 0.006, 0.06), M("鐵灰"), 0.005, 0.001, face="y")]
        out += [lathe("消防紅燈", [(0, 0), (0.034, 0), (0.036, 0.004), (0.031, 0.03), (0.02, 0.043), (0, 0.047)], (0, -0.117, 1.3), lit("消防紅燈", (1.0, 0.06, 0.03), rooms.on(["L1", "L2", "L3"], 1.6)), 36, tilt=(90, 0)), lathe("警鈴", [(0, 0), (0.062, 0), (0.064, 0.006), (0.058, 0.02), (0.03, 0.03), (0, 0.032)], (-0.2, -0.117, 1.24), rd, 40, tilt=(90, 0)), lathe("消防按鈕", [(0, 0), (0.045, 0), (0.046, 0.008), (0.03, 0.01), (0.028, 0.004), (0, 0.004)], (0.2, -0.117, 1.24), rd, 36, tilt=(90, 0)), lathe("消防按鈕", [(0, 0.004), (0.016, 0.004), (0.016, 0.009), (0, 0.0095)], (0.2, -0.117, 1.24), M("黑塑膠"), 24, tilt=(90, 0))]
        out += [rod("鉸鏈", (-0.34, -0.116, z - 0.04), (-0.34, -0.116, z + 0.04), 0.006, M("鍍鉻"), 12) for z in (0.28, 0.95)]
        out.append(slab("消防栓貼紙（留白）", (-0.06, -0.1185, 0.86), (0.36, 0.0008, 0.12), desk.paper(None, "#b9b4a4", 7), 0.004, 0.0002, face="y"))
        return [group("消防栓箱", out)]
    return stamp("消防栓箱", f, at, turn)


@part("樓層公告（留白）")
def directory(p, at, turn, k):
    """電梯間的樓層表：鋁框、一條一條的空白牌"""
    d, w, h = p["size"]
    a, bk = M("鋁"), surface("樓層表底", "#4a5254", rough=(0.4, 0.6), dirt=0.2)
    out = [box("樓層公告（留白）", (0, 0, 0), (w, 0.01, h), bk, r=0.001)] + [box("樓層公告框", (0, -0.004, s * (h / 2)), (w + 0.03, 0.02, 0.022), a, r=0.003) for s in (-1, 1)] + [box("樓層公告框", (s * (w / 2), -0.004, 0), (0.022, 0.0198, h), a, r=0.003) for s in (-1, 1)]
    for i in range(9):
        z = h / 2 - 0.075 - i * 0.081
        out += [box("樓層牌（留白）", (0.055, -0.0062, z), (w - 0.17, 0.003, 0.062), surface("樓層牌", "#b9b7ae", rough=(0.35, 0.5), dirt=0.2), r=0.001), box("樓層牌（留白）", (-w / 2 + 0.065, -0.0062, z), (0.065, 0.003, 0.062), surface("樓層牌", "#b9b7ae"), r=0.001)]
    return [put(group("樓層公告（留白）", out), at, 90)]


@part("公司門牌（留白）")
def plate(p, at, turn, k):
    w, d, h = p["size"]
    return [slab("公司門牌（留白）", (at[0], at[1] - 0.006, at[2]), (w, 0.006, h), surface("門牌壓克力", "#c1beb3", rough=(0.12, 0.26), coat=0.3, dirt=0.12), 0.006, 0.002, face="y")] + [lathe("門牌螺絲", [(0, 0), (0.0085, 0), (0.009, 0.002), (0.009, 0.007), (0.007, 0.009), (0, 0.009)], (at[0] + sx * (w / 2 - 0.025), at[1] - 0.008, at[2] + sz * (h / 2 - 0.025)), M("鍍鉻"), 22, tilt=(90, 0)) for sx in (-1, 1) for sz in (-1, 1)]


@part("門禁刷卡機")
def reader(p, at, turn, k):
    w, d, h = p["size"]
    out = [slab("門禁刷卡機", at, (w, d, h), M("黑塑膠"), 0.012, 0.004, face="y"), slab("門禁刷卡機", (at[0], at[1] - d / 2, at[2] - 0.02), (w - 0.02, 0.003, h - 0.07), M("亮黑"), 0.008, 0.001, face="y"), box("門禁燈", (at[0], at[1] - d / 2 - 0.001, at[2] + h / 2 - 0.022), (0.03, 0.002, 0.006), lit("門禁燈", (1.0, 0.1, 0.05), rooms.on(["L1", "L2", "L3"], 2.0)), r=0.001)]
    return out


# ---------- 門面 ----------
@part("門面櫃檯")
def reception(p, at, turn, k):
    """櫃檯：前面一片木格柵、石頭檯面、裡面低一階的工作桌、抽屜櫃、燈條"""
    def f():
        w, top = oak(), surface("櫃檯人造石", "#b7b1a3", "Granite001A", 0.5, keep=0.2, detail=0.5, rough=(0.16, 0.26), dirt=0.2, smudge=("Fingerprints003", 0.45, 0.12), coat=0.1)
        bk, wh = surface("格柵底", "#3b362f", rough=(0.6, 0.8), dirt=0.2), surface("櫃檯白板", "#bcb8ac", rough=(0.36, 0.52), dirt=0.22, low=0.35, scratch=("Scratches002", 0.6, 0.3))
        out = [box("門面櫃檯", (0, -0.292, 0.59), (2.09, 0.03, 0.97), bk, r=0.001)]
        n = 52
        out += [box("木格柵", (-1.03 + 2.06 / (n - 1) * i, -0.318, 0.59), (0.022, 0.024, 0.968), w, r=0.002) for i in range(n)]
        out += [box("櫃檯檯面", (0, -0.27, 1.095), (2.16, 0.32, 0.035), top, r=0.008), box("櫃檯工作桌", (0, 0.1, 0.735), (2.03, 0.62, 0.028), surface("櫃檯桌板", "#a59a87", "Plastic004", 0.6, detail=0.3, rough=(0.32, 0.48), dirt=0.25, smudge=("Fingerprints006", 0.5, 0.4)), r=0.002), box("櫃檯踢腳", (0, -0.312, 0.05), (2.04, 0.03, 0.1), brushed(), r=0.002)]
        out += [box("櫃檯側板", (s * 1.04, 0, 0.54), (0.05, 0.62, 1.078), wh, r=0.003) for s in (-1, 1)] + [box("櫃檯內板", (0, -0.262, 0.91), (2.03, 0.026, 0.33), wh, r=0.002)]
        q = bank.pedestal(color="#9a9c97")[0]
        out.append(put(q, (0.72, 0.1, 0), 180))
        return [group("門面櫃檯", out)]
    return stamp("門面櫃檯", f, at, turn)


@part("櫃檯上的訪客登記簿")
def visitors(p, at, turn, k):
    return [put(o, (at[0], at[1], 1.1125), turn) for o in desk.open_book(5, 0.4, 0.28, "表格")]


@part("櫃檯上的筆")
def visitpen(p, at, turn, k):
    return stamp(("筆", "#22262e"), lambda: [group("筆", desk.pen("#22262e"))], (at[0], at[1], 1.1135), turn + 90)


@part("公司名稱（留白，字後製貼）")
def logo(p, at, turn, k):
    """離牆的壓克力板：四顆不鏽鋼螺柱，後面有一圈淡淡的光"""
    w, d, h = p["size"]
    g = lit("招牌背光", kelvin(4200), {"L1": 2.4, "L2": 2.4, "L3": 0.0})
    out = [slab("公司名稱（留白，字後製貼）", (at[0], at[1] - 0.012, at[2]), (w, 0.012, h), surface("招牌壓克力", "#c5c2b7", rough=(0.18, 0.32), coat=0.25, dirt=0.1), 0.008, 0.002, face="y")]
    out += [rod("招牌螺柱", (at[0] + sx * (w / 2 - 0.05), 6.4, at[2] + sz * (h / 2 - 0.05)), (at[0] + sx * (w / 2 - 0.05), at[1] - 0.026, at[2] + sz * (h / 2 - 0.05)), 0.0095, M("鍍鉻"), 24) for sx in (-1, 1) for sz in (-1, 1)]
    out += [box("招牌背光", (at[0], at[1] + 0.001, at[2] + s * (h / 2 - 0.02)), (w - 0.08, 0.006, 0.01), g, r=0) for s in (-1, 1)]
    return out


@part("茶几上的雜誌")
def magazines(p, at, turn, k):
    """三本雜誌疊著，封面只有色塊"""
    def f():
        out = []
        for i, (c, d, t) in enumerate((("#8a7f6e", "#b9b2a0", 8), ("#5d7177", "#c2b79f", -14), ("#a3654c", "#cfc6b2", 3))):
            q = [box("雜誌", (0, 0, 0.0035), (0.21, 0.28, 0.006), surface("雜誌內頁", "#cfcbbf", "Paper001", 0.1, rough=(0.4, 0.6)), r=0.0006), box("雜誌封面（留白）", (0, 0, 0.0069), (0.2105, 0.2805, 0.0006), surface("雜誌封面" + c, c, rough=(0.14, 0.28), dirt=0.05, coat=0.15), r=0), box("雜誌色塊", (0, -0.03, 0.0073), (0.17, 0.15, 0.0003), surface("雜誌色塊" + d, d, rough=(0.14, 0.28), dirt=0.05), r=0)]
            out.append(put(group("雜誌", q), (0.012 * i, -0.01 * i, 0.0076 * i), t))
        return [group("茶几上的雜誌", out)]
    return stamp("雜誌", f, (at[0], at[1], at[2] - p["size"][2] / 2), turn)


DO["SET31"]["門口地墊"] = bank.DO["SET21"]["門口地墊"]


# ---------- 倉庫 ----------
@part("舊螢幕")
def oldscreen(p, at, turn, k):
    """靠在牆邊的舊螢幕，背面朝外，線還捲在上面"""
    def f():
        o = group("舊螢幕", desk.monitor(None, 0.5, 0.31))
        c = tube("捲起來的線", [(0.09 * math.cos(q) * (1 + 0.05 * math.sin(q * 3)), 0.075 + 0.002 * (q % 3), 0.3 + 0.05 * math.sin(q)) for q in np.linspace(0, 5.2 * math.pi, 46)], 0.0032, M("黑線"))
        return [o, things.real(c)]
    return stamp("舊螢幕", f, (at[0], at[1], 0.0), 90 + turn, tilt=(7, 0))


@part("捲起來的海報")
def tubes_(p, at, turn, k):
    x, y = at[0], at[1]
    out = []
    for i, (a, b, r, h, c, t) in enumerate(((0.0, 0.0, 0.038, 1.2, "#b3ab98", (0, 4)), (-0.02, 0.1, 0.03, 0.96, "#a08a68", (2, 5)), (0.015, -0.09, 0.026, 1.06, "#c4c1b6", (-2, 3)))):
        out.append(lathe("捲起來的海報", [(r * 0.35, 0.004), (r, 0), (r, h), (r * 0.94, h), (r * 0.9, h - 0.02), (r * 0.5, h - 0.012), (r * 0.35, h - 0.02)], (x + a, y + b, 0.002), surface("海報捲" + c, c, "Paper001", 0.3, detail=0.6, rough=(0.5, 0.7), dirt=0.2), 32, tilt=t))
    out += [lathe("橡皮筋", [(0.0385, 0), (0.0398, 0.002), (0.0385, 0.004)], (x, y, z), M("橡膠黑"), 28, tilt=(0, 4)) for z in (0.3, 0.86)]
    return out


@part("摺疊梯")
def ladder(p, at, turn, k):
    """收起來的鋁梯：兩排腳、寬踏板、藍色塑膠腳墊"""
    def f():
        a, out = M("鋁"), []
        for s in (-1, 1):
            out += [box("梯腳", (s * 0.2, 0.018, 0.7), (0.022, 0.055, 1.38), a, r=0.004), box("梯腳", (s * 0.18, -0.024, 0.66), (0.018, 0.026, 1.3), a, r=0.003), slab("梯腳墊", (s * 0.2, 0.018, 0.022), (0.03, 0.065, 0.044), plastic("#3f5f7d"), 0.008, 0.004), slab("梯腳墊", (s * 0.18, -0.024, 0.02), (0.026, 0.034, 0.04), plastic("#3f5f7d"), 0.006, 0.003)]
        for i in range(4):
            z = 0.28 + 0.3 * i
            out += [box("踏板", (0, 0.016, z), (0.38, 0.05, 0.075), a, r=0.004)] + [box("踏板防滑條", (0, 0.016 + q, z + 0.0378), (0.36, 0.004, 0.0016), M("鐵灰"), r=0) for q in (-0.015, 0, 0.015)]
        out.append(slab("梯頂", (0, 0.004, 1.395), (0.42, 0.1, 0.03), plastic("#3f5f7d"), 0.02, 0.006))
        return [group("摺疊梯", out)]
    return stamp("摺疊梯", f, (at[0], at[1], 0), turn - 90, tilt=(-4, 0))


@part("電腦螢幕和鍵盤")
def nightscreens(p, at, turn, k):
    """沒人的半夜，螢幕幾乎都關了，只有一台忘了關、停在很暗的待機畫面"""
    return common.DO["電腦螢幕和鍵盤"]({**p, "screen": {"L1": 0.6, "L2": 0.4 if k % 3 else 0.0, "L3": 0.1 if k == 4 else 0.0}}, at, turn, k)


# ---------- 主管室 ----------
@part("主管桌上的檔案夾")
def bossfile(p, at, turn, k):
    c = surface("主管卷宗", "#6d2f2a", "Leather011", 0.4, detail=0.3, rough=(0.36, 0.52), dirt=0.15)
    return stamp("主管卷宗", lambda: [group("主管桌上的檔案夾", [slab("卷宗", (0, 0, 0.0035), (0.24, 0.32, 0.007), c, 0.006, 0.002), box("卷宗的紙", (0.002, 0, 0.0095), (0.21, 0.297, 0.006), desk.paper("表格", "#d2cec1", 7), r=0.0005), slab("卷宗", (-0.004, 0, 0.0155), (0.24, 0.32, 0.004), c, 0.006, 0.0015, tilt=(0, -1.6))])], (at[0], at[1], 0.7555), turn)


@part("主管室的書櫃")
def bookcase(p, at, turn, k):
    """玻璃門書櫃：上面一層一層的書和資料夾，下面木門"""
    def inside(r, z, h):
        if r == 0:
            return []
        out = []
        for i, zz in enumerate((z, z + 0.36, z + 0.72)):
            q = desk.binders(5, i + 11) if i != 1 else desk.books(8, 21)
            out += [put(group("書櫃裡的書", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in q]), (-0.16 + 0.1 * i, 0.03, zz + 0.002), 0)]
        out += [put(group("書櫃裡的獎牌", fu.trophy(0.62)), (0.28, 0.02, z + 0.362), 10), put(group("書櫃裡的書", desk.books(4, 24)), (0.24, 0.02, z + 0.722), 84)]
        return out
    return stamp("主管書櫃", lambda: fu.cabinet(0.9, 0.42, 1.8, "#7d6a55", (0.62, 1.13), None, glass=(1,), name="書櫃", inside=inside, shelves=[0.05 + 0.62 + 0.35, 0.05 + 0.62 + 0.71]), at, turn)


@part("主管室的獎盃")
def bosstrophy(p, at, turn, k):
    h = p["size"][2]
    return stamp("主管獎盃", lambda: fu.trophy(h / 0.32), (at[0], at[1], at[2] - h / 2), -90)


@part("主管的螢幕")
def bossscreen(p, at, turn, k):
    return stamp("主管電腦", lambda: desk.computer({"L1": 1.0, "L2": 0.9}, 1), (at[0], at[1], 0.7555), turn)


@part("主管桌上的公文")
def bosspapers(p, at, turn, k):
    return stamp("主管公文", lambda: desk.pile(38, mats=[desk.paper("表格", "#d5d1c5", 1), desk.paper("課本", "#cfd2cc", 2), desk.paper()], seed=9), (at[0], at[1], 0.7555), turn)


@part("公佈欄（留白）")
def board(p, at, turn, k):
    """員工佈告欄：軟木、釘了幾張空白的單子、值日表、名片"""
    from school import corkboard
    return corkboard((-4.196, at[1], at[2]), (p["size"][1], p["size"][0], p["size"][2]), "+x", "#8d7452", "公佈欄", cork=True)


def loose31(S):
    """尺寸表裡沒寫的小東西：天花板的出風口和灑水頭、開關插座、便條、桌下的線、零食籃、貼在冰箱上的紙"""
    D, out = 0.7405, []
    for x, y in ((0.0, 5.1), (-1.5, 9.3), (-1.5, 11.7), (3.3, 9.3), (3.3, 11.7), (-3.9, 9.9)):
        out += stamp("出風口", bank.vent, (x, y, 2.696), 0)
    for x, y in ((2.1, 3.9), (-2.1, 7.5), (0.3, 9.3), (-0.3, 12.3), (1.5, 12.9), (3.9, 8.1)):
        out += stamp("灑水頭", sprinkler, (x, y, 2.698), 0)
    for x, y in ((1.5, 4.5), (-3.3, 10.5), (1.5, 9.9), (3.9, 12.9)):
        out += stamp("煙霧偵測器", lambda: [lathe("煙霧偵測器", [(0, 0), (0.05, 0), (0.052, -0.008), (0.044, -0.028), (0.03, -0.036), (0, -0.038)][::-1], (0, 0, 0), M("白塑膠"), 36)], (x, y, 2.698))
    out += stamp("灑水頭", sprinkler, (-1.4, 1.35, 2.598)) + stamp("煙霧偵測器", lambda: [lathe("煙霧偵測器", [(0, 0), (0.05, 0), (0.052, -0.008), (0.044, -0.028), (0.03, -0.036), (0, -0.038)][::-1], (0, 0, 0), M("白塑膠"), 36)], (1.3, 1.35, 2.598))
    # 開關、插座
    out += stamp("開關板", lambda: fu.switchplate(3), (2.0, 2.822, 1.28), 180) + stamp("開關板", lambda: fu.switchplate(3), (0.6, 6.502, 1.28), 180) + stamp("開關板", lambda: fu.switchplate(3), (0.932, 10.6, 1.28), 90)
    for x, y, t in ((-4.196, 8.6, 90), (-4.196, 10.7, 90), (4.196, 5.8, -90), (3.4, 6.396, 0), (0.6, 13.396, 0), (3.95, 13.396, 0)):
        out += stamp("插座板", fu.outlet, (x, y, 0.3), t)
    # 桌上的便條、筆、紙；螢幕旁邊
    for x, y, t, s in ((-2.08, 7.7, -86, 1), (-1.86, 8.5, 92, 2), (-1.4, 9.86, 88, 3), (-2.6, 9.02, -94, 4), (2.84, 7.9, -88, 5), (-2.05, 10.9, -90, 6)):
        out += stamp(("便條紙", s), lambda: desk.sticky(3, s), (x, y, D), t)
    for x, y, t, c in ((-1.34, 9.36, 70, "#22262e"), (-1.42, 9.56, 118, "#7d4f38"), (-2.58, 8.2, -60, "#2f4f86"), (2.34, 7.9, -100, "#22262e"), (-2.56, 11.0, -75, "#8a2a2a")):
        out += stamp(("筆", c), lambda: [group("筆", desk.pen(c))], (x, y, D + 0.001), t)
    out += stamp("攤開的筆記本", lambda: desk.open_book(7, 0.29, 0.2, "橫線"), (-1.44, 8.52, D), 82) + stamp("會議資料", lambda: [desk.page("會議資料", 0.21, 0.297, desk.paper("表格", "#d2cec1", 12), 3, 0.007)], (-2.42, 9.62, D), -70) + stamp("釘書機", lambda: desk.stapler("#3d3f42"), (-2.12, 11.2, D), -70)
    out += stamp("桌上的檔案夾", lambda: desk.files(7, 5), (-2.1, 9.44, D), -90) + stamp("桌上的檔案夾2", lambda: desk.binders(3, 6), (2.83, 9.3, D), -90)
    # 桌下和地上的線
    for i, (x, y) in enumerate(((-2.05, 7.7), (-1.9, 9.0), (-2.05, 10.4), (2.9, 7.6), (2.88, 9.0))):
        out.append(kit.cable("桌下的線", [(x - 0.1, y, 0.05), (x + 0.03, y + 0.2, 0.008), (x - 0.02, y + 0.7, 0.008), (x - 0.06, y + 1.1, 0.02)], 0.0032, M(("黑線", "灰線")[i % 2]), 0.008, 0.06, 6, 80 + i))
    # 倉庫：牆上的明管、分線盒、插座，掛著的盤點表
    out += traces.conduit([(-2.22, 2.822, 2.28), (-4.18, 2.822, 2.28)], (0, 1), [(-3.36, 2.822, 2.28), (-2.36, 2.822, 2.28)]) + traces.conduit([(-3.36, 2.822, 2.33), (-3.36, 2.822, 2.695)], (0, 1)) + traces.conduit([(-2.36, 2.822, 2.23), (-2.36, 2.822, 1.36)], (0, 1), [(-2.36, 2.822, 1.32)])
    out += stamp("插座板", fu.outlet, (-2.36, 2.862, 1.32), 180) + stamp("掛著的板夾", lambda: traces.clipboard(seed=5), (-2.74, 2.8215, 1.6), 180, tilt=(0, 1.6))
    # 茶水區：零食籃、洗碗精、貼在牆上的值日表；冰箱上的磁鐵和紙
    out += stamp("零食籃", snackbasket, (-3.35, 13.16, 0.8), 6) + stamp("洗碗精", lambda: things.pump("#a9b06f", 0.18), (-0.93, 13.24, 0.8), 160)
    out += [put(o, (0.62, 13.396, 1.5), 0, (0, 1.5)) for o in fu.pinned(0.21, 0.297, "表格", 21, "#d2cdb9", pins=False, tape=True)]
    # 沙發旁的插頭線、倉庫裡掉在地上的紙和膠帶
    out += stamp("膠帶捲", lambda: [lathe("膠帶捲", [(0.026, 0), (0.05, 0), (0.05, 0.048), (0.026, 0.048), (0.026, 0)], (0, 0, 0), surface("膠帶", "#a08a5c", rough=(0.12, 0.26), dirt=0.1, coat=0.3), 44)], (-2.92, 5.3, 0.001), 0) + stamp("廢紙團", lambda: things.litter(1, 0.032, 41, "紙"), (-3.3, 4.5, 0.001), 30)
    # 牆上的時鐘（空白面）、窗邊的小風扇線、衣架上的識別證帶子
    out += stamp("公司時鐘", lambda: fu.clock(0.15, "#3a3b3c"), (-3.1, 6.506, 2.2), 180)
    return out


def sprinkler():
    """灑水頭"""
    return [group("灑水頭", [lathe("灑水頭", [(0, 0), (0.034, 0), (0.036, -0.004), (0.02, -0.008), (0.011, -0.01), (0.009, -0.024), (0, -0.026)][::-1], (0, 0, 0), M("鍍鉻"), 28), lathe("灑水頭", [(0, -0.043), (0.014, -0.0425), (0.0145, -0.041), (0, -0.0405)], (0, 0, 0), M("鍍鉻"), 24)] + [rod("灑水頭", (s * 0.008, 0, -0.022), (s * 0.009, 0, -0.042), 0.0016, M("鍍鉻"), 8) for s in (-1, 1)])]


def snackbasket():
    """公用零食籃：籃子裡幾包沒有字的零食"""
    out = [things.real(o) if o.type != "MESH" or o.modifiers else o for o in fu.basket(0.3, 0.22, 0.1, "#8d7f68", 5)]
    for i, (x, y, c, t, z) in enumerate(((-0.08, 0.02, "#a3472f", 80, 0.03), (0.0, -0.03, "#5f7f5a", 95, 0.035), (0.075, 0.01, "#b9934a", 70, 0.03), (0.02, 0.05, "#5a7387", 110, 0.05))):
        q = group("零食", [things.real(o) if o.type != "MESH" or o.modifiers else o for o in desk.snack(c, 0.1, 0.13, i + 2)])
        out.append(put(q, (x, y, z), t, (38, 8 * (-1) ** i)))
    return out


DO["SET31"]["最後"] = [loose31]

SHELL = {"SET31": office_shell}
SKY = {"SET31": {"L1": dict(az=52, el=46), "L2": dict(sky=(0.30, 0.34, 0.6), power=0.06, sunp=0), "L3": dict(sky=(0.44, 0.40, 0.46), power=0.034, sunp=0)}}
