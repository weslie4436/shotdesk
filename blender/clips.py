"""把檢查清單上的每一處，從洗好的照片裁下來排成圖。一格一處，格子上的號碼對照印出來的清單。

    python poke.py --stuff 材質資料夾 --out 清單.json SET21
    python clips.py --list 清單.json --set SET21 --shots 成品資料夾 --out 裁圖資料夾
    python loose.py --stuff 材質資料夾 SET21 > 清單.txt        這種文字的也可以

清單一長，很容易整段當成「大概沒事」跳過去：臥推架的槓鈴懸空三公分，清單上早就寫了，是裁出來看才發現的。
所以先裁圖，再一格一格看。（要裝了 bpy 的 Python，不會蓋場景，幾秒鐘）
"""
import argparse
import glob
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mend

SIDE, ACROSS, PAGE = 330, 6, 24                                   # 一格多大、一排幾格、一張幾格


def spots(path, S, wide):
    """清單上的每一處：那一行字、哪個機位最清楚、在照片上的框"""
    if path.endswith(".json"):
        for r in json.load(open(path, encoding="utf-8"))[S["id"]]:
            x = r["all"][0]
            c = max(x["cams"], key=lambda c: max(x["cams"][c][2] - x["cams"][c][0], x["cams"][c][3] - x["cams"][c][1]))
            yield f"{' ✕ '.join(r['who'])}  深 {r['deep']} 公釐，共 {r['n']} 處，在 {x['at']}", c, x["cams"][c]
        return
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r"   .+?  \d+ 個，.*在 \[([-\d., ]+)\]", line)
        if not m:
            continue
        p = [float(v) for v in m.group(1).split(",")]
        near = sorted((float(np.linalg.norm(np.subtract(p, c["pos"]))), i) for i, c in enumerate(S["cams"]) if mend.project(c, p))
        if near:                                                 # 離得最近的那個機位。有沒有被擋住沒有查，看圖就知道
            d, c = near[0][0], S["cams"][near[0][1]]
            (x, y), r = mend.project(c, p), c["mm"] / 36 * mend.H / near[0][0] * wide / 4.4
            yield f"{line.strip()}（離鏡頭 {d:.1f} 公尺）", c["id"], [x - r, y - r, x + r, y + r]


def clip(im, box):
    """框在中間，旁邊多留一點，才看得出來是什麼東西"""
    from PIL import ImageDraw
    l, t, r, b = box
    k = int(min(im.width, max(130, max(r - l, b - t) * 2.2)))
    x, y = (int(min(max(0, (p + q) / 2 - k / 2), n - k)) for p, q, n in ((l, r, im.width), (t, b, im.height)))
    out = im.crop((x, y, x + k, y + k)).resize((SIDE, SIDE), 3)
    z = SIDE / k
    ImageDraw.Draw(out).rectangle(((l - x) * z - 3, (t - y) * z - 3, (r - x) * z + 3, (b - y) * z + 3), outline=(255, 60, 60))
    return out


def main():
    from PIL import Image, ImageDraw, ImageFont

    import sets
    import table
    a = argparse.ArgumentParser()
    a.add_argument("--list", required=True, help="poke.py 的 --out，或 loose.py 印出來的字存成檔案")
    a.add_argument("--set", required=True)
    a.add_argument("--shots", required=True, help="洗好的照片在哪個資料夾")
    a.add_argument("--out", required=True)
    a.add_argument("--light", default="L1")
    a.add_argument("--wide", type=float, default=0.4, help="loose.py 的清單只給那件東西的中心，一格要看多寬，公尺")
    A = a.parse_args()
    S = next(s for s in [table.spec()] + sets.book()["sets"] if s["id"] == A.set)
    os.makedirs(A.out, exist_ok=True)
    photo, cells, font = {}, [], ImageFont.load_default(18)
    for words, c, box in spots(A.list, S, A.wide):
        if c not in photo:
            f = [f for f in glob.glob(os.path.join(A.shots, "*")) if re.fullmatch(rf"(SET\d+_)?{c}_{A.light}\.960\.(jpg|png)", os.path.basename(f))]
            photo[c] = Image.open(f[0]).convert("RGB") if f else None
        if photo[c] is None:
            continue
        g = clip(photo[c], box)
        d = ImageDraw.Draw(g)
        d.rectangle((0, 0, 74, 24), fill=(0, 0, 0))
        d.text((5, 1), f"{len(cells)}  {c}", font=font, fill=(255, 230, 90))
        print(f"{len(cells):3d} {c:3s} {words}", flush=True)
        cells.append(g)
    for n in range(0, len(cells), PAGE):
        page = cells[n:n + PAGE]
        out = Image.new("RGB", (ACROSS * SIDE, -(-len(page) // ACROSS) * SIDE))
        for i, g in enumerate(page):
            out.paste(g, (i % ACROSS * SIDE, i // ACROSS * SIDE))
        f = os.path.join(A.out, f"{A.set}_{n // PAGE + 1}.jpg")
        out.save(f, quality=88)
        print("→", f)


if __name__ == "__main__":
    main()
