# -*- coding: utf-8 -*-
import itertools
import os
import struct
import sys
import tempfile
import unittest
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
        for _ in range(core.L["max_tries"]):
            self.assertGreater(core.tries_left(self.s.takes(), {"id": "SC01"}, {"id": "C010"}, "abc"), 0)
            t = self.s.new_take("F001", "SC01", "C010", fp="abc")
            self.s.patch_take(t["id"], state="done")
        self.assertEqual(core.tries_left(self.s.takes(), {"id": "SC01"}, {"id": "C010"}, "abc"), 0)
        self.assertGreater(core.tries_left(self.s.takes(), {"id": "SC01"}, {"id": "C010"}, "changed"), 0)

    def test_media_cannot_escape_the_folder(self):
        with self.assertRaises(ValueError):
            self.s.add_media("F001_x", "still", "/etc/passwd")
        self.assertIsNone(self.s.media_path("../../etc/passwd"))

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
        self.table("編號,名字,性別,年齡,身高,肩寬\r\nACT01,小安,女,30,163,1\r\n", "cp950")
        for n in ("臉錨點", "頭部錨點", "全身正面", "全身側面", "全身背面", "臉正面", "臉斜側", "臉側面", "表情1", "表情2", "表情3", "表情4"):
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
        self.assertEqual({k: v["name"] for k, v in p.items()}, {"ACT01": "老王", "ACT02": "阿明", "ACT03": "小安", "ACT99": "頂替高個子"})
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
        self.assertEqual({k: v["name"] for k, v in p.items()}, {"ACT01": "小安", "ACT02": "老王", "ACT04": "阿明"})
        self.assertEqual((p["ACT01"]["img"]["anchor_face"], p["ACT01"]["said"], p["ACT01"]["voice"]), ("ACT01_U0abc", {"calm": "今天天氣不錯"}, {"calm": "ACT01_R0abc"}))
        self.assertEqual([m["id"] for m in s.changes("", seq)["media"]], ["ACT01_view_front"], "只有換過內容的那張要手機重拿")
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
