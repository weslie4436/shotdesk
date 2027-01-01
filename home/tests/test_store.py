# -*- coding: utf-8 -*-
import contextlib
import io
import itertools
import math
import os
import shutil
import struct
import sys
import tempfile
import unittest
import wave
import zlib
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import core  # noqa: E402
import proc  # noqa: E402
import seeds  # noqa: E402
from store import Conflict, Store, now  # noqa: E402


def png(path, w, h):
    def chunk(k, d):
        return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    raw = b"".join(b"\0" + b"\x80" * w for _ in range(h))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.s = Store(self.tmp.name)

    def tearDown(self):
        self.s.db.close()
        self.tmp.cleanup()

    def test_many_jobs_at_once(self):
        """一口氣排很多張：就算在同一毫秒、亂數也剛好一樣，一張都不能少，順序照排的。同一張重送還是只有一張。"""
        with mock.patch("store.now", return_value=1798766054000), mock.patch("store.os.urandom", side_effect=lambda n: b"\0" * n):
            for n in range(300):
                self.s.add_job("F001", "video", n=n)
            self.s.add_job("F001", "still", "w1", n=300)
            self.s.add_job("F001", "still", "w1", n=301)
        self.assertEqual([j["n"] for j in self.s.jobs()], [*range(300), 300])

    def test_old_version_cannot_overwrite(self):
        self.assertEqual(self.s.save_film({"id": "F001", "title": "甲"}, 0), 1)
        with self.assertRaises(Conflict):
            self.s.save_film({"id": "F001", "title": "乙"}, 0)
        self.assertEqual(self.s.film("F001")[1]["title"], "甲")

    def test_take_numbers_never_come_back(self):
        a = self.s.new_take("F001", "SC01", "C010")
        b = self.s.new_take("F001", "SC01", "C010")
        self.s.drop_take(b["id"])
        c = self.s.new_take("F001", "SC01", "C010")
        self.assertEqual([a["id"], b["id"], c["id"]], ["F001_SC01_C010_T01", "F001_SC01_C010_T02", "F001_SC01_C010_T03"])

    def test_only_one_pass_and_fail_needs_a_reason(self):
        a, b = (self.s.new_take("F001", "SC01", "C010") for _ in range(2))
        self.s.judge(a["id"], "pass")
        self.s.judge(b["id"], "pass")
        self.assertEqual([t["verdict"] for t in self.s.takes("F001")], [None, "pass"])
        with self.assertRaises(ValueError):
            self.s.judge(a["id"], "fail", ["不存在的原因"])
        self.assertEqual(self.s.judge(a["id"], "fail", ["hand", "亂寫"])["why"], ["hand"])

    def test_same_setup_stops_after_the_limit(self):
        for _ in range(core.TUNE["tries"]):
            self.assertGreater(core.tries_left(self.s.takes(), {"id": "SC01"}, {"id": "C010"}, "abc"), 0)
            t = self.s.new_take("F001", "SC01", "C010", fp="abc")
            self.s.patch_take(t["id"], state="done")
        self.assertEqual(core.tries_left(self.s.takes(), {"id": "SC01"}, {"id": "C010"}, "abc"), 0)
        self.assertGreater(core.tries_left(self.s.takes(), {"id": "SC01"}, {"id": "C010"}, "changed"), 0)

    def test_media_cannot_escape_the_folder(self):
        with self.assertRaises(ValueError):
            self.s.add_media("F001_x", "still", "/etc/passwd")
        self.assertIsNone(self.s.media_path("../../etc/passwd"))

    def test_drop_from_the_list_only(self):
        """修片重做一次，舊的那支從清單拿掉。只動那一筆，名字很像的不能跟著不見，檔案也不是它刪的。"""
        names = [self.s.next_media("F001_SC01_C010_T01", "fix") for _ in range(2)]
        for k in ["T01"] + [n[15:] for n in names]:
            p = os.path.join(self.s.scene_dir("F001", "SC01", "takes"), "F001_SC01_C010_%s.mp4" % k)
            with open(p, "wb") as f:
                f.write(b"x")
            self.s.add_media("F001_SC01_C010_" + k, "take", p)
        self.s.drop_media("F001_SC01_C010_T01_fix01")
        self.assertEqual([m["id"][15:] for m in self.s.media("F001")], ["T01", "T01_fix02"])
        self.assertTrue(os.path.isfile(os.path.join(self.s.scene_dir("F001", "SC01", "takes"), "F001_SC01_C010_T01_fix01.mp4")))
        self.assertEqual(self.s.next_media("F001_SC01_C010_T01", "fix"), "F001_SC01_C010_T01_fix03", "拿掉的號碼不能再用，手機會放到舊的那支")

    def test_film_goes_to_trash_not_deleted(self):
        self.s.save_film({"id": "F001", "title": "甲"}, 0)
        p = os.path.join(self.s.scene_dir("F001", "SC01", "stills"), "F001_SC01_C010_S01.png")
        png(p, 8, 8)
        self.s.add_media("F001_SC01_C010_S01", "still", p, w=8, h=8, made=1234567)
        t = self.s.new_take("F001", "SC01", "C010", state="done")
        self.s.judge(t["id"], "pass")
        before = self.s.changes("F001", 0)
        self.s.drop_film("F001")
        self.assertEqual((self.s.films(), self.s.takes("F001"), self.s.changes("F001", 0)["gone"]), ([], [], {"F001": {"rev": 1, "born": None}}))
        self.assertIsNone(self.s.media_path("F001_SC01_C010_S01"))
        # 放回來：劇本、判定、圖都跟原本一樣，別台裝置也會重新拿到
        gone = self.s.trash()
        self.assertEqual([(x["id"], x["title"], x["takes"]) for x in gone], [("F001", "甲", 1)])
        self.assertEqual(self.s.bring_back(gone[0]["name"]), "F001")
        after = self.s.changes("F001", 0)
        self.assertEqual((after["gone"], after["takes"], after["media"], after["docs"][0]["doc"], after["docs"][0]["rev"]), ({}, before["takes"], before["media"], before["docs"][0]["doc"], 2))
        self.assertTrue(os.path.isfile(self.s.media_path("F001_SC01_C010_S01")))
        self.assertEqual((self.s.trash(), os.listdir(self.s.path("trash")), os.listdir(self.s.path("films", "F001"))), ([], [], ["SC01"]))
        with self.assertRaises(KeyError):
            self.s.bring_back(gone[0]["name"])
        with self.assertRaises(KeyError):
            self.s.bring_back("../films/F001")

    def test_trash_does_not_overwrite_a_new_film(self):
        """刪掉以後同一個號碼又有新的片，舊的就放不回來，兩邊都不能壞掉。"""
        self.s.save_film({"id": "F001", "title": "舊的"}, 0)
        self.s.drop_film("F001")
        self.s.save_film({"id": "F001", "title": "新的"}, 0)
        name = self.s.trash()[0]["name"]
        with self.assertRaises(ValueError):
            self.s.bring_back(name)
        self.assertEqual((self.s.film("F001")[1]["title"], self.s.trash()[0]["title"]), ("新的", "舊的"))

    def test_late_delete_does_not_kill_newer_work(self):
        """手機斷線的時候按了刪除，家裡這邊後來又改過：不能刪。"""
        self.s.save_film({"id": "F001", "title": "甲"}, 0)
        self.s.save_film({"id": "F001", "title": "甲，改過"}, 1)
        with self.assertRaises(Conflict):
            self.s.drop_film("F001", 1)
        self.assertEqual((self.s.film("F001")[1]["title"], self.s.trash()), ("甲，改過", []))
        self.s.drop_film("F001", 2)
        self.assertEqual(self.s.films(), [])

    def test_late_verdict_does_not_win(self):
        """手機斷線時判的，晚了半天才送到，不能蓋掉你後來在電腦上判的。"""
        a, b = (self.s.new_take("F001", "SC01", "C010", state="done") for _ in range(2))
        t0 = now() - 100000
        self.s.judge(a["id"], "pass", at=t0 + 5000)
        seq = self.s.get("seq")
        self.assertEqual(self.s.judge(a["id"], "fail", ["hand"], at=t0)["verdict"], "pass")
        self.assertEqual([t["id"] for t in self.s.changes("F001", seq)["takes"]], [a["id"]], "晚到的那台要再收到一次現在的，畫面才會對")
        self.assertIsNone(self.s.judge(b["id"], "pass", at=t0 + 1000)["verdict"], "你後來選的是 a，b 不能把它擠掉")
        self.assertEqual(self.s.take(a["id"])["verdict"], "pass")
        self.s.judge(b["id"], "pass", at=now() + 9 * 3600000)                 # 手機的鐘快了九小時
        self.assertEqual([t["verdict"] for t in self.s.takes("F001")], [None, "pass"])
        self.s.judge(a["id"], "pass", at=now())
        self.assertEqual([t["verdict"] for t in self.s.takes("F001")], ["pass", None], "鐘快的那台不能把後面的判定都擋掉")
        self.s.patch_take(a["id"], judged=now() + 9 * 3600000)                # 家裡這台的鐘曾經快過，後來調回來了
        self.assertEqual(self.s.judge(a["id"], "fail", ["hand"], at=now())["verdict"], "fail", "你現在判的不能一直不算數")
        self.s.patch_take(a["id"], verdict="pass", judged=now() + 9 * 3600000)
        self.assertEqual((self.s.judge(b["id"], "pass", at=now())["verdict"], self.s.take(a["id"])["verdict"]), ("pass", None))

    def test_note_never_wipes_a_verdict_or_another_note(self):
        """斷線的那台寫了備註、另一台判了通過、也寫了備註：不管哪個先到，三樣都要在。看過兩句才改的那一句，早到晚到都算數。"""
        for order in itertools.permutations(range(4)):
            t = self.s.new_take("F001", "SC01", "C010", state="done")["id"]
            do = (lambda: self.s.judge(t, "pass"), lambda: self.s.note(t, "嘴慢半拍", "", {"桌機": 9}), lambda: self.s.note(t, "右手糊掉", "", {"手機": 5}), lambda: self.s.note(t, "都還好", "右手糊掉\n嘴慢半拍", {"桌機": 12, "手機": 5}))
            for k in order:
                do[k]()
                if 3 not in order[:order.index(k) + 1] and {1, 2} <= set(order[:order.index(k) + 1]):
                    self.assertEqual(sorted(self.s.take(t)["note"].split("\n")), ["右手糊掉", "嘴慢半拍"])
            self.assertEqual((self.s.take(t)["verdict"], self.s.take(t)["note"]), ("pass", "都還好"), order)
        with self.assertRaises(ValueError):
            self.s.note(t, "壞的", "", {"手機": "x"})
        # 接著打字：只改自己那一段，不會越接越長；刪光也只刪自己那段
        t = self.s.new_take("F001", "SC01", "C020", state="done")["id"]
        self.s.note(t, "別台寫的", "")
        for was, text, want in (("", "打到一", "別台寫的\n打到一"), ("打到一", "打到一半", "別台寫的\n打到一半"), ("別台寫的\n打到一半", "別台寫的", "別台寫的"), ("別台寫的", "", ""), ("", "重寫", "重寫"), ("沒看過的", "重寫", "重寫")):
            self.assertEqual(self.s.note(t, text, was)["note"], want)

    def test_film_comes_back_even_if_something_arrived_late(self):
        """拿掉片子的時候，另一台還在傳圖：那張圖晚到，片子一樣放得回來，圖也在。"""
        self.s.save_film({"id": "F001", "title": "甲"}, 0)

        def put(name, body):
            p = os.path.join(self.s.scene_dir("F001", "SC01", "stills"), name + ".png")
            with open(p, "wb") as f:
                f.write(body)
            self.s.add_media(name, "still", p)
        put("F001_SC01_C010_U0001", b"old")
        self.s.drop_film("F001")
        put("F001_SC01_C010_U0001", b"again")
        put("F001_SC01_C010_U0002", b"late")
        name = self.s.trash()[0]["name"]
        real = proc.swap

        def stuck(a, b, *k):                                                    # 垃圾桶裡的檔正被打開
            if os.path.basename(a) == name:
                raise PermissionError(13, "in use")
            return real(a, b, *k)
        with mock.patch.object(proc, "swap", stuck), self.assertRaises(OSError):
            self.s.bring_back(name)
        self.assertTrue(os.path.isfile(self.s.media_path("F001_SC01_C010_U0002")), "沒放成功的話，晚到的那張要留在原位")
        self.assertEqual(self.s.bring_back(name), "F001")
        got = {}
        for m in self.s.media("F001_"):
            with open(self.s.media_path(m["id"]), "rb") as f:
                got[m["id"][-5:]] = f.read()
        self.assertEqual(got, {"U0001": b"old", "U0002": b"late"})
        self.assertEqual((os.listdir(self.s.path("tmp")), self.s.trash()), ([], []))

    def test_order_gives_every_cut_a_first_take(self):
        jobs = [{"id": i, "kind": "video", "lap": lap, "made": i, "model": "fl2va"} for i, lap in enumerate([0, 1, 0, 1, 0])]
        self.assertEqual([j["id"] for j in core.order(jobs)], [0, 2, 4, 1, 3])


class SeedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "seeds")
        os.makedirs(os.path.join(self.dir, "ACT01_小安"))

    def tearDown(self):
        self.tmp.cleanup()

    def table(self, text, enc="utf-8-sig"):
        with open(os.path.join(self.dir, "people.csv"), "wb") as f:
            f.write(text.encode(enc))

    def test_big5_table_and_chinese_file_names(self):
        self.table("編號,名字,性別,年齡,身高,髮型,肩寬\r\nACT01,小安,女,30,163,長髮,1\r\n", "cp950")
        for n in ("臉錨點", "頭部錨點", "全身正面", "全身側面", "全身背面", "臉正面", "臉斜側", "臉側面", "表情1", "微笑", "表情3", "說話", "設定圖"):
            png(os.path.join(self.dir, "ACT01_小安", n + ".png"), 600, 800)
        people, problems = seeds.scan(self.dir)
        self.assertEqual(problems, [])
        self.assertEqual(people[0]["build"]["shoulder"], 1.0)
        self.assertEqual(sorted(people[0]["files"]), sorted(v["key"] for v in core.R["views"]))
        s = Store(os.path.join(self.tmp.name, "data"))
        seeds.bring_in(s, people)
        p = s.library()[1]["people"][0]
        self.assertTrue(s.media_path(p["img"]["anchor_face"]))
        s.db.close()

    def test_bad_rows_are_blocked(self):
        self.table("編號,名字,性別,年齡,身高\nACT01,小安,女,30,\nACT02,小童,女,16,150\nACT02,重複,男,40,1.7\n")
        _, problems = seeds.scan(self.dir)
        text = "\n".join(t for k, t in problems if k == "擋")
        for word in ("沒有身高", "只收成年", "編號重複"):
            self.assertIn(word, text)

    def test_broken_missing_and_repeated_pictures(self):
        self.table("編號,名字,性別,年齡,身高\nACT01,小安,女,30,163\n")
        d = os.path.join(self.dir, "ACT01_小安")
        with open(os.path.join(d, "臉錨點.png"), "wb") as f:
            f.write("這不是圖片".encode("utf-8"))
        png(os.path.join(d, "臉正面.png"), 300, 400)
        _, problems = seeds.scan(self.dir)
        self.assertTrue(any(k == "擋" and "打不開" in t for k, t in problems))
        self.assertTrue(any(k == "提醒" and "太小" in t for k, t in problems))
        self.assertTrue(any(k == "提醒" and "還缺" in t and "全身背面" in t for k, t in problems))
        png(os.path.join(d, "臉錨點.png"), 600, 800)
        s = Store(os.path.join(self.tmp.name, "data"))
        for _ in range(2):
            seeds.bring_in(s, seeds.scan(self.dir)[0])
        self.assertEqual(len(s.library()[1]["people"]), 1)
        self.assertEqual(sorted(m["id"] for m in s.media("ACT01")), ["ACT01_anchor_face", "ACT01_face_front"])
        s.db.close()

    def test_someone_you_added_by_hand_keeps_the_number(self):
        """先在手機上加了 ACT01 老王，之後才匯入種子：老王不能變成小安，再匯入一次也認得是同一位小安。"""
        self.table("編號,名字,性別,年齡,身高\nACT01,小安,女,30,163\nACT02,阿明,男,34,185\n")
        png(os.path.join(self.dir, "ACT01_小安", "臉錨點.png"), 600, 800)
        s = Store(os.path.join(self.tmp.name, "data"))
        s.save_library({"v": 1, "people": [{"id": "ACT01", "name": "老王", "height": 170, "img": {}}, {"id": "ACT02", "name": "阿明", "height": 180, "img": {"face_front": "ACT02_U1"}, "voice": {"calm": "ACT02_R1"}}, {"id": "ACT99", "name": "頂替高個子"}], "places": []}, 0)
        for _ in range(2):
            moved = seeds.bring_in(s, seeds.scan(self.dir)[0])
            self.assertEqual(moved, [("ACT01", "ACT03", "小安")])
        p = {x["id"]: x for x in s.library()[1]["people"]}
        self.assertEqual({k: (v["name"], v.get("alias")) for k, v in p.items()}, {"ACT01": ("老王", None), "ACT02": ("M001", "阿明"), "ACT03": ("F001", "小安"), "ACT99": ("頂替高個子", None)})
        self.assertEqual(p["ACT03"]["img"], {"anchor_face": "ACT03_anchor_face"})
        self.assertEqual((p["ACT02"]["height"], p["ACT02"]["img"], p["ACT02"]["voice"]), (185, {"face_front": "ACT02_U1"}, {"calm": "ACT02_R1"}))
        s.db.close()

    def test_local_casting_is_not_overwritten(self):
        self.table("編號,名字,性別,年齡,身高\nACT01,小安,女,30,163\n")
        png(os.path.join(self.dir, "ACT01_小安", "臉錨點.png"), 600, 800)
        s = Store(os.path.join(self.tmp.name, "data"))
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        rev, lib = s.library()
        lib["people"][0].update(local=True, img={"anchor_face": "ACT01_local"})
        s.save_library(lib, rev)
        self.table("編號,名字,性別,年齡,身高\nACT01,小安,女,31,164\n")
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        p = s.library()[1]["people"][0]
        self.assertEqual((p["age"], p["height"], p["img"]["anchor_face"]), (31, 164, "ACT01_local"))
        s.db.close()

    def test_voices_come_with_the_pack(self):
        """包裡有「聲音」資料夾：每人一段，匯入就是他講話的聲音。再匯入不會多一份；在網頁上換過的不換回來；換了一段會給新號碼。"""
        def say(name, hz):
            os.makedirs(os.path.join(self.dir, "聲音"), exist_ok=True)
            with wave.open(os.path.join(self.dir, "聲音", name), "wb") as w:
                w.setparams((1, 2, 24000, 0, "NONE", ""))
                w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(6.283 * hz * i / 24000))) for i in range(24000)))
        self.table("編號,代號,名字,性別,年齡,身高\nACT01,an,小安,女,30,163\nACT02,ming,阿明,男,34,185\nACT03,mei,小美,女,25,158\n")
        say("ACT01.wav", 200)
        say("Ming.wav", 120)
        say("ACT77.wav", 300)
        with open(os.path.join(self.dir, "聲音", "mei.wav"), "wb") as f:
            f.write("這不是聲音".encode("utf-8"))
        people, problems = seeds.scan(self.dir)
        text = "\n".join(t for _, t in problems)
        self.assertIn("ACT77.wav", text)
        self.assertRegex(text, "小美：聲音「mei.wav」打不開")
        self.assertNotIn("資料夾「聲音」", text)
        s = Store(os.path.join(self.tmp.name, "data"))
        who = lambda: {p["id"]: p for p in s.library()[1]["people"]}
        for _ in range(2):
            seeds.bring_in(s, seeds.scan(self.dir)[0])
            p = who()
            self.assertEqual([p[k]["voice"] for k in sorted(p)], [{"chat": "ACT01_M01"}, {"chat": "ACT02_M01"}, {}])
        m = s.media("ACT01_M", "voice")
        self.assertEqual([(x["id"], x["nc"], x["dur"]) for x in m], [("ACT01_M01", True, 1.0)])
        self.assertTrue(s.media_path("ACT01_M01").endswith("ACT01_M01.wav"))
        say("ACT01.wav", 210)                        # 包裡換了一段：沒在網頁上動過的跟著換，號碼是新的
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        self.assertEqual(who()["ACT01"]["voice"], {"chat": "ACT01_M02"})
        rev, lib = s.library()
        lib["people"][0]["voice"]["chat"] = "ACT01_R1"      # 自己換過的，之後怎麼匯入都不動
        s.save_library(lib, rev)
        say("ACT01.wav", 220)
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        self.assertEqual(who()["ACT01"]["voice"], {"chat": "ACT01_R1"})
        with open(os.path.join(self.dir, "聲音", "Ming.txt"), "wb") as f:      # 這段唸的是別句話：旁邊放文字檔，記在那段聲音身上。只補文字也算換一段
            f.write("\ufeff湯頭很濃，\r\n 我自己吃完一整碗。\r\n".encode("utf-8"))
        for _ in range(2):
            seeds.bring_in(s, seeds.scan(self.dir)[0])
        self.assertEqual([(m["id"], m.get("said")) for m in s.media("ACT02_M", "voice")], [("ACT02_M01", None), ("ACT02_M02", "湯頭很濃， 我自己吃完一整碗。")])
        self.assertEqual(who()["ACT02"]["voice"], {"chat": "ACT02_M02"})
        shutil.rmtree(os.path.join(self.dir, "聲音"))       # 之後的包沒帶聲音，原本的還在
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        self.assertEqual([who()[k]["voice"] for k in ("ACT01", "ACT02")], [{"chat": "ACT01_R1"}, {"chat": "ACT02_M02"}])
        s.db.close()

    def test_small_pack_of_voices(self):
        """只有聲音、背景和個性的小包，不用 people.csv：補給已經在選角板上的人。他自己換過、寫過的不動；圖和數字不動；對不到、打不開、不是 wav 的都講出來。"""
        few = os.path.join(self.tmp.name, "few")
        os.makedirs(os.path.join(few, "我的聲音"))

        def say(name, hz, d=os.path.join(few, "我的聲音")):
            os.makedirs(d, exist_ok=True)
            with wave.open(os.path.join(d, name), "wb") as w:
                w.setparams((1, 2, 24000, 0, "NONE", ""))
                w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(6.283 * hz * i / 24000))) for i in range(24000)))

        def run(do):
            out = io.StringIO()
            with mock.patch.object(seeds.config, "load", return_value=mock.Mock(path=lambda *a: os.path.join(self.tmp.name, "data"))), contextlib.redirect_stdout(out):
                return seeds.main([do, few]), out.getvalue()
        say("F001_小安.wav", 200)
        code, text = run("check")
        self.assertEqual((code, "選角板上還沒有人" in text), (1, True))
        self.table("編號,代號,名字,性別,年齡,身高\nACT01,an,小安,女,30,163\nACT02,ming,阿明,男,34,185\nACT03,mei,小美,女,25,158\nACT04,qi,小琪,女,28,166\n")
        s = Store(os.path.join(self.tmp.name, "data"))
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        rev, lib = s.library()
        lib["people"][2]["voice"] = {"chat": "ACT03_R1"}                     # 小美：他自己換過聲音，也寫過背景
        lib["people"][2]["story"] = "我寫的。"
        lib["people"].append({"id": "ACT05", "name": "M002", "alias": "路人", "sex": "M", "age": 40, "height": 172, "build": {}, "img": {}, "outfits": [], "voice": {}, "dress": "W01"})      # 他在網頁上自己加的
        s.save_library(lib, rev)
        for name, hz in (("m001 低一點.wav", 110), ("F002.wav", 230), ("ACT04.wav", 240), ("F003.wav", 250), ("M002.wav", 130), ("F099.wav", 300)):
            say(name, hz)
        for name in ("F001.mp3", "壞的.wav"):
            with open(os.path.join(few, name), "wb") as f:
                f.write(b"nope")
        with open(os.path.join(few, "people_背景.csv"), "w", encoding="utf-8-sig") as f:
            f.write("名字,背景和個性,想要怎樣的聲音,身高\nF001,好強。,低一點,170\n小美,別人寫的。,,\nF088,沒這個人,,\n")
        before = s.library()
        code, text = run("check")
        self.assertEqual((code, s.library()), (0, before))                    # 只看，什麼都沒動
        for x in ("1 個聲音檔不是 wav", "選角板上還沒有 F099，「F099.wav」先跳過", "「壞的.wav」對不到", "F002：你在網頁上換過聲音，不動", "F002：你在網頁上寫過「背景和個性」，不動", "F003：有兩個聲音，「F003.wav」沒有用", "表格裡的身高要跟整包角色一起匯入", "表格寫的「F088」對不到",
                  "會補聲音 4 位：F001、F003、M001、M002", "會補背景和個性 1 位：F001", "會補想要怎樣的聲音 1 位：F001"):
            self.assertIn(x, text)
        self.assertEqual(run("import")[0], 0)
        p = {x["id"]: x for x in s.library()[1]["people"]}
        self.assertEqual([p[k]["voice"].get("chat") for k in sorted(p)], ["ACT01_M01", "ACT02_M01", "ACT03_R1", "ACT04_M01", "ACT05_M01"])
        self.assertEqual((p["ACT01"]["story"], p["ACT01"]["wish"], p["ACT01"]["height"], p["ACT03"]["story"]), ("好強。", "低一點", 163, "我寫的。"))
        self.assertNotIn("table", p["ACT05"])                                 # 自己加的人還是自己加的，衣服照網頁上挑的
        code, text = run("import")                                            # 同一包再拖一次：都一樣，不多一份
        self.assertEqual((code, "本來就一樣的 6 樣" in text, "什麼都沒有動" in text, len(s.media("ACT01_M", "voice"))), (0, True, True, 1))
        say("F001_小安.wav", 210)                                             # 換一段：沒動過的跟著換，號碼是新的；自己加的那位沒有上次的紀錄，不動
        say("M002.wav", 140)
        self.assertIn("M002：你在網頁上換過聲音，不動", run("import")[1])
        p = {x["id"]: x for x in s.library()[1]["people"]}
        self.assertEqual((p["ACT01"]["voice"], p["ACT05"]["voice"]), ({"chat": "ACT01_M02"}, {"chat": "ACT05_M01"}))
        seeds.bring_in(s, seeds.scan(self.dir)[0])                            # 之後整包角色再匯入，小包補的還在
        p = {x["id"]: x for x in s.library()[1]["people"]}
        self.assertEqual((p["ACT01"]["voice"], p["ACT01"]["story"], p["ACT01"]["wish"]), ({"chat": "ACT01_M02"}, "好強。", "低一點"))
        s.db.close()
        with open(os.path.join(few, "臉.png"), "wb") as f:                    # 有圖沒表格的，是忘了放表格，照舊擋下來
            f.write(b"x")
        self.assertIsNone(seeds.small_pack(few))
        self.assertIsNone(seeds.small_pack(self.dir))

    def test_voice_named_by_number(self):
        """整包角色裡的聲音，檔名寫流水號也對得到：照表格的順序，女生、男生各數各的。"""
        os.makedirs(os.path.join(self.dir, "聲音"))
        for name in ("F002_小美.wav", "M001.wav", "ACT02.wav"):
            with wave.open(os.path.join(self.dir, "聲音", name), "wb") as w:
                w.setparams((1, 2, 24000, 0, "NONE", ""))
                w.writeframes(bytes(48000))
        self.table("編號,名字,性別,年齡,身高\nACT01,小安,女,30,163\nACT02,阿明,男,34,185\nACT03,小美,女,25,158\n")
        people, problems = seeds.scan(self.dir)
        self.assertEqual([os.path.basename(p["sound"]) for p in people], ["", "M001.wav", "F002_小美.wav"])
        self.assertIn("ACT02 阿明：有兩個聲音，「ACT02.wav」沒有用。", [t for _, t in problems])

    def test_clothes_from_the_table_or_the_page(self):
        """穿著可以寫在表格，也可以在網頁上打。表格空著就不要把網頁上打的洗掉。"""
        self.table("編號,名字,性別,身高,特徵,穿著,備註\nACT01,小安,女,163,,灰色帽T、牛仔褲,\nACT02,阿明,男,185,,,\n")
        s = Store(os.path.join(self.tmp.name, "data"))
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        rev, lib = s.library()
        self.assertEqual([p["wear"] for p in lib["people"]], ["灰色帽T、牛仔褲", ""])
        lib["people"][1]["wear"] = "白襯衫"
        s.save_library(lib, rev)
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        self.assertEqual([p["wear"] for p in s.library()[1]["people"]], ["灰色帽T、牛仔褲", "白襯衫"])
        s.db.close()

    def pack(self, *rows, head="slug,名稱,性別,身高cm,年齡,招牌特徵,不可變動事項", big=("head-anchor", "face-anchor-approved"), at=None):
        """英文代號的那種包：一人一個資料夾，表格沒有編號。"""
        at = at or self.dir
        os.makedirs(at, exist_ok=True)
        with open(os.path.join(at, "people.csv"), "w", encoding="utf-8-sig") as f:
            f.write("\n".join([head, *rows]) + "\n")
        for r in rows:
            d = os.path.join(at, r.split(",")[0])
            os.makedirs(d, exist_ok=True)
            for n in ("head-anchor", "face-anchor-approved", "character-sheet", "view-front", "view-side", "view-back", "face-front", "face-three-quarter", "face-side", "expr-neutral", "expr-smile", "expr-surprised", "expr-speaking"):
                png(os.path.join(d, n + ".png"), *((600, 700) if n in big or n == "character-sheet" else (200, 400)))

    def test_a_pack_with_english_names_and_worded_ages(self):
        shutil.rmtree(os.path.join(self.dir, "ACT01_小安"))
        self.pack("tall-one,高個子,女,171,二十幾歲後半,左眉有痣；長直黑髮側分,頭髮不可剪短", "old-man,老伯,男,158,六十幾歲後段,禿頭；駝背,", "who,看不出來,女,160,成年,圓臉,")
        people, problems = seeds.scan(self.dir)
        self.assertEqual([(p["id"], p["seed"], p["age"], p["height"], p["hair"], p["keep"], len(p["files"])) for p in people],
                         [("ACT01", "tall-one", 27, 171, "long", "頭髮不可剪短", 13), ("ACT02", "old-man", 67, 158, "thin", "", 13), ("ACT03", "who", None, 160, "long", "", 13)])
        text = [t for _, t in problems]
        self.assertFalse([k for k, _ in problems if k == "擋"])
        self.assertEqual(len([t for t in text if "短邊不到 512" in t]), 1, "太小的圖併成一行，不要一張一行洗版")
        self.assertIn("沒有年齡，年齡感就沒有東西可以對：看不出來。", text)
        self.assertTrue(any("高個子 27、老伯 67" in t for t in text), "年齡是猜的要講")
        self.assertTrue(any("看不出髮型" in t and "看不出來" in t and "高個子" not in t for t in text))
        self.pack("tall-one,高個子,女,171,30,,", big=())
        self.assertTrue(any("認臉的那張太小（最小的 200×400）" in t for _, t in seeds.scan(self.dir)[1]))

    def test_packs_unzipped_side_by_side(self):
        """四包各自解壓縮，拖最外面那層也要能匯入。"""
        out, rows = os.path.join(self.tmp.name, "all"), ("a-one,甲,女,160,30,長髮,", "b-two,乙,男,185,40,短髮,")
        for part, one in (("part-a", rows[0]), ("part-b", rows[1])):
            self.pack(one, at=os.path.join(out, part))
            with open(os.path.join(out, part, "people.csv"), "w", encoding="utf-8-sig") as f:       # 每包的表格都是全部的人
                f.write("slug,名稱,性別,身高cm,年齡,招牌特徵,不可變動事項\n" + "\n".join(rows) + "\n")
        people, problems = seeds.scan(out)
        self.assertEqual([(p["name"], len(p["files"])) for p in people], [("甲", 13), ("乙", 13)])
        self.assertFalse([t for _, t in problems if "資料夾" in t])

    def test_page_changes_win_unless_the_table_changed(self):
        """在網頁上調過的身材、身高、年齡，再匯入一次不能被表格洗掉。表格真的改過的那一格才照表格。順序換了也認得是同一位。"""
        a, b = "a-one,甲,女,160,二十幾歲,長髮,", "b-two,乙,女,165,30,短髮,"
        self.pack(a, b)
        s = Store(os.path.join(self.tmp.name, "data"))
        self.assertEqual(seeds.bring_in(s, seeds.scan(self.dir)[0]), [])
        rev, lib = s.library()
        lib["people"][0].update(height=171, age=24, wear="灰色帽T")
        lib["people"][0]["build"].update(bust=-1.2, waist=0.7)
        s.save_library(lib, rev)
        self.pack("b-two,乙,女,167,30,短髮,", a)
        self.assertEqual(seeds.bring_in(s, seeds.scan(self.dir)[0]), [])
        p = {x["seed"]: x for x in s.library()[1]["people"]}
        self.assertEqual([(k, p[k]["id"], p[k]["height"], p[k]["age"]) for k in ("a-one", "b-two")], [("a-one", "ACT01", 171, 24), ("b-two", "ACT02", 167, 30)])
        self.assertEqual((p["a-one"]["build"]["bust"], p["a-one"]["build"]["waist"], p["a-one"]["wear"]), (-1.2, 0.7, "灰色帽T"))
        s.db.close()

    def test_bodies_that_are_final_and_not(self):
        """表格寫身材定案的，種子圖的身體就是他。沒寫的還沒定，在本地挑過之後，種子圖的身體不能再混進來。"""
        head = "slug,名稱,性別,身高cm,年齡,身材定案,身材類型,腰"
        self.pack("a-one,甲,女,160,30,,很瘦、骨感,", "b-two,乙,男,185,40,是,高壯、骨架大,1.5", head=head)
        s = Store(os.path.join(self.tmp.name, "data"))
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        rev, lib = s.library()
        a, b = lib["people"]
        self.assertEqual(([a["local"], b["local"]], b["img"]["view_front"], b["build"]["shoulder"], b["build"]["waist"]), ([False, True], "ACT02_view_front", 1.7, 1.5))
        self.assertEqual((a["build"]["bust"], "bust" in b["build"]), (-1.5, False), "胸部那兩欄只有女生有")
        a.update(local=True, img={"anchor_head": "ACT01_anchor_head", "view_front": "ACT01_S02"})
        s.save_library(lib, rev)
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        rev, lib = s.library()
        a, b = lib["people"]
        self.assertEqual((a["img"], "shots" in a, "shots" in b), ({"anchor_head": "ACT01_anchor_head", "view_front": "ACT01_S02"}, False, False))
        # 定案之後身材又變了：照片上還是原本的，要記著從哪裡推起。甲是表格改的，乙是他在網頁上拉的
        was, b["build"] = dict(a["build"]), {**b["build"], "waist": 0.5}
        s.save_library(lib, rev)
        self.pack("a-one,甲,女,160,30,,很瘦、骨感,2", "b-two,乙,男,185,40,是,高壯、骨架大,1.5", head=head)
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        a, b = s.library()[1]["people"]
        self.assertEqual((a["shots"], a["build"]["waist"]), ({"ACT01_S02": was}, 2.0))
        self.assertEqual((b["shots"]["ACT02_view_front"]["waist"], b["build"]["waist"]), (1.5, 0.5), "表格寫定案的，種子圖就是表格寫的身材")
        s.db.close()

    def test_body_fixed_by_the_table(self):
        """身材定案寫「照表格」：數字定死了，可是照片還是雲端那種一般身材。要記著從一般身材推起，不能當作照片已經是他的身材。"""
        import prompt
        head, s = "slug,名稱,性別,身高cm,年齡,身材定案,身材類型", Store(os.path.join(self.tmp.name, "data"))
        plain = lambda n: {"ACT0%d_%s" % (n, v): {} for v in seeds.BODIES}                # noqa: E731  正面、側面、背面三張都是
        self.pack("a-one,甲,女,160,30,,", "b-two,乙,女,165,40,照表格,高挑長腿", head=head)
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        self.assertEqual([(p["local"], p.get("shots")) for p in s.library()[1]["people"]], [(False, None), (True, plain(2))])
        self.pack("a-one,甲,女,160,30,照表格,很瘦、骨感", "b-two,乙,女,165,40,照表格,高挑長腿", head=head)      # 之前沒定案的，後來補一張表
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        a, b = s.library()[1]["people"]
        self.assertEqual((a["local"], a["build"]["waist"], a["shots"], b["shots"]), (True, -1.6, plain(1), plain(2)))
        first = prompt.cast(a, "outfit", wear={"id": "W1", "name": "藍套裝", "img": "W1_pic"})[1][0]
        self.assertEqual((first, first.who["id"], first.base), ("ACT01_view_front", "ACT01", {"build": {}}), "出圖之前，全身照要先從一般身材推成她的")
        s.db.close()

    def test_wardrobe(self):
        """服裝庫：一件一張，照表格的順序，表格沒寫的排最後。表格的「衣服」對得到檔名或名稱。改過的名字留著，拿掉的號碼不再發。"""
        self.pack("a-one,甲,女,160,30,藍套裝", "b-two,乙,女,165,30,", head="slug,名稱,性別,身高cm,年齡,衣服")
        d = os.path.join(self.dir, "服裝庫")
        os.makedirs(d)
        for n in ("suit", "dress", "loose"):
            png(os.path.join(d, n + ".png"), 200, 400)
        with open(os.path.join(d, "服裝.csv"), "w", encoding="utf-8-sig") as f:
            f.write("圖檔,名稱,性別,說明,原本誰穿,分類\nsuit.png,藍套裝,女,淺藍西裝外套和窄裙,甲, 制服 \ndress.png,黑洋裝,女,黑色及膝洋裝,\nlost.png,不見的,女,,,\n")
        with open(os.path.join(self.dir, "英文對照.csv"), "w", encoding="utf-8-sig") as f:
            f.write("中文,英文\n黑色及膝洋裝,a black knee-length dress\n")
        clothes, problems = seeds.scan_clothes(self.dir)
        self.assertEqual(([c["name"] for c in clothes], [t for _, t in problems]), (["藍套裝", "黑洋裝", "loose"], ["服裝庫的表格寫了、但是沒有圖：lost.png。"]))
        s = Store(os.path.join(self.tmp.name, "data"))
        rev, lib = s.library()
        s.save_library({**lib, "gone": ["W04"]}, rev)
        for turn in range(2):
            people, problems = seeds.scan(self.dir)
            self.assertFalse([t for _, t in problems if "服裝庫" in t])
            seeds.bring_in(s, people, seeds.scan_clothes(self.dir)[0], seeds.dictionary(self.dir))
            rev, lib = s.library()
            ward = {w["seed"]: w for w in lib["wardrobe"]}
            self.assertEqual(sorted(w["id"] for w in ward.values()), ["W05", "W06", "W07"])
            self.assertTrue(all(s.media_path(w["img"]) for w in ward.values()))
            self.assertEqual((lib["people"][0]["dress"], lib["people"][1]["dress"]), (ward["suit"]["id"], "" if not turn else ward["loose"]["id"]))
            self.assertEqual(ward["dress"]["name"], "黑洋裝" if not turn else "喪服")
            self.assertEqual([ward[k]["group"] for k in ("suit", "dress", "loose")], ["制服", "", ""])
            self.assertEqual(lib["words"], {"黑色及膝洋裝": "a black knee-length dress"})
            ward["dress"]["name"], lib["people"][1]["dress"] = "喪服", ward["loose"]["id"]
            s.save_library(lib, rev)
        s.db.close()

    def test_dress_said_by_file_name(self):
        """表格的「衣服」寫圖檔名，有沒有 .jpg 都對得到。對不到的要講是誰、寫了什麼，不能默默變空。"""
        self.pack("a-one,甲,女,160,30,suit.png", "b-two,乙,女,165,30,suit", "c-three,丙,女,165,30,沒有這套.jpg", "d-four,丁,女,165,30,", head="slug,名稱,性別,身高cm,年齡,衣服")
        d = os.path.join(self.dir, "服裝庫")
        os.makedirs(d)
        png(os.path.join(d, "suit.png"), 200, 400)
        s, lost = Store(os.path.join(self.tmp.name, "data")), []
        seeds.bring_in(s, seeds.scan(self.dir)[0], seeds.scan_clothes(self.dir)[0], lost=lost)
        self.assertEqual([p["dress"] for p in s.library()[1]["people"]], ["W01", "W01", "", ""])
        self.assertEqual(lost, [("丙", "沒有這套.jpg")])
        s.db.close()

    def test_later_people_table(self):
        """後來補一張 people_身材.csv：只寫代號和要改的那幾格。沒寫的照舊，他在網頁上拉過的也照舊。寫錯代號要講，不要默默跳過。"""
        self.pack("a-one,甲,女,160,30,0,0", "b-two,乙,女,165,41,0,0.5", head="slug,名稱,性別,身高cm,年齡,腰,臀")
        s = Store(os.path.join(self.tmp.name, "data"))

        def bring():
            people, problems = seeds.scan(self.dir)
            seeds.bring_in(s, people)
            rev, lib = s.library()
            return rev, lib, [t for _, t in problems if "people_" in t]
        rev, lib, _ = bring()
        lib["people"][1]["build"]["shoulder"] = -1.5
        s.save_library(lib, rev)
        with open(os.path.join(self.dir, "people_身材.csv"), "w", encoding="utf-8-sig") as f:
            f.write("slug,腰,胸部大小\nB-Two,-1.2,1.3\nc-three,1,1\n")
        for _ in range(2):
            _, lib, told = bring()
            a, b = lib["people"]
            self.assertEqual((a["id"], a["build"]["waist"], a["age"]), ("ACT01", 0.0, 30))
            self.assertEqual((b["id"], b["name"], b["alias"], b["height"], b["age"]), ("ACT02", "F002", "乙", 165.0, 41))
            self.assertEqual({k: b["build"][k] for k in ("waist", "bust", "hip", "shoulder")}, {"waist": -1.2, "bust": 1.3, "hip": 0.5, "shoulder": -1.5})
            self.assertEqual(told, ["「people_身材.csv」寫的「c-three」對不到 people.csv 裡的人，這一列先跳過。"])
        # 新來的人：表上有、圖的資料夾也在，接在最後面。再補一次、另外那張表還在，都不會多一個人
        for slug in ("d-four", "e-five"):
            os.makedirs(os.path.join(self.dir, slug))
            png(os.path.join(self.dir, slug, "head-anchor.png"), 600, 700)
        with open(os.path.join(self.dir, "people_新角色.csv"), "w", encoding="utf-8-sig") as f:
            f.write("編號,slug,名稱,性別,身高cm,髮型,身材定案\nACT07,d-four,丁,女,160,長髮,\n,e-five,戊,男,170,短髮,是\n")
        with open(os.path.join(self.dir, "people_備註.csv"), "w", encoding="utf-8-sig") as f:              # 檔名排在新角色前面，一樣對得到新來的人
            f.write("slug,備註\nd-four,跟乙很像\n")
        for _ in range(2):
            _, lib, told = bring()
            self.assertEqual(lib["people"][3]["note"], "跟乙很像")
            self.assertEqual([(p["id"], p["name"], p["alias"], p["height"], p["age"], p["local"], sorted(p["img"])) for p in lib["people"]][2:],
                             [("ACT04", "M001", "戊", 170.0, None, True, ["anchor_head"]), ("ACT07", "F003", "丁", 160.0, None, False, ["anchor_head"])])
            self.assertEqual((lib["people"][1]["build"]["waist"], len(told)), (-1.2, 1))
        s.db.close()

    def test_later_clothes_pack(self):
        """後來補的服裝包解開在同一個資料夾：原本的表和英文都還在，新的接在最後面，號碼往下排，他改過的名字不動。"""
        self.pack("a-one,甲,女,160,30,", head="slug,名稱,性別,身高cm,年齡,衣服")
        d = os.path.join(self.dir, "服裝庫")
        os.makedirs(d)

        def put(tail, rows, words):
            for f, *_ in rows:
                png(os.path.join(d, f), 40, 80)
            with open(os.path.join(d, "服裝%s.csv" % tail), "w", encoding="utf-8-sig") as f:
                f.write("圖檔,名稱,性別,說明,原本誰穿,分類\n" + "".join("%s,%s,女,%s,,%s\n" % r for r in rows))
            with open(os.path.join(self.dir, "英文對照%s.csv" % tail), "w", encoding="utf-8-sig") as f:
                f.write("中文,英文\n" + "".join("%s,%s\n" % w for w in words))

        s = Store(os.path.join(self.tmp.name, "data"))

        def bring():
            seeds.bring_in(s, seeds.scan(self.dir)[0], seeds.scan_clothes(self.dir)[0], seeds.dictionary(self.dir))
            return s.library()
        put("", [("x-9.png", "第一套", "灰背心", "工作服"), ("m-1.png", "第二套", "藍背心", "工作服")], [("灰背心", "a grey vest")])
        rev, lib = bring()
        lib["wardrobe"][0]["name"] = "他改的名字"
        s.save_library(lib, rev)
        put("_補2套", [("a-2.png", "第三套", "紅背心", "工作服"), ("a-1.png", "第四套", "黃背心", "外出服")], [("紅背心", "a red vest"), ("黃背心", "a yellow vest")])
        for _ in range(2):
            lib = bring()[1]
            self.assertEqual([(w["id"], w["name"], w["group"]) for w in lib["wardrobe"]],
                             [("W01", "他改的名字", "工作服"), ("W02", "第二套", "工作服"), ("W03", "第三套", "工作服"), ("W04", "第四套", "外出服")])
            self.assertEqual(lib["words"], {"灰背心": "a grey vest", "紅背心": "a red vest", "黃背心": "a yellow vest"})
        with open(os.path.join(d, "服裝_補2套.csv"), "a", encoding="utf-8") as f:
            f.write("x-9,,,,,新的一類\nm-1,,,,,新的一類\n沒有這件,,,,,新的一類\n")
        with open(os.path.join(d, "服裝_補身材.csv"), "w", encoding="utf-8-sig") as f:          # 圖上那個人不是一般身材
            f.write("圖檔,身材類型,腰\nx-9,豐滿,\nm-1,,1.2\n")
        self.assertEqual(seeds.scan_clothes(self.dir)[1], [], "只改分類的那幾列，沒有圖也不用講")
        self.assertEqual([(w["id"], w["name"], w["text"], w["group"]) for w in bring()[1]["wardrobe"][:3]],
                         [("W01", "他改的名字", "灰背心", "新的一類"), ("W02", "第二套", "藍背心", "新的一類"), ("W03", "第三套", "紅背心", "工作服")], "補的表只寫分類，其他格照舊")
        lib = s.library()[1]
        self.assertEqual([w.get("build") for w in lib["wardrobe"][:3]], [next(b["build"] for b in core.R["bodies"] if b["sex"] == "F" and b["key"] == "full"), {"waist": 1.2}, None])
        lib["wardrobe"][0].pop("build")
        s.save_library(lib, s.library()[0])
        self.assertNotIn("build", bring()[1]["wardrobe"][0], "他在網頁上改回一般身材，再匯入一次也不會變回去")
        s.db.close()

    def test_add_on_packs_dragged_on_their_own(self):
        """補充包不用跟原本那包放在一起：直接拖，疊在選角板已經有的人上面。先後怎麼排，結果都跟全部解開在同一個資料夾一樣；他在網頁上改過的都還在。"""
        def table(at, name, *rows):
            os.makedirs(at, exist_ok=True)
            with open(os.path.join(at, name), "w", encoding="utf-8-sig") as f:
                f.write("\n".join(rows) + "\n")

        def photos(at, slug):
            os.makedirs(os.path.join(at, slug))
            for n in ("head-anchor", "view-front"):
                png(os.path.join(at, slug, n + ".png"), 600, 700)

        def clothes(at, tail, rows, more=()):
            table(os.path.join(at, "服裝庫"), "服裝%s.csv" % tail, "圖檔,名稱,性別,說明,原本誰穿,分類", *["%s.png,%s,女,%s,," % (f, n, n) for f, n in rows], *more)
            for f, _ in rows:
                png(os.path.join(at, "服裝庫", f + ".png"), 40, 80)
        base, one, two, three = [os.path.join(self.tmp.name, "packs", x) for x in ("原本那包", "補1", "補2", "補3")]
        self.pack("a-one,甲,女,160,30,頭髮不可剪短,工作服,,0.5", "b-two,乙,男,185,41,,,高壯、骨架大,", "c-three,丙,女,165,25,,,,", head="slug,名稱,性別,身高cm,年齡,不可變動事項,衣服,身材類型,臀", at=base)
        clothes(base, "", [("x-9", "工作服"), ("m-1", "大衣")])
        table(one, "people_流水號.csv", "slug,名稱,別名", "a-one,F001,甲", "b-two,M001,乙", "c-three,F002,丙")
        table(one, "people_身材.csv", "slug,身材定案,身材類型,腰", "a-one,照表格,高挑長腿,", "c-three,照表格,,1.5")
        table(one, "英文對照_補.csv", "中文,英文", "紅背心,a red vest")
        clothes(one, "_補.csv"[:-4], [("n-2", "紅背心"), ("n-1", "黃背心")], ["m-1,,,,,外套"])                                  # 最後那列：舊的那件只改分類，沒有附圖
        for at, slug, row in ((two, "d-four", "ACT04,d-four,F003,丁,女,158,,長髮,紅背心,照表格,-1.2"), (three, "e-five", "ACT05,e-five,F004,戊,女,162,,短髮,黃背心,照表格,0.9")):
            photos(at, slug)
            table(at, "people_%s.csv" % slug, "編號,slug,名稱,別名,性別,身高cm,年齡,髮型,衣服,身材定案,腰", row)

        def run(do, at, data):
            out = io.StringIO()
            with mock.patch.object(seeds.config, "load", return_value=mock.Mock(path=lambda *a: data)), contextlib.redirect_stdout(out):
                return seeds.main([do, at]), out.getvalue()

        def start(name):
            """原本那包先匯入，他在網頁上動過幾樣。"""
            data = os.path.join(self.tmp.name, "data " + name)
            self.assertEqual(run("import", base, data)[0], 0)
            s = Store(data)
            rev, lib = s.library()
            lib["people"][0].update(marks="我寫的特徵", age=33)
            lib["people"][0]["build"]["shoulder"] = -1.5
            lib["people"][2]["build"]["waist"] = -2.0
            lib["wardrobe"][1]["name"] = "我的大衣"
            s.save_library(lib, rev)
            s.db.close()
            return data

        def look(data):
            s = Store(data)
            lib = s.library()[1]
            s.db.close()
            return {**{k: v for k, v in lib.items() if k in ("people", "wardrobe", "words")}}
        code, text = run("check", one, os.path.join(self.tmp.name, "data 空的"))
        self.assertEqual((code, "選角板上還沒有人。跟原本那包一起拖進來就好" in text), (1, True), text)
        whole = os.path.join(self.tmp.name, "packs", "全部解開")
        for at in (base, one, two, three):
            shutil.copytree(at, whole, dirs_exist_ok=True)
        data = start("一個資料夾")
        self.assertEqual(run("import", whole, data)[0], 0)
        want = look(data)
        a, b, c, d, e = want["people"]
        self.assertEqual([(p["id"], p["name"], p["alias"], p["dress"], p["local"]) for p in want["people"]],
                         [("ACT01", "F001", "甲", "W01", True), ("ACT02", "M001", "乙", "", False), ("ACT03", "F002", "丙", "", True), ("ACT04", "F003", "丁", "W03", True), ("ACT05", "F004", "戊", "W04", True)])
        self.assertEqual((a["marks"], a["age"], a["build"]["legs"], a["build"]["shoulder"], a["build"]["hip"], c["build"]["waist"]), ("我寫的特徵", 33, 1.6, 0.2, -0.6, 1.5), "表格這次改到的照表格，其他留他改的")
        self.assertEqual([(w["id"], w["name"], w["group"]) for w in want["wardrobe"]], [("W01", "工作服", ""), ("W02", "我的大衣", "外套"), ("W03", "紅背心", ""), ("W04", "黃背心", "")])
        for k, order in enumerate(itertools.permutations((one, two, three))):
            data = start(str(k))
            for at in order:
                self.assertEqual(run("check", at, data)[0], 0)
                code, text = run("import", at, data)
                self.assertEqual(code, 0, text)
            for at in (*order, base, whole, None):            # 都進來以後，哪一包再單獨拖一次都不會變。原本那包最要緊：定好的身材不能被舊表格蓋回去
                self.assertEqual(look(data), want, order)
                if at:
                    self.assertNotIn("定好的身材", run("import", at, data)[1])
        # 講的話：改到幾位、幾位是新來的；早就在的人缺什麼不再講一遍
        text = run("check", one, start("第一次"))[1]
        self.assertIn("疊在選角板已經有的 3 位上面，只動這包寫到的：新來的 0 位，改到 3 位，服裝 2 套，改字的服裝 1 套，英文對照 1 句。", text)
        self.assertNotIn("[提醒]", text)
        self.assertIn("疊在選角板已經有的 5 位上面，只動這包寫到的：新來的 0 位，改到 0 位，服裝 2 套，英文對照 1 句。", run("check", one, data)[1], "跟上次一樣的，不說有改到誰")
        # 原本那包真的改了一格：只動那一格。會改到定好的身材要先講，舊版程式匯入的（沒有記每一格寫過什麼）也一樣
        sheet = os.path.join(base, "people.csv")
        with open(sheet, encoding="utf-8-sig") as f:
            first = f.read()
        for was, new, told in (("乙,男,185", "乙,男,186", False), ("丙,女,165,25,,,,", "丙,女,165,25,,,,-1.1", True)):
            self.assertIn(was, first)
            with open(sheet, "w", encoding="utf-8-sig") as f:
                f.write(first.replace(was, new))
            text = run("check", base, data)[1]
            self.assertEqual("這包的表格會改掉 1 位已經定好的身材：F002。不是要改身材的話，先不要匯入。" in text, told, text)
            run("import", base, data)
        got = look(data)["people"]
        self.assertEqual([p["height"] for p in got], [160.0, 185.0, 165.0, 158.0, 162.0], "第二次那份寫回 185")
        self.assertEqual((got[2]["build"]["waist"], got[2]["build"]["hip"], got[0]["marks"], got[0]["build"]), (1.5, -1.1, "我寫的特徵", want["people"][0]["build"]))
        s = Store(data)
        rev, lib = s.library()
        for p in lib["people"]:
            p["table"].pop("cells")
        s.save_library(lib, rev)
        s.db.close()
        self.assertIn("這包的表格會改掉 1 位已經定好的身材：F001。", run("check", base, data)[1])
        run("import", base, data)
        got = look(data)["people"]
        self.assertEqual((got[0]["build"]["hip"], got[0]["build"]["legs"], got[2]["build"]["waist"], [p["local"] for p in got]), (0.5, 1.6, 1.5, [True, False, True, True, True]), "空白的格子不算")
        with open(sheet, "w", encoding="utf-8-sig") as f:
            f.write(first)
        data = start("少一包")
        table(one, "people_新.csv", "slug,名稱,性別,身高cm", "d-four,丁,女,158", "e-five,F002,女,199", "z-nobody,,,")
        text = run("import", one, data)[1]
        self.assertIn("這幾位是新來的，可是這一包沒有他們的照片，先跳過：丁、F002。放照片的那一包也要拖。", text)
        self.assertIn("「people_新.csv」寫的「z-nobody」對不到選角板上的人，這一列先跳過。", text)
        self.assertEqual([(p["name"], p["height"]) for p in look(data)["people"]], [("F001", 160.0), ("M001", 185.0), ("F002", 165.0)], "新來的人號碼跟現有的一樣，不能寫到別人身上")
        # 只有一張表：改角色設定的照樣收；整包都認不得的要講
        few, odd = os.path.join(self.tmp.name, "packs", "一張表"), os.path.join(self.tmp.name, "packs", "別的東西")
        table(few, "people_特徵.csv", "名稱,招牌特徵,身高cm", "F002,尖下巴,167")
        self.assertEqual(run("import", few, data)[0], 0)
        self.assertEqual([(p["marks"], p["height"], p["build"]["waist"]) for p in look(data)["people"]], [("我寫的特徵", 160.0, -0.8), ("", 185.0, 0.6), ("尖下巴", 167.0, 1.5)])
        photos(odd, "somebody")
        code, text = run("import", odd, data)
        self.assertEqual((code, "資料夾「somebody」對不到選角板上的人" in text, "沒有認得的東西" in text), (1, True, True), text)

    def lay(self, files, at="drop"):
        """照清單擺檔案：值是字就寫字，是 (寬, 高) 就畫一張圖，是數字就當作幾分鐘前的空檔。"""
        root = os.path.join(self.tmp.name, at)
        for i, (rel, what) in enumerate(files.items()):
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if isinstance(what, tuple):
                png(path, *what)
            else:
                with open(path, "w", encoding="utf-8-sig") as f:
                    f.write(str(what))
            os.utime(path, (1800000000 + 60 * i,) * 2)
        return root

    def test_every_pack_in_what_he_drags(self):
        """他怎麼拖都要找得齊：一包一包拖、解開了排在一起、外面多包一層、補充包的表格散在外層。漏掉一包不會有錯誤訊息，只會默默少東西。"""
        ways = {
            "一包": ({"people.csv": "", "a-one/view-front.png": (9, 9), "聲音/F001.wav": ""}, ["."]),
            "外面包一層": ({"角色包/people.csv": "", "角色包/a-one/view-front.png": (9, 9)}, ["角色包"]),
            "解開了排在一起": ({"聲音小包/F001_甲.wav": "", "聲音小包/people_背景.csv": "", "補充/people_新.csv": "", "補充/d-four/view-front.png": (9, 9), "只有表格/people_改.csv": "", "角色包/people.csv": "", "空景/cams.json": "", "空景/A.front.png": (9, 9),
                         "只有照片/a-one/view-front.png": (9, 9), "別的/讀我.txt": "", "__MACOSX/補充/people_新.csv": ""}, ["角色包", "空景", "補充", "只有表格", "聲音小包", "只有照片"]),
            "每包外面再包一層": ({"x (1)/角色包/people.csv": "", "x (2)/聲音小包/F001.wav": "", "x (3)/people_新.csv": "", "x (3)/d-four/a.png": (9, 9)}, ["x (1)/角色包", "x (3)", "x (2)/聲音小包"]),
            "補充的表格散在外層": ({"角色包/people.csv": "", "people_新.csv": "", "d-four/view-front.png": (9, 9), "服裝庫/服裝_新.csv": "", "聲音小包/F001.wav": ""}, [".", "聲音小包"]),
            "同一包拆成兩個資料夾": ({"part-a/people.csv": "", "part-a/a-one/a.png": (9, 9), "part-b/people.csv": "", "part-b/b-two/a.png": (9, 9), "聲音小包/F001.wav": ""}, [".", "聲音小包"]),
            "好幾個場景": ({"教室/cams.json": "", "銀行/cams.json": "", "角色包/people.csv": ""}, ["教室", "銀行", "角色包"]),
            "只有 zip": ({"角色包.zip": "", "讀我.txt": ""}, []),
            "什麼都不是": ({"讀我.txt": ""}, ["."]),
            "只有照片": ({"a-one/view-front.png": (9, 9)}, ["."]),
        }
        for name, (files, want) in ways.items():
            root = self.lay(files, name)
            self.assertEqual([os.path.relpath(d, root).replace(os.sep, "/") for _, d in seeds.plan([root])], want, name)
        # 一個一個拖進來的也一樣排：第幾個拖的照原本的講；兩包都是整包角色，舊的先、新的後
        new, old = self.lay({"people.csv": "", "x": "", "y": ""}, "新的"), self.lay({"people.csv": ""}, "舊的")
        root = os.path.join(self.tmp.name, "解開了排在一起")
        self.assertEqual([i for i, _ in seeds.plan([os.path.join(root, "聲音小包"), new, os.path.join(root, "補充"), old])], [3, 1, 2, 0])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(seeds.main(["plan", os.path.join(root, "聲音小包"), new]), 0)
        self.assertEqual(out.getvalue().splitlines(), ["1|" + new, "0|" + os.path.join(root, "聲音小包")])

    def test_tables_beside_the_main_folder(self):
        """整包角色在裡面那層資料夾，補充包直接解開在外層：外層那幾張表、那位新來的，都要讀到。"""
        head = "編號,slug,名稱,性別,身高cm,年齡\n"
        root = self.lay({"角色包/people.csv": head + "ACT01,a-one,甲,女,160,30\n", "角色包/a-one/view-front.png": (600, 900), "people_新.csv": head + "ACT02,b-two,乙,男,180,30\n", "b-two/view-front.png": (600, 900),
                         "people_改.csv": "slug,腰\na-one,-1.5\n", "補充二/people_又一位.csv": head + "ACT03,c-three,丙,女,165,30\n", "補充二/c-three/view-front.png": (600, 900)})
        people, problems = seeds.scan(root)
        self.assertEqual([(p["id"], p["seed"], len(p["files"]), p["build"]["waist"]) for p in people], [("ACT01", "a-one", 1, -1.5), ("ACT02", "b-two", 1, 0), ("ACT03", "c-three", 1, 0)])
        self.assertFalse([t for _, t in problems if "對不到" in t], "裡面那層是角色包自己，不是哪一位的圖")

    def test_more_than_a_hundred_clothes(self):
        """超過 100 套：號碼接著 W99 往下排，不會撞號、不會排錯；再匯入時多的兩套排在最後面，前面的不動。"""
        self.pack("a-one,甲,女,160,30,第 101 套", head="slug,名稱,性別,身高cm,年齡,衣服")
        d = os.path.join(self.dir, "服裝庫")
        os.makedirs(d)
        s = Store(os.path.join(self.tmp.name, "data"))
        for many in (103, 105):
            for i in range(1, many + 1):
                png(os.path.join(d, "suit-%d.png" % i), 40, 80)
            with open(os.path.join(d, "服裝.csv"), "w", encoding="utf-8-sig") as f:
                f.write("圖檔,名稱,性別,說明\n" + "".join("suit-%d.png,第 %d 套,女,第 %d 套的樣子\n" % (i, i, i) for i in range(1, many + 1)))
            seeds.bring_in(s, seeds.scan(self.dir)[0], seeds.scan_clothes(self.dir)[0])
            lib = s.library()[1]
            self.assertEqual([(w["id"], w["name"]) for w in lib["wardrobe"]], [("W%02d" % i, "第 %d 套" % i) for i in range(1, many + 1)])
            self.assertEqual((lib["people"][0]["dress"], os.path.basename(s.media_path("W101_pic"))), ("W101", "W101_pic.png"))
        s.db.close()

    def test_import_again_keeps_what_you_did_on_the_page(self):
        """再匯入一次：你換過的圖、錄音的逐字稿都不能被種子庫洗掉，拿掉的人的號碼也不能發給別人。"""
        self.table("編號,名字,性別,年齡,身高\nACT01,小安,女,30,163\nACT02,阿明,男,34,185\n")
        for n, view in (("ACT01_小安", "臉錨點.png"), ("ACT01_小安", "全身正面.png"), ("ACT02_阿明", "臉錨點.png")):
            os.makedirs(os.path.join(self.dir, n), exist_ok=True)
            png(os.path.join(self.dir, n, view), 600, 800)
        s = Store(os.path.join(self.tmp.name, "data"))
        s.save_library({"v": 1, "people": [{"id": "ACT02", "name": "老王", "height": 170, "img": {}}], "places": [], "gone": ["ACT03"]}, 0)       # ACT03 是你在網頁上拿掉的
        self.assertEqual(seeds.bring_in(s, seeds.scan(self.dir)[0]), [("ACT02", "ACT04", "阿明")])
        rev, lib = s.library()
        a = next(p for p in lib["people"] if p["id"] == "ACT01")
        a["img"]["anchor_face"], a["said"], a["voice"] = "ACT01_U0abc", {"calm": "今天天氣不錯"}, {"calm": "ACT01_R0abc"}
        s.save_library(lib, rev)
        seq = s.get("seq")
        png(os.path.join(self.dir, "ACT01_小安", "全身正面.png"), 640, 800)       # 這張你重新出過
        seeds.bring_in(s, seeds.scan(self.dir)[0])
        p = {x["id"]: x for x in s.library()[1]["people"]}
        self.assertEqual({k: (v["name"], v.get("alias")) for k, v in p.items()}, {"ACT01": ("F001", "小安"), "ACT02": ("老王", None), "ACT04": ("M001", "阿明")})
        self.assertEqual((p["ACT01"]["img"]["anchor_face"], p["ACT01"]["said"], p["ACT01"]["voice"]), ("ACT01_U0abc", {"calm": "今天天氣不錯"}, {"calm": "ACT01_R0abc"}))
        self.assertEqual([m["id"] for m in s.changes("", seq)["media"]], ["ACT01_view_front"], "只有換過內容的那張要手機重拿")
        s.db.close()

    def test_numbers_for_names(self):
        """名字改流水號：照表的順序，男女分開；表上原本的名字變別名。拿掉過的號碼不給別人，你取過的名字不動，表上寫好號碼的照它。"""
        s = Store(os.path.join(self.tmp.name, "data"))

        def bring(*rows, head="slug,名稱,性別,身高cm,年齡,髮型,背景和個性"):
            self.pack(*rows, head=head)
            moved = seeds.bring_in(s, seeds.scan(self.dir)[0])
            rev, lib = s.library()
            return rev, lib, {p["id"]: (p["name"], p["alias"]) for p in lib["people"]}, moved
        rows = ["a-one,短髮妹,女,160,30,,家裡開水電行。嘴硬，心軟", "b-two,大叔,男,170,50,禿頭,", "c-three,長髮姐,女,165,41,,", "d-four,阿弟,男,175,22,,"]
        rev, lib, names, moved = bring(*rows)
        self.assertEqual((names, moved), ({"ACT01": ("F001", "短髮妹"), "ACT02": ("M001", "大叔"), "ACT03": ("F002", "長髮姐"), "ACT04": ("M002", "阿弟")}, []))
        a = lib["people"][0]
        self.assertEqual((a["story"], a["hair"]), ("家裡開水電行。嘴硬，心軟", "short"), "別名裡的「短髮」還是看得出髮型")
        # 你在網頁上：改了 ACT01 的背景、把 ACT03 改名叫小安、拿掉 ACT04，還加過一位 M003 又拿掉（號碼都記著）
        a["story"], lib["people"][2]["name"], lib["people"] = "改過的背景", "小安", lib["people"][:3]
        lib["gone"] = ["ACT04", "M002", "ACT09", "M003"]
        s.save_library(lib, rev)
        for _ in range(2):                           # 阿弟匯回來，號碼還是他的；新來的不能拿 M003
            rev, lib, names, _ = bring(*rows, "e-five,新來的,男,180,33,,", "f-six,新妹,女,158,24,,")
            self.assertEqual(names, {"ACT01": ("F001", "短髮妹"), "ACT02": ("M001", "大叔"), "ACT03": ("小安", "長髮姐"), "ACT04": ("M002", "阿弟"), "ACT05": ("M004", "新來的"), "ACT06": ("F003", "新妹")})
            self.assertEqual(lib["people"][0]["story"], "改過的背景")
        # 表上直接寫號碼的照它，跟別人撞到才往下排
        _, _, names, moved = bring("g-seven,F009,女,160,30,,,小七", "h-eight,F001,女,161,31,,,小八", "a-one,F001,女,160,30,,,", head="slug,名稱,性別,身高cm,年齡,髮型,背景和個性,別名")
        self.assertEqual(sorted(v for k, v in names.items() if k not in ("ACT01", "ACT02", "ACT03", "ACT04", "ACT05", "ACT06")), [("F009", "小七"), ("F010", "小八")])
        self.assertEqual((names["ACT01"], [m for m in moved if m[0] == "F001"]), (("F001", "短髮妹"), [("F001", "F010", "小八")]))
        s.db.close()


