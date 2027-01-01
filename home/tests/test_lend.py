# -*- coding: utf-8 -*-
"""代錄：沒有聲音引擎的那台出單，有引擎的那台照同一個 do_voice 錄，再收回來。引擎是假的，其他都是真的。"""
import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import numpy as np
    import media
    import engine
    import fakes
    import night
    import writer
    READY = True
except Exception:                                     # 少套件的電腦就跳過
    READY = False
import config  # noqa: E402
import core  # noqa: E402
import lend  # noqa: E402
from store import Store  # noqa: E402


@unittest.skipUnless(READY, "這台電腦少了要用的套件")
class LendTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = config.load("沒有這個檔")
        self.cfg["base"] = os.path.join(self.tmp.name, "home")
        self.s = Store(self.cfg.path("data"))
        self.addCleanup(self.s.db.close)
        p = self.s.path("library", "ACT01", "ACT01_M01.wav")
        os.makedirs(os.path.dirname(p))
        media.save(p, np.zeros(24000, np.float32) + 0.2, 24000)
        self.s.add_media("ACT01_M01", "voice", p, type="audio/wav", dur=1, nc=True, said="大家好")
        self.s.set("last:ACT01_M", 1)
        self.s.save_library({"v": 1, "people": [{"id": "ACT01", "sex": "F", "age": 30, "voice": {"chat": "ACT01_M01"}, "story": "很急的助理"}, {"id": "ACT02", "sex": "M"}],
                             "words": {}, "places": [{"id": "SET01", "name": "不用帶去"}]}, self.s.library()[0])
        line = {"kind": "say", "who": "ACT01", "how": "chat", "face": "cam", "dur": 1}
        self.s.save_film({"id": "F001", "title": "測試", "ratio": "9:16", "look": {}, "scenes": [
            {"id": "SC01", "title": "", "cuts": [], "lines": [{**line, "id": "L010", "text": "好", "at": 0.2, "mood": "快哭出來"}, {**line, "id": "L020", "text": "不要", "at": 2}]},
            {"id": "SC02", "title": "", "cuts": [], "lines": [{**line, "id": "L010", "text": "這場沒有單子", "at": 0}]}]}, self.s.film("F001")[0])

    def crew(self, cfg, voices):
        w = fakes.Writer()
        n = night.Night(cfg, self.s, fakes.Engine(os.path.join(self.tmp.name, "work")), voices, w, None, None, fakes.Sense())
        return n, w

    def test_the_old_machine_orders_and_the_other_one_records(self):
        here = config.load("沒有這個檔")
        here["base"], here["voice"] = self.cfg["base"], {**self.cfg["voice"], "borrow": "cloud"}
        self.assertTrue(lend.away(here) and not lend.away(self.cfg))
        n, w = self.crew(here, fakes.Voices())
        self.s.add_job("F001", "voice", "v1", scene="SC01", line="L010")
        self.s.add_job("F001", "voice", "v2", scene="SC01", line="L020")
        self.s.add_job("", "voice", "v3", person="ACT01", count=2, text="低一點")
        self.s.add_job("F001", "voice", "v4", scene="SC01", line="L999")           # 那句已經刪掉了：不帶去，單子劃掉
        for j in self.s.jobs("queued"):
            n.small(j)
        self.assertEqual([(j["state"], j["say"], j["away"]) for j in self.s.jobs()], [("queued", lend.WAIT, True)] * 4, "這台不會自己去開引擎，也不算失敗")
        self.assertFalse(n.voices.up)
        self.assertFalse([j for j in self.s.jobs("queued") if j.get("after", 0) <= night.now()], "不會每一圈都再試")

        box = os.path.join(self.tmp.name, "box")
        w.ways = lambda want, story, man: [["低低的", "a low voice"], ["很急", "in a hurry"]]
        pack, count = lend.out(here, self.s, box, w)
        self.assertEqual(count, 3)
        with zipfile.ZipFile(pack) as z:
            o, names = json.loads(z.read("order.json").decode("utf-8")), z.namelist()
        self.assertEqual(([s["id"] for s in o["films"]["F001"]["scenes"]], [p["id"] for p in o["library"]["people"]], "places" in o["library"]), (["SC01"], ["ACT01"], False), "只帶用得到的")
        self.assertEqual((o["en"], o["jobs"][2]["ways"][0][1], "media/ACT01_M01.wav" in names), ({core.TONE + "快哭出來": "EN(%s快哭出來)" % core.TONE}, "a low voice", True))
        self.assertEqual([(j["id"], j.get("sent"), j["say"]) for j in self.s.jobs()], [(k, o["id"], lend.SENT) for k in ("v1", "v2", "v3")])
        self.assertEqual(len(self.s.jobs()), 3)
        self.assertEqual(lend.out(here, self.s, box, w), (None, 0), "交出去的不會再交一次")

        # 有引擎的那台：另一個資料夾、自己的設定，什麼都不知道，只有那一包
        there = config.load("沒有這個檔")
        there["base"] = os.path.join(self.tmp.name, "cloud")
        made = []

        class Voices(fakes.Voices):
            def __init__(self, cfg, store):
                super().__init__()
                self.store = store

            def line(self, l, person, start, mood=""):
                made.append((l["id"], person["id"], start, mood, bool(self.store.media_path(person["voice"]["chat"]))))
                if l["id"] == "L020":
                    raise RuntimeError("唸出來是空的，換個寫法再試")
                yield from super().line(l, person, start, mood)

            def invent(self, person, want="", way=None, like=None):
                mid = self.store.next_media(person["id"], "M")
                path = self.store.path("library", person["id"], mid + ".wav")
                os.makedirs(os.path.dirname(path), exist_ok=True)
                media.save(path, np.zeros(12000, np.float32) + 0.1, 24000)
                self.store.add_media(mid, "voice", path, type="audio/wav", dur=0.5, nc=True, tone=like[0])
        said = []
        packs = lend.do(there, pack, os.path.join(self.tmp.name, "back"), (engine.Engine, Voices, writer.Writer), said.append)
        self.assertEqual(made, [("L010", "ACT01", 0, "EN(快哭出來)", True), ("L020", "ACT01", 0, "", True)], "語氣是這台先翻好帶去的，參考錄音也在")
        self.assertEqual(len(said), 3)
        self.assertEqual(lend.do(there, pack, os.path.join(self.tmp.name, "back"), (engine.Engine, Voices, writer.Writer), said.append), packs, "再跑一次不會重錄")
        self.assertEqual(len(made), 2)

        self.s.drop_job("v3")                          # 等的時候他把編聲音那張取消了：回來的不收
        self.assertEqual(lend.into(here, self.s, packs, said.append), (2, 1))
        got = self.s.media("F001_SC01_L010_V", "voice")
        self.assertEqual([(m["id"], m["by"], m["mood"], m["path"]) for m in got], [("F001_SC01_L010_V%02d" % k, "acting", "快哭出來", "films/F001/SC01/sound/F001_SC01_L010_V%02d.wav" % k) for k in (1, 2)])
        self.assertTrue(all(self.s.media_path(m["id"]) for m in got))
        self.assertEqual([(j["id"], j["state"], j["say"]) for j in self.s.jobs()], [("v2", "failed", "唸出來是空的，換個寫法再試")])
        self.assertEqual(len(self.s.media("ACT01_M", "voice")), 1)

    def test_a_big_order_comes_back_in_small_packs(self):
        keep, to = os.path.join(self.tmp.name, "keep"), os.path.join(self.tmp.name, "to")
        os.makedirs(keep)
        os.makedirs(to)
        for k in range(3):
            with open(os.path.join(keep, "X_V0%d.wav" % k), "wb") as f:
                f.write(os.urandom(lend.PART // 2 + 10))
            with open(os.path.join(keep, "j%d.json" % k), "w", encoding="utf-8") as f:
                json.dump({"id": "j%d" % k, "media": [{"id": "X_V0%d" % k, "kind": "voice"}]}, f)
        packs = lend.parcel(keep, "t", to)
        self.assertEqual([os.path.basename(p) for p in packs], ["back_t_01.zip", "back_t_02.zip", "back_t_03.zip"])
        with zipfile.ZipFile(packs[1]) as z:
            self.assertEqual((sorted(z.namelist()), [r["id"] for r in json.loads(z.read("back.json"))["jobs"]]), (["X_V01.wav", "back.json"], ["j1"]))


if __name__ == "__main__":
    unittest.main()
