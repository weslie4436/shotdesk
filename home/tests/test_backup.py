# -*- coding: utf-8 -*-
"""備份真的救得回來才算數：做一份、把原本的弄壞、救回來，再看東西對不對。"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backup  # noqa: E402
import config  # noqa: E402
from store import Store  # noqa: E402


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.tmp.name, "E"))
        self.cfg = config.load("沒有這個檔")
        self.cfg.update(base=os.path.join(self.tmp.name, "F", "shotdesk-home"), backup=os.path.join(self.tmp.name, "E", "shotdesk-backup"))
        self.s = Store(self.cfg.path("data"))
        self.s.save_film({"id": "F001", "title": "第一支", "scenes": []}, 0)
        self.file("films/F001/SC01/stills/F001_SC01_C010_U0abc.png", b"picture")
        self.s.add_media("F001_SC01_C010_U0abc", "still", self.s.path("films", "F001", "SC01", "stills", "F001_SC01_C010_U0abc.png"))
        self.s.judge(self.s.new_take("F001", "SC01", "C010", state="done")["id"], "pass")
        self.room = mock.patch.object(backup, "ROOM", 0)
        self.room.start()

    def tearDown(self):
        self.room.stop()
        self.s.db.close()
        self.tmp.cleanup()

    def file(self, rel, body):
        p = self.s.path(*rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(body)

    def test_there_and_back(self):
        self.assertEqual(backup.run(self.cfg, self.s), (True, "備份好了，新的 1 個檔"))
        self.assertEqual(backup.run(self.cfg, self.s), (True, "備份好了，沒有新的檔"))
        # 備份完又做了別的事，然後硬碟壞了
        era = self.s.get("era")
        self.s.save_film({"id": "F002", "title": "來不及備份的"}, 0)
        self.s.db.close()
        for f in os.listdir(self.s.root):
            if f.startswith("studio.db"):
                with open(self.s.path(f), "wb") as x:
                    x.write(b"broken")
        ok, say = backup.back(self.cfg)
        self.assertTrue(ok, say)
        self.assertIn("1 支片、1 支 take", say)
        self.s = Store(self.cfg.path("data"))
        self.assertNotEqual(self.s.get("era"), era, "手機要靠這個知道家裡換過一份")
        self.assertEqual(([f["title"] for f in self.s.films()], self.s.takes()[0]["verdict"]), (["第一支"], "pass"))
        with open(self.s.media_path("F001_SC01_C010_U0abc"), "rb") as f:
            self.assertEqual(f.read(), b"picture")
        near = os.path.dirname(self.cfg.path("data"))
        aside = [d for d in os.listdir(near) if d.startswith("data-")]
        self.assertEqual(len(aside), 1)                                        # 壞掉的那份改名留著，不刪
        with open(os.path.join(near, aside[0], "studio.db"), "rb") as f:
            self.assertEqual(f.read(), b"broken")

    def test_database_goes_first(self):
        """圖和影片抄到一半就停了，劇本和判定還是有備份。"""
        for k in range(5):
            self.file("films/F001/SC01/takes/F001_SC01_C010_T%02d.mp4" % (k + 1), b"video")
        ok, say = backup.run(self.cfg, self.s, stop=lambda: True)
        self.assertEqual((ok, "先停" in say, len(backup.days(self.cfg.path("backup")))), (False, True, 1))
        self.s.db.close()
        shutil.rmtree(self.cfg.path("data"))
        ok, say = backup.back(self.cfg)
        self.assertEqual((ok, "1 支片" in say), (True, True), say)
        self.s = Store(self.cfg.path("data"))

    def test_keeps_two_weeks_and_any_day_can_come_back(self):
        for k in range(1, 18):
            self.s.save_film({"id": "F001", "title": "第 %d 天" % k}, k)
            with self.at("202612%02d-030000" % k):
                self.assertTrue(backup.run(self.cfg, self.s)[0])
        have = backup.days(self.cfg.path("backup"))
        self.assertEqual((len(have), have[0], have[-1]), (14, "studio-20261204.db", "studio-20261217.db"))
        t = backup.tell(self.cfg)
        self.assertEqual((len(t["days"]), {k: t["days"][0][k] for k in ("day", "made", "films", "takes", "last")}), (14, {"day": "20261217", "made": "20261217-030000", "films": 1, "takes": 1, "last": False}))
        ok, say = backup.back(self.cfg, "20261201")
        self.assertEqual((ok, "20261204、" in say), (False, True), say)
        self.s.db.close()
        self.assertEqual(backup.back(self.cfg, "20261210")[0], True)
        self.s = Store(self.cfg.path("data"))
        self.assertEqual(self.s.film("F001")[1]["title"], "第 10 天")

    def at(self, stamp):
        """假裝現在是這個時間，例如 20261229-140500。"""
        real = backup.time.strftime
        return mock.patch.object(backup.time, "strftime", lambda f, *k: stamp if f == "%Y%m%d-%H%M%S" else real(f, *k))

    def again(self):
        self.s.db.close()
        self.s = Store(self.cfg.path("data"))

    def picture(self):
        with open(self.s.media_path("F001_SC01_C010_U0abc"), "rb") as f:
            return f.read()

    def test_same_day_after_a_restore(self):
        """早上備份過，下午救回昨天的又繼續做，晚上再備份：早上那份不能被蓋掉，圖也要是早上那張。"""
        with self.at("20261228-030000"):
            backup.run(self.cfg, self.s)
        self.s.save_film({"id": "F001", "title": "早上的"}, 1)
        with self.at("20261229-100500"):
            backup.run(self.cfg, self.s)
        self.s.db.close()
        self.assertTrue(backup.back(self.cfg, "20261228")[0])
        self.s = Store(self.cfg.path("data"))
        self.file("films/F001/SC01/stills/F001_SC01_C010_U0abc.png", b"another picture")
        self.s.save_film({"id": "F001", "title": "晚上的"}, 1)
        with self.at("20261229-233000"):
            backup.run(self.cfg, self.s)
        got = [(d["day"], d["made"], d["last"]) for d in backup.tell(self.cfg)["days"]]
        self.assertEqual(got, [("20261229", "20261229-233000", False), ("20261229-100500", "20261229-100500", True), ("20261228", "20261228-030000", False)])
        for day, title, pic in (("20261229-100500", "早上的", b"picture"), ("20261229", "晚上的", b"another picture"), ("20261228", "第一支", b"picture")):
            self.s.db.close()
            ok, say = backup.back(self.cfg, day)
            self.assertTrue(ok, say)
            self.s = Store(self.cfg.path("data"))
            self.assertEqual((self.s.film("F001")[1]["title"], self.picture()), (title, pic), day)

    def test_new_disk(self):
        """硬碟壞了換一顆，忘了先救就開始用：以前的最後一份一直留著，過了 14 天也不會被清掉，而且會提醒你。"""
        with self.at("20261201-030000"):
            backup.run(self.cfg, self.s)
        self.assertEqual(backup.hint(self.cfg, self.s), "")
        self.s.db.close()
        shutil.rmtree(self.cfg.path("data"))
        self.s = Store(self.cfg.path("data"))
        self.assertIn("12/1 的備份：1 支片、1 支 take", backup.hint(self.cfg, self.s))
        for k in range(1, 21):
            self.s.save_film({"id": "F001", "title": "新的 %d" % k}, k - 1)
            with self.at("202612%02d-233000" % k):
                self.assertTrue(backup.run(self.cfg, self.s)[0])
        have = backup.tell(self.cfg)["days"]
        self.assertEqual((len(have), have[-1]["day"], have[-1]["last"], have[-2]["day"]), (15, "20261201-030000", True, "20261207"))
        self.s.db.close()
        self.assertTrue(backup.back(self.cfg, "20261201-030000")[0])
        self.s = Store(self.cfg.path("data"))
        self.assertEqual((self.s.film("F001")[1]["title"], self.s.takes()[0]["verdict"], self.picture()), ("第一支", "pass", b"picture"))

    def test_same_picture_sent_again_is_not_a_new_one(self):
        """手機重送同一張圖，只有時間變了：不用再抄，也不用多留一份。"""
        backup.run(self.cfg, self.s)
        os.utime(self.s.media_path("F001_SC01_C010_U0abc"), (1, 1))
        self.assertEqual(backup.run(self.cfg, self.s), (True, "備份好了，沒有新的檔"))
        self.assertFalse(os.path.exists(os.path.join(self.cfg.path("backup"), "old")))

    def copy(self, bad, e):
        """抄到名字裡有 bad 的那個檔就出錯。"""
        real = shutil.copy2

        def copy2(a, b, **k):
            if bad in a:
                raise e
            return real(a, b, **k)
        return mock.patch.object(backup.shutil, "copy2", copy2)

    def test_one_bad_file(self):
        """一個檔讀不出來：備份的時候照抄其他的；救的時候跳過它，其他的照救，不會變成空的。"""
        for k in range(3):
            self.file("films/F001/SC01/takes/F001_SC01_C010_T0%d.mp4" % k, b"video")
        with self.copy("_T01", OSError(5, "I/O error")):
            self.assertEqual(backup.run(self.cfg, self.s), (False, "劇本和判定備份好了，圖和影片有 1 個抄不過去，下次會再試"))
        self.assertEqual(backup.run(self.cfg, self.s), (True, "備份好了，新的 1 個檔"))
        self.s.db.close()
        with self.copy("_U0abc", OSError(5, "I/O error")):
            ok, say = backup.back(self.cfg)
        self.assertEqual((ok, "有 1 個檔備份裡沒有，或是壞了" in say), (True, True), say)
        self.s = Store(self.cfg.path("data"))
        self.assertEqual((self.s.film("F001")[1]["title"], self.s.media_path("F001_SC01_C010_U0abc"), len(os.listdir(self.s.path("films", "F001", "SC01", "takes")))), ("第一支", None, 3))

    def beside(self):
        return sorted(d for d in os.listdir(os.path.dirname(self.cfg.path("data"))) if d.startswith("data"))

    def test_stops_halfway(self):
        """救到一半空間滿了、視窗被關掉、停電：原本那份都還在，再救一次就好。"""
        backup.run(self.cfg, self.s)
        self.s.save_film({"id": "F001", "title": "現在的"}, 1)
        with self.copy("_U0abc", OSError(28, "No space left")):
            ok, say = backup.back(self.cfg)
        self.assertEqual((ok, "現在的東西都沒動" in say, self.beside()), (False, True, ["data"]), say)
        with self.copy("_U0abc", KeyboardInterrupt()), self.assertRaises(KeyboardInterrupt):
            backup.back(self.cfg)
        self.assertEqual(self.beside(), ["data", "data.part"])
        self.again()
        self.assertEqual(self.s.film("F001")[1]["title"], "現在的")
        self.s.db.close()
        real = backup.proc.swap

        def cut(a, b, *k):                            # 舊的剛改完名字、新的還沒換上去
            if a.endswith(".new"):
                raise KeyboardInterrupt
            return real(a, b, *k)
        with mock.patch.object(backup.proc, "swap", cut), self.assertRaises(KeyboardInterrupt):
            backup.back(self.cfg)
        self.assertNotIn("data", self.beside())
        self.s = Store(self.cfg.path("data"))         # 主機開起來會接著換完，不會從空的開始
        self.assertEqual((self.s.film("F001")[1]["title"], self.picture(), len(self.beside())), ("第一支", b"picture", 2))

    def test_broken_copy_is_not_used(self):
        """最近的那份資料庫壞了：不拿出來選，沒指定哪天就用上一份；指定要那份就講清楚，什麼都不動。"""
        for k in ("20261227", "20261228"):
            with self.at(k + "-030000"):
                backup.run(self.cfg, self.s)
        with open(os.path.join(self.cfg.path("backup"), "db", "studio-20261228.db"), "wb") as f:
            f.write(b"broken" * 1000)
        self.assertEqual([d["day"] for d in backup.tell(self.cfg)["days"]], ["20261227"])
        ok, say = backup.back(self.cfg, "20261228")
        self.assertEqual((ok, "換一天試試" in say, self.beside()), (False, True, ["data"]), say)
        self.s.db.close()
        ok, say = backup.back(self.cfg)
        self.assertEqual((ok, "救回 20261227" in say), (True, True), say)
        self.s = Store(self.cfg.path("data"))

    def test_no_second_disk(self):
        """備份的硬碟沒插：老實說，不要在別的地方亂建資料夾。"""
        os.rmdir(os.path.join(self.tmp.name, "E"))
        self.assertEqual((backup.run(self.cfg, self.s)[0], backup.back(self.cfg)[0], backup.tell(self.cfg)["days"]), (False, False, []))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "E")))

    def test_restore_while_it_is_running(self):
        """主機還開著就要救：擋下來，兩邊都不能動到。"""
        backup.run(self.cfg, self.s)
        real = backup.proc.swap

        def used(a, b, *k):
            if a == self.cfg.path("data"):
                raise PermissionError(13, "used by another process")
            return real(a, b, *k)
        with mock.patch.object(backup.proc, "swap", used):
            ok, say = backup.back(self.cfg)
        self.assertEqual((ok, "先點「停止」" in say, self.s.film("F001")[1]["title"], self.beside()), (False, True, "第一支", ["data"]))


if __name__ == "__main__":
    unittest.main()
