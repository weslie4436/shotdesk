"""蓋好之後查一遍：有沒有小東西陷在別的東西裡面。

照片放大就很假：馬克杯有一半在考卷裡、便利貼直直插進桌子、電話沉進桌面一公分、紅筆從一疊紙的中間穿過去。
overlap.py --cut 只說「誰碰到誰」，插著、釘著的本來就會碰到，看不出哪個是錯的；這支會算陷進去幾成、多深。

    python buried.py --stuff 材質資料夾 SET13 SET21      不寫場景就全部查。SET01 是攝影棚。一個場景一到三分鐘

做法：每一件小東西表面撒四百點，看有幾點在別的東西肚子裡。90 公分以上的大東西不查，那是別人陷進它。
列出來的是「可能錯」，不是一定錯。正常的有這幾種，看一眼知道就好：線從螢幕腳旁邊穿過去、牌子和螢幕嵌在牆上、水管進接線盒、東西裝在籃子裡。
該修的是：擺在桌上的東西陷進桌面、兩樣東西擺在同一個位置、整個關在櫃子裡面看不到（通常是高度的算法跟別人不一樣）。
修法：先想清楚那樣東西的高度是從哪裡算起的，再挪；挪完用 changed.py 比出來、mend.py 補拍。
"""
import argparse
import collections
import json
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BIG, SMALL, DOTS, DEEP, PART = 0.9, 0.012, 400, 0.0015, 0.06       # 多大的不查、多小的不查、撒幾點、多深才算、幾成才列


def bodies(box):
    """每一件看得到的東西，還有它是哪一整組的一部分"""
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
            if not (box and ((V[:, :2].max(0) < box[0]) | (V[:, :2].min(0) > box[1])).any()):
                out.append(dict(name=f"{o.get('part') or r.get('part') or r.name.split('.')[0]}／{o.name.split('.')[0]}", part=o.get("part") or r.get("part"), root=r.name, V=V, F=[tuple(p.vertices) for p in m.polygons], E=ed.reshape(-1, 2), only=o.get("only") or r.get("only") or ""))
        e.to_mesh_clear()
    return out


