"""把洗好的空景壓成要傳給他的包：一個場景一包，太大的照區域拆開。檔名不變，每一包都放完整的 cams.json，日期留洗照片那天（匯入靠日期分新舊）。

    python pack.py --out 包 成品 [成品 …]

「成品」是 sets.py --jpg 洗出來的資料夾，一個場景一個。攝影棚給 phone.py 洗的那一包，會把 29 張空景另存成 JPG（這一步要 Pillow），方便轉傳；深度圖和遮罩只在原本那一包裡。
張數跟尺寸表對不上，或哪一包超過 25 MB，就停下來講，不會給一包不完整的。太大的在 PARTS 加一組再跑。
"""
import argparse
import io
import os
import re
import sys
import time
import zipfile

import table

LIMIT = 25_000_000                                               # 他轉傳的地方只收到 25 MB（2026-12-31 講的），用比較小的那種算法
HALL = 29                                                        # 攝影棚 21 張、更衣室 8 張
NAME = {"SET11": "高中教室和走廊", "SET12": "男生廁所", "SET13": "教職員辦公室", "SET21": "小型銀行", "SET31": "小型辦公室",
        "SET41": "店到店取貨小店", "SET51": "連鎖咖啡店", "SET61": "健身房", "SET71": "小吃店"}
PARTS = {"SET51": (("1_櫃檯和吧台", "A A2 A3 B B2 H J"), ("2_座位和員工休息室", "C C2 D E F F2 G G2 G3 I")),
         "SET71": (("1_店面", "A A2 A3 B B2 B3 C D E F"), ("2_後場和廁所", "G H I I2 J K"))}


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write(out, title, files):
    """files：[(檔名, 內容, 日期)]。照片已經壓過，不用再壓一次。"""
    path = os.path.join(out, title + ".zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        for name, data, day in files:
            i = zipfile.ZipInfo("%s/%s" % (title, name), day)
            i.external_attr = 0o644 << 16
            z.writestr(i, data)
    size = os.path.getsize(path)
    print("%s：%d 張，%.1f MB" % (title, sum(n.endswith(".jpg") for n, _, _ in files), size / 1e6))
    if size >= LIMIT:
        os.remove(path)
        sys.exit("超過 25 MB，刪掉了。在 pack.py 的 PARTS 照區域拆成兩包再跑。")


def day(path):
    return time.localtime(os.path.getmtime(path))[:6]


def place(d, k, out, sets):
    """攝影棚以外的場景"""
    spec = next(s for s in sets if s["id"] == k)
    want = {"%s_%s_%s" % (k, c["id"], l["id"]): c["id"] for c in spec["cams"] for l in spec["lights"]}
    have = {f.split(".")[0]: f for f in os.listdir(d) if f.endswith(".jpg")}
    lack, more = sorted(set(want) - set(have)), sorted(set(have) - set(want))
    if lack or more:
        sys.exit("%s 的張數不對。少了：%s；尺寸表沒有的：%s" % (d, "、".join(lack) or "沒有", "、".join(more) or "沒有"))
    left = {c["id"] for c in spec["cams"]}
    for tail, cams in PARTS.get(k) or (("", " ".join(left)),):
        cams = set(cams.split())
        if not cams <= left:
            sys.exit("PARTS 的 %s 寫到沒有的機位，或同一個寫了兩次：%s" % (k, "、".join(sorted(cams - left))))
        left -= cams
        files = [have[x] for x in sorted(want) if want[x] in cams] + ["cams.json"]
        write(out, "_".join(filter(None, ("空景", NAME[k], tail))), [(f, read(os.path.join(d, f)), day(os.path.join(d, f))) for f in files])
    if left:
        sys.exit("PARTS 的 %s 漏了機位：%s" % (k, "、".join(sorted(left))))


def hall(d, out):
    from PIL import Image
    files = []
    for f in sorted(os.listdir(d)):
        if re.fullmatch(r"[A-Z]\d?_L\d(_x)?\.960\.png", f):
            b = io.BytesIO()
            Image.open(os.path.join(d, f)).convert("RGB").save(b, "JPEG", quality=95, subsampling=0, optimize=True)
            files.append((f[:-4] + ".jpg", b.getvalue(), day(os.path.join(d, f))))
    if len(files) != HALL:
        sys.exit("%s 的攝影棚空景有 %d 張，應該是 %d 張" % (d, len(files), HALL))
    write(out, "空景_攝影棚和更衣室_JPG版", files + [("cams.json", read(os.path.join(d, "cams.json")), day(os.path.join(d, "cams.json")))])


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    a.add_argument("done", nargs="+")
    a = a.parse_args()
    os.makedirs(a.out, exist_ok=True)
    sets = table.spec(os.path.join(table.HERE, "..", "specs", "sets.js"))["sets"]
    for d in a.done:
        ids = {f[:5] for f in os.listdir(d) if re.match(r"SET\d\d_", f)}
        if len(ids) > 1:
            sys.exit("%s 混了好幾個場景：%s" % (d, "、".join(sorted(ids))))
        place(d, ids.pop(), a.out, sets) if ids else hall(d, a.out)


if __name__ == "__main__":
    main()
