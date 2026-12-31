"""學校、銀行、辦公室：照 specs/sets.js 蓋出來、拍、洗成手機照片。攝影棚走 build.py、shoot.py、phone.py，不經過這裡。

  python sets.py --set SET12 --stuff 材質資料夾 --raw 收到的光 [--cams A,B] [--lights L1,L2] [--big]      蓋好、拍（要 Blender 的 Python）
  python sets.py --set SET12 --raw 收到的光 --out 成品資料夾                                            只洗照片（只要 numpy）

兩個都給就拍完接著洗。覺得太亮、太暗、偏色，改 LOOK 再洗一次就好，不用重新算圖。
洗出來的檔名前面有場景編號（SET12_A_L1.960.png），好幾個場景的圖可以一起丟進選角板，它會自己分。加 --jpg 檔案小很多，要有 Pillow。
"""
import argparse
import json
import math
import os
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np

import phone

# 每個場景在三種時段的手機曝光。欄位的意思在 phone.py。tint 是現場的光偏什麼顏色（色溫），green 是日光燈偏綠多少，hdr 是太亮的大片壓掉幾成；cams 裡是個別機位的微調
LOOK = {
    "SET11": {
        "L1": dict(ev=2.6, auto=0.45, awb=0.86, noise=0.009, lift=0.24, tint=5600, green=0.015, hdr=0.45, cams={"G": dict(hdr=0.62), "C2": dict(hdr=0.68)}),
        "L2": dict(ev=4.6, auto=0.45, awb=0.70, noise=0.011, lift=0.26, tint=5600, hdr=0.35, cams={"C2": dict(hdr=0.55)}),
        "L3": dict(ev=4.0, auto=0.40, awb=0.80, noise=0.012, lift=0.22, tint=5000, green=0.03),
    },
    "SET12": {
        "L1": dict(ev=4.6, auto=0.35, awb=0.88, noise=0.011, lift=0.26, tint=5300, green=0.03, hdr=0.45, cams={"C2": dict(hdr=0.62)}),
        "L2": dict(ev=15.0, auto=0.72, awb=0.76, noise=0.011, lift=0.38, tint=6000, hdr=0.35, cams={"A": dict(ev=22.0)}),
        "L3": dict(ev=15.0, auto=0.72, awb=0.70, noise=0.012, lift=0.32, tint=5000, green=0.05, cams={"A": dict(ev=22.0), "E": dict(ev=26.0)}),
    },
    "SET13": {
        "L1": dict(ev=2.8, auto=0.45, awb=0.95, noise=0.009, lift=0.25, tint=5400, hdr=0.45),
        "L2": dict(ev=15.0, auto=0.45, awb=0.78, noise=0.012, lift=0.32, tint=4600, cams={"A2": dict(ev=19), "B": dict(ev=22), "C": dict(ev=95), "C2": dict(ev=34), "F": dict(ev=18), "G": dict(ev=19)}),
        "L3": dict(ev=5.0, auto=0.42, awb=0.80, noise=0.012, lift=0.26, tint=5000, green=0.03, cams={"C": dict(ev=8.5), "C2": dict(ev=8.0), "G": dict(ev=8.5)}),
    },
    "SET21": {
        "L1": dict(ev=2.4, auto=0.45, awb=0.92, noise=0.009, lift=0.24, tint=5100, green=0.01, hdr=0.55, cams={"E": dict(ev=2.9, hdr=0.74), "I": dict(ev=2.7, hdr=0.32), "D2": dict(hdr=0.6)}),
        "L2": dict(ev=3.2, auto=0.45, awb=0.80, noise=0.011, lift=0.26, tint=4900, green=0.01, cams={"D": dict(ev=4.6), "J": dict(ev=1.3, auto=0.0, hdr=0.9, lift=0.46)}),
        "L3": dict(ev=9.0, auto=0.45, awb=0.72, noise=0.013, lift=0.28, tint=4900, green=0.03,
                   cams={"A2": dict(ev=13), "C": dict(ev=18), "D": dict(ev=30), "D2": dict(ev=26), "I": dict(hdr=0.72)}),
    },
    "SET31": {
        "L1": dict(ev=2.6, auto=0.45, awb=0.90, noise=0.009, lift=0.24, tint=5100, green=0.01, hdr=0.55, cams={"G": dict(ev=6.0), "E": dict(hdr=0.72), "F": dict(hdr=0.68), "J": dict(hdr=0.68)}),
        "L2": dict(ev=4.0, auto=0.45, awb=0.80, noise=0.011, lift=0.26, tint=4900, green=0.015),
        "L3": dict(ev=12.0, auto=0.5, awb=0.72, noise=0.013, lift=0.30, tint=4900, green=0.03,
                   cams={"A3": dict(ev=20, hdr=0.45), "B": dict(ev=5), "C": dict(ev=60, hdr=0.5), "D": dict(ev=110, hdr=0.7), "D2": dict(ev=150, hdr=0.7), "E": dict(ev=34, hdr=0.5), "E2": dict(ev=34, hdr=0.5), "F": dict(ev=36, hdr=0.5), "G": dict(ev=4), "H": dict(ev=32), "I": dict(ev=240), "J": dict(ev=40, hdr=0.5)}),
    },
    "SET41": {
        "L1": dict(ev=2.6, auto=0.45, awb=0.90, noise=0.009, lift=0.24, tint=5500, green=0.015, hdr=0.5),
        "L2": dict(ev=3.0, auto=0.45, awb=0.84, noise=0.011, lift=0.25, tint=5400, green=0.02, hdr=0.3),
        "L3": dict(ev=9.0, auto=0.5, awb=0.72, noise=0.013, lift=0.30, tint=4900, green=0.03, cams={"B": dict(ev=9.8)}),
    },
    "SET51": {
        "L1": dict(ev=2.4, auto=0.45, awb=0.80, noise=0.009, lift=0.22, tint=4300, green=0.0, hdr=0.55, cams={"B2": dict(ev=3.0), "G": dict(ev=3.0, tint=4900), "G2": dict(ev=2.8, tint=4900), "G3": dict(ev=2.9, tint=4900)}),
        "L2": dict(ev=4.6, auto=0.45, awb=0.74, noise=0.011, lift=0.27, tint=3800, green=0.005, hdr=0.5, cams={"C": dict(ev=5.0), "C2": dict(ev=5.0), "G": dict(ev=3.0, tint=5200), "G2": dict(ev=3.4, tint=5200), "G3": dict(ev=3.2, tint=5200)}),
        "L3": dict(ev=10.5, auto=0.5, awb=0.66, noise=0.013, lift=0.29, tint=4000, green=0.015, hdr=0.25, cams={"G": dict(ev=8.0, tint=4900), "G2": dict(ev=8.6, tint=4900), "G3": dict(ev=8.3, tint=4900)}),
    },
    "SET61": {
        "L1": dict(ev=2.8, auto=0.45, awb=0.88, noise=0.009, lift=0.24, tint=5000, green=0.01, hdr=0.5),
        "L2": dict(ev=3.2, auto=0.45, awb=0.82, noise=0.011, lift=0.25, tint=4600, green=0.01, hdr=0.3),
        "L3": dict(ev=8.0, auto=0.5, awb=0.74, noise=0.013, lift=0.28, tint=4500, green=0.02),
    },
    "SET71": {
        "L1": dict(ev=2.6, auto=0.45, awb=0.88, noise=0.010, lift=0.23, tint=5200, green=0.015, hdr=0.5),
        "L2": dict(ev=3.4, auto=0.45, awb=0.78, noise=0.012, lift=0.24, tint=4900, green=0.02, hdr=0.3),
        "L3": dict(ev=8.0, auto=0.5, awb=0.70, noise=0.014, lift=0.28, tint=4600, green=0.03, cams={c: dict(ev=9.0, awb=0.72, tint=3100, green=0.02) for c in ("I", "I2", "J", "K")}),
    },
}


