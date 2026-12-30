# -*- coding: utf-8 -*-
"""匯入：角色的單張圖和身高設定表，或攝影棚的整包空景，變成選角板看得懂的資料。

    python home/seeds.py check  資料夾     只檢查，不動任何東西
    python home/seeds.py import 資料夾     檢查沒有大問題才匯入

空景的資料夾裡面有 cams.json，圖的檔名是「機位_燈光」，由 blender/ 那幾支程式算出來。
角色的資料夾長這樣（檔名中文、英文都認得，規則在 app/rules.js 的 views）：
    people.csv                    身高設定表，Excel 可以直接開
    ACT01_王小姐/  臉錨點.png  頭部錨點.png  全身正面.png  全身側面.png  全身背面.png
                   臉正面.png  臉斜側.png    臉側面.png    表情1.png … 表情4.png
"""
import csv
import filecmp
import io
import json
import os
import re
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # 引擎附的 Python 不會自己找同資料夾的檔案
import config
import core
from store import Store

PICS = (".png", ".jpg", ".jpeg", ".webp")
COLS = {"編號": "id", "名字": "name", "性別": "sex", "年齡": "age", "身高": "height", "髮型": "hair", "特徵": "marks", "穿著": "wear", "備註": "note",
        "肩寬": "shoulder", "骨架": "frame", "腰": "waist", "臀": "hip", "腿長": "legs", "駝背": "stoop"}
BUILD = [b["key"] for b in core.R["build"]]
HAIR = {"短髮": "short", "長髮": "long", "鮑伯頭": "bob", "及肩": "bob", "包頭": "bun", "光頭": "bald", "帽子": "cap", "蒙面": "mask"}


def picture_size(path):
    """只讀檔頭就知道圖多大，不用裝任何影像套件。看不懂的回 (0, 0)。"""
    with open(path, "rb") as f:
        head = f.read(32)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", head[16:24])
        if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            if head[12:16] == b"VP8X":
                return 1 + int.from_bytes(head[24:27], "little"), 1 + int.from_bytes(head[27:30], "little")
            if head[12:16] == b"VP8 ":
                w, h = struct.unpack("<HH", head[26:30])
                return w & 0x3FFF, h & 0x3FFF
            if head[12:16] == b"VP8L":
                b = int.from_bytes(head[21:25], "little")
                return 1 + (b & 0x3FFF), 1 + ((b >> 14) & 0x3FFF)
        if head[:2] == b"\xff\xd8":
            f.seek(2)
            while True:
                m = f.read(2)
                if len(m) < 2 or m[0] != 0xFF:
                    return 0, 0
                while m[1] == 0xFF:
                    m = b"\xff" + f.read(1)
                n = f.read(2)
                if len(n) < 2:
                    return 0, 0
                size = struct.unpack(">H", n)[0]
                if 0xC0 <= m[1] <= 0xCF and m[1] not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">xHH", f.read(5))
                    return w, h
                f.seek(size - 2, 1)
    return 0, 0


def read_table(path):
    """台灣的 Excel 存 CSV 常常是 Big5，不是 UTF-8。兩種都試，不然中文會變亂碼。"""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "cp950"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("people.csv 的文字編碼看不懂，請在 Excel 另存成「CSV UTF-8」")
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        r = {COLS[k.strip()]: (v or "").strip() for k, v in row.items() if k and k.strip() in COLS}
        if r.get("id") or r.get("name"):
            out.append(r)
    return out


def _num(s):
    m = re.search(r"-?\d+(?:\.\d+)?", s or "")
    return float(m.group(0)) if m else None


def person(row):
    """表格的一列 → 選角資料。體型欄位填 -2（少）到 2（多），0 或空白是一般。"""
    h, age = _num(row.get("height")), _num(row.get("age"))
    sex = row.get("sex", "")
    return {"id": row["id"], "name": row.get("name") or row["id"], "sex": "M" if sex in ("男", "M", "m") else "F",
            "age": int(age) if age else None, "height": h, "hair": HAIR.get(row.get("hair", ""), "short" if sex in ("男", "M", "m") else "long"),
            "build": {k: max(-2.0, min(2.0, _num(row.get(k)) or 0.0)) for k in BUILD},
            "marks": row.get("marks", ""), "wear": row.get("wear", ""), "note": row.get("note", ""), "img": {}, "outfits": [], "voice": {}, "local": False}


