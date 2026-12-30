"""掛著的衣服。照版型做出前後兩片和袖子，掛起來讓布自己垂（布料模擬），褶子才像真的。
算過的存在 cache，數字沒改就不用重算。每件的原點在衣架勾住衣桿的地方正下方，衣服正面朝 -x。"""
import hashlib
import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import kit

CACHE = ""


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def drape(key, V, F, pin, frames=70, half=0.045, seed=1, mass=0.25, bend=0.6, tension=14, loose=0.03, damp=3.0, form=None, puff=0.0):
    """讓布垂下來。pin 是不動的點，half 是左右各留多厚（旁邊還有別件衣服），loose 是布多做幾 %，才會有褶子。
    form 是撐在裡面的衣架，puff 是裡面撐開一點，不然前後兩片會貼死"""
    sig = hashlib.sha1(json.dumps([key, frames, half, seed, mass, bend, tension, loose, damp, puff, form, 3, [int(i) for i in pin], [[int(i) for i in f] for f in F]]).encode() + V.round(5).tobytes()).hexdigest()[:16]      # 有一個數字不一樣就重算
    path = os.path.join(CACHE, f"cloth_{sig}.npz")
    if os.path.exists(path):
        return np.load(path)["v"]
    sc = bpy.context.scene
    g = np.random.default_rng(seed)
    V0 = V.copy()
    V0[:, 0] += g.normal(0, 0.0012, len(V))
    wave = sum(a * np.sin(V[:, 1] * f + p) * smooth((-V[:, 2] - 0.05) / 0.3) for a, f, p in ((0.006, 31, g.uniform(0, 6)), (0.005, 47, g.uniform(0, 6)), (0.003, 83, g.uniform(0, 6))))
    V0[:, 0] += wave
    room = half - 0.007                                         # 一開始就要在兩面牆中間。碰到牆會被推到牆外面，整件歪出去
    free = np.setdiff1d(np.arange(len(V)), pin)
    V0[free, 0] = room * np.tanh(V0[free, 0] / room)
    ob = kit.new("drape", V0, F, None, True, sharp=180)
    vg = ob.vertex_groups.new(name="pin")
    vg.add([int(i) for i in pin], 1.0, "REPLACE")
    walls = []
    for s in (-1, 1):
        w = kit.new("wall", [(s * half, -0.5, 0.1), (s * half, 0.5, 0.1), (s * half, 0.5, -1.4), (s * half, -0.5, -1.4)], [(0, 1, 2, 3)])
        if w.data.polygons[0].normal.x * s > 0:                 # 正面要朝衣服。裝反了會把衣服往外推，整件歪出去
            w.data.flip_normals()
        w.modifiers.new("c", "COLLISION")
        w.collision.thickness_outer = 0.002
        w.collision.cloth_friction = 2
        walls.append(w)
    if form:                                                    # 衣架的肩膀：中間高、兩邊斜下去
        rings = []
        for t in np.linspace(-1, 1, 17):
            a, b = 0.013 + 0.008 * abs(t), 0.012
            rings.append([(a * math.cos(q), t * form[0], -form[1] * abs(t) ** 1.2 - 0.02 + b * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 12, endpoint=False)])
        w = kit.loft("form", rings, None)
        w.modifiers.new("c", "COLLISION")
        w.collision.thickness_outer = 0.002
        w.collision.cloth_friction = 8
        walls.append(w)
    md = ob.modifiers.new("cloth", "CLOTH")
    s = md.settings
    s.quality = 8
    s.mass = mass
    s.tension_stiffness = s.compression_stiffness = tension
    s.shear_stiffness = tension * 0.5
    s.bending_stiffness = bend
    s.tension_damping = s.compression_damping = 8
    s.bending_damping = 0.8
    s.air_damping = damp
    s.vertex_group_mass = "pin"
    s.pin_stiffness = 1
    s.shrink_min = s.shrink_max = -loose
    if puff:
        s.use_pressure = True
        s.uniform_pressure_force = puff
    md.collision_settings.use_collision = True
    md.collision_settings.distance_min = 0.003
    md.collision_settings.use_self_collision = True
    md.collision_settings.self_distance_min = 0.003
    md.collision_settings.collision_quality = 3
    md.point_cache.frame_start, md.point_cache.frame_end = 1, frames + 1
    sc.frame_start, sc.frame_end = 1, frames + 1
    for f in range(1, frames + 1):
        sc.frame_set(f)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = np.empty(len(ev.data.vertices) * 3, dtype=np.float32)
    ev.data.vertices.foreach_get("co", out)
    out = out.reshape(-1, 3).copy()
    for o in [ob, *walls]:
        bpy.data.objects.remove(o)
    sc.frame_set(1)
    os.makedirs(CACHE, exist_ok=True)
    np.savez_compressed(path, v=out)
    return out


