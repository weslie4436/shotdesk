# -*- coding: utf-8 -*-
"""備份到另一顆硬碟，還有從備份救回來。收工後做一次，沒拍片的日子也會自己做。

只增加、不蓋掉、不刪除：
- 資料庫（劇本、選角、判定都在裡面）最先抄，留最近 14 天各一份。家裡的資料要是換過一份（救回來過、換了硬碟），
  換掉之前的最後一份會一直留著，不會被同一天的新備份蓋掉。
- 圖、聲音、影片全部共用一個資料夾，只抄還沒有的。同一個檔名換了內容，舊的那個收進 old，救回哪一天就拿那天的那一個。
模型不備份，壞了重抓就好。
"""
import errno
import filecmp
import json
import os
import shutil
import sqlite3
import time

import proc
from store import Store

KEEP = 14
ROOM = 2 * 1024 ** 3


def ready(cfg):
    """備份的硬碟在不在。沒插就說沒插，不要自己在別的地方亂建。"""
    to = cfg.path("backup")
    top = os.path.splitdrive(to)[0] + os.sep if os.path.splitdrive(to)[0] else os.path.dirname(to)
    return to if os.path.isdir(top) else None


def days(to):
    """有哪幾份資料庫，舊的在前面。平常一天一份 studio-20261229.db；換掉之前的那份多了時間 studio-20261229-140512.db，排在同一天的前面。"""
    d = os.path.join(to, "db")
    return sorted(f for f in os.listdir(d) if f.startswith("studio-") and f.endswith(".db")) if os.path.isdir(d) else []


def look(to, f):
    """這一份裡有什麼：哪一個資料庫、什麼時候做的、幾支片、幾支 take。檔案壞了回 None。"""
    try:
        db = sqlite3.connect(os.path.join(to, "db", f))
        try:
            kv = {k: json.loads(v) for k, v in db.execute("SELECT k, v FROM kv WHERE k IN ('era', 'made')")}
            films, takes = [db.execute("SELECT count(*) FROM " + q).fetchone()[0] for q in ("docs WHERE id LIKE 'F%'", "takes")]
        finally:
            db.close()
    except (sqlite3.Error, ValueError):
        return None
    return {"day": f[7:-3], "era": kv.get("era"), "made": kv.get("made") or f[7:-3], "films": films, "takes": takes}


def tell(cfg):
    """給「救回備份」看的，最近的在前面。last 是家裡的資料換掉之前的最後一份。"""
    to, out = ready(cfg), []
    for f in days(to) if to else []:
        x = look(to, f)
        if x:                                         # 壞掉的不要拿出來給人選
            if out:
                out[0]["last"] = out[0]["era"] != x["era"]
            out.insert(0, {**x, "last": False})
    return {"to": cfg.path("backup"), "days": out}


def hint(cfg, store):
    """這台一支 take 都沒有，備份裡卻有：多半是換了硬碟，還沒救回來。回傳要提醒的話。"""
    try:
        x = None if store.takes() else next((d for d in tell(cfg)["days"] if d["takes"] and d["era"] != store.get("era")), None)
    except OSError:                                   # 備份的硬碟怪怪的，不能因為這個開不起來
        return ""
    return "這台還沒有拍過東西，但是備份硬碟裡有 %d/%d 的備份：%d 支片、%d 支 take。要接著以前的做，先點「救回備份」" % (int(x["day"][4:6]), int(x["day"][6:8]), x["films"], x["takes"]) if x else ""


def run(cfg, store, stop=lambda: False):
    """回傳 (有沒有備份好, 一句話)。"""
    to = ready(cfg)
    if not to:
        return False, "備份的硬碟沒接上，這次沒有備份"
    os.makedirs(os.path.join(to, "db"), exist_ok=True)
    # 資料庫最重要也最小，先抄。用 SQLite 自己的方式抄，直接複製會抄到寫一半的
    at = time.strftime("%Y%m%d-%H%M%S")
    name = "studio-%s.db" % at[:8]
    db = os.path.join(to, "db", name)
    with store.lock:
        out = sqlite3.connect(db + ".part")
        try:
            store.db.backup(out)
            out.execute("PRAGMA journal_mode=DELETE")            # 收成單獨一個檔，之後硬碟滿了、設成唯讀都還讀得到
            out.execute("INSERT OR REPLACE INTO kv VALUES('made', ?)", (json.dumps(at),))
            out.commit()
        finally:
            out.close()
    was = look(to, name) if os.path.isfile(db) else None
    if was and was["era"] != store.get("era"):                   # 今天早一點那份，是救回來或換硬碟之前的。收到旁邊，不要蓋掉
        proc.swap(db, os.path.join(to, "db", "studio-%s-%s.db" % (at[:8], was["made"][9:] or "000000")))
    proc.swap(db + ".part", db)
    trim(to)
    src, n, bad = store.root, 0, 0
    for here, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if not (here == src and d in ("tmp", "trash"))]
        rel = os.path.relpath(here, src)
        for f in files:
            if f.startswith("studio.db") or f.endswith((".part", ".part.mp4")):
                continue
            a, b = os.path.join(here, f), os.path.normpath(os.path.join(to, "data", rel, f))
            try:
                s, have = os.stat(a), os.path.isfile(b)
                if have and os.path.getsize(b) == s.st_size:
                    if abs(os.path.getmtime(b) - s.st_mtime) < 3:
                        continue
                    if same(a, b):                               # 內容一樣，只是手機重送過、時間變了
                        os.utime(b, (s.st_atime, s.st_mtime))
                        continue
                if shutil.disk_usage(to).free < s.st_size + ROOM:
                    return False, "備份的硬碟快滿了，劇本和判定有備份，圖和影片只抄了 %d 個" % n
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(a, b + ".part")
                if have:
                    old = os.path.normpath(os.path.join(to, "old", at, rel, f))
                    os.makedirs(os.path.dirname(old), exist_ok=True)
                    proc.swap(b, old)
                proc.swap(b + ".part", b)
                n += 1
            except FileNotFoundError:
                if not ready(cfg):
                    return False, "備份到一半，那顆硬碟不見了。劇本和判定有備份，圖和影片下次會接著抄"
                continue                              # 剛好被搬走
            except OSError:
                bad += 1                              # 這一個讀不出來或正在用，其他的照抄，不要卡在它
            if stop():
                return False, "備份到一半先停，下次會接著抄"
    if bad:
        return False, "劇本和判定備份好了，圖和影片有 %d 個抄不過去，下次會再試" % bad
    return True, "備份好了，新的 %d 個檔" % n if n else "備份好了，沒有新的檔"


