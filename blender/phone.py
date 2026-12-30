"""把 shoot.py 收到的光「洗」成手機拍的照片，順便出深度圖、前景遮罩、機位資料。只用 numpy。

  python phone.py --raw 收到的光 --out 成品資料夾

曝光、白平衡、光暈、噪點、銳化都在這裡。覺得太亮、太乾淨，改這支就好，不用重新算圖。
"""
import argparse
import json
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np

import table

LUM = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

# 手機在不同光線下的樣子。
# ev：坐在那裡的人，臉要剛剛好的曝光（照燈的亮度和距離算的）。同一種燈光，每個機位都差不多，剪在一起才不會忽亮忽暗
# auto：手機自己再調幾成；awb：白平衡修掉幾成色偏（手機不會修滿）；noise：噪點；lift：暗部拉起來多少
LOOK = {
    ("hall", "L1"): dict(ev=3.7, auto=0.25, awb=0.86, noise=0.013, lift=0.22),
    ("hall", "L2"): dict(ev=7.0, auto=0.35, awb=0.72, noise=0.018, lift=0.28),
    ("hall", "L3"): dict(ev=22.0, auto=0.40, awb=0.74, noise=0.023, lift=0.20),
    ("side", "L2"): dict(ev=3.2, auto=0.40, awb=0.74, noise=0.014, lift=0.30),
    ("side", "L3"): dict(ev=4.2, auto=0.40, awb=0.72, noise=0.020, lift=0.30),
}


def kelvin(k):
    """色溫變成線性顏色，綠色當 1"""
    t = k / 100
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * np.log(t) - 161.12 if t <= 66 else 288.12 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else 138.52 * np.log(t - 10) - 305.04
    v = np.clip([r, g, b], 1, 255) / 255
    v = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    return v / v[1]