class Top:
    """上衣：外套、襯衫、大衣。先是平的版型，模擬完用 at() 問「版型上這一點現在在哪裡」，領子、口袋、釦子就能貼上去"""

    def __init__(self, key, sw=0.185, nw=0.068, sd=0.04, pad=True, ua=0.24, cw=0.172, ww=0.155, wz=0.4, hw=0.178, L=0.7, sl=0.57, cuff=0.034, arm=0.05, vd=0.3, cols=25, **sim):
        self.p = dict(sw=sw, nw=nw, sd=sd, ua=ua, cw=cw, ww=ww, wz=wz, hw=hw, L=L, sl=sl, vd=vd)
        step = 0.0165
        S, A, B = 4, 12, max(8, round((L - ua) / step))
        v = np.concatenate([np.linspace(0, sd, S, endpoint=False), np.linspace(sd, ua, A, endpoint=False), np.linspace(ua, L, B + 1)])
        self.v, self.S, self.A, self.B, self.cols = v, S, A, B, cols
        h = np.array([self.half(x) for x in v])
        self.h = h
        R = len(v)
        u = np.linspace(-1, 1, cols)
        V, F, cut, idx = [], [], [], {}
        def vert(k, p):
            if k not in idx:
                idx[k] = len(V)
                V.append(p)
            return idx[k]
        grid = {}
        for side, s in (("f", -1), ("b", 1)):
            G = np.zeros((R, cols), dtype=int)
            for r in range(R):
                for c in range(cols):
                    edge = c in (0, cols - 1)
                    seam = edge and (r <= S or r >= S + A) and r > 0
                    neck = max(0.0, 1 - r / S)                    # 領口是一個橢圓的洞，越往下越像身體
                    fat = (0.02 + 0.014 * smooth(np.array(v[r] / 0.2)) + 0.022 * neck) * (1 - abs(u[c]) ** (4 - 2 * neck) * (0.3 if S < r < S + A else 1.0))
                    G[r, c] = vert(("s", r, c) if seam else (side, r, c), (s * float(fat) if not seam else 0.0, u[c] * h[r], -v[r]))
            grid[side] = G
            for r in range(R - 1):
                for c in range(cols - 1):
                    q = tuple(int(i) for i in dict.fromkeys((G[r, c], G[r, c + 1], G[r + 1, c + 1], G[r + 1, c])))
                    if side == "f" and vd and self.open(u[c:c + 2].mean() * h[r:r + 2].mean(), v[r:r + 2].mean()):
                        cut.append(q)                               # 垂的時候先留著，領子才有地方貼；最後再拿掉
                    else:
                        F.append(q)
        self.sleeve = {}
        Ns = round(sl / step)
        for sgn, c in ((-1, 0), (1, cols - 1)):
            loop = [grid["f"][r, c] for r in range(S, S + A)] + [grid["f"][S + A, c]] + [grid["b"][r, c] for r in range(S + A - 1, S, -1)]
            n = len(loop)
            P0 = np.array([V[i] for i in loop])
            rows = [np.array(loop)]
            for i in range(1, Ns + 1):
                t = i / Ns
                rx, ry = arm * (1 - t) + cuff * t, (arm * 0.55) * (1 - t) + cuff * 0.6 * t
                cx, cy, cz = -0.012 * math.sin(t * math.pi) - 0.004 * t, sgn * (sw + 0.02 + 0.006 * t), -(sd + 0.02 + (sl - 0.02) * t)
                q = 2 * np.pi * np.arange(n) / n
                P = np.stack([cx - rx * np.sin(q), cy + sgn * ry * np.cos(q), np.full(n, cz) + 0.012 * np.cos(q) * (1 - t)], 1)
                k = float(smooth(np.array(i / 5)))
                P = P0 * (1 - k) + P * k if k < 1 else P
                base = len(V)
                V.extend(tuple(p) for p in P)
                rows.append(np.arange(base, base + n))
            for a, b in zip(rows[:-1], rows[1:]):
                for j in range(n):
                    k = (j + 1) % n
                    F.append((int(a[j]), int(a[k]), int(b[k]), int(b[j])))
            self.sleeve[sgn] = np.array(rows)
        self.grid, self.F = grid, F
        V = np.array(V, dtype=np.float64)
        pin = [i for (k, r, c), i in idx.items() if r <= S and (pad or k == "s" or r == 0)]      # 襯衫只有肩線架在衣架上，前後片自己垂
        if pad:                                                     # 西裝和大衣有墊肩，肩頭不會塌
            for sgn, R in self.sleeve.items():
                n = R.shape[1]
                pin += [int(R[i, j]) for i in (1, 2) for j in range(n) if min(j, n - j) <= n * (0.16 if i == 1 else 0.08)]
        self.V = drape("top" + key, V, F + cut, sorted(set(pin)), form=(sw * 0.9, sd), **sim)
        if pad:
            self.head()

    def head(self, m=8):
        """袖山：沒有手臂撐著，模擬出來會在肩頭底下皺成一團。改成從肩線順順地彎下來，接到往下第 m 圈"""
        V = self.V
        for sgn, R in self.sleeve.items():
            n = R.shape[1]
            top = (1 + np.cos(2 * np.pi * np.arange(n) / n)) / 2           # 1 在肩頭，0 在腋下
            L = V[R[0]].copy()
            for _ in range(6):                                              # 袖圈先理順，肩頭那幾點不動
                L = np.where(top[:, None] > 0.97, L, L * 0.5 + (np.roll(L, 1, 0) + np.roll(L, -1, 0)) * 0.25)
            V[R[0]] = L
            gone = self.p["sw"] - 0.004 - sgn * V[R[m]][:, 1].mean()        # 模擬時整隻往裡面縮：挪回肩頭正下方，皺褶照舊
            if gone > 0:
                V[R[m:], 1] += sgn * gone
            low = V[R[m]]
            far = np.linalg.norm(low - L, axis=1, keepdims=True)
            out = np.stack([np.zeros(n), sgn * (0.2 + 0.8 * top), -(1 - 0.35 * top)], 1)
            t0 = out / np.linalg.norm(out, axis=1, keepdims=True) * far * (0.7 + 0.5 * top[:, None])
            t1 = (V[R[m + 2]] - low) / 2 * m
            for i in range(1, m):
                t = i / m
                V[R[i]] = (2 * t ** 3 - 3 * t * t + 1) * L + (t ** 3 - 2 * t * t + t) * t0 + (3 * t * t - 2 * t ** 3) * low + (t ** 3 - t * t) * t1

    def half(self, v):
        p = self.p
        if v <= p["sd"]:
            return p["nw"] + (p["sw"] - p["nw"]) * v / p["sd"]
        if v < p["ua"]:
            t = (v - p["sd"]) / (p["ua"] - p["sd"])
            return p["sw"] + (p["cw"] - p["sw"]) * t - 0.02 * math.sin(math.pi * t)
        ks = [(p["ua"], p["cw"]), (p["wz"], p["ww"]), (p["L"], p["hw"])]
        for (a, x), (b, y) in zip(ks[:-1], ks[1:]):
            if v <= b + 1e-9:
                t = (v - a) / (b - a)
                return x + (y - x) * t * t * (3 - 2 * t)
        return p["hw"]

    def open(self, y, v):
        """前面 V 字領口：這裡沒有布"""
        d = self.p["vd"]
        return bool(d) and v < d and abs(y) < self.p["nw"] * (1 - v / d)

    def mesh(self, name, mat, thick=0.0022, inner=None):
        used = sorted({i for f in self.F for i in f})
        back = {o: n for n, o in enumerate(used)}
        ob = kit.new(name, self.V[used], [tuple(back[i] for i in f) for f in self.F], mat, True, uv=self.uv()[used], sharp=180)
        if inner:
            ob.data.materials.append(inner)
        sub = ob.modifiers.new("s", "SUBSURF")
        sub.levels = sub.render_levels = 1
        so = ob.modifiers.new("t", "SOLIDIFY")
        so.thickness, so.offset = thick, -1
        if inner:
            so.material_offset = 1
            so.material_offset_rim = 0
        return ob

    def uv(self):
        u = np.zeros((len(self.V), 2))
        c = np.linspace(-1, 1, self.cols)
        for side, G in self.grid.items():
            for r in range(G.shape[0]):
                u[G[r], 0] = c * self.h[r] + (0 if side == "f" else 0.6)
                u[G[r], 1] = -self.v[r]
        for sgn, R in self.sleeve.items():
            n = R.shape[1]
            for i in range(1, R.shape[0]):
                u[R[i], 0] = 1.2 * sgn + np.abs(np.arange(n) / n - 0.5) * 0.3
                u[R[i], 1] = -i * 0.0165
        return u

    def at(self, side, y, v):
        """版型上的 (y, v) 現在在空間哪裡，還有朝哪邊"""
        G = self.V[self.grid[side]]
        r = float(np.interp(v, self.v, np.arange(len(self.v))))
        h = self.half(max(0.0, min(self.p["L"], v)))
        c = (max(-1, min(1, y / h)) + 1) / 2 * (self.cols - 1)
        def q(r, c):
            r, c = min(max(r, 0), G.shape[0] - 1), min(max(c, 0), G.shape[1] - 1)
            i, j = min(int(r), G.shape[0] - 2), min(int(c), G.shape[1] - 2)
            a, b = r - i, c - j
            return (G[i, j] * (1 - a) + G[i + 1, j] * a) * (1 - b) + (G[i, j + 1] * (1 - a) + G[i + 1, j + 1] * a) * b
        # 稍微平均一下，貼上去的東西才不會跟著每一格折來折去
        P = sum(q(r + a, c + b) * w for a, b, w in ((0, 0, 0.4), (0.7, 0, 0.15), (-0.7, 0, 0.15), (0, 0.7, 0.15), (0, -0.7, 0.15)))
        n = np.cross(q(r, c + 1) - q(r, c - 1), q(r + 1, c) - q(r - 1, c))
        n = n / (np.linalg.norm(n) or 1)
        s = -1 if side == "f" else 1
        return P, n if n[0] * s > 0 else -n

    def patch(self, name, side, pts, mat, lift=0.004, thick=0.003, puff=0.0):
        """貼在表面的一片。pts[i][j] = 版型上的 (y, v)"""
        R, C = len(pts), len(pts[0])
        V = []
        for i, row in enumerate(pts):
            for j, (y, v) in enumerate(row):
                P, n = self.at(side, y, v)
                b = 4 * (j / (C - 1)) * (1 - j / (C - 1)) if C > 1 else 0
                V.append(P + n * (lift + puff * b))
        F = [(i * C + j, i * C + j + 1, (i + 1) * C + j + 1, (i + 1) * C + j) for i in range(R - 1) for j in range(C - 1)]
        uv = np.array([(p[0] + 0.3, -p[1]) for row in pts for p in row])
        ob = kit.new(name, V, F, mat, True, uv=uv, sharp=180)
        sub = ob.modifiers.new("s", "SUBSURF")
        sub.levels = sub.render_levels = 1
        so = ob.modifiers.new("t", "SOLIDIFY")
        so.thickness, so.offset = thick, 1
        return ob

    def lapel(self, name, mat, width=0.075, notch=0.33):
        """西裝領：沿著 V 字翻出來的兩片駁頭，再加一條從前面繞過後頸的領子"""
        out, d, nw = [], self.p["vd"], self.p["nw"]
        for s in (-1, 1):
            rows = []
            for i in range(17):
                t = notch + (1 - notch) * i / 16                  # 1 在第一顆釦子
                y0, v0 = nw * (1 - t), d * t
                w = width * (math.sin(math.pi * min(1, (1 - t) / 0.75) / 2) ** 0.8)
                rows.append([(s * (y0 - 0.004 + (w + 0.004) * j / 5), v0 + 0.014 * j / 5 * (1 - t)) for j in range(6)])
            out.append(self.patch(name, "f", rows, mat, 0.003, 0.003, 0.007))
        def front(s):
            for t in np.linspace(notch - 0.035, 0.04, 7):
                k = 1 - t / notch                                 # 0 在缺角，1 在肩膀
                yield self.at("f", s * nw * (1 - t), d * t)[0], (0, s, -0.02 - 0.3 * k), width * (0.56 + 0.06 * k), 0.003 + 0.019 * k ** 1.5
        out.append(self.collar(name, mat, front, width * 0.62, 0.024))
        return out

    def collar(self, name, mat, front, width, stand, thick=0.003):
        """一整條領子。front(左右) 從前面往肩膀給：(領口上的點, 往外翻的方向, 多寬, 立起來多高)；後頸這段自己接。
        翻下來那面貼著布的表面找位置，肩膀、後背轉過去都貼得住，不會像板子翹起來"""
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromPolygons([tuple(p) for p in self.V], self.F)
        path = list(front(-1))
        B, m = self.V[self.grid["b"]][0], self.cols
        for c in range(1, m - 1):
            u = c / (m - 1) * 2 - 1
            q = (1 - abs(u)) * math.pi / 2                        # 0 在肩膀，90 度在後頸中間
            path.append((B[c], (0.15 * math.sin(q), math.cos(q) * (1 if u > 0 else -1), -math.sin(q) - 0.32 * math.cos(q)), width, stand))
        path += list(front(1))[::-1]
        P = np.array([p for p, _, _, _ in path], dtype=float)
        D = np.array([Vector(q).normalized() for _, q, _, _ in path])
        W, H = np.array([w for _, _, w, _ in path]), np.array([x for _, _, _, x in path])
        up = np.array([0, 0, 1.0])
        rows = [P + D * 0.003 - up * 0.004, P + up * H[:, None] * 0.75, P + up * H[:, None] + D * 0.0035]
        for f in (0.2, 0.42, 0.7, 1.0):
            R = []
            for p, q, w, x in zip(P, D, W, H):
                at = p + q * w * f
                hit, n, _, _ = tree.find_nearest(Vector(at))
                n = np.array(n)
                if n @ np.array([at[0] / 0.03, 0, 1.0]) < 0:
                    n = -n
                R.append(np.array(hit) + n * (thick + 0.002 + x * 0.55 * (1 - f) ** 1.3))
            R = np.array(R)
            for _ in range(3):                                    # 跟旁邊的平均一下，轉角才順
                R[1:-1] = R[1:-1] * 0.5 + (R[:-2] + R[2:]) * 0.25
            rows.append(R)
        n, V = len(P), np.concatenate(rows)
        F = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(len(rows) - 1) for j in range(n - 1)]
        s = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))))
        ob = kit.new(name, V, F, mat, True, uv=np.array([(s[j] + 0.4, -i * 0.012) for i in range(len(rows)) for j in range(n)]), sharp=180)
        sub = ob.modifiers.new("s", "SUBSURF")
        sub.levels = sub.render_levels = 2
        so = ob.modifiers.new("t", "SOLIDIFY")
        so.thickness, so.offset = thick, 0
        return ob

    def strip(self, name, side, y0, y1, v0, v1, mat, lift=0.002, thick=0.002, n=20, m=3):
        """一條或一塊直的（門襟、口袋蓋）"""
        return self.patch(name, side, [[(y0 + (y1 - y0) * j / m, v0 + (v1 - v0) * i / n) for j in range(m + 1)] for i in range(n + 1)], mat, lift, thick)

    def button(self, name, side, y, v, r, mat, lift=0.004):
        P, n = self.at(side, y, v)
        ob = kit.lathe(name, [(0, 0), (r, 0), (r, r * 0.25), (r * 0.8, r * 0.42), (r * 0.6, r * 0.3), (0, r * 0.3)], (0, 0, 0), mat, 20)
        ob.rotation_euler = Vector(n).to_track_quat("Z", "Y").to_euler()
        ob.location = P + n * lift
        return ob

    def cuffs(self, name, mat, up=0.05, lift=0.0025, buttons=None):
        """袖口多一層，加釦子"""
        out = []
        for sgn, R in self.sleeve.items():
            P = self.V[R[-max(3, round(up / 0.0165)) - 1:]]
            c = P.mean(1, keepdims=True)
            d = P - c
            d[..., 2] = 0
            P = P + d / (np.linalg.norm(d, axis=2, keepdims=True) + 1e-9) * lift
            n = P.shape[1]
            V = P.reshape(-1, 3)
            F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(P) - 1) for j in range(n)]
            ob = kit.new(name, V, F, mat, True, uv=np.array([(j * 0.008, -i * 0.0165) for i in range(len(P)) for j in range(n)]), sharp=180)
            sub = ob.modifiers.new("s", "SUBSURF")
            sub.levels = sub.render_levels = 1
            so = ob.modifiers.new("t", "SOLIDIFY")
            so.thickness = 0.002
            out.append(ob)
            if buttons:
                j = n // 2 + n // 5                                # 靠後側
                for i in range(3):
                    p, q = P[-2 - i, j], (P[-2 - i, j] - P[-2 - i].mean(0))
                    q = q / np.linalg.norm(q)
                    b = kit.lathe(name, [(0, 0), (0.007, 0), (0.007, 0.002), (0, 0.0025)], tuple(p + q * 0.002), buttons, 14)
                    b.rotation_euler = Vector(q).to_track_quat("Z", "Y").to_euler()
                    out.append(b)
        return out


