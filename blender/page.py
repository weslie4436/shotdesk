"""把整包空景做成給他看的照片頁：選場景、左右滑一張一張看、標「像真的」或「假」，最下面可以把整包存下來。

    python page.py --out 頁 包                                    每個場景的包都在
    python page.py --out 頁 --old 網頁上那份index.html 包          只給有改的場景，其他照舊

「包」是 pack.py 打好的那個資料夾，照片直接從包裡拿，所以網頁上看到的跟他匯入的是同一批。要 Pillow，不用 Blender。
版面和字在 page.html，每次更新記得改「這次」那一條。做好的「頁」整個放上他的私人網頁。
整包切成 4 MB 以內的小 zip 放在 pack/，他按下載的時候頁面會接成一包。切小是為了拿得回來：Claude 從網頁讀檔，一個檔最多 4 MB。
"""
import argparse
import io
import json
import os
import re
import shutil
import sys
import zipfile

from PIL import Image

import table

# 場景編號：(分頁上的字, 網址 # 後面的字, 頁面說明裡的全名)。順序就是分頁的順序，最新的放前面
SETS = {"SET01": ("攝影棚", "studio", "新聞攝影棚"), "SET02": ("更衣室", "dressing", "攝影棚的更衣室"), "SET71": ("小吃店", "eatery", "小吃店和店裡的廁所"),
        "SET41": ("店到店", "parcel", "店到店取貨小店"), "SET51": ("咖啡店", "cafe", "連鎖咖啡店和員工休息室"), "SET61": ("健身房", "gym", "健身房自由重量區"),
        "SET21": ("銀行", "bank", "小型銀行"), "SET31": ("辦公室", "office", "小型辦公室"), "SET11": ("教室", "classroom", "高中教室含走廊"),
        "SET12": ("男廁", "restroom", "男生廁所"), "SET13": ("教職員室", "staffroom", "教職員辦公室")}
SIDE = (("L2", "鏡子的燈亮著", "開播前。六顆燈泡壞了一顆，其他都亮著。"), ("L2_x", "燈亮著，外套還沒穿", "今天要穿的外套裝在霧面套子裡，還掛在衣桿上。"),
        ("L3", "收工", "鏡子的燈關了，只剩天花板那盞。"), ("L3_x", "收工，外套掛回去了", "同一個時段，外套在衣桿上。"))
PIECE = 4_000_000
W, H, w, h = 480, 864, 96, 173                                   # 一張一張看的大小、下面一排小圖的大小


def places():
    """每個場景有哪些機位、哪幾種時段：[(編號, [(機位, 名字, 用途)], [(時段, 名字, 說明)])]"""
    out = {s["id"]: ([(c["id"], c["name"], c["use"]) for c in s["cams"]], [(x["id"], x["name"], x["desc"]) for x in s["lights"]])
           for s in table.spec(os.path.join(table.HERE, "..", "specs", "sets.js"))["sets"]}
    hall = table.spec()
    out["SET01"] = [(c["id"], c["name"], c["use"]) for c in hall["cams"] if not c.get("room")], [(x["id"], x["name"], x["desc"]) for x in hall["states"]]
    out["SET02"] = [(c["id"], c["name"].replace("更衣室", ""), c["use"]) for c in hall["cams"] if c.get("room")], SIDE
    side = {c[0] for c in out["SET02"][0]}
    if set(out) != set(SETS):
        sys.exit("page.py 的 SETS 跟尺寸表對不上：%s" % "、".join(sorted(set(out) ^ set(SETS))))
    return [(k, *out[k]) for k in SETS], side


def unpack(folder, side):
    """讀每一包：照片 {SET71_A_L1: 內容}、包的清單 [(排序用的號碼, 檔名, 路徑, 幾張)]"""
    pics, packs = {}, []
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".zip"):
            continue
        with zipfile.ZipFile(os.path.join(folder, f)) as z:
            got = {}
            for n in z.namelist():
                m = re.fullmatch(r"(SET\d\d_)?([A-Z]\d?)_(L\d(?:_x)?)\.960\.jpg", n.split("/")[-1])
                if m:                                            # 攝影棚那包的檔名沒有寫場景，更衣室的機位另外算一間
                    got["%s%s_%s" % (m[1] or ("SET02_" if m[2] in side else "SET01_"), m[2], m[3])] = z.read(n)
        if not got:
            sys.exit("%s 裡面沒有空景照片" % f)
        part = re.search(r"_(\d)_", f)
        packs.append((min(got)[:5] + ("-" + part[1] if part else ""), f[:-4], os.path.join(folder, f), len(got)))
        pics.update(got)
    return pics, packs


