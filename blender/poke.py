"""蓋好之後再查一遍：有沒有東西從別的東西表面穿出來。

籃子裡的包裹從籃子壁穿出一個角、鍵盤從一張紙中間冒出來、吊牌從層板底下透上來。這種照片放大一定露餡，前面三支都抓不到：
籃子壁和紙是薄片，沒有肚子可以陷進去（buried.py），兩個面也沒有疊在一起（overlap.py）。
這支找的是兩樣東西互相切過去的那條線，而且只列機位真的看得到的。

    python poke.py --stuff 材質資料夾 --out 結果.json SET13 SET41      不寫場景就全部查。SET01 是攝影棚。一個場景二到五分鐘

列出來的是「看得到切過去的線」，不是一定錯。正常的有三種：插著的（圖釘、插頭、筆在筆筒裡）、嵌著的（開關、螢幕）、接著的（水管進牆、把手鎖在門上）。
該修的是：籃子箱子裡的東西穿出來、一張紙被下面的東西頂穿、兩樣東西擺在同一個地方。
"""
import argparse
import collections
import json
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DEEP, WIDE, TRY, LOOK = 0.003, 7, 10, 36                           # 穿出去多深才算、照片上多長才算（960 寬的照片幾點）、每一對量幾個地方、每一對看幾點


def bodies(box):
    """每一件看得到的東西：點、三角形、每個三角形是第幾塊、屬於哪一整組"""
    import bpy
    dg, out = bpy.context.evaluated_depsgraph_get(), []
    for o in bpy.context.scene.objects:
        if o.type not in ("MESH", "CURVE") or o.get("proto") or o.get("cutter"):
            continue
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        if m and len(m.polygons):
            m.calc_loop_triangles()
            co, t, ed = np.empty(len(m.vertices) * 3), np.empty(len(m.loop_triangles) * 3, int), np.empty(len(m.edges) * 2, int)
            m.vertices.foreach_get("co", co)
            m.loop_triangles.foreach_get("vertices", t)
            m.edges.foreach_get("vertices", ed)
            M, r = np.array(o.matrix_world), o
            while r.parent:
                r = r.parent
            V = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            if not (box and ((V[:, :2].max(0) < box[0]) | (V[:, :2].min(0) > box[1])).any()):
                part = o.get("part") or r.get("part") or r.name.split(".")[0]
                out.append(dict(name=f"{part}／{o.name.split('.')[0]}", part=part, root=r.name, ob=o.name, V=V, T=t.reshape(-1, 3), E=ed.reshape(-1, 2), only=o.get("only") or r.get("only") or ""))
        e.to_mesh_clear()
    return out


def label(n, E):
    """連在一起的點給同一個號碼"""
    k = np.arange(n)
    while len(E):
        old, a, b = k.copy(), k[E[:, 0]], k[E[:, 1]]
        m = np.minimum(a, b)
        np.minimum.at(k, a, m)
        np.minimum.at(k, b, m)
        while not (k[k] == k).all():
            k = k[k]
        if (k == old).all():
            break
    return k


def cross(A, B):
    """兩排三角形一對一比，回傳切過去的點，還有是第幾對"""
    P, I = [], []
    for S, T in ((A, B), (B, A)):
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        for i in range(3):
            p, q = S[:, i], S[:, (i + 1) % 3]
            a, b = ((p - T[:, 0]) * n).sum(1), ((q - T[:, 0]) * n).sum(1)
            ok = a * b < 0
            x = p + (q - p) * (a / np.where(ok, a - b, 1))[:, None]
            for j in range(3):
                ok &= (np.cross(T[:, (j + 1) % 3] - T[:, j], x - T[:, j]) * n).sum(1) >= 0
            P.append(x[ok])
            I.append(np.nonzero(ok)[0])
    return np.concatenate(P), np.concatenate(I)


