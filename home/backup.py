# -*- coding: utf-8 -*-
"""收工後備份到另一顆硬碟。只增加、不刪除：原本的檔不小心刪了，備份那邊還在。

資料庫每晚留一份有日期的，最多 14 份。模型不備份，壞了重抓就好。
"""
import os
import shutil
import sqlite3
import time

KEEP = 14


def ready(cfg):
    """備份的硬碟在不在。沒插就說沒插，不要自己在別的地方亂建。"""
    to = cfg.path("backup")
    top = os.path.splitdrive(to)[0] + os.sep if os.path.splitdrive(to)[0] else os.path.dirname(to)
    return to if os.path.isdir(top) else None


def run(cfg, store, stop=lambda: False):
    """回傳 (抄了幾個檔, 幾 MB, 一句話)。"""
    to = ready(cfg)
    if not to:
        return 0, 0, "備份的硬碟沒接上，這次沒有備份"
    src, n, size = store.root, 0, 0
    os.makedirs(os.path.join(to, "db"), exist_ok=True)
    for here, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if not (here == src and d in ("tmp", "trash"))]
        rel = os.path.relpath(here, src)
        for f in files:
            if f.startswith("studio.db") or f.endswith((".part", ".part.mp4")):
                continue                              # 資料庫用下面的方式抄，直接複製會抄到一半的
            a, b = os.path.join(here, f), os.path.normpath(os.path.join(to, "data", rel, f))
            try:
                s = os.stat(a)
                if os.path.isfile(b) and os.path.getsize(b) == s.st_size and abs(os.path.getmtime(b) - s.st_mtime) < 3:
                    continue
                if shutil.disk_usage(to).free < s.st_size + 2 * 1024 ** 3:
                    return n, size // 1048576, "備份的硬碟快滿了，只抄了 %d 個" % n
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(a, b + ".part")
                os.replace(b + ".part", b)
                n, size = n + 1, size + s.st_size
            except FileNotFoundError:
                continue                              # 剛好被搬走
            if stop():
                return n, size // 1048576, "備份到一半先停，下次會接著抄"
    db = os.path.join(to, "db", "studio-%s.db" % time.strftime("%Y%m%d"))
    with store.lock:
        out = sqlite3.connect(db + ".part")
        store.db.backup(out)
        out.close()
    os.replace(db + ".part", db)
    old = sorted(f for f in os.listdir(os.path.join(to, "db")) if f.startswith("studio-") and f.endswith(".db"))
    for f in old[:-KEEP]:
        os.remove(os.path.join(to, "db", f))
    return n, size // 1048576, "備份好了，新的 %d 個檔" % n if n else "備份好了，沒有新的檔"
