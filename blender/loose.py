"""蓋好之後查一遍：有沒有東西浮在半空中、有沒有東西快掉下去、有沒有線拉到一半就斷掉、有沒有好幾個疊在同一點。

照片縮小看不出來，放大就很假：水瓶離桌面半公分、燈架的腳沒踩到地、延長線的插頭拉出一條線，二十公分後斷在地板上。

    python loose.py --stuff 材質資料夾 SET01 SET21      不寫場景就全部查。SET01 是攝影棚，大約半分鐘

浮著的：碰得到的東西一件一件連起來，最後沒有連到房子的，就是浮著的。差 2.5 公釐以內算有碰到。同樣的寫成一行，離得最遠的排最前面。
貼在牆上、天花板上的差一公分以內多半看不出來；放在桌上、架上、地上的，差五公釐就看得出來。窗外的房子離鏡頭遠，不查。
快掉下去的：站在桌上、架上，可是重心不在撐得住的地方。例如杯子有一半懸在桌子外面。斜斜靠著東西的不算。
疊在同一點的：同一個名字、一樣大、位置也一樣。公佈欄的四根邊框全部跑到正中間變成十字，就是這樣（put() 會蓋掉零件自己原本的位置，一整組要搬用 stamp()）。
斷掉的線：每一條用 tube()、cable() 做的線看頭尾兩端，旁邊沒有東西可以接的就列出來，後面寫哪些機位看得到（960×1728 的位置）。
衣架的鉤子、鞋帶本來就有一頭是空的，看一眼知道就好。沒有機位看得到的不列，要看加 --all。
"""
import argparse
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
NEAR = 0.0025
HOUSE = ("地板", "地磚", "牆", "天花板", "踢腳板")


def around(S):
    """房間外圍再加一公尺半，超過的不查。攝影棚沒有窗外，全部查"""
    R = S.get("rooms")
    return R and (np.array([min(r[k][0] for r in R) - 1.5 for k in "xy"]), np.array([max(r[k][1] for r in R) + 1.5 for k in "xy"]))


def solids(box=None):
    """場景裡每一件東西：名字、最上層那一件的名字、點、面、只在哪些時段出現"""
    import bpy
    dg, out = bpy.context.evaluated_depsgraph_get(), []
    for o in bpy.context.scene.objects:
        if o.type not in ("MESH", "CURVE") or o.hide_render or o.get("proto") or o.get("cutter"):
            continue
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        if m and m.polygons:
            co, ed = np.empty(len(m.vertices) * 3), np.empty(len(m.edges) * 2, int)
            m.vertices.foreach_get("co", co)
            m.edges.foreach_get("vertices", ed)
            M, r = np.array(o.matrix_world), o
            while r.parent:
                r = r.parent
            V = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            if box and ((V[:, :2].max(0) < box[0]) | (V[:, :2].min(0) > box[1])).any():
                e.to_mesh_clear()
                continue
            out.append((o.name.split(".")[0], r.name.split(".")[0], V, [tuple(p.vertices) for p in m.polygons], ed.reshape(-1, 2), o.get("only") or "", o.get("part") or ""))
        e.to_mesh_clear()
    return out