def same(a, b):
    try:
        return filecmp.cmp(a, b, False)
    except OSError:                                   # 備份那個讀不出來了：當成不一樣，重抄一次
        return False


def size(p):
    try:
        return os.path.getsize(p)
    except OSError:
        return 0


def trim(to):
    """只留最近 14 天。資料換掉之前的最後一份不算在內，一直留著：它是那時候唯一的一份，而且很小。"""
    have = days(to)
    keep = set(sorted({f[7:15] for f in have})[-KEEP:])
    for f, after in list(zip(have, have[1:])):
        if f[7:15] not in keep:
            a, b = look(to, f), look(to, after)
            if not a or (b and a["era"] == b["era"]):
                proc.wipe(os.path.join(to, "db", f))


def pick_files(to, made):
    """那個時候的圖、聲音、影片：平常就是 data 裡的那個；後來被換掉過的，拿換掉之前的。回傳 {放哪裡: 從哪裡抄}。"""
    old = os.path.join(to, "old")
    tops = [os.path.join(to, "data")] + [os.path.join(old, d) for d in sorted(os.listdir(old) if os.path.isdir(old) else [], reverse=True) if d > made]
    return {os.path.relpath(os.path.join(h, f), top): os.path.join(h, f) for top in tops for h, _, fs in os.walk(top) for f in fs if not f.endswith(".part")}


def back(cfg, day=""):
    """從備份救回來。先在旁邊整份弄好，最後一步才換上去，半路斷掉的話原本那份還在原位。
    換下來的那份改名收著，不刪。主機要先停。回傳 (成不成, 一句話)。"""
    to, data = ready(cfg), cfg.path("data")
    have = days(to) if to else []
    if not have:
        return False, "找不到備份（%s）" % cfg.path("backup")
    if day and "studio-%s.db" % day not in have:
        return False, "沒有這一天的備份。有的是：" + "、".join(f[7:-3] for f in have)
    x = next(filter(None, (look(to, f) for f in (["studio-%s.db" % day] if day else reversed(have)))), None)
    if not x:
        return False, "這份備份壞了，讀不出來，換一天試試。現在的東西都沒動"
    part, new = data + ".part", data + ".new"
    for d in (part, new):                             # 上次弄到一半的，不要了
        shutil.rmtree(d, ignore_errors=True)
    files = pick_files(to, x["made"])
    try:
        need = sum(size(p) for p in files.values())
        os.makedirs(part, exist_ok=True)
        if shutil.disk_usage(part).free < need + ROOM:
            os.rmdir(part)
            return False, "空間不夠，要先空出 %.0f GB。現在的東西都沒動" % ((need + ROOM) / 1024 ** 3)
        for rel, a in files.items():
            b = os.path.join(part, rel)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            try:
                shutil.copy2(a, b)
            except OSError as e:
                if e.errno == errno.ENOSPC or not ready(cfg):
                    raise                             # 空間滿了、備份的硬碟被拔掉：整個停，不能當成少了幾個檔
                proc.wipe(b)                          # 就這一個讀不出來：跳過，其他的照救
        shutil.copyfile(os.path.join(to, "db", "studio-%s.db" % x["day"]), os.path.join(part, "studio.db"))
        s = Store(part)
        try:
            s.new_era()
            lost = sum(1 for m in s.media() if not s.media_path(m["id"]))
        finally:
            s.db.close()
        proc.swap(part, new, 75)                      # 防毒會掃剛抄好的檔，掃完之前改不了名字，多等一下
    except (OSError, sqlite3.Error) as e:
        shutil.rmtree(part, ignore_errors=True)
        return False, "抄到一半停下來了（%s）。現在的東西都沒動，再試一次" % e
    old = data + time.strftime("-%m%d-%H%M%S") if os.path.isdir(data) and os.listdir(data) else ""
    while old and os.path.exists(old):
        old += "b"
    try:
        if old:
            proc.swap(data, old)
        elif os.path.isdir(data):
            os.rmdir(data)
    except OSError:
        shutil.rmtree(new, ignore_errors=True)
        return False, "主機還開著。先點「停止」，再試一次"
    try:
        proc.swap(new, data, 75)
    except OSError:                                   # 主機開起來的時候會接著換（store.py），不會從空的開始
        return False, "救回來的東西弄好了，但是正被別的程式打開（多半是防毒在掃），還換不上去。等一分鐘再點「啟動」，它會自己換好"
    say = "救回 %s 的備份：%d 支片、%d 支 take" % (x["day"], x["films"], x["takes"])
    if lost:
        say += "。有 %d 個檔備份裡沒有，或是壞了讀不出來，手機上還留著的會自己補回來" % lost
    return True, say + ("\n原本那份沒有刪，改名成 %s，確定沒問題再自己刪" % old if old else "")