def which_view(name):
    stem = os.path.splitext(name)[0].lower().replace(" ", "").replace("-", "_")
    for v in core.R["views"]:
        if any(w.lower() in stem for w in v["words"]):
            return v["key"]
    return None


def scan(folder):
    """看資料夾裡有什麼。回傳 (角色清單, 問題清單)；問題分「擋」和「提醒」。"""
    problems, people = [], []
    table = os.path.join(folder, "people.csv")
    rows = read_table(table) if os.path.isfile(table) else []
    if not rows:
        problems.append(("擋", "找不到 people.csv，或裡面沒有角色。"))
    dirs = [d for d in sorted(os.listdir(folder)) if os.path.isdir(os.path.join(folder, d))]
    seen, used = set(), set()
    for i, row in enumerate(rows):
        row["id"] = (row.get("id") or "ACT%02d" % (i + 1)).upper()
        p = person(row)
        tag = "%s %s" % (p["id"], p["name"])
        if not re.match(r"^ACT\d{2}$", p["id"]):
            problems.append(("擋", "%s：編號要像 ACT01。" % tag))
            continue
        if p["id"] in seen:
            problems.append(("擋", "%s：編號重複。" % tag))
            continue
        seen.add(p["id"])
        if not p["height"]:
            problems.append(("擋", "%s：沒有身高。身高是硬設定，不能空著。" % tag))
        elif not 140 <= p["height"] <= 210:
            problems.append(("擋", "%s：身高 %g 公分不像真的，單位要用公分。" % (tag, p["height"])))
        if p["age"] is None:
            problems.append(("提醒", "%s：沒有年齡，年齡感就沒有東西可以對。" % tag))
        elif p["age"] < 18:
            problems.append(("擋", "%s：年齡 %d，種子庫只收成年角色。" % (tag, p["age"])))
        d = next((x for x in dirs if x.upper().startswith(p["id"])), None) or next((x for x in dirs if row.get("name") and row["name"] in x), None)
        p["files"] = {}
        if not d:
            problems.append(("提醒", "%s：沒有圖片資料夾。" % tag))
        else:
            used.add(d)
            for f in sorted(os.listdir(os.path.join(folder, d))):
                if not f.lower().endswith(PICS):
                    continue
                v, full = which_view(f), os.path.join(folder, d, f)
                if not v:
                    problems.append(("提醒", "%s：認不出「%s」是哪個角度，先跳過。" % (tag, f)))
                elif v in p["files"]:
                    problems.append(("提醒", "%s：「%s」和「%s」都像同一個角度，用前面那張。" % (tag, os.path.basename(p["files"][v]), f)))
                else:
                    p["files"][v] = full
                    w, h = picture_size(full)
                    if not w:
                        problems.append(("擋", "%s：「%s」打不開或不是圖片。" % (tag, f)))
                    elif min(w, h) < 512:
                        problems.append(("提醒", "%s：「%s」只有 %d×%d，當參考圖太小，臉會糊。" % (tag, f, w, h)))
            lack = [v["label"] for v in core.R["views"] if v["key"] not in p["files"]]
            if lack:
                problems.append(("提醒", "%s：還缺 %s。" % (tag, "、".join(lack))))
        people.append(p)
    for d in dirs:
        if d not in used:
            problems.append(("提醒", "資料夾「%s」對不到 people.csv 裡的人。" % d))
    return people, problems