def stacked(L):
    """完全疊在同一點的：名字一樣、點數一樣、每一個點都在同一個位置"""
    seen = {}
    for n, _, V, _, _, only, _ in L:
        k = (n, len(V), only, *(int(round(float(v) * 2000)) for v in (*V.min(0), *V.max(0), *V[len(V) // 3])))
        seen.setdefault(k, []).append(V.mean(0))
    return [(k[0], v[0], len(v)) for k, v in seen.items() if len(v) > 1]


def tree(V, F):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons([Vector(v) for v in V], F)


def floating(L, T):
    """碰得到的連成一串，沒連到最大那一串（房子）的回傳出來"""
    from mathutils import Vector
    up = list(range(len(L)))
    lo, hi = np.array([x[2].min(0) for x in L]), np.array([x[2].max(0) for x in L])

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    def gap(a, b, d):
        """a 的點離 b 的面多近，超過 d 就不管"""
        W, best = L[a][2], None
        W = W[((W > lo[b] - d) & (W < hi[b] + d)).all(1)]
        for v in W if len(W) <= 4000 else W[np.random.default_rng(1).choice(len(W), 4000, replace=False)]:
            h = T[b].find_nearest(Vector(v), d)
            if h[0] is not None and (best is None or h[3] < best):
                best = h[3]
                if best < d * 0.2:
                    break
        return best
    for i in range(len(L)):
        for j in np.nonzero(((lo[i] < hi[i + 1:] + NEAR) & (lo[i + 1:] < hi[i] + NEAR)).all(1))[0] + i + 1:
            if top(i) != top(j) and (T[i].overlap(T[j]) or gap(i, j, NEAR) is not None or gap(j, i, NEAR) is not None):
                up[top(i)] = top(j)
    G = {}
    for i in range(len(L)):
        G.setdefault(top(i), []).append(i)
    house, out = max(G.values(), key=len), []
    for g in G.values():
        if g is house:
            continue
        near = [(d, L[j][1]) for i in g for j in range(len(L)) if j not in g and ((lo[i] < hi[j] + 0.06) & (lo[j] < hi[i] + 0.06)).all() for x, y in ((i, j), (j, i)) for d in [gap(x, y, 0.06)] if d is not None]
        out.append(("、".join(sorted({L[i][1] for i in g})), (lo[g].min(0) + hi[g].max(0)) / 2, min(near) if near else None, L[g[0]][5]))
    return out


def rim(p):
    """一堆點最外圈的那幾個，照逆時針排"""
    p = sorted({(round(float(x), 5), round(float(y), 5)) for x, y in p})

    def half(q):
        o = []
        for a in q:
            while len(o) > 1 and (o[-1][0] - o[-2][0]) * (a[1] - o[-2][1]) - (o[-1][1] - o[-2][1]) * (a[0] - o[-2][0]) <= 0:
                o.pop()
            o.append(a)
        return o[:-1]
    return p if len(p) < 3 else half(p) + half(p[::-1])


def inner(h, q, slack=0.0):
    """q 這些點在不在那一圈裡面，slack 是容許超出去多少"""
    a, b = np.array(h), np.roll(np.array(h), -1, 0)
    d = b - a
    s = d[:, 0] * (q[:, None, 1] - a[:, 1]) - d[:, 1] * (q[:, None, 0] - a[:, 0])
    return (s / np.maximum(np.linalg.norm(d, axis=1), 1e-9) >= -slack).all(1)


def tipping(L, T):
    """站在別的東西上面，可是重心不在撐得住的地方。同一樣東西的零件先併成一件；底下每一點都踩得到的（斜斜靠著的書、雨傘）不算"""
    from mathutils import Vector
    lo, hi, up, G, out = np.array([x[2].min(0) for x in L]), np.array([x[2].max(0) for x in L]), list(range(len(L))), {}, []

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for i in range(len(L)):
        for j in np.nonzero(((lo[i] < hi[i + 1:] + 0.002) & (lo[i + 1:] < hi[i] + 0.002)).all(1))[0] + i + 1:
            if L[i][6] and L[i][6] == L[j][6]:
                up[top(i)] = top(j)
    for i in range(len(L)):
        G.setdefault(top(i), []).append(i)
    for g in G.values():
        part, z = L[g[0]][6], lo[g, 2].min()
        if part in ("房子", "外面"):
            continue
        h = rim(np.concatenate([L[i][2][L[i][2][:, 2] < z + 0.003] for i in g])[:, :2])
        if len(h) < 3:
            continue
        a, b = np.min(h, 0), np.max(h, 0)
        near = [j for j in np.nonzero(((lo[:, :2] < b) & (hi[:, :2] > a)).all(1) & (lo[:, 2] < z + 0.003) & (hi[:, 2] > z - 0.006))[0] if j not in g]
        if not near:
            continue
        q = np.stack(np.meshgrid(*[np.linspace(a[k], b[k], 11) for k in (0, 1)]), -1).reshape(-1, 2)
        q = np.concatenate([q[inner(h, q)], np.array(h)])
        hit = [next((j for j in near if T[j].ray_cast(Vector((x, y, z + 0.003)), Vector((0, 0, -1)), 0.009)[0] is not None), None) for x, y in q]
        ok = np.array([j is not None for j in hit])
        if ok.all() or ok.mean() < 0.04:                           # 只是剛好擦到一點，本來就掛在別的地方
            continue
        A, C = 0.0, np.zeros(3)
        for i in g:                                                # 重心用表面積算，薄殼的東西差不多就是這樣
            for f in L[i][3]:
                v = L[i][2][list(f)]
                s = float(np.linalg.norm(sum(np.cross(v[k] - v[0], v[k + 1] - v[0]) for k in range(1, len(v) - 1)))) if len(v) > 2 else 0.0
                A, C = A + s, C + s * v.mean(0)
        C, r = C / max(A, 1e-12), rim(q[ok])
        if len(r) < 3 or not inner(r, C[None, :2], 0.002)[0]:
            out.append((part or L[g[0]][1], (lo[g].min(0) + hi[g].max(0)) / 2, float(ok.mean()), "、".join(sorted({L[j][6] or L[j][1] for j in hit if j is not None})), L[g[0]][5]))
    return out


def pieces(V, F, E):
    """同一件裡面不相連的拆開，回傳每一塊的（點的號碼、面的號碼）"""
    n = np.arange(len(V))
    while True:
        old, a, b = n.copy(), n[E[:, 0]], n[E[:, 1]]
        m = np.minimum(a, b)
        np.minimum.at(n, a, m)
        np.minimum.at(n, b, m)
        while not (n[n] == n).all():
            n = n[n]
        if (n == old).all():
            break
    own, out = n[[f[0] for f in F]], {}
    for i, k in enumerate(own):
        out.setdefault(int(k), []).append(i)
    return [(np.unique(np.concatenate([F[i] for i in fs])), fs) for fs in out.values()]


def ends(L):
    """線的頭尾：tube() 做的線，兩頭各有一片十個點的小圓片。旁邊（線的粗細再多 4 公釐）沒有東西的回傳出來"""
    from mathutils import Vector
    P, C = [], []
    for name, _root, V, F, E, _only, _part in L:
        for vs, fs in pieces(V, F, E):
            q = V[vs]
            if len(vs) == 10 and len(fs) == 8 and all(len(F[i]) == 3 for i in fs):
                C.append((len(P), name, q.mean(0), float(np.linalg.norm(q - q.mean(0), axis=1).mean())))
            k = {int(v): i for i, v in enumerate(vs)}
            P.append((name, q, [[k[v] for v in F[i]] for i in fs]))
    lo, hi, T, out = np.array([p[1].min(0) for p in P]), np.array([p[1].max(0) for p in P]), {}, []
    for me, name, c, r in C:
        best = (0.06, "")
        for i in np.nonzero(((lo <= c + 0.06) & (hi >= c - 0.06)).all(1))[0]:
            if i == me or any(P[i][0].endswith(w) for w in HOUSE) or len(P[i][1]) >= 20 and np.abs(P[i][1] - P[me][1][0]).sum(1).min() < 2e-5:      # 自己、房子、自己那條線
                continue
            if i not in T:
                T[i] = tree(P[i][1], P[i][2])
            h = T[i].find_nearest(Vector(c), best[0])
            if h[0] is not None and h[3] < best[0]:
                best = (h[3], P[i][0])
        if not best[1] or best[0] > r + 0.004:
            out.append((name, c, r, best))
    return out


def seen(S, rows, state):
    """每個線頭哪些機位看得到，在畫面的哪裡"""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view as inside
    from mathutils import Vector

    import shoot
    sc, out = bpy.context.scene, {}
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 960, 1728, 100      # 直的畫面，不先設好會算成橫的
    for q in S["cams"]:
        state(q["id"], "L2")
        for o in bpy.data.objects:
            o.hide_viewport = o.hide_render
        cam = shoot.camera(q)
        bpy.context.view_layer.update()
        dg, O = bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation.copy()
        for i, (_n, c, w, _b) in enumerate(rows):
            v = inside(sc, cam, Vector(c))
            if not (0 < v.x < 1 and 0 < v.y < 1 and v.z > 0):
                continue
            for off in ((0, 0, 0), (0, 0, 1.5), (1.5, 0, 0), (-1.5, 0, 0), (0, 1.5, 0), (0, -1.5, 0)):
                D = Vector(c) + Vector(off) * w - O
                far = D.length
                D.normalize()
                ok, p, *_ = sc.ray_cast(dg, O, D, distance=far + 0.02)
                if not ok or (p - O).length > far - 0.012:
                    out.setdefault(i, []).append("%s(%d,%d)" % (q["id"], v.x * 960, (1 - v.y) * 1728))
                    break
    return out


def main():
    import build
    import sets
    import shoot
    import table
    a = argparse.ArgumentParser()
    a.add_argument("--stuff", required=True)
    a.add_argument("--cache", default="", help="攝影棚用：算好的衣服放哪。跟 shoot.py 給同一個就不用重算")
    a.add_argument("--all", action="store_true", help="沒有機位看得到的線頭也列出來")
    a.add_argument("which", nargs="*")
    A, B, hall, bad = a.parse_args(), sets.book(), table.spec(), 0
    say = lambda v, n=2: [round(float(x), n) for x in v]
    for S in [hall] + B["sets"]:
        if A.which and S["id"] not in A.which:
            continue
        if S is hall:
            build.build(S, A.stuff, A.cache or os.path.join(tempfile.gettempdir(), "shotdesk-cloth"))
            state = lambda cam, l: shoot.state(cam, l, True)
        else:
            sets.build(S, B, A.stuff)
            state = lambda cam, l, S=S: sets.state(S, cam, l)
        L = solids(around(S))
        T = [tree(x[2], x[3]) for x in L]
        up = floating(L, T)
        bad += len(up)
        print(f"{S['id']} {S['name']}：" + (f"有 {len(up)} 樣浮著" if up else "沒有東西浮在半空中"), flush=True)
        same = {}
        for n, at, near, only in up:                               # 同樣的寫一行，離最遠的那個當例子
            same.setdefault((n, near[1] if near else "", only), []).append((near[0] if near else 9, at))
        for (n, m, only), l in sorted(same.items(), key=lambda x: -max(q[0] for q in x[1])):
            d, at = max(l, key=lambda q: q[0])
            print(f"   {n}  {len(l)} 個，" + (f"離{m}大約 {d * 1000:.0f} 公釐" if m else "6 公分內沒有東西") + f"  在 {say(at)}" + (f"，只在 {only}" if only else ""), flush=True)
        pile = stacked(L)
        bad += len(pile)
        if pile:
            print(f"   {len(pile)} 處同樣的東西疊在同一點：", flush=True)
        for n, at, k in pile:
            print(f"      {n}  {k} 個，在 {say(at)}", flush=True)
        tip = tipping(L, T)
        bad += len(tip)
        if tip:
            print(f"   {len(tip)} 樣快掉下去，重心不在撐得住的地方：", flush=True)
        for n, at, share, on, only in sorted(tip, key=lambda x: x[2]):
            print(f"      {n}  在 {say(at)}，底下只有 {share * 100:.0f}% 踩在{on}上" + (f"，只在 {only}" if only else ""), flush=True)
        rows = ends(L)
        who = seen(S, rows, state)
        rows = [(i, r) for i, r in enumerate(rows) if A.all or i in who]
        print("   線頭都有接到東西" if not rows else f"   {len(rows)} 個線頭旁邊沒有東西可以接，看一下是不是本來就該空著：", flush=True)
        for i, (n, c, r, (d, m)) in rows:
            print(f"      {n}  在 {say(c)}，粗 {r * 2000:.0f} 公釐  " + (f"離{m} {d * 1000:.0f} 公釐" if m else "附近沒東西") + ("  看得到的：" + " ".join(who[i]) if i in who else "  沒有機位看得到"), flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
