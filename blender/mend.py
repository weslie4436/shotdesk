"""只補拍畫面裡改過的那一塊，貼回原始資料。整張重拍一張要兩分鐘，補一塊 3～9 秒，看不出接縫。
（要裝了 bpy 的 Python）
  python mend.py --set SET41 --stuff 材質資料夾 --raw 光 --keep 備份 --fix 清單.json          加 --look 只列出哪幾張要補、多大一塊

清單.json 寫改過的東西在哪裡，公尺，跟尺寸表同一套座標：
  {"SET41": [{"name": "浮著的紙捲", "box": [[1.53, 1.28, 1.63], [1.61, 1.36, 1.69]]}, {"name": "手機線", "pts": [[0.03, 8.2, 0.72], [0.1, 8.38, 0.6]]}]}
舊的位置和新的位置都要寫，不然舊的那一個會留在照片上。只有某個時段不一樣的，加 "lights": ["L3"]；只補某幾個機位，加 "cams": ["D2"]；離遠了看不出來的，加 "near": 2（兩公尺以內的機位才補）。
改很多樣的時候不用自己抄座標，changed.py 會比出來，寫成這份清單。補完用 stale.py 整張對一次，漏掉的邊邊它會寫成 "rect"（照片上的左、右、上、下）。
--keep 每一輪用一個全新的資料夾：補之前的原始檔會先放一份在那裡，
補壞了就把那一份蓋回去。補到一半停掉（記憶體不夠被砍、停電），用同一個資料夾加 --resume 接著補。補完再跑一次 sets.py（不帶 --stuff）重洗。整間店的光會跟著變的（燈、牆的顏色、大櫃子）不能用補的，要重拍。
最後會說哪幾張「對不起來」：補的那一塊，沒動到的邊緣也比舊照片亮或暗（差 7% 就看得出一塊方方的），表示舊照片是燈光改掉以前拍的，那一張要整張重拍。
"""
import argparse
import json
import math
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

W, H, EDGE, BLEND = 960, 1728, 40, 20                           # 往外多拍幾點（影子也要換掉）、邊緣幾點慢慢融進去


def points(f):
    """一件東西要看哪幾個點"""
    if "pts" in f:
        return [tuple(p) for p in f["pts"]]
    a, b = f["box"]
    n = [max(2, min(9, int((b[i] - a[i]) / 0.05) + 2)) for i in range(3)]
    return [tuple(a[i] + (b[i] - a[i]) * j / (n[i] - 1) for i, j in enumerate((x, y, z))) for x in range(n[0]) for y in range(n[1]) for z in range(n[2])]


def project(c, p, out=False):
    """這一點在照片上的哪裡（長邊 36 公釐）。在鏡頭後面、在畫面外面都回 None。out：在畫面外面也照樣回"""
    o, d = np.array(c["pos"], float), np.array(p, float) - np.array(c["pos"], float)
    f = np.array(c["look"], float) - o
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 0, 1))
    r /= np.linalg.norm(r)
    z = d @ f
    if z < 0.05:
        return None
    k = c["mm"] / 36 * H / z
    x, y = W / 2 + k * (d @ r), H / 2 - k * (d @ np.cross(r, f))
    return (x, y) if out or -2 < x < W + 2 and -2 < y < H + 2 else None


def reach(q, f):
    """這件東西整個在照片上從哪裡到哪裡（沒被擋的話），還有取的點隔多遠。被擋到一半、伸出畫面的，看得到的邊緣落在兩個點中間"""
    a = [project(q, p, True) for p in points(f)]
    if any(x is None for x in a):                                # 有一半在鏡頭後面，算不準
        return (-9e9, 9e9, -9e9, 9e9), (400.0, 400.0)
    a = np.array(a)
    if "box" in f:
        n = [max(2, min(9, int((f["box"][1][i] - f["box"][0][i]) / 0.05) + 2)) for i in range(3)]
        g = a.reshape(*n, 2)
        d = np.max([np.abs(np.diff(g, axis=i)).reshape(-1, 2).max(0) for i in range(3)], 0)
    else:
        d = (a.max(0) - a.min(0)) / max(2.0, math.sqrt(len(a)) - 1)
    return (a[:, 0].min(), a[:, 0].max(), a[:, 1].min(), a[:, 1].max()), (min(400.0, d[0]), min(400.0, d[1]))


def ray(o, p):
    """從 o 直直看得到 p 嗎。玻璃看得穿。看不到的話回：撞到哪裡、撞到誰"""
    import bpy
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    o, p = Vector(o), Vector(p)
    d = (p - o).normalized()
    for _ in range(8):
        ok, hit, _n, _i, ob, _m = bpy.context.scene.ray_cast(dg, o, d, distance=60)
        if not ok or (p - hit).dot(d) < 0.035:
            return True, None, None
        mats = " ".join(s.material.name for s in ob.material_slots if s.material)
        if "玻璃" not in mats + ob.name and "透明" not in mats:
            return False, hit, ob
        o = hit + d * 0.002
    return False, None, None