# ---------- 存圖 ----------
def png(path, a):
    """自己寫 PNG：Blender 附的 Python 沒有修圖套件。a 是 uint8 (高,寬,3) 或 (高,寬)，或 uint16 (高,寬)"""
    h, w = a.shape[:2]
    deep = a.dtype == np.uint16
    raw = (a.astype(">u2") if deep else a).reshape(h, -1).view(np.uint8) if deep else a.reshape(h, -1)
    up = raw.copy()
    up[1:] = raw[1:] - raw[:-1]                                   # 每一行只存跟上一行的差，檔案小很多
    body = np.concatenate([np.full((h, 1), 2, np.uint8), up], 1).tobytes()
    def chunk(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    kind = 2 if a.ndim == 3 else 0
    with open(path + ".part", "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16 if deep else 8, kind, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(body, 7)) + chunk(b"IEND", b""))
    os.replace(path + ".part", path)


# ---------- 小工具 ----------
def blur(a, s):
    """高斯模糊。邊緣用鏡射，不會變暗"""
    if s <= 0:
        return a
    p = int(min(max(4, s * 3), min(a.shape[:2]) - 1))
    b = np.pad(a, [(p, p), (p, p)] + [(0, 0)] * (a.ndim - 2), mode="reflect")
    fy, fx = np.fft.fftfreq(b.shape[0])[:, None], np.fft.rfftfreq(b.shape[1])[None]
    g = np.exp(-2 * (np.pi * s) ** 2 * (fy ** 2 + fx ** 2))
    g = g[..., None] if a.ndim == 3 else g
    o = np.fft.irfft2(np.fft.rfft2(b, axes=(0, 1)) * g, s=b.shape[:2], axes=(0, 1))
    return o[p:-p, p:-p].astype(np.float32)


def calm(l, r, eps):
    """把大片的明暗跟細節分開（邊緣不會糊掉）"""
    m = blur(l, r)
    v = blur(l * l, r) - m * m
    a = v / (v + eps)
    b = m - a * m
    return blur(a, r) * l + blur(b, r)


def half(a):
    """縮成一半"""
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    a = a[:h, :w]
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def gamma(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4, dtype=np.float32) - 0.055).astype(np.float32)


# ---------- 洗照片 ----------
def tint(S, room, light):
    """現場的光整體偏什麼顏色：亮著的燈照份量平均"""
    k = {q["name"]: kelvin(q["kelvin"]) for q in S["lights"]}
    tube = k.get("日光燈", kelvin(4000)) * np.array([0.93, 1.07, 0.9]) / 1.07
    if room == "side":
        a, b = k["更衣室的燈"], k["鏡子旁的燈泡"]
        return a * 0.55 + b * 0.45 if light != "L3" else a
    if light == "L1":
        return k["主燈"]
    return k["主燈"] * 0.45 + tube * 0.55 if light == "L2" else tube


def develop(a, S, cam, light, seed=1):
    """線性的光 → 手機照片（0~1）"""
    room = cam.get("room", "hall")
    P = LOOK.get((room, light)) or LOOK[(room, "L2")]
    h, w = a.shape[:2]
    u = w / 960                                                 # 其他尺寸時半徑跟著縮
    x = np.nan_to_num(np.asarray(a, dtype=np.float32), nan=0, posinf=60, neginf=0)
    x = np.clip(x, 0, 60) / (tint(S, room, light) ** P["awb"]).astype(np.float32)
    # 曝光：以臉為準，手機再照畫面微調。燈和電視不算，不然畫面有一台電視，整張就黑掉
    L = x @ LUM
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    top = float(np.percentile(L, 88))
    see = np.exp(-(((xx / w - 0.5) / 0.42) ** 2 + ((yy / h - 0.5) / 0.42) ** 2) / 2) * (L < top)
    mid = float(np.exp((np.log(L + 2e-3) * see).sum() / see.sum()))
    x = x * P["ev"] ** (1 - P["auto"]) * min(0.15 / mid, 0.75 / top) ** P["auto"]
    # 鏡頭不乾淨：很亮的東西旁邊有一圈光
    hot = np.clip(x - 1.1, 0, 14)
    x = x + blur(hot, 5 * u) * 0.030 + blur(hot, 24 * u) * 0.022 + blur(hot, 110 * u) * 0.012 + blur(x, 210 * u) * 0.012
    # 四個角暗一點
    x = x * (1 - 0.16 * (((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2 * (h / w) ** 2) / (0.25 + 0.25 * (h / w) ** 2)))[..., None]
    # 噪點：越暗越明顯，顏色的雜點比較大顆
    g = np.random.default_rng(seed)
    n = P["noise"]
    amp = np.sqrt(np.clip(x @ LUM, 0, 1.2) * 0.9 + 0.012)
    fine = blur(g.standard_normal((h, w)).astype(np.float32), 0.62 * u) * 1.9
    coarse = blur(g.standard_normal((h, w)).astype(np.float32), 1.7 * u) * 4.6
    col = blur(g.standard_normal((h, w, 3)).astype(np.float32), 2.8 * u) * 8.0
    col -= (col @ LUM)[..., None]
    x = x + (amp * n * (0.72 * fine + 0.42 * coarse))[..., None] + amp[..., None] * n * 0.55 * col
    x = np.clip(x, 0, None)
    # 手機會把暗的地方拉亮、亮的地方壓住
    L = x @ LUM
    l = np.log2(L + 4e-3)
    base = calm(l, 34 * u, 0.55)
    c = np.log2(0.18)
    want = np.where(base < c, c + (base - c) * (1 - P["lift"]), c + (base - c) * 0.80)
    x = x * np.exp2(want - base)[..., None] * np.exp2((l - base) * 0.10)[..., None]
    # 底片曲線：中間對比夠，最亮的地方直接爆掉
    y = x * (1 + x / 5.0) / (1 + x * 0.86)
    y = gamma(y * 1.14)
    y = y + 0.052 * np.sin((np.clip(y, 0, 1) - 0.42) * 2 * np.pi) * (y * (1 - np.clip(y, 0, 1)) * 4)
    m = (y @ LUM)[..., None]
    y = m + (y - m) * 1.06
    # 手機內建的銳化，邊緣會有一點點白邊
    q = y @ LUM
    y = y + ((q - blur(q, 1.15 * u)) * 0.55)[..., None]
    return np.clip(y, 0, 1)


# ---------- 深度和遮罩 ----------
def depth(z):
    """近白遠黑，16 位元。存的是距離的倒數，近的地方分得比較細"""
    ok = z > 0
    near, far = float(np.percentile(z[ok], 0.05)), float(z[ok].max())
    v = np.where(ok, (1 / np.maximum(z, 1e-3) - 1 / far) / (1 / near - 1 / far), 0)
    return (np.clip(v, 0, 1) * 65535 + 0.5).astype(np.uint16), near, far


FLAT = ("主播桌面", "化妝台", "稿紙", "稿子", "手機", "充電中的手機", "粉盒", "口紅")   # 手會放在上面、東西會被拿走：不能整塊蓋回去
SIT = ("辦公椅", "圓凳")                                                          # 人坐在上面，不能蓋住人
STAND = {"D": "door", "F": "vanity", "G": "rail"}


def front(z, idx, tab, S, cam):
    """擋在人前面的東西：白色一定在前面，灰色是手會放的檯面，黑色在人後面"""
    mark = next(m for m in S["marks"] if m["id"] == STAND.get(cam["id"], "seat"))
    _, _, reach = table.pixel(cam, (*mark["at"], 1.0), 480, 864)
    out, n = np.zeros(z.shape, np.uint8), np.rint(idx).astype(int)
    for k, v in tab.items():
        if not v["prop"] or v["name"].startswith(SIT):
            continue
        at = n == int(k)                                          # 一件一件看，不然水瓶會被切成兩半
        if at.any() and (v["name"] in FLAT and z[at].min() < reach or np.median(z[at]) < reach - 0.06):
            out[at] = 128 if v["name"] in FLAT else 255
    return out


def seen(S, cam, p, w, h, z):
    """留白的板子在這個機位看得到幾成。背面朝鏡頭、出了畫面、被別的東西擋住都不算"""
    a, b, c, d = (np.array(v) for v in table.corners(p))
    q = [table.pixel(cam, v, w, h) for v in (a, b, c, d)]
    if min(v[2] for v in q) < 0.05 or sum(m[0] * n[1] - n[0] * m[1] for m, n in zip(q, q[1:] + q[:1])) <= 0:
        return 0
    n = 0
    for i in range(7):
        for j in range(7):
            u, v = (i + 0.5) / 7, (j + 0.5) / 7
            x, y, far = table.pixel(cam, (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v, w, h)
            if 0 <= x < w and 0 <= y < h:
                at = z is not None and z[int(y * z.shape[0] / h), int(x * z.shape[1] / w)]
                n += z is None or at <= 0 or at > far - 0.03
    return float(n / 49)


def card(S, cam, w, h, z=None):
    """一個機位的資料：位置、焦段、留白的板子在圖上的四個角。z 是量出來的距離，拿來看板子有沒有被擋住"""
    r, u, f = table.axes(cam)
    out = {k: cam[k] for k in ("id", "name", "pos", "look", "mm")}
    out.update(size=[w, h], right=r, up=u, forward=f, pixels_per_metre_at_1m=cam["mm"] / 36 * max(w, h), blank=[])
    for p in S["parts"]:
        if p.get("blank"):
            part = seen(S, cam, p, w, h, z)
            if part > 0.1:
                out["blank"].append({"name": p["name"], "seen": round(part, 2), "corners": [[round(v, 1) for v in table.pixel(cam, c, w, h)[:2]] for c in table.corners(p)]})
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--raw", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--cams", default="")
    A = a.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    S = table.spec()
    cams = {c["id"]: c for c in S["cams"]}
    want = A.cams.split(",") if A.cams else list(cams)
    os.makedirs(A.out, exist_ok=True)
    tab = json.load(open(os.path.join(A.raw, "ids.json"), encoding="utf-8"))
    data = {"set": S["id"], "ver": S["ver"], "cams": {}, "depth": {}}
    full, far_of = None, {}
    for f in sorted(os.listdir(A.raw)):
        n = f.split(".")[0]
        cam = n.split("_")[0]
        if cam not in want or not f.endswith(".npy"):
            continue
        x = np.load(os.path.join(A.raw, f))
        h, w = x.shape[:2]
        full = (w, h)
        two = w >= 960                                             # 大的有拍，就大小各出一份
        if f.endswith(".light.npy"):
            y = develop(x, S, cams[cam], n.split("_")[1], zlib.crc32(n.encode()))
            for s, v in ((w, y), (w // 2, half(y))) if two else ((w, y),):
                png(os.path.join(A.out, f"{n}.{s}.png"), (v * 255 + 0.5).astype(np.uint8))
        elif f.endswith(".far.npy"):
            z, idx = x[..., 0], x[..., 1]
            v, near, far = depth(z)
            if n.endswith("_open"):
                far_of[cam] = z[::2, ::2].copy()
            data["depth"][n] = {"near": round(near, 3), "far": round(far, 3)}
            m = front(z, idx, tab, S, cams[cam]) if n.endswith("_open") else None
            for s, k in ((w, 1), (w // 2, 2)) if two else ((w, 1),):
                png(os.path.join(A.out, f"{n}.depth.{s}.png"), v[::k, ::k])
                if m is not None:
                    png(os.path.join(A.out, f"{cam}.front.{s}.png"), m[::k, ::k])
        print(n, flush=True)
    if full:
        for c in want:
            data["cams"][c] = card(S, cams[c], *full, far_of.get(c))
        with open(os.path.join(A.out, "cams.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