def scan(O):
    """哪兩塊互相切過去：誰、誰、多深、切過去的那些點"""
    from mathutils.bvhtree import BVHTree
    lo, hi, tree, lab, out = np.array([x["V"].min(0) for x in O]), np.array([x["V"].max(0) for x in O]), {}, {}, []
    g = np.random.default_rng(5)

    def need(i):
        if i not in tree:
            tree[i], lab[i] = BVHTree.FromPolygons(O[i]["V"].tolist(), O[i]["T"].tolist(), all_triangles=True), label(len(O[i]["V"]), O[i]["E"])
        return tree[i]

    def beyond(x, k, p, n):
        """x 的第 k 塊，在 p 那個面的兩邊各伸出多遠，回比較短的那一邊"""
        d = (x["V"][k] - p) @ n
        return min(d.max(), -d.min())
    for i, x in enumerate(O):
        for j in np.nonzero(((lo[i + 1:] < hi[i]) & (hi[i + 1:] > lo[i])).all(1))[0] + i + 1:
            y = O[j]
            if x["root"] == y["root"] or x["part"] in ("房子", "外面") and y["part"] in ("房子", "外面") or x["only"] and y["only"] and not set(x["only"].split(",")) & set(y["only"].split(",")):
                continue
            hit = np.array(need(i).overlap(need(int(j))))
            if not len(hit):
                continue
            if len(hit) > 30000:
                hit = hit[g.choice(len(hit), 30000, replace=False)]
            A, B = x["V"][x["T"][hit[:, 0]]], y["V"][y["T"][hit[:, 1]]]
            P, I = cross(A, B)
            if not len(P):
                continue
            na, nb = (np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]) for t in (A, B))
            na, nb = (n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None] for n in (na, nb))
            ka, kb = lab[i][x["T"][hit[I, 0], 0]], lab[j][y["T"][hit[I, 1], 0]]
            for a, b in set(zip(ka.tolist(), kb.tolist())):
                s = np.nonzero((ka == a) & (kb == b))[0]
                va, vb = lab[i] == a, lab[j] == b
                far = max(min(beyond(x, va, P[q], nb[I[q]]), beyond(y, vb, P[q], na[I[q]])) for q in g.choice(s, min(TRY, len(s)), replace=False))
                if far > DEEP:
                    out.append(dict(a=i, b=int(j), deep=float(far), dots=P[g.choice(s, min(LOOK, len(s)), replace=False)]))
    return out


def seen(S, O, rows, state):
    """每一對哪些機位看得到，在 960×1728 照片的哪裡。玻璃後面的也算看得到"""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view as inside
    from mathutils import Vector

    import shoot
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 960, 1728, 100
    for q in S["cams"]:
        state(q["id"], "L2")
        for o in bpy.data.objects:
            o.hide_viewport = o.hide_render or "玻璃" in o.name
        cam = shoot.camera(q)
        bpy.context.view_layer.update()
        dg, C = bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation.copy()
        for x in rows:
            if any(bpy.data.objects[O[x[k]]["ob"]].hide_render for k in "ab"):
                continue
            got = []
            for p in x["dots"]:
                v, d = inside(sc, cam, Vector(p)), Vector(p) - C
                if 0 < v.x < 1 and 0 < v.y < 1 and v.z > 0:
                    ok, h, *_ = sc.ray_cast(dg, C, d.normalized(), distance=d.length + 0.01)
                    if not ok or (h - C).length > d.length - 0.003:
                        got.append((v.x * 960, (1 - v.y) * 1728))
            if len(got) > 1 and np.ptp(got, 0).max() >= WIDE:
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
    a.add_argument("--out", help="結果另外存一份，每一對在每個機位的哪裡都有，拿去剪圖用")
    a.add_argument("which", nargs="*")
    A, B, hall, book = a.parse_args(), sets.book(), table.spec(), {}
    for S in [hall] + B["sets"]:
        if A.which and S["id"] not in A.which:
            continue
        if S is hall:
            build.build(S, A.stuff, A.cache or os.path.join(tempfile.gettempdir(), "shotdesk-cloth"))
        else:
            sets.build(S, B, A.stuff)
        O = bodies(loose.around(S))
        rows = scan(O)
        seen(S, O, rows, (lambda c, l: shoot.state(c, l, True)) if S is hall else (lambda c, l, S=S: sets.state(S, c, l)))
        kinds = collections.defaultdict(list)
        for x in rows:
            if x.get("cams"):
                kinds[tuple(sorted((O[x["a"]]["name"], O[x["b"]]["name"])))].append(x)
        size = lambda x: max(max(v[2] - v[0], v[3] - v[1]) for v in x["cams"].values())  # noqa: E731
        got = sorted(({"who": k, "n": len(l), "deep": round(max(x["deep"] for x in l) * 1000, 1), "all": [{"deep": round(x["deep"] * 1000, 1), "at": [round(float(v), 3) for v in x["dots"].mean(0)], "cams": x["cams"]} for x in sorted(l, key=size, reverse=True)]} for k, l in kinds.items()), key=lambda r: -max(max(v[2] - v[0], v[3] - v[1]) for v in r["all"][0]["cams"].values()))
        print(f"{S['id']} {S['name']}：" + (f"有 {len(got)} 種看得到切過去的線，看看哪些是錯的" if got else "沒有東西從別的東西表面穿出來"), flush=True)
        for r in got:
            x = r["all"][0]
            print(f"   深 {r['deep']:5.1f} 公釐  {r['who'][0]}  ✕  {r['who'][1]}  {r['n']} 處  在 {x['at']}  " + " ".join(f"{c}({(v[0] + v[2]) // 2},{(v[1] + v[3]) // 2})" for c, v in x["cams"].items()), flush=True)
        book[S["id"]] = got
        if A.out:
            json.dump(book, open(A.out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
