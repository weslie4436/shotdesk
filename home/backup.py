# -*- coding: utf-8 -*-
"""備份到另一顆硬碟，還有從備份救回來。收工後做一次，沒拍片的日子也會自己做。

只增加、不刪除：原本的檔不小心刪了，備份那邊還在。資料庫（劇本、選角、判定都在裡面）最先抄，
留最近 14 天各一份。模型不備份，壞了重抓就好。
"""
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
    """有哪幾天的資料庫，舊的在前面。"""
    d = os.path.join(to, "db")
    return sorted(f for f in os.listdir(d) if f.startswith("studio-") and f.endswith(".db")) if os.path.isdir(d) else []


def tell(cfg):
    """給「救回備份」看的：哪幾天有備份，各有幾支片、幾支 take，最近的在前面。"""
    to, out = ready(cfg), []
    for f in reversed(days(to) if to else []):
        db = sqlite3.connect(os.path.join(to, "db", f))
        try:
            out.append({"day": f[7:-3], "films": db.execute("SELECT count(*) FROM docs WHERE id LIKE 'F%'").fetchone()[0], "takes": db.execute("SELECT count(*) FROM takes").fetchone()[0]})
        except sqlite3.Error:
            continue                                  # 這一天的檔壞了，不要拿出來給人選
        finally:
            db.close()
    return {"to": cfg.path("backup"), "days": out}


def run(cfg, store, stop=lambda: False):
    """回傳 (有沒有備份好, 一句話)。"""
    to = ready(cfg)
    if not to:
        return False, "備份的硬碟沒接上，這次沒有備份"
    os.makedirs(os.path.join(to, "db"), exist_ok=True)
    # 資料庫最重要也最小，先抄。用 SQLite 自己的方式抄，直接複製會抄到寫一半的
    db = os.path.join(to, "db", "studio-%s.db" % time.strftime("%Y%m%d"))
    with store.lock:
        out = sqlite3.connect(db + ".part")
        store.db.backup(out)
        out.close()
    proc.swap(db + ".part", db)
    for f in days(to)[:-KEEP]:
        proc.wipe(os.path.join(to, "db", f))
    src, n = store.root, 0
    for here, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if not (here == src and d in ("tmp", "trash"))]
        rel = os.path.relpath(here, src)
        for f in files:
            if f.startswith("studio.db") or f.endswith((".part", ".part.mp4")):
                continue
            a, b = os.path.join(here, f), os.path.normpath(os.path.join(to, "data", rel, f))
            try:
                s = os.stat(a)
                if os.path.isfile(b) and os.path.getsize(b) == s.st_size and abs(os.path.getmtime(b) - s.st_mtime) < 3:
                    continue
                if shutil.disk_usage(to).free < s.st_size + ROOM:
                    return False, "備份的硬碟快滿了，劇本和判定有備份，圖和影片只抄了 %d 個" % n
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(a, b + ".part")
                proc.swap(b + ".part", b)
                n += 1
            except FileNotFoundError:
                continue                              # 剛好被搬走
            if stop():
                return False, "備份到一半先停，下次會接著抄"
    return True, "備份好了，新的 %d 個檔" % n if n else "備份好了，沒有新的檔"


def back(cfg, day=""):
    """從備份救回來。現在這份先改名收在旁邊，不刪。主機要先停。回傳 (成不成, 一句話)。"""
    to, data = ready(cfg), cfg.path("data")
    have = days(to) if to else []
    if not have:
        return False, "找不到備份（%s）" % cfg.path("backup")
    pick = "studio-%s.db" % day if day else have[-1]
    if pick not in have:
        return False, "沒有這一天的備份。有的是：" + "、".join(f[7:-3] for f in have)
    src = os.path.join(to, "data")
    need = sum(os.path.getsize(os.path.join(h, f)) for h, _, fs in os.walk(src) for f in fs)
    os.makedirs(os.path.dirname(data), exist_ok=True)
    if shutil.disk_usage(os.path.dirname(data)).free < need + ROOM:
        return False, "空間不夠，要先空出 %.0f GB" % ((need + ROOM) / 1024 ** 3)
    old = ""
    if os.path.isdir(data) and os.listdir(data):
        old = data + time.strftime("-%m%d-%H%M%S")
        try:
            proc.swap(data, old)
        except OSError:
            return False, "主機還開著。先點「停止」，再試一次"
    elif os.path.isdir(data):
        os.rmdir(data)
    if os.path.isdir(src):
        shutil.copytree(src, data)
    os.makedirs(data, exist_ok=True)
    shutil.copyfile(os.path.join(to, "db", pick), os.path.join(data, "studio.db"))
    s = Store(data)
    try:
        s.new_era()
        films, takes = len(s.films()), len(s.takes())
        lost = sum(1 for m in s.media() if not s.media_path(m["id"]))
    finally:
        s.db.close()
    say = "救回 %s 的備份：%d 支片、%d 支 take" % (pick[7:-3], films, takes)
    if lost:
        say += "。有 %d 個檔備份裡沒有，手機上還留著的會自己補回來" % lost
    return True, say + ("\n原本那份沒有刪，改名成 %s，確定沒問題再自己刪" % old if old else "")