def scan(O):
    """哪幾件陷在別人裡面：誰、陷進誰、幾成、多深、在哪"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    import loose
    P = [(k, vs, fs, x["V"][vs].min(0), x["V"][vs].max(0)) for k, x in enumerate(O) for vs, fs in loose.pieces(x["V"], x["F"], x["E"]) if len(fs) >= 4]
    lo, hi, T = np.array([p[3] for p in P]), np.array([p[4] for p in P]), {}
    UP = [Vector(d).normalized() for d in ((0.137, 0.211, 0.968), (-0.31, 0.22, 0.925), (0.23, -0.42, 0.878))]

    def tree(i):
        """這一塊的樹。沒有封起來的（一張紙、一片玻璃）沒有肚子，回 None"""
        if i not in T:
            k, vs, fs = P[i][:3]
            x, n, m = O[k], collections.Counter(), {int(v): j for j, v in enumerate(vs)}
            for f in fs:
                q = x["F"][f]
                for a, b in zip(q, q[1:] + q[:1]):
                    n[min(a, b), max(a, b)] += 1
            T[i] = BVHTree.FromPolygons([Vector(v) for v in x["V"][vs]], [[m[v] for v in x["F"][f]] for f in fs]) if all(c == 2 for c in n.values()) else None
        return T[i]

    def depth(t, p):
        """這一點在肚子裡多深，在外面回 0。往三個方向看，穿過單數個面的就是在裡面，兩個方向同意才算"""
        yes = 0
        for d in UP:
            n, q = 0, Vector(p)
            while n < 64:
                h = t.ray_cast(q, d)
                if h[0] is None:
                    break
                n, q = n + 1, h[0] + d * 1e-5
            yes += n % 2
        return t.find_nearest(Vector(p))[3] if yes >= 2 else 0
    g, group, out = np.random.default_rng(3), collections.defaultdict(list), []
    for k, x in enumerate(O):
        group[x["root"]].append(k)
    for ks in group.values():
        V = np.concatenate([O[k]["V"] for k in ks])
        a, b = V.min(0), V.max(0)
        if not SMALL < (b - a).max() < BIG:
            continue
        tri = np.concatenate([[(O[k]["V"][f[0]], O[k]["V"][f[i]], O[k]["V"][f[i + 1]]) for f in O[k]["F"] for i in range(1, len(f) - 1)] for k in ks])
        area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        if area.sum() <= 0:
            continue
        t, u = tri[g.choice(len(tri), DOTS, p=area / area.sum())], g.random((DOTS, 2))
        u = np.where((u.sum(1) > 1)[:, None], 1 - u, u)
        Q = t[:, 0] + (t[:, 1] - t[:, 0]) * u[:, :1] + (t[:, 2] - t[:, 0]) * u[:, 1:]
        far, who, me = np.zeros(DOTS), [None] * DOTS, O[ks[0]]
        for i in np.nonzero(((lo < b) & (hi > a)).all(1))[0]:
            y = O[P[i][0]]
            if P[i][0] in ks or me["only"] and y["only"] and not set(me["only"].split(",")) & set(y["only"].split(",")):
                continue                                           # 自己的一部分，或不會同時出現的
            near = np.nonzero(((Q > lo[i]) & (Q < hi[i])).all(1))[0]
            c = tree(i) if len(near) else None
            for j in near if c else ():
                z = depth(c, Q[j])
                if z > far[j]:
                    far[j], who[j] = z, P[i][0]
        s = far > DEEP
        if s.mean() > PART and not all(O[who[j]]["part"] == me["part"] for j in np.nonzero(s)[0]):
            w = collections.Counter(O[who[j]]["name"] for j in np.nonzero(s)[0]).most_common(2)
            out.append(dict(what=me["name"], into=[n for n, _ in w], much=round(float(s.mean()), 2), deep=round(float(far.max() * 1000), 1), at=[round(float(v), 3) for v in (a + b) / 2], dots=Q[~s][:40]))
    return sorted(out, key=lambda x: -x["much"])


def seen(S, rows, state):
    """每一件哪些機位看得到，在 960×1728 照片的哪裡"""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view as inside
    from mathutils import Vector

    import shoot
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 960, 1728, 100
    for q in S["cams"]:
        state(q["id"], "L2")
        for o in bpy.data.objects:
            o.hide_viewport = o.hide_render
        cam = shoot.camera(q)
        bpy.context.view_layer.update()
        dg, C = bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation.copy()
        for x in rows:
            got = []
            for p in x["dots"]:
                v, d = inside(sc, cam, Vector(p)), Vector(p) - C
                if 0 < v.x < 1 and 0 < v.y < 1 and v.z > 0:
                    ok, h, *_ = sc.ray_cast(dg, C, d.normalized(), distance=d.length + 0.01)
                    if not ok or (h - C).length > d.length - 0.006:
                        got.append((v.x * 960, (1 - v.y) * 1728))
            if got:
                x.setdefault("cams", {})[q["id"]] = [round(float(v)) for v in (*np.min(got, 0), *np.max(got, 0))]


def main():
    import build
    import loose
    import sets
    import shoot
    import table
    a = argparse.ArgumentParser()
    a.add_argument("--stuff", required=True)
    a.add_argument("--cache", default="", help="攝影棚用：算好的衣服放哪。跟 shoot.py 給同一個就不用重算")
    a.add_argument("--all", action="store_true", help="沒有機位看得到的也列")
    a.add_argument("--out", help="結果另外存一份，每一件在每個機位的哪裡都有，拿去剪圖用")
    a.add_argument("which", nargs="*")
    A, B, hall, book = a.parse_args(), sets.book(), table.spec(), {}
    for S in [hall] + B["sets"]:
        if A.which and S["id"] not in A.which:
            continue
        if S is hall:
            build.build(S, A.stuff, A.cache or os.path.join(tempfile.gettempdir(), "shotdesk-cloth"))
        else:
            sets.build(S, B, A.stuff)
        rows = scan(bodies(loose.around(S)))
        seen(S, rows, (lambda c, l: shoot.state(c, l, True)) if S is hall else (lambda c, l, S=S: sets.state(S, c, l)))
        show = [x for x in rows if A.all or x.get("cams")]
        print(f"{S['id']} {S['name']}：" + (f"有 {len(show)} 件陷進去，看看哪些是錯的" if show else "沒有東西陷進別的東西裡"), flush=True)
        for x in show:
            print(f"   {x['much'] * 100:3.0f}%  深 {x['deep']:5.1f} 公釐  {x['what']}  陷進  {'、'.join(x['into'])}  在 {x['at']}  " + (" ".join(f"{c}({(v[0] + v[2]) // 2},{(v[1] + v[3]) // 2})" for c, v in x.get("cams", {}).items()) or "沒有機位看得到"), flush=True)
        book[S["id"]] = [{k: v for k, v in x.items() if k != "dots"} for x in rows]
    if A.out:
        json.dump(book, open(A.out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
