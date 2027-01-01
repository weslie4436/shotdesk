# -*- coding: utf-8 -*-
"""跑一整個假的夜晚：假引擎、假時鐘、假的「你在不在電腦前」，其他全部是真的（排程、資料庫、剪接、備份）。"""
import contextlib
import datetime
import inspect
import io
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
import graph  # noqa: E402
import models  # noqa: E402
import prompt  # noqa: E402
import room  # noqa: E402
from store import Store  # noqa: E402

if READY:
    import bed
    import fakes
    import night
    from fakes import Check, Engine, Sense, Voices, Writer


@unittest.skipUnless(READY, "這台電腦還沒裝剪接工具")
class NightTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.was, core.R["sizes"]["9:16"] = core.R["sizes"]["9:16"], [96, 160]
        self.s = Store(os.path.join(self.tmp.name, "data"))
        self.e, self.v, self.w, self.see, self.check = Engine(os.path.join(self.tmp.name, "work")), Voices(), Writer(), Sense(), Check(self.s)
        self.saved = []
        self.cfg = config.load("沒有這個檔")
        self.cfg["base"] = self.tmp.name               # 不要去看這台電腦真的裝了哪些模型
        fakes.stock(self.cfg)
        self.n = night.Night(self.cfg, self.s, self.e, self.v, self.w, self.check, lambda: self.backup(), self.see)
        self.n.heads.ask = lambda jobs, who, order: None                     # 假的圖上沒有臉，不要真的開程式去比
        for k in "ABCD":
            self.pic("F001_SC01_%s_U000%s" % ("C010", k.lower()))

    def backup(self, ok=True):
        self.saved.append(1)
        return ok, "備份好了" if ok else "備份的硬碟沒接上"

    def tearDown(self):
        core.R["sizes"]["9:16"] = self.was
        self.s.db.close()
        self.tmp.cleanup()

    def pic(self, mid, **more):
        p = os.path.join(self.s.scene_dir("F001", "SC01", "stills"), mid + ".png")
        Image.new("RGB", (120, 200), (200, 180, 160)).save(p)
        self.s.add_media(mid, "still", p, type="image/png", **more)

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
    def test_fast_first(self):
        """第 1 輪先用快速版；要的檔案沒抓就照正常的拍，不能整晚退件。"""
        self.film(self.cut(1))
        self.n.plan({"fast": True})
        self.go()
        self.assertEqual([bool(t.get("fast")) for t in self.s.takes("F001")], [False, False])
        self.assertEqual(self.n.status()["fast"], [])

        def shot(n, have, **say):
            """再拍一個 cut，回傳 (兩支各用哪種, 第一支的工作單)。"""
            self.film(self.cut(n))
            self.n.plan(say)
            self.n.fast_at, self.n.fast_is, self.see.at, k = time.time(), have, self.see.at + datetime.timedelta(days=1), len(self.e.sheets)
            self.go()
            return [t.get("fast") for t in self.s.takes("F001", "SC01", "C%03d" % (n * 10))], {x["class_type"]: x["inputs"] for x in self.e.sheets[k].values()}
        kinds, sheet = shot(2, ["turbo"])
        self.assertEqual((kinds, "UNETLoader" in sheet, "LoraLoaderModelOnly" in sheet, sheet["BasicScheduler"]["steps"]), (["turbo", ""], True, True, 8))
        kinds, sheet = shot(3, ["flash", "turbo"])                       # 兩種都有，先用規格指名的那一種
        self.assertEqual((kinds, sheet["HyperFlowSigmas"]["steps"], sheet["KSamplerSelect"]["sampler_name"]), (["flash", ""], 6, "euler"))
        self.assertIn("fl2va_hyperflow", sheet["HyperFlowLoader"]["unet_name"])
        self.assertFalse({"UNETLoader", "BasicScheduler", "EasyCache", "LoraLoaderModelOnly"} & set(sheet))
        self.assertEqual(shot(4, ["flash", "turbo"], by="turbo")[0], ["turbo", ""])       # 你選了另一種
        self.assertEqual(shot(5, ["flash"])[0], ["", ""])                                 # 你選的那種不見了：照正常的拍，不會自己換成另一種
        self.assertEqual(shot(6, ["flash"], fast=False)[0], ["", ""])

    def test_fast_breaks(self):
        """快速預覽在這台跑不起來：當一次就改照正常的拍，不能連錯三支就整晚收工，也不能害正常的被換成省記憶體設定。"""
        self.film(self.cut(1), self.cut(2), self.cut(3))
        self.n.plan({"fast": True})
        self.n.fast_at, self.n.fast_is, self.e.hate = time.time(), ["flash"], "HyperFlowLoader"
        self.assertEqual(self.go(), ["C010_1", "C020_1", "C030_1", "C010_2", "C020_2", "C030_2"])
        self.assertEqual({(t["state"], t["fast"]) for t in self.s.takes("F001")}, {("done", "")})
        self.assertEqual((self.e.level, sum(any(x["class_type"] == "HyperFlowLoader" for x in g.values()) for g in self.e.sheets), len(self.e.sheets)), (0, 1, 7))
        self.assertIn("快速預覽的 HyperFlow 跑不起來（假裝當機），今晚改照正常的拍", self.n.last)
        self.film(self.cut(4))                                            # 隔天再給它一次機會；兩種都有就換另一種
        self.n.fast_is, self.see.at = ["flash", "turbo"], self.see.at + datetime.timedelta(days=1)
        self.go()
        self.assertEqual([t["fast"] for t in self.s.takes("F001", "SC01", "C040")], ["turbo", ""])
        self.assertIn("HyperFlow 跑不起來", self.n.last)

    def test_fast_not_blamed(self):
        """這個 cut 自己有問題，照正常的拍也被退件：不能怪到快速預覽頭上，後面的 cut 照樣用它。"""
        self.film(self.cut(1), self.cut(2))
        self.n.plan({"fast": True})
        self.n.fast_at, self.n.fast_is, self.e.bad = time.time(), ["flash"], "EN(act1)"
        self.go()
        self.assertEqual([(t["state"], t["say"]) for t in self.s.takes("F001", "SC01", "C010")], [("error", "引擎不收：假裝退件")])
        self.assertEqual([t["fast"] for t in self.s.takes("F001", "SC01", "C020")], ["flash", ""])
        self.assertNotIn("HyperFlow", self.n.last)

    def test_pace(self):
        """一支幾分鐘：先用試跑的，拍滿 3 支改用自己的；3 秒的 cut 也是生滿 124 格，不能算成比較慢。"""
        self.assertEqual(self.s.pace(), 0)
        self.s.set("trial", {"per": 6.5})
        self.assertEqual(self.s.pace(), 6.5)
        for n, took in enumerate((300, 360, 900, 60)):
            t = self.s.new_take("F001", "SC01", "C010")
            self.s.patch_take(t["id"], state="done", took=took, frames=72, gen=124, made=n + 1, fast=n == 3)
        self.assertEqual(self.s.pace(), 6)

    def test_still_pace(self):
        """一張靜圖幾分鐘：照真的花的時間記，補臉多畫的也算。換一顆模型就重新量，換回來還記得。"""
        self.film(self.cut(1, first=None, on=False))
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        self.assertEqual(self.n.status()["still"], 0, "還沒出過，網頁自己粗估")
        clock, slow = [1000.0], self.e.run

        def run(order):
            clock[0] += 240                                             # 畫 4 張 4 分鐘
            return slow(order)

        def heads(jobs, *_):
            clock[0] += 120                                             # 補臉再 2 分鐘
            return []
        self.e.run, self.n.heads.after = run, heads
        with mock.patch.object(night.time, "time", lambda: clock[0]):
            self.s.add_job("F001", "still", "s1", scene="SC01", cut="C010", which="first", count=4)
            self.n.step()
        self.assertEqual(self.n.status()["still"], 1.5)
        self.cfg["models"]["still"], was = "別顆", self.cfg["models"]["still"]
        self.assertEqual(self.n.status()["still"], 0)
        self.cfg["models"]["still"] = was
        for took in (9, 2, 2):
            self.s.still_pace(was, took)
        self.assertEqual(self.n.status()["still"], 2, "有一批特別久，不影響")

    def test_rough(self):
        """看構圖的用另外一格選的模型：不比臉、不補臉，圖上記著，時間分開算。選角的單子不管怎麼寫，都用正式那顆。"""
        self.cfg["models"].update(rough="klein4", still="qwen21")
        fakes.stock(self.cfg)
        self.film(self.cut(1, first=None, on=False))
        self.cast({"id": "ACT01", "name": "甲", "sex": "F", "age": 30, "height": 160, "img": {"anchor_head": "ACT01_anchor_head"}, "local": False})
        self.see.at, self.see.away, looked = datetime.datetime(2026, 12, 30, 15, 0), 0, []
        self.n.heads.after = lambda made, *a: looked.append((len(made), a[-1])) or []
        use = {k: models.names(self.cfg, seat=k)["still"]["model"] for k in models.STILLS}
        self.assertNotEqual(use["rough"], use["still"])
        self.s.add_job("F001", "still", "s1", scene="SC01", cut="C010", which="first", count=2)
        self.s.add_job("F001", "still", "s2", scene="SC01", cut="C010", which="first", count=3, rough=True)
        self.s.add_job("", "still", "s3", person="ACT01", view="view_front", count=1, rough=True)
        self.go()
        drawn = [(use["rough"] in str(g), sum(x["class_type"] == "SaveImage" for x in g.values())) for g in self.e.sheets]
        self.assertEqual(drawn, [(True, 3), (False, 2), (False, 1)], "看構圖的先出")
        self.assertEqual(looked, [(2, False), (1, True)], "定裝照的表情不用跟原本一樣")
        pics = self.s.media("F001_SC01_C010_S")
        self.assertEqual([(m.get("rough", False), m["model"]) for m in pics], [(True, use["rough"])] * 3 + [(False, use["still"])] * 2)
        self.assertFalse(any(m.get("rough") for m in self.s.media("ACT01_S")))
        self.assertEqual(self.s.jobs(), [], "三張單子都做完了")
        # 兩格放同一顆，時間也分開記；那一格的檔沒抓齊，只有那種單子做不了
        self.cfg["models"]["still"] = "klein4"
        self.n.pace("rough", 0.4)
        self.n.pace("still", 3)
        self.assertEqual((self.n.status()["rough"] < 1, self.n.status()["still"]), (True, 3))
        self.cfg["models"]["rough"] = "klein9"
        self.s.add_job("F001", "still", "s4", scene="SC01", cut="C010", which="first", count=1, rough=True)
        self.s.add_job("F001", "still", "s5", scene="SC01", cut="C010", which="first", count=1)
        self.go()
        self.assertEqual([(j["id"], j["state"]) for j in self.s.jobs()], [("s4", "failed")])
        self.assertIn("看構圖的靜圖選的是 FLUX.2 klein 9B", self.s.jobs()[0]["say"])

    def test_last_frame_follows_a_real_first_frame(self):
        """正式的尾幀照挑好的首幀畫。首幀手上只有「看構圖」那張的話不照著畫，它的臉不算數；看構圖的尾幀就沒關係。"""
        fakes.stock(self.cfg)
        self.pic("F001_SC01_C010_S01", which="first", rough=True)
        self.pic("F001_SC01_C010_S02", which="first")
        got = []
        for first, rough in (("S01", False), ("S01", True), ("S02", False), ("", False)):
            self.film(self.cut(1, first=first and "F001_SC01_C010_" + first or None, on=False))
            text, pics = self.n.sheet({"id": "x", "kind": "still", "film": "F001", "scene": "SC01", "cut": "C010", "which": "last", **({"rough": True} if rough else {})})[:2]
            got.append(("opening frame" in text, any("_C010_" in str(x) for x in pics)))
        self.assertEqual(got, [(False, False), (True, True), (True, True), (False, False)])

    def test_two_people_need_a_model_that_can(self):
        """一次只畫得對一個人的那顆（2511），兩個人的格子不白畫，講清楚為什麼、去哪裡換。一個人的、換一顆模型的、人已經在首幀上的尾幀，照常。"""
        fakes.stock(self.cfg)
        fakes.stock(self.cfg, "qwen25")
        self.cfg["models"].update(still="qwen25", rough="klein4")
        both = lambda first=None: self.film(self.cut(1, who=["ACT01", "ACT02"], first=first, on=False, block={"first": [{"who": "ACT01", "mark": "seat", "pose": "sit"}, {"who": "ACT02", "mark": "seat2", "pose": "stand"}]}))
        both()
        ask = lambda n, **m: self.s.add_job("F001", "still", n, scene="SC01", cut="C010", count=1, **{"which": "first", **m})
        ask("s1")
        self.go()
        (j,) = self.s.jobs()
        self.assertEqual((j["state"], j["say"]), ("failed", "這一格有 2 個人，Qwen-Image-Edit 2511 一次只畫得對一個人（考過），所以沒有畫。到進階設定把「正式的靜圖」換一顆再出，或拆成一個人一個 cut"))
        self.assertEqual(self.e.sheets, [], "不要白畫")
        self.s.drop_job("s1")
        ask("s2", rough=True)                                                     # 看構圖的是另一顆
        self.go()
        self.pic("F001_SC01_C010_S90", which="first")
        for k, first in (("s3", "F001_SC01_C010_S90"), ("s4", "")):
            both(first) if first else self.film(self.cut(1, who=["ACT01"], first=None, on=False, block={"first": [{"who": "ACT01", "mark": "seat", "pose": "sit"}]}))
            ask(k, which="last" if first else "first")
            self.go()
        self.assertEqual((self.s.jobs(), len([g for g in self.e.sheets if any(x["class_type"] == "SaveImage" for x in g.values())])), ([], 3))

    def test_whole_night(self):
        self.film(self.cut(1), self.cut(2, link="still", first=None))
        made = self.go()
        self.assertEqual([(t["id"], t.get("say")) for t in self.s.takes("F001") if t["state"] != "done"], [])       # 哪一支沒拍成、為什麼，要看得到
        self.assertEqual(made, ["C010_1", "C020_1", "C010_2", "C020_2"])             # 每個 cut 先都有第 1 支
        t = self.s.takes("F001")[0]
        self.assertEqual((t["state"], t["frames"], t["head"]), ("done", 72, 0))
        self.assertEqual(self.s.takes("F001", "SC01", "C020")[0]["head"], 1)         # 接前一張圖，第一格剪掉
        self.assertEqual(media.count(self.s.media_path(t["id"])), 72)
        self.assertAlmostEqual(media.seconds(self.s.media_path(t["id"])), 3, delta=0.06)
        self.assertTrue(self.s.media_path(t["tail"]))
        self.assertIn("EN(act1)", t["prompt"])
        self.assertFalse(t["zh"])
        self.assertEqual((self.n.run, self.e.up, self.saved), (None, False, [1]))     # 收工：引擎關掉、備份過
        self.assertIn("拍了 4 支", self.n.info)
        self.assertEqual(self.go(), ["C010_1", "C020_1", "C010_2", "C020_2"])       # 都在等你挑，不會再拍
        self.assertIn("拍了 4 支", self.n.info)

    def test_he_changes_how_many(self):
        """進階設定：一晚拍幾支、同樣設定最多幾支、步數、加速、壞掉要不要當晚補拍，改了就算數。只送改過的那一個，別的不會被洗掉。"""
        self.assertEqual({k: self.n.settings()[k] for k in ("takes", "tries", "again", "cache", "steps", "fast")}, {"takes": 2, "tries": 3, "again": True, "cache": True, "steps": 20, "fast": False})
        kinds = lambda g: ({x["class_type"] for x in g.values()}, next(x["inputs"]["steps"] for x in g.values() if x["class_type"] == "BasicScheduler"))
        self.film(self.cut(1), self.cut(2, takes=1))
        self.n.plan({"takes": 3})
        self.assertEqual(self.go(), ["C010_1", "C020_1", "C010_2", "C010_3"])         # 第二個 cut 自己寫了 1 支，照它的
        self.assertTrue("EasyCache" in kinds(self.e.sheets[0])[0] and kinds(self.e.sheets[0])[1] == 20)
        self.n.plan({"steps": 30, "cache": False})
        self.film(self.cut(1), self.cut(2, takes=1), self.cut(3))
        self.see.at += datetime.timedelta(days=1)
        k = len(self.e.sheets)
        self.assertEqual(self.go()[4:], ["C030_1", "C030_2", "C030_3"])
        self.assertTrue("EasyCache" not in kinds(self.e.sheets[k])[0] and kinds(self.e.sheets[k])[1] == 30)
        self.assertEqual(self.n.settings()["takes"], 3)
        for t in self.s.takes("F001"):                                              # 全部判不行：同樣設定最多 3 支，滿了就卡住；放寬到 4 支就再給一次
            self.s.judge(t["id"], "fail", ["hand"])
        sc = self.s.film("F001")[1]["scenes"][0]
        state = lambda: core.state(self.s.film("F001")[1], sc, 0, self.s.takes("F001"), self.n.settings())
        self.assertEqual(state(), "stuck")
        self.n.plan({"tries": 4})
        self.assertEqual((state(), [x["cut"] for x in self.n.todo()]), ("fail", ["C010", "C020", "C030"]))
        for bad in ({"takes": True}, {"takes": "3"}, {"steps": None}, {"again": "no"}, {"cache": 0}):          # 亂送的不收
            was = self.n.settings()
            self.n.plan(bad)
            self.assertEqual({**self.n.settings(), "off_at": None}, {**was, "off_at": None}, bad)
        self.assertTrue(self.n.settings()["auto"])                                   # 寫戲一路做到看得到分鏡：主機只幫忙記著，讓每一台一樣
        self.n.plan({"auto": False})
        self.assertFalse(self.n.settings()["auto"])
        self.n.plan({"takes": 99, "tries": 0, "steps": 1})
        self.assertEqual([self.n.settings()[k] for k in ("takes", "tries", "steps")], [4, 1, 8])

    def test_backs_up_even_when_nothing_is_shot(self):
        """沒拍片的日子也要備份，一天一次；沒接硬碟就說一聲，一小時後再試。"""
        self.see.at = day = datetime.datetime(2026, 12, 29, 14, 0)
        said = lambda: self.n.status("F001")["saved"]["say"]
        self.assertFalse(self.n.step())
        self.assertEqual((self.saved, said()), ([1], ""))
        self.see.at = day + datetime.timedelta(hours=30)
        self.n.step()
        self.assertEqual(self.saved, [1], "東西沒變就不用再抄一次")
        self.film(self.cut(1))
        self.see.at = day + datetime.timedelta(hours=5)
        self.n.step()
        self.assertEqual(self.saved, [1], "一天一次就好")
        self.see.at, self.see.away = day + datetime.timedelta(hours=21), 1
        self.n.step()
        self.assertEqual(self.saved, [1], "你正在用電腦就先不要搶硬碟")
        good, self.see.away = self.backup, 60
        self.backup = lambda: good(False)
        self.n.step()
        self.n.step()
        self.assertEqual((self.saved, said()), ([1, 1], "備份的硬碟沒接上"))
        self.see.at += datetime.timedelta(minutes=61)
        self.backup = good
        self.n.step()
        self.assertEqual((self.saved, said()), ([1, 1, 1], ""))
        self.film(self.cut(2))
        self.see.at = day - datetime.timedelta(days=30)
        self.n.step()
        self.assertEqual(self.saved, [1, 1, 1, 1], "電腦的鐘以前快了一個月，調回來之後不能一個月都不備份")

    def test_locked_leftovers_do_not_fail_a_good_take(self):
        """防毒剛好開著一張暫存圖，刪不掉：片子照樣算拍好。"""
        self.film(self.cut(1))
        real = os.remove

        def remove(p, **k):
            if str(p).endswith((".png", ".wav")):
                raise PermissionError(13, "used by another process")
            return real(p, **k)
        with mock.patch("os.remove", remove):
            self.assertEqual(self.go(1), ["C010_1"])
        self.assertEqual(self.s.takes("F001")[0]["state"], "done")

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
        self.assertIn("拍了 1 支。時間到了，沒拍完的下一晚接著拍", self.n.info)
        self.see.at, self.e.hook = datetime.datetime(2026, 12, 31, 1, 0), None
        self.assertEqual(self.go(), ["C010_1", "C020_1", "C020_2"])                  # C010 有一支在等你挑了，先不多拍

    def at(self, day, h, m=0, beat=False):
        """跳到某個時間。beat 是主機照常報到過；沒有的話，中間那段就當它一直醒著。"""
        self.see.at = datetime.datetime(2026, 12, day, h, m)
        if beat:
            self.n.last_plan = 0
        self.go()
        return self.n.info

    def test_morning_says_why_nothing_was_shot(self):
        self.film(self.cut(1))
        self.see.away = 0
        self.assertIn("離開電腦 15 分鐘", self.at(30, 1))
        self.assertIn("離開電腦 15 分鐘", self.at(30, 7))
        self.assertEqual(self.at(30, 8), "昨晚一支都沒拍：你一直在用電腦")
        self.assertEqual(self.at(30, 15), "昨晚一支都沒拍：你一直在用電腦")
        self.see.away, self.see.gpu = 60, True
        self.at(31, 1)
        self.assertEqual(self.at(31, 8), "昨晚一支都沒拍：顯示卡一直有別的程式在用")
        self.film(self.cut(1, first=None))
        self.see.away = 0
        self.assertIn("今晚沒有要拍的", self.at(29, 1))
        self.see.gpu, self.see.away = False, 60
        self.at(29, 2)
        self.assertEqual(self.at(29, 8), "昨晚一支都沒拍：沒有料齊的 cut")

    def test_early_bird_still_sees_the_score(self):
        self.film(self.cut(1))
        self.assertIn("拍了 2 支", self.at(30, 1))
        self.see.away = 0                             # 六點起來用電腦，還在晚上的時間裡
        self.assertIn("拍了 2 支", self.at(30, 6))
        self.film(self.cut(1), self.cut(2))           # 又補了一個 cut，這時才說在等你離開
        self.assertIn("離開電腦 15 分鐘", self.at(30, 6, 30))
        self.assertNotIn("一支都沒拍", self.at(30, 8))

    def test_computer_was_off_at_night(self):
        self.film(self.cut(1), self.cut(2))
        self.see.away = 0
        self.at(29, 23, beat=True)
        self.assertIn("主機沒有在跑", self.at(30, 9, beat=True))          # 23:00 之後就睡著，早上才醒
        self.at(30, 23, beat=True)
        self.at(31, 3, 12, beat=True)
        self.assertIn("昨晚 03:12 起主機沒在跑", self.at(31, 9, beat=True))
        self.n.info = ""
        self.at(31, 21, beat=True)                    # 白天關機不用說
        self.assertEqual(self.n.info, "")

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

    def test_film_gone_meanwhile(self):
        """拿完清單、還沒打開那支，你剛好把它刪了：跳過就好，不要停二十秒喊「主機自己出錯了」。"""
        self.film(self.cut(1, takes=1))
        was = self.s.films
        self.s.films = lambda: [{"id": "F009"}] + was()
        self.assertEqual([x["film"] for x in self.n.todo()], ["F001"])
        self.assertEqual(self.go(), ["C010_1"])

    def test_shortened_cut_goes_on_from_the_kept_frame(self):
        """前半段好、後半段壞：剪短之後，後面從留下來的最後一格接，不能從壞掉的結尾接。"""
        self.film(self.cut(1, takes=1))
        self.go()
        self.s.judge("F001_SC01_C010_T01", "pass")
        for link, n, head in (("take", 48, 1), ("motion", 40, 22)):
            a, b = self.cut(1, takes=1), self.cut(2, takes=1, link=link, first=None)
            a["out"] = b["in"] = round(n / 24, 2)
            self.film(a, b)
            self.n.trims()                            # 還沒開拍，網頁上就先看得到要從哪一格接
            mid = "F001_SC01_C010_T01_tail%d" % n
            with Image.open(self.s.media_path(mid)) as im:
                self.assertAlmostEqual(im.convert("RGB").getpixel((40, 80))[0], n - 1, delta=3)
            self.go()
            t = self.s.takes("F001", "SC01", "C020")[-1]
            self.assertEqual((t["src"], t["first"], t["head"]), ("F001_SC01_C010_T01", mid, head))
            self.s.judge(t["id"], "fail", ["face"])
        move = self.s.media_path("F001_SC01_C010_T01").replace(".mp4", ".move40.mp4")
        self.assertEqual(media.count(move), 22)
        media.frame(move, 0, move + ".png")
        with Image.open(move + ".png") as im:
            self.assertAlmostEqual(im.convert("RGB").getpixel((40, 80))[0], 18, delta=3)

    def mend(self, tid, red, text=False):
        """假裝主機修過這支：畫面換成一塊單色，認得出後面接的是哪一份。text 表示還貼了字，多一份沒有字的留著給下一個 cut 接。"""
        t, src = self.s.take(tid), self.s.media_path(tid)
        new, n, at = tid + "_fix01", t["frames"], os.path.dirname(src)
        make = lambda x, r, n: media.ff("-f", "lavfi", "-i", "color=c=0x%02x4060:s=96x160:r=24" % r, "-frames:v", n, "-pix_fmt", "yuv420p", os.path.join(at, new + x))
        make(".mp4", 250 if text else red, n)
        if text:
            make(".bare.mp4", red, n)
        make(".move.mp4", red, 22)
        Image.new("RGB", (96, 160), (red, 64, 96)).save(os.path.join(at, new + "_tail.png"))
        self.s.add_media(new, "take", os.path.join(at, new + ".mp4"), type="video/mp4")
        self.s.add_media(new + "_tail", "tail", os.path.join(at, new + "_tail.png"), type="image/png")
        self.s.patch_take(tid, fix={"id": new, "own": new, "key": "a.b", "did": [{"key": "scene", "text": "蓋回來了"}], "not": []})
        return new

    def red(self, mid):
        with Image.open(self.s.media_path(mid)) as im:
            return im.convert("RGB").getpixel((40, 80))[0]

    def test_chain_goes_on_from_the_mended_one(self):
        """前一支修過：下一個 cut 接修好的那份，而且是還沒貼字的。你說要用原本的，就接原本的。剪短了，也從修好的那份裡拿那一格。"""
        tid = "F001_SC01_C010_T01"
        self.film(self.cut(1, takes=1))
        self.go()
        self.s.judge(tid, "pass")
        new = self.mend(tid, 200, text=True)
        for more, link, n, want, mid in (({}, "take", 72, 200, new + "_tail"), ({}, "motion", 72, 200, new + "_tail"), ({}, "take", 48, 200, new + "_tail48"), ({}, "motion", 48, 200, new + "_tail48"),
                                         ({"raw": [tid]}, "take", 72, 71, tid + "_tail"), ({"raw": [tid]}, "motion", 48, 47, tid + "_tail48")):
            a, b = self.cut(1, takes=1, **more), self.cut(2, takes=1, link=link, first=None)
            a["out"] = b["in"] = round(n / 24, 2)
            self.film(a, b)
            self.go()
            t = self.s.takes("F001", "SC01", "C020")[-1]
            self.assertEqual((t["src"], t["first"]), (tid, mid), (more, link, n))
            self.assertAlmostEqual(self.red(mid), want, delta=4, msg=str((more, link, n)))
            if link == "motion":
                move = self.n.moved(self.s.take(tid), mid, a)
                media.frame(move, 21, move + ".png")
                with Image.open(move + ".png") as im:
                    self.assertAlmostEqual(im.convert("RGB").getpixel((40, 80))[0], want, delta=4, msg=str((more, link, n)))
                self.assertEqual(media.count(move), 22)
            self.s.judge(t["id"], "fail", ["face"])

    def test_chain_waits_until_the_one_before_is_mended(self):
        """接前一支拍的：前一支還在檢查、還在修，就先拍別的，弄好再接。不能接到還沒修的，也不能整晚卡住。"""
        self.film(self.cut(1, takes=1), self.cut(2, takes=1, link="take", auto=True, first=None), self.cut(3, takes=1))
        self.check.late = {"F001_SC01_C010_T01"}
        self.assertEqual(self.go(5), ["C010_1", "C030_1"])
        self.assertIn("弄好就接著拍", self.n.info)
        self.assertTrue(self.n.force or self.n.run, "還沒收工")
        self.mend("F001_SC01_C010_T01", 180)
        self.check.late = set()
        self.assertEqual(self.go(), ["C010_1", "C030_1", "C020_1"])
        self.assertEqual(self.s.takes("F001", "SC01", "C020")[0]["first"], "F001_SC01_C010_T01_fix01_tail")

    def test_join_uses_the_mended_ones(self):
        """整支片接起來：修過的用修過的，你說要原本的那一支用原本的。"""
        a, b = self.cut(1, takes=1), self.cut(2, takes=1, raw=["F001_SC01_C020_T01"])
        self.film(a, b)
        self.go()
        for c in ("C010", "C020"):
            self.s.judge("F001_SC01_%s_T01" % c, "pass")
            self.mend("F001_SC01_%s_T01" % c, 220, text=True)
        self.s.add_job("F001", "join", "j1")
        self.go()
        out = self.s.media_path(self.s.media("F001_X")[0]["id"])
        for at, want in ((10, 250), (100, 28)):
            media.frame(out, at, out + ".png")
            with Image.open(out + ".png") as im:
                self.assertAlmostEqual(im.convert("RGB").getpixel((40, 80))[0], want, delta=6, msg=str(at))

    def test_remembers_where_it_was_shot(self):
        """修片要知道拍的那一刻是哪個機位、哪種燈光、用哪張空景。之後你把 cut 換了機位，也不能拿新的去對舊片。"""
        self.s.save_library({"v": 1, "people": [], "places": [{"id": "SET01", "name": "小新聞棚", "studio": "SET01", "img": {"B_L1": "SET01_B_L1"}}]}, self.s.library()[0])
        self.pic("SET01_B_L1")
        self.film(self.cut(1, takes=1, cam="B", move="hand"))
        self.go()
        w = self.s.takes("F001")[0]["where"]
        self.assertEqual((w["cam"], w["move"], w["act"], list(w["kept"])), ("B", "hand", "動作1", ["plate"]))
        with open(self.s.kept(w["kept"]["plate"]), "rb") as a, open(self.s.media_path("SET01_B_L1"), "rb") as b:
            self.assertEqual(a.read(), b.read(), "拍的時候那張空景要留一份")
        self.n.plan({"mend": "text"})
        self.assertEqual(self.n.settings()["mend"], "text")
        self.n.plan({"mend": "亂寫的"})
        self.assertEqual(self.n.settings()["mend"], "text")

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
        self.n.plan({"again": False})                                              # 進階設定把「當晚補拍」關掉：照原本的支數拍完就好
        self.film(self.cut(1), self.cut(2))
        self.see.at += datetime.timedelta(days=1)
        self.check.bad |= {"F001_SC01_C020_T%02d" % k for k in range(1, 9)}
        self.assertEqual(self.go()[3:], ["C020_1", "C020_2"])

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

    # ------------------------------------------------------------ 你選的模型還沒抓
    def lose(self, *seats):
        for k in seats:
            for f in models.pick(self.cfg, k)["files"]:
                if f.get("ollama"):
                    shutil.rmtree(self.cfg.path("models", "ollama"))
                else:
                    os.remove(models.where(self.cfg, f))

    def test_chosen_model_is_not_here(self):
        """選的那顆還沒抓：不開工、不拿別顆頂替、不記成拍壞，講得出少哪一顆；檔案一到就自己開拍。"""
        self.film(self.cut(1, takes=1))
        fakes.stock(self.cfg, "small")                 # 小一號的明明在，也不能自己換
        self.lose("fl")
        self.assertEqual(self.go(), [])
        why = "首尾幀影片選的是 H3 主線，還沒抓齊。在電腦上點「3 下載模型」，或到進階設定抓"
        self.assertEqual((self.n.info, self.n.held, self.e.sheets, [j["state"] for j in self.s.jobs()]), (why + "。今晚先不拍", why, [], ["queued"]))
        self.see.at = datetime.datetime(2026, 12, 30, 9, 0)
        self.go()
        self.assertEqual(self.n.last, "昨晚一支都沒拍：" + why)
        self.see.at = datetime.datetime(2026, 12, 31, 1, 0)
        fakes.stock(self.cfg)
        self.assertEqual(self.go(), ["C010_1"])

    def test_one_kind_is_not_here(self):
        """只少參考圖那一顆：首尾幀的照拍，參考圖的跳過，不算連續出錯，收工那句講得出來。"""
        self.film(self.cut(1, takes=1), *[self.cut(n, takes=1, route="ref", refs={"face": "F001_SC01_C010_U000c"}) for n in (2, 3, 4, 5)], self.cut(6, takes=1))
        self.lose("ref")
        self.assertEqual(self.go(), ["C010_1", "C060_1"])
        self.assertIn("拍了 2 支，4 支沒拍（參考圖影片選的是 H3 主線，還沒抓齊", self.n.last)
        self.assertNotIn("出錯", self.n.last)

    def test_switched_in_the_middle(self):
        """拍到一半換了一顆：下一支就用新的，每一支都記得自己是哪一顆拍的。"""
        self.cfg.file = os.path.join(self.tmp.name, "config.json")
        fakes.stock(self.cfg, "small")
        self.film(self.cut(1, takes=1), self.cut(2, takes=1))
        while not self.s.takes("F001", "SC01", "C010"):
            self.n.step()
        models.choose(self.cfg, "fl", "small")
        self.go()
        a, b = (self.s.takes("F001", "SC01", c)[0]["model"] for c in ("C010", "C020"))
        self.assertEqual((a, b), tuple(next(f["path"].split("/")[-1] for f in models.table()["files"] if f["set"] == s and f["as"] == "fl") for s in ("main", "small")))
        self.assertEqual([next(x["inputs"]["unet_name"] for x in g.values() if x["class_type"] == "UNETLoader") for g in self.e.sheets], [a, b])

    def test_small_jobs_without_their_model(self):
        self.film(self.cut(1, first=None, last=None, takes=1))
        self.see.at = datetime.datetime(2026, 12, 30, 15, 0)
        self.lose("still", "writer")
        self.s.add_job("F001", "write", "w1", scene="SC01", idea="她笑場")
        self.s.add_job("F001", "still", "s1", scene="SC01", cut="C010", which="first", count=4)
        self.go()
        self.assertEqual({j["id"]: (j["state"], j["say"][:20]) for j in self.s.jobs()}, {"w1": ("failed", "本地副導選的是 Gemma 4 12B，"[:20]), "s1": ("failed", "正式的靜圖選的是 FLUX.2 klein 4B，"[:20])})
        self.assertFalse(self.e.up or self.w.up)

    def test_script_gets_the_place_and_his_taste(self):
        """請副導寫的時候，它要拿得到：在哪個場景、現在什麼燈、每個機位拍得到哪裡、你改過的規則、要補齊的那份劇本。"""
        self.film(self.cut(1, first=None, last=None, takes=1))
        self.see.at = datetime.datetime(2026, 12, 30, 15, 0)

        def write(place, light, **more):
            rev, d = self.s.film("F001")[:2]
            d["scenes"][0].update(place=place, light=light, title="打斷")
            self.s.save_film(d, rev)
            self.s.add_job("F001", "write", "w%d" % len(self.s.jobs()), scene="SC01", **more)
            self.go()
            return self.w.wrote
        self.s.save_library({"v": 1, "people": [], "places": [{"id": "SET01", "name": "小新聞棚", "studio": "SET01", "img": {}}, {"id": "SET02", "name": "我的房間", "cams": [{"id": "P1", "name": "窗邊", "pic": "x"}]}, {"id": "SET21", "name": "小型銀行", "studio": "SET21"}],
                             "taste": "固定鏡位\n\n一直有人路過"}, self.s.library()[0])
        got = write("SET21", "L3", idea="有人插隊", sees={"A": ["teller", "cust"]}, text="行員：下一位。")
        self.assertEqual((got["idea"], got["title"], got["now"], [x for x in got["taste"] if x]), ("有人插隊", "打斷", "行員：下一位。", ["固定鏡位", "一直有人路過"]))
        self.assertEqual((got["place"].name, got["place"].sees["A"], got["place"].cam("櫃檯正面，不動")["id"]), ("小型銀行", ["二號窗口的行員", "二號窗口的客人"], "A"))
        self.assertTrue(got["place"].light.startswith("半夜"), got["place"].light)
        got = write("SET02", "L1", idea="停電了")
        self.assertEqual((got["place"].photo, [c["name"] for c in got["place"].cams], got["place"].sees, got["place"].light), (True, ["窗邊"], {}, ""))
        self.s.save_library({k: v for k, v in self.s.library()[1].items() if k != "taste"}, self.s.library()[0])
        got = write("SET01", "L2", idea="補妝", sees={"F": ["vanity"], "A": ["seat", "front"], "A2": ["seat", "deskR"]}, half={"A": ["front"]}, tiny={"A2": ["seat"]}, back={"A2": ["deskR"]})
        self.assertEqual((got["place"].tiny["A2"], got["place"].back["A2"], got["place"].clear({"id": "A"})), (["主播位"], ["桌子右邊"], ["主播位"]))
        self.assertEqual((got["taste"], got["place"].name, got["place"].sees["F"], got["place"].half["A"]), (None, "小新聞棚", ["化妝台前"], ["桌子前面"]))      # 沒改過規則就用規則表那份
        for lib in ({"v": 1, "people": []}, {"v": 1, "people": [], "places": []}):                                    # 選角資料裡還沒有場景清單（網頁只補給他看，沒存回家）：他選了教室就是教室，不能當成攝影棚
            self.s.save_library(lib, self.s.library()[0])
            got = write("SET11", "L1", idea="老師在上課", sees={"A": ["teach"]})
            self.assertEqual((got["place"].name, got["place"].air, got["place"].cams[0]["name"], got["place"].sees["A"]), ("高中教室（含走廊）", False, "從座位看講台", ["講台上"]))

    def test_writer_remembers_what_he_changed(self):
        """副導寫的那份，他改了哪一句，下一次寫之前先記下來；改過「想好的」那幾格，就照他的重寫。"""
        import craft
        self.film(self.cut(1, first=None, last=None, takes=1))
        self.see.at = datetime.datetime(2026, 12, 30, 15, 0)
        rows = "△ 老闆把鑰匙放在桌上。\n老闆：你到底想怎樣？\n客人：單子在這裡。\n備註：想好的｜東西：一串鑰匙。第一次放在桌上，最後被收走。\n備註：想好的｜最後：老闆把燈關掉。"
        self.w.script = lambda idea, people=(), title="", **more: self.w.__dict__.update(wrote={"idea": idea, **more}) or rows

        def write(script, idea):
            rev, d = self.s.film("F001")[:2]
            d["scenes"][0]["script"] = script
            self.s.save_film(d, rev)
            self.s.add_job("F001", "write", "r%d" % len(self.s.jobs()), scene="SC01", idea=idea)
            self.go()
            return self.w.wrote
        self.assertEqual(write("", "收店")["had"], {})
        self.assertEqual(write(rows, "收店")["had"], {})                  # 一個字都沒改：想看不一樣的，重新想
        got = write(rows.replace("老闆：你到底想怎樣？", "老闆：打烊了。").replace("把燈關掉", "把鐵門拉到一半"), "收店")
        self.assertEqual((got["had"]["最後"], len(got["had"])), ("老闆把鐵門拉到一半。", 2))
        self.assertEqual(craft.Skill(self.s.path("learned")).fixes(), ["你寫「老闆：你到底想怎樣？」，他改成「老闆：打烊了。」。"])
        self.assertIn("打烊了", got["skill"].brief({}, []))

    def test_watches_a_clip(self):
        """給副導看一段影片：還沒傳回來就等，看完存成一張卡，那段影片不會跟拍好的片子混在一起。"""
        import test_watch
        self.film(self.cut(1, first=None, last=None, takes=1))
        self.see.at = datetime.datetime(2026, 12, 30, 15, 0)
        self.s.add_job("F001", "watch", "v1", scene="SC01", ref="F001_Vabc", name="推一把", want="先停再推", **{"from": 2, "to": 8})
        self.go()
        self.assertEqual([(j["state"], j["say"]) for j in self.s.jobs()], [("queued", "影片還沒從手機傳回來")])
        os.makedirs(self.s.path("films", "F001", "refs"))
        self.s.add_media("F001_Vabc", "ref", test_watch.clip(self.s.path("films", "F001", "refs")))
        self.s.patch_job("v1", after=0)
        self.go()
        j = self.s.jobs()[0]
        self.assertEqual(j["state"], "done", j.get("say"))
        self.assertIn("影片的 2.0 到 8.0 秒", j["result"])
        with open(self.s.path("learned", "推一把.md"), encoding="utf-8-sig") as f:
            self.assertEqual(f.read(), j["result"])
        self.assertEqual(self.s.takes(), [])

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

    def test_his_own_words_for_a_tone(self):
        """清單上沒有的語氣他自己寫：副導先翻好，再開配音；副導不在就照中文給，不能默默丟掉。做好的那段記著是哪種語氣唸的。"""
        self.film(self.cut(1, first=None, last=None, takes=1, on=False))
        def ask(**more):
            d = self.s.film("F001")[1]
            d["scenes"][0]["lines"] = [{"id": "L010", "kind": "say", "who": "ACT01", "text": "好", "how": "chat", "face": "cam", "at": 0.2, "dur": 1, **more}]
            self.s.save_film(d, self.s.film("F001")[0])
            self.s.add_job("F001", "voice", "v1", scene="SC01", line="L010")
            self.go()
            m = self.s.media("F001_SC01_L010_V")[-1]
            return self.v.mood, m.get("how"), m.get("mood")
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        self.assertEqual(ask(), ("", "chat", None))
        self.assertEqual(self.w.asked, [], "沒寫就不用叫副導")
        self.assertEqual(ask(mood="快哭出來"), ("EN(快哭出來)", "chat", "快哭出來"))
        self.assertEqual(self.w.asked, [core.TONE + "快哭出來"])
        self.w.dead = True
        self.assertEqual(ask(how="rush", mood="壓著火"), ("壓著火", "rush", "壓著火"))

    def cast(self, *people):
        """選角板：每個人的錨點圖都放好。"""
        for p in people:
            for k, mid in p["img"].items():
                to = self.s.path("library", p["id"])
                os.makedirs(to, exist_ok=True)
                Image.new("RGB", (300, 400), (200, 180, 160)).save(os.path.join(to, mid + ".png"))
                self.s.add_media(mid, "still", os.path.join(to, mid + ".png"), type="image/png")
        self.s.save_library({"v": 1, "people": list(people), "places": []}, self.s.library()[0])

    def test_casting(self):
        """在本地重新出演員：排在一起的先一次翻完，圖放進那個人的資料夾，每一台都看得到。"""
        def person(i, **more):
            a = "ACT%02d" % i
            return {"id": a, "name": "演員%d" % i, "sex": "F", "age": 30, "height": 160, "wear": "動作%d" % i, "img": {"anchor_head": a + "_anchor_head", "view_front": a + "_view_front"}, **more}
        self.film(self.cut(1, first=None, last=None, takes=1, on=False))
        self.cast(person(1, build={"waist": 1, "hip": 0}), person(2), person(3, img={}))
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        for n, (who, view) in enumerate((("ACT01", "view_front"), ("ACT02", "view_front"), ("ACT03", "view_front"), ("ACT09", "view_front"), ("ACT02", "outfit"))):
            self.s.add_job("F001", "still", "p%d" % n, person=who, view=view, count=2, **({"text": "外套脫到一半"} if view == "outfit" else {}))
        self.go()
        self.assertEqual({j["id"]: (j["state"], j["say"]) for j in self.s.jobs()}, {"p2": ("failed", "還沒有頭部錨點，出來會是另一個人")})        # 不在的人直接收掉，沒有臉的講清楚
        self.assertEqual((self.w.asked, self.e.starts), (["動作1", "動作2", "外套脫到一半"], 1))     # 副導只開一次，引擎也只開一次
        made = {m["id"]: (m["view"], m["label"], m["w"], m["h"]) for m in self.s.media("ACT") if "_S" in m["id"]}
        self.assertEqual([m.get("build") for m in self.s.media("ACT01_S")], [{"waist": 1}] * 2, "照哪個身材畫的要記著")
        self.assertEqual(made, {"ACT01_S01": ("view_front", "", 880, 1184), "ACT01_S02": ("view_front", "", 880, 1184), "ACT02_S01": ("view_front", "", 880, 1184), "ACT02_S02": ("view_front", "", 880, 1184),
                                "ACT02_S03": ("outfit", "外套脫到一半", 880, 1184), "ACT02_S04": ("outfit", "外套脫到一半", 880, 1184)})
        self.assertTrue(self.s.media_path("ACT01_S01").startswith(self.s.path("library", "ACT01")))
        self.assertTrue({"ACT01_S01", "ACT02_S04"} <= {m["id"] for m in self.s.changes("F002", 0)["media"]})      # 開著別支片的手機也拿得到
        pics = [sum(x["class_type"] == "LoadImage" for x in g.values()) for g in self.e.sheets]
        self.assertEqual(pics, [2, 2, 2])             # 他的全身照和頭。雲端那張先推成他的身材才給（下面那條）
        self.s.add_job("", "voice", "v1", person="ACT02", count=3)
        self.s.add_job("", "voice", "v2", person="ACT09", count=3)
        self.s.add_job("", "voice", "v3", person="ACT02", count=2, text=" 低一點 ")
        rev, lib = self.s.library()
        lib["people"].append({"id": "ACT04", "name": "F004", "sex": "F", "height": 160, "story": " 手機成癮 "})
        self.s.save_library(lib, rev)
        self.s.add_job("", "voice", "v4", person="ACT04", count=2)      # 寫了背景和個性、或想要怎樣的聲音：先請副導拆成幾種講法，一個候選一種
        self.s.add_job("", "voice", "v5", person="ACT04", count=1, text="低一點")
        self.go()
        self.assertEqual([x for x in self.v.made if x[0] == "ACT04"], [("ACT04", "", 0, ["講法1", "WAY1(|手機成癮)"]), ("ACT04", "", 1, ["講法2", "WAY2(|手機成癮)"]), ("ACT04", "低一點", 0, ["講法1", "WAY1(低一點|手機成癮)"])])
        self.v.made = [x for x in self.v.made if x[0] != "ACT04"]
        self.assertEqual((self.v.made, [j["id"] for j in self.s.jobs()]), ([("ACT02", "", 0), ("ACT02", "", 1), ("ACT02", "", 2), ("ACT02", "低一點", 0, ["講法1", "WAY1(低一點|)"]), ("ACT02", "低一點", 1, ["講法2", "WAY2(低一點|)"])], ["p2"]))     # 編三個聲音給他挑，每個往不同方向；不在的人直接收掉

    def test_clothes_and_given_words(self):
        """服裝庫挑的那一套會放進引擎；給過英文的句子不去問副導；換上去的那張記得是哪一套。"""
        self.film(self.cut(1, first=None, last=None, takes=1, on=False))
        self.cast({"id": "ACT01", "name": "甲", "sex": "F", "age": 30, "height": 160, "wear": "白襯衫", "marks": "左臉有痣", "dress": "W01", "img": {"anchor_head": "ACT01_anchor_head"}, "local": False},
                  {"id": "ACT02", "name": "乙", "sex": "F", "age": 30, "height": 165, "img": {"anchor_head": "ACT02_anchor_head", "view_front": "ACT02_view_front"}, "local": True})
        os.makedirs(self.s.path("library", "W01"))
        Image.new("RGB", (200, 400), (40, 60, 90)).save(self.s.path("library", "W01", "W01_pic.png"))
        self.s.add_media("W01_pic", "still", self.s.path("library", "W01", "W01_pic.png"), type="image/png")
        rev, lib = self.s.library()
        self.s.save_library({**lib, "wardrobe": [{"id": "W01", "name": "藍套裝", "text": "藍色西裝", "sex": "F", "img": "W01_pic"}], "words": {"白襯衫": "a white shirt", "藍色西裝": "a navy suit"}}, rev)
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        self.s.add_job("", "still", "p1", person="ACT01", view="view_front", count=1)
        self.s.add_job("", "still", "p2", person="ACT02", view="outfit", wear="W01", count=1)
        self.go()
        self.assertEqual((self.s.jobs(), self.w.asked), ([], ["左臉有痣"]))
        self.assertEqual([sum(x["class_type"] == "LoadImage" for x in g.values()) for g in self.e.sheets], [2, 3])
        self.assertEqual([(m["view"], m["label"], m.get("wear")) for m in self.s.media("ACT") if "_S" in m["id"]], [("view_front", "", None), ("outfit", "藍套裝", "W01")])

    def test_pictures_to_copy_are_made_theirs_first(self):
        """模型照圖抄身材，所以雲端的全身照和衣服圖要先推成這個人的，才放進引擎。素材本身不動；定案的人那張全身照也不動。"""
        import test_body
        if not test_body.READY:
            self.skipTest("這台沒有 numpy、cv2")
        import cv2
        full = test_body.KIND["full"]
        self.film(self.cut(1, first=None, last=None, takes=1, on=False))
        self.cast(*({"id": "ACT0%d" % n, "name": "甲", "sex": "F", "age": 30, "height": 165, "build": full, "img": {"anchor_head": "ACT0%d_anchor_head" % n, "view_front": "ACT0%d_view_front" % n}, "local": n == 2} for n in (1, 2)))
        os.makedirs(self.s.path("library", "W01"))
        cut = int(test_body.FOOT - test_body.TALL * .87)
        old = {"ACT01_view_front": test_body.front(), "ACT02_view_front": test_body.front(), "W01_pic": test_body.front(head=False)[cut:]}
        for mid, im in old.items():
            to = self.s.media_path(mid) or self.s.path("library", "W01", "W01_pic.png")
            cv2.imencode(".png", im)[1].tofile(to)
            self.s.add_media(mid, "still", to, type="image/png")
        rev, lib = self.s.library()
        self.s.save_library({**lib, "wardrobe": [{"id": "W01", "name": "藍套裝", "text": "藍色西裝", "sex": "F", "img": "W01_pic"}]}, rev)
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        owns, real = [], self.n.heads.after                                      # 臉是他自己照片上的那幾張，比臉要拿那張照片當底，不能再貼
        self.n.heads.after = lambda made, who, new, draw=None, own=None, calm=False: (owns.append(own and os.path.basename(own)), self.assertTrue(calm, "定裝照"), real(made, who, new, draw, own, calm))[2]
        wide = lambda path, t=.5, top=0: test_body.wide(cv2.copyMakeBorder(cv2.imread(path), top, 0, 0, 0, cv2.BORDER_CONSTANT), t, test_body.BODY)      # noqa: E731
        for n, moved in ((1, True), (2, False)):
            self.s.add_job("", "still", "p%d" % n, person="ACT0%d" % n, view="outfit", wear="W01", count=1)
            self.go()
            own, suit = [os.path.join(self.e.work, "input", "s%d.png" % k) for k in (0, 1)]
            self.assertEqual(wide(own) > wide(self.s.media_path("ACT0%d_view_front" % n)) + 15, moved)
            self.assertGreater(wide(suit, top=cut), wide(self.s.media_path("W01_pic"), top=cut) + 15)
            self.assertNotIn("slack", self.s.media("ACT0%d_S" % n)[0])
            # 從他自己那張照片開始畫，只放開下巴以下：臉不用給它看，出來的圖要記著臉沒有重畫
            g = self.e.sheets[-1].values()
            self.assertEqual((self.s.media("ACT0%d_S" % n)[0].get("kept"), sum(x["class_type"] == "ReferenceLatent" for x in g), sum(x["class_type"] == "ImageCompositeMasked" for x in g)), ("head", 4, 1))
            self.assertTrue({"dress_base.png", "dress_mask.png", "dress_soft.png"} <= {x["inputs"]["image"] for x in g if x["class_type"].startswith("LoadImage")})
        for mid, im in old.items():
            self.assertTrue((cv2.imread(self.s.media_path(mid)) == im).all(), "素材不能被改到")
        # 出側面：從他自己的側面開始，可是那張穿的是舊衣服，不能給模型看，只給它看正面
        aside = self.s.path("library", "ACT02", "ACT02_view_side.png")
        cv2.imencode(".png", test_body.side())[1].tofile(aside)
        self.s.add_media("ACT02_view_side", "still", aside, type="image/png")
        rev, lib = self.s.library()
        lib["people"][1]["img"]["view_side"] = "ACT02_view_side"
        self.s.save_library(lib, rev)
        self.s.add_job("", "still", "p6", person="ACT02", view="view_side", count=1)
        self.go()
        g, m = self.e.sheets[-1].values(), self.s.media("ACT02_S")[-1]
        self.assertEqual((m["view"], m.get("kept"), sum(x["class_type"] == "ReferenceLatent" for x in g)), ("view_side", "head", 2))
        self.assertTrue((cv2.imread(os.path.join(self.e.work, "input", "s0.png")) == old["ACT02_view_front"]).all())
        self.assertTrue((cv2.imread(os.path.join(self.e.work, "input", "own0.png")) == test_body.side()).all())
        cv2.imencode(".png", test_body.room())[1].tofile(self.s.media_path("W01_pic"))                        # 認不出人站在哪裡：圖照出，但是要講
        self.s.add_job("", "still", "p3", person="ACT02", view="outfit", wear="W01", count=1)
        self.go()
        self.assertEqual([(m.get("slack"), m.get("kept")) for m in self.s.media("ACT02_S")], [(None, "head"), (None, "head"), (["ACT02"], "head")])
        # 有帽子、頭飾的衣服只能留臉。畫的人沒有五官，認不出臉：不能這樣畫，照原來的方法整張畫
        self.assertEqual([m.get("worn") for m in self.s.media("ACT02_S")], ["W01", None, "W01"])
        cv2.imencode(".png", old["W01_pic"])[1].tofile(self.s.media_path("W01_pic"))
        rev, lib = self.s.library()
        self.s.save_library({**lib, "wardrobe": [*lib["wardrobe"], {"id": "W02", "name": "女僕", "text": "黑色洋裝、白蕾絲頭飾", "sex": "F", "img": "W01_pic"}]}, rev)
        self.s.add_job("", "still", "p5", person="ACT02", view="outfit", wear="W02", count=1)
        self.go()
        self.assertEqual((self.s.media("ACT02_S")[-1].get("kept"), self.s.media("ACT02_S")[-1]["worn"]), (None, "W02"))
        cv2.imencode(".png", test_body.room())[1].tofile(self.s.media_path("ACT02_view_front"))               # 他自己那張認不出人站在哪裡：不能從那張開始，照原來的方法整張畫，臉要給它看
        self.s.add_job("", "still", "p4", person="ACT02", view="outfit", wear="W01", count=1)
        self.go()
        self.assertEqual((self.s.media("ACT02_S")[-1].get("kept"), sum(x["class_type"] == "ReferenceLatent" for x in self.e.sheets[-1].values()), any(x["class_type"] == "ImageCompositeMasked" for x in self.e.sheets[-1].values())), (None, 6, False))
        self.assertEqual(owns, ["ACT01_view_front.png", "ACT02_view_front.png", "ACT02_view_side.png", "ACT02_view_front.png", None, None], "整張重畫的，臉照樣要修")
        hat = prompt.Fit("ACT01_view_front")
        for keep, strip, want in (("face", "suit", ""), ("face", "", ""), ("face", "all", "ACT01_view_front.png")):
            hat.keep, hat.strip = keep, strip
            self.assertEqual(os.path.basename(self.n.own(hat)), want, "要戴上帽子的不比，額頭蓋住分數本來就會掉；拿掉帽子的要比")

    def test_models_that_edit_get_the_whole_photo(self):
        """會自己改照片的那幾顆換衣服：整張照片補寬就給它，沒有底圖、沒有鎖住的地方。臉是它畫的，照樣比、照樣修，圖上不能記成臉沒有動。"""
        import test_body
        if not test_body.READY:
            self.skipTest("這台沒有 numpy、cv2")
        import cv2
        self.film(self.cut(1, first=None, last=None, takes=1, on=False))
        self.cast({"id": "ACT01", "name": "甲", "sex": "F", "age": 30, "height": 165, "build": {}, "img": {"anchor_head": "ACT01_anchor_head", "view_front": "ACT01_view_front"}, "local": True})
        os.makedirs(self.s.path("library", "W01"))
        for mid, im in (("ACT01_view_front", test_body.front()), ("W01_pic", test_body.front(head=False)[60:])):
            to = self.s.media_path(mid) or self.s.path("library", "W01", "W01_pic.png")
            cv2.imencode(".png", im)[1].tofile(to)
            self.s.add_media(mid, "still", to, type="image/png")
        rev, lib = self.s.library()
        self.s.save_library({**lib, "wardrobe": [{"id": "W01", "name": "藍套裝", "text": "藍色西裝", "sex": "F", "img": "W01_pic"}]}, rev)
        self.see.at, self.see.away, self.cfg["models"]["still"] = datetime.datetime(2026, 12, 30, 15, 0), 0, "qwen25"
        fakes.stock(self.cfg)
        owns, real = [], self.n.heads.after
        self.n.heads.after = lambda made, who, new, draw=None, own=None, calm=False: (owns.append(own), real(made, who, new, draw, own, calm))[1]
        for k, more in enumerate(({"view": "outfit", "wear": "W01"}, {"view": "outfit", "text": "外套滑到手肘"})):
            self.s.add_job("", "still", "p%d" % k, person="ACT01", count=1, **more)
            self.go()
            g, m = self.e.sheets[-1], self.s.media("ACT01_S")[-1]
            self.assertEqual((m.get("kept"), m["worn"] if not k else None, [x["inputs"]["image"] for x in g.values() if x["class_type"] == "LoadImage"]), (None, "W01" if not k else None, ["dress_own.png", "s1.png", "s2.png"][:3 - k]))      # 最後一張是認臉的近照
            self.assertFalse({"SetLatentNoiseMask", "ImageCompositeMasked", "SplitSigmas"} & {x["class_type"] for x in g.values()}, "整張都是它畫的")
        self.assertEqual(owns, [None, None])
        h, w = cv2.imread(os.path.join(self.e.work, "input", "dress_own.png")).shape[:2]
        size = graph.canvas((880, 1184), graph.STILL["qwen25"]["step"])
        self.assertAlmostEqual(w / h, size[0] / size[1], 2, "跟畫布一樣的形狀，人才會留在原本的大小和位置")

    def test_two_people_get_one_sheet_each(self):
        """兩個人同框、一次只看得懂三張的那顆：頭和衣服拼成一張再給它，三張裡兩個人的臉和衣服都在。拼的是引擎資料夾裡的，原本的圖不動。"""
        self.film(self.cut(1, who=["ACT01", "ACT02"], first=None, last=None, takes=1, on=False))
        self.cast(*({"id": "ACT0%d" % k, "name": "甲乙"[k - 1], "sex": "F", "age": 30, "height": 160 + k, "build": {}, "dress": "W0%d" % k, "img": {"face_front": "ACT0%d_face_front" % k}, "local": True} for k in (1, 2)))
        for k, tone in ((1, (200, 60, 60)), (2, (60, 200, 60))):
            for mid, size, c in (("ACT0%d_face_front" % k, (300, 320), tone), ("W0%d_pic" % k, (320, 800), tuple(v // 2 for v in tone))):
                to = self.s.media_path(mid) or self.s.path("library", mid + ".png")
                Image.new("RGB", size, c).save(to, format="PNG")
                self.s.add_media(mid, "still", to, type="image/png")
        rev, lib = self.s.library()
        self.s.save_library({**lib, "wardrobe": [{"id": "W0%d" % k, "name": "第%d套" % k, "text": "第%d套制服" % k, "sex": "F", "img": "W0%d_pic" % k} for k in (1, 2)]}, rev)
        pic = self.s.path("library", "G01.png")
        Image.new("RGB", (480, 864), (90, 90, 90)).save(pic)
        self.s.add_media("F001_SC01_C010_G01", "layout", pic, type="image/png")
        self.see.at, self.see.away, self.cfg["models"]["still"] = datetime.datetime(2026, 12, 30, 15, 0), 0, "qwen25"
        flag = mock.patch.dict(graph.STILL["qwen25"], {"alone": False})
        flag.start()
        self.addCleanup(flag.stop)
        fakes.stock(self.cfg)
        cut = []
        self.n.heads.only = lambda pics: cut.append([os.path.basename(x) for x in pics])
        self.s.add_job("F001", "still", "p1", scene="SC01", cut="C010", which="first", count=1, layout="F001_SC01_C010_G01", real=True)
        self.go()
        shown = [x["inputs"]["image"] for x in self.e.sheets[-1].values() if x["class_type"] == "LoadImage"]
        self.assertEqual(([x for x in shown if x.startswith("s")], cut), (["s0.png", "s1.png", "s2.png"], [["s1.png", "s2.png"]]))
        for k, tone in ((1, (200, 60, 60)), (2, (60, 200, 60))):
            im = Image.open(os.path.join(self.e.work, "input", "s%d.png" % k)).convert("RGB")
            self.assertEqual((im.height, im.getpixel((im.width // 4, 60)), im.getpixel((im.width - 60, 600))), (1200, tone, tuple(v // 2 for v in tone)), "左邊是他的頭，右邊是他的衣服")
            with Image.open(self.s.media_path("ACT0%d_face_front" % k)) as own:
                self.assertEqual(own.size, (300, 320))

    def test_lines_go_in_place_of_the_grey_staging(self):
        """站位圖帶了關節在哪：給它看的是空的房間加骨架線，灰色假人那張不能進去，兩個人也畫。骨架線沒地方畫（站位圖跟空景對不起來）就退回去照舊的講法，兩個人的照樣不白畫。"""
        def pic(mid, *box, tone=(150, 140, 128), **more):
            im = Image.new("RGB", (480, 864), tone)
            for b, c in box:
                im.paste(c, b)
            p = self.s.path("library", mid + ".png")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            im.save(p)
            self.s.add_media(mid, "layout", p, type="image/png", **more)
        desk = ((20, 500, 470, 540), (170, 124, 84))
        at = lambda w, x: {"who": w, "pose": "stand", "mark": "seat", "x": x, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0, "bones": [[x, 0.3 + k / 60] for k in range(18)]}      # noqa: E731
        pic("SET01_A_L1", desk)
        pic("F001_SC01_C010_G01", desk, ((80, 200, 200, 500), (90, 90, 90)), ((300, 200, 420, 500), (90, 90, 90)), seen=[at("ACT01", 0.29), at("ACT02", 0.75)])
        pic("F001_SC01_C010_G02", ((0, 0, 480, 800), (20, 24, 40)), ((80, 200, 200, 500), (90, 90, 90)), seen=[at("ACT01", 0.29)])
        self.cast(*({"id": "ACT0%d" % k, "name": "甲乙"[k - 1], "sex": "F", "age": 30, "height": 160 + k, "build": {}, "img": {"face_front": "ACT0%d_face_front" % k}, "local": True} for k in (1, 2)))
        for k in (1, 2):
            to = self.s.path("library", "ACT0%d_face_front.png" % k)
            Image.new("RGB", (300, 320), (200, 60, 60)).save(to)
            self.s.add_media("ACT0%d_face_front" % k, "still", to, type="image/png")
        rev, lib = self.s.library()
        self.s.save_library({**lib, "places": [{"id": "SET01", "name": "攝影棚", "img": {"A_L1": "SET01_A_L1"}}]}, rev)
        self.see.at, self.see.away, self.cfg["models"]["still"] = datetime.datetime(2026, 12, 30, 15, 0), 0, "qwen25"
        self.n.heads.only = lambda pics: None
        fakes.stock(self.cfg)

        def shoot(n, layout, who):
            self.film(self.cut(1, who=who, first=None, last=None, takes=1, on=False))
            self.s.add_job("F001", "still", n, scene="SC01", cut="C010", which="first", count=1, layout=layout, real=True)
            had = len(self.e.sheets)
            self.go()
            g = self.e.sheets[-1] if len(self.e.sheets) > had else {}
            return [x["inputs"]["image"] for x in g.values() if x["class_type"] == "LoadImage" and not x["inputs"]["image"].startswith(("room_base", "room_room", "room_whole"))], " ".join(str(v) for x in g.values() for v in x["inputs"].values() if isinstance(v, str) and len(v) > 60)
        shown, words = shoot("s1", "F001_SC01_C010_G01", ["ACT01", "ACT02"])
        self.assertEqual((shown[0].startswith("room_look"), "s0.png" in shown, "Replace every stick figure" in words, "mannequin" in words), (True, False, True, False), (shown, words[:300]))
        look = Image.open(os.path.join(self.e.work, "input", shown[0])).convert("RGB")
        self.assertTrue(all(abs(a - b) < 12 for a, b in zip(look.getpixel((round(look.width * 0.21), round(look.height * 0.45))), (150, 140, 128))), "灰色假人不能在上面")
        shown, words = shoot("s2", "F001_SC01_C010_G02", ["ACT01"])
        self.assertEqual((shown[0], "a grey mannequin in it" in words, "stick figure" in words), ("s0.png", True, False), shown)
        pic("F001_SC01_C010_G03", desk, ((80, 200, 200, 500), (90, 90, 90)), ((300, 200, 420, 500), (90, 90, 90)), seen=[{k: v for k, v in at(*a).items() if k != "bones"} for a in (("ACT01", 0.29), ("ACT02", 0.75))])
        pic("F001_SC01_C010_G04", ((0, 0, 480, 800), (20, 24, 40)), seen=[at("ACT01", 0.29), at("ACT02", 0.75)])
        for n, layout, say in (("s3", "F001_SC01_C010_G03", "把網頁重新整理"), ("s4", "F001_SC01_C010_G04", "拆成一個人一個 cut")):      # 舊網頁排的，重新整理就好；對不起來的，重新整理也沒有用
            self.assertEqual(shoot(n, layout, ["ACT01", "ACT02"])[0], [], "不要白畫")
            (j,) = self.s.jobs()
            self.assertIn(say, j["say"])
            self.s.drop_job(n)

    def test_face_put_back(self):
        """臉不像的多放一張換回本人的，原本那張留著，哪個 cut、穿哪一套都一樣記。背面沒有臉，不比。"""
        self.film(self.cut(1, who=["ACT01"], first=None, last=None, takes=1, on=False))
        self.cast({"id": "ACT01", "name": "甲", "sex": "F", "age": 30, "height": 160, "img": {"anchor_head": "ACT01_anchor_head", "view_front": "ACT01_view_front"}, "local": True})
        asked = []

        def ask(jobs, who, order):
            asked.append(([w["id"] for w in who], sorted(who[0]["img"]), order, len(jobs)))
            shutil.copy(jobs[1]["pic"], jobs[1]["to"])
            return [{"like": {"ACT01": 0.8}, "now": {}, "why": {}}, {"like": {"ACT01": 0.5}, "now": {"ACT01": 0.75}, "why": {}}]
        self.n.heads.lost, self.n.heads.ask = lambda: [], ask
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        self.s.add_job("", "still", "p1", person="ACT01", view="view_front", count=2)
        self.s.add_job("", "still", "p2", person="ACT01", view="view_back", count=1)
        self.s.add_job("F001", "still", "p3", scene="SC01", cut="C010", which="first", count=2)
        self.go()
        self.assertEqual((self.s.jobs(), asked), ([], [(["ACT01"], ["anchor_head"], None, 2)] * 2))
        for owner, more in (("ACT01", ("view", ["view_front", "view_front", "view_front"])), ("F001_SC01_C010", ("which", ["first"] * 3))):
            got = [m for m in self.s.media(owner + "_S") if m.get("view") != "view_back"]
            self.assertEqual([(m["id"][-3:], m.get("like"), m.get("face")) for m in got], [("S01", {"ACT01": 0.8}, None), ("S02", {"ACT01": 0.5}, None), ("S03", {"ACT01": 0.75}, owner + "_S02")])
            self.assertEqual([m[more[0]] for m in got], more[1])
            self.assertTrue(all(self.s.media_path(m["id"]) and m["w"] for m in got))
        self.assertEqual([(m["id"], m.get("like")) for m in self.s.media("ACT01_S") if m["view"] == "view_back"], [("ACT01_S04", None)])

    def test_head_redrawn(self):
        """沒有合的照片可以貼：把頭裁大張，請同一顆模型照核准的照片重畫一次，多放一張。
        畫到一半他開始玩遊戲、或引擎剛好當掉，就不重畫，原本那張照樣給他挑。"""
        self.cast({"id": "ACT01", "name": "甲", "sex": "F", "age": 30, "height": 160, "img": {"anchor_head": "ACT01_anchor_head", "face_front": "ACT01_anchor_head"}, "local": True})
        told = []

        def ask(jobs, who, order):
            told.append(jobs[0])
            if "cut" in jobs[0]:
                os.makedirs(jobs[0]["cut"], exist_ok=True)
                h = {k: os.path.join(jobs[0]["cut"], k + ".png") for k in ("base", "mask", "soft", "one", "two", "new")}
                for k in ("base", "mask", "soft", "one", "two"):
                    Image.new("RGB", (640, 640), "gray").save(h[k])
                return [[{"id": "ACT01", "size": [640, 640], "turn": -22, "tilt": 0, "look": 0.5, "lips": "parted", "smile": False, "light": False, "refs": [h.pop("one"), h.pop("two")], **h}]]
            if "put" in jobs[0]:
                self.assertTrue(os.path.isfile(jobs[0]["put"][0]["new"]), "畫好的頭要先收起來")
                shutil.copy(jobs[0]["pic"], jobs[0]["to"])
                return [{"now": {"ACT01": 0.7}, "drawn": ["ACT01"], "smooth": [], "moved": []}]
            return [{"like": {"ACT01": 0.5}, "now": {}, "why": {"ACT01": "沒有這個角度的核准照片"}}]
        self.n.heads.lost, self.n.heads.ask = lambda: [], ask
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        self.s.add_job("", "still", "p1", person="ACT01", view="view_front", count=1)
        self.go()
        self.assertEqual([(m["id"], m["like"], m.get("face"), m.get("drawn"), m.get("why")) for m in self.s.media("ACT01_S")],
                         [("ACT01_S01", {"ACT01": 0.5}, None, None, None), ("ACT01_S02", {"ACT01": 0.7}, "ACT01_S01", ["ACT01"], None)])
        self.assertEqual(len(self.e.sheets), 2)
        sheet = list(self.e.sheets[1].values())
        text = next(x["inputs"]["text"] for x in sheet if x["class_type"] == "CLIPTextEncode")
        self.assertIn("the same woman as in Image 2 and Image 3", text)
        self.assertIn("turned about 20 degrees to the right of the frame, the eyes looking at the camera, the lips slightly parted, not smiling, the same hairstyle", text)
        self.assertEqual(sum(x["class_type"] == "SaveImage" for x in sheet), 1)
        self.assertIn("ImageCompositeMasked", {x["class_type"] for x in sheet}, "頭以外的地方蓋回原圖")
        head = os.path.join(self.tmp.name, "head.png")
        Image.new("RGB", (1024, 1024), "gray").save(head)
        h = {"id": "ACT01", "size": [1024, 1024], "turn": 0, "tilt": 0, "look": 0.5, "lips": "closed", "smile": False, "refs": [head] * 3, **{k: head for k in ("base", "mask", "soft")}}
        for light, steps in ((False, 1), (True, 3)):
            self.n.redraw({**h, "light": light}, models.names(self.cfg), 7)
            self.assertEqual([x["inputs"]["step"] for x in self.e.sheets.pop().values() if x["class_type"] == "SplitSigmas"], [steps], "輕輕修一遍的，只畫最後一步")
        self.e.hook = lambda: setattr(self.see, "gpu", True)
        self.s.add_job("", "still", "p2", person="ACT01", view="view_front", count=1)
        with contextlib.redirect_stderr(io.StringIO()):
            self.go()
        self.assertEqual((len(self.e.sheets), [m["id"] for m in self.s.media("ACT01_S")][2:]), (3, ["ACT01_S03"]))
        self.e.hook, self.see.gpu = None, False
        told.clear()
        run = self.e.run
        self.e.run = lambda graph, on=None: run(graph, on) if not told else self.fail("第二次就當掉")
        self.s.add_job("", "still", "p3", person="ACT01", view="view_front", count=1)
        with contextlib.redirect_stderr(io.StringIO()):
            self.go()
        self.assertEqual(([(m["id"], m.get("why")) for m in self.s.media("ACT01_S")][3:], self.s.jobs()), ([("ACT01_S04", {"ACT01": "沒有這個角度的核准照片"})], []))

    def test_room_stays(self):
        """背景是真的空景：只讓模型畫人站的那一塊，其他地方蓋回空景。空景不在、換過燈光、或尾幀有人會去動東西，就整張畫。"""
        def pic(mid, *box, tone=(150, 140, 128)):
            im = Image.new("RGB", (480, 864), tone)
            for b, c in box:
                im.paste(c, b)
            p = self.s.path("library", mid + ".png")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            im.save(p)
            self.s.add_media(mid, "layout", p, type="image/png")
        desk = ((20, 500, 470, 540), (170, 124, 84))
        pic("SET01_A_L1", desk)
        pic("SET01_A_L2", tone=(20, 24, 40))
        pic("F001_SC01_C010_G01", desk, ((200, 200, 320, 500), (90, 90, 90)))
        self.film(self.cut(1, first=None, last=None, takes=1, on=False))
        rev, lib = self.s.library()
        self.s.save_library({**lib, "places": [{"id": "SET01", "name": "攝影棚", "img": {"A_L1": "SET01_A_L1", "A_L2": "SET01_A_L2"}}]}, rev)
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0

        def shoot(which="first", real=True, light="L1", **cut):
            rev, d = self.s.film("F001")
            d["scenes"][0]["light"] = light
            d["scenes"][0]["cuts"][0].update(cut)
            self.s.save_film(d, rev)
            self.s.add_job("F001", "still", "s%d" % len(self.e.sheets), scene="SC01", cut="C010", which=which, count=2, layout="F001_SC01_C010_G01", real=real)
            self.go()
            return self.e.sheets[-1]
        kinds = lambda g: [x["class_type"] for x in g.values()]
        g = shoot()
        start = {str(x["inputs"]["latent_image"][0]) for x in g.values() if x["class_type"] == "SamplerCustomAdvanced"}
        self.assertEqual([g[k]["class_type"] for k in start], ["SetLatentNoiseMask"], "要從空景加灰模那張開始畫")
        self.assertEqual({g[x["inputs"]["images"][0]]["class_type"] for x in g.values() if x["class_type"] == "SaveImage"}, {"ImageCompositeMasked"}, "每一張都要蓋回空景")
        mask = Image.open(os.path.join(self.e.work, "input", next(x["inputs"]["image"] for x in g.values() if x["class_type"] == "LoadImageMask"))).convert("L")
        w, h = mask.size
        self.assertEqual([mask.getpixel((round(w * x), round(h * y))) for x, y in ((0.54, 0.4), (0.1, 0.1), (0.9, 0.9))], [255, 0, 0])
        self.assertIn("SetLatentNoiseMask", kinds(shoot("last", act="站著聽")))
        for why, more in (("尾幀有人去拿東西", {"which": "last", "act": "伸手拿杯子"}), ("背景不是空景", {"real": False}), ("排好站位才換燈光", {"light": "L2"}), ("沒有這個機位的空景", {"cam": "B"})):
            self.assertNotIn("SetLatentNoiseMask", kinds(shoot(**{"act": "站著", "cam": "A", **more})), why)
        pic("F001_SC01_C010_G01", desk, ((400, 330, 440, 450), (90, 90, 90)))                    # 站得遠，人很小
        self.assertNotIn("ImageScale", kinds(shoot(act="站著", cam="A")), "人小也換得掉的那幾顆，整張畫")
        like = models.names(self.cfg, seat="still")["still"]["like"]
        with mock.patch.dict(graph.STILL[like], {"small": 0.12}):
            g = shoot(act="站著", cam="A")
            back = next(x["inputs"] for x in g.values() if x["class_type"] == "ImageCompositeMasked")
            shrunk, whole = g[back["source"][0]]["inputs"], g[back["destination"][0]]["inputs"]["image"]
            self.assertTrue(whole.startswith("room_whole") and shrunk["height"] < 400 and back["x"] > 300 and back["y"] > 300, (whole, shrunk, back["x"], back["y"]))
            self.assertTrue(any(str(x["inputs"].get("image", "")).startswith("room_look") for x in g.values() if x["class_type"] == "LoadImage"), "給它看的站位圖也是放大的那一塊")
            shown = lambda g: sorted(str(x["inputs"]["image"])[:10] for x in g.values() if x["class_type"] == "LoadImage")      # noqa: E731
            self.assertNotIn("room_first", shown(g))
            pic("F001_SC01_C010_S80", desk, ((60, 330, 100, 450), (200, 40, 40)))              # 首幀：人站在另一頭
            g = shoot("last", act="站著聽", first="F001_SC01_C010_S80")
            self.assertIn("room_first", shown(g), "尾幀改的是首幀，也換成同一塊")
            x, y, w, h = room.make(*(self.s.media_path(m) for m in ("F001_SC01_C010_G01", "SET01_A_L1")), (768, 1376), os.path.join(self.tmp.name, "看"), None, 0.12, self.s.media_path("F001_SC01_C010_S80"))["near"]
            self.assertTrue(x < 60 * 1.6 and x + w > 440 * 1.6, "他原本站的地方也要框進來")

    def test_formal_follows_his_draft(self):
        """會自己改照片的那幾顆，人那一塊從雜訊畫起、站位圖講成要改的那張照片，不然它會把灰色假人照抄下來。
        能照構圖畫的（draft），他挑好了構圖就從那張開始、只把人換成本人。還沒挑、站位後來改過、或用的是小顆的，就不照它。"""
        flag = mock.patch.dict(graph.STILL["qwen25"], {"edit": True, "draft": True})
        flag.start()
        self.addCleanup(flag.stop)
        def pic(mid, *box, kind="layout", tone=(150, 140, 128), **more):
            im = Image.new("RGB", (480, 864), tone)
            for b, c in box:
                im.paste(c, b)
            p = self.s.path("library", mid + ".png")
            os.makedirs(os.path.dirname(p), exist_ok=True)
            im.save(p)
            self.s.add_media(mid, kind, p, type="image/png", **more)
        desk, grey, real = ((20, 500, 470, 540), (170, 124, 84)), ((200, 200, 320, 500), (90, 90, 90)), ((200, 200, 320, 500), (30, 120, 70))
        pic("SET01_A_L1", desk)
        pic("F001_SC01_C010_G01", desk, grey)
        pic("F001_SC01_C010_G02", desk, ((60, 200, 180, 500), (90, 90, 90)))
        self.film(self.cut(1, who=["ACT01"], first=None, last=None, takes=1, on=False))
        self.cast({"id": "ACT01", "name": "甲", "sex": "F", "age": 30, "height": 160, "marks": "左臉頰一顆小痣", "img": {"anchor_head": "ACT01_anchor_head"}, "local": False})
        rev, lib = self.s.library()
        self.s.save_library({**lib, "places": [{"id": "SET01", "name": "攝影棚", "img": {"A_L1": "SET01_A_L1"}}]}, rev)
        self.see.at, self.see.away, cropped = datetime.datetime(2026, 12, 30, 15, 0), 0, []
        self.n.heads.only = lambda pics: cropped.append([os.path.basename(x) for x in pics if os.path.isfile(x)])

        def shoot(n, like="qwen25", layout="F001_SC01_C010_G01", which="first", **cut):
            rev, d = self.s.film("F001")
            d["scenes"][0]["cuts"][0].update(cut)
            self.s.save_film(d, rev)
            self.cfg["models"]["still"] = like
            fakes.stock(self.cfg)
            had = {m["id"] for m in self.s.media("F001_SC01_C010_S")}
            self.s.add_job("F001", "still", n, scene="SC01", cut="C010", which=which, count=1, layout=layout, real=True, **({"rough": True} if n == "rough" else {}))
            self.go()
            g = self.e.sheets[-1]
            base = next(x["inputs"]["pixels"][0] for x in g.values() if x["class_type"] == "VAEEncode" and any(v["class_type"] == "SetLatentNoiseMask" and v["inputs"]["samples"][0] == k for k, y in g.items() if y is x for v in g.values()))
            at = Image.open(os.path.join(self.e.work, "input", g[base]["inputs"]["image"])).convert("RGB")
            words = " ".join(str(v) for x in g.values() for v in x["inputs"].values() if isinstance(v, str) and len(v) > 60)
            return at.getpixel((round(at.size[0] * 0.54), round(at.size[1] * 0.4))), words, next(m for m in self.s.media("F001_SC01_C010_S") if m["id"] not in had), next(x["inputs"]["step"] for x in g.values() if x["class_type"] == "SplitSigmas")
        near = lambda a, b: self.assertTrue(all(abs(x - y) < 12 for x, y in zip(a, b)), (a, b))      # noqa: E731
        color, words, _, step = shoot("s1")
        near(color, grey[1])
        self.assertIn("a grey mannequin in it", words, "還沒挑構圖：照站位圖")
        self.assertEqual(step, 0, "人那一塊從雜訊畫起，從灰模開始它會把假人留在圖上")
        pic("F001_SC01_C010_S90", desk, real, kind="still", rough=True, which="first", layout="F001_SC01_C010_G01")
        color, words, made, step = shoot("s2", first="F001_SC01_C010_S90")
        self.assertEqual(step, graph.STILL["qwen25"]["skip"])
        near(color, real[1])
        self.assertEqual(("mannequin" in words, "Picture 1 is the photo to edit. Replace the person in it" in words, "mole" in words or "痣" in words, "blemishes" in words), (False, True, False, False), words)
        self.assertEqual(made["layout"], "F001_SC01_C010_G01", "圖上記得是照哪張站位圖畫的")
        self.assertIn("a grey mannequin in it", shoot("s3", layout="F001_SC01_C010_G02")[1], "挑完構圖又改了站位：那張不能用了")
        _, words, _, step = shoot("s4", like="klein4")
        self.assertEqual(("grey mannequins standing in for the people" in words, step), (True, graph.STILL["flux2"]["skip"]), "小顆的照原來的方法")
        self.assertEqual(cropped, [["s1.png"], ["s1.png"], ["s1.png"], []], "認臉的近照裁到只剩頭，裁引擎資料夾裡那一份；站位圖不裁，小顆的照原來的給")
        self.assertIn("a grey mannequin in it", shoot("s5", which="last")[1], "尾幀還沒挑構圖")
        graph.STILL["qwen25"].pop("draft")
        self.assertIn("a grey mannequin in it", shoot("s6")[1], "不能照構圖畫的，挑了也照站位圖")

    def test_stills_remember_the_suit(self):
        """分鏡挑的那一套放進引擎，出好的首尾幀記得當時誰穿哪一套。尾幀照挑好的首幀記，不是照後來換的。"""
        self.film(self.cut(1, who=["ACT01"], first=None, last=None, takes=1, on=False))
        self.cast({"id": "ACT01", "name": "甲", "sex": "F", "age": 30, "height": 160, "dress": "W01", "img": {"anchor_head": "ACT01_anchor_head"}, "local": False})
        color = {"W01": (40, 60, 90), "W02": (200, 30, 30)}
        for w in color:
            os.makedirs(self.s.path("library", w))
            Image.new("RGB", (200, 400), color[w]).save(self.s.path("library", w, w + "_pic.png"))
            self.s.add_media(w + "_pic", "still", self.s.path("library", w, w + "_pic.png"), type="image/png")
        rev, lib = self.s.library()
        self.s.save_library({**lib, "wardrobe": [{"id": w, "name": w, "text": "", "sex": "F", "img": w + "_pic"} for w in color]}, rev)
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0

        def shoot(which, wear, **cut):
            rev, d = self.s.film("F001")
            d["scenes"][0]["wear"] = wear
            d["scenes"][0]["cuts"][0].update(cut)
            self.s.save_film(d, rev)
            had = {m["id"] for m in self.s.media("F001_SC01_C010_S")}
            self.s.add_job("F001", "still", "s" + str(len(had)), scene="SC01", cut="C010", which=which, count=1)
            self.go()
            return next(m for m in self.s.media("F001_SC01_C010_S") if m["id"] not in had)
        first = shoot("first", {"ACT01": "W02"})
        self.assertEqual((first["which"], first["suit"], first["place"]), ("first", {"ACT01": "W02"}, "SET01"))
        self.assertEqual(Image.open(os.path.join(self.e.work, "input", "s1.png")).convert("RGB").getpixel((9, 9)), color["W02"], "臉後面那張就是衣服圖，要真的放進引擎")
        self.assertEqual(shoot("last", {}, first=first["id"])["suit"], {"ACT01": "W02"}, "尾幀照首幀那張抄")
        self.assertEqual(shoot("first", {})["suit"], {"ACT01": "W01"}, "沒挑就是選角那邊的")
        self.assertEqual(shoot("last", {}, first="F001_SC01_C010_U000a")["suit"], {}, "首幀是自己傳的，不知道穿哪一套")

    def test_layout_says_who_is_where(self):
        """站位圖自己帶著誰在左邊、誰在右邊：出靜圖照它寫，圖存下來也帶著，之後拍影片照那張圖寫。之後改了站位，舊圖還是照舊圖講。自己傳的照片沒有這份，就不要亂講左右。"""
        self.film(*(self.cut(n, who=["ACT01", "ACT02"], cam="A2", first=None, takes=1, on=False, block={"first": [{"who": "ACT01", "mark": "seat"}, {"who": "ACT02", "mark": "deskR"}], "last": []}) for n in (1, 2)))
        self.cast(*({"id": "ACT%02d" % i, "name": n, "sex": "F", "age": 30 + i, "height": 160, "img": {"anchor_head": "ACT%02d_anchor_head" % i}, "local": True} for i, n in ((1, "甲"), (2, "乙"))))
        at = [{"who": "ACT01", "pose": "stand", "x": 0.8, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 0, "look": 0}, {"who": "ACT02", "pose": "stand", "x": 0.2, "y": 0.4, "far": 3, "size": 0.2, "head": 1, "body": 40, "look": 40}]
        self.pic("F001_SC01_C010_G2abc")
        self.s.add_media("F001_SC01_C010_G2abc", "layout", self.s.media_path("F001_SC01_C010_G2abc"), type="image/png", seen=at)
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        words = lambda sheet: " ".join(str(v) for x in sheet.values() for v in x["inputs"].values() if isinstance(v, str) and len(v) > 60)
        self.s.add_job("F001", "still", "s1", scene="SC01", cut="C010", which="first", count=1, layout="F001_SC01_C010_G2abc")
        self.go()
        made = self.s.media("F001_SC01_C010_S")[0]
        self.assertEqual(made["seen"], at, "照著站位圖出的靜圖，誰在哪裡跟站位圖一樣")
        self.assertRegex(words(self.e.sheets[-1]), "The mannequin on the left is the woman in Image \\d, a 32-year-old .* The mannequin on the right is the woman in Image \\d, a 31-year-old ")

        rev, d = self.s.film("F001")
        for c, first in zip(d["scenes"][0]["cuts"], (made["id"], "F001_SC01_C010_U000a")):
            c.update(first=first, on=True, block={"first": [{"who": "ACT01", "mark": "seat"}, {"who": "ACT02", "mark": "deskR"}], "last": []})
        self.s.save_film(d, rev)
        self.see.at, self.see.away = datetime.datetime(2026, 12, 31, 1, 0), 60
        self.assertEqual(len(self.go()), 2)
        ours, his = (words(x) for x in self.e.sheets[-2:])
        self.assertIn("two people in view: on the left, a 32-year-old Taiwanese woman; on the right, a 31-year-old", ours)
        self.assertNotRegex(his, "on the left, a |the woman on the ")
        self.assertIn("with the first 31-year-old Taiwanese woman and the second 32-year-old Taiwanese woman. The first woman leaves", his)

    def test_follow_his_acting(self):
        """自己演一次再換聲音：檔案還在手機上就等，到了才做；別句的錄音不能拿來用。"""
        self.film(self.cut(1, first=None, last=None, takes=1, on=False))
        rev, d = self.s.film("F001")
        d["scenes"][0]["lines"] = [{"id": "L010", "kind": "say", "who": "ACT01", "text": "好", "how": "chat", "face": "cam", "at": 0.2, "dur": 1}]
        self.s.save_film(d, rev)
        self.see.at, self.see.away = datetime.datetime(2026, 12, 30, 15, 0), 0
        mine = "F001_SC01_L010_R01"
        self.s.add_job("F001", "voice", "v1", scene="SC01", line="L010", like=mine)
        self.go()
        j = self.s.jobs()[0]
        self.assertEqual((j["state"], j["need"], "手機" in j["say"]), ("queued", mine, True))
        p = os.path.join(self.s.scene_dir("F001", "SC01", "sound"), mine + ".wav")
        media.save(p, np.zeros(36000, np.float32) + 0.1, 24000)
        self.s.add_media(mine, "voice", p, type="audio/wav", dur=1.5, by="you")
        self.s.patch_job("v1", after=0)
        self.go()
        m = next(x for x in self.s.media("F001_") if x["id"] == "F001_SC01_L010_V01")
        self.assertEqual((m["by"], m["dur"], self.v.last[2:]), ("alike", 1.5, (p, 0)))
        self.s.add_job("F001", "voice", "v3", scene="SC01", line="L010", like=mine)
        self.go()
        self.assertEqual(self.v.last[2:], (p, 1))                                                  # 同一段再換一次，要換一個版本
        self.s.add_job("F001", "voice", "v2", scene="SC01", line="L010", like="F001_SC01_L020_R01")
        self.go()
        self.assertEqual([(j["id"], j["state"]) for j in self.s.jobs()], [("v2", "queued")])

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
        self.n = night.Night(self.cfg, self.s, self.e, self.v, self.w, self.check, None, self.see)
        self.assertEqual(self.s.takes("F001")[0]["state"], "error")
        self.assertEqual(self.go(), ["C010_1", "C010_2"])
        self.assertEqual(self.s.jobs()[0]["state"], "done")

    def test_copies_keep_the_colour(self):
        """片子修過、接過、再輸出，一共存好幾次。顏色不能一次比一次暗；輸出時，還沒拍的那格是圖，跟旁邊的片子也要同一個顏色。"""
        p, size = lambda x: os.path.join(self.tmp.name, x), (96, 160)
        paint = Image.new("RGB", size)
        spots = [(228, 40, 44), (44, 196, 60), (44, 62, 220), (232, 208, 66), (200, 150, 122), (131, 131, 131), (62, 62, 62), (209, 209, 209)]
        for i, c in enumerate(spots):
            paint.paste(c, (i % 2 * 48, i // 2 * 40, i % 2 * 48 + 48, i // 2 * 40 + 40))
        paint.save(p("0.png"))

        def off(path):
            with Image.open(path) as im:
                x, y = np.asarray(im.convert("RGB"), np.float64), np.asarray(paint, np.float64)
            return max(abs((x - y)[i // 2 * 40 + 10:i // 2 * 40 + 30, i % 2 * 48 + 12:i % 2 * 48 + 36].mean()) for i in range(8))
        for k in range(4):
            media.encode([p("%d.png" % k)] * 6, None, p("%d.mp4" % k))
            media.frame(p("%d.mp4" % k), 5, p("%d.png" % (k + 1)))
        self.assertLess(off(p("4.png")), 1.5)
        self.assertLess(abs(float(media.pixels(p("0.mp4"), *size)[5].mean()) - np.asarray(paint).mean()), 0.8)
        media.piece(p("0.mp4"), 2, 6, p("move.mp4"))
        media.save(p("s.wav"), np.zeros(media.SR * 2, np.float32))
        media.join([(p("move.mp4"), 4), (p("0.png"), 8)], p("s.wav"), p("film.mp4"), size)      # 完全沒聲音的也要存得起來
        for k in (2, 8):
            media.frame(p("film.mp4"), k, p("f.png"))
            self.assertLess(off(p("f.png")), 1.5, k)

    def test_quiet_film_stays_quiet(self):
        """整支沒人講話、只有一點點底噪：不要拉大聲，不然是一片沙沙聲。有人講話的照樣拉到正常大小。"""
        p = lambda x: os.path.join(self.tmp.name, x)
        Image.new("RGB", (96, 160), (90, 90, 90)).save(p("0.png"))
        r = np.random.default_rng(3).normal(0, 1, media.SR * 4).astype(np.float32)
        for size, low, high in ((3e-4, 0, 0.01), (0.03, 0.2, 1)):
            media.save(p("s.wav"), r * size)
            media.join([(p("0.png"), 96)], p("s.wav"), p("film.mp4"), (96, 160))
            top = float(np.abs(media.load(p("film.mp4"))).max())
            self.assertTrue(low < top < high, (size, top))

    def test_whispers_stay_quiet(self):
        """整支片一起調大聲：悄悄話還是比平常講話小聲，停頓裡的底聲也不會被推大。最後講話剛好 -16 LUFS，不會破音。"""
        p = lambda x: os.path.join(self.tmp.name, x)
        Image.new("RGB", (96, 160), (90, 90, 90)).save(p("0.png"))
        level = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()))
        r, x = np.random.default_rng(5), np.zeros((media.SR * 12, 2), np.float32)
        parts = {"平常": (0, 3, 0.08), "停頓": (3, 5, 0), "悄悄話": (5, 8, 0.028), "停頓二": (8, 9, 0), "再平常": (9, 12, 0.08)}
        for a, b, size in parts.values():
            x[a * media.SR:b * media.SR] = (media._low(r.normal(0, 1, (b - a) * media.SR), 1500) * size * 4)[:, None]      # 高音少一點，跟人聲比較像
        up = media.lift(x)
        x += bed.make("ac", len(x), -52)
        media.save(p("s.wav"), x)
        media.join([(p("0.png"), 288)], p("s.wav"), p("film.mp4"), (96, 160), up)
        y = media.load(p("film.mp4"), ch=2)
        self.assertAlmostEqual(media.lufs(y), -16, delta=0.7)
        self.assertLess(float(np.abs(y).max()), 0.9)
        for name, (a, b, _) in parts.items():
            i, k = int((a + 0.1) * media.SR), int((b - 0.1) * media.SR)
            self.assertAlmostEqual(level(y[i:k]) - level(x[i:k]), up, delta=0.8, msg=name)

    def test_every_bed(self):
        """底聲：要多長有多長，聽起來就是設定的大小，每個音高多大聲照表，左右不一樣，中間沒有斷掉或重複的地方。"""
        n = media.SR * 20
        for key, b in bed.KIND.items():
            x = bed.make(key, n, -52)
            self.assertEqual((x.shape, x.dtype), ((n, 2), np.float32), key)
            self.assertAlmostEqual(bed.heard(x), -52, delta=2, msg=key)
            f, p = np.fft.rfftfreq(n, 1 / media.SR), np.abs(np.fft.rfft(x[:, 0])) ** 2
            for hz, _ in b["hum"]:
                p[np.abs(f - hz) < 3] = np.median(p[np.abs(f - hz) < 12])
            got = np.array([10 * np.log10(p[(f > c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].mean()) for c in 50 * 2 ** (np.arange(26) / 3)]) - b["curve"]
            self.assertLess(np.abs(got[1:] - np.median(got)).max(), 2, key)
            self.assertLess(np.corrcoef(x.T)[0, 1], 0.7, key)
            r = 10 * np.log10((x.reshape(-1, media.SR // 5, 2) ** 2).mean((1, 2)))
            self.assertLess(np.abs(r - np.median(r)).max(), 9, key)
        a = bed.make("rain", media.SR * 130, 0)[:, 0]           # 超過一分鐘的是一塊一塊接的：後面不是前面再放一次，接的地方不會忽大忽小
        self.assertLess(abs(np.corrcoef(a[:media.SR * 5], a[media.SR * 60:media.SR * 65])[0, 1]), 0.1)
        r = 10 * np.log10((a[:media.SR * 130].reshape(-1, media.SR) ** 2).mean(1))
        self.assertLess(np.abs(r - np.median(r)).max(), 4)

    def test_own_bed(self):
        """他自己錄的底聲：太短就頭尾疊起來一直接下去，聽不到斷掉；大小聲照設定，不管他手機錄多大聲。"""
        r = np.random.default_rng(2)
        for size, sec in ((0.2, 4), (0.002, 4), (0.05, 40)):
            own = (r.normal(0, 1, (media.SR * sec, 2)) * size).astype(np.float32)
            own[:2000] = 0.9                                    # 按下錄音那一聲
            x = bed.make("", media.SR * 15, -46, own)
            self.assertEqual(len(x), media.SR * 15)
            self.assertAlmostEqual(bed.heard(x), -46, delta=0.7)
            q = 10 * np.log10((x.reshape(-1, media.SR // 10, 2) ** 2).mean((1, 2)))
            self.assertLess(np.abs(q - np.median(q)).max(), 1.5, (size, sec))

    def test_film_has_the_sound_of_the_place(self):
        """接整支片：台詞停下來的地方聽得到這個場景平常的聲音。說不要就真的沒有；自己錄的還沒傳回來要講；前後兩場同一個地方不會斷一下。"""
        def out(*places, say=True):
            self.s.save_library({"v": 1, "people": [], "places": list(places)}, self.s.library()[0])
            p = os.path.join(self.tmp.name, "say.wav")
            media.save(p, (np.random.default_rng(1).normal(0, 0.08, media.SR)).astype(np.float32))
            self.s.add_media("F001_SC01_L010_R0abc", "voice", self.s.media_path("F001_SC01_L010_R0abc") or shutil.copy(p, os.path.join(self.s.scene_dir("F001", "SC01", "sound"), "F001_SC01_L010_R0abc.wav")))
            line = {"id": "L010", "kind": "say", "who": "", "text": "好", "how": "chat", "face": "cam", "at": 0.5, "dur": 1, "audio": "F001_SC01_L010_R0abc"}
            cut = lambda k: {**self.cut(k), "in": 0, "out": 4}
            self.s.save_film({"id": "F001", "title": "測試", "ratio": "9:16", "look": {}, "scenes": [{"id": "SC0%d" % k, "place": x.get("id"), "lines": [line] if say and k == 1 else [], "cuts": [cut(1)]} for k, x in enumerate(places[:2], 1)]}, self.s.film("F001")[0])
            self.s.add_job("F001", "join", "j%d" % len(self.s.media("F001_X")))
            while self.n.step():
                pass
            m = self.s.media("F001_X")[-1]
            x = media.load(self.s.media_path(m["id"]), ch=2)
            return [round(20 * np.log10(np.sqrt((x[int(a * media.SR):int(b * media.SR)] ** 2).mean()) + 1e-9)) for a, b in ((2, 3.8), (3.95, 4.05), (4.2, 7.8))] + [m.get("bare")]
        hall, bank = {"id": "SET01", "name": "小新聞棚"}, {"id": "SET21", "name": "小型銀行"}
        a, seam, b, bare = out(hall, bank)
        self.assertTrue(-46 < a < -34 and -46 < b < -34 and bare is None, (a, b, bare))
        self.assertGreater(seam, a - 2, "兩個地方都是冷氣，中間不要斷")
        a, seam, b, _ = out(hall, {"id": "SET12", "name": "廁所"})
        self.assertLess(seam, min(a, b) - 2, "換成另一種聲音，淡出淡入")
        a, seam, b, _ = out(hall, {**bank, "bed": "none"})
        self.assertTrue(a > -46 and b < -80, (a, b))
        a, _, b, _ = out({**hall, "loud": 6}, {**bank, "loud": -6})
        self.assertAlmostEqual(a - b, 12, delta=2)
        a, _, b, bare = out(hall, {**bank, "bed": "own", "tape": "SET21_Rab12"})
        self.assertEqual((b < -80, bare), (True, ["SC02"]))
        a, _, b, _ = out(hall, bank, say=False)                 # 沒人講話的片：底聲一樣聽得到，不是轟一聲
        self.assertTrue(-50 < a < -34, a)

    def test_board_film(self):
        """「看分鏡」存成影片：畫面是網頁畫好的那一串，聲音照配，長度一格都不差。還沒傳回來就等，聲音還沒到畫面不能先丟；接完就清掉，不佔地方。"""
        at, ref, cut = self.s.scene_dir("F001", "SC01", "sound"), "F001_SC01_Babcd", {**self.cut(1), "in": 0, "out": 4}
        p = os.path.join(at, "F001_SC01_L010_R0abc.wav")
        line = {"id": "L010", "kind": "say", "who": "", "text": "好", "how": "chat", "face": "cam", "at": 2, "dur": 1, "audio": "F001_SC01_L010_R0abc"}
        self.s.save_film({"id": "F001", "title": "測試", "ratio": "9:16", "look": {}, "scenes": [{"id": "SC01", "place": "SET01", "lines": [line], "cuts": [cut]}]}, self.s.film("F001")[0])
        films = lambda: [(m["id"], m.get("board"), m["dur"]) for m in self.s.media("F001_", "film")]

        def go():
            while self.n.step():
                pass
            return films(), [j["state"] for j in self.s.jobs() if j["kind"] == "join"]
        self.s.add_job("F001", "join", "j1", scene="SC01", ref=ref)
        self.assertEqual(go(), ([], ["queued"]), "畫面還沒傳回來，等")
        frames = []
        for k in range(48):
            b = io.BytesIO()
            Image.new("L", (480, 864), 40 if k < 24 else 200).save(b, "JPEG")
            frames.append(b.getvalue())
        pics = os.path.join(self.s.scene_dir("F001", "SC01", "stills"), ref + ".mjpg")
        with open(pics, "wb") as f:
            f.write(b"".join(frames))
        self.s.add_media(ref, "ref", pics, type="video/x-motion-jpeg")
        self.see.at += datetime.timedelta(minutes=10)
        self.assertEqual(go(), ([], ["queued"]), "聲音還沒到")
        self.assertTrue(os.path.exists(pics) and self.s.media_path(ref), "畫面不能先丟，等一下還要用")
        media.save(p, (np.random.default_rng(1).normal(0, 0.08, media.SR)).astype(np.float32))
        self.s.add_media("F001_SC01_L010_R0abc", "voice", p)
        self.see.at += datetime.timedelta(minutes=10)
        self.assertEqual(go(), ([("F001_SC01_X01", True, 4.0)], []))
        out = self.s.media_path("F001_SC01_X01")
        light = media.pixels(out, 48, 86).mean((1, 2, 3))
        self.assertEqual(len(light), 96)
        self.assertTrue(light[:47].max() < 80 < 160 < light[49:].min(), "前兩秒暗、後兩秒亮，換的地方不能歪掉：%s" % light[44:52])
        x = media.load(out)
        loud = lambda a, b: 20 * np.log10(np.sqrt((x[int(a * media.SR):int(b * media.SR)] ** 2).mean()) + 1e-9)
        self.assertGreater(loud(2.1, 2.9), loud(0.2, 1.8) + 12, "聲音要在第 2 秒")
        self.assertEqual((os.path.exists(pics), self.s.media_path(ref)), (False, None), "用完就清掉")
        self.s.add_job("F001", "join", "j2", scene="SC01")                          # 平常的輸出不受影響
        self.assertEqual([x[:2] for x in go()[0]], [("F001_SC01_X01", True), ("F001_SC01_X02", None)])

    def test_thoughts_never_reach_the_lips(self):
        """旁白、心裡的話：給影片模型聽的那一軌一定沒有，不然畫面裡的人會跟著動嘴；整支片裡聽得到、在正中間。聲音讓模型自己生的 cut，也是後製才疊上去。"""
        p = os.path.join(self.tmp.name, "say.wav")
        media.save(p, np.random.default_rng(1).normal(0, 0.08, media.SR).astype(np.float32))
        line = {"id": "L010", "kind": "say", "who": "ACT01", "text": "又是颱風", "how": "chat", "face": "offm", "at": 0.5, "dur": 1, "audio": "x"}
        loud = lambda x: float(np.abs(x).max())
        for more in ({}, {"hear": True}):
            self.assertEqual(loud(media.mix([line], 0, 3, lambda i: p, dry=True, **more)), 0, more)
            self.assertGreater(loud(media.mix([{**line, "face": "offl"}], 0, 3, lambda i: p, dry=True, hear=True)), 0.1)
        x = media.mix([line], 0, 3, lambda i: p)
        self.assertGreater(loud(x), 0.1)
        self.assertTrue(np.allclose(x[:, 0], x[:, 1]), "左右一樣大聲")
        self.assertEqual(loud(x[int(1.6 * media.SR):]), 0, "沒有房間的回音")
        self.film({**self.cut(1, takes=1, lock=False), "in": 0, "out": 4})
        film = self.s.film("F001")[1]
        self.s.add_media("F001_SC01_L010_R0abc", "voice", shutil.copy(p, os.path.join(self.s.scene_dir("F001", "SC01", "sound"), "F001_SC01_L010_R0abc.wav")))
        film["scenes"][0]["lines"] = [{**line, "audio": "F001_SC01_L010_R0abc"}]
        self.s.save_film(film, self.s.film("F001")[0])
        self.go()
        self.s.judge("F001_SC01_C010_T01", "pass")
        with mock.patch.object(media, "mix", wraps=media.mix) as mix:
            self.s.add_job("F001", "join", "j1")
            self.go()
        self.assertEqual([l["id"] for l in mix.call_args_list[-1][0][0]], ["L010"])

    def test_join_uses_pictures_for_missing_cuts(self):
        self.film(self.cut(1, takes=1), self.cut(2, first=None, last=None))
        self.go()
        self.s.judge("F001_SC01_C010_T01", "pass")
        self.s.add_job("F001", "join", "j1")
        self.go()
        m = self.s.media("F001_X")[0]
        self.assertEqual((m["hole"], m["dur"], media.count(self.s.media_path(m["id"]))), (["SC01 C020"], 6.0, 144))


@unittest.skipUnless(READY, "這台電腦還沒裝剪接工具")
class StandIns(unittest.TestCase):
    def test_they_take_what_the_real_ones_take(self):
        """替身跟真的吃一樣多的東西。真的那邊多收一格、替身沒跟上，單項測試都過，整套排演走到一半才倒。"""
        import engine
        import rehearse
        import voice
        import writer
        for real, kind in ((voice.Voices, "Voices"), (writer.Writer, "Writer"), (engine.Engine, "Engine")):
            for home in (fakes, rehearse):
                for name, f in vars(getattr(home, kind)).items():
                    if name.startswith("_") or not callable(f) or not hasattr(real, name):
                        continue
                    takes = inspect.signature(f).parameters
                    if not any(x.kind == x.VAR_KEYWORD for x in takes.values()):
                        self.assertEqual(list(takes), list(inspect.signature(getattr(real, name)).parameters), "%s 的 %s.%s" % (home.__name__, kind, name))


if __name__ == "__main__":
    unittest.main()
