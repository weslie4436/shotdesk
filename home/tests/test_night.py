# -*- coding: utf-8 -*-
"""跑一整個假的夜晚：假引擎、假時鐘、假的「你在不在電腦前」，其他全部是真的（排程、資料庫、剪接、備份）。"""
import datetime
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import numpy as np
    from PIL import Image
    import media
    READY = bool(shutil.which("ffmpeg") or media.tool("ffmpeg"))
except Exception:                                     # 沒裝剪接工具的電腦就跳過這一份
    READY = False
import config  # noqa: E402
import core  # noqa: E402
import engine as eng  # noqa: E402
import proc  # noqa: E402
from store import Store  # noqa: E402

if READY:
    import night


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
    """假引擎：收工作單，吐出對的格數。die 是接下來幾次要當掉，bad 是哪個 cut 的工作單要退件。"""

    def __init__(self, work):
        self.work, self.up, self.die, self.bad, self.sheets, self.starts, self.level, self.hook = work, False, 0, None, [], 0, 0, None
        self.stops = 0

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

    def run(self, graph, on=None):
        assert self.up, "引擎沒開就送工作單"
        for x in graph.values():                      # 工作單上寫的素材都要真的在資料夾裡
            f = x["inputs"].get("image") if x["class_type"] == "LoadImage" else x["inputs"].get("audio") if x["class_type"] == "LoadAudio" else x["inputs"].get("file") if x["class_type"] == "LoadVideo" else None
            assert f is None or os.path.isfile(os.path.join(self.work, "input", f)), "少素材 " + str(f)
        self.sheets.append(graph)
        if self.die:
            self.die -= 1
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
        self.up = False

    def loaded(self):
        return self.up

    def stop(self):
        self.up = False

    def line(self, l, person, start):
        self.up = True
        for k in range(2):
            yield np.zeros(24000, np.float32) + 0.1, {"by": "basic", "nc": False}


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

    def script(self, idea, people, title):
        self.up = True
        return "△ " + idea


class Check:
    """假檢查：bad 裡面的 take 說明顯壞掉。"""

    def __init__(self, store):
        self.store, self.bad, self.seen = store, set(), []

    def busy(self):
        return False

    def add(self, tid, again=None):
        self.seen.append(tid)
        if tid in self.bad and again:
            again(tid)

    def look(self, writer, stop):
        pass