def hang(key, wide, L, legs=1, cols=20, thick=0.018, **sim):
    """夾著腰頭掛的褲子（legs=2）或裙子（legs=1）。wide(v) 是往下 v 公尺那裡的半寬"""
    step = 0.018
    R = round(L / step) + 1
    v = np.linspace(0, L, R)
    V, F, pin, uvs = [], [], [], []
    n = cols * 2
    split = 0.24 if legs == 2 else L + 1
    q = 2 * np.pi * np.arange(n) / n
    prev = None
    for r in range(R):
        h = wide(v[r])
        base = len(V)
        fat = 0.004 + (thick - 0.004) * float(smooth(v[r] / 0.16))    # 腰頭被夾扁，往下才慢慢鼓起來
        if v[r] < split:
            ring = [(-fat * np.sign(np.sin(a)) * abs(np.sin(a)) ** 0.6, h * np.cos(a), -v[r]) for a in q]
            V += ring
            uvs += [(0.36 * j / n, -v[r]) for j in range(n)]
            now = [list(range(base, base + n))]
            if r == 0:
                pin += now[0]
        else:                                                   # 兩條褲管
            now, m = [], n // 2 + 2
            for s in (-1, 1):
                w = h / 2 - 0.004
                qq = 2 * np.pi * np.arange(m) / m
                b2 = len(V)
                V += [(-fat * 0.8 * np.sin(a), s * (h / 2 + 0.002) + w * np.cos(a), -v[r]) for a in qq]
                uvs += [(0.6 * s + 0.2 * j / m, -v[r]) for j in range(m)]
                now.append(list(range(b2, b2 + m)))
        if prev:
            if len(prev) == len(now):
                for a, b in zip(prev, now):
                    k = len(a)
                    F += [(a[j], a[(j + 1) % k], b[(j + 1) % k], b[j]) for j in range(k)]
            else:                                               # 從腰接到兩條褲管：各自往上貼到最近的點
                A = np.array([V[i] for i in prev[0]])
                for b in now:
                    k = len(b)
                    near = [prev[0][int(np.argmin(((A - np.array(V[i])) ** 2 * np.array([4, 1, 0])).sum(1)))] for i in b]
                    for j in range(k):
                        f = [near[j], near[(j + 1) % k], b[(j + 1) % k], b[j]]
                        f = list(dict.fromkeys(f))
                        if len(f) > 2:
                            F.append(tuple(f))
        prev = now
    V = np.array(V, dtype=np.float64)
    return drape("hang" + key, V, F, pin, **sim), F, np.array(uvs)


