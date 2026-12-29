# -*- coding: utf-8 -*-
"""排隊檢查剛拍好的片。檢查本身在 qa.py，另外開一個低優先權的程式跑，只用處理器，不搶顯示卡。"""
import json
import os
import queue
import subprocess
import sys
import threading
import traceback

import core
import media
import proc

SLOW = 0x4000 if proc.WIN else 0                       # Windows 的「低於標準」優先權，你在用電腦時不會卡


class Checker:
    def __init__(self, cfg, store):
        self.cfg, self.store, self.q, self.over = cfg, store, queue.Queue(), threading.Event()
        self.now = ""

    def start(self):
        for t in self.store.takes():                   # 上次沒檢查完的補上
            if t.get("state") == "done" and "qa" not in t:
                self.q.put((t["id"], None))
        self.thread = threading.Thread(target=self.loop, daemon=True, name="check")
        self.thread.start()

    def stop(self):
        self.over.set()
        self.q.put(None)

    def busy(self):
        return bool(self.now) or not self.q.empty()

    def add(self, tid, again=None):
        self.q.put((tid, again))

    def loop(self):
        while not self.over.is_set():
            x = self.q.get()
            if not x:
                return
            self.now = x[0]
            try:
                rows = self.one(x[0])
                if rows is not None:
                    self.store.patch_take(x[0], qa=rows)
                    if x[1] and any(r["level"] == "bad" for r in rows):
                        x[1](x[0])
            except Exception as e:
                traceback.print_exc()
                self.store.patch_take(x[0], qa=[{"key": "", "level": "none", "text": "自動檢查沒跑成：%s" % str(e)[:120]}])
            finally:
                self.now = ""

    def one(self, tid):
        t = self.store.take(tid)
        film, lib = (self.store.film(t["film"])[1], self.store.library()[1]) if t else (None, None)
        sc, i = core.find(film, t["scene"], t["cut"]) if film else (None, -1)
        if sc is None:
            return None
        import qa
        job, small = qa.job(self.store, film, sc, i, lib, t), self.cfg.path("models", "check")
        if not os.path.isdir(small):
            return [{"key": "", "level": "none", "text": "自動檢查用的小模型還沒裝，這支沒檢查"}]
        job.update(models=small, pics=os.path.join(self.store.scene_dir(film["id"], sc["id"], "takes"), tid), limit=self.cfg.get("check") or {})
        p = subprocess.run([sys.executable.replace("pythonw", "python"), "-s", "-X", "utf8", os.path.join(core.ROOT, "home", "qa.py")], input=json.dumps(job, ensure_ascii=False).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600, creationflags=proc.HIDE | SLOW)
        if p.returncode:
            raise RuntimeError(p.stderr.decode("utf-8", "replace").strip().splitlines()[-1] if p.stderr.strip() else "沒說原因")
        rows = json.loads(p.stdout.decode("utf-8"))
        for r in rows:
            if r.get("pic"):
                r["pic"] = self.picture(job["pics"], tid + r["pic"])
        self.store.patch_take(tid, sheet=self.picture(job["pics"], tid + "_sheet"))
        self.mend(sc["cuts"][i], sc.get("lines"), t, rows)
        return rows

    def picture(self, at, mid):
        path = os.path.join(os.path.dirname(at), mid + ".jpg")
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