def cut(path, code, out):
    """一包切成幾個小 zip，每一個都打得開：[[檔名, 多大]]"""
    files, now, size = [], None, 0
    with zipfile.ZipFile(path) as z:
        for i in sorted(z.infolist(), key=lambda i: (not i.filename.endswith("cams.json"), i.filename)):
            need = i.file_size + 2 * len(i.filename.encode()) + 100
            if now is None or size + need > PIECE:
                if now:
                    now.close()
                files.append("pack/%s.%d.zip" % (code, len(files) + 1))
                now, size = zipfile.ZipFile(os.path.join(out, files[-1]), "w", zipfile.ZIP_STORED), 0
            new = zipfile.ZipInfo(i.filename, i.date_time)
            new.external_attr = 0o644 << 16
            now.writestr(new, z.read(i))
            size += need
    now.close()
    return [[f, os.path.getsize(os.path.join(out, f))] for f in files]


def before(path):
    """網頁上現在那一份：每個場景的照片清單、每一包的清單"""
    if not path:
        return {}, []
    with open(path, encoding="utf-8") as f:
        t = f.read()
    look = lambda k: json.loads(re.search(r"^const %s = (.*);$" % k, t, re.M)[1])
    return {d["k"]: d for d in look("D")}, look("P")


def number(n):
    return "零一二三四五六七八九十"[n] if n < 11 else "十" + "零一二三四五六七八九"[n - 10]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    a.add_argument("--old", help="網頁上那一份 index.html")
    a.add_argument("packs")
    a = a.parse_args()
    all_, side = places()
    pics, packs = unpack(a.packs, side)
    old, zips = before(a.old)
    os.makedirs(os.path.join(a.out, "pack"), exist_ok=True)
    data, lack, new = [], [], {k[:5] for k in pics}
    zips = [z for z in zips if z["f"][0][0][5:10] not in new]
    for k, cams, lights in all_:
        if k not in new and k in old:
            data.append(old[k])
            continue
        rows = [("%s_%s_%s" % (k, c, x), "%s %s，%s" % (c, n, t), u, "%s %s" % (c, n)) for x, t, _ in lights for c, n, u in cams]
        lack += [r[0] for r in rows if r[0] not in pics]
        if lack:
            continue
        strip = Image.new("RGB", (w * len(rows), h))
        for i, r in enumerate(rows):
            im = Image.open(io.BytesIO(pics[r[0]])).convert("RGB").resize((W, H), Image.LANCZOS)
            im.save(os.path.join(a.out, r[0] + ".jpg"), quality=84, optimize=True, progressive=True)
            strip.paste(im.resize((w, h), Image.LANCZOS), (w * i, 0))
        strip.save(os.path.join(a.out, k + ".jpg"), quality=80, optimize=True)
        data.append({"k": k, "h": SETS[k][1], "t": SETS[k][0], "l": lights, "p": [dict(zip("knus", r)) for r in rows]})
    if lack:
        sys.exit("還缺 %d 張：%s。同一個場景的每一包都要給；沒改的場景用 --old 帶過來" % (len(lack), "、".join(lack[:8])))
    for code, name, path, n in packs:
        f = cut(path, code, a.out)
        zips.append({"n": name, "c": n, "b": sum(x[1] for x in f), "f": f})
    zips.sort(key=lambda z: (list(SETS).index(z["f"][0][0][5:10]), z["f"][0][0]))
    with open(os.path.join(table.HERE, "page.html"), encoding="utf-8") as f:
        t = f.read()
    note = lambda v: json.dumps(v, ensure_ascii=False).replace("</", "<\\/")
    for mark, v in (("間", number(len(data))), ("張", str(sum(len(d["p"]) for d in data))), ("機位", str(sum(len({p["k"].split("_")[1] for p in d["p"]}) for d in data))), ("名", "、".join(SETS[d["k"]][2] for d in data)),
                    ("全部", str(round(sum(z["b"] for z in zips) / 1e6))), ("照片", note(data)), ("整包", note(zips))):
        t = t.replace("【%s】" % mark, v)
    if "【" in t:
        sys.exit("page.html 還有沒填到的格子：%s" % t[t.index("【"):][:12])
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(t)
    shutil.copyfile(os.path.join(table.HERE, "..", "docs", "doc.css"), os.path.join(a.out, "doc.css"))
    print("%d 間、%d 包；這次做的是 %s，共 %d 張。放在 %s" % (len(data), len(zips), "、".join(SETS[k][0] for k in SETS if k in new), len(pics), a.out))


if __name__ == "__main__":
    main()
