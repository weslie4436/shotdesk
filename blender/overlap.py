"""蓋好之後查一遍：有沒有兩個面疊在同一個平面上，而且真的有機位看得到。

兩個面疊在一起，算圖的時候光會被另外那一面擋住，照片裡就是一塊黑（門框的角、櫃子的邊、柱子的頂）。
用眼睛找很容易漏，這支一個場景一兩分鐘查完，不用拍照。

    python overlap.py --stuff 材質資料夾 SET01 SET21      不寫場景就全部查。SET01 是攝影棚

找到的會印出多大、哪兩樣東西、在哪裡、哪些機位的哪種時段看得到（A21 = A2 機位的 L1，後面多一個 x 是外套還掛著的時候）。
修法：讓其中一個縮進去或凸出來半公釐以上。

順便找「做了卻沒人認領」的東西：做法裡蓋了，卻沒有回傳，它就會留在原點，照片裡多一塊來路不明的板子。
只想查這個就加 --loose，快很多。

加 --cut 會列出誰穿進誰：兩隻鞋長在一起、箱子插進櫃子。插著、釘著、疊著的本來就會穿進去一點，所以只列出來用看的，不算錯。
"""
import argparse
import collections
import math
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SEE_THROUGH = ("玻璃", "壓克力")


def clip(P, Q):
    """兩個凸多邊形重疊的那一塊，還有它的面積"""
    def area(p):
        return sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p))) / 2
    if area(Q) < 0:
        Q = Q[::-1]
    out = list(P)
    for i in range(len(Q)):
        a, b = Q[i], Q[(i + 1) % len(Q)]
        old, out = out, []
        for j in range(len(old)):
            p, q = old[j], old[(j + 1) % len(old)]
            s, t = ((b[0] - a[0]) * (v[1] - a[1]) - (b[1] - a[1]) * (v[0] - a[0]) for v in (p, q))
            if s >= 0:
                out.append(p)
            if (s >= 0) != (t >= 0):
                k = s / (s - t)
                out.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
        if len(out) < 3:
            return [], 0
    return out, abs(area(out))


def faces():
    """場景裡每一個平的、比 4 平方公分大的面：朝哪、離原點多遠、四個角、是誰、什麼材質、只在哪些時段出現"""
    import bpy
    dg, out = bpy.context.evaluated_depsgraph_get(), []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.get("proto") or o.get("cutter"):
            continue
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        if m.polygons:
            ar, co, M = np.empty(len(m.polygons)), np.empty(len(m.vertices) * 3), np.array(o.matrix_world)
            m.polygons.foreach_get("area", ar)
            m.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            for i in np.nonzero(ar * abs(np.linalg.det(M[:3, :3])) ** (2 / 3) > 0.0004)[0]:
                p = m.polygons[i]
                v = co[list(p.vertices)]
                n = np.cross(v[1] - v[0], v[2] - v[0])
                if len(v) > 8 or np.linalg.norm(n) < 1e-9:
                    continue
                n /= np.linalg.norm(n)
                if np.abs((v - v[0]) @ n).max() < 2e-5:
                    s = o.material_slots
                    mt = s[min(p.material_index, len(s) - 1)].material if s else None
                    out.append((n, float(n @ v[0]), v, f"{o.get('part') or o.name}/{mt.name if mt else ''}", o.get("only") or ""))
        e.to_mesh_clear()
    return out


