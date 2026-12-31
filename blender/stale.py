"""照片跟現在的場景對不對得起來。每個機位很快拍一張小的，跟存著的原始資料比，列出不一樣的地方。
補拍（mend.py）只補清單上的那幾塊，漏掉的邊邊和影子、忘了補的東西，這一支會抓出來。寫出來的清單直接給 mend.py 補。
（要裝了 bpy 的 Python）
  python stale.py --set SET31 --stuff 材質資料夾 --raw 光 --out 清單.json [--cams D2,J] [--lights L1,L3] [--small 小圖放哪]

一個機位十幾秒。平常只看白天那一張就夠：東西擺在哪，三種時段都一樣。亮暗差不到三成、或比六公釐見方還小的（照片上不到 12 個點寬）不會報。
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np

W, H, N = 960, 1728, 3                                           # 大圖的大小、縮小幾倍
LEAST, CELLS = 0.42, 7                                           # 差幾格光圈才算（0.42 大約三成）、連在一起幾格才算


def small(a):
    """大圖縮小：每 N×N 點平均成一點"""
    a = np.nan_to_num(a.astype(np.float32)[..., :3], posinf=1e3)
    return a.reshape(H // N, N, W // N, N, 3).mean((1, 3))


def blur(a, r):
    """每一點換成周圍 (2r+1) 見方的平均，邊緣照樣算"""
    for k in (0, 1):
        n = a.shape[k]
        c = np.concatenate([np.zeros_like(a.take([0], k)), np.cumsum(a, k, dtype=np.float64)], k)
        lo, hi = np.maximum(np.arange(n) - r, 0), np.minimum(np.arange(n) + r + 1, n)
        a = (c.take(hi, k) - c.take(lo, k)) / (hi - lo).reshape([-1 if i == k else 1 for i in range(a.ndim)])
    return a


def differ(now, old):
    """每一格差幾格光圈。整片慢慢變亮變暗的不算，那是補拍前後的光不一樣，mend.py 自己會講"""
    e = 0.04 * float(np.median(old @ (0.2126, 0.7152, 0.0722))) + 1e-5
    d = np.log2((now + e) / (old + e))
    return np.abs(blur(d - np.clip(blur(d, 45), -0.3, 0.3), 1)).max(-1)


def spots(d):
    """連在一起的一塊一塊：左、右、上、下（大圖的點）、最多差多少、幾格"""
    todo, out = d > LEAST, []
    seen = np.zeros_like(todo)
    for y, x in zip(*np.nonzero(todo)):
        if seen[y, x]:
            continue
        st, got = [(y, x)], []
        seen[y, x] = True
        while st:
            p = st.pop()
            got.append(p)
            for i in range(max(0, p[0] - 2), min(d.shape[0], p[0] + 3)):
                for j in range(max(0, p[1] - 2), min(d.shape[1], p[1] + 3)):
                    if todo[i, j] and not seen[i, j]:
                        seen[i, j] = True
                        st.append((i, j))
        if len(got) >= CELLS:
            g = np.array(got)
            out.append((int(g[:, 1].min()) * N, int(g[:, 1].max() + 1) * N, int(g[:, 0].min()) * N, int(g[:, 0].max() + 1) * N, float(d[g[:, 0], g[:, 1]].max()), len(got)))
    return sorted(out, key=lambda s: -s[4] * s[5])


def what(q, x, y):
    """照片上這一點是哪一件東西（大圖的點）"""
    import bpy
    from mathutils import Vector
    o = np.array(q["pos"], float)
    f = np.array(q["look"], float) - o
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 0, 1))
    r /= np.linalg.norm(r)
    k = 36 / q["mm"] / H
    v = Vector(f + r * (x - W / 2) * k - np.cross(r, f) * (y - H / 2) * k).normalized()
    hit = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector(o), v, distance=80)
    if not hit[0]:
        return "外面", None
    return f"{hit[4].get('part') or '?'}／{hit[4].name.split('.')[0]}", [round(c, 2) for c in hit[1]]


def main():
    import bpy

    import sets
    import shoot
    a = argparse.ArgumentParser()
    for k in ("set", "stuff", "raw", "out"):
        a.add_argument("--" + k, required=True)
    a.add_argument("--cams", default="")
    a.add_argument("--lights", default="L1")
    a.add_argument("--samples", type=int, default=16)
    a.add_argument("--small", default="", help="很快拍的小圖存在哪，要自己看的時候用")
    A = a.parse_args(sys.argv[1:])
    B = sets.book()
    S = next(s for s in B["sets"] if s["id"] == A.set)
    sets.build(S, B, A.stuff, None)
    shoot.setup(W // N, H // N, A.samples)
    c = bpy.context.scene.cycles
    c.max_bounces, c.diffuse_bounces, c.transparent_max_bounces, c.sampling_pattern = 10, 6, 24, "TABULATED_SOBOL"
    c.pixel_filter_type = "BOX"                                  # 跟「大圖每九點平均」一樣，不然每條邊都會差一點
    shoot.ids()
    keep = A.small or os.path.dirname(os.path.abspath(A.out))
    os.makedirs(keep, exist_ok=True)
    fix, n = [], 0
    for q in S["cams"]:
        if A.cams and q["id"] not in A.cams.split(","):
            continue
        for l in A.lights.split(","):
            f = os.path.join(A.raw, f"{q['id']}_{l}.light.npy")
            if not os.path.exists(f):
                print(f"{q['id']} {l} 沒有照片", flush=True)
                continue
            t = time.time()
            sets.state(S, q["id"], l)
            shoot.camera(q).data.clip_end = 300
            out = os.path.join(keep, f"{A.set}_{q['id']}_{l}.now")
            now = shoot.shoot(out)
            if not A.small:
                os.remove(out + ".npy")
            got = spots(differ(now, small(np.load(f))))
            print(f"{q['id']} {l}：{len(got)} 個地方不一樣，{time.time() - t:.0f} 秒", flush=True)
            for x0, x1, y0, y1, d, k in got:
                w, at = what(q, (x0 + x1) / 2, (y0 + y1) / 2)
                print(f"   橫 {x0}-{x1}、直 {y0}-{y1}，差 {d:.1f} 格，{k} 格大，{w} {at or ''}", flush=True)
                fix.append({"name": f"對不起來：{w}", "rect": [x0, x1, y0, y1], "cams": [q["id"]]})
            n += 1
    json.dump({A.set: fix}, open(A.out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"看了 {n} 張，{len(fix)} 個地方", flush=True)


if __name__ == "__main__":
    main()