@unittest.skipUnless(READY, "這台電腦還沒裝剪接工具")
class NightTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.was, core.R["sizes"]["9:16"] = core.R["sizes"]["9:16"], [96, 160]
        self.s = Store(os.path.join(self.tmp.name, "data"))
        self.e, self.v, self.w, self.see, self.check = Engine(os.path.join(self.tmp.name, "work")), Voices(), Writer(), Sense(), Check(self.s)
        self.saved = []
        self.n = night.Night(config.load("沒有這個檔"), self.s, self.e, self.v, self.w, self.check, lambda: self.saved.append(1) or "備份好了", self.see)
        for k in "ABCD":
            self.pic("F001_SC01_%s_U000%s" % ("C010", k.lower()))

    def tearDown(self):
        core.R["sizes"]["9:16"] = self.was
        self.s.db.close()
        self.tmp.cleanup()

    def pic(self, mid):
        p = os.path.join(self.s.scene_dir("F001", "SC01", "stills"), mid + ".png")
        Image.new("RGB", (120, 200), (200, 180, 160)).save(p)
        self.s.add_media(mid, "still", p, type="image/png")

    def cut(self, n, **more):
        a = (n - 1) * 3
        return {"id": "C%03d" % (n * 10), "in": a, "out": a + 3, "act": "動作%d" % n, "cam": "A", "move": "still", "who": [], "link": "none", "first": "F001_SC01_C010_U000a", "last": "F001_SC01_C010_U000b",
                "refs": {}, "route": "fl", "lock": True, "note": "", "block": None, **more}

    def film(self, *cuts):
        rev = self.s.film("F001")[0]
        self.s.save_film({"id": "F001", "title": "測試", "ratio": "9:16", "look": {}, "scenes": [{"id": "SC01", "title": "", "lines": [], "cuts": list(cuts)}]}, rev)

    def go(self, most=60):
        """一直做到沒事做為止，回傳照順序拍出來的 take。"""
        for _ in range(most):
            if not self.n.step():
                break
        return ["%s_%d" % (t["cut"], t["n"]) for t in sorted(self.s.takes("F001"), key=lambda t: t["made"])]

    # ------------------------------------------------------------
    def test_whole_night(self):
        self.film(self.cut(1), self.cut(2, link="still", first=None))
        self.assertEqual(self.go(), ["C010_1", "C020_1", "C010_2", "C020_2"])       # 每個 cut 先都有第 1 支
        t = self.s.takes("F001")[0]
        self.assertEqual((t["state"], t["frames"], t["head"]), ("done", 72, 0))
        self.assertEqual(self.s.takes("F001", "SC01", "C020")[0]["head"], 1)         # 接前一張圖，第一格剪掉
        self.assertEqual(media.count(self.s.media_path(t["id"])), 72)
        self.assertAlmostEqual(media.seconds(self.s.media_path(t["id"])), 3, delta=0.06)
        self.assertTrue(self.s.media_path(t["tail"]))
        self.assertIn("EN(act1)", t["prompt"])
        self.assertFalse(t["zh"])
        self.assertEqual((self.n.run, self.e.up, self.saved), (None, False, [1]))     # 收工：引擎關掉、備份過
        self.assertIn("今晚拍了 4 支", self.n.info)
        self.assertEqual(self.go(), ["C010_1", "C020_1", "C010_2", "C020_2"])       # 都在等你挑，不會再拍
        self.assertIn("今晚拍了 4 支", self.n.info)

    def test_only_at_night_and_only_when_you_are_away(self):
        self.film(self.cut(1))
        self.see.at = datetime.datetime(2026, 12, 30, 14, 0)
        self.assertEqual(self.go(), [])
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 2, 0), 3
        self.assertEqual(self.go(), [])
        self.assertIn("離開電腦 15 分鐘", self.n.info)
        self.see.away, self.see.gpu = 20, True
        self.assertEqual(self.go(), [])
        self.assertIn("別的程式", self.n.info)
        self.n.go()                                   # 你按了現在就跑，就不管這些
        self.see.away = 0
        self.assertEqual(self.go(), ["C010_1", "C010_2"])

    def test_you_come_back_and_leave_again(self):
        self.film(self.cut(1), self.cut(2))
        self.e.hook = lambda: setattr(self.see, "away", 0)
        self.assertEqual(self.go(), ["C010_1"])       # 拍到一半的那支拍完才停
        self.assertEqual((bool(self.n.run), self.e.up), (True, False))
        self.see.away = 8
        self.assertEqual(self.go(), ["C010_1"])
        self.e.hook, self.see.away = None, 16
        self.assertEqual(len(self.go()), 4)

    def test_morning_stops_it(self):
        self.film(self.cut(1), self.cut(2))
        self.e.hook = lambda: setattr(self.see, "at", datetime.datetime(2026, 12, 30, 7, 31))
        self.assertEqual(self.go(), ["C010_1"])
        self.assertIsNone(self.n.run)
        self.assertIn("明晚接著拍", self.n.info)
        self.see.at, self.e.hook = datetime.datetime(2026, 12, 31, 1, 0), None
        self.assertEqual(self.go(), ["C010_1", "C020_1", "C020_2"])                  # C010 有一支在等你挑了，先不多拍

    def test_crash_retries_without_using_your_tries(self):
        self.film(self.cut(1, takes=1))
        self.e.die = 2
        self.assertEqual(self.go(), ["C010_1"])
        t = self.s.takes("F001")[0]
        self.assertEqual((t["state"], self.e.level, len(self.e.sheets)), ("done", 2, 3))

    def test_always_crashing_cut_does_not_block_the_others(self):
        self.film(self.cut(1), self.cut(2, takes=1))
        self.e.die = 3
        self.go()
        self.assertEqual([(t["cut"], t["state"]) for t in self.s.takes("F001")], [("C010", "error"), ("C020", "done")])
        self.assertIn("連當 3 次", self.s.takes("F001")[0]["say"])
        self.assertIn("1 支機器出錯", self.n.info)

    def test_refused_sheet_is_not_sent_again_tonight(self):
        self.film(self.cut(1), self.cut(2, takes=1))
        self.e.bad = "EN(act1)"
        self.go()
        self.assertEqual([(t["cut"], t["state"]) for t in self.s.takes("F001")], [("C010", "error"), ("C020", "done")])

    def test_three_bad_cuts_in_a_row_ends_the_night(self):
        self.film(*[self.cut(k) for k in (1, 2, 3, 4)])
        self.e.bad = "EN("
        self.go()
        for _ in range(5):
            self.n.step()                             # 收了就是收了，不會自己又開始
        self.assertEqual(len(self.s.takes("F001")), 3)
        self.assertIn("連續 3 個 cut 都出錯", self.n.info)
        self.assertEqual(self.s.jobs(), [])
        self.e.bad = None
        self.n.go()                                   # 你改好了，叫它再來
        self.go()
        self.assertEqual(sum(t["state"] == "done" for t in self.s.takes("F001")), 8)

    def test_chain_runs_in_one_night(self):
        self.film(self.cut(1, takes=1), self.cut(2, takes=1, link="take", auto=True, first=None), self.cut(3, takes=1, link="motion", auto=True, first=None))
        self.assertEqual(self.go(), ["C010_1", "C020_1", "C030_1"])
        a, b, c = self.s.takes("F001")
        self.assertEqual((b["src"], b["head"], c["src"], c["head"]), (a["id"], 1, b["id"], 22))
        self.assertEqual(media.count(self.s.media_path(c["id"])), 72)

    def test_chain_waits_for_your_pick(self):
        self.film(self.cut(1, takes=1), self.cut(2, takes=1, link="take", first=None))
        self.assertEqual(self.go(), ["C010_1"])
        self.s.judge("F001_SC01_C010_T01", "pass")
        self.assertEqual(self.go(), ["C010_1", "C020_1"])

    def test_waits_for_the_phone_to_send_pictures(self):
        self.film(self.cut(1, first="F001_SC01_C010_Uzzzz", takes=1), self.cut(2, takes=1))
        self.assertEqual(self.go(), ["C020_1"])
        self.assertIn("等圖從手機傳回家", self.n.info)
        self.pic("F001_SC01_C010_Uzzzz")
        self.assertEqual(self.go(), ["C020_1", "C010_1"])

    def test_cancelled_and_changed_cuts(self):
        self.film(self.cut(1, takes=1), self.cut(2, takes=1), self.cut(3, takes=1))
        self.assertTrue(self.n.step())
        self.n.cancel(next(j["id"] for j in self.s.jobs() if j["cut"] == "C020"))
        self.film(self.cut(1, takes=1), self.cut(2, takes=1), self.cut(3, takes=1, on=False), self.cut(4, takes=1))
        self.assertEqual(self.go(), ["C010_1", "C040_1"])                            # 半夜才補齊的也一起拍

    def test_broken_take_is_shot_again_but_not_forever(self):
        self.film(self.cut(1))
        self.check.bad = {"F001_SC01_C010_T%02d" % k for k in range(1, 9)}
        self.assertEqual(self.go(), ["C010_1", "C010_2", "C010_3"])

    def test_tonight_off_comes_back_by_itself(self):
        self.film(self.cut(1, takes=1))
        self.n.plan({"on": False})
        s = self.s.get("night")
        s["off_at"] = datetime.datetime(2026, 12, 29, 23, 0).timestamp() * 1000
        self.s.set("night", s)
        self.assertEqual(self.go(), [])
        self.see.at = datetime.datetime(2026, 12, 30, 8, 0)
        self.go()
        self.assertTrue(self.n.settings()["on"])
        self.see.at = datetime.datetime(2026, 12, 31, 1, 0)
        self.assertEqual(self.go(), ["C010_1"])

    def test_no_translator_still_shoots(self):
        self.film(self.cut(1, takes=1))
        self.w.dead = True
        self.go()
        t = self.s.takes("F001")[0]
        self.assertEqual((t["state"], t["zh"]), ("done", True))
        self.assertIn("動作1", t["prompt"])

    def test_free_sound_keeps_its_own(self):
        self.film(self.cut(1, takes=1, lock=False))
        self.go()
        self.assertTrue(any(x["class_type"] == "SaveAudio" for x in self.e.sheets[-1].values()))

    # ------------------------------------------------------------ 白天的小工作
    def test_small_jobs(self):
        self.film(self.cut(1, first=None, last=None, takes=1))
        d = self.s.film("F001")[1]
        d["scenes"][0]["lines"] = [{"id": "L010", "kind": "say", "who": "ACT01", "text": "好", "how": "chat", "face": "cam", "at": 0.2, "dur": 1}]
        self.s.save_film(d, self.s.film("F001")[0])
        self.see.at = datetime.datetime(2026, 12, 30, 15, 0)
        self.see.away = 0                             # 你在用電腦也可以做小工作，只要顯示卡沒人用
        self.s.add_job("F001", "write", "w1", scene="SC01", idea="她笑場")
        self.s.add_job("F001", "still", "s1", scene="SC01", cut="C010", which="first", count=4)
        self.s.add_job("F001", "voice", "v1", scene="SC01", line="L010")
        self.s.add_job("F001", "join", "j1")
        self.see.gpu = True
        self.go()
        self.assertEqual({j["id"]: j["state"] for j in self.s.jobs()}, {"w1": "queued", "s1": "queued", "v1": "queued"})      # 接片不用顯示卡，先做
        self.assertTrue(self.s.media_path("F001_X01"))
        self.see.gpu = False
        self.go()
        self.assertEqual([(j["id"], j["state"], j["result"]) for j in self.s.jobs()], [("w1", "done", "△ 她笑場")])
        self.assertEqual(sorted(m["id"] for m in self.s.media("F001_") if m["kind"] != "film" and "_U" not in m["id"]),
                         ["F001_SC01_C010_S01", "F001_SC01_C010_S02", "F001_SC01_C010_S03", "F001_SC01_C010_S04", "F001_SC01_L010_V01", "F001_SC01_L010_V02"])
        self.assertEqual(media.count(self.s.media_path("F001_X01")), 72)

    def test_one_heavy_program_at_a_time(self):
        self.film(self.cut(1, takes=1))
        self.v.up = True
        self.e.hook = lambda: self.assertEqual((self.v.up, self.w.up), (False, False))
        self.assertEqual(self.go(), ["C010_1"])

    def test_power_cut_in_the_middle(self):
        self.film(self.cut(1, takes=1))
        self.s.new_take("F001", "SC01", "C010", state="running")
        self.s.add_job("F001", "video", scene="SC01", cut="C010", lap=0)
        self.s.patch_job(self.s.add_job("F001", "write", "w1", idea="x", scene="SC01")["id"], state="running")
        self.n = night.Night(config.load("沒有這個檔"), self.s, self.e, self.v, self.w, self.check, None, self.see)
        self.assertEqual(self.s.takes("F001")[0]["state"], "error")
        self.assertEqual(self.go(), ["C010_1", "C010_2"])
        self.assertEqual(self.s.jobs()[0]["state"], "done")

    def test_join_uses_pictures_for_missing_cuts(self):
        self.film(self.cut(1, takes=1), self.cut(2, first=None, last=None))
        self.go()
        self.s.judge("F001_SC01_C010_T01", "pass")
        self.s.add_job("F001", "join", "j1")
        self.go()
        m = self.s.media("F001_X")[0]
        self.assertEqual((m["hole"], m["dur"], media.count(self.s.media_path(m["id"]))), (["SC01 C020"], 6.0, 144))


if __name__ == "__main__":
    unittest.main()
