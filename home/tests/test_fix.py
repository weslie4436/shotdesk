# -*- coding: utf-8 -*-
"""修補。分三層，前一層不用後一層要的東西：
  Flow   順序對不對：檢查 → 修 → 再檢查 → 還壞才重拍；換字只換字；缺模型講出來。修片程式是假的，哪台都能跑
  Paint  修得準不準：自己畫的假片，人在哪裡是知道的，所以不用去背的小模型。要 cv2
  Real   從頭到尾真的跑一支：拿示範片段（灰人偶）故意弄壞。要檢查用的小模型
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import config  # noqa: E402
import core  # noqa: E402
import fix  # noqa: E402
import media  # noqa: E402
import signs  # noqa: E402
from check import Checker  # noqa: E402
from store import Store  # noqa: E402

try:
    import cv2
except ImportError:
    cv2 = None
MODELS = config.load().path("models", "check")
NEED = (fix.CUTOUT, "human_segmentation_pphumanseg_2023mar.onnx", "text_detection_cn_ppocrv3_2023may.onnx")
TID = "F001_SC01_C010_T01"


def board(cam="B", ratio="9:16"):
    return next(b for b in signs.seen(core.set_of("SET01"), cam, ratio) if b["key"] == "背景螢幕")


def write(path, data=b""):
    with open(path, "wb") as f:
        f.write(data)


class Desk(unittest.TestCase):
    """一支片、一場、兩個 cut，第二個接第一個的尾幀。"""

    def desk(self, n=73):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.cfg = config.load("沒有這個檔")
        self.cfg["base"] = self.dir
        self.s = Store(self.cfg.path("data"))
        self.addCleanup(self.s.db.close)
        self.c = Checker(self.cfg, self.s)
        cut = lambda k, **more: {"id": "C0%d0" % k, "in": 5.0 * (k - 1), "out": 5.0 * (k - 1) + n / 24, "act": "唸稿", "cam": "B", "move": "hand", "who": ["ACT01"], "link": "none", "first": "F001_SC01_C010_S01", "last": None, "refs": {}, "block": {}, **more}
        self.s.save_library({"people": [], "places": [{"id": "SET01", "name": "小新聞棚", "studio": "SET01", "img": {"B_L1": "SET01_B_L1"}}]}, 0)
        self.s.save_film({"id": "F001", "title": "", "ratio": "9:16", "look": {}, "scenes": [{"id": "SC01", "place": "SET01", "light": "L1", "lines": [], "signs": {"背景螢幕": {"pic": "F001_SC01_U0001"}}, "cuts": [cut(1), cut(2, link="motion", auto=True, first=None)]}]}, 0)
        self.takes = self.s.scene_dir("F001", "SC01", "takes")
        self.s.put_take({"id": TID, "film": "F001", "scene": "SC01", "cut": "C010", "n": 1, "frames": n, "state": "done", "first": "F001_SC01_C010_S01", "src": "", "tail": TID + "_tail", "made": 2000})

    def put(self, mid, kind, folder, ext, data=b"x", made=1000):
        os.makedirs(folder, exist_ok=True)
        p = os.path.join(folder, mid + ext)
        write(p, data) if isinstance(data, bytes) else cv2.imwrite(p, data)
        self.s.add_media(mid, kind, p, made=made)
        return p

    def edit(self, f):
        rev, film = self.s.film("F001")
        f(film["scenes"][0])
        self.s.save_film(film, rev)

    @property
    def take(self):
        return self.s.take(TID)

    @property
    def cut(self):
        return self.s.film("F001")[1]["scenes"][0]["cuts"][0]


class Flow(Desk):
    def setUp(self):
        self.desk()
        self.put(TID, "video", self.takes, ".mp4")
        self.put(TID + "_tail", "tail", self.takes, ".png")
        self.put("SET01_B_L1", "still", self.s.path("library", "SET01"), ".png")
        for k in (1, 2):
            self.put("F001_SC01_U000%d" % k, "sign", self.s.scene_dir("F001", "SC01", "signs"), ".png")
        self.model = os.path.join(self.c.small(), fix.CUTOUT)
        os.makedirs(self.c.small())
        write(self.model)
        self.asked, self.again, self.c.ask = [], [], self.ask
        self.raw, self.after, self.moved, self.boom = [{"key": "scene", "level": "ok", "text": "好"}, {"key": "face", "level": "warn", "text": "臉"}], [{"key": "scene", "level": "ok", "text": "修好了"}], True, None

    def ask(self, name, job, wait):
        self.asked.append((name, job))
        if name == "qa.py":
            return [dict(r) for r in (self.after if job.get("only") else self.raw)]
        if self.boom:
            raise RuntimeError(self.boom)
        words = [b for b in job["signs"] if b["pic"]]
        own = self.moved and job["only"] == "all"
        did = [{"key": "color", "text": "顏色拉回來"}] * own + [{"key": "text", "text": "貼了"} for _ in words]
        for k in ["out"] * bool(did) + ["tail", "move_to"] * own + ["bare"] * bool(own and words):
            if job.get(k):
                write(job[k], k.encode())
        return {"did": did, "not": [], "own": own}

    def go(self, x=None):
        """跑一支。沒指定就是剛拍好的那支"""
        self.asked.clear()
        if not x:
            self.c.add(TID, self.again.append)
            x = self.c.q.get()
        self.c.look(*x)
        self.c.wait.clear()
        return [n for n, _ in self.asked]

    def files(self):
        return sorted(f for f in os.listdir(self.takes) if "_fix" in f)

    def test_order(self):
        """檢查 → 修 → 動過背景的再檢查一次，而且看的是還沒貼字的那份。"""
        self.assertEqual(self.go(), ["qa.py", "fix.py", "qa.py"])
        f = self.take["fix"]
        self.assertEqual((f["id"], f["own"], f["not"]), (TID + "_fix01", TID + "_fix01", []))
        self.assertTrue(self.asked[2][1]["video"].endswith("_fix01.bare.mp4"))
        self.assertEqual(self.asked[2][1]["only"], ("motion", "scene", "text"))
        self.assertEqual([r["text"] for r in f["qa"]], ["臉", "修好了"], "臉沒有動到，用原來那支的結果")
        self.assertEqual([r["text"] for r in self.take["qa"]], ["好", "臉"], "原來那支的結果留著")
        self.assertEqual(self.files(), [TID + "_fix01" + x for x in (".bare.mp4", ".move.mp4", ".mp4", "_tail.png")])
        self.assertTrue(self.s.media_path(TID), "原來那支要留著")
        # 片子裡用修好的；下一個 cut 接還沒貼字的。你說用原本的，就全部回到原本的
        self.assertEqual((core.clip_id(self.take, self.cut), core.tail_id(self.take, self.cut)), (TID + "_fix01", TID + "_fix01_tail"))
        self.edit(lambda sc: sc["cuts"][0].update(raw=[TID]))
        self.assertEqual((core.clip_id(self.take, self.cut), core.tail_id(self.take, self.cut), core.qa_of(self.take, self.cut)), (TID, TID + "_tail", self.take["qa"]))

    def test_again(self):
        """修得好就不重拍，修完還是壞的才重拍。"""
        self.raw = [{"key": "scene", "level": "bad", "text": "背景大半不一樣"}]
        self.go()
        self.assertEqual(self.again, [])
        self.s.patch_take(TID, fix=None)
        self.after = [{"key": "scene", "level": "bad", "text": "還是壞的"}]
        self.go()
        self.assertEqual(self.again, [TID])

    def test_words(self):
        """只換字：下一個 cut 已經接的那一格不能變，也不用再檢查一次。舊的那支收掉，還沒貼字的那份留著。"""
        self.go()
        self.assertIsNone(self.c.stale())
        self.edit(lambda sc: sc["signs"]["背景螢幕"].update(pic="F001_SC01_U0002"))
        x = self.c.stale()
        self.assertEqual(x, (TID, None))
        self.assertFalse(self.c.busy(), "背景重修舊片，夜班不用等")
        self.assertEqual(self.go(x), ["fix.py"])
        job, f = self.asked[0][1], self.take["fix"]
        self.assertFalse({"bare", "tail", "move_to"} & set(job))
        self.assertEqual((f["id"], f["own"], f["qa"][1]["text"]), (TID + "_fix02", TID + "_fix01", "修好了"))
        self.assertEqual(self.files(), [TID + "_fix01.bare.mp4", TID + "_fix01.move.mp4", TID + "_fix01_tail.png", TID + "_fix02.mp4"])
        self.assertIsNone(self.s.media_path(TID + "_fix01"))
        self.assertTrue(self.s.media_path(TID + "_fix01_tail"))
        self.assertIsNone(self.c.stale())
        # 字拿掉：背景還是修過的
        self.edit(lambda sc: sc.pop("signs"))
        self.go(self.c.stale())
        self.assertEqual((self.take["fix"]["id"], self.take["fix"]["own"]), (TID + "_fix03", TID + "_fix01"))

    def test_later_words(self):
        """先修了背景、後來才打字：原本那支修好的換個名字留著，下一個 cut 還接得到。"""
        self.edit(lambda sc: sc.pop("signs"))
        self.go()
        self.assertEqual(self.files(), [TID + "_fix01" + x for x in (".move.mp4", ".mp4", "_tail.png")])
        self.edit(lambda sc: sc.update(signs={"背景螢幕": {"pic": "F001_SC01_U0001"}}))
        self.go(self.c.stale())
        self.assertEqual(self.files(), [TID + "_fix01.bare.mp4", TID + "_fix01.move.mp4", TID + "_fix01_tail.png", TID + "_fix02.mp4"])
        self.assertEqual(self.take["fix"]["own"], TID + "_fix01")

    def test_only_words(self):
        """背景本來就好、只貼了字：下一個 cut 接原來那支的最後一格，不然模型會看到字、自己亂改。"""
        self.moved = False
        self.assertEqual(self.go(), ["qa.py", "fix.py"])
        self.assertEqual((core.clip_id(self.take, self.cut), core.tail_id(self.take, self.cut)), (TID + "_fix01", TID + "_tail"))

    def test_nothing_wrong(self):
        self.moved = False
        self.edit(lambda sc: sc.pop("signs"))
        self.go()
        self.assertEqual((self.take["fix"]["id"], self.files()), ("", []))
        self.assertEqual((core.clip_id(self.take, self.cut), core.tail_id(self.take, self.cut)), (TID, TID + "_tail"))
        self.assertIsNone(self.c.stale(), "看過了、沒有要修的，不要一直重看")

    def test_picture_on_its_way(self):
        """字的圖還沒從手機傳回來：先不貼，傳到了自己補。"""
        self.edit(lambda sc: sc["signs"]["背景螢幕"].update(pic="F001_SC01_U0003"))
        self.go()
        self.assertEqual([r["key"] for r in self.take["fix"]["did"]], ["color"])
        self.assertIsNone(self.c.stale())
        self.put("F001_SC01_U0003", "sign", self.s.scene_dir("F001", "SC01", "signs"), ".png")
        self.go(self.c.stale())
        self.assertEqual([r["key"] for r in self.take["fix"]["did"]], ["color", "text"])

    def test_no_model(self):
        """修補的小模型沒裝：講出來，片子照用原本的。裝好了自己補修。"""
        os.remove(self.model)
        self.assertEqual(self.go(), ["qa.py"])
        self.assertIn("還沒裝", self.take["fix"]["not"][0]["text"])
        self.assertEqual(core.clip_id(self.take, self.cut), TID)
        self.assertIsNone(self.c.stale())
        write(self.model)
        self.assertEqual(self.c.stale(), (TID, None))

    def test_mode(self):
        """進階設定：只貼字、不修。改了設定，還用得到的片照新的重修。"""
        self.s.set("night", {"mend": "off"})
        self.assertEqual(self.go(), ["qa.py"])
        self.assertNotIn("fix", self.take)
        self.assertIsNone(self.c.stale())
        self.s.set("night", {"mend": "text"})
        self.assertEqual(self.go(self.c.stale()), ["fix.py"])
        self.assertEqual((self.asked[0][1]["only"], self.take["fix"]["own"]), ("text", ""))
        self.s.set("night", {"mend": "all"})
        self.go(self.c.stale())
        self.assertEqual(self.take["fix"]["own"], TID + "_fix02")

    def test_crash(self):
        """修片程式當掉：講出來，同樣的不要一直重試，已經修好的那支還能用。"""
        self.go()
        self.boom = "記憶體不夠"
        self.edit(lambda sc: sc["signs"]["背景螢幕"].update(pic="F001_SC01_U0002"))
        with open(os.devnull, "w") as no:
            sys.stderr, was = no, sys.stderr
            self.go(self.c.stale())
            sys.stderr = was
        self.assertIn("記憶體不夠", self.take["fix"]["not"][0]["text"])
        self.assertEqual(core.clip_id(self.take, self.cut), TID + "_fix01")
        self.assertIsNone(self.c.stale())

    def test_cut_short(self):
        """修到一半關機或按了停止：號碼不回收，半成品會一直留在硬碟上。下次修同一支的時候收掉，別支的不要動到。"""
        self.put(TID + "_fix07", "video", self.takes, ".mp4")
        for f in (TID + "_fix07.bare.mp4", TID + "_fix08.mp4.part.mp4", TID + "0_fix01.mp4"):
            write(os.path.join(self.takes, f))
        good = [TID + "_fix01" + x for x in (".bare.mp4", ".move.mp4", ".mp4", "_tail.png")]
        self.go()
        self.assertEqual(self.files(), sorted(good + [TID + "0_fix01.mp4"]))
        self.assertIsNone(self.s.media_path(TID + "_fix07"))
        # 修片程式自己當掉的也一樣，已經修好的那支留著
        self.boom = "記憶體不夠"
        write(os.path.join(self.takes, TID + "_fix02.mp4.part.mp4"))
        self.edit(lambda sc: sc["signs"]["背景螢幕"].update(pic="F001_SC01_U0002"))
        with open(os.devnull, "w") as no:
            sys.stderr, was = no, sys.stderr
            self.go(self.c.stale())
            sys.stderr = was
        self.assertEqual(self.files(), sorted(good + [TID + "0_fix01.mp4"]))
        self.assertTrue(self.s.media_path(TID + "_fix01"))

    def test_where_it_was_filmed(self):
        """拍的時候在哪裡，記在那支上。之後這場換地方、空景重拍，都不能拿新的去蓋舊片。"""
        t = self.take
        job = lambda: fix.job(self.s, self.s.film("F001")[1], self.s.film("F001")[1]["scenes"][0], 0, self.s.library()[1], self.take, self.c.small())
        self.assertTrue(job()["plate"])
        self.s.patch_take(TID, where=fix.spot_of(self.s.film("F001")[1]["scenes"][0], self.cut, self.s.library()[1]))
        self.edit(lambda sc: sc.update(place="SET31") or sc["cuts"][0].update(cam="A", act="開門"))
        j = job()
        self.assertEqual((j["act"], [b["name"] for b in j["signs"]], [b["pic"] for b in j["signs"]]), ("唸稿", ["背景螢幕"], [None]))
        self.edit(lambda sc: sc.update(place="SET01"))
        self.assertTrue(job()["signs"][0]["pic"])
        self.put("SET01_B_L1", "still", self.s.path("library", "SET01"), ".png", made=t["made"] + 1)
        self.assertIsNone(job()["plate"])

    def test_plate_taken_again(self):
        """空景整包重算、重新匯入，檔名一樣、圖不一樣。拍過的片照它拍的時候那張修：不用重修，字不會不見，之後要換字也還換得了。新拍的才用新的。"""
        lib, sc = self.s.library()[1], self.s.film("F001")[1]["scenes"][0]
        lib["places"][0]["img"]["B_L3"] = "SET01_B_L3"
        self.put("SET01_B_L3", "still", self.s.path("library", "SET01"), ".png", b"dark")
        at = fix.hold(self.s, lib, fix.spot_of(sc, self.cut, lib))
        self.assertEqual(sorted(at["kept"]), ["L3", "plate"])
        self.s.patch_take(TID, where=at)
        self.go()
        was = self.take["fix"]
        self.put("SET01_B_L1", "still", self.s.path("library", "SET01"), ".png", b"new", made=self.take["made"] + 1)
        self.assertIsNone(self.c.stale())
        self.edit(lambda sc: sc["signs"]["背景螢幕"].update(pic="F001_SC01_U0002"))
        self.assertEqual(self.go(self.c.stale()), ["fix.py"])
        with open(self.asked[0][1]["plate"], "rb") as f:
            self.assertEqual(f.read(), b"x")
        self.assertEqual((self.take["fix"]["own"], [r["key"] for r in self.take["fix"]["did"]]), (was["own"], ["color", "text"]))
        new = fix.hold(self.s, lib, fix.spot_of(sc, self.cut, lib))
        self.assertNotEqual(new["kept"]["plate"], at["kept"]["plate"])
        self.assertEqual(new["kept"]["L3"], at["kept"]["L3"], "一樣的只留一份")
        self.assertEqual(len(os.listdir(self.s.path("library", "kept"))), 3)
        self.assertIsNone(self.s.kept("../SET01/SET01_B_L1.png"))

    def test_dark_screen_brings_the_lit_shot(self):
        """收工的那幾場電視是關的，修片單多帶一張同一個機位、電視開著的空景。平常用不到，不帶；開著的那張後來重拍過，也不帶。鐵捲門放下來看不到螢幕的，不能拿來比。"""
        job = lambda: fix.job(self.s, self.s.film("F001")[1], self.s.film("F001")[1]["scenes"][0], 0, self.s.library()[1], self.take, self.c.small())
        rev, lib = self.s.library()
        lib["places"][0]["img"]["B_L3"] = "SET01_B_L3"
        self.s.save_library(lib, rev)
        self.put("SET01_B_L3", "still", self.s.path("library", "SET01"), ".png")
        tv = lambda: next(b for b in job()["signs"] if "螢幕" in b["name"] or "電視" in b["name"])
        self.assertEqual((tv()["lit"], "other" in tv(), "free" in tv()), (True, False, False))
        was = job()["key"]
        self.edit(lambda sc: sc.update(light="L3"))
        self.assertEqual([os.path.basename(x) for x in (job()["plate"], tv()["other"])], ["SET01_B_L3.png", "SET01_B_L1.png"])
        self.assertEqual((tv()["lit"], len(tv()["free"])), (False, 8))
        self.assertNotEqual(job()["key"], was)
        self.put("SET01_B_L1", "still", self.s.path("library", "SET01"), ".png", made=self.take["made"] + 1)
        self.assertEqual((os.path.basename(job()["plate"]), tv()["other"]), ("SET01_B_L3.png", None))
        rev, lib = self.s.library()
        lib["places"] += [{"id": p, "studio": p, "img": {"%s_%s" % (c, l): "%s_%s_%s" % (p, c, l) for l in ("L1", "L3")}} for p, c in (("SET41", "E"), ("SET61", "F"))]
        self.s.save_library(lib, rev)
        for p, c, dark in (("SET41", "E", None), ("SET61", "F", "SET61_F_L3.png")):      # 這兩台開著的時候本來就有畫面，要關著的那張來比
            for l in ("L1", "L3"):
                self.put("%s_%s_%s" % (p, c, l), "still", self.s.path("library", p), ".png")
            self.edit(lambda sc: sc.update(place=p, light="L1") or sc["cuts"][0].update(cam=c))
            self.assertEqual((tv()["lit"], tv()["art"], tv()["other"] and os.path.basename(tv()["other"])), (True, True, dark), p)
        self.edit(lambda sc: sc.update(place="SET41", light="L3") or sc["cuts"][0].update(cam="E"))
        self.assertEqual([b["name"] for b in job()["signs"] if "螢幕" in b["name"]], [])

    def test_film_gone_meanwhile(self):
        """沒事做的時候一支一支看，清單拿完、還沒打開那支，你剛好把它刪了：跳過就好。"""
        self.go()
        was = self.s.films
        self.s.films = lambda: [{"id": "F000"}, {"id": "F009"}] + was()
        self.assertIsNone(self.c.stale())
        self.assertEqual([f["id"] for f in self.s.each()], ["F001"])
        self.edit(lambda sc: sc["signs"]["背景螢幕"].update(pic="F001_SC01_U0002"))
        self.assertEqual(self.c.stale(), (TID, None), "後面那幾支照樣要看到")

    def test_line_never_dies(self):
        """背景重看那一步怎麼錯都好，這條線不能斷：斷了，之後拍的都沒人檢查，夜班一直等不到，收不了工。"""
        self.go()
        hit, was = threading.Event(), self.s.each

        def boom():
            hit.set()
            raise RuntimeError("沒想到的錯")
        self.s.each = boom
        with open(os.devnull, "w") as no:
            sys.stderr, err = no, sys.stderr
            self.addCleanup(setattr, sys, "stderr", err)
            self.assertRaises(RuntimeError, self.c.stale)
            self.assertIsNone(self.c.stale(), "同樣的錯不要每三秒重來一次，等有東西變了再看")
            self.edit(lambda sc: sc.update(title="改了一個字"))
            hit.clear()
            self.c.start()
            self.assertTrue(hit.wait(20))
            self.s.each = was
            self.c.add(TID)
            end = time.time() + 20
            while self.c.busy() and time.time() < end:
                time.sleep(0.05)
            sys.stderr = err
        self.assertFalse(self.c.busy())
        self.assertTrue(self.c.thread.is_alive())
        self.c.stop()
        self.c.thread.join(20)

    def test_settled(self):
        """接著拍的 cut 會等這支修好；卡太久就不等了。"""
        self.assertTrue(self.c.settled(TID))
        self.c.add(TID)
        self.assertEqual((self.c.settled(TID), self.c.busy()), (False, True))
        self.c.wait[TID] = time.time() - 2000
        self.assertTrue(self.c.settled(TID))


class Tone(unittest.TestCase):
    """顏色怎麼調。只算數字，不用真的片子。"""

    def test_dark_room_with_a_window(self):
        """大半很暗、只有一扇窗很亮，整片變黃：窗也要拉得回來，不能只對準暗的那一大塊。多出來的東西不能把顏色帶歪。"""
        rng = np.random.default_rng(3)
        want = np.concatenate([rng.uniform(.02, .30, (5000, 1)) * (.55, .75, 1), rng.uniform(.60, .95, (900, 1)) * (.95, 1, 1)]) + rng.normal(0, .008, (5900, 3))
        seen = want * (.70, 1, 1.04)
        new = rng.permutation(5000)[:700]
        seen[new] = (.12, .2, .35)
        M = fix.fit(seen.clip(0, 1), want)
        left = np.abs(seen @ M[:, :3].T + M[:, 3] - want).max(1) * 255
        left[new] = 0
        self.assertLess(left[:5000].mean(), 2.5, "暗的地方")
        self.assertLess(left[5000:].mean(), 5, "窗")


@unittest.skipUnless(cv2 and media.tool("ffmpeg"), "這台沒有 cv2 或 ffmpeg")
class Paint(unittest.TestCase):
    """假片：一面有東西的牆、一台留白的電視、一個人。人在哪裡是自己畫的，所以知道正確答案。"""
    N = 40
    phone, over = 0, (0, 0)                                                  # 空景照手機的樣子銳利化多少、螢幕實際比尺寸表大多少

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.how = {"lit": True, "art": False}                               # 這台螢幕現在開著嗎、本來有沒有畫面、前面擋著什麼、另一張空景
        self.real, fix.cutout = fix.cutout, lambda path, x: self.a if len(x) == self.N else self.a[:1]
        self.addCleanup(setattr, fix, "cutout", self.real)

    def stage(self, ratio="9:16", hand=False):
        (w, h), r = core.R["sizes"][ratio], np.random.default_rng(4)
        self.w, self.h, self.b = w, h, board("B" if ratio == "9:16" else "A2", ratio)
        self.q = np.float32(np.float32(self.b["quad"]) * (w, h))
        self.tv = cv2.fillConvexPoly(np.zeros((h, w), np.uint8), np.int32(self.q), 1) > 0
        self.inner = cv2.erode(self.tv.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        wall = cv2.resize(r.integers(110, 165, (h // 48, w // 48, 3), np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)
        for _ in range(26):
            x, y, a, b = int(r.integers(0, w)), int(r.integers(0, h)), int(r.integers(14, 70)), int(r.integers(14, 70))
            cv2.rectangle(wall, (x, y), (x + a, y + b), [int(v) for v in r.integers(60, 200, 3)], -1)
        self.brick = wall
        self.wall = self.built(np.full((300, 520, 3), 228, np.uint8))
        x, y = self.q.mean(0)[0], self.q[:, 1].max()
        self.a = np.stack([self.warp(self.him(x + 7 * np.sin(k / 6), y + 0.03 * h), k, hand) for k in range(self.N)])
        self.hand, self.moves = hand, "hand" if hand else "still"

    def built(self, pic):
        """牆上掛好電視的樣子，電視裡是 pic（520×300）。片子和「貼好應該長怎樣」都從這裡來，邊邊才比得準。"""
        x, y = 520 * self.over[0], 300 * self.over[1]
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [520, 0], [520, 300], [0, 300]]), self.q)
        q = np.int32(cv2.perspectiveTransform(np.float32([[[-x, -y], [520 + x, -y], [520 + x, 300 + y], [-x, 300 + y]]]), M)[0].round())
        self.hung, m = cv2.fillConvexPoly(np.zeros((self.h, self.w), np.uint8), q, 1), cv2.fillConvexPoly(np.zeros((self.h, self.w), np.uint8), q, 255, cv2.LINE_AA)[..., None] / 255
        wall = (self.brick * (1 - m) + cv2.warpPerspective(pic, M, (self.w, self.h), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE) * m).round().astype(np.uint8)
        cv2.polylines(wall, [q], True, (44, 44, 46), 3, cv2.LINE_AA)
        wall = cv2.GaussianBlur(wall, (0, 0), 0.8).astype(np.float32)
        return np.clip(wall + self.phone * (wall - cv2.GaussianBlur(wall, (0, 0), 1.2)), 0, 255)

    def him(self, x, y):
        m, s = np.zeros((self.h, self.w), np.uint8), min(self.w, self.h) / 480
        cv2.circle(m, (int(x), int(y)), int(44 * s), 255, -1)
        cv2.ellipse(m, (int(x), int(y + 190 * s)), (int(105 * s), int(150 * s)), 0, 0, 360, 255, -1)
        return cv2.GaussianBlur(m, (0, 0), 1.2)

    def warp(self, im, k, hand):
        if not hand:
            return im
        t = k / 24
        M = cv2.getRotationMatrix2D((self.w / 2, self.h / 2), 0.5 * np.sin(4 * t), 1.02)
        M[:, 2] += 5 * np.sin(3.4 * t), 4 * np.sin(2.7 * t)
        return cv2.warpAffine(im, M, (self.w, self.h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

    def shoot(self, wall, after=lambda im, k: im):
        """牆（一張，或每一格一張）加上人，拍成一支。"""
        out = []
        for k in range(self.N):
            a = self.a[k].astype(np.float32)[..., None] / 255
            im = self.warp(np.clip(wall(k) if callable(wall) else wall, 0, 255).astype(np.float32), k, self.hand) * (1 - a) + np.float32([60, 70, 96]) * a
            out.append(np.clip(after(im, k) + 0.5, 0, 255).astype(np.uint8))
        return np.stack(out)

    def file(self, name):
        return os.path.join(self.dir, name)

    def mend(self, x, pic=False, act="唸稿"):
        """存成檔、修、把修好的讀回來。回傳 (做了什麼, 修好的片)"""
        cv2.imwrite(self.file("first.png"), x[0])
        cv2.imwrite(self.file("plate.png"), self.wall)
        self.card = np.full((300, 520, 3), (120, 60, 20), np.uint8)
        cv2.putText(self.card, "NEWS", (40, 200), cv2.FONT_HERSHEY_SIMPLEX, 5, (255, 255, 255), 22, cv2.LINE_AA)
        cv2.imwrite(self.file("card.png"), self.card)
        p = subprocess.Popen([media.tool("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (self.w, self.h), "-r", "24", "-i", "-", *map(str, media.VIDEO), self.file("raw.mp4")], stdin=subprocess.PIPE)
        p.stdin.write(x.tobytes())
        p.stdin.close()
        self.assertEqual(p.wait(), 0)
        job = {"only": "all", "video": self.file("raw.mp4"), "sound": self.file("raw.mp4"), "size": [self.w, self.h], "move": self.moves, "act": act, "models": self.dir, "aim": [self.file("first.png")], "plate": self.file("plate.png"), "loud": True,
               "signs": [{"name": "背景螢幕", "quad": self.b["quad"], "screen": True, "tone": 1.0, "pic": self.file("card.png") if pic else None, **self.how}], "out": self.file("out.mp4"), "bare": self.file("bare.mp4"), "tail": self.file("tail.png"), "move_to": self.file("move.mp4")}
        r = fix.Mend(job).run()
        self.assertEqual(os.path.isfile(self.file("out.mp4")), bool(r["did"]))
        self.assertEqual(os.path.isfile(self.file("tail.png")), r["own"])
        return r, self.read("out.mp4") if r["did"] else None

    def cells(self, hide=None):
        """螢幕切成小格，前面有沒有東西擋著。hide 是擋著的那塊。"""
        M, n = cv2.getPerspectiveTransform(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), self.q), (12, 8)
        at = lambda i, j: cv2.perspectiveTransform(np.float32([[[(i + .5) / n[0], (j + .5) / n[1]]]]), M)[0, 0].astype(int)
        return [[int(hide is None or not hide[at(i, j)[1], at(i, j)[0]]) for i in range(n[0])] for j in range(n[1])]

    def seen(self, wall, pic):
        """這塊螢幕上貼了 pic（520×300）的牆。"""
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [520, 0], [520, 300], [0, 300]]), self.q)
        return np.where(self.tv[..., None], cv2.warpPerspective(pic, M, (self.w, self.h), flags=cv2.INTER_AREA), wall).astype(np.float32)

    def bright(self, where, x):
        """平均多亮。where 是開頭那格的位置，人站的地方不算。"""
        return float(np.mean([x[k][(self.warp(where.astype(np.float32), k, self.hand) > 0.95) & (self.a[k] < 3)].mean() for k in range(4, self.N, 4)]))

    def seam(self, x):
        """深色字卡的邊有沒有透出原本的底：裡面三格到框的中間這一圈，最亮的那些點比字卡的底色亮多少。"""
        ring, out = cv2.dilate(self.hung, np.ones((3, 3), np.uint8)) - cv2.erode(self.tv.astype(np.uint8), np.ones((7, 7), np.uint8)), []
        flat, on = self.inner & (self.seen(self.wall, self.card)[..., 0] < 125), lambda m, k: (self.warp(m.astype(np.float32), k, self.hand) > 0.9) & (self.a[k] < 3)
        for k in range(2, self.N, 4):
            y = x[k].mean(2)
            out.append(np.percentile(y[on(ring, k)], 97) - np.median(y[on(flat, k)]))
        return float(np.mean(out))

    def sweep(self):
        """上一次修好的收掉，再修一次才看得出有沒有存。"""
        for f in ("out.mp4", "tail.png"):
            if os.path.isfile(self.file(f)):
                os.remove(self.file(f))

    def read(self, name):
        return np.frombuffer(media.ff("-i", self.file(name), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"), np.uint8).reshape(-1, self.h, self.w, 3)

    def off(self, a, b, where, ks=slice(None)):
        """平均差多少（0～255）。where 是開頭那格的位置，跟著鏡頭晃；人站的地方不算。"""
        d = [np.abs(a[k].astype(int) - b[k])[(self.warp(where.astype(np.float32), k, self.hand) > 0.9) & (self.a[k] < 3)].mean() for k in range(self.N)[ks]]
        return float(np.mean(d))

    def spoiled(self, only=""):
        """電視冒出亂畫的線、旁邊多一扇門、整個畫面越來越黃。only="ink" 只有亂畫。"""
        r, m = np.random.default_rng(7), min(self.w, self.h) // 40
        self.door = np.zeros((self.h, self.w), bool)
        x = m if self.q[:, 0].min() > 6 * m else self.w - 6 * m
        y = int(self.h * 0.55) if self.h > self.w else int(self.h * 0.3)
        self.door[y:y + 11 * m, x:x + 5 * m] = True
        lines = [(self.q[0] + (self.q[2] - self.q[0]) * r.uniform(0.15, 0.85, 2), self.q[0] + (self.q[2] - self.q[0]) * r.uniform(0.15, 0.85, 2)) for _ in range(14)]

        def wall(k):
            im = self.wall.copy()
            if k > 12:
                for a, b in lines:
                    cv2.line(im, tuple(int(v) for v in a), tuple(int(v) for v in b), (30, 30, 30), 4, cv2.LINE_AA)
            if k > 15 and not only:
                im[self.door] = (40, 50, 70)
            return im
        return self.shoot(wall, lambda im, k: im if only else im * (1 + 0.08 * k / self.N) + np.float32([-12, 2, 7]) * k / self.N)

    def broken(self, **how):
        self.stage(**how)
        good, bad = self.shoot(self.wall), self.spoiled()
        r, x = self.mend(bad, pic=True)
        self.assertEqual({d["key"] for d in r["did"]}, {"color", "text", "scene"}, r)
        self.assertTrue(r["own"])
        late, him = slice(-12, None), self.a > 250
        self.assertGreater(self.off(bad, good, self.door, late), 40)
        self.assertLess(self.off(x, good, self.door, late), 5, "多的門要蓋掉")
        floor = np.zeros_like(self.tv)
        floor[int(self.h * 0.8):] = True
        self.assertGreater(self.off(bad, good, floor, late), 5)
        self.assertLess(self.off(x, good, floor, late), 3.5, "顏色要拉回來")
        skin = lambda v: np.abs(v[late].astype(int) - good[late])[him[late]].mean()
        self.assertLess(skin(x), 0.7 * skin(bad), "人的顏色跟著拉回來，其他不能動到")
        # 字：跟自己貼一次的比。電視的光照在字上，所以亮度有一點點差
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [520, 0], [520, 300], [0, 300]]), self.q)
        want = self.shoot(np.where(self.tv[..., None], cv2.warpPerspective(self.card, M, (self.w, self.h), flags=cv2.INTER_AREA), self.wall))
        self.assertLess(self.off(x, want, self.inner), 22, "字要貼在對的地方")
        self.assertGreater(self.off(bad, want, self.inner), 90)
        # 留給下一個 cut 的：沒有字、也沒有亂畫的線
        tail, bare = cv2.imread(self.file("tail.png")), self.read("bare.mp4")
        see = self.inner & (self.a[-1] < 3) if not self.hand else (self.warp(self.inner.astype(np.float32), self.N - 1, True) > 0.9) & (self.a[-1] < 3)
        self.assertLess(np.abs(tail.astype(int) - good[-1])[see].mean(), 6)
        self.assertLess(self.off(bare, good, self.inner), 6)
        self.assertEqual(len(self.read("move.mp4")), core.L["tail_frames"])

    def test_still(self):
        self.broken()

    def test_hand(self):
        self.broken(hand=True)

    def test_wide(self):
        self.broken(ratio="16:9")

    def test_calm(self):
        """好好的片：什麼都不要動，也不要多存一支。"""
        self.stage(hand=True)
        r, _ = self.mend(self.shoot(self.wall))
        self.assertEqual((r["did"], r["not"], r["own"]), ([], [], False))

    def test_edge(self):
        """手持的時候畫面會晃，門框、桌角從旁邊露出一條，不是背景變了，不要動它。同樣寬的一條冒在牆中間，才是真的多出來的。"""
        self.stage(hand=True)

        def strip(x):
            thing = self.wall.copy()
            thing[int(self.h * 0.1):int(self.h * 0.6), x:x + 14] = (40, 50, 70)
            return self.shoot(lambda k: thing if k > 12 else self.wall)
        r, _ = self.mend(strip(2))
        self.assertEqual((r["did"], r["not"]), ([], []))
        r, _ = self.mend(strip(60))
        self.assertEqual([d["key"] for d in r["did"]], ["scene"], r)

    def test_near_thing(self):
        """手持的時候，擋在前面的螢幕晃得比後面的牆多，邊邊會差一截。那是晃，不是背景變了。同一塊真的變大，才是變了。"""
        self.stage(hand=True)

        def panel(by):
            return self.shoot(self.wall, lambda im, k: cv2.rectangle(im.copy(), (-20, int(self.h * 0.62)), (120 + by(k), self.h), (62, 58, 56), -1))
        r, _ = self.mend(panel(lambda k: int(round(14 * np.sin(np.pi * k / self.N)))))
        self.assertEqual((r["did"], r["not"]), ([], []))
        r, _ = self.mend(panel(lambda k: 70 if k > 12 else 0))
        self.assertEqual([d["key"] for d in r["did"]], ["scene"], r)

    def test_half(self):
        """補丁旁邊有一個不關它的小東西也不見了：要嘛整個留著現在的樣子，不能蓋回半個，留一條影子在那裡。"""
        self.stage(hand=True)
        m = min(self.w, self.h) // 40
        x, y = m if self.q[:, 0].min() > 6 * m else self.w - 6 * m, int(self.h * 0.55)
        door, cup, clear = np.s_[y:y + 11 * m, x:x + 5 * m], np.s_[y + 11 * m + 3:y + 11 * m + 21, x + 20:x + 36], self.wall.copy()
        clear[y - 30:y + 14 * m, max(0, x - 30):x + 8 * m] = (138, 136, 134)
        self.wall = clear.copy()
        self.wall[cup] = (108, 106, 104)

        def wall(k):
            im = (self.wall if k < 16 else clear).copy()
            if k > 15:
                im[door] = (40, 50, 70)
            return im
        x0, was = self.shoot(wall), self.shoot(self.wall)
        r, x1 = self.mend(x0)
        self.assertEqual([d["key"] for d in r["did"]], ["scene"], r)
        there, gone = np.zeros_like(self.tv), np.zeros_like(self.tv)
        there[cup], gone[door] = True, True
        late = slice(-12, None)
        self.assertLess(self.off(x1, was, gone, late), 5)
        self.assertLess(min(self.off(x1, x0, there, late), self.off(x1, was, there, late)), 4)

    def test_wipe(self):
        """你沒給字、模型自己亂畫：擦乾淨就好。有人從電視前面走過去不算亂畫。"""
        self.stage()
        good = self.shoot(self.wall)
        r, x = self.mend(self.spoiled())
        self.assertIn("自己長出東西，擦乾淨了", " ".join(d["text"] for d in r["did"]))
        self.assertLess(self.off(x, good, self.inner), 6)
        for f in ("out.mp4", "tail.png"):
            os.remove(self.file(f))
        r, _ = self.mend(self.passing())
        self.assertEqual(r["did"], [])
        r, _ = self.mend(self.spoiled(only="ink"), act="他把電視打開")
        self.assertEqual((r["did"], "機器分不出是不是戲" in r["not"][0]["text"]), ([], True))

    def test_touching(self):
        """亂碼跟人差不多顏色，又緊貼著頭：人站著不動，那幾點後面從來沒露出來過。也要擦掉，不能在頭上留一圈刺。"""
        for hand in (False, True):
            self.stage(hand=hand)
            x, y, r, ink = int(self.q.mean(0)[0]), int(self.q[:, 1].max() + 0.03 * self.h), np.random.default_rng(7), (58, 64, 82)
            self.a = np.stack([self.warp(self.him(x, y), k, hand) for k in range(self.N)])
            lines = [[tuple(int(v) for v in self.q[0] + (self.q[2] - self.q[0]) * r.uniform(0.12, 0.88, 2)) for _ in range(2)] for _ in range(14)]
            lines += [[(x, y), (int(x + 53 * np.cos(t)), int(y + 53 * np.sin(t)))] for t in np.radians(range(200, 341, 20))]

            def wall(k):
                im = self.wall.copy()
                for a, b in lines if k > 12 else ():
                    cv2.line(im, a, b, ink, 5, cv2.LINE_AA)
                return im
            bad, good = self.shoot(wall), self.shoot(self.wall)
            r, v = self.mend(bad)
            self.assertEqual([d["key"] for d in r["did"]], ["text"], r)
            left = [0, 0]
            for k in range(16, self.N):
                see = (self.warp(self.inner.astype(np.float32), k, hand) > 0.9) & (self.a[k] < 3) & (cv2.dilate((self.a[k] > 3).astype(np.uint8), np.ones((21, 21), np.uint8)) > 0)
                for i, z in enumerate((bad, v)):
                    left[i] += (np.abs(z[k].astype(int) - good[k]).max(2)[see] > 40).sum()
            self.assertGreater(left[0], 5000)
            self.assertLess(left[1], 0.03 * left[0], (hand, left))

    def test_screen_was_off(self):
        """收工之後電視是關的，空景上是一片會反光的黑玻璃。他要在上面放字，就是把它打開：要亮得起來，前面擋著的東西和人照樣擋著。沒放字的就讓它黑著。"""
        for hand in (False, True):
            self.stage(hand=hand)
            self.sweep()
            px, py, pot = int(self.q[0][0]), int(self.q[2][1]), np.zeros((self.h, self.w), bool)
            pot[py - 60:py + 30, px + 6:px + 40] = True                          # 電視前面本來就有一盆東西
            self.wall[pot] = (52, 96, 60)
            cv2.imwrite(self.file("lit.png"), self.wall)
            self.how = {"lit": False, "art": False, "free": self.cells(pot), "other": self.file("lit.png")}
            black = self.wall * 0.8
            glass = np.float32([20, 18, 17]) + 60 * np.clip(1 - np.abs(np.arange(self.w) - self.q[:, 0].mean() - 40) / 16, 0, 1)[None, :, None] * np.float32([1, .95, .8])      # 一道日光燈的倒影
            black[self.tv & ~pot] = np.broadcast_to(glass, black.shape)[self.tv & ~pot]
            self.wall = cv2.GaussianBlur(black, (0, 0), 0.6)
            x0 = self.shoot(self.wall)
            r, _ = self.mend(x0)
            self.assertEqual((r["did"], r["not"]), ([], []))
            r, x = self.mend(x0, pic=True)
            self.assertEqual(([d["key"] for d in r["did"]], r["own"]), (["text"], False), r)      # 倒影是本來就有的，不是亂畫
            card, far = self.seen(self.wall, self.card), self.inner & (cv2.dilate(pot.astype(np.uint8), np.ones((15, 15), np.uint8)) == 0)
            word, plain = far & (card.min(2) > 250), far & (card[..., 0] < 125)
            self.assertGreater(min(word.sum(), plain.sum()), 300)
            self.assertGreater(self.bright(word, x), 190, "字要亮")
            self.assertLess(self.bright(plain, x), 90, "深藍底還是深的")
            keep = cv2.erode((pot & self.tv).astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
            self.assertLess(self.off(x, x0, keep), 4, "前面那盆要留著")
            self.how["other"] = None
            r, x = self.mend(x0, pic=True)                                   # 沒有開著的那張可以比：亮度用猜的，一樣要亮
            self.assertGreater(self.bright(word, x), 170)
            self.sweep()
            ink = lambda k: cv2.putText(self.wall.clip(0, 255).astype(np.uint8), "NQVR", (int(self.q[:, 0].mean()) - 76, int(self.q[:, 1].mean()) + 10), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (215, 215, 220), 5, cv2.LINE_AA) if k > 12 else self.wall
            self.how["other"] = self.file("lit.png")
            r, x = self.mend(self.shoot(ink))                                # 沒放字、模型自己在黑螢幕上亂寫：擦回黑的
            self.assertEqual(([d["key"] for d in r["did"]], r["own"]), (["text"], True), r)
            self.assertLess(self.off(x, x0, far, slice(-12, None)), 8)

    def test_edges(self):
        """真的空景照手機的樣子銳利化過，白底靠近框的地方多一條更白的線，尺寸表也不會剛好準到半格。貼上深色的字卡，不能鑲一圈亮點。本來就有畫面的螢幕也一樣。"""
        self.phone = 1.2
        for hand in (False, True):
            for art in (False, True):
                self.over = (.0145, .0276) if art else (.004, .006)
                self.stage(hand=hand)
                self.sweep()
                self.how = {"lit": True, "art": art, "free": self.cells(), "other": None} if art else {"lit": True, "art": False}
                old = np.tile(np.uint8([[[235, 235, 235], [40, 120, 235]]]).repeat(65, 1), (300, 4, 1))      # 一直一直的亮條，一直頂到邊
                if art:
                    self.wall = self.built(old)
                r, x = self.mend(self.shoot(self.built(old[:, ::-1]) if art else self.wall), pic=True)
                self.assertEqual([d["key"] for d in r["did"]], ["text"], r)
                self.assertLess(self.seam(x), 12, (hand, art))

    def test_screen_has_a_picture(self):
        """叫號螢幕、健身房的電視，開著的時候本來就有畫面，模型又不會畫得一模一樣。他放了字，就整塊換掉，舊的不能露出來；沒放字的不要動它。"""
        def art(off=0):
            im = np.full((300, 520, 3), (52, 42, 36), np.uint8)
            cv2.rectangle(im, (0, 0), (519, 62), (40, 120, 235), -1)
            cv2.rectangle(im, (14 + off, 78), (330 + off, 286), (226, 226, 222), -1)
            for i in range(4):
                cv2.rectangle(im, (346 - off, 80 + 52 * i), (506 - off, 120 + 52 * i), (205, 208, 206), -1)
            return im
        for hand, dark in ((False, None), (True, "dark.png")):               # 打烊那張不一定有得比：鐵捲門放下來就看不到了
            self.stage(hand=hand)
            self.sweep()
            empty = self.wall
            cv2.imwrite(self.file("dark.png"), self.seen(empty * 0.7, np.full((300, 520, 3), (30, 27, 26), np.uint8)))
            self.how = {"lit": True, "art": True, "free": self.cells(), "other": dark and self.file(dark)}
            self.wall, x0 = self.seen(empty, art()), self.shoot(self.seen(empty, art(22)))
            r, _ = self.mend(x0)
            self.assertEqual((r["did"], r["not"]), ([], []))
            r, x = self.mend(x0, pic=True)
            self.assertEqual(([d["key"] for d in r["did"]], r["own"]), (["text"], False), r)      # 底下那份沒動，下一個 cut 照樣接原來的
            card = self.seen(empty, self.card)
            word, plain = self.inner & (card.min(2) > 250), self.inner & (card[..., 0] < 125)
            self.assertGreater(self.bright(plain, x0), 120)
            self.assertLess(self.bright(plain, x), 100, "舊的畫面要蓋掉")
            self.assertGreater(self.bright(word, x), 190)
            flat = cv2.erode(plain.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
            for k in range(2, self.N, 6):                                    # 底色是一整片，沒有舊的格子，頭旁邊也沒有剩一點一點的
                y = x[k][(self.warp(flat, k, hand) > 0.95) & (self.a[k] < 3)].astype(int)
                self.assertLess(np.abs(y - np.median(y, 0)).max(), 26, k)
            him = self.a > 250
            self.assertLess(np.abs(x[him].astype(int) - x0[him]).mean(), 3, "人不能動到")

    def test_box(self):
        """有人搬了一個箱子擋在電視前面，一直沒拿走：箱子是戲，電視前面那半截不能擦掉，字也不能被這麼大的東西帶歪。"""
        for hand in (False, True):
            self.stage(hand=hand)
            at = int(self.q[1][0]) - 60, int(self.q[1][1]) + 30

            def wall(k):
                im = self.wall.copy()
                return cv2.rectangle(im, at, (at[0] + 130, at[1] + 190), (70, 110, 150), -1) if k > 14 else im
            x0 = self.shoot(wall)
            r, x = self.mend(x0, pic=True, act="把箱子搬進來")
            self.assertEqual(([d["key"] for d in r["did"]], "前面多了東西" in r["not"][0]["text"]), (["text"], True), r)
            box, rim = np.zeros_like(self.tv), np.zeros_like(self.tv)
            box[at[1] + 12:at[1] + 90, at[0] + 12:at[0] + 50] = True
            rim[int(self.q[1][1]) + 8:at[1] - 6, at[0]:int(self.q[1][0]) - 5] = True      # 箱子上面露出來的那一條，貼歪了就會露白
            self.assertLess(self.off(x, x0, box, slice(20, None)), 7, "箱子要留著")
            self.assertLess(self.off(x, np.broadcast_to(np.uint8([118, 59, 20]), x.shape), rim, slice(20, None)), 14, "字的底要蓋到邊")

    def passing(self):
        """一隻去背沒抓到的手，從電視前面晃過去。"""
        self.hand_at = lambda k: (int(self.q[:, 0].min() + (k - 14) * 22), int(self.q[:, 1].min() + 40)) if 14 <= k < 24 else None

        def after(im, k):
            at = self.hand_at(k)
            return cv2.ellipse(im.copy(), at, (24, 30), 0, 0, 360, (52, 60, 84), -1, cv2.LINE_AA) if at else im
        return self.shoot(self.wall, after)

    def test_in_front(self):
        """東西從電視前面經過（去背沒抓到的手、道具）：字要貼在它後面，不能蓋在它上面。"""
        self.stage()
        x0 = self.passing()
        r, x = self.mend(x0, pic=True)
        self.assertEqual([d["key"] for d in r["did"]], ["text"], r)
        self.assertFalse(r["own"])
        for k in (17, 19, 21):
            m = cv2.ellipse(np.zeros((self.h, self.w), np.uint8), self.hand_at(k), (17, 23), 0, 0, 360, 1, -1) > 0
            m &= self.inner
            self.assertGreater(m.sum(), 300)
            self.assertLess(np.abs(x[k].astype(int) - x0[k])[m].mean(), 8, k)

    def test_light(self):
        """戲裡有人開燈：顏色一下子變，不是跑掉，不要拉回去。"""
        self.stage()
        r, _ = self.mend(self.shoot(self.wall, lambda im, k: im * (1.22 if k > 20 else 1)))
        self.assertEqual(r["did"], [])
        self.assertIn("像是有人開關燈", " ".join(d["text"] for d in r["not"]))

    def test_cup(self):
        """人旁邊的杯子不見了：劇本寫他拿杯子，就不動；離人很遠、又沒人去動的，蓋回來。"""
        self.stage()
        x, y, clear = int(self.q.mean(0)[0]) + 132, int(self.q[:, 1].max() + 170), self.wall.copy()
        for at, act, want in (((self.w - 60, self.h - 90), "唸稿", True), ((x, y), "拿起杯子", False)):
            wall, self.wall = clear, clear.copy()
            cv2.rectangle(self.wall, at, (at[0] + 34, at[1] + 40), (40, 60, 190), -1)
            for k in range(11, 21) if not want else ():                        # 手伸過去
                cv2.ellipse(self.a[k], (at[0] - 10, at[1] + 20), (52, 30), 0, 0, 360, 255, -1)
            r, _ = self.mend(self.shoot(lambda k: self.wall if k < 16 else wall), act=act)
            self.assertEqual([d["key"] for d in r["did"]], ["scene"] if want else [], r)
            if want:
                os.remove(self.file("out.mp4"))
                os.remove(self.file("tail.png"))
            else:
                self.assertIn("機器分不出來", r["not"][0]["text"])


@unittest.skipUnless(cv2 and media.tool("ffmpeg") and all(os.path.isfile(os.path.join(MODELS, n)) for n in NEED), "這台還沒裝檢查用的小模型")
class Real(Desk):
    def test_all(self):
        """整條真的跑：剛拍好 → 檢查 → 修 → 再檢查 → 換字。"""
        good = self.clip(os.path.join(core.ROOT, "demo", "clips", "F000_SC02_C020_T02.mp4"))
        self.desk(len(good))
        os.makedirs(self.cfg.path("models"))
        try:
            os.symlink(MODELS, self.c.small())
        except OSError:
            shutil.copytree(MODELS, self.c.small())
        self.cfg["check"] = {"see": 0.12}
        bad = self.spoil(good)
        for mid, folder in (("SET01_B_L1", self.s.path("library", "SET01")), ("F001_SC01_C010_S01", self.s.scene_dir("F001", "SC01", "stills"))):
            self.put(mid, "still", folder, ".png", good[0])                    # 這支的首幀當空景圖：人沒有擋到螢幕
        for k, word in enumerate(("NEWS", "RAIN"), 1):
            im = np.full((400, 1000, 3), (120, 60, 20), np.uint8)
            cv2.putText(im, word, (60, 280), cv2.FONT_HERSHEY_SIMPLEX, 9, (255, 255, 255), 40, cv2.LINE_AA)
            self.put("F001_SC01_U000%d" % k, "sign", self.s.scene_dir("F001", "SC01", "signs"), ".png", im)
        p = subprocess.Popen([media.tool("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "480x864", "-r", "24", "-i", "-", *map(str, media.VIDEO), os.path.join(self.takes, TID + ".mp4")], stdin=subprocess.PIPE)
        p.stdin.write(bad.tobytes())
        p.stdin.close()
        self.assertEqual(p.wait(), 0)
        self.s.add_media(TID, "video", os.path.join(self.takes, TID + ".mp4"))
        self.put(TID + "_tail", "tail", self.takes, ".png", bad[-1])
        again = []
        self.c.add(TID, again.append)
        self.c.look(*self.c.q.get())
        self.c.wait.clear()
        t, scene = self.take, lambda rows: [r["level"] for r in rows if r["key"] == "scene"]
        self.assertIn("warn", scene(t["qa"]), "多一扇門、螢幕冒出亂畫，檢查要看得到：%s" % t["qa"])
        self.assertEqual({d["key"] for d in t["fix"]["did"]}, {"color", "text", "scene"}, t["fix"])
        self.assertEqual((scene(t["fix"]["qa"]), [r["level"] for r in t["fix"]["qa"] if r["key"] == "motion"], again), (["ok"], ["ok"], []), t["fix"])
        x, tail = self.clip(self.s.media_path(t["fix"]["id"])), cv2.imread(self.s.media_path(t["fix"]["own"] + "_tail"))
        self.assertLess(np.abs(x[-1][252:468, 22:88].astype(int) - good[-1][252:468, 22:88]).mean(), 5, "多的門要蓋掉")
        self.assertLess(np.abs(tail[200:320, 130:310].astype(int) - good[-1][200:320, 130:310]).mean(), 5, "給下一個 cut 的那格沒有字、沒有亂畫")
        self.assertLess(x[-1][200:320, 130:310].mean(), 150, "片子裡有貼字")
        if os.environ.get("SEE"):
            row = lambda v, last: np.hstack([v[k] for k in (0, 28, 50, len(v) - 1)] + [last])
            cv2.imwrite(os.environ["SEE"], cv2.resize(np.vstack([row(bad, good[-1]), row(x, tail)]), None, fx=0.6, fy=0.6, interpolation=cv2.INTER_AREA), [1, 90])
        # 換一塊字：另外存一支，下一個 cut 接的那格不變
        self.edit(lambda sc: sc["signs"]["背景螢幕"].update(pic="F001_SC01_U0002"))
        self.c.look(*self.c.stale())
        f = self.take["fix"]
        self.assertEqual((f["id"], f["own"], f["qa"]), (TID + "_fix02", TID + "_fix01", t["fix"]["qa"]))
        y = self.clip(self.s.media_path(f["id"]))
        self.assertGreater(np.abs(y[-1][200:320, 130:310].astype(int) - x[-1][200:320, 130:310]).mean(), 8, "字要換掉")
        self.assertLess(np.abs(y[-1][400:].astype(int) - x[-1][400:]).mean(), 1.5, "其他地方跟上一次修的一樣")

    def clip(self, path):
        return np.frombuffer(media.ff("-i", path, "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "480x864", "-"), np.uint8).reshape(-1, 864, 480, 3)

    def spoil(self, x):
        """螢幕冒出亂畫的東西、左邊牆上多一扇門、整個畫面越來越黃。人不動。"""
        him, q, x = fix.cutout(os.path.join(MODELS, fix.CUTOUT), x).astype(np.float32)[..., None] / 255, np.float32(board()["quad"]) * (480, 864), x.astype(np.float32).copy()
        r = np.random.default_rng(5)
        ink = [(q[0] + (q[2] - q[0]) * r.uniform(0.12, 0.88, 2), q[0] + (q[2] - q[0]) * r.uniform(0.12, 0.88, 2)) for _ in range(26)]
        for k in range(len(x)):
            im, u = x[k].copy(), k / (len(x) - 1)
            if k > 24:
                for a, b in ink:
                    cv2.line(im, tuple(int(v) for v in a), tuple(int(v) for v in b), (30, 30, 30), 4, cv2.LINE_AA)
            if k > 30:
                cv2.rectangle(im, (18, 250), (92, 470), (50, 60, 80), -1)
                cv2.circle(im, (80, 370), 5, (170, 180, 190), -1)
            x[k] = (im * (1 - him[k]) + x[k] * him[k]) * (1 + 0.1 * u) + np.float32([-14, 2, 8]) * u
        return np.clip(x + 0.5, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    unittest.main()
