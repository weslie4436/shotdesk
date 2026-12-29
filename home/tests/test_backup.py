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
            with mock.patch.object(backup.time, "strftime", lambda f, k=k: "202612%02d" % k):
                self.assertTrue(backup.run(self.cfg, self.s)[0])
        have = backup.days(self.cfg.path("backup"))
        self.assertEqual((len(have), have[0], have[-1]), (14, "studio-20261204.db", "studio-20261217.db"))
        t = backup.tell(self.cfg)
        self.assertEqual((len(t["days"]), t["days"][0]), (14, {"day": "20261217", "films": 1, "takes": 1}))
        ok, say = backup.back(self.cfg, "20261201")
        self.assertEqual((ok, "20261204、" in say), (False, True), say)
        self.s.db.close()
        self.assertEqual(backup.back(self.cfg, "20261210")[0], True)
        self.s = Store(self.cfg.path("data"))
        self.assertEqual(self.s.film("F001")[1]["title"], "第 10 天")

    def test_no_second_disk(self):
        """備份的硬碟沒插：老實說，不要在別的地方亂建資料夾。"""
        os.rmdir(os.path.join(self.tmp.name, "E"))
        self.assertEqual((backup.run(self.cfg, self.s)[0], backup.back(self.cfg)[0], backup.tell(self.cfg)["days"]), (False, False, []))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "E")))

    def test_restore_while_it_is_running(self):
        """主機還開著就要救：擋下來，兩邊都不能動到。"""
        backup.run(self.cfg, self.s)
        with mock.patch.object(backup.proc, "swap", side_effect=PermissionError(13, "used by another process")):
            ok, say = backup.back(self.cfg)
        self.assertEqual((ok, "先點「停止」" in say, self.s.film("F001")[1]["title"]), (False, True, "第一支"))


if __name__ == "__main__":
    unittest.main()