def bring_in(store, people):
    """匯入。已經在本地重新選角過的人（local），種子圖不會蓋掉他的圖，只更新文字設定。
    表格裡的編號如果已經給了你手動加的別人，種子換新號碼，不動你加的那位。回傳換過號碼的 [(原本, 現在, 名字)]。"""
    rev, lib = store.library()
    have, moved = {p["id"]: p for p in lib["people"]}, []
    came = {p["seed"]: p for p in lib["people"] if p.get("seed")}          # 上次匯入過的，照表格裡的編號認
    taken = set(have) | {p["id"] for p in people} | set(lib.get("gone") or [])
    for p in people:
        files, was = p.pop("files", {}), have.get(p["id"])
        p["seed"] = p["id"]
        old = came.get(p["seed"]) or (was if was and not was.get("seed") and was["name"] in (p["name"], p["id"]) else None)
        if old:
            p["id"] = old["id"]
        elif was:
            p["id"] = next("ACT%02d" % n for n in range(1, 98) if "ACT%02d" % n not in taken)
            taken.add(p["id"])
        if p["id"] != p["seed"]:
            moved.append((p["seed"], p["id"], p["name"]))
        if old:
            p["img"], p["outfits"], p["voice"], p["local"] = old.get("img", {}), old.get("outfits", []), old.get("voice", {}), old.get("local", False)
            if old.get("said"):                      # 錄音裡實際講的字，丟了的話會拿稿子去對，學歪掉
                p["said"] = old["said"]
            p["wear"] = p.get("wear") or old.get("wear") or ""
        if not p["local"]:
            d = store.path("library", p["id"])
            os.makedirs(d, exist_ok=True)
            for v, src in files.items():
                mid = "%s_%s" % (p["id"], v)
                dst = os.path.join(d, mid + os.path.splitext(src)[1].lower())
                if store.media_path(mid) != dst or not filecmp.cmp(src, dst, shallow=False):       # 一樣的圖就不動，手機才不用全部重抓
                    shutil.copyfile(src, dst)
                    w, h = picture_size(dst)
                    store.add_media(mid, "still", dst, w=w, h=h)
                if p["img"].get(v) in (None, "", mid):         # 你在網頁上換過的那張，不換回種子圖
                    p["img"][v] = mid
        have[p["id"]] = p
    lib["people"] = [have[k] for k in sorted(have)]
    if lib.get("gone"):                              # 拿掉過又匯回來的，號碼還是他的
        lib["gone"] = [k for k in lib["gone"] if k not in have]
    store.save_library(lib, rev)
    return moved


# ------------------------------------------------------------ 攝影棚的空景
PLATE = re.compile(r"^([A-Z]\d?_L\d(?:_x)?)(?:\.\d+)?$")


def plate_list():
    """全部該有哪幾張，跟 app/data.js 的 SD.plateList 一樣：棚裡一種燈光一張；更衣室燈泡亮和不亮各一張，外套還掛著的再各一張。"""
    return ["%s_%s" % (c["id"], k) for c in core.studio()["cams"] for k in (("L2", "L2_x", "L3", "L3_x") if c.get("room") else ("L1", "L2", "L3"))]


def scan_set(folder):
    """整包空景。回傳 ({"A_L1": 檔案}, [其他一起收著的檔案], 問題)。同一張有大小兩種，大的當參考圖，小的收著。"""
    problems, best, rest = [], {}, []
    with open(os.path.join(folder, "cams.json"), encoding="utf-8") as f:
        try:
            ver = json.load(f).get("ver")
        except (ValueError, AttributeError):
            ver = None
    now = core.studio()["ver"]
    if ver != now:
        problems.append(("提醒", "這包空景是照尺寸表第 %s 版算的，現在是第 %s 版。改過的地方，人的位置可能對不準。" % (ver, now)))
    for d, _, names in sorted(os.walk(folder)):
        for f in sorted(names):
            full, (stem, ext) = os.path.join(d, f), os.path.splitext(f)
            m = PLATE.match(stem) if ext.lower() in PICS else None
            if not m or m.group(1) not in plate_list():
                rest.append(full)
                continue
            w, h = picture_size(full)
            if not w:
                problems.append(("擋", "「%s」打不開或不是圖片。" % f))
            elif m.group(1) in best and best[m.group(1)][0] >= w:
                rest.append(full)
            else:
                rest += [best[m.group(1)][1]] if m.group(1) in best else []
                best[m.group(1)] = (w, full)
    lack = [k for k in plate_list() if k not in best]
    if not best:
        problems.append(("擋", "裡面沒有空景圖。檔名要像 A_L1.jpg。"))
    elif lack:
        problems.append(("提醒", "還缺 %s。缺的那幾張先用灰模。" % "、".join(lack)))
    return {k: v[1] for k, v in best.items()}, rest, problems