def mirrors():
    """場景裡每一面鏡子：哪一件、鏡面上一點、朝哪"""
    import bpy
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render or not any(s.material and s.material.name.startswith("鏡面") for s in o.material_slots):
            continue
        f = max(o.data.polygons, key=lambda q: q.area)
        out.append((o, np.array(o.matrix_world @ f.center), np.array((o.matrix_world.to_3x3() @ f.normal).normalized())))
    return out


def where(q, fixes):
    """這個機位有哪幾塊要補：直接看到的，加上鏡子裡看到的"""
    out, glass = [], mirrors()
    for f in fixes:
        got = []
        if f.get("cams") and q["id"] not in f["cams"]:
            continue
        if "rect" in f:                                          # stale.py 找到的：直接講照片上哪一塊
            x0, x1, y0, y1 = f["rect"]
            out.append((f["name"], max(0, x0 - EDGE), min(W, x1 + EDGE), max(0, y0 - EDGE), min(H, y1 + EDGE), f.get("lights", ["L1", "L2", "L3"])))
            continue
        if f.get("near") and min(np.linalg.norm(np.subtract(p, q["pos"])) for p in points(f)) > f["near"]:
            continue
        for p in points(f):
            a = project(q, p)
            if a and ray(q["pos"], p)[0]:
                got.append(a)
            for ob, c, n in glass:
                m = np.array(p) - 2 * ((np.array(p) - c) @ n) * n
                a = project(q, m)
                if not a:
                    continue
                hit, who = ray(q["pos"], m)[1:]
                if who is not None and who.name == ob.name and ray(np.array(hit) + (np.array(p) - np.array(hit)) * 0.002, p)[0]:
                    got.append(a)
        if len(got) < 2:
            continue
        x0, x1, y0, y1 = min(a[0] for a in got), max(a[0] for a in got), min(a[1] for a in got), max(a[1] for a in got)
        if max(x1 - x0, y1 - y0) >= 5:                             # 比五個點還小的，放大也看不到
            (l, r, u, d), (sx, sy) = reach(q, f)
            x0, x1, y0, y1 = max(min(x0, l), x0 - sx), min(max(x1, r), x1 + sx), max(min(y0, u), y0 - sy), min(max(y1, d), y1 + sy)
            out.append((f["name"], max(0, int(x0) - EDGE), min(W, int(x1) + EDGE), max(0, int(y0) - EDGE), min(H, int(y1) + EDGE), f.get("lights", ["L1", "L2", "L3"])))
    return out


def merge(L):
    """重疊的幾塊併成一塊，不要同一個地方拍好幾次。L 一筆是（名字、左、右、上、下）"""
    L, size = [tuple(x) for x in L], lambda x: (x[2] - x[1]) * (x[4] - x[3])
    while True:
        for i, a in enumerate(L):
            for j, b in enumerate(L[i + 1:], i + 1):
                u = (a[0], min(a[1], b[1]), max(a[2], b[2]), min(a[3], b[3]), max(a[4], b[4]))
                if size(u) <= (size(a) + size(b)) * 1.05:
                    L[i] = u
                    del L[j]
                    break
            else:
                continue
            break
        else:
            return L


def paste(full, a, x, y):
    """貼回去，邊緣慢慢融進去。碰到照片邊的那一側不用融"""
    h, w = a.shape[:2]
    my, mx, r = np.ones(h, np.float32), np.ones(w, np.float32), (np.arange(BLEND) + 0.5) / BLEND
    if y > 0:
        my[:BLEND] = r
    if y + h < full.shape[0]:
        my[-BLEND:] = r[::-1]
    if x > 0:
        mx[:BLEND] = r
    if x + w < full.shape[1]:
        mx[-BLEND:] = r[::-1]
    k = np.minimum(my[:, None], mx[None, :])[..., None]
    full[y:y + h, x:x + w] = full[y:y + h, x:x + w] * (1 - k) + a * k


