# -*- coding: utf-8 -*-
"""匯入：角色的單張圖和身高設定表，或場景的整包空景，變成選角板看得懂的資料。

    python home/seeds.py check  資料夾     只檢查，不動任何東西
    python home/seeds.py import 資料夾     檢查沒有大問題才匯入
後面可以再寫同一批一起拖的其他包：不會匯入它們，只是同一個場景拆成兩包的時候，那一包有的不算缺。

空景的資料夾裡面有 cams.json（寫著是哪個場景），圖的檔名是「機位_燈光」，由 blender/ 那幾支程式算出來。好幾包放在同一個資料夾裡也可以。
角色的資料夾長這樣（檔名中文、英文都認得，規則在 app/rules.js 的 views）：
    people.csv                    身高設定表，Excel 可以直接開
    ACT01_王小姐/  臉錨點.png  頭部錨點.png  全身正面.png  全身側面.png  全身背面.png
                   臉正面.png  臉斜側.png    臉側面.png    平靜.png 微笑.png 驚訝.png 說話.png
    服裝庫/  服裝.csv（圖檔、名稱、性別、說明）和衣服的圖。可以沒有
    英文對照.csv                  中文、英文兩欄，提示詞裡這幾句照這份翻，不經過副導。可以沒有

後來要補、要改的，不用整包重給：旁邊多放一張 people_什麼.csv 或 服裝庫/服裝_什麼.csv，只寫代號（或檔名）和要改的那幾格，空著的照舊。
新來的人也寫在 people_什麼.csv，連同他的圖片資料夾一起放進來，就接在最後面。
補的這些另外包一包也行，不用跟原本的放在一起：沒有 people.csv 的，就疊在選角板已經有的人上面，只動這包寫到的那幾格。先後順序不影響。
只補聲音、或只補背景和個性的也一樣：資料夾裡放 F001.wav 這樣的檔，或一張 people_什麼.csv，直接拖。圖和數字不會動。

角色也可以用英文代號認（表格第一欄 slug，資料夾同名），這樣表格的順序換了、中間插了人，也還是同一位。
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
import time
import wave
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # 引擎附的 Python 不會自己找同資料夾的檔案
import config
import core
from store import Store

PICS = (".png", ".jpg", ".jpeg", ".webp")
COLS = {"編號": "id", "slug": "slug", "代號": "slug", "名字": "name", "名稱": "name", "別名": "alias", "背景和個性": "story", "背景": "story", "想要怎樣的聲音": "wish", "性別": "sex", "年齡": "age", "身高": "height", "身高cm": "height", "髮型": "hair",
        "特徵": "marks", "招牌特徵": "marks", "不能變的": "keep", "不可變動事項": "keep", "穿著": "wear", "衣服": "dress", "備註": "note", "身材定案": "done",
        "身材類型": "body", **{b["label"]: b["key"] for b in core.R["build"]}}
HAIR = {"短髮": "short", "長髮": "long", "鮑伯頭": "bob", "及肩": "mid", "包頭": "bun", "馬尾": "tail", "雙馬尾": "tails", "麻花辮": "braid", "光頭": "bald", "禿頭": "thin", "帽子": "cap", "蒙面": "mask"}
# 沒有「髮型」那一欄，就從特徵裡找。前面的先認：雙馬尾也有「馬尾」兩個字
LOOKS = [("mask", "頭套|蒙面|面罩"), ("thin", "禿"), ("bald", "光頭"), ("tails", "雙(?:低|高)?(?:短|長)?馬尾|(?:雙|兩條)(?:麻花)?辮"), ("braid", "麻花辮|辮子"), ("tail", "馬尾"), ("bun", "包頭|盤髮|髮髻"),
         ("bob", "鮑伯|鮑勃"), ("mid", "及肩|肩長|齊肩"), ("long", "長(?:直|黑|捲|粉紅|粉|棕|金)*髮|髮[^，；]{0,3}長|長[^，；、]{0,4}髮"), ("short", "短髮|平頭|寸頭"), ("cap", "帽")]
TENS = "一二三四五六七八九"
LATER = r"people_.+\.csv$"                                    # 後來補的表
BARS = tuple(b["key"] for b in core.R["build"])
PLAIN = "照表格"                                             # 「身材定案」那一欄這樣寫：數字定死了，可是全身照還是雲端那種一般身材。出圖之前會先把照片推成表格寫的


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


def sheet(path):
    """讀一張 CSV。台灣的 Excel 存 CSV 常常是 Big5，不是 UTF-8。兩種都試，不然中文會變亂碼。"""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "cp950"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("%s 的文字編碼看不懂，請在 Excel 另存成「CSV UTF-8」" % os.path.basename(path))
    return [{(k or "").strip(): (v if isinstance(v, str) else "") for k, v in row.items()} for row in csv.DictReader(io.StringIO(text))]


def read_table(path):
    """角色的表格。只留認得的欄位。"""
    out = []
    for row in sheet(path):
        r = {COLS[k.strip()]: (v or "").strip() for k, v in row.items() if k and k.strip() in COLS}
        if r.get("id") or r.get("name") or r.get("slug"):
            out.append(r)
    return out


def _num(s):
    m = re.search(r"-?\d+(?:\.\d+)?", s or "")
    return float(m.group(0)) if m else None


def years(s):
    """年齡 → 數字。寫成字的也看得懂：三十幾歲後段是 37、二十歲出頭是 22。回傳 (幾歲, 是不是我猜的)。只寫「成年」就猜不出來。"""
    s = (s or "").strip()
    n = _num(s)
    if n:
        two = re.search(r"(\d+)\D{1,3}(\d+)", s)            # 28~32 這種取中間
        return (round((int(two.group(1)) + int(two.group(2))) / 2), True) if two else (int(n), False)
    m = re.search(r"(快)?([%s])?十([%s])?" % (TENS, TENS), s)
    if not m:
        return None, False
    ten = (TENS.index(m.group(2)) + 1) * 10 if m.group(2) else 10
    if m.group(1):
        return ten - 1, True
    if m.group(3):
        return ten + TENS.index(m.group(3)) + 1, False
    add = next((k for k, words in ((6, "中後"), (3, "中前|前中"), (7, "後半|後段|尾|末"), (2, "出頭|初|前半|前段"), (5, "中段|中間|幾|多")) if re.search(words, s)), 0)
    return ten + add, bool(add)


def looks(text):
    """從特徵裡找髮型。回傳 (髮型, 認不認得出來)。"""
    return next(((k, True) for k, words in LOOKS if re.search(words, text or "")), (None, False))


def hints(row, name):
    """看得出髮型的那幾格：特徵、名字、別名。"""
    return "，".join([row.get("marks") or "", name, row.get("alias") or ""])


def rows_of(lib):
    """選角板上已經有的人 → 表格的一列一列，寫的是上次匯入時表格寫的。補充包（沒有 people.csv）疊在這上面，沒寫到的格子才不會變。"""
    label, ward, out = {v: k for k, v in HAIR.items()}, {w["id"] for w in lib.get("wardrobe") or []}, []
    for p in lib["people"]:
        t = p.get("table")
        if not t or not p.get("seed"):                       # 他在網頁上自己加的，不是表格來的
            continue
        plain = any(x == {} for x in (p.get("shots") or {}).values())
        out.append({**{k: str(t.get(k) or "") for k in ("alias", "story", "wish", "age", "height", "marks", "keep", "wear", "note")}, **{k: "%g" % v for k, v in (t.get("build") or {}).items()},
                    "slug": p["seed"], "id": p["seed"].upper() if re.match(r"^ACT\d{2}$", p["seed"], re.I) else p["id"], "name": t.get("name") or t.get("alias") or p["name"], "sex": "男" if t.get("sex") == "M" else "女",
                    "cells": t.get("cells") or {}, "hair": label.get(t.get("hair"), ""), "dress": t["dress"] if t.get("dress") in ward else t.get("lack") or "", "done": (PLAIN if plain else "是") if t.get("done") else "", "had": p["name"]})
    return out


def fresh(cells, said):
    """同一張表又匯入一次：只算這次跟上次寫的不一樣的格子。不然單獨再拖一次原本那包，後來的補充包定好的身材、特徵會被蓋回去。
    said 是上次那張表每一格的記號，沒有就是第一次看到，整列都算。回傳 (要算的格子, 這次每一格的記號)。"""
    marks = {k: "%08x" % zlib.crc32(v.encode("utf-8")) for k, v in cells.items() if v}
    new = {k for k in cells if said is None or marks.get(k) != said.get(k)}
    if any(COLS.get(k, k) == "body" for k in new):            # 換了一種身材類型，同一列的那幾條數字也要重看
        new |= {k for k in cells if COLS.get(k, k) in BARS}
    return {k: v for k, v in cells.items() if k in new}, marks


def again(row, now, name):
    """people.csv 的一列，疊在這個人選角板上現在的樣子上面（now，沒有就是新來的）。以前的程式匯入的沒有記號，不知道哪格改過：空白的就當沒寫。"""
    own = ("id", "slug", "numbered")
    now = {k: v for k, v in (now or {}).items() if k != "had"}
    said = (now.get("cells") or {}).get(name)
    new, marks = fresh({k: v for k, v in row.items() if k not in own}, said)
    if now and said is None:
        new = {k: v for k, v in new.items() if v}
    return {**now, **new, **{k: row.get(k) or "" for k in own}, "cells": {**(now.get("cells") or {}), name: marks}}


def figure(row, who):
    """表格上的身材：每一條填 -2（少）到 2（多），0 或空白是一般。「身材類型」先給一組，有填數字的那幾條照數字。"""
    kind = next((b["build"] for b in core.R["bodies"] if b["sex"] == who["sex"] and row.get("body") in (b["key"], b["label"])), {})
    given = {b["key"]: _num(row.get(b["key"])) for b in core.build_of(who)}
    return {k: max(-2.0, min(2.0, v if v is not None else kind.get(k, 0.0))) for k, v in given.items()}


def person(row):
    """表格的一列 → 選角資料。"""
    man = row.get("sex", "") in ("男", "M", "m")
    who = {"id": row["id"], "name": row.get("name") or row["id"], "sex": "M" if man else "F"}
    return {**who, "alias": row.get("alias", ""), "story": row.get("story", ""), "wish": row.get("wish", ""), "age": years(row.get("age"))[0], "height": _num(row.get("height")),
            "hair": HAIR.get(row.get("hair", "")) or looks(hints(row, who["name"]))[0] or ("short" if man else "long"),
            "build": figure(row, who),
            "marks": row.get("marks", ""), "keep": row.get("keep", ""), "wear": row.get("wear", ""), "dress": row.get("dress", ""), "note": row.get("note", ""), "img": {}, "outfits": [], "voice": {}, "local": False,
            "done": row.get("done", "") in ("是", "定案", "y", "Y", "yes", "1", "v", "V", PLAIN), "stock": row.get("done") == PLAIN}


def which_view(name):
    stem = os.path.splitext(name)[0].lower().replace(" ", "").replace("-", "_")
    for v in core.R["views"]:
        if any(w.lower() in stem for w in v["words"]):
            return v["key"]
    return None


def roots(folder):
    """表格就在這個資料夾，或在下一層。分成好幾包、一包一個資料夾解開的也行，全部算在一起：有 people.csv 的在前面，只有 people_什麼.csv 的補充包在後面。"""
    has = lambda d, word: any(re.match(word, f, re.I) for f in os.listdir(d))                # noqa: E731
    if os.path.isfile(os.path.join(folder, "people.csv")):
        return [folder]
    subs = [d for d in (os.path.join(folder, x) for x in sorted(os.listdir(folder))) if os.path.isdir(d)]
    main, own = [d for d in subs if os.path.isfile(os.path.join(d, "people.csv"))], [folder] if has(folder, LATER) else []
    return main + own + [d for d in subs if d not in main and (main or not own) and has(d, LATER)] or [folder]


def folder_of(row, dirs):
    """這個人的圖在哪個資料夾：英文代號同名最準，再來是編號開頭，最後才看名字。"""
    slug, no, name = (row.get("slug") or "").lower(), row["id"], row.get("name")
    return next((d for d in dirs if slug and d.lower() == slug), None) or next((d for d in dirs if d.upper().startswith(no)), None) or next((d for d in dirs if name and name in d), None)


def scan(folder, had=()):
    """看資料夾裡有什麼。回傳 (角色清單, 問題清單)；問題分「擋」和「提醒」。
    had 是選角板上已經有的人（rows_of）。沒有 people.csv 的補充包疊在他們上面，只回傳這包寫到的、帶了圖的，和新來的。"""
    problems, people, guess, small, bare, moved, ageless, alone, tiny, short = [], [], [], [], [], [], [], [], [], {}
    packs = roots(folder)
    table = os.path.join(packs[0], "people.csv")
    main, on = os.path.isfile(table), {r["slug"].lower(): r for r in had}
    rows = read_table(table) if main else [dict(r) for r in had]
    where = "選角板上" if any(r.get("had") for r in rows) else " people.csv 裡"
    if not rows:
        extra = any(re.match(LATER, f, re.I) for r in packs for f in os.listdir(r))
        problems.append(("擋", "這是補充包，要疊在原本那包角色上面，可是選角板上還沒有人。跟原本那包一起拖進來就好。" if extra else "找不到 people.csv，或裡面沒有角色。"))
    dirs = {d: os.path.join(r, d) for r in packs for d in sorted(os.listdir(r)) if os.path.isdir(os.path.join(r, d)) and d.lower() not in WARD + VOICE and os.path.join(r, d) not in packs}
    seen, used = set(), set()
    for i, row in enumerate(rows):
        row["numbered"], row["id"] = bool(row.get("id")), (row.get("id") or "ACT%02d" % (i + 1)).upper()
    if main:
        rows = [again(r, on.get((r["slug"] if r.get("slug") else r["id"]).lower()), "people.csv") for r in rows]
    later = [(f, read_table(os.path.join(r, f))) for r in packs for f in sorted(os.listdir(r)) if rows and re.match(LATER, f, re.I)]
    lone = []
    for f, extra in sorted(later, key=lambda x: not any(r.get("sex") for r in x[1])):          # 後來補的表：只寫代號或編號，和要改的那幾格；有帶圖的新代號是新來的人。寫了性別的是新人的表，先讀，不然檔名排在前面的「備註」對不到他
        for more in extra:
            keys = ("slug",) if more.get("slug") and any(r.get("slug") for r in rows) else ("slug", "id", "name")          # 有代號的只認代號：流水號、名字可能跟別人一樣
            find = lambda l: next((r for k in keys for r in l if more.get(k) and more[k].lower() in {(r.get(x) or "").lower() for x in ((k, "had") if k == "name" else (k,))}), None)          # noqa: E731
            row, old = find(rows), find(had) if main else None
            if not row and old:                               # 人不在這份 people.csv，是之前別的包帶進來的
                row = {**{k: v for k, v in old.items() if k != "had"}, "numbered": True}
                rows.append(row)
            new, marks = fresh({k: v for k, v in more.items() if v and k not in ("id", "slug")}, ((row or {}).get("cells") or {}).get(f))
            if row:
                if new.get("body"):                           # 這次換了一種身材類型：前面的表寫的那幾條數字就不算了
                    row.update({k: "" for k in BARS})
                row.update(new, hit=True, news=row.get("news") or bool(new), cells={**(row.get("cells") or {}), f: marks})
            elif more.get("slug") and more.get("name") and any(d.lower() == more["slug"].lower() for d in dirs):
                used_no = {r["id"] for r in rows}
                rows.append({**more, "cells": {f: marks}, "numbered": bool(more.get("id")), "id": (more.get("id") or next("ACT%02d" % n for n in range(len(rows) + 1, 100) if "ACT%02d" % n not in used_no)).upper()})
            elif more.get("slug") and more.get("name") and more.get("sex") and where == "選角板上":
                lone.append(more["name"])
            else:
                problems.append(("提醒", "「%s」寫的「%s」對不到%s的人，這一列先跳過。" % (f, more.get("slug") or more.get("id") or more.get("name"), where)))
    if lone:
        problems.append(("提醒", "這幾位是新來的，可是這一包沒有他們的照片，先跳過：%s。放照片的那一包也要拖。" % "、".join(dict.fromkeys(lone))))
    said, turn = voices(packs), {"F": 0, "M": 0}
    rows = [r for r in rows if not r.get("had") or r.get("hit") or folder_of(r, dirs) or {(r.get(k) or "").lower() for k in ("had", "id", "slug")} & set(said)]
    for row in rows:
        numbered, p = row["numbered"], person(row)
        p["seed"], p["numbered"], p["cells"], p["news"] = row.get("slug") or p["id"], numbered, row.get("cells") or {}, bool(row.get("news"))
        tag = "%s %s" % (p["id"], p["name"])
        if not re.match(r"^ACT\d{2}$", p["id"]):
            problems.append(("擋", "%s：編號要像 ACT01。" % tag))
            continue
        if p["id"] in seen or p["seed"] in seen:
            problems.append(("擋", "%s：編號重複。" % tag))
            continue
        seen |= {p["id"], p["seed"]}
        turn[p["sex"]] += 1
        now = on.get(p["seed"].lower()) if main else None
        if now and now["done"] and p["build"] != person(now)["build"]:
            moved.append(now["had"])
        code = row["had"] if row.get("had") else p["name"] if core.CODE.match(p["name"]) else "%s%03d" % (p["sex"], turn[p["sex"]])          # 匯入會給他的流水號，跟 bring_in 一樣算
        if not p["height"]:
            problems.append(("擋", "%s：沒有身高。身高是硬設定，不能空著。" % tag))
        elif not 140 <= p["height"] <= 210:
            problems.append(("擋", "%s：身高 %g 公分不像真的，單位要用公分。" % (tag, p["height"])))
        if p["age"] is None and row.get("had"):
            pass                                              # 早就在選角板上的人，缺什麼上次講過了
        elif p["age"] is None:
            ageless.append(p["name"])
        elif p["age"] < 18:
            problems.append(("擋", "%s：年齡 %d，種子庫只收成年角色。" % (tag, p["age"])))
        elif years(row.get("age"))[1]:
            guess.append("%s %d" % (p["name"], p["age"]))
        if not row.get("had") and not HAIR.get(row.get("hair", "")) and not looks(hints(row, p["name"]))[1]:
            bare.append(p["name"])
        mine = [said.pop(k.lower()) for k in dict.fromkeys((code, p["id"], p["seed"])) if k.lower() in said]
        p["sound"] = mine[0] if mine else ""
        if len(mine) > 1:
            problems.append(("提醒", "%s：有兩個聲音，「%s」沒有用。" % (tag, os.path.basename(mine[1]))))
        if p["sound"] and not seconds(p["sound"]):
            problems.append(("提醒", "%s：聲音「%s」打不開，先跳過。要存成一般的 wav。" % (tag, os.path.basename(p["sound"]))))
            p["sound"] = ""
        d = folder_of(row, dirs)
        p["files"] = {}
        if not d:
            if not row.get("had"):
                alone.append(p["name"])
        else:
            used.add(d)
            for f in sorted(os.listdir(dirs[d])):
                if not f.lower().endswith(PICS):
                    continue
                v, full = which_view(f), os.path.join(dirs[d], f)
                if not v and re.search("outfit|服裝|衣服", f.lower()):
                    problems.append(("提醒", "%s：「%s」是整張的服裝圖，不當臉也不當身材用，先跳過。拆成一件一張放進「服裝庫」資料夾就會收。" % (tag, f)))
                elif not v:
                    problems.append(("提醒", "%s：認不出「%s」是哪個角度，先跳過。" % (tag, f)))
                elif v in p["files"]:
                    problems.append(("提醒", "%s：「%s」和「%s」都像同一個角度，用前面那張。" % (tag, os.path.basename(p["files"][v]), f)))
                else:
                    p["files"][v] = full
                    w, h = picture_size(full)
                    if not w:
                        problems.append(("擋", "%s：「%s」打不開或不是圖片。" % (tag, f)))
                    elif min(w, h) < 512:
                        small.append((p["name"], v, w, h))
            lack = [v["label"] for v in core.R["views"] if v["key"] not in p["files"] and not v.get("look")]
            if lack and not row.get("had"):
                short.setdefault("、".join(lack), []).append(p["name"])
            big = [s for s in small if s[0] == p["name"] and s[1].startswith("anchor_")]
            if big and len(big) == sum(1 for v in p["files"] if v.startswith("anchor_")):
                tiny.append((p["name"], *big[0][2:]))
        people.append(p)
    names = lambda l: "、".join(l) + ("（%d 位）" % len(l) if len(l) > 3 else "")          # noqa: E731  一行講一件事，不要一個人一行洗版
    if alone:
        problems.append(("提醒", "沒有圖片資料夾：%s。" % names(alone)))
    for lack, who in short.items():
        problems.append(("提醒", "還缺%s：%s。" % (lack, names(who))))
    if tiny:
        least = min(tiny, key=lambda x: x[1] * x[2])
        problems.append(("提醒", "認臉的那張太小（最小的 %d×%d），出來的臉會糊：%s。有大張的請換上；沒有的話，匯入之後在選角板的「頭部錨點」請機器照這張出大的，挑像的用。" % (*least[1:], names([x[0] for x in tiny]))))
    if ageless:
        problems.append(("提醒", "沒有年齡，年齡感就沒有東西可以對：%s。" % names(ageless)))
    rest = [s for s in small if not s[1].startswith("anchor_")]
    if rest:
        who = list(dict.fromkeys(s[0] for s in rest))
        problems.append(("提醒", "%s：有 %d 張單張短邊不到 512（最小 %d×%d）。給人看沒問題，當參考圖太小，臉會糊；出圖會先看錨點那張大的。" % ("、".join(who) if len(who) < 4 else "%d 位" % len(who), len(rest), *min(((s[2], s[3]) for s in rest), key=lambda x: x[0] * x[1]))))
    if moved:                                                 # 只有這一句要他當場決定，放最上面
        problems.insert(0, ("提醒", "這包的表格會改掉 %d 位已經定好的身材：%s。不是要改身材的話，先不要匯入。" % (len(moved), "、".join(moved[:8]) + ("⋯⋯" if len(moved) > 8 else ""))))
    if guess:
        problems.append(("提醒", "年齡寫的是字，先當成：%s。不對的在選角板改。" % "、".join(guess)))
    if bare:
        problems.append(("提醒", "看不出髮型，先照性別給一種：%s。可以在表格加「髮型」一欄，或在選角板改。" % "、".join(bare)))
    for f in said.values():
        problems.append(("提醒", "聲音「%s」對不到%s的人，先跳過。檔名前面要是流水號、編號或代號，例如 F001.wav。" % (os.path.basename(f), where)))
    for d in dirs:
        if d not in used:
            problems.append(("提醒", "資料夾「%s」對不到%s的人。" % (d, where)))
    return people, list(dict.fromkeys(problems))


WARD = ("服裝庫", "服裝", "wardrobe")
VOICE = ("聲音", "voice", "voices")


def seconds(path):
    """這段聲音幾秒。打不開就是 0。"""
    try:
        with wave.open(path) as w:
            return round(w.getnframes() / w.getframerate(), 2)
    except (wave.Error, EOFError, OSError, ZeroDivisionError):
        return 0


def owner_of(f):
    """聲音檔名 → 是誰。前面是流水號（F001）或編號（ACT01），後面寫什麼都可以，像「F001_王小姐.wav」；都不是的，整個檔名就是代號。"""
    stem = os.path.splitext(os.path.basename(f))[0]
    m = re.match(r"(ACT\d\d|[FM]\d{3})(?![0-9A-Za-z])", stem, re.I)
    return (m.group(1) if m else stem).lower()


def voices(packs):
    """「聲音」資料夾：每人一段 wav，檔名是流水號、編號或代號，講的是選角板「講話」那一句。唸別句的，旁邊放一個同名的 .txt 寫那句。都是機器編的（非商用）。回傳 {小寫的流水號、編號或代號: 完整路徑}。"""
    return {owner_of(f): os.path.join(r, d, f) for r in reversed(packs) for d in os.listdir(r) if d.lower() in VOICE and os.path.isdir(os.path.join(r, d))
            for f in sorted(os.listdir(os.path.join(r, d))) if f.lower().endswith(".wav")}


def bare(f):
    """圖檔名不要副檔名。表格有沒有寫 .png 都認得。"""
    return os.path.splitext(f)[0] if f.lower().endswith(PICS) else f


def scan_clothes(folder, ward=()):
    """服裝庫：一件一張圖，只有衣服、沒有臉。旁邊的「服裝.csv」寫每張叫什麼、男裝還是女裝、長什麼樣子、哪一類（制服、女僕裝）。沒有表格就用檔名當名字。
    圖上那個人不是一般身材的，表格也要寫，欄位跟角色的一樣（身材類型，或一條一條填）：機器的身材是照圖抄的，換到別人身上之前會先推，胖的沒寫會胖兩次。
    ward 是服裝庫已經有的。補充包的表格可以只改舊的那幾套，不用再附一次圖。"""
    files = [os.path.join(r, x, f) for r in roots(folder) for x in sorted(os.listdir(r)) if x.lower() in WARD and os.path.isdir(os.path.join(r, x)) for f in sorted(os.listdir(os.path.join(r, x)))]
    if not files:
        return [], []
    out, problems, rows, cells, mine = [], [], {}, {}, {w["seed"]: w.get("table") or {} for w in ward if w.get("seed")}
    for f in files:
        for r in sheet(f) if f.lower().endswith(".csv") else []:
            k, name = bare((r.get("圖檔") or "").strip()), os.path.basename(f)
            new, marks = fresh({c: v.strip() for c, v in r.items() if c and c != "圖檔" and v and v.strip()}, ((mine.get(k) or {}).get("cells") or {}).get(name))
            rows[k] = {**rows.get(k, {}), **new, "圖檔": r.get("圖檔") or ""}          # 後來補的表，只寫要改的那幾格就好
            cells.setdefault(k, {})[name] = marks

    def suit(k, file):
        """這次表格寫的；沒寫的照上次匯入的，連上次都沒有就用檔名當名字。"""
        r, was = rows.get(k) or {}, mine.get(k) or {}
        sex = {"男": "M", "女": "F"}.get(r.get("性別")) or was.get("sex") or ""
        body = {COLS[c]: v for c, v in r.items() if COLS.get(c) == "body" or COLS.get(c) in BARS}
        full = figure(body, {"sex": sex or "F"})
        build = {**(was.get("build") or {}), **(full if "body" in body else {b: full[b] for b in body if b in full})}
        return {"seed": k, "file": file, "sex": sex, "build": {b: v for b, v in build.items() if v}, "cells": cells.get(k) or {},
                **{to: r.get(c) or was.get(to) or "" for c, to in (("名稱", "name"), ("說明", "text"), ("原本誰穿", "from"), ("分類", "group"))}}
    turn = {k: i for i, k in enumerate(rows)}                 # 照表格的順序排，表格沒寫的排最後
    pics = {os.path.basename(f): f for f in files if f.lower().endswith(PICS)}
    for f, full in sorted(pics.items(), key=lambda x: (turn.get(bare(x[0]), len(turn)), x[0])):
        w, h = picture_size(full)
        if not w:
            problems.append(("擋", "服裝庫的「%s」打不開或不是圖片。" % f))
            continue
        c = suit(bare(f), full)
        out.append({**c, "name": c["name"] or bare(f)})
    drawn = {c["seed"] for c in out}
    out += [suit(k, "") for k, r in rows.items() if k in mine and k not in drawn and len(r) > 1]          # 服裝庫早就有的那幾套，這包只改字，沒有附圖
    lost = [r["圖檔"].strip() for k, r in rows.items() if k and r.get("名稱") and k not in drawn and k not in mine]
    if lost:
        problems.append(("提醒", "服裝庫的表格寫了、但是沒有圖：%s。" % "、".join(lost)))
    return out, problems


def dictionary(folder):
    """英文對照.csv → {中文: 英文}。後來補的包另外帶一份「英文對照_什麼.csv」，全部都讀，才不會把原本那份蓋掉。"""
    files = sorted((os.path.join(r, f) for r in roots(folder) for f in os.listdir(r) if f.startswith("英文對照") and f.lower().endswith(".csv")), key=lambda p: os.path.splitext(p)[0])
    return {r["中文"].strip(): r["英文"].strip() for f in files for r in sheet(f) if (r.get("中文") or "").strip() and (r.get("英文") or "").strip()}


TEXT = ("name", "alias", "story", "wish", "sex", "age", "height", "hair", "marks", "keep", "wear", "dress", "note")


BODIES = ("view_front", "view_side", "view_back")


def settle(p):
    """身材要變之前，先記下手上的照片是什麼身材（shots），出圖的時候才知道從哪裡推起（prompt.theirs）。跟 app/boards/people.js 的 settle 一樣。"""
    had, pics = p.get("shots") or {}, [(p.get("img") or {}).get(k) for k in BODIES] + [o.get("id") for o in p.get("outfits") or []]
    p["shots"] = {i: had.get(i, dict(p.get("build") or {})) for i in pics if i}


def merge(old, now, base):
    """再匯入一次的時候，表格跟網頁誰說了算：表格這次改過的才照表格，沒改過的留你在網頁上調的。base 是上次匯入時表格寫的。"""
    for k in TEXT:
        if now.get(k) not in ("", None) and now[k] != (base or {}).get(k):
            old[k] = now[k]
    was = (base or {}).get("build") or {}
    build = {**(old.get("build") or {}), **{k: v for k, v in now["build"].items() if v != was.get(k, 0)}}
    if old.get("local") and build != old.get("build"):
        settle(old)
    old["build"] = build
    if now["done"] != bool((base or {}).get("done")):
        old["local"] = now["done"]
    return old


def copy_in(store, src, owner, mid):
    """圖複製進素材庫。一樣的圖就不動，手機才不用全部重抓。"""
    d = store.path("library", owner)
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, mid + os.path.splitext(src)[1].lower())
    if store.media_path(mid) != dst or not filecmp.cmp(src, dst, shallow=False):
        shutil.copyfile(src, dst)
        w, h = picture_size(dst)
        store.add_media(mid, "still", dst, w=w, h=h)
    return mid


def had_voice(store, src, owner):
    """這段聲音以前匯入過的話，是哪個號碼。回傳 (號碼或空的, 旁邊那個 .txt 寫的話)。"""
    said, note = "", os.path.splitext(src)[0] + ".txt"
    if os.path.isfile(note):
        with open(note, encoding="utf-8-sig", errors="replace") as f:
            said = " ".join(f.read().split())[:300]
    for m in store.media(owner + "_M", "voice"):
        f = store.media_path(m["id"])
        if f and filecmp.cmp(src, f, shallow=False) and (m.get("said") or "") == said:
            return m["id"], said
    return "", said


def copy_voice(store, src, owner):
    """聲音複製進他的資料夾，記成機器編的那一種。同一段匯入過就用原本那個號碼；換了一段一定給新號碼，手機才不會一直放舊的。"""
    was, said = had_voice(store, src, owner)
    if was:
        return was
    mid = store.next_media(owner, "M")
    dst = store.path("library", owner, mid + ".wav")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    store.add_media(mid, "voice", dst, type="audio/wav", size=os.path.getsize(dst), dur=seconds(dst), nc=True, **({"said": said} if said else {}))
    return mid


def bring_in_clothes(store, lib, clothes):
    """衣服放進服裝庫。你在網頁上改過的名字、說明、換過的圖不動。回傳 {檔名或名稱: 號碼}，表格的「衣服」那一欄照這個對。"""
    ward = lib.setdefault("wardrobe", []) if clothes else lib.get("wardrobe") or []
    came, top = {w["seed"]: w for w in ward if w.get("seed")}, max([0] + [int(i[1:]) for i in [w["id"] for w in ward] + list(lib.get("gone") or []) if re.match(r"^W\d+$", i)])
    for c in clothes:
        now, w = {**{k: c.get(k) or "" for k in ("name", "text", "sex", "from", "group")}, **({"build": c["build"]} if c.get("build") else {})}, came.get(c["seed"])
        if not w:
            top += 1
            w = {"id": "W%02d" % top, "seed": c["seed"], "img": "", **now}
            ward.append(w)
        for k, v in now.items():
            if v and v != (w.get("table") or {}).get(k):
                w[k] = v
        marks = {**((w.get("table") or {}).get("cells") or {}), **(c.get("cells") or {})}
        w["table"], mid = {**now, **({"cells": marks} if marks else {})}, w["id"] + "_pic"
        if c["file"]:
            copy_in(store, c["file"], w["id"], mid)
            w["img"] = w.get("img") or mid
    return {key: w["id"] for w in ward for key in (w["name"], w.get("seed"), w["id"]) if key}


def code_for(p, want, people, gone):
    """他的流水號。要的那個有別人在用，或以前是別人的（拿掉過，劇本裡可能還寫著），就給下一號。"""
    used, gone = {x["name"] for x in people if x["id"] != p["id"] and x.get("name")}, set(gone or [])
    if want not in used and (want not in gone or p["id"] in gone):
        return want
    return "%s%03d" % (p["sex"], 1 + max(int(n[1:]) for n in used | gone | {want} if core.CODE.match(n) and n[0] == p["sex"]))


def bring_in(store, people, clothes=(), words=None, lost=None):
    """匯入。身材已經定案的人（local），種子圖不會蓋掉他的圖，只更新文字設定。
    名字改成流水號，女生 F001 起、男生 M001 起，照表格的順序；表上原本的名字變成別名。表上已經寫號碼的照它，你在網頁上取過名字的不動。
    表格裡的編號如果已經給了你手動加的別人，種子換新號碼，不動你加的那位。回傳換過號碼的 [(原本, 現在, 名字)]。
    lost 有給，表格的「衣服」寫了、服裝庫卻沒有的，記在裡面 [(名字, 寫了什麼)]。"""
    rev, lib = store.library()
    have, moved, turn = {p["id"]: p for p in lib["people"]}, [], {"F": 0, "M": 0}
    came = {p["seed"]: p for p in lib["people"] if p.get("seed")}          # 上次匯入過的，照表格裡的代號或編號認
    taken = set(have) | {p["id"] for p in people} | set(lib.get("gone") or [])
    ward = bring_in_clothes(store, lib, clothes)
    if words:
        lib["words"] = {**(lib.get("words") or {}), **words}
    for p in lib["people"]:                          # 上次匯入的時候衣服那包還沒進來，現在有了：穿上。他自己挑了別套的不動
        had = p.get("table") or {}
        got = had.get("lack") and (ward.get(had["lack"]) or ward.get(bare(had["lack"])))
        if got:
            had.pop("lack")
            p["dress"], had["dress"] = p.get("dress") or got, got
    for p in people:
        files, numbered, done, stock, no, sound = p.pop("files", {}), p.pop("numbered", True), p.pop("done", False), p.pop("stock", False), p["id"], p.pop("sound", "")
        marks = p.pop("cells", {})
        p.pop("news", None)
        was, seed = have.get(no), p.get("seed") or no
        said = p.get("dress") or ""
        p["dress"] = ward.get(said) or ward.get(bare(said)) or ""
        lack = "" if p["dress"] else said
        if lack and lost is not None:
            lost.append((p["name"], said))
        turn[p["sex"]] += 1
        plain = "" if core.CODE.match(p["name"]) else p["name"]
        want = "%s%03d" % (p["sex"], turn[p["sex"]]) if plain else p["name"]
        p["name"], p["alias"] = want if not plain else "", p.get("alias") or ("" if plain == no else plain)
        now = {**{k: p.get(k) for k in TEXT}, "build": dict(p["build"]), "done": done, **({"lack": lack} if lack else {})}
        old = came.get(seed) or (was if was and not was.get("seed") and was["name"] in (plain or want, no) else None)
        if old:
            named = old["name"]
            p = merge(old, now, old.get("table"))
            if not core.CODE.match(named) and named in (plain, no):      # 已經有號碼的、你在網頁上取過名字的，都不動
                p["name"] = code_for(p, want, have.values(), lib.get("gone"))
            elif p["name"] != named:                                     # 表上這次寫了新的號碼
                p["name"] = code_for(p, p["name"], have.values(), lib.get("gone"))
        elif was:
            p["id"] = next("ACT%02d" % n for n in range(1, 98) if "ACT%02d" % n not in taken)
            taken.add(p["id"])
        if not old:
            p["name"] = code_for(p, want, have.values(), lib.get("gone"))
        if numbered and p["id"] != no:
            moved.append((no, p["id"], p["alias"] or p["name"]))
        if not plain and p["name"] != want and not old:
            moved.append((want, p["name"], p["alias"] or p["id"]))
        marks = {**((p.get("table") or {}).get("cells") or {}), **marks}          # 每一張表上次寫了什麼，下次才知道哪幾格真的改過（fresh）
        if marks:
            now["cells"] = marks
        before, p["seed"], p["table"] = (p.get("table") or {}).get("voice"), seed, now
        now["voice"] = before
        if not p.get("local") or done:               # 表格寫定案的，種子圖就是他；在本地挑過身材的，種子圖的身材不要混進來
            img = p.setdefault("img", {})
            for v, src in files.items():
                mid = copy_in(store, src, p["id"], "%s_%s" % (p["id"], v))
                if img.get(v) in (None, "", mid):    # 你在網頁上換過的那張，不換回種子圖
                    img[v] = mid
            for v in BODIES:                         # 種子圖的身材：定案的就是表格寫的，沒定案的是雲端那種一般身材。補充包只帶表格、沒帶圖的，上次匯入的那幾張也要算
                mid = "%s_%s" % (p["id"], v)
                if v in files or old and store.media_path(mid):
                    p["shots"] = {k: x for k, x in (p.get("shots") or {}).items() if k != mid}
                    if stock or done and p["build"] != now["build"]:
                        p["shots"][mid] = {} if stock else now["build"]
        if not p.get("shots"):
            p.pop("shots", None)
        if sound:                                    # 你在網頁上換過的聲音，不換回來
            now["voice"], mine = copy_voice(store, sound, p["id"]), p.setdefault("voice", {})
            if mine.get("chat") in (None, "", before):
                mine["chat"] = now["voice"]
        if not old:
            p["local"] = done
        have[p["id"]] = p
    lib["people"] = [have[k] for k in sorted(have)]
    if lib.get("gone"):                              # 拿掉過又匯回來的，號碼還是他的
        lib["gone"] = [k for k in lib["gone"] if k not in have]
    store.save_library(lib, rev)
    return moved


# ------------------------------------------------------------ 只有聲音、或只有背景和個性的小包
FEW = {"story": "背景和個性", "wish": "想要怎樣的聲音"}


def small_pack(folder):
    """沒有 people.csv、也沒有圖，只有聲音，或 people_什麼.csv 寫背景和個性的小包。回傳 (聲音檔, 表格的每一列, 幾個聲音不是 wav)；不是這種包就回 None。
    只有表格、又沒寫這兩樣的，是來改角色設定的補充包，走一般那條（scan）。"""
    here = [folder] + [os.path.join(folder, d) for d in sorted(os.listdir(folder)) if os.path.isdir(os.path.join(folder, d))]
    files = [os.path.join(d, f) for d in here for f in sorted(os.listdir(d)) if os.path.isfile(os.path.join(d, f)) and not f.startswith(".")]
    if any(os.path.basename(f).lower() == "people.csv" or f.lower().endswith(PICS) for f in files):
        return None
    said, other = [f for f in files if f.lower().endswith(".wav")], sum(f.lower().endswith((".mp3", ".m4a", ".aac", ".flac", ".ogg")) for f in files)
    rows = [r for f in files if re.match(r"people_.+\.csv$", os.path.basename(f), re.I) for r in read_table(f)]
    return (said, rows, other) if said or other or any(r.get(k) for r in rows for k in FEW) else None


def add_to(store, said, rows, dry=False):
    """小包補給已經匯入過的人。空的才補，或還是上次匯入的那一個才換；你在網頁上自己換過的聲音、寫過的字都不動。dry 是只看不改。
    回傳 (補了什麼的幾句話, 要提醒的幾句話, 有幾樣本來就一樣)。"""
    rev, lib = store.library()
    who, got, told, same, heard, wrote = {}, {k: [] for k in ("voice", *FEW)}, [], 0, set(), {}
    for key in ("alias", "seed", "id", "name"):                    # 後面的比較準：流水號最大
        who.update({p[key].lower(): p for p in lib["people"] if p.get(key)})
    for f in said:
        name, p = os.path.basename(f), who.get(owner_of(f))
        if not p:
            code = owner_of(f).upper()                                          # 編號寫對了，只是那一位還沒匯入：不要叫人去改檔名
            told.append("選角板上還沒有 %s，「%s」先跳過。那一位匯入之後，這一包再拖一次。" % (code, name) if re.fullmatch(r"ACT\d\d|[FM]\d{3}", code)
                        else "聲音「%s」對不到選角板上的人，先跳過。檔名前面要是流水號，例如 F001.wav。" % name)
        elif p["id"] in heard:
            told.append("%s：有兩個聲音，「%s」沒有用。" % (p["name"], name))
        elif not seconds(f):
            told.append("%s：聲音「%s」打不開，先跳過。要存成一般的 wav。" % (p["name"], name))
        else:
            heard.add(p["id"])
            mine, base = p.setdefault("voice", {}), p.get("table") or {}        # 自己加的人沒有 table，不要幫他生一個：衣服那邊看它有沒有
            if mine.get("chat") and mine["chat"] == had_voice(store, f, p["id"])[0]:
                same += 1
            elif mine.get("chat") not in (None, "", base.get("voice")):
                told.append("%s：你在網頁上換過聲音，不動。" % p["name"])
            else:
                got["voice"].append(p["name"])
                if not dry:
                    mine["chat"] = copy_voice(store, f, p["id"])
                    base["voice"] = mine["chat"]
    more = [t for i, (t, k) in enumerate(COLS.items()) if k not in (*FEW, "id", "slug", "name", "alias") and k not in list(COLS.values())[:i] and any(r.get(k) for r in rows)]
    if more:
        told.append("表格裡的%s要跟整包角色一起匯入，這次只補%s。" % ("、".join(more), "、".join(FEW.values())))
    for r in rows:
        p = next((who[r[k].lower()] for k in ("name", "id", "slug") if r.get(k) and r[k].lower() in who), None)
        if p:
            wrote.setdefault(p["id"], (p, {}))[1].update({k: r[k] for k in FEW if r.get(k)})
        else:
            told.append("表格寫的「%s」對不到選角板上的人，這一列先跳過。" % (r.get("name") or r.get("id") or r.get("slug")))
    for p, new in wrote.values():
        base = p.get("table") or {}
        for k, text in new.items():
            if p.get(k) == text:
                same += 1
            elif p.get(k) not in (None, "", base.get(k)):
                told.append("%s：你在網頁上寫過「%s」，不動。" % (p["name"], FEW[k]))
            else:
                got[k].append(p["name"])
                if not dry:
                    p[k] = base[k] = text
    if not dry and any(got.values()):
        store.save_library(lib, rev)
    return ["%s %d 位：%s" % (label, len(got[k]), "、".join(sorted(got[k]))) for k, label in (("voice", "聲音"), *FEW.items()) if got[k]], told, same


def main_few(do, few):
    said, rows, other = few
    s = Store(config.load().path("data"))
    good, told, same = add_to(s, said, rows, do == "check") if s.library()[1]["people"] else ([], ["選角板上還沒有人。先把整包角色拖進來，再拖這一包。"], 0)
    print("這包沒有 people.csv，只補給已經在選角板上的人。圖、身高、身材都不動。")
    for t in (["%d 個聲音檔不是 wav，先跳過。要用 wav 的那一包。" % other] if other else []) + told:
        print("  [提醒] %s" % t)
    for t in good:
        print("  %s%s" % ("會補" if do == "check" else "補好了，", t))
    if same:
        print("  本來就一樣的 %d 樣，不用動。" % same)
    if not good:
        print("\n沒有東西要補，這次什麼都沒有動。")
        return 0 if same else 1
    print("\n檢查完了，沒有會擋住的問題。" if do == "check" else "\n匯入好了。原本的檔案沒有動，是複製一份進來。")
    return 0


# ------------------------------------------------------------ 場景的空景
PLATE = re.compile(r"^(?:(SET\d\d)_)?([A-Z]\d?_L\d(?:_x)?)(?:\.\d+)?$")


def plate_list(place=None):
    """這個場景全部該有哪幾張，跟 app/data.js 的 SD.plateList 一樣：一種燈光一張；更衣室燈泡亮和不亮各一張，外套還掛著的再各一張。"""
    return ["%s_%s" % (c["id"], k) for c in core.set_of(place)["cams"] for k in (("L2", "L2_x", "L3", "L3_x") if c.get("room") else ("L1", "L2", "L3"))]


def card(folder):
    """這包是哪個場景的、照第幾版尺寸表算的。以前的攝影棚那包沒寫場景。"""
    with open(os.path.join(folder, "cams.json"), encoding="utf-8") as f:
        try:
            c = json.load(f)
            return c.get("set"), c.get("ver")
        except (ValueError, AttributeError):
            return None, None


def plates_in(store, place):
    """這個場景在選角板已經有哪幾張，{"A_L1": 編號}。空景太大會拆成兩包給，放第二包的時候，第一包放好的不算缺。"""
    sid = core.set_of(place)["id"]
    img = next((p.get("img") or {} for p in store.library()[1].get("places") or [] if p.get("id") == sid), {})
    return {k: v for k, v in img.items() if v and store.media_path(v)}


def older(store, plates, place, ver, later=()):
    """這包有哪幾張比選角板現在放的舊：先比照第幾版尺寸表算的，同一版再比哪一天拍的。回傳 [(這包的, 現在的)]，各是 (第幾版, 哪一天)。
    內容一樣的、你自己換過的、以前匯入沒記到日子的都不算。later 是同一批裡等一下才匯入的 [(第幾版, 圖)]：最後留下的會是那一包，它夠新就不用問。"""
    here, out = plates_in(store, place), []
    have = {m["id"]: m for m in store.media(core.set_of(place)["id"] + "_") if m.get("taken")}
    age_of = lambda v, src: (v, int(os.path.getmtime(src)))                                  # noqa: E731
    for key, src in plates.items():
        m = have.get(here.get(key))
        if not m or m.get("view") != key or filecmp.cmp(src, store.media_path(m["id"]), shallow=False):
            continue
        this, now = age_of(ver, src), (m.get("ver") or 0, m["taken"])
        if this < now and not any(key in p and age_of(v, p[key]) >= now for v, p in later):
            out.append((this, now))
    return out


def scan_set(folder, here=()):
    """整包空景。回傳 ({"A_L1": 檔案}, [其他一起收著的檔案], 問題)。同一張有大小兩種，大的當參考圖，小的收著。here 是選角板已經有的，不算缺。"""
    problems, best, rest = [], {}, []
    place, ver = card(folder)
    if place and place != core.studio()["id"] and place not in core.sets():
        return {}, [], [("擋", "這包是場景 %s 的，這台的程式還不認得。先更新程式再放。" % place)]
    want, now = plate_list(place), core.set_of(place)["ver"]
    if ver != now:
        problems.append(("提醒", "這包空景是照尺寸表第 %s 版算的，現在是第 %s 版。改過的地方，人的位置可能對不準。" % (ver, now)))
    for d, _, names in sorted(os.walk(folder)):
        for f in sorted(names):
            full, (stem, ext) = os.path.join(d, f), os.path.splitext(f)
            m = PLATE.match(stem) if ext.lower() in PICS else None
            key = m and m.group(2)
            if key not in want or m.group(1) not in (None, place):
                rest.append(full)
                continue
            w, h = picture_size(full)
            if not w:
                problems.append(("擋", "「%s」打不開或不是圖片。" % f))
            elif key in best and best[key][0] >= w:
                rest.append(full)
            else:
                rest += [best[key][1]] if key in best else []
                best[key] = (w, full)
    lack = [k for k in want if k not in best and k not in here]
    if not best:
        problems.append(("擋", "裡面沒有空景圖。檔名要像 A_L1.jpg。"))
    elif lack:
        problems.append(("提醒", "還缺 %s。缺的那幾張先用灰模。" % "、".join(lack)))
    return {k: v[1] for k, v in best.items()}, rest, problems


def bring_in_set(store, plates, rest, place=None, ver=0):
    """空景放進選角板的「場景」。你在網頁上自己換過的那幾張不動，回傳沒換掉的。每一張記著照第幾版算的（ver）、哪一天拍的（taken），之後拖到舊的才認得出來。"""
    S, hall, kept = core.set_of(place), core.studio()["id"], []
    sid = S["id"]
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
            store.add_media(mid, "still", dst, w=w, h=h, view=key, ver=ver, taken=int(os.path.getmtime(src)))
    rev, lib = store.library()
    lib.setdefault("places", [])
    if not any(p.get("id") == hall for p in lib["places"]):      # 手機還沒存過選角資料。第一個一定是攝影棚，沒寫場景的戲都在那裡拍
        lib["places"].insert(0, {"id": hall, "name": "小新聞棚", "studio": hall, "note": "", "img": {}})
    if not any(p.get("id") == sid for p in lib["places"]):
        lib["places"].append({"id": sid, "name": S["name"], "studio": sid, "note": "", "img": {}})
    img = next(p for p in lib["places"] if p.get("id") == sid).setdefault("img", {})
    for key in plates:
        mid = "%s_%s" % (sid, key)
        if img.get(key) in (None, "", mid) or not store.media_path(img[key]):
            img[key] = mid
        else:
            kept.append(key)
    store.save_library(lib, rev)
    return kept


def main_set(do, folder, near=()):
    """near 是同一批一起拖的別包空景：同一個場景拆成兩包的話，那一包有的也不算缺；新舊都在的話，新的最後才放，舊的不用問。"""
    store, place, mine, hall = Store(config.load().path("data")), card(folder)[0], age(folder), core.studio()["id"]
    mates = [(age(d), scan_set(d)[0]) for d in near if (card(d)[0] or hall) == (place or hall)]
    plates, rest, problems = scan_set(folder, set(plates_in(store, place)).union(*(p for _, p in mates)))
    old = older(store, plates, place, mine[0], [(a[0], p) for a, p in mates if a > mine])
    if old:                                                   # 蓋掉新的不會有錯誤訊息，只有這一句要他當場決定，放最上面
        this, now = max(old, key=lambda x: x[1])
        say = (lambda v: "第 %s 版" % v[0]) if this[0] != now[0] else lambda v: time.strftime(" %m/%d %H:%M 拍的", time.localtime(v[1]))
        problems.insert(0, ("提醒", "這包有 %d 張比選角板現在放的舊：這包是%s，現在的是%s。放進去會把新的蓋掉。不是要換回舊的話，先不要匯入。" % (len(old), say(this), say(now))))
    name = core.sets()[place]["name"] if place in core.sets() else "攝影棚"
    print("這包是%s的空景：%d 張空景圖，另外 %d 個檔案（深度圖、遮罩、機位資料）一起收著。" % (name, len(plates), len(rest)))
    for k, t in problems:
        print("  [%s] %s" % (k, t))
    if any(k == "擋" for k, _ in problems):
        print("\n有問題要先處理，這次沒有匯入任何東西。")
        return 1
    if do == "check":
        print("\n檢查完了，沒有會擋住的問題。")
        return 0
    kept = bring_in_set(store, plates, rest, place, mine[0])
    if kept:
        print("  %s 你在網頁上放過自己的圖，沒有換掉。" % "、".join(kept))
    print("\n匯入好了。原本的檔案沒有動，是複製一份進來。選角板的「場景」看得到。")
    return 0


def kind_of(d):
    """這個資料夾自己是哪一種包，只看它這一層：full 整包角色、set 空景、few 聲音小包、more 補充包；都不像就是空字串。"""
    low = [x.lower() for x in os.listdir(d)]
    if "people.csv" in low or "cams.json" in low:
        return "full" if "people.csv" in low else "set"
    if any(x.endswith(".wav") and not x.startswith(".") for x in low):
        return "few"
    return "more" if any(re.match(LATER, x) or re.match(r"英文對照.*\.csv$", x) or x in WARD for x in low) else ""


def drawn(d):
    return any(f.lower().endswith(PICS) for _, _, fs in os.walk(d) for f in fs)


def packs_in(top, deep=3):
    """他拖進來的這個資料夾裡有哪幾包：它自己就是一包，或他把好幾包都解開、放在同一個資料夾裡。回傳 [(哪一種, 資料夾)]。
    漏掉一包不會有錯誤訊息，只會默默少東西，所以往下找三層；認不出來、可是裡面有圖的也算一包，讓檢查那一步去講。"""
    kind = kind_of(top)
    if kind in ("full", "set") or not deep:
        return [(kind, top)] if kind else []
    subs = [os.path.join(top, d) for d in sorted(os.listdir(top)) if os.path.isdir(os.path.join(top, d)) and not d.startswith((".", "__"))]
    got = {d: packs_in(d, deep - 1) for d in subs if os.path.basename(d).lower() not in WARD + VOICE}
    found = [x for one in got.values() for x in one]
    if not found:
        return [(kind, top)] if kind else []
    full, out = [d for d in subs if ("full", d) in found], []
    if kind == "more" or len(full) > 1:                       # 補充的表格散在這一層，或同一包角色拆成好幾個資料夾：整個算一包，roots 會疊起來；它沒讀到的另外算
        whole = roots(top)
        out = [("full" if full else "more", top)]
        found = [x for x in found if x[1] not in whole or x[0] == "few"]
    elif kind:
        out.append((kind, top))
    return out + found + ([] if kind else [("", d) for d, one in got.items() if not one and drawn(d)])


def age(d):
    """這包有多新，小的先匯入：空景看照第幾版尺寸表算的，版本一樣和其他的包看裡面最新的檔案日期。
    空景不能只看日期或照名字排：他手上同一個場景有新舊兩包，舊的後匯入就把新的蓋掉，畫面上看不出來。"""
    ver = card(d)[1] if os.path.isfile(os.path.join(d, "cams.json")) else 0
    return ver if type(ver) is int else 0, max([os.path.getmtime(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs] or [0])


def plan(tops):
    """一起拖進來的這幾個，照什麼順序匯入：整包角色和空景先，補充包疊在上面，只有表格的再後面，再來是聲音小包（要等人都在了才對得上），認不出來的排最後，才不會擋到別包。同一種的，舊的先、新的後，兩包寫到同一格才會是新的贏。
    回傳 [(第幾個拖進來的, 資料夾)]。裡面只有 zip 的資料夾不算（zip 已經另外解開，排在後面）。"""
    out = []
    for i, top in enumerate(tops):
        for kind, d in packs_in(top) or ([] if any(f.lower().endswith(".zip") for f in os.listdir(top)) else [("", top)]):
            turn = {"full": 0, "set": 0, "few": 3, "": 4}.get(kind, 1 if drawn(d) else 2)
            out.append((turn, age(d), i, d))
    return [(i, d) for _, _, i, d in sorted(out)]


def main(argv):
    if len(argv) > 1 and argv[0] == "plan":
        print("\n".join("%d|%s" % x for x in plan(argv[1:])))
        return 0
    if len(argv) < 2 or argv[0] not in ("check", "import") or not os.path.isdir(argv[1]):
        print(__doc__)
        return 2
    has = lambda d: os.path.isfile(os.path.join(d, "cams.json"))
    packs = [argv[1]] if has(argv[1]) else sorted((d for d in (os.path.join(argv[1], x) for x in sorted(os.listdir(argv[1]))) if has(d)), key=age)
    if packs:
        return max([main_set(argv[0], d, [x for x in packs + argv[2:] if x != d and has(x)]) for d in packs])
    few = small_pack(argv[1])
    if few:
        return main_few(argv[0], few)
    lib = Store(config.load().path("data")).library()[1]
    had, extra = rows_of(lib), not os.path.isfile(os.path.join(roots(argv[1])[0], "people.csv"))          # 沒有 people.csv 的是補充包，疊在選角板已經有的人上面
    people, problems = scan(argv[1], had)
    clothes, more = scan_clothes(argv[1], lib.get("wardrobe") or [])
    words = dictionary(argv[1])
    problems += more
    stop, done = [t for k, t in problems if k == "擋"], [p["name"] for p in people if p["done"]]
    heard, pics, drawn = sum(bool(p["sound"]) for p in people), sum(len(p["files"]) for p in people), sum(bool(c["file"]) for c in clothes)
    if had and extra:
        old = {r["slug"] for r in had}
        new, some = sum(p["seed"] not in old for p in people), [t for n, t in ((pics, "圖片 %d 張"), (drawn, "服裝 %d 套"), (len(clothes) - drawn, "改字的服裝 %d 套"), (heard, "聲音 %d 位"), (len(words), "英文對照 %d 句")) if n for t in (t % n,)]
        print("這是補充包，疊在選角板已經有的 %d 位上面，只動這包寫到的：新來的 %d 位，改到 %d 位%s。" % (len(had), new, sum(p["news"] and p["seed"] in old for p in people), "，" + "，".join(some) if some else ""))
        if not people and not clothes and not words and not stop:
            problems.append(("擋", "這包裡面沒有認得的東西。"))
            stop.append("")
    else:
        print("讀到 %d 位角色，圖片 %d 張%s%s。" % (len(people), pics, "，服裝 %d 套" % len(clothes) if clothes else "", "，聲音 %d 位" % heard if heard else ""))
    if done:
        print("  身材定案的 %d 位：%s。其他人的身材和衣服都還可以改。" % (len(done), "、".join(done)))
    for k, t in problems:
        print("  [%s] %s" % (k, t))
    if stop:
        print("\n有 %d 個問題要先處理，這次沒有匯入任何東西。" % len(stop))
        return 1
    if argv[0] == "check":
        print("\n檢查完了，沒有會擋住的問題。")
        return 0
    lost = []
    for was, new, name in bring_in(Store(config.load().path("data")), people, clothes, words, lost):
        print("  %s 已經有別人在用，%s 改成 %s。" % (was, name, new))
    if lost:
        print("  [提醒] 表格的「衣服」有寫，服裝庫沒有這一套，先空著：%s。放衣服的那一包之後進來，會自己穿上；也可以到選角板幫他挑。" % "、".join("%s（%s）" % x for x in lost))
    codes = sorted(p["name"] for p in Store(config.load().path("data")).library()[1]["people"] if core.CODE.match(p["name"]))
    if codes:
        print("  名字照流水號：%s。原本的名字放在「別名」，劇本寫哪個都認得。" % "、".join("%s生 %s 到 %s" % (who, l[0], l[-1]) for who, l in (("女", [c for c in codes if c[0] == "F"]), ("男", [c for c in codes if c[0] == "M"])) if l))
    print("\n匯入好了。原本的檔案沒有動，是複製一份進來。")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
