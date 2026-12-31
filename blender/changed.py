"""改過程式或尺寸表以後，自動比出哪幾樣東西跟拍照那時候不一樣，寫成 mend.py 要的補拍清單。舊的位置、新的位置都會寫進去，不用自己抄座標。

    git worktree add --detach 舊程式資料夾 拍那批照片時的那一筆
    python changed.py --stuff 材質資料夾 --old 舊程式資料夾 --out 清單.json SET13 SET21      （要裝了 bpy 的 Python）

形狀、位置、材質、印在紙上的字、燈，改了都抓得到。一個場景要蓋兩次，一兩分鐘，不拍照。
只有材質不一樣的（例如紙上的字換了），離鏡頭遠根本看不出來，--near 2 就只補兩公尺以內的機位。
燈、天空、牆、地板改了，整間店的光都會跟著變，不能用補的：最後會列出來，那種要整張重拍。只查攝影棚以外的九個場景。
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HOUSE = ("房子", "外面")


def look(material, seen={}):
    """這個材質長什麼樣，變成一串字。節點的設定、怎麼接、用到的圖都算進去"""
    import numpy as np
    if material is None:
        return "-"
    if material.name in seen:
        return seen[material.name]
    h, T = hashlib.md5(), material.node_tree
    for n in T.nodes if T else []:
        h.update((n.bl_idname + n.label).encode())
        for a in n.bl_rna.properties:
            if a.type in ("ENUM", "INT", "FLOAT", "BOOLEAN") and a.identifier not in ("select", "width", "height", "width_hidden", "location", "location_absolute", "show_options", "show_preview", "show_texture", "warning_propagation", "dimensions", "color", "use_custom_color", "hide", "mute"):
                v = getattr(n, a.identifier)
                h.update((a.identifier + repr(tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v)).encode())
        for s in n.inputs:
            v = getattr(s, "default_value", None)
            h.update(repr(tuple(round(float(x), 6) for x in v) if hasattr(v, "__len__") and not isinstance(v, str) else round(v, 6) if isinstance(v, float) else v if isinstance(v, (str, int)) else "").encode())
        if getattr(n, "color_ramp", None):
            h.update(repr([(round(e.position, 5), tuple(round(x, 5) for x in e.color)) for e in n.color_ramp.elements]).encode())
        im = getattr(n, "image", None)
        if im is not None:
            k = ("圖", im.name)
            if k not in seen:
                if im.source == "GENERATED" or im.packed_file:       # 自己畫的圖看內容，抓下來的看檔名就好
                    a = np.empty(len(im.pixels), np.float32)
                    im.pixels.foreach_get(a)
                    seen[k] = hashlib.md5(a.tobytes()).hexdigest()
                else:
                    seen[k] = os.path.basename(im.filepath)
            h.update(seen[k].encode())
    ids = {n.name: i for i, n in enumerate(T.nodes)} if T else {}
    for l in T.links if T else []:
        h.update(f"{ids[l.from_node.name]}{l.from_socket.identifier}>{ids[l.to_node.name]}{l.to_socket.identifier}".encode())
    seen[material.name] = h.hexdigest()
    return seen[material.name]


def dump(W, stuff, out):
    """蓋好，把每一樣東西的位置、形狀、材質記下來"""
    import bpy
    import numpy as np

    import sets
    B = sets.book()
    sets.build(next(s for s in B["sets"] if s["id"] == W), B, stuff)
    dg, R = bpy.context.evaluated_depsgraph_get(), []
    for o in bpy.context.scene.objects:
        if o.get("proto") or o.type not in ("MESH", "CURVE", "LIGHT"):
            continue
        n, M = [o.get("part") or "?", o.name.split(".")[0]], np.array(o.matrix_world)
        if o.type == "LIGHT":
            R.append(n + [[M[:3, 3].tolist()] * 2, "", f"{o.data.type}{o.data.energy:.4f}{tuple(o.data.color)}{np.round(M, 4).tolist()}"])
            continue
        e = o.evaluated_get(dg)
        m = e.to_mesh()
        if m and len(m.vertices):
            v = np.empty(len(m.vertices) * 3)
            m.vertices.foreach_get("co", v)
            v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            shape = hashlib.md5(np.round(v, 4).astype(np.float32).tobytes() + f"{o.get('only')}{o.get('hide')}{o.hide_render}".encode()).hexdigest()
            R.append(n + [[np.round(v.min(0), 4).tolist(), np.round(v.max(0), 4).tolist()], shape, "|".join(look(s.material) for s in o.material_slots)])
        e.to_mesh_clear()
    w = bpy.context.scene.world
    R.append(["外面", "天空", [[0, 0, 0]] * 2, "", look(w) if w else ""])
    json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False)


def compare(old, new):
    """只在舊的有、只在新的有的。形狀一樣、只有材質不一樣的另外標"""
    def book(L):
        d = {}
        for x in L:
            d.setdefault((x[3], x[4], str(x[2])), []).append(x)
        return d
    a, b = book(old), book(new)
    gone = [x for k in a for x in a[k][len(b.get(k, [])):]]
    came = [x for k in b for x in b[k][len(a.get(k, [])):]]
    where = {(x[3], str(x[2])) for x in gone} & {(x[3], str(x[2])) for x in came}
    return [("舊", x, (x[3], str(x[2])) in where) for x in gone] + [("新", x, (x[3], str(x[2])) in where) for x in came]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--stuff", required=True)
    a.add_argument("--old", help="舊程式的資料夾")
    a.add_argument("--out", help="補拍清單寫到哪")
    a.add_argument("--near", type=float, default=2.0, help="只有材質不一樣的，幾公尺以內的機位才補")
    a.add_argument("--also", default="", help="房子身上改了、但影響不大的（例如 窗台,踢腳線），也用補的")
    a.add_argument("--dump", help=argparse.SUPPRESS)
    a.add_argument("which", nargs="+")
    A, me = a.parse_args(), os.path.abspath(__file__)
    if A.dump:
        sys.path.insert(0, os.path.join(A.old, "blender"))
        dump(A.which[0], A.stuff, A.dump)
        return
    if not A.old or not A.out:
        a.error("要給 --old 和 --out")
    book, whole = {}, []
    with tempfile.TemporaryDirectory() as tmp:
        for W in A.which:
            got = []
            for code in (A.old, os.path.dirname(os.path.dirname(me))):
                f = os.path.join(tmp, f"{W}{len(got)}.json")
                r = subprocess.run([sys.executable, "-I", me, "--stuff", A.stuff, "--old", code, "--dump", f, W], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
                if r.returncode or not os.path.exists(f):
                    sys.exit(r.stdout[-3000:])
                got.append(json.load(open(f, encoding="utf-8")))
            G, F = {}, []
            for tag, (part, name, (lo, hi), _s, _m), same in compare(*got):
                if part in HOUSE and name not in A.also.split(",") or name.startswith(("Light", "Sun", "Area", "Point", "Spot")):
                    whole.append(f"{W} {part}／{name}（{tag}）")
                    continue
                G.setdefault((part, name, same), {"舊": [], "新": []})[tag].append([round((x + y) / 2, 2) for x, y in zip(lo, hi)])
                if same and tag == "舊":
                    continue                                       # 只換材質，新舊在同一個地方，寫一次就好
                F.append({"name": f"{part}／{name}" + ("" if same else f"（{tag}）"), "box": [[round(v - 0.004, 3) for v in lo], [round(v + 0.004, 3) for v in hi]], **({"near": A.near} if same else {})})
            book[W] = F
            print(f"{W}：{len(F)} 塊不一樣", flush=True)
            for (part, name, same), d in sorted(G.items(), key=lambda x: (x[0][2], x[0])):
                f = lambda L: " ".join(str(x) for x in L[:3]) + (f" …共 {len(L)}" if len(L) > 3 else "") if L else "沒有"
                print(f"   {part}／{name}  " + (f"只換材質 {f(d['新'])}" if same else f"舊 {f(d['舊'])}  →  新 {f(d['新'])}"), flush=True)
    json.dump(book, open(A.out, "w", encoding="utf-8"), ensure_ascii=False)
    if whole:
        print("這些不能用補的，要整張重拍：", *sorted(set(whole)), sep="\n   ")


if __name__ == "__main__":
    main()