def level(new, old, x, y):
    """補的那一塊最外圈（沒動到的地方）是舊照片的幾倍亮。1 是一樣，None 是太小塊量不準。
    五十點一段分開比，取中間值，旁邊剛好有別的東西換過也不會算錯"""
    w = np.array([0.2126, 0.7152, 0.0722], np.float32)
    a, b = (np.nan_to_num(v[..., :3]).astype(np.float32) @ w for v in (new, old))
    (h, n), e, got = a.shape, EDGE // 2, []
    for ok, ys, xs, long in ((y > 0, (0, e), (0, n), 1), (y + h < H, (h - e, h), (0, n), 1), (x > 0, (0, h), (0, e), 0), (x + n < W, (0, h), (n - e, n), 0)):
        for k in range(max(1, (n if long else h) // 50) if ok else 0):
            s = (slice(*ys), slice(k * 50, k * 50 + 50)) if long else (slice(k * 50, k * 50 + 50), slice(*xs))
            got.append((float(a[s].mean()) + 1e-6) / (float(b[s].mean()) + 1e-6))
    return float(np.median(got)) if len(got) > 2 else None


def odds(far):
    """這一張的燈光跟現在一不一樣。far 是每一塊的 level。整張偏掉、或有三塊以上往同一邊偏，牆上會看到方方的一塊"""
    v = [np.log2(x) for x in far if x]
    if v and abs(np.median(v)) > 0.1 or max(sum(x > 0.1 for x in v), sum(x < -0.1 for x in v)) > 2:
        return "補的地方是舊照片的 " + "、".join(f"{2 ** x:.2f}" for x in sorted(v, key=lambda x: -abs(x))[:4]) + " 倍亮"
    return ""


def main():
    import bpy

    import sets
    import shoot
    a = argparse.ArgumentParser()
    for k in ("set", "stuff", "raw", "keep", "fix"):
        a.add_argument("--" + k, required=True)
    a.add_argument("--samples", type=int, default=8, help="要跟原來拍的一樣，不然顆粒粗細會不同")
    a.add_argument("--look", action="store_true", help="只列出要補哪幾張，不拍")
    a.add_argument("--resume", action="store_true", help="上次補到一半停掉了：用同一個備份資料夾接著補，補好的那幾張跳過")
    A = a.parse_args(sys.argv[1:])
    B = sets.book()
    S = next(s for s in B["sets"] if s["id"] == A.set)
    fixes = json.load(open(A.fix, encoding="utf-8"))[A.set]
    if not A.resume and os.path.isdir(A.keep) and any(f.endswith(".light.npy") for f in os.listdir(A.keep)):
        sys.exit("備份資料夾裡已經有東西了。每一輪要用全新的，不然上一輪補的會不見。是上次補到一半的話，加 --resume")
    print(A.set, "蓋好", sets.build(S, B, A.stuff, None) or "", flush=True)
    shoot.setup(W, H, A.samples)
    c = bpy.context.scene.cycles
    c.max_bounces, c.diffuse_bounces, c.transparent_max_bounces, c.sampling_pattern = 10, 6, 24, "TABULATED_SOBOL"
    shoot.ids()
    r, odd = bpy.context.scene.render, []
    for q in S["cams"]:
        sets.state(S, q["id"], "L1")
        bpy.context.view_layer.update()
        todo = where(q, fixes)
        for n, x0, x1, y0, y1, _ in todo:
            print(f"{q['id']} {n}：橫 {x0}-{x1}、直 {y0}-{y1}，佔畫面 {(x1 - x0) * (y1 - y0) / W / H * 100:.0f}%", flush=True)
        for l in ("L1", "L2", "L3"):
            f, now = os.path.join(A.raw, f"{q['id']}_{l}.light.npy"), merge(t[:5] for t in todo if l in t[5])
            if A.look or not now or not os.path.exists(f):
                continue
            os.makedirs(A.keep, exist_ok=True)
            b = os.path.join(A.keep, os.path.basename(f))
            if A.resume and os.path.exists(b) and not np.array_equal(np.load(b), np.load(f), equal_nan=True):
                print(f"  {q['id']} {l} 上次補好了，跳過", flush=True)
                continue
            shutil.copy2(f, b)
            full, t, far = np.load(f).astype(np.float32), time.time(), []
            for n, x0, x1, y0, y1 in now:
                r.use_border = r.use_crop_to_border = True
                r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0 + 0.02) / W, (x1 + 0.02) / W, (H - y1 + 0.02) / H, (H - y0 + 0.02) / H
                sets.state(S, q["id"], l)
                shoot.camera(q).data.clip_end = 300
                p = shoot.shoot(os.path.join(A.keep, "piece.light")).astype(np.float32)
                assert p.shape[:2] == (y1 - y0, x1 - x0), "補拍的大小跟要的不一樣"
                far.append(level(p, full[y0:y1, x0:x1], x0, y0))
                paste(full, p, x0, y0)
            if odds(far):
                odd.append(f"{q['id']}_{l}（{odds(far)}）")
            np.save(f + ".part.npy", full.astype(np.float16))
            os.replace(f + ".part.npy", f)
            print(f"  {q['id']} {l} 補好，{len(now)} 塊，{time.time() - t:.0f} 秒", flush=True)
    if os.path.exists(os.path.join(A.keep, "piece.light.npy")):
        os.remove(os.path.join(A.keep, "piece.light.npy"))
    if odd:
        print("這幾張跟舊照片的亮度對不起來。放大看補過的邊緣，看得出方方的一塊就整張重拍：" + "、".join(odd), flush=True)
    print("補完了" if not A.look else "只是看看，沒有動到照片", flush=True)


if __name__ == "__main__":
    main()
