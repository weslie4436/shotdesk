# -*- coding: utf-8 -*-
"""排隊檢查剛拍好的片，能修的順便修。檢查在 qa.py、修補在 fix.py，都另外開一個低優先權的程式跑，只用處理器，不搶顯示卡。

一支片的順序：檢查 → 嘴慢了就挪聲音 → 修背景、顏色，貼字（另外存一支，原來那支不動）→ 動過背景的再檢查一次 → 還是明顯壞掉才補拍。
"""
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback

import core
import fix
import media
import proc
import qa

SLOW = 0x4000 if proc.WIN else 0                       # Windows 的「低於標準」優先權，你在用電腦時不會卡
AGAIN = ("motion", "scene", "text")                    # 修過之後要重看的：接點和閃爍、背景、多出來的字。臉、嘴、手沒有動到


class Checker:
    def __init__(self, cfg, store):
        self.cfg, self.store, self.q, self.over = cfg, store, queue.Queue(), threading.Event()
        self.now, self.wait, self.calm = "", {}, None

    def start(self):
        for t in self.store.takes():                   # 上次沒檢查完的補上
            if t.get("state") == "done" and "qa" not in t:
                self.add(t["id"])
        self.thread = threading.Thread(target=self.loop, daemon=True, name="check")
        self.thread.start()

    def stop(self):
        self.over.set()
        self.q.put(None)

    def busy(self):
        """剛拍好的還有沒有在等。背景重修舊片不算，夜班不用等它。"""
        return bool(self.wait)

    def settled(self, tid):
        """這支檢查和修補都做完了沒。後面要接著拍的 cut 會問，免得接到還沒修的。等太久（卡住了）就當成做完。"""
        return abs(time.time() - self.wait.get(tid, 0)) > 1800

    def add(self, tid, again=None):
        self.wait[tid] = time.time()
        self.q.put((tid, again))

    def loop(self):
        while not self.over.is_set():
            try:
                x = self.q.get(timeout=3)
                if not x:
                    return
            except queue.Empty:
                try:
                    x = self.stale()
                except Exception:                      # 這條線不能斷：斷了，之後拍的都沒人檢查，夜班也收不了工
                    traceback.print_exc()
                    x = None
            if not x:
                continue
            self.now = x[0]
            try:
                self.look(*x)
            except Exception:
                traceback.print_exc()
            finally:
                self.now = ""
                self.wait.pop(x[0], None)

    def look(self, tid, again=None):
        """檢查一支，能修的修，還是明顯壞掉就補拍。"""
        if tid in self.wait:
            try:
                rows = self.one(tid)
            except Exception as e:
                traceback.print_exc()
                rows = [{"key": "", "level": "none", "text": "自動檢查沒跑成：%s" % str(e)[:120]}]
            if rows is None:
                return
            self.store.patch_take(tid, qa=rows)
        self.repair(tid)
        t, _, sc, i, _ = self.find(tid)
        if again and sc and any(r["level"] == "bad" for r in core.qa_of(t, sc["cuts"][i]) or []):
            again(tid)

    def find(self, tid):
        """回傳 (take, 片子, 場, 第幾個 cut, 選角庫)。哪一個不見了，場就是 None。"""
        t = self.store.take(tid)
        film, lib = (self.store.film(t["film"])[1], self.store.library()[1]) if t else (None, None)
        sc, i = core.find(film, t["scene"], t["cut"]) if film else (None, -1)
        return t, film, sc, i, lib

    def small(self):
        return self.cfg.path("models", "check")

    def ask(self, name, job, wait):
        """另外開一個低優先權的程式做，做完把結果拿回來。"""
        p = subprocess.run([sys.executable.replace("pythonw", "python"), "-s", "-X", "utf8", os.path.join(core.ROOT, "home", name)], input=json.dumps(job, ensure_ascii=False).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=wait, creationflags=proc.HIDE | SLOW)
        if p.returncode:
            raise RuntimeError(p.stderr.decode("utf-8", "replace").strip().splitlines()[-1] if p.stderr.strip() else "沒說原因")
        return json.loads(p.stdout.decode("utf-8"))

    # ------------------------------------------------------------ 檢查
    def one(self, tid):
        t, film, sc, i, lib = self.find(tid)
        if sc is None:
            return None
        if not os.path.isdir(self.small()):
            return [{"key": "", "level": "none", "text": "自動檢查用的小模型還沒裝，這支沒檢查"}]
        folder = self.store.scene_dir(film["id"], sc["id"], "takes")
        rows = self.quiz(qa.job(self.store, film, sc, i, lib, t), folder, tid)
        self.store.patch_take(tid, sheet=self.picture(folder, tid + "_sheet"))
        self.mend(sc["cuts"][i], sc.get("lines"), t, rows)
        return rows

    def quiz(self, job, folder, name):
        job.update(models=self.small(), pics=os.path.join(folder, name), limit=self.cfg.get("check") or {})
        rows = self.ask("qa.py", job, 600)
        for r in rows:
            if r.get("pic"):
                r["pic"] = self.picture(folder, name + r["pic"])
        return rows

    def picture(self, folder, mid):
        path = os.path.join(folder, mid + ".jpg")
        if not os.path.isfile(path):
            return None
        self.store.add_media(mid, "sheet", path, type="image/jpeg", size=os.path.getsize(path))
        return mid

    def mend(self, c, lines, t, rows):
        """能修就修：嘴整段慢幾格或快幾格，挪聲音就救得回來，不用重拍。"""
        r = next((r for r in rows if r["key"] == "lips" and r.get("fix")), None)
        video = self.store.media_path(t["id"])
        if not r or not video or t.get("shift"):
            return
        new = core.moved(lines, c, r["fix"])
        said = [l["id"] for l in core.lines_in(lines, c["in"], c["out"]) if l["kind"] == "say" and l.get("audio") and not (l.get("face") or "cam").startswith("off")]
        if any(l["id"] in said and l["at"] == o["at"] for l, o in zip(new, lines)):
            return                                     # 這句從上一個 cut 就開始講，單獨挪這邊會斷掉，留給你決定
        try:
            media.resound(video, media.mix(new, c["in"], c["in"] + t["frames"] / core.FPS, self.store.media_path))
        except (OSError, RuntimeError):                # 修不成就照原樣，那一行還是會叫你看
            return
        self.store.patch_take(t["id"], shift=r["fix"])
        r.update(level="ok", text="嘴比聲音%s %d 格，已經把聲音往%s挪 %d 格對上了" % (("慢", abs(r["fix"]), "後", abs(r["fix"])) if r["fix"] > 0 else ("快", abs(r["fix"]), "前", abs(r["fix"]))))

    # ------------------------------------------------------------ 修補
    def mode(self):
        """進階設定選的：all 都修、text 只貼字、off 不修。"""
        return {**core.TUNE, **(self.store.get("night") or {})}["mend"]

    def due(self, film, sc, i, lib, t):
        """這支該不該修、要不要重修。要就回傳修片單。"""
        job, was = fix.job(self.store, film, sc, i, lib, t, self.small(), self.mode()), t.get("fix") or {}
        return job if job["video"] and job["key"] != was.get("key") and (job["ready"] or not was) else None

    def stale(self):
        """沒事做的時候看一遍還用得到的片：字換過、圖剛傳到、修補的小模型剛裝好，就在背景重修。一次回一支，都好了就等下次有東西變。"""
        look = self.store.get("seq", 0), self.mode(), os.path.isfile(os.path.join(self.small(), fix.CUTOUT))
        if look == self.calm or look[1] == "off":
            return None
        self.calm = look                               # 看到一半出錯的話，等有東西變了再看，不要每三秒錯一次
        lib = self.store.library()[1]
        for film in self.store.each():
            if film["id"] == "F000":
                continue
            takes = self.store.takes(film["id"])
            for sc in film.get("scenes") or []:
                for i, c in enumerate(sc.get("cuts") or []):
                    mine = [t for t in core.takes_of(takes, sc, c) if t.get("state") == "done" and "qa" in t and t["id"] not in self.wait and t.get("verdict") != "fail"]
                    best = not c.get("all") and [t for t in mine if t.get("verdict") == "pass"]
                    for t in best or mine:
                        try:
                            if self.due(film, sc, i, lib, t):
                                self.calm = None
                                return t["id"], None
                        except Exception:              # 這支的資料怪怪的，不要讓別支也修不成
                            traceback.print_exc()
        return None

    def repair(self, tid):
        """能修就修：背景蓋回去、顏色拉回來、把字貼上去。修好的另外存一支，用哪一支你挑。"""
        t, film, sc, i, lib = self.find(tid)
        if sc is None or self.mode() == "off":
            return
        job, was = self.due(film, sc, i, lib, t), t.get("fix") or {}
        if not job:
            return
        new = {"id": "", "own": "", "did": [], "not": [{"key": "", "text": "修補用的小模型還沒裝，這支沒修"}]}
        if job["ready"]:
            try:
                new = self.make(t, film, sc, i, lib, job, was)
            except Exception as e:                     # 記下 key，同樣的東西不要一直重試
                traceback.print_exc()
                new = {**new, **was, "not": [{"key": "", "text": "修補沒跑成：%s" % str(e)[:120]}]}
        self.store.patch_take(tid, fix={**new, "key": job["key"]})
        self.tidy(tid, os.path.dirname(job["video"]), was.get("id"), new)

    def make(self, t, film, sc, i, lib, job, was):
        """真的去修。own 是「沒貼字、但背景或顏色修過」那份的名字，下一個 cut 接的是它；只貼字的沒有 own，接原來那支。"""
        new, folder, (w, h) = self.store.next_media(t["id"], "fix"), os.path.dirname(job["video"]), job["size"]
        at = lambda name: os.path.join(folder, new + name)
        same = bool(was.get("key")) and was["key"].split(".")[0] == job["key"].split(".")[0]      # 只有字換了：背景和顏色修出來跟上次一樣，不用換、也不用再檢查
        job.update(out=at(".mp4"), limit=self.cfg.get("mend") or {}, **({} if same else {"bare": at(".bare.mp4"), "tail": at("_tail.png"), "move_to": at(".move.mp4")}))
        got = self.ask("fix.py", job, 1800)
        own, rows = (was.get("own") or "", was.get("qa")) if same else (new if got["own"] else "", None)
        if got["did"]:
            self.store.add_media(new, "video", at(".mp4"), type="video/mp4", w=w, h=h, dur=round(t["frames"] / core.FPS, 2), size=os.path.getsize(at(".mp4")))
        if own == new:
            self.store.add_media(new + "_tail", "tail", at("_tail.png"), type="image/png", w=w, h=h, size=os.path.getsize(at("_tail.png")))
            try:                                       # 拿沒貼字的那份看，貼上去的字才不會被當成亂碼
                seen = self.quiz({**qa.job(self.store, film, sc, i, lib, t), "video": at(".bare.mp4") if os.path.isfile(at(".bare.mp4")) else at(".mp4"), "only": AGAIN}, folder, new)
                rows = sorted([r for r in t.get("qa") or [] if r["key"] not in AGAIN] + seen, key=lambda r: qa.RANK[r["level"]])
            except Exception:                          # 沒檢查成，就看原來那支的
                traceback.print_exc()
        return {"id": new if got["did"] else "", "own": own, "did": got["did"], "not": got["not"], **({"qa": rows} if rows else {})}

    def tidy(self, tid, folder, old, new):
        """這支片只留用得到的：修好的那支，和下一個 cut 要接的「沒貼字」那份。上次修的、修到一半關機留下來的，都收掉。最後一格的圖留著，下一個 cut 可能已經接了它。"""
        now, own, at = new["id"], new["own"], lambda name: os.path.join(folder, name)
        if old and old != now:
            if old == own and not os.path.isfile(at(own + ".bare.mp4")):      # 上次沒有字，修好的那支就是「沒貼字」的那份，換個名字留著
                try:
                    proc.swap(at(old + ".mp4"), at(old + ".bare.mp4"))
                except OSError:                        # 正在播，搬不動就抄一份
                    shutil.copyfile(at(old + ".mp4"), at(old + ".bare.mp4"))
            self.store.drop_media(old)
        for f in os.listdir(folder):
            stem = f.split(".")[0]
            if f.endswith(".mp4") and stem != now and (stem != own or f == own + ".mp4") and re.fullmatch(re.escape(tid) + r"_fix\d+", stem):
                proc.wipe(at(f))
                self.store.drop_media(stem)
