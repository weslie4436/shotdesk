# -*- coding: utf-8 -*-
"""排演用的替身：假引擎、假配音、假副導、假的「你在不在電腦前」。測試和排演共用。"""
import datetime
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import engine as eng  # noqa: E402
import media  # noqa: E402
import models  # noqa: E402
import proc  # noqa: E402


def touch(path):
    """放一個空檔，當作抓好了。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "a").close()


def stock(cfg, *codes):
    """假裝這幾組模型抓好了：檔名對、內容是空的。不指定就是「一定要」的加上每個位子現在選的那顆。"""
    t = models.table()
    files = [f for f in t["files"] if f["set"] in codes] if codes else [f for f in t["files"] if next(s for s in t["sets"] if s["key"] == f["set"])["when"] == "must"] + [f for r in t["roles"] for f in models.pick(cfg, r["key"], t)["files"]]
    for f in files:
        if f.get("ollama"):
            name, _, tag = f["ollama"].partition(":")
            touch(cfg.path("models", "ollama", "manifests-v2", "ollama.com", "library", name, tag))
        else:
            touch(os.path.join(models.folder(cfg, f), models.base(f).replace("*", "x")))


class Sense:
    def __init__(self):
        self.away, self.gpu, self.at, self.on, self.disk = 60, False, datetime.datetime(2026, 12, 30, 1, 0), None, 100

    def idle(self):
        return self.away

    def busy(self):
        return self.gpu

    def clock(self):
        return self.at

    def awake(self, on):
        self.on = on

    def space(self, path):
        return self.disk


class Engine:
    """假引擎：收工作單，吐出對的格數。die 是接下來幾次要當掉，bad 是哪個 cut 的工作單要退件，hate 是看到哪種節點就當掉。"""

    def __init__(self, work):
        self.work, self.up, self.die, self.bad, self.sheets, self.starts, self.level, self.hook = work, False, 0, None, [], 0, 0, None
        self.stops, self.hate = 0, ""

    def alive(self):
        return self.up

    def start(self):
        if not self.up:
            for d in ("input", "output"):
                shutil.rmtree(os.path.join(self.work, d), ignore_errors=True)
                os.makedirs(os.path.join(self.work, d))
            self.up, self.starts = True, self.starts + 1

    def stop(self):
        self.stops += self.up
        self.up = False

    def step_down(self):
        self.level += 1

    def put(self, path, name):
        shutil.copy(path, os.path.join(self.work, "input", name))
        return name

    def run(self, graph, on=None, stall=0):
        assert self.up, "引擎沒開就送工作單"
        for x in graph.values():                      # 工作單上寫的素材都要真的在資料夾裡
            f = x["inputs"].get("image") if x["class_type"] == "LoadImage" else x["inputs"].get("audio") if x["class_type"] == "LoadAudio" else x["inputs"].get("file") if x["class_type"] == "LoadVideo" else None
            assert f is None or os.path.isfile(os.path.join(self.work, "input", f)), "少素材 " + str(f)
        self.sheets.append(graph)
        if self.die or self.hate in {x["class_type"] for x in graph.values()}:
            self.die = max(0, self.die - 1)
            self.up = False
            raise proc.Dead("假裝當機")
        text = " ".join(str(x["inputs"].get("prompt") or "") for x in graph.values())
        if self.bad and self.bad in text:
            raise eng.Refused("假裝退件")
        if on:
            on(0.5)
            on(1.0)
        n = next((x["inputs"]["length"] for x in graph.values() if "length" in x["inputs"]), 0) or sum(x["class_type"] == "SaveImage" for x in graph.values())
        out = []
        for k in range(n):
            p = os.path.join(self.work, "output", "%03d_%05d.png" % (len(self.sheets), k))
            Image.new("RGB", (96, 160), (k % 256, 90, 120)).save(p, compress_level=0)
            out.append(p)
        if self.hook:
            self.hook()
        return out


class Voices:
    def __init__(self):
        self.up, self.last = False, None

    def loaded(self):
        return self.up

    def stop(self):
        self.up = False

    def invent(self, person, want="", way=None, like=None):
        self.up, self.last = True, person["id"]
        self.made = getattr(self, "made", []) + [(person["id"], want, way) + ((like,) if like else ())]

    def line(self, l, person, start, mood=""):
        """跟真的一樣：表演聲音兩個版本，標了注音的多一個基本聲音。"""
        self.up, self.last, self.mood = True, (l, person), mood
        for by in ["acting", "acting"] + ["basic"] * ("[:" in (l.get("spell") or "")):
            yield np.zeros(24000, np.float32) + 0.1, {"by": by, "nc": by == "acting"}

    def listen(self, items, split=None):
        """耳朵：都聽得到，字都對。"""
        return {"rows": [{"miss": [], "more": [], "heard": t} for _, t in items]}

    def alike(self, l, person, path, again=0):
        """照他自己演的那段換聲音：長度跟他錄的一樣。"""
        self.up, self.last = True, (l, person, path, again)
        yield media.load(path, 24000)[:, 0], {"by": "alike", "nc": True}


class Writer:
    def __init__(self):
        self.up, self.asked, self.memo, self.dead = False, [], {}, False

    def loaded(self):
        return self.up

    def stop(self):
        self.up = False

    def known(self, text):
        return self.memo.get(text)

    def english(self, text):
        if self.dead:
            raise proc.Dead("副導開不起來")
        self.up = True
        self.asked.append(text)
        self.memo[text] = "EN(%s)" % text.replace("動作", "act")
        return self.memo[text]

    def ways(self, want="", story="", man=False, n=4):
        if self.dead:
            raise proc.Dead("副導開不起來")
        self.up = True
        return [["講法%d" % k, "WAY%d(%s|%s)" % (k, want, story)] for k in range(1, 3)]

    def ask(self, system, user, warm=0.3, wait=600, images=None, most=1600):
        """看影片用的：有圖就一張一行，沒圖就寫總結。"""
        self.up = True
        return "\n".join("%d 秒｜左邊的人右手往前推" % k for k in range(len(images))) if images else "這段在演：一個人推了另一個人。\n畫面：全身，機器不動。\n為什麼有感覺：推之前停了一下。\n照著做：出手前先停 1 秒；推到的那一下切到近的；切過去之後安靜 2 秒。"

    def script(self, idea, people=(), title="", **more):
        self.up = True
        self.wrote = {"idea": idea, "title": title, **more}
        return "△ " + (idea or more.get("now") or "")


class Check:
    """假檢查：bad 裡面的 take 說明顯壞掉。"""

    def __init__(self, store):
        self.store, self.bad, self.seen, self.late = store, set(), [], set()

    def busy(self):
        return False

    def settled(self, tid):
        return tid not in self.late

    def add(self, tid, again=None):
        self.seen.append(tid)
        if tid in self.bad and again:
            again(tid)

    def look(self, writer, stop):
        pass