def book():
    import re
    with open(os.path.join(HERE, "..", "specs", "sets.js"), encoding="utf-8") as f:
        s = f.read()
    return json.loads(re.sub(r";\s*$", "", s[s.index("=", s.index("window.")) + 1:].strip()))


def hold(x, knee, k):
    """手機的 HDR：窗外太陽曬到的大片先壓下來，看得出是牆、是樹，不是一片死白。knee 以上的亮度壓掉幾成"""
    b = phone.calm(np.log2(np.clip(x @ phone.LUM, 1e-3, 60)), max(3, x.shape[1] * 0.02), 0.3)
    return x * np.exp2(-k * np.clip(b - math.log2(knee), 0, None))[..., None].astype(np.float32)


def jpg(path, a):
    from PIL import Image
    Image.fromarray(a).save(path + ".part", "JPEG", quality=95, subsampling=0, optimize=True)
    os.replace(path + ".part", path)


def wash(S, raw, out, want=None, small=False):
    """收到的光洗成照片，旁邊放一張機位資料。家裡的主機看那張認是哪個場景"""
    os.makedirs(out, exist_ok=True)
    look = LOOK[S["id"]]
    cams = {c["id"]: c for c in S["cams"]}
    for l, q in look.items():
        base = {k: q[k] for k in ("ev", "auto", "awb", "noise", "lift")}
        phone.LOOK[(S["id"], l)] = base
        for c, d in q.get("cams", {}).items():
            phone.LOOK[(S["id"] + c, l)] = {k: {**q, **d}[k] for k in base}

    def tint(_, room, light):
        q = {**look[light], **look[light].get("cams", {}).get(room[len(S["id"]):], {})}      # 裡面那間是日光燈，跟店裡的黃光不一樣
        g = q.get("green", 0)
        return phone.kelvin(q["tint"]) * np.array([1 - g * 0.6, 1 + g, 1 - g * 0.7])
    phone.tint = tint
    card = os.path.join(out, "cams.json")
    data = {"set": S["id"], "ver": S["ver"], "cams": {}}
    if os.path.exists(card):                                     # 只重洗幾張的時候，其他機位的資料留著
        with open(card, encoding="utf-8") as f:
            old = json.load(f)
        data["cams"] = old["cams"] if (old.get("set"), old.get("ver")) == (S["id"], S["ver"]) else {}
    for f in sorted(os.listdir(raw)):
        if not f.endswith(".light.npy"):
            continue
        n = f.split(".")[0]
        cam, light = n.split("_")
        if cam not in cams or (want and cam not in want):
            continue
        x = np.load(os.path.join(raw, f))
        h, w = x.shape[:2]
        key = S["id"] + cam if (S["id"] + cam, light) in phone.LOOK else S["id"]
        q = {**look[light], **look[light].get("cams", {}).get(cam, {})}
        if q.get("hdr"):
            x = hold(np.nan_to_num(x), 0.6 / q["ev"], q["hdr"])
        if float(np.nanpercentile(x @ phone.LUM, 88)) < 1e-6:
            print(f"{S['id']} {n} 整張是黑的，現場沒有光，先跳過", flush=True)
            continue
        y = phone.develop(x, S, {**cams[cam], "room": key}, light, zlib.crc32((S["id"] + n).encode()))
        for s, v in ((w, y), (w // 2, phone.half(y))) if w >= 960 and not small else ((w, y),):
            (jpg if small else phone.png)(os.path.join(out, f"{S['id']}_{n}.{s}.{'jpg' if small else 'png'}"), (v * 255 + 0.5).astype(np.uint8))
        data["cams"][cam] = {k: v for k, v in phone.card({**S, "parts": []}, cams[cam], w, h).items() if k != "blank"}      # 留白的牌子在哪，貼字的時候再從尺寸表算
    with open(card, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


# ---------- 蓋 ----------
def grey(p, K, at, turn):
    """還沒教怎麼做的東西先放灰灰的方塊，才知道漏了什麼"""
    import kit
    m = kit.surface("還沒做", "#b04fa0", rough=(0.5, 0.6))
    out = []
    blocks = K[p["kind"]] if p.get("kind") else [[0, 0, 0, *p["size"], 0.5]]
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    for b in blocks:
        x, y, z = b[:3]
        out.append(kit.box(p["name"], (at[0] + x * c - y * s, at[1] + x * s + y * c, at[2] + z), b[3:6], m, turn))
    return out


def recipes(sid):
    import importlib
    mod = importlib.import_module({"SET1": "school", "SET2": "bank", "SET3": "office", "SET4": "parcel", "SET5": "cafe", "SET6": "gym", "SET7": "eatery"}[sid[:4]])
    return mod


def build(S, B, stuff, only=None):
    import re

    import bpy

    import cloth
    import common
    import kit
    import rooms
    kit.STUFF, cloth.CACHE = stuff, os.path.join(stuff, "cloth")
    kit.clear()
    kit.MEAN.clear()
    rooms.PROTO.clear()
    K = {**B["kinds"], **(S.get("kinds") or {})}
    mod = recipes(S["id"])
    do = mod.DO[S["id"]]

    def tag(obs, name, p=None):
        for o in obs:
            o["part"] = name
            if p:
                for k in ("only", "hide"):
                    if p.get(k):
                        o[k] = ",".join(p[k])
    tag(mod.SHELL[S["id"]](S), "房子")
    if do.get("外面") and not only:
        tag(do["外面"](S), "外面")
    miss = set()
    for p in S["parts"]:
        if only and not re.search(only, p.get("name") or p["kind"]):
            continue
        p = {**p, "name": p.get("name") or p["kind"]}
        if p["name"] in do.get("不用做", ()):
            continue
        f = do.get(p["name"]) or do.get(p.get("kind")) or common.DO.get(p["name"]) or common.DO.get(p.get("kind"))
        for k, at, turn in rooms.each(p):
            if f:
                tag(f(p, at, turn, k), p["name"], p)
            else:
                miss.add(p["name"])
                tag(grey(p, K, at, turn), p["name"], p)
    for f in do.get("最後", []):
        tag(f(S), "雜物")
    bpy.context.view_layer.update()
    return sorted(miss)


def state(S, cam, light):
    """哪些東西在、哪些燈亮、天色"""
    import bpy

    import rooms
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.get("lit"):                     # 投射燈：每種時段幾瓦
            o.data.energy = json.loads(o["lit"]).get(light, 0)
            o.hide_render = not o.data.energy
            continue
        if o.name in ("機位", "太陽") or o.type == "LIGHT":
            continue
        off = o.get("proto") or o.get("cutter") or (o.get("only") and light not in o["only"].split(",")) or (o.get("hide") and cam in o["hide"].split(","))
        o.hide_render = bool(off)
    for m in bpy.data.materials:
        if m.get("lit"):
            n = m.node_tree.nodes.get("power")
            if n:
                n.outputs[0].default_value = json.loads(m["lit"]).get(light, 0)
            if m.get("hue"):
                next(n for n in m.node_tree.nodes if n.type == "EMISSION").inputs[0].default_value = (*json.loads(m["hue"])[light], 1)
    rooms.daylight(light, recipes(S["id"]).SKY.get(S["id"]))


def film(S, A, B):
    import bpy

    import rooms
    import shoot
    t = time.time()
    miss = build(S, B, A.stuff, A.only or None)
    print(f"{S['id']} 蓋好，{len(bpy.data.objects)} 個東西，{time.time() - t:.0f} 秒" + (f"；還沒教怎麼做：{miss}" if miss else ""), flush=True)
    w, h = (960, 1728) if A.big else (480, 864) if not A.wide else (A.wide, A.wide * 9 // 5)
    shoot.setup(w, h, A.samples or (48 if A.big else 96))
    c = bpy.context.scene.cycles
    c.max_bounces, c.diffuse_bounces, c.transparent_max_bounces = 10, 6, 24
    c.sampling_pattern = "TABULATED_SOBOL"                       # 預設的花紋，隔著玻璃看天空會留下像蟲爬過的細紋，降噪吃不掉
    if A.crop:
        shoot.crop(A.crop)
    os.makedirs(A.raw, exist_ok=True)
    tab = shoot.ids()
    json.dump(tab, open(os.path.join(A.raw, "ids.json"), "w", encoding="utf-8"), ensure_ascii=False)
    want, doors = [x for x in A.cams.split(",") if x], {}
    for q in S["cams"]:
        if want and q["id"] not in want:
            continue
        for l in A.lights.split(","):
            out = os.path.join(A.raw, f"{q['id']}_{l}")
            if A.again or not os.path.exists(out + ".light.npy"):
                t = time.time()
                state(S, q["id"], l)
                shoot.camera(q).data.clip_end = 300
                shoot.shoot(out + ".light")
                print(f"{S['id']} {q['id']} {l} 算好，{time.time() - t:.0f} 秒", flush=True)
            if A.depth and (A.again or not os.path.exists(out + ".far.npy")):
                far(S, q, l, w, h, out + ".far")


def far(S, c, light, w, h, out):
    """量距離。跟 shoot.measure 一樣，只是東西的開關照這裡的規則"""
    import bpy

    import shoot
    was = shoot.state
    shoot.state = lambda cam, l, extra: state(S, cam, l)
    cam = shoot.camera
    shoot.camera = lambda q, depth=False: (cam(q, depth), setattr(bpy.context.scene.camera.data, "clip_end", 300))[0]
    try:
        shoot.measure(c, light, False, w, h, out)
    finally:
        shoot.state, shoot.camera = was, cam


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--set", required=True)
    a.add_argument("--raw", required=True)
    a.add_argument("--stuff", default="")
    a.add_argument("--out", default="")
    a.add_argument("--cams", default="")
    a.add_argument("--lights", default="L1,L2,L3")
    a.add_argument("--big", action="store_true", help="960×1728，不加就是 480×864")
    a.add_argument("--wide", type=int, default=0, help="試拍用的小圖，寬幾點")
    a.add_argument("--samples", type=int, default=0)
    a.add_argument("--only", default="", help="只蓋名字符合的東西，試做用")
    a.add_argument("--crop", default="", help="只算一塊，試做用：左,上,右,下，都是 0 到 1")
    a.add_argument("--depth", action="store_true", help="順便量距離")
    a.add_argument("--again", action="store_true", help="已經有的也重拍")
    a.add_argument("--jpg", action="store_true", help="洗成 JPG，只出一種大小，給手機放空景用")
    A = a.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    B = book()
    S = next(s for s in B["sets"] if s["id"] == A.set)
    if A.stuff:
        film(S, A, B)
    if A.out:
        wash(S, A.raw, A.out, [x for x in A.cams.split(",") if x], A.jpg)
    print("好了", flush=True)


if __name__ == "__main__":
    main()
