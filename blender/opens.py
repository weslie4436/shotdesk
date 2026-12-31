"""蓋好之後查一遍：每一扇門、每一個抽屜，是不是真的打得開。

導演看過一次「衣桿頂著櫃門」，一眼就覺得假。東西沒有互相插進去，別的檢查就查不出來，所以另外寫這一支。

    python opens.py --stuff 材質資料夾 SET21 SET71      不寫場景就全部查。一個場景一到四分鐘
    python opens.py --stuff 材質資料夾 --all SET21      打得開的也列出來

做法：門從關著開始轉，掃過的那一塊裡面有沒有東西。轉到七十五度以前撞到的，寫「只能開到幾度」；抽屜拉不到三十公分的，寫「只能拉出幾公分」。
牆上的門用尺寸表的 `leaf`；櫃子、冰箱這些，哪一邊是門、門軸在哪裡寫在下面的 DOORS，用零件自己的座標（面向 -y，公尺）。
新做一種會開的東西，就在 DOORS 加一行。人坐的椅子推得開，不算擋到；地上薄薄的墊子、紙也不算。
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
WIDE, PULL = 55, 0.30                                          # 門要開得到幾度、抽屜要拉得出多少
LOW = 0.03                                                     # 比這個低的（地墊、紙、水）門掃得過去
SKIP = ("地板", "地磚", "踢腳", "門檻", "天花板")                # 房子本身。牆另外算：門本來就是裝在牆上
SEAT = ("椅", "凳")                                            # 推得開的


def pair(half, y, z0, z1, wide=None, mid=0.0):
    """對開門：兩扇的門軸在左右兩邊"""
    return [("門", (mid + s * half, y), -s, wide or half, z0, z1, -1) for s in (-1, 1)]


def one(x, y, d, wide, z0, z1, out=-1):
    """一扇門：門軸在 (x, y)，關著的時候往 x 的哪一邊伸（d 是 1 或 -1），往 y 的哪一邊開"""
    return [("門", (x, y), d, wide, z0, z1, out)]


def drawer(x, y, w, z0, z1, out=-1):
    return [("抽屜", (x, y), 1, w, z0, z1, out)]


def flap(x, y, w, z0, z1):
    """往下翻的門（烤箱）：放平之後往前伸出來的長度等於門高"""
    return [("翻門", (x, y), 1, w, z0, z1, -1)]


DOORS = {                                                       # 併成一件之後的名字：[(哪一種, 門軸或正中間, 方向, 寬, 底, 頂, 往哪邊開)]
    "鐵櫃": pair(0.447, -0.218, 0.05, 1.8),
    "矮櫃": pair(0.447, -0.218, 0.05, 0.8),
    "掃具櫃": pair(0.372, -0.233, 0.06, 1.8),
    "學生置物櫃": lambda w, d, h: [q for i in range(3) for q in one(-w / 2 + w / 3 * i + 0.006, -d / 2 - 0.007, 1, w / 3 - 0.012, 0.03, h)],
    "抽屜櫃": drawer(0, -0.29, 0.36, 0.05, 0.69),
    "辦公桌": lambda w, d, h: drawer(w / 2 - 0.235, -0.31, 0.37, 0.07, 0.7),
    "主管桌": drawer(-0.555, -0.31, 0.4, 0.12, 0.7) + drawer(0.555, -0.31, 0.4, 0.12, 0.7),
    "影印機": drawer(0, -0.315, 0.545, 0.06, 0.63),
    "微波爐": one(-0.222, -0.171, 1, 0.335, 0.03, 0.26),
    "小冰箱": one(-0.23, -0.238, 1, 0.45, 0.03, 0.83),
    "烤箱": flap(0, -0.32, 0.5, 0.055, 0.415),
    "保險箱": one(-0.176, -0.184, 1, 0.34, 0.02, 0.4),
    "後吧檯": [q for i in range(7) for q in pair(0.444, -0.28, 0.1, 0.84, 0.44, -2.7 + 0.9 * i)],
    "金庫門": one(0.565, -0.055, -1, 1.13, 0.05, 2.05),
    "門面櫃檯": drawer(0.72, 0.39, 0.36, 0.05, 0.69, 1),
    "麵攤車": one(0.145, 0.355, -1, 0.484, 0.14, 0.54, 1) + one(0.175, 0.355, 1, 0.323, 0.14, 0.59, 1) + one(0.826, 0.355, -1, 0.323, 0.14, 0.59, 1) + drawer(0.5, 0.36, 0.65, 0.62, 0.79, 1),
    "飲料冰箱": one(-0.298, -0.316, 1, 0.596, 0.17, 1.6),
    "咖啡吧檯": [q for i in (0, 2, 3) for q in drawer(-0.98 + 0.6535 * i, 0.345, 0.64, 0.12, 0.86, 1)],
    "點餐櫃檯": drawer(-0.441, 0.345, 0.87, 0.12, 0.86, 1),
    "消防栓箱": one(-0.34, -0.118, 1, 0.685, 0.16, 1.08),
    "配電箱": one(-0.168, -0.047, 1, 0.33, -0.23, 0.23),
    "提款機": one(-0.29, -0.306, 1, 0.58, 0.08, 0.82),
}
MORE = {                                                        # 沒有併成一件的：場景裡的位置、轉幾度、門
    "SET21": [("廁所洗手台櫃子", (2.84, 11.35), 90, pair(0.421, -0.226, 0.1, 0.76, 0.418)), ("進櫃檯的小門", (1.75, 6.43), 0, one(-0.42, -0.02, 1, 0.84, 0.1, 0.95))],
}


def points(V, F, lo, hi, step=0.025):
    """一件東西落在這個範圍裡的點。大片的面只看角會漏掉，所以面上每兩公分半也取一點"""
    out = [V[((V > lo) & (V < hi)).all(1)]]
    for f in F:
        for i in range(1, len(f) - 1):
            a, b, c = V[f[0]], V[f[i]], V[f[i + 1]]
            if (np.maximum(np.maximum(a, b), c) < lo).any() or (np.minimum(np.minimum(a, b), c) > hi).any():
                continue
            n = int(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / step) + 1
            if n < 2:
                continue
            n = min(n, 160)
            u, v = np.meshgrid(np.arange(n + 1) / n, np.arange(n + 1) / n)
            k = u + v <= 1 + 1e-9
            u, v = u[k][:, None], v[k][:, None]
            P = a + (b - a) * u + (c - a) * v
            out.append(P[((P > lo) & (P < hi)).all(1)])
    return np.concatenate(out)


def reach(P, kind, d, wide, z0, z1, out):
    """點已經換成「門軸在原點、關著的時候往 x 伸」的座標。回傳第一個撞到的在哪裡：(幾度或幾公尺, 那一點)；沒撞到就 None"""
    y = P[:, 1] * out                                           # 變成正的才是門會掃到的那一邊
    z = (P[:, 2] > z0 + 0.012) & (P[:, 2] < z1 - 0.012)
    if kind == "門":
        x = P[:, 0] * d
        r = np.hypot(x, y)
        k = z & (y > 0.03) & (x > -0.02) & (r > 0.06) & (r < wide - 0.012)
        g = np.degrees(np.arctan2(y, x))
    elif kind == "抽屜":
        k, g = z & (np.abs(P[:, 0]) < wide / 2 - 0.012) & (y > 0.03) & (y < 0.4), y
    else:
        k, g = (np.abs(P[:, 0]) < wide / 2 - 0.012) & (y > 0.05) & (y < z1 - z0) & (P[:, 2] > z0 - 0.02) & (P[:, 2] < z1), y
    if not k.any():
        return None
    i = np.flatnonzero(k)[g[k].argmin()]
    return float(g[i]), i


def walls(S):
    """牆上的門：[(名字, 門軸, 關著的時候往哪個方向, 往哪一邊開, 寬, 底, 頂)]，方向都是角度"""
    import rooms
    out = []
    for w in S["walls"]:
        flat = "y" in w and not isinstance(w["y"], list)
        line = w["y"] if flat else w["x"]
        for h in w.get("holes") or []:
            ls = h.get("leaf") or []
            for s in ls if isinstance(ls, list) else [ls]:
                shut = {**s, "open": 0}
                (_, _, at, turn, wide, tall), = rooms.leaves(flat, line, w["t"], {**h, "leaf": shut})
                a = rooms.leaves(flat, line, w["t"], {**h, "leaf": {**s, "open": 20}})[0]
                side = 1 if (a[3] - turn + 540) % 360 - 180 > 0 else -1
                n = (s.get("side") or 1) * w["t"] / 2                  # 打開的時候門軸在牆的那一面
                at = (at[0], at[1] + n, at[2]) if flat else (at[0] + n, at[1], at[2])
                out.append((s.get("name", "門"), at, turn, side, wide, at[2], at[2] + tall))
    return out


def check(S, L):
    """[(哪一扇, 在哪裡, 撞到什麼, 幾度或幾公尺, 哪一種, 哪些時段)]，打得開的「撞到什麼」是 None"""
    import bpy
    todo = []
    for n, at, turn, side, wide, z0, z1 in walls(S):
        a = np.radians(turn)
        todo.append((n, np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1.0]]), np.array([at[0], at[1], 0.0]), "門", 1, wide, z0, z1, side, None, ""))
    for o in bpy.context.scene.objects:
        n = o.name.split(".")[0]
        if n not in DOORS or o.type != "MESH" or o.hide_render or o.get("proto") or not o.get("part"):
            continue
        q = DOORS[n]
        if callable(q):
            c = np.array(o.bound_box)
            s = c.max(0) - c.min(0)
            q = q(0.9 if n == "學生置物櫃" else 1.2 if n == "辦公桌" else s[0], 0.4 if s[1] < 0.46 and s[2] < 1 else 0.43, s[2])
        M = np.array(o.matrix_world)
        R = M[:3, :3] / np.linalg.norm(M[:3, :3], axis=0)
        for kind, (x, y), d, wide, z0, z1, out in q:
            todo.append((n, R.T, M[:3, 3] + R @ np.array([x, y, 0.0]), kind, d, wide, z0, z1, out, o.name, o.get("only") or ""))
    for n, (x0, y0), t, q in MORE.get(S["id"], []):
        a = np.radians(t)
        R = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1.0]])
        todo += [(n, R.T, np.array([x0, y0, 0.0]) + R @ np.array([x, y, 0.0]), kind, d, wide, z0, z1, out, None, "") for kind, (x, y), d, wide, z0, z1, out in q]
    res = []
    for n, R, at, kind, d, wide, z0, z1, out, me, only in todo:
        far = wide + 0.05 if kind == "門" else 0.5 + wide / 2
        lo, hi = at + (-far, -far, z0 - 0.05), at + (far, far, z1 + 0.05)
        best = None
        for name, top, V, F, _, when, part, obj in L:
            if obj == me or part == n and me is None or part == "房子" and (name == n or "門" in name or name.startswith(SKIP)) or any(k in name or k in part for k in SEAT):
                continue
            if when and only and not set(when.split(",")) & set(only.split(",")):
                continue
            if (V.max(0) < lo).any() or (V.min(0) > hi).any() or V[:, 2].max() < LOW:
                continue
            P = points(V, F, lo, hi)
            if not len(P):
                continue
            q = reach((P - at) @ R.T, kind, d, wide, z0, z1, out)
            if q and (best is None or q[0] < best[0]):
                best = (q[0], name, part, P[q[1]], when)
        ok = best is None or best[0] >= (WIDE if kind == "門" else PULL if kind == "抽屜" else z1 - z0 - 0.02)
        res.append((ok, n, at, kind, best, only))
    return res


def main():
    a = argparse.ArgumentParser()
    a.add_argument("which", nargs="*")
    a.add_argument("--stuff", required=True)
    a.add_argument("--all", action="store_true")
    A = a.parse_args()
    import loose
    import sets
    B, bad = sets.book(), 0
    for S in B["sets"]:
        if A.which and S["id"] not in A.which:
            continue
        sets.build(S, B, A.stuff)
        res = check(S, solids(loose.around(S)))
        no = [r for r in res if not r[0]]
        bad += len(no)
        print(f"{S['id']} {S['name']}：{len(res)} 扇門和抽屜，" + (f"{len(no)} 個打不開" if no else "都打得開"), flush=True)
        for ok, n, at, kind, best, only in res:
            if ok and not A.all:
                continue
            how = "打得開" if best is None else f"只能開到 {best[0]:.0f} 度" if kind == "門" else f"只能拉出 {best[0] * 100:.0f} 公分"
            hit = "" if best is None else f"，撞到 {best[2]}／{best[1]}，在 [{', '.join(f'{v:.2f}' for v in best[3])}]" + (f"，只在 {best[4]}" if best[4] else "")
            print(f"   {n}的{kind}  在 [{at[0]:.2f}, {at[1]:.2f}]：{how}{hit}" + (f"（{only}）" if only else ""), flush=True)
    sys.exit(1 if bad else 0)


def solids(box):
    """跟 loose.py 的一樣，後面多記一欄：場景裡的全名（同名的分得開）"""
    import bpy

    import loose
    dg, out = bpy.context.evaluated_depsgraph_get(), []
    for o in bpy.context.scene.objects:
        if o.type not in ("MESH", "CURVE") or o.hide_render or o.get("proto") or o.get("cutter"):
            continue
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        if m and m.polygons:
            co = np.empty(len(m.vertices) * 3)
            m.vertices.foreach_get("co", co)
            M = np.array(o.matrix_world)
            V = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            if not (box and ((V[:, :2].max(0) < box[0]) | (V[:, :2].min(0) > box[1])).any()):
                out.append((o.name.split(".")[0], "", V, [tuple(p.vertices) for p in m.polygons], None, o.get("only") or "", o.get("part") or "", o.name))
        e.to_mesh_clear()
    return out


if __name__ == "__main__":
    main()
