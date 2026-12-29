# -*- coding: utf-8 -*-
"""資料庫：一個 SQLite 檔記「有什麼、在哪裡、什麼狀態」，檔案本身照名字放在看得懂的資料夾。

誰能改什麼分得很清楚，手機和機器才不會互相蓋掉：
- 片子和選角只有人改（手機、電腦網頁）。存檔要帶版本號，版本對不上就退回，不會默默蓋掉。
- 影片 take 和工作單只有機器建立；人只能下判定（通過／失敗原因）和取消。
"""
import json
import os
import re
import shutil
import sqlite3
import threading
import time

import core

MEDIA_ID = re.compile(r"^[A-Za-z0-9]+(?:_[A-Za-z0-9]+){1,5}$")


class Conflict(Exception):
    """別的裝置已經存過比較新的版本。"""


class Store:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        for d in ("library", "films", "inbox", "trash", "tmp"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(os.path.join(self.root, "studio.db"), check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY, rev INTEGER, updated REAL, doc TEXT);
            CREATE TABLE IF NOT EXISTS takes(id TEXT PRIMARY KEY, film TEXT, scene TEXT, cut TEXT, n INTEGER, doc TEXT);
            CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, film TEXT, kind TEXT, state TEXT, doc TEXT);
            CREATE TABLE IF NOT EXISTS media(id TEXT PRIMARY KEY, kind TEXT, path TEXT, made REAL, meta TEXT);
            CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
            CREATE INDEX IF NOT EXISTS takes_cut ON takes(film, scene, cut);
            CREATE INDEX IF NOT EXISTS jobs_state ON jobs(state);
        """)
        self.db.commit()

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def scene_dir(self, film, scene, what):
        d = self.path("films", film, scene, what)
        os.makedirs(d, exist_ok=True)
        return d

    # ---------------------------------------------------------------- 片子、選角（人改的）
    def doc(self, did):
        with self.lock:
            r = self.db.execute("SELECT rev, doc FROM docs WHERE id=?", (did,)).fetchone()
        return (r[0], json.loads(r[1])) if r else (0, None)

    def save_doc(self, did, doc, base_rev):
        with self.lock:
            rev, _ = self.doc(did)
            if rev != int(base_rev or 0):
                raise Conflict(rev)
            self.db.execute("INSERT OR REPLACE INTO docs VALUES(?,?,?,?)",
                            (did, rev + 1, time.time(), json.dumps(doc, ensure_ascii=False)))
            self.db.commit()
            return rev + 1

    def films(self):
        with self.lock:
            rows = self.db.execute("SELECT id, rev, updated, doc FROM docs WHERE id LIKE 'F%' ORDER BY id").fetchall()
        return [{"id": i, "rev": r, "updated": u, "title": json.loads(d).get("title", "")} for i, r, u, d in rows]

    def film(self, fid):
        return self.doc(fid)

    def save_film(self, doc, base_rev):
        n = core.parse_name(doc.get("id"))
        if not n or n["scene"]:
            raise ValueError("片子的編號要像 F001")
        return self.save_doc(doc["id"], doc, base_rev)

    def library(self):
        rev, doc = self.doc("library")
        return rev, doc or {"v": 1, "people": [], "places": []}

    def save_library(self, doc, base_rev):
        return self.save_doc("library", doc, base_rev)

    def drop_film(self, fid):
        """片子拿掉。檔案搬去 trash，不直接刪。"""
        with self.lock:
            src = self.path("films", fid)
            if os.path.isdir(src):
                shutil.move(src, self.path("trash", "%s_%d" % (fid, time.time())))
            for t, col in (("docs", "id"), ("takes", "film"), ("jobs", "film")):
                self.db.execute("DELETE FROM %s WHERE %s=?" % (t, col), (fid,))
            self.db.execute("DELETE FROM media WHERE substr(id,1,?)=?", (len(fid) + 1, fid + "_"))
            self.db.commit()

    # ---------------------------------------------------------------- take（機器拍的，人來判）
    def takes(self, film=None, scene=None, cut=None):
        q, a = "SELECT doc FROM takes WHERE 1=1", []
        for col, v in (("film", film), ("scene", scene), ("cut", cut)):
            if v:
                q += " AND %s=?" % col
                a.append(v)
        with self.lock:
            return [json.loads(r[0]) for r in self.db.execute(q + " ORDER BY film, scene, cut, n", a).fetchall()]

    def take(self, tid):
        with self.lock:
            r = self.db.execute("SELECT doc FROM takes WHERE id=?", (tid,)).fetchone()
        return json.loads(r[0]) if r else None

    def new_take(self, film, scene, cut, **more):
        """號碼用過就不回收，刪掉的 T02 不會再出現第二支 T02。"""
        with self.lock:
            key = "last:%s" % core.full(film, scene, cut)
            n = max(self.get(key, 0), max([t["n"] for t in self.takes(film, scene, cut)] or [0])) + 1
            self.set(key, n)
            t = dict(id="%s_T%02d" % (core.full(film, scene, cut), n), film=film, scene=scene, cut=cut, n=n,
                     state="queued", verdict=None, why=[], note="", made=time.time(), **more)
            self.put_take(t)
            return t

    def put_take(self, t):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO takes VALUES(?,?,?,?,?,?)",
                            (t["id"], t["film"], t["scene"], t["cut"], t["n"], json.dumps(t, ensure_ascii=False)))
            self.db.commit()
        return t

    def patch_take(self, tid, **kv):
        with self.lock:
            t = self.take(tid)
            return self.put_take({**t, **kv}) if t else None

    def drop_take(self, tid):
        with self.lock:
            self.db.execute("DELETE FROM takes WHERE id=?", (tid,))
            self.db.commit()

    def judge(self, tid, verdict, why=(), note=""):
        """通過、失敗、或收回判定。一個 cut 只會有一支通過，選了新的，舊的自動退回待挑。"""
        if verdict not in ("pass", "fail", None):
            raise ValueError("判定只有通過、失敗、還沒看")
        known = {f["key"] for f in core.R["fails"]}
        why = [w for w in why if w in known]
        if verdict == "fail" and not why:
            raise ValueError("失敗要選一個原因")
        with self.lock:
            t = self.take(tid)
            if not t:
                raise KeyError(tid)
            if verdict == "pass":
                for o in self.takes(t["film"], t["scene"], t["cut"]):
                    if o["id"] != tid and o.get("verdict") == "pass":
                        self.patch_take(o["id"], verdict=None, why=[])
            return self.patch_take(tid, verdict=verdict, why=why if verdict == "fail" else [], note=note or "")

    # ---------------------------------------------------------------- 工作單
    def add_job(self, film, kind, **more):
        with self.lock:
            j = dict(film=film, kind=kind, state="queued", made=time.time(), **more)
            cur = self.db.execute("INSERT INTO jobs(film, kind, state, doc) VALUES(?,?,?,?)", (film, kind, "queued", "{}"))
            j["id"] = cur.lastrowid
            self.db.execute("UPDATE jobs SET doc=? WHERE id=?", (json.dumps(j, ensure_ascii=False), j["id"]))
            self.db.commit()
            return j

    def jobs(self, *states, film=None):
        q, a = "SELECT doc FROM jobs WHERE 1=1", []
        if states:
            q += " AND state IN (%s)" % ",".join("?" * len(states))
            a += states
        if film:
            q += " AND film=?"
            a.append(film)
        with self.lock:
            return [json.loads(r[0]) for r in self.db.execute(q + " ORDER BY id", a).fetchall()]

    def patch_job(self, jid, **kv):
        with self.lock:
            r = self.db.execute("SELECT doc FROM jobs WHERE id=?", (jid,)).fetchone()
            if not r:
                return None
            j = {**json.loads(r[0]), **kv}
            self.db.execute("UPDATE jobs SET state=?, doc=? WHERE id=?", (j["state"], json.dumps(j, ensure_ascii=False), jid))
            self.db.commit()
            return j

    # ---------------------------------------------------------------- 圖片、聲音、影片的位置
    def add_media(self, mid, kind, path, **meta):
        if not MEDIA_ID.match(mid):
            raise ValueError("檔名格式不對：%s" % mid)
        rel = os.path.relpath(path, self.root).replace("\\", "/")
        if rel.startswith(".."):
            raise ValueError("檔案不在資料夾裡")
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO media VALUES(?,?,?,?,?)",
                            (mid, kind, rel, time.time(), json.dumps(meta, ensure_ascii=False)))
            self.db.commit()
        return mid

    def media(self, prefix="", kind=None):
        with self.lock:
            rows = self.db.execute("SELECT id, kind, path, made, meta FROM media WHERE substr(id,1,?)=? ORDER BY made, id",
                                   (len(prefix), prefix)).fetchall()
        return [{"id": i, "kind": k, "path": p, "made": m, **json.loads(x)} for i, k, p, m, x in rows if not kind or k == kind]

    def media_path(self, mid):
        if not mid or not MEDIA_ID.match(mid):
            return None
        with self.lock:
            r = self.db.execute("SELECT path FROM media WHERE id=?", (mid,)).fetchone()
        p = self.path(*r[0].split("/")) if r else None
        return p if p and os.path.isfile(p) else None

    # ---------------------------------------------------------------- 雜項
    def get(self, k, default=None):
        with self.lock:
            r = self.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return json.loads(r[0]) if r else default

    def set(self, k, v):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False)))
            self.db.commit()
