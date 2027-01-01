"""把整包空景做成給他看的照片頁：選場景、左右滑一張一張看、標「像真的」或「假」，最下面可以把整包存下來。

    python page.py --out 頁 包                                    每個場景的包都在
    python page.py --out 頁 --old 網頁上那份index.html 包          只給有改的場景，其他照舊
    python page.py --back --out 包 從網頁讀回來的資料夾            反過來：換了機器，把網頁上的檔變回原本那幾包

「包」是 pack.py 打好的那個資料夾。照片原封不動拿出來放，所以他在網頁上看的、存下來的、匯入的都是同一張。要 Pillow，不用 Blender。
版面和字在 page.html，每次更新記得改「這次」那一條。做好的「頁」整個放上他的私人網頁。
網頁上只放照片，不放 zip：claude.ai 的頁面不一定讀得到 zip。他按下載的時候，頁面才把照片包起來，檔名、順序、日期都照原本那一包。
"""
import argparse
import io
import json
import os
import re
import shutil
import sys
import zipfile
import zlib

from PIL import Image

import pack
import table

# 場景編號：(分頁上的字, 網址 # 後面的字, 頁面說明裡的全名)。順序就是分頁的順序，最新的放前面
SETS = {"SET01": ("攝影棚", "studio", "新聞攝影棚"), "SET02": ("更衣室", "dressing", "攝影棚的更衣室"), "SET71": ("小吃店", "eatery", "小吃店和店裡的廁所"),
        "SET41": ("店到店", "parcel", "店到店取貨小店"), "SET51": ("咖啡店", "cafe", "連鎖咖啡店和員工休息室"), "SET61": ("健身房", "gym", "健身房自由重量區"),
        "SET21": ("銀行", "bank", "小型銀行"), "SET31": ("辦公室", "office", "小型辦公室"), "SET11": ("教室", "classroom", "高中教室含走廊"),
        "SET12": ("男廁", "restroom", "男生廁所"), "SET13": ("教職員室", "staffroom", "教職員辦公室")}
SIDE = (("L2", "鏡子的燈亮著", "開播前。六顆燈泡壞了一顆，其他都亮著。"), ("L2_x", "燈亮著，外套還沒穿", "今天要穿的外套裝在霧面套子裡，還掛在衣桿上。"),
        ("L3", "收工", "鏡子的燈關了，只剩天花板那盞。"), ("L3_x", "收工，外套掛回去了", "同一個時段，外套在衣桿上。"))