class RoomTest(unittest.TestCase):
    """整包空景：放對地方、缺哪張要講、你自己換過的不動。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "pack")
        os.makedirs(os.path.join(self.dir, "小張"))
        self.note(core.studio()["ver"])
        for k in seeds.plate_list():
            png(os.path.join(self.dir, k + ".960.png"), 54, 96)
        for n in ("A_L1.480.png", "A.front.960.png", "A_open.depth.960.png", os.path.join("小張", "B_L1.480.png")):
            png(os.path.join(self.dir, n), 27, 48)
        self.s = Store(os.path.join(self.tmp.name, "data"))

    def tearDown(self):
        self.s.db.close()
        self.tmp.cleanup()

    def note(self, ver):
        with open(os.path.join(self.dir, "cams.json"), "w", encoding="utf-8") as f:
            f.write('{"set": "SET01", "ver": %d}' % ver)

    def test_whole_set(self):
        plates, rest, problems = seeds.scan_set(self.dir)
        self.assertEqual((sorted(plates), problems), (sorted(seeds.plate_list()), []))
        self.assertEqual(len(plates), 29)
        self.assertEqual(sorted(os.path.basename(f) for f in rest), ["A.front.960.png", "A_L1.480.png", "A_open.depth.960.png", "B_L1.480.png", "cams.json"])
        for _ in range(2):
            self.assertEqual(seeds.bring_in_set(self.s, plates, rest), [])
        img = self.s.library()[1]["places"][0]["img"]
        self.assertEqual((len(img), img["F_L3_x"]), (29, "SET01_F_L3_x"))
        m = next(x for x in self.s.media("SET01_") if x["id"] == "SET01_A_L1")
        self.assertEqual((m["w"], m["view"], m["kind"]), (54, "A_L1", "still"))            # 大的那張
        self.assertTrue(os.path.isfile(os.path.join(self.s.path("library", "SET01"), "A.front.960.png")))

    def test_yours_stay(self):
        """你自己放過的那張不換；那張的檔案不見了才補上。"""
        mine = os.path.join(self.s.path("library"), "mine.png")
        png(mine, 54, 96)
        self.s.add_media("SET01_U1", "still", mine)
        self.s.save_library({"v": 1, "people": [], "places": [{"id": "SET01", "name": "棚", "img": {"A_L1": "SET01_U1", "A_L2": "SET01_U2"}}]}, 0)
        plates, rest, _ = seeds.scan_set(self.dir)
        self.assertEqual(seeds.bring_in_set(self.s, plates, rest), ["A_L1"])
        img = self.s.library()[1]["places"][0]["img"]
        self.assertEqual((img["A_L1"], img["A_L2"], len(img)), ("SET01_U1", "SET01_A_L2", 29))

    def test_other_places(self):
        """銀行那包放到銀行，不會混進攝影棚；好幾包放在同一個資料夾也可以；不認得的場景要擋。"""
        def pack(name, place, keys, head=""):
            d = os.path.join(self.tmp.name, "many", name)
            os.makedirs(d)
            with open(os.path.join(d, "cams.json"), "w", encoding="utf-8") as f:
                f.write('{"set": "%s", "ver": %d}' % (place, core.set_of(place)["ver"]))
            for k in keys:
                png(os.path.join(d, head + k + ".960.png"), 54, 96)
            return d
        bank, wrong = pack("bank", "SET21", seeds.plate_list("SET21"), "SET21_"), pack("odd", "SET99", ["A_L1"])
        plates, rest, problems = seeds.scan_set(bank)
        self.assertEqual((sorted(plates), problems), (sorted(seeds.plate_list("SET21")), []))
        self.assertEqual(seeds.bring_in_set(self.s, plates, rest, "SET21"), [])
        places = self.s.library()[1]["places"]
        one = next(p for p in places if p["id"] == "SET21")
        self.assertEqual([(p["id"], p["name"], len(p["img"])) for p in places], [(k, name, len(plates) if k == "SET21" else 0) for k, name in core.built()])      # 蓋好的場景本來就都在清單裡，只有這一個有圖
        self.assertEqual(one["img"]["B2_L3"], "SET21_B2_L3")
        self.assertTrue(self.s.media_path("SET21_B2_L3").endswith("SET21_B2_L3.png"))
        self.assertEqual([k for k, _ in seeds.scan_set(wrong)[2]], ["擋"])
        png(os.path.join(bank, "SET11_A_L1.2000.png"), 200, 96)                             # 別的場景的圖混進來：不能拿來用
        self.assertNotIn("SET11", seeds.scan_set(bank)[0]["A_L1"])
        code, text = self.run_main("check", os.path.join(self.tmp.name, "many"))
        self.assertEqual((code, "這包是小型銀行的空景" in text), (1, True))

    def run_main(self, do, d, *near):
        """跟他拖到圖示上一樣走一遍，資料放在測試自己的資料夾，不碰真的素材庫。"""
        out = io.StringIO()
        with mock.patch.object(seeds.config, "load", return_value=mock.Mock(path=lambda *a: os.path.join(self.tmp.name, "data"))), contextlib.redirect_stdout(out):
            return seeds.main([do, d, *near]), out.getvalue()

    def test_two_halves(self):
        """一個場景太大，拆成兩包給：放第一包要說缺哪幾張；放第二包的時候，第一包那幾張已經在了，不能再說缺。兩包一起拖，不管是兩個 zip 還是解開了放在同一個資料夾，都不能說缺。"""
        keys, said, both = seeds.plate_list("SET51"), [], os.path.join(self.tmp.name, "both")
        halves = [os.path.join(both, "half%d" % n) for n in (0, 1)]
        for d, some in zip(halves, (keys[:21], keys[21:])):
            os.makedirs(d)
            with open(os.path.join(d, "cams.json"), "w", encoding="utf-8") as f:
                f.write('{"set": "SET51", "ver": %d}' % core.set_of("SET51")["ver"])
            for k in some:
                png(os.path.join(d, "SET51_" + k + ".960.png"), 54, 96)
        code, text = self.run_main("check", both)
        self.assertEqual((code, text.count("這包是"), "還缺" in text), (0, 2, False), text)
        self.assertEqual([d for _, d in seeds.plan([both])], halves)
        for d, other in (halves, halves[::-1]):
            code, text = self.run_main("check", d, other, self.dir)                      # self.dir 是別的場景，拿來當「那一包有」就錯了
            self.assertEqual((code, text.count("這包是"), "還缺" in text), (0, 1, False), text)
        for d in halves:
            code, text = self.run_main("import", d)
            self.assertEqual(code, 0)
            said.append(text)
        self.assertIn("還缺 %s。" % "、".join(keys[21:]), said[0])
        self.assertNotIn("還缺", said[1])
        self.assertEqual(len(next(p for p in self.s.library()[1]["places"] if p["id"] == "SET51")["img"]), len(keys))

    def test_old_and_new_of_one_place(self):
        """他手上同一個場景有新舊兩包：檔案日期、資料夾名稱怎麼排都一樣，留下來的是照新尺寸表算的那包。"""
        now, both = core.set_of("SET01")["ver"], os.path.join(self.tmp.name, "mixed")
        old, new = os.path.join(both, "空景_整包"), os.path.join(both, "空景_攝影棚和更衣室")          # 「攝」排在「整」前面，照名字排的話舊的最後進來
        for d, ver, wide, when in ((old, now - 1, 54, 1800000000), (new, now, 60, 1700000000)):          # 新的那包檔案日期反而比較早
            os.makedirs(d)
            with open(os.path.join(d, "cams.json"), "w", encoding="utf-8") as f:
                f.write('{"set": "SET01", "ver": %d}' % ver)
            png(os.path.join(d, "A_L1.png"), wide, 96)
            for f in os.listdir(d):
                os.utime(os.path.join(d, f), (when, when))
        self.assertEqual([d for _, d in seeds.plan([old, new])], [old, new])
        self.assertEqual([d for _, d in seeds.plan([new, old])], [old, new])
        self.assertEqual([d for _, d in seeds.plan([both])], [old, new])
        self.assertEqual(self.run_main("import", both)[0], 0)
        self.assertEqual(seeds.picture_size(self.s.media_path("SET01_A_L1"))[0], 60)
        # 混著放：新的那包和別的場景解開了排在一起，舊的那包是另外從 zip 解開的。別的場景尺寸表改到第幾版，不能拿來比
        side = os.path.join(both, "空景_男廁")
        os.makedirs(side)
        with open(os.path.join(side, "cams.json"), "w", encoding="utf-8") as f:
            f.write('{"set": "SET12", "ver": 9}')
        away = os.path.join(self.tmp.name, "zip")
        shutil.move(old, away)
        self.assertEqual([d for _, d in seeds.plan([both, away])], [away, new, side])

    def test_older_pack(self):
        """新的已經放好了，過幾天又單獨拖到舊的那包：蓋掉不會有錯誤訊息，所以要叫他先不要匯入。同一版就比哪一天拍的；內容一樣的、他自己換過的不算。"""
        now, day = core.studio()["ver"], 1700000000

        def pack(name, ver, wide, *when, place='"set": "SET01", '):
            d = os.path.join(self.tmp.name, name)
            os.makedirs(d)
            with open(os.path.join(d, "cams.json"), "w", encoding="utf-8") as f:
                f.write('{%s"ver": %d}' % (place, ver))
            for f, at in zip(("A_L1.960.png", "A_L2.960.png", "B_L1.960.png", "cams.json"), when * 4 if len(when) == 1 else when + when[-1:]):
                if f[0] != "c":
                    png(os.path.join(d, f), wide, wide * 2)
                os.utime(os.path.join(d, f), (day + at * 86400,) * 2)
            return d
        told = lambda d, *near: "".join(x for x in self.run_main("check", d, *near)[1].splitlines() if "先不要匯入" in x)      # noqa: E731
        width = lambda k: seeds.picture_size(self.s.media_path("SET01_" + k))[0]                                              # noqa: E731
        new, last, early = pack("新的", now, 30, 0), pack("上一版", now - 1, 20, 1, place=""), pack("同一版早一天", now, 24, -1)       # 以前的攝影棚那包沒寫場景
        again, late, mixed = pack("一樣的圖早一天", now, 30, -1), pack("同一版晚一天", now, 36, 1), pack("只重拍一張", now, 40, -1, -1, 2)
        self.assertEqual((told(new), self.run_main("import", new)[0], width("A_L1")), ("", 0, 30))
        for said in ("有 3 張比選角板現在放的舊", "這包是第 %d 版，現在的是第 %d 版" % (now - 1, now)):                              # 檔案日期比較晚也一樣，先看版本
            self.assertIn(said, told(last))
        self.assertRegex(told(early), r"有 3 張.*這包是 \d\d/\d\d \d\d:\d\d 拍的，現在的是 \d\d/")
        self.assertEqual((told(new), told(again), told(late)), ("", "", ""))
        # 整批再拖一次，新的也在裡面：新的最後才放，不用問。旁邊那包也是舊的、或排在這包前面的，救不回來，要問
        self.assertEqual((told(last, early, new), told(early, last, new)), ("", ""))
        self.assertIn("有 3 張", told(last, early))
        self.assertEqual([d for _, d in seeds.plan([mixed, new])], [new, mixed])
        self.assertIn("有 2 張", told(mixed, new))
        self.assertEqual((self.run_main("import", late)[0], width("A_L1")), (0, 36))
        mine = os.path.join(self.s.path("library"), "mine.png")
        png(mine, 54, 96)
        self.s.add_media("SET01_U1", "still", mine)
        rev, lib = self.s.library()
        lib["places"][0]["img"]["A_L1"] = "SET01_U1"
        self.s.save_library(lib, rev)
        self.assertIn("有 2 張", told(new))
        self.assertEqual((self.run_main("import", new)[0], width("A_L2")), (0, 30))                                          # 他看過還是要放，就照他的
        for k, said in (("A_L2", "有 1 張"), ("B_L1", "")):                                                                    # 以前就匯入的沒記這兩樣：不知道新舊，不要報
            self.s.add_media("SET01_" + k, "still", self.s.media_path("SET01_" + k), w=30, h=60, view=k)
            self.assertEqual((said in told(last), bool(told(last))), (True, bool(said)))

    def test_missing_old_and_empty(self):
        os.remove(os.path.join(self.dir, "C_L2.960.png"))
        self.note(1)
        text = "\n".join(t for k, t in seeds.scan_set(self.dir)[2] if k == "提醒")
        self.assertIn("還缺 C_L2", text)
        self.assertIn("第 1 版", text)
        for f in os.listdir(self.dir):
            if f[0] in "ABCDEFG":
                os.remove(os.path.join(self.dir, f))
        os.remove(os.path.join(self.dir, "小張", "B_L1.480.png"))
        self.assertTrue(any(k == "擋" for k, _ in seeds.scan_set(self.dir)[2]))


if __name__ == "__main__":
    unittest.main()