def bring_in_set(store, plates, rest):
    """空景放進選角板的「場景」。你在網頁上自己換過的那幾張不動，回傳沒換掉的。"""
    sid, kept = core.studio()["id"], []
    d = store.path("library", sid)
    os.makedirs(d, exist_ok=True)
    for src in rest:                                 # 深度圖、前景遮罩、機位資料、小張的：收在旁邊，之後要用
        shutil.copyfile(src, os.path.join(d, os.path.basename(src)))
    for key, src in plates.items():
        mid = "%s_%s" % (sid, key)
        dst = os.path.join(d, mid + os.path.splitext(src)[1].lower())
        if store.media_path(mid) != dst or not filecmp.cmp(src, dst, shallow=False):
            shutil.copyfile(src, dst)
            w, h = picture_size(dst)
            store.add_media(mid, "still", dst, w=w, h=h, view=key)
    rev, lib = store.library()
    lib.setdefault("places", [])
    place = next((p for p in lib["places"] if p.get("id") == sid), None)
    if not place:                                    # 手機還沒存過選角資料
        place = {"id": sid, "name": "小新聞棚", "studio": sid, "note": "", "img": {}}
        lib["places"].insert(0, place)
    img = place.setdefault("img", {})
    for key in plates:
        mid = "%s_%s" % (sid, key)
        if img.get(key) in (None, "", mid) or not store.media_path(img[key]):
            img[key] = mid
        else:
            kept.append(key)
    store.save_library(lib, rev)
    return kept


def main_set(do, folder):
    plates, rest, problems = scan_set(folder)
    print("這包是攝影棚的空景：%d 張空景圖，另外 %d 個檔案（深度圖、遮罩、機位資料）一起收著。" % (len(plates), len(rest)))
    for k, t in problems:
        print("  [%s] %s" % (k, t))
    if any(k == "擋" for k, _ in problems):
        print("\n有問題要先處理，這次沒有匯入任何東西。")
        return 1
    if do == "check":
        print("\n檢查完了，沒有會擋住的問題。")
        return 0
    kept = bring_in_set(Store(config.load().path("data")), plates, rest)
    if kept:
        print("  %s 你在網頁上放過自己的圖，沒有換掉。" % "、".join(kept))
    print("\n匯入好了。原本的檔案沒有動，是複製一份進來。選角板的「場景」看得到。")
    return 0


def main(argv):
    if len(argv) != 2 or argv[0] not in ("check", "import") or not os.path.isdir(argv[1]):
        print(__doc__)
        return 2
    if os.path.isfile(os.path.join(argv[1], "cams.json")):
        return main_set(argv[0], argv[1])
    people, problems = scan(argv[1])
    stop = [t for k, t in problems if k == "擋"]
    print("讀到 %d 位角色，圖片 %d 張。" % (len(people), sum(len(p["files"]) for p in people)))
    for k, t in problems:
        print("  [%s] %s" % (k, t))
    if stop:
        print("\n有 %d 個問題要先處理，這次沒有匯入任何東西。" % len(stop))
        return 1
    if argv[0] == "check":
        print("\n檢查完了，沒有會擋住的問題。要匯入就把 check 換成 import。")
        return 0
    for was, new, name in bring_in(Store(config.load().path("data")), people):
        print("  %s 已經有別人在用，%s 改成 %s。" % (was, name, new))
    print("\n匯入好了。原本的檔案沒有動，是複製一份進來。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
