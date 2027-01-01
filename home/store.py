# -*- coding: utf-8 -*-
"""資料庫：一個 SQLite 檔記「有什麼、在哪裡、什麼狀態」，檔案本身照名字放在看得懂的資料夾。

誰能改什麼分得很清楚，手機和機器才不會互相蓋掉：
- 片子和選角只有人改（手機、電腦網頁）。存檔要帶版本號，版本對不上就退回，不會默默蓋掉。
- 影片 take 和工作單只有機器建立；人只能下判定（通過／失敗原因）和取消。

時間一律是毫秒，跟網頁同一種。每筆資料有一個只會變大的流水號 seq，網頁拿著上次的號碼來問，就只回後來變過的。
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import threading
import time

import core
import proc


def now():
    return int(time.time() * 1000)


MEDIA_ID = re.compile(r"^[A-Za-z0-9]+(?:_[A-Za-z0-9]+){1,5}$")
SLIP = "片子.json"                                   # 垃圾桶裡每支片附的一張單子：劇本、判定、有哪些檔。靠它放回來


def other(a, b):
    """同一個號碼、其實是兩支片。born 是開片的時候發的，一輩子不變；跟網頁的 SD.other 一樣。"""
    a, b = (a or {}).get("born"), (b or {}).get("born")
    return bool(a and b and a != b)


class Conflict(Exception):
    """別的裝置已經存過比較新的版本。"""


class Store:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        if not os.path.isdir(self.root) and os.path.isdir(self.root + ".new"):      # 救回備份只差最後改名就停電了（backup.py）：接著換完，不要從空的開始
            proc.swap(self.root + ".new", self.root, 75)
        for d in ("library", "films", "inbox", "trash", "tmp"):
            os.makedirs(os.path.join(self.root, d), exist_ok=True)
        self.lock, self._pace, self.nth = threading.RLock(), (None, 0), 0
        self.db = sqlite3.connect(os.path.join(self.root, "studio.db"), check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY, rev INTEGER, updated INTEGER, doc TEXT, seq INTEGER);
            CREATE TABLE IF NOT EXISTS takes(id TEXT PRIMARY KEY, film TEXT, scene TEXT, cut TEXT, n INTEGER, doc TEXT, seq INTEGER);
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, film TEXT, kind TEXT, state TEXT, made INTEGER, doc TEXT);
            CREATE TABLE IF NOT EXISTS media(id TEXT PRIMARY KEY, kind TEXT, path TEXT, made INTEGER, meta TEXT, seq INTEGER);
            CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
            CREATE INDEX IF NOT EXISTS takes_cut ON takes(film, scene, cut);
            CREATE INDEX IF NOT EXISTS jobs_state ON jobs(state);
        """)
        self.db.commit()
        if not self.get("era"):
            self.new_era()

    def new_era(self):
        """這個資料庫的身分。換硬碟、從備份救回來都會換一個，手機看到不一樣，就會一份一份重新對過。"""
        self.set("era", os.urandom(6).hex())

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def scene_dir(self, film, scene, what):
        d = self.path("films", film, scene, what)
        os.makedirs(d, exist_ok=True)
        return d

    def step(self):
        """下一個流水號。呼叫的人已經拿著 lock。"""
        n = self.get("seq", 0) + 1
        self.set("seq", n)
        return n

    # ---------------------------------------------------------------- 片子、選角（人改的）
    def doc(self, did):
        with self.lock:
            r = self.db.execute("SELECT rev, doc FROM docs WHERE id=?", (did,)).fetchone()
        return (r[0], json.loads(r[1])) if r else (0, None)

    def save_doc(self, did, doc, base_rev):
        with self.lock:
            rev, was = self.doc(did)
            if was is None:                      # 家裡這份已經不在了（換硬碟、別台刪掉），照收，不要弄丟你手上的
                gone = self.get("gone", {})
                rev = max(int(base_rev or 0), gone.pop(did, {}).get("rev", 0))
                self.set("gone", gone)
            elif rev != int(base_rev or 0) or other(was, doc):
                raise Conflict(rev)
            self.db.execute("INSERT OR REPLACE INTO docs VALUES(?,?,?,?,?)",
                            (did, rev + 1, now(), json.dumps(doc, ensure_ascii=False), self.step()))
            self.db.commit()
            return rev + 1

    def films(self):
        with self.lock:
            rows = self.db.execute("SELECT id, rev, updated, doc FROM docs WHERE id LIKE 'F%' ORDER BY id").fetchall()
        return [{"id": i, "rev": r, "updated": u, "title": json.loads(d).get("title", "")} for i, r, u, d in rows]

    def film(self, fid):
        return self.doc(fid)

    def each(self):
        """一支一支打開。拿完清單、還沒打開就被你刪掉的，跳過就好。"""
        for f in self.films():
            film = self.film(f["id"])[1]
            if film:
                yield film

    def save_film(self, doc, base_rev):
        n = core.parse_name(doc.get("id"))
        if not n or n["scene"]:
            raise ValueError("片子的編號要像 F001")
        return self.save_doc(doc["id"], doc, base_rev)

    def library(self):
        rev, doc = self.doc("library")
        return rev, core.with_places(doc or {"v": 1, "people": []})

    def save_library(self, doc, base_rev):
        return self.save_doc("library", doc, base_rev)

    def drop_film(self, fid, seen=None, born=None, before=None):
        """片子拿掉。檔案搬去 trash，不直接刪；劇本和判定寫一張單子放在一起，之後放得回來。
        seen 是按下去的那台看到第幾版：家裡後來又改過就不拿，丟 Conflict。
        born 是他要拿掉的那支。這個號碼在家裡已經是別支片了（救回備份之後號碼會重新發），就什麼都不動。
        before 是家裡換過資料以前按的，版本號不能比，改看時間：那之後有人改過就不拿。"""
        with self.lock:
            src, (rev, doc) = self.path("films", fid), self.doc(fid)
            if other(doc, {"born": born}):
                return
            at = self.db.execute("SELECT updated FROM docs WHERE id=?", (fid,)).fetchone()
            if (at and at[0] > int(before)) if before else (seen and rev > int(seen)):
                raise Conflict(rev)
            if doc is not None or os.path.isdir(src):
                to = self.path("trash", "%s_%d" % (fid, now()))
                slip = {"id": fid, "rev": rev, "at": now(), "doc": doc, "takes": self.takes(fid), "media": self.media(fid + "_")}
                if os.path.isdir(src):
                    proc.swap(src, to)
                os.makedirs(to, exist_ok=True)
                with open(os.path.join(to, SLIP), "w", encoding="utf-8") as f:
                    json.dump(slip, f, ensure_ascii=False)
            if rev:                              # 記下來，別台裝置才知道是真的拿掉了，不是家裡的資料庫換過
                self.set("gone", {**self.get("gone", {}), fid: {"rev": rev, "born": (doc or {}).get("born")}})
            for t, col in (("docs", "id"), ("takes", "film"), ("jobs", "film")):
                self.db.execute("DELETE FROM %s WHERE %s=?" % (t, col), (fid,))
            self.db.execute("DELETE FROM media WHERE substr(id,1,?)=?", (len(fid) + 1, fid + "_"))
            self.db.commit()

    def slip(self, name):
        try:
            with open(self.path("trash", name, SLIP), encoding="utf-8") as f:
                b = json.load(f)
            return b if b.get("doc") else None
        except (OSError, ValueError):
            return None

    def trash(self):
        """拿掉過、還放得回來的片子，最近的在前面。"""
        got = [(n, self.slip(n)) for n in os.listdir(self.path("trash"))]
        return sorted(({"name": n, "id": b["id"], "title": b["doc"].get("title") or "", "at": b["at"], "takes": len(b["takes"])} for n, b in got if b), key=lambda x: -x["at"])

    def bring_back(self, name):
        """從垃圾桶放回來：檔案搬回原位，劇本、判定、清單照單子補上。回傳片子編號。"""
        b = self.slip(name) if re.match(r"^F\d{3}_\d+$", name) else None
        if not b:
            raise KeyError("垃圾桶裡沒有這支片了")
        with self.lock:
            fid, home, late = b["id"], self.path("films", b["id"]), self.path("tmp", "late_" + name)
            if self.doc(fid)[1] is not None:
                raise ValueError("%s 這個號碼現在有別支片在用，放不回來" % fid)
            if os.path.isdir(home):                  # 拿掉之後才傳到的圖和聲音，也是這支片的：先挪開，放回來之後再併進去
                proc.swap(home, late)
            try:
                proc.swap(self.path("trash", name), home)
            except OSError:
                if os.path.isdir(late):
                    proc.swap(late, home)
                raise
            for here, _, files in os.walk(late):
                for f in files:
                    to = os.path.join(home, os.path.relpath(os.path.join(here, f), late))
                    os.makedirs(os.path.dirname(to), exist_ok=True)
                    if not os.path.exists(to):
                        proc.swap(os.path.join(here, f), to)
            shutil.rmtree(late, ignore_errors=True)
            for t in b["takes"]:
                self.put_take(t)
            for m in b["media"]:
                m = dict(m)
                self.add_media(m.pop("id"), m.pop("kind"), self.path(*m.pop("path").split("/")), **m)
            self.save_doc(fid, b["doc"], b["rev"])
            proc.wipe(os.path.join(home, SLIP))      # 全部補好才丟掉單子
            return fid

    def revive(self, fid, doc):
        """別台把這支片拿掉了，可是有一台斷線的時候還在改它，現在存回來：拍好的影片、判定跟著從垃圾桶放回來。
        回傳拿掉的那時候是第幾版；垃圾桶裡沒有這一支就回 0。"""
        names = sorted((n for n in os.listdir(self.path("trash")) if re.match(r"^%s_\d+$" % fid, n)), key=lambda n: -int(n.split("_")[1]))
        for n in names:
            b = self.slip(n)
            if b and b["doc"].get("born") and b["doc"]["born"] == doc.get("born"):
                self.bring_back(n)
                return b["rev"]
        return 0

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
                     state="queued", verdict=None, why=[], note="", made=now())
            t.update(more)
            self.put_take(t)
            return t

    def put_take(self, t):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO takes VALUES(?,?,?,?,?,?,?)",
                            (t["id"], t["film"], t["scene"], t["cut"], t["n"], json.dumps(t, ensure_ascii=False), self.step()))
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

    def note(self, tid, text, was="", seen=None):
        """備註跟判定分開記。seen 是動筆的時候看過哪幾台寫的（每台記最後一次的時間，自己這次也算）：
        家裡現在這句他看過，就是他改掉的，照他的；沒看過，就是兩台各寫各的，兩句都留。家裡早就看過他這次的，不動。
        was 是他動筆之前看到的字，兩句都留的時候拿來找他改的是哪一段。先到後到，留下來的都一樣，不會少一句。"""
        text, was = str(text or "")[:4000], str(was or "")
        if seen and not (isinstance(seen, dict) and all(isinstance(v, (int, float)) for v in seen.values())):
            raise ValueError("備註的格式不對")
        with self.lock:
            t = self.take(tid)
            if not t:
                raise KeyError(tid)
            have, mine, blind = t.get("note") or "", t.get("seen") or {}, not seen       # blind：沒講看過誰的，就當成都沒看過
            seen = seen or {"?": max(now(), mine.get("?", 0) + 1)}

            def knows(a, b):
                return all(a.get(k, 0) >= v for k, v in b.items())
            if knows(mine, seen):
                return self.put_take(t)          # 再送一次現在的，那台才會換成新的
            if blind or not knows(seen, mine):
                k = have.rfind(was) if was else -1
                text = have[:k] + text + have[k + len(was):] if k >= 0 else have if text in have else "\n".join(x for x in (have, text) if x)
            return self.patch_take(tid, note=text, seen={k: max(seen.get(k, 0), mine.get(k, 0)) for k in {**mine, **seen}})

    def judge(self, tid, verdict, why=(), at=None):
        """通過、失敗、或收回判定。一個 cut 只會有一支通過，選了新的，舊的自動退回待挑。驗證用的 cut 每支分開判，不互相影響。
        at 是按下去的時間：斷線的那台晚了半天才送到，不能蓋掉你後來在別台判的。手機的鐘快了就當成現在。"""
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
            t0 = now()
            at = min(int(at or t0), t0)

            def newer(x):
                return at < (x.get("judged") or 0) <= t0        # 比「現在」還晚的，是這台電腦的鐘曾經快過，不能信，不然你新判的一直不算數
            if newer(t):
                return self.put_take(t)          # 再送一次現在的，晚到的那台才會換成新的
            sc, i = core.find(self.film(t["film"])[1] or {}, t["scene"], t["cut"])
            if verdict == "pass" and not (sc and sc["cuts"][i].get("all")):
                others = [o for o in self.takes(t["film"], t["scene"], t["cut"]) if o["id"] != tid and o.get("verdict") == "pass"]
                if any(newer(o) for o in others):
                    verdict = None               # 你後來已經改選別支了
                else:
                    for o in others:
                        self.patch_take(o["id"], verdict=None, why=[])
            return self.patch_take(tid, verdict=verdict, why=why if verdict == "fail" else [], judged=at)

    # ---------------------------------------------------------------- 工作單
    def add_job(self, film, kind, jid=None, **more):
        """jid 是手機先編好的號碼；同一張重送不會變兩張。"""
        with self.lock:
            r = self.db.execute("SELECT doc FROM jobs WHERE id=?", (jid,)).fetchone() if jid else None
            if r:
                return json.loads(r[0])
            if not jid:                               # 一口氣排好幾張，同一毫秒也不能撞號：撞到的話後面那張會不見，那個 cut 就少拍一支
                self.nth += 1
                jid = "h%x%04x%s" % (now(), self.nth % 65536, os.urandom(2).hex())
            j = {**more, "id": jid, "film": film, "kind": kind, "state": "queued", "made": now()}
            self.db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?)", (jid, film, kind, "queued", j["made"], json.dumps(j, ensure_ascii=False)))
            self.db.commit()
            return j

    def jobs(self, *states, film=None):
        q, a = "SELECT doc FROM jobs WHERE 1=1", []
        if states:
            q += " AND state IN (%s)" % ",".join("?" * len(states))
            a += states
        if film:
            q += " AND film IN (?, '')"               # 選角的單子不屬於哪支片，每支片都看得到
            a.append(film)
        with self.lock:
            return [json.loads(r[0]) for r in self.db.execute(q + " ORDER BY made, id", a).fetchall()]

    def patch_job(self, jid, **kv):
        with self.lock:
            r = self.db.execute("SELECT doc FROM jobs WHERE id=?", (jid,)).fetchone()
            if not r:
                return None
            j = {**json.loads(r[0]), **kv}
            self.db.execute("UPDATE jobs SET state=?, doc=? WHERE id=?", (j["state"], json.dumps(j, ensure_ascii=False), jid))
            self.db.commit()
            return j

    def drop_job(self, jid):
        with self.lock:
            self.db.execute("DELETE FROM jobs WHERE id=?", (jid,))
            self.db.commit()

    # ---------------------------------------------------------------- 給網頁：上次之後變過什麼
    def changes(self, film, since):
        since = int(since or 0)
        with self.lock:
            docs = self.db.execute("SELECT id, rev, updated, doc FROM docs WHERE seq>?", (since,)).fetchall()
            takes = self.db.execute("SELECT doc FROM takes WHERE film=? AND seq>? ORDER BY scene, cut, n", (film, since)).fetchall()
            media = self.db.execute("SELECT id, kind, made, meta FROM media WHERE seq>? AND (substr(id,1,5)=? OR substr(id,1,1)<>'F') ORDER BY made, id",
                                    (since, film + "_")).fetchall()
            return {"seq": self.get("seq", 0), "era": self.get("era"), "gone": self.get("gone", {}), "docs": [{"id": i, "rev": r, "updated": u, "doc": json.loads(d)} for i, r, u, d in docs],
                    "takes": [json.loads(r[0]) for r in takes], "media": [{**json.loads(x), "id": i, "kind": k, "made": m} for i, k, m, x in media],
                    "jobs": self.jobs(film=film) if film else []}

    # ---------------------------------------------------------------- 圖片、聲音、影片的位置
    def add_media(self, mid, kind, path, **meta):
        if not MEDIA_ID.match(mid):
            raise ValueError("檔名格式不對：%s" % mid)
        rel = os.path.relpath(path, self.root).replace("\\", "/")
        if rel.startswith(".."):
            raise ValueError("檔案不在資料夾裡")
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO media VALUES(?,?,?,?,?,?)",
                            (mid, kind, rel, int(meta.pop("made", 0) or now()), json.dumps(meta, ensure_ascii=False), self.step()))
            self.db.commit()
        return mid

    def drop_media(self, mid):
        """只把清單上那一筆拿掉，檔案由呼叫的人處理。"""
        with self.lock:
            self.db.execute("DELETE FROM media WHERE id=?", (mid,))
            self.db.commit()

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

    def keep(self, path):
        """一份檔案另外留著，回傳它的名字。名字照內容取，所以一樣的只有一份，原來那個檔之後換掉也不影響。"""
        with open(path, "rb") as f:
            data = f.read()
        name = hashlib.sha256(data).hexdigest()[:16] + os.path.splitext(path)[1].lower()
        to = self.path("library", "kept", name)
        if not os.path.isfile(to):
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with open(to + ".part", "wb") as f:
                f.write(data)
            proc.swap(to + ".part", to)
        return name

    def kept(self, name):
        p = self.path("library", "kept", name) if re.fullmatch(r"[0-9a-f]{16}\.\w+", name or "") else ""
        return p if p and os.path.isfile(p) else None

    # ---------------------------------------------------------------- 這台電腦拍一支要多久
    def pace(self):
        """最短的一支（124 格）大約幾分鐘。看最近 12 支的中位數，還不到 3 支就用試跑量到的，都沒有回 0。
        照「總共生幾格」算，不是留下來的格數：3 秒的 cut 一樣要生滿 5.17 秒。"""
        with self.lock:
            seq = self.get("seq", 0)
            if self._pace[0] != seq:
                a = [t for t in self.takes() if t.get("state") == "done" and t.get("took") and t.get("gen") and not t.get("fast")]
                a = sorted(t["took"] / 60 * core.L["min_frames"] / t["gen"] for t in sorted(a, key=lambda t: t["made"])[-12:])
                self._pace = (seq, round(a[len(a) // 2], 2) if len(a) > 2 else 0)
            return self._pace[1] or (self.get("trial") or {}).get("per") or 0

    def still_pace(self, model, took=None):
        """出一張靜圖大約幾分鐘，補臉的時間也算在裡面。做完一批用 took 記一筆，看最近 12 批的中位數；還沒出過回 0。每顆模型分開記，換模型就重新量。"""
        with self.lock:
            was = self.get("stills") or {}
            a = was.get(model) or []
            if took is not None:
                a = (a + [round(took, 3)])[-12:]
                self.set("stills", {**was, model: a})
            return round(sorted(a)[len(a) // 2], 2) if a else 0

    def next_media(self, owner, letter):
        """機器做的東西下一個號碼：F001_SC01_C010_S01、_S02 …。用過的號碼不回收。"""
        with self.lock:
            key = "last:%s_%s" % (owner, letter)
            n = self.get(key, 0) + 1
            self.set(key, n)
            return "%s_%s%02d" % (owner, letter, n)

    # ---------------------------------------------------------------- 雜項
    def get(self, k, default=None):
        with self.lock:
            r = self.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return json.loads(r[0]) if r else default

    def set(self, k, v):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False)))
            self.db.commit()