def pairs(F):
    """疊在同一個平面上、又朝同一邊的兩個面"""
    box, seen, out = collections.defaultdict(list), set(), []
    for k, f in enumerate(F):
        d = f[1] / 6e-5
        for q in {math.floor(d), math.floor(d + 0.5) + 10 ** 9}:
            box[(*np.round(f[0] * 400).astype(int), q)].append(k)
    for ks in box.values():
        if len(ks) < 2 or len(ks) > 4000:
            continue
        n = F[ks[0]][0]
        u = np.cross(n, (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        P = [(k, F[k][2] @ u, F[k][2] @ w) for k in ks]
        B = np.array([(a.min(), a.max(), b.min(), b.max()) for _, a, b in P])
        for i in range(len(P) - 1):
            R = B[i + 1:]
            for j in np.nonzero((R[:, 0] < B[i, 1] - 1e-3) & (R[:, 1] > B[i, 0] + 1e-3) & (R[:, 2] < B[i, 3] - 1e-3) & (R[:, 3] > B[i, 2] + 1e-3))[0] + i + 1:
                key = tuple(sorted((P[i][0], P[j][0])))
                a, b = F[key[0]], F[key[1]]
                if key in seen or (a[4] and b[4] and not set(a[4].split(",")) & set(b[4].split(","))):
                    continue
                seen.add(key)
                r, s = clip(list(zip(P[i][1], P[i][2])), list(zip(P[j][1], P[j][2])))
                if s > 0.0003:
                    at = [n * a[1] + u * x + w * y for x, y in r]
                    out.append((s, a, b, np.mean(at, axis=0), at))
    return out


def look(S, hit, states):
    """從每個機位、每種時段看過去，中間沒有東西擋著的才算。玻璃當作看得穿。states：怎麼換時段，攝影棚跟其他場景不一樣"""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view as inside
    from mathutils import Vector

    import shoot
    sc, out = bpy.context.scene, {}
    for q in S["cams"]:
        cam = shoot.camera(q)
        for l, (tail, state) in ((l, x) for l in ("L1", "L2", "L3") for x in states.items()):
            state(q["id"], l)
            for o in bpy.data.objects:
                o.hide_viewport = o.hide_render
            bpy.context.view_layer.update()
            dg, C = bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation.copy()

            def seen(t):
                v, D = inside(sc, cam, Vector(t)), Vector(t) - C
                if not (0 < v.x < 1 and 0 < v.y < 1 and v.z > 0):
                    return False
                far, go = D.length, 0.0
                D.normalize()
                for _ in range(12):
                    ok, p, _n, _i, ob, _m = sc.ray_cast(dg, C + D * go, D, distance=far - go + 0.01)
                    if not ok:
                        return False
                    if (p - C).length > far - 0.0015:
                        return True
                    s = ob.material_slots
                    if not (s and s[0].material and any(k in s[0].material.name for k in SEE_THROUGH)):
                        return False
                    go = (p - C).length + 0.0005
                return False
            for s, a, b, mid, at in hit:
                if any(f[4] and l not in f[4].split(",") for f in (a, b)) or (np.array(C) - mid) @ a[0] <= 0:
                    continue
                if any(seen(t) for t in [mid] + [mid * 0.4 + x * 0.6 for x in at]):
                    z = out.setdefault((a[3], b[3], *np.round(mid * 4).astype(int)), [0, mid, set()])
                    z[2].add(q["id"] + l[1] + tail)
                    if s > z[0]:
                        z[0], z[1] = s, mid
    return sorted(((*k[:2], *z) for k, z in out.items()), key=lambda x: -x[2])


def loose():
    """做了卻沒放好的：每一件回傳過的都有 part，樣本都藏起來了，剩下看得到的就是漏掉的"""
    import bpy
    from mathutils import Vector
    bpy.context.view_layer.update()
    obs = [o for o in bpy.context.scene.objects if o.type in ("MESH", "CURVE", "SURFACE", "FONT") and not o.get("part") and not o.get("proto") and not o.hide_render]
    return [(o.name, [round(v, 2) for v in o.matrix_world @ (sum((Vector(b) for b in o.bound_box), Vector()) / 8)]) for o in obs]


def cut():
    """誰穿進誰：最上層的東西一件一件比，回傳（名字、名字、穿進去幾個面、在哪）。同一種的兩件排最前面，多半是放太近"""
    import bpy
    from mathutils.bvhtree import BVHTree
    dg, L, out = bpy.context.evaluated_depsgraph_get(), [], []
    for r in bpy.context.scene.objects:
        if r.parent or r.hide_render or r.get("proto") or r.get("cutter"):
            continue
        V, F = [], []
        for o in [r, *r.children_recursive]:
            if o.type not in ("MESH", "CURVE") or o.hide_render or o.get("cutter"):
                continue
            e = o.evaluated_get(dg)
            m, n = e.to_mesh(), len(V)
            V += [o.matrix_world @ v.co for v in m.vertices]
            F += [[i + n for i in p.vertices] for p in m.polygons]
            e.to_mesh_clear()
        if F:
            a = np.array([tuple(v) for v in V])
            L.append((r.name.split(".")[0], BVHTree.FromPolygons(V, F), a.min(0), a.max(0)))
    for i, (n, t, lo, hi) in enumerate(L):
        for m, u, l2, h2 in L[i + 1:]:
            if (lo < h2).all() and (l2 < hi).all():
                k = len(t.overlap(u))
                if k:
                    out.append((n, m, k, (np.maximum(lo, l2) + np.minimum(hi, h2)) / 2))
    return sorted(out, key=lambda x: (x[0] != x[1], -x[2]))


def main():
    import build
    import sets
    import shoot
    import table
    a = argparse.ArgumentParser()
    a.add_argument("--stuff", required=True)
    a.add_argument("--cache", default="", help="攝影棚用：算好的衣服放哪。跟 shoot.py 給同一個就不用重算")
    a.add_argument("--loose", action="store_true")
    a.add_argument("--cut", action="store_true")
    a.add_argument("which", nargs="*")
    A, B, hall, bad = a.parse_args(), sets.book(), table.spec(), 0
    for S in [hall] + B["sets"]:
        if A.which and S["id"] not in A.which or A.loose and not A.cut and S is hall:
            continue
        if S is hall:
            build.build(S, A.stuff, A.cache or os.path.join(tempfile.gettempdir(), "shotdesk-cloth"))
            states = {"": lambda cam, l: shoot.state(cam, l, False), "x": lambda cam, l: shoot.state(cam, l, True)}
        else:
            sets.build(S, B, A.stuff)
            states = {"": lambda cam, l, S=S: sets.state(S, cam, l)}
            lost = loose()                                         # 攝影棚的東西沒有記名字，這項只查其他場景
            bad += len(lost)
            print(f"{S['id']} {S['name']}：" + (f"有 {len(lost)} 件做了沒放好" if lost else "每一件都有放好"), flush=True)
            for n, at in lost:
                print(f"   {n}  在 {at}", flush=True)
        if A.cut:
            both = collections.defaultdict(list)
            for x, y, k, at in cut():
                both[x, y].append((k, at))
            for (x, y), l in both.items():                         # 同樣兩種東西很多對的，寫一行就好，位置是穿最多的那一對
                print(f"   {x}  穿進  {y}  {len(l)} 對，最多 {l[0][0]} 個面  在 {[round(float(v), 2) for v in l[0][1]]}", flush=True)
        if A.loose or A.cut:
            continue
        got = look(S, pairs(faces()), states)
        bad += len(got)
        print(f"{S['id']} {S['name']}：" + (f"有 {len(got)} 處疊在一起" if got else "沒有疊在一起的面"), flush=True)
        for x, y, s, at, cams in got:
            print(f"   {s * 1e4:7.1f} 平方公分  {x}  ＋  {y}  在 {[round(float(v), 3) for v in at]}  看得到的：{' '.join(sorted(cams))}", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