w, h = 96, 173                                                   # 下面一排小圖的大小
MOST, ROOM = 512, 268_000_000                                    # claude.ai 一個網頁最多幾個檔、多大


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
    """讀每一包：要放上網頁的檔 {網頁上的檔名: 內容}，和每一包的清單。

    清單照原本的順序記每個檔：[網頁上的檔名, 包裡的檔名, 多大, 檢查碼, 日期]。網頁照著它包回去，跟原本那一包一樣。"""
    files, packs = {}, []
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".zip"):
            continue
        rows, sets = [], set()
        with zipfile.ZipFile(os.path.join(folder, f)) as z:
            for i in z.infolist():
                top, _, n = i.filename.rpartition("/")
                m = re.fullmatch(r"(SET\d\d_)?([A-Z]\d?)_(L\d(?:_x)?)\.960\.jpg", n)
                if top != f[:-4] or not (m or n == "cams.json"):
                    sys.exit("%s 裡面有不認得的檔：%s" % (f, i.filename))
                if m:                                            # 攝影棚那包的檔名沒有寫場景，更衣室的機位另外算一間
                    n = "%s%s_%s.jpg" % (m[1] or ("SET02_" if m[2] in side else "SET01_"), m[2], m[3])
                    sets.add(n[:5])
                    files[n] = z.read(i)
                Y, M, D, hh, mm, ss = i.date_time
                rows.append([n, i.filename[len(top) + 1:], i.file_size, i.CRC, ((Y - 1980) << 9 | M << 5 | D) << 16 | hh << 11 | mm << 5 | ss // 2])
            if not sets or rows[-1][0] != "cams.json":
                sys.exit("%s 裡面沒有空景照片，或少了 cams.json" % f)
            part = re.search(r"_(\d)_", f)
            k = min(sets) + ("-" + part[1] if part else "")
            rows[-1][0] = "cams/%s.json" % k                     # 機位資料一包一份
            files[rows[-1][0]] = z.read(f[:-4] + "/cams.json")
        packs.append({"k": k, "n": f[:-4], "c": len(rows) - 1, "b": sum(r[2] for r in rows), "f": rows})
    return files, packs


def before(path):
    """網頁上現在那一份：每個場景的照片清單、每一包的清單"""
    if not path:
        return {}, []
    with open(path, encoding="utf-8") as f:
        t = f.read()
    look = lambda k: json.loads(re.search(r"^const %s = (.*);$" % k, t, re.M)[1])
    if any("k" not in p for p in look("P")):
        sys.exit("網頁上那一份是舊的做法（放 zip 的），這次要每個場景的包都給，不能用 --old")
    return {d["k"]: d for d in look("D")}, look("P")


def back(folder, out):
    """從網頁讀回來的檔（index.html、照片、cams）變回原本那幾包。只讀幾個場景也可以，讀到一半的會停下來講少哪一張"""
    os.makedirs(out, exist_ok=True)
    for p in before(os.path.join(folder, "index.html"))[1]:
        lack = [r[0] for r in p["f"] if not os.path.exists(os.path.join(folder, r[0]))]
        if len(lack) == len(p["f"]):
            continue
        if lack:
            sys.exit("%s 還少 %d 個檔：%s" % (p["n"], len(lack), "、".join(lack[:8])))
        rows = [(n, pack.read(os.path.join(folder, f)), (1980 + (d >> 25), d >> 21 & 15, d >> 16 & 31, d >> 11 & 31, d >> 5 & 63, (d & 31) * 2)) for f, n, _, _, d in p["f"]]
        bad = [f[0] for f, r in zip(p["f"], rows) if zlib.crc32(r[1]) != f[3]]
        if bad:
            sys.exit("這幾個讀回來的內容不對，重讀一次：%s" % "、".join(bad[:8]))
        pack.write(out, p["n"], rows)


def number(n):
    return "零一二三四五六七八九十"[n] if n < 11 else "十" + "零一二三四五六七八九"[n - 10]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--out", required=True)
    a.add_argument("--old", help="網頁上那一份 index.html")
    a.add_argument("--back", action="store_true", help="反過來，把網頁上讀回來的檔變回原本那幾包")
    a.add_argument("packs")
    a = a.parse_args()
    if a.back:
        return back(a.packs, a.out)
    all_, side = places()
    files, packs = unpack(a.packs, side)
    old, kept = before(a.old)
    data, lack, new = [], [], {n[:5] for n in files if n.endswith(".jpg")}
    packs = sorted([p for p in kept if p["k"][:5] not in new] + packs, key=lambda p: (list(SETS).index(p["k"][:5]), p["k"]))
    strips = {}
    for k, cams, lights in all_:
        if k not in new and k in old:
            data.append(old[k])
            continue
        rows = [("%s_%s_%s" % (k, c, x), "%s %s，%s" % (c, n, t), u, "%s %s" % (c, n)) for x, t, _ in lights for c, n, u in cams]
        lack += [r[0] for r in rows if r[0] + ".jpg" not in files]
        if lack:
            continue
        strip = Image.new("RGB", (w * len(rows), h))
        for i, r in enumerate(rows):
            strip.paste(Image.open(io.BytesIO(files[r[0] + ".jpg"])).convert("RGB").resize((w, h), Image.LANCZOS), (w * i, 0))
        strips[k + ".jpg"] = strip
        data.append({"k": k, "h": SETS[k][1], "t": SETS[k][0], "l": lights, "p": [dict(zip("knus", r)) for r in rows]})
    if lack:
        sys.exit("還缺 %d 張：%s。同一個場景的每一包都要給；沒改的場景用 --old 帶過來" % (len(lack), "、".join(lack[:8])))
    n, size = sum(len(p["f"]) for p in packs) + len(data) + 2, sum(p["b"] for p in packs) + 2_000_000
    if n > MOST or size > ROOM:
        sys.exit("一個網頁放不下：%d 個檔（最多 %d）、%d MB（最多 %d）。把一部分場景移到另一頁" % (n, MOST, size / 1e6, ROOM / 1e6))
    os.makedirs(os.path.join(a.out, "cams"), exist_ok=True)
    for f, v in files.items():
        with open(os.path.join(a.out, f), "wb") as o:
            o.write(v)
    for f, v in strips.items():
        v.save(os.path.join(a.out, f), quality=80, optimize=True)
    with open(os.path.join(table.HERE, "page.html"), encoding="utf-8") as f:
        t = f.read()
    note = lambda v: json.dumps(v, ensure_ascii=False).replace("</", "<\\/")
    for mark, v in (("間", number(len(data))), ("張", str(sum(len(d["p"]) for d in data))), ("機位", str(sum(len({p["k"].split("_")[1] for p in d["p"]}) for d in data))), ("名", "、".join(SETS[d["k"]][2] for d in data)),
                    ("全部", str(round(sum(p["b"] for p in packs) / 1e6))), ("照片", note(data)), ("整包", note(packs))):
        t = t.replace("【%s】" % mark, v)
    if "【" in t:
        sys.exit("page.html 還有沒填到的格子：%s" % t[t.index("【"):][:12])
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(t)
    shutil.copyfile(os.path.join(table.HERE, "..", "docs", "doc.css"), os.path.join(a.out, "doc.css"))
    print("%d 間、%d 包；這次做的是 %s，共 %d 張。整頁 %d 個檔、%d MB，放在 %s" % (len(data), len(packs), "、".join(SETS[k][0] for k in SETS if k in new), sum(f.startswith("SET") for f in files), n, size / 1e6, a.out))


if __name__ == "__main__":
    main()