def waist(name, V, mat, tall=0.032, n=40):
    """腰頭：最上面那圈外面再包一層"""
    top = np.array([V[j] for j in range(n)])
    out = top - top.mean(0)
    out = np.stack([np.sign(out[:, 0]) * 0.0022 * np.minimum(1, np.abs(out[:, 0]) / 0.002), np.sign(out[:, 1]) * 0.0015 * (np.abs(out[:, 1]) > np.abs(out[:, 1]).max() * 0.97), np.zeros(n)], 1)
    ob = kit.loft(name, [[tuple(p + o + np.array((0, 0, dz))) for p, o in zip(top, out)] for dz in (0.0015, -tall * 0.5, -tall)], mat, cap=(False, False), sharp=180)
    so = ob.modifiers.new("t", "SOLIDIFY")
    so.thickness, so.offset = 0.0016, 1
    return ob


def cloth(name, V, F, uv, mat, thick=0.002):
    ob = kit.new(name, V, F, mat, True, uv=uv, sharp=180)
    sub = ob.modifiers.new("s", "SUBSURF")
    sub.levels = sub.render_levels = 1
    so = ob.modifiers.new("t", "SOLIDIFY")
    so.thickness, so.offset = thick, -1
    return ob


def hanger(name, mat, wire, top=0.055, w=0.166, drop=0.036, fat=0.009, clips=None):
    """衣架。原點在衣服領口的高度，勾子往上勾住衣桿。clips：夾褲子裙子的那種，夾在多寬的地方"""
    out = []
    P = []
    for i in range(23):
        t = i / 22 * 2 - 1
        P.append((0, t * w, -0.012 - drop * abs(t) ** 1.2))
    if clips is None:
        rings = []
        for k, p in enumerate(P):
            t = abs(k / 22 * 2 - 1)
            a, b = fat * (0.75 + 0.45 * t), fat * (1.0 - 0.25 * t)
            rings.append([(p[0] + a * math.cos(q), p[1], p[2] - 0.006 + b * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 12, endpoint=False)])
        out.append(kit.loft(name, rings, mat))
        out.append(kit.rod(name, (0, -w * 0.88, -0.018 - drop * 0.9), (0, w * 0.88, -0.018 - drop * 0.9), 0.0035, mat))
    else:
        out.append(kit.rod(name, (0, -clips - 0.022, 0.024), (0, clips + 0.022, 0.024), 0.003, wire))
        for s in (-1, 1):                                       # 夾子：前後兩片夾住腰頭，上面收在橫桿上
            for x in (-1, 1):
                out.append(kit.box(name, (x * 0.0088, s * clips, -0.001), (0.0032, 0.02, 0.05), mat, tilt=(0, -x * 6)))
    r = 0.0195
    hook = [(0, 0, -0.012 if clips is None else 0.02), (0, 0, top - r - 0.004), (0, 0.004, top - r * 0.7)] + [(0, r * math.sin(q), top + r * 0.55 - r * math.cos(q)) for q in np.linspace(math.radians(40), math.radians(300), 14)]
    out.append(kit.tube(name, hook, 0.0016, wire))
    return out
