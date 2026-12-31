"""照片還有哪裡沒跟上現在的場景。改之前、改之後的程式，每個機位各很快拍一張很小的，用同一組亂數：沒改到的地方會一模一樣，有差的就是真的變了。
東西、影子、倒影、被擋住一半的都抓得到。寫成 mend.py 看得懂的清單。（要裝了 bpy 的 Python）

    git worktree add --detach 舊程式資料夾 拍那批照片時的那一筆
    python stale.py --stuff 材質資料夾 --old 舊程式資料夾 --out 清單.json [--log 補拍紀錄.log --log …] SET31 [SET13 …]

--log：mend.py 印出來的紀錄。已經補過的那幾塊不再列，剩下的就是漏掉的。不給的話列出全部，可以直接拿去補。
--whole D,J：整張重拍過的機位，不用看。位置動過的機位自己會跳過，那種本來就要整張重拍。
只看白天（--lights L1,L3 可以多看幾種）。一個場景要蓋兩次、每個機位拍兩張小的，五到十分鐘。
changed.py 比的是「哪幾樣東西改了」，一兩分鐘，先用它；這一支比的是「畫面上哪裡變了」，補完拿來確認有沒有漏。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
import numpy as np

W, H, N = 960, 1728, 4                                           # 大圖的大小、縮小幾倍
LEAST, WORTH = 0.25, 6                                           # 差幾格光圈才算（0.25 大約兩成）；差幾格光圈乘上有幾格大，不到這個數的看不出來，不列


def blur(a):
    """每一點換成旁邊九格的平均，零星的雜點就不算數"""
    b = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge")
    return sum(b[i:i + a.shape[0], j:j + a.shape[1]] for i in range(3) for j in range(3)) / 9


def differ(new, old):
    """每一格差幾格光圈"""
    e = 0.04 * float(np.median(old @ (0.2126, 0.7152, 0.0722))) + 1e-5
    return np.abs(blur(np.log2((new + e) / (old + e)))).max(-1)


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
        g = np.array(got)
        k = float(d[g[:, 0], g[:, 1]].max())
        if k * len(got) >= WORTH:
            out.append((int(g[:, 1].min()) * N, int(g[:, 1].max() + 1) * N, int(g[:, 0].min()) * N, int(g[:, 0].max() + 1) * N, k, len(got)))
    return sorted(out, key=lambda s: -s[4] * s[5])


def done(logs, cam, blend=20):
    """補過的地方（小圖的格子）。邊緣慢慢融進去的那一圈不算補好"""
    m = np.zeros((H // N, W // N), bool)
    for t in logs:
        for x0, x1, y0, y1 in re.findall(rf"^{re.escape(cam)} .*：橫 (\d+)-(\d+)、直 (\d+)-(\d+)，", t, re.M):
            x0, x1, y0, y1 = int(x0), int(x1), int(y0), int(y1)
            x0, x1, y0, y1 = x0 + blend * (x0 > 0), x1 - blend * (x1 < W), y0 + blend * (y0 > 0), y1 - blend * (y1 < H)
            m[y0 // N:-(-y1 // N), x0 // N:-(-x1 // N)] = True
    return m


def snap(code, sid, stuff, out, cams, lights, samples):
    """用這一版的程式蓋好，把這幾個機位很快拍成小圖"""
    sys.path.insert(0, os.path.join(code, "blender"))
    import bpy

    import sets
    import shoot
    B = sets.book()
    S = next(s for s in B["sets"] if s["id"] == sid)
    sets.build(S, B, stuff)
    shoot.setup(W // N, H // N, samples)
    c = bpy.context.scene.cycles
    c.max_bounces, c.diffuse_bounces, c.transparent_max_bounces, c.sampling_pattern = 10, 6, 24, "TABULATED_SOBOL"
    c.use_adaptive_sampling, c.seed = False, 0
    for q in S["cams"]:
        for l in lights:
            if q["id"] in cams:
                sets.state(S, q["id"], l)
                shoot.camera(q).data.clip_end = 300
                np.save(os.path.join(out, f"{q['id']}_{l}.npy"), shoot.shoot(os.path.join(out, "one")))
    os.remove(os.path.join(out, "one.npy"))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--stuff", required=True)
    a.add_argument("--old", required=True, help="舊程式的資料夾")
    a.add_argument("--out", help="清單寫到哪")
    a.add_argument("--log", action="append", default=[], help="mend.py 印出來的紀錄，可以給好幾份")
    a.add_argument("--whole", default="", help="整張重拍過的機位")
    a.add_argument("--cams", default="")
    a.add_argument("--lights", default="L1")
    a.add_argument("--samples", type=int, default=8)
    a.add_argument("--small", default="", help="小圖存在哪，要自己看的時候用")
    a.add_argument("--snap", help=argparse.SUPPRESS)
    a.add_argument("which", nargs="+")
    A = a.parse_args()
    if A.snap:
        snap(A.old, A.which[0], A.stuff, A.snap, A.cams.split(","), A.lights.split(","), A.samples)
        return
    if not A.out:
        a.error("要給 --out")
    new = os.path.dirname(HERE)

    def book(code):
        with open(os.path.join(code, "specs", "sets.js"), encoding="utf-8") as f:
            s = f.read()
        return {s["id"]: s for s in json.loads(re.sub(r";\s*$", "", s[s.index("=", s.index("window.")) + 1:].strip()))["sets"]}
    was, now, logs, fix = book(A.old), book(new), [open(f, encoding="utf-8", errors="replace").read() for f in A.log], {}
    for sid in A.which:
        pose = lambda S: {q["id"]: (q["pos"], q["look"], q["mm"]) for q in S["cams"]}
        o, n = pose(was[sid]), pose(now[sid])
        cams = [k for k in n if o.get(k) == n[k] and k not in A.whole.split(",") and (not A.cams or k in A.cams.split(","))]
        fix[sid], t = [], time.time()
        print(f"{sid}：看 {len(cams)} 個機位" + (f"；跳過 {'、'.join(k for k in n if k not in cams)}" if len(cams) < len(n) else ""), flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(A.small, sid) if A.small else tmp
            for tag, code in (("舊", A.old), ("新", new)):
                d = os.path.join(home, tag)
                os.makedirs(d, exist_ok=True)
                r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--stuff", A.stuff, "--old", code, "--snap", d, "--cams", ",".join(cams), "--lights", A.lights, "--samples", str(A.samples), sid], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
                if r.returncode:
                    sys.exit(r.stdout[-3000:])
            for q in now[sid]["cams"]:
                if q["id"] not in cams:
                    continue
                m = done(logs, q["id"])
                for l in A.lights.split(","):
                    d = differ(*(np.load(os.path.join(home, x, f"{q['id']}_{l}.npy")) for x in ("新", "舊")))
                    left = spots(np.where(m, 0, d))
                    print(f"  {q['id']} {l}：變了 {(d > LEAST).mean() * 100:.1f}%，漏掉 {len(left)} 個地方", flush=True)
                    for x0, x1, y0, y1, k, c in left:
                        print(f"     橫 {x0}-{x1}、直 {y0}-{y1}，差 {k:.1f} 格，{c} 格大", flush=True)
                        fix[sid].append({"name": "漏掉的", "rect": [x0, x1, y0, y1], "cams": [q["id"]]})
        print(f"{sid} 看完，{len(fix[sid])} 個地方，{time.time() - t:.0f} 秒", flush=True)
    json.dump(fix, open(A.out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
