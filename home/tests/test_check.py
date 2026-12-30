# -*- coding: utf-8 -*-
"""自動檢查：拿示範片段（灰人偶）跑真的小模型。沒下載檢查模型的電腦會跳過。"""
import json
import os
import shutil
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RED, BLUE, GREEN = (40, 40, 200), (200, 40, 40), (40, 200, 40)
sys.path.insert(0, os.path.dirname(HERE))
import config  # noqa: E402
import core  # noqa: E402

MODELS = config.load().path("models", "check")
try:
    import torch  # noqa: F401
    import media
    from store import Store
    from check import Checker
    READY = bool(media.tool("ffmpeg")) and all(os.path.isfile(os.path.join(MODELS, n)) for n in ("face_detection_yunet_2026may.onnx", "human_segmentation_pphumanseg_2023mar.onnx", "syncnet_v2.model"))
except Exception:
    READY = False
try:
    import cv2
    import numpy as np
    import qa
except Exception:
    cv2 = None


@unittest.skipUnless(cv2, "這台沒有 cv2")
class Back(unittest.TestCase):
    """背景有沒有自己變，手持的片。素素的牆加一台電視，不用小模型。"""

    def look(self, draw, n=84):
        """draw(牆, 第幾格) 在上面加東西，整張再像手拿的那樣晃。"""
        w, h, rng = 270, 480, np.random.default_rng(2)
        wall = np.repeat(np.linspace(120, 165, w + 40)[None], h + 40, 0) + rng.normal(0, 1.5, (h + 40, w + 40))
        wall = np.repeat(np.clip(wall, 0, 255).astype(np.uint8)[..., None], 3, 2)
        for x, y, a, b, c in ((90, 70, 130, 80, 235), (0, 350, 310, 8, 95), (262, 40, 5, 310, 105), (20, 20, 46, 6, 90)):
            cv2.rectangle(wall, (x, y), (x + a, y + b), (c, c, c), -1)
        way = np.clip(np.cumsum(rng.normal(0, 0.7, (n, 2)), 0), -9, 9)
        x = [cv2.warpAffine(draw(wall.copy(), k), np.float32([[1, 0, way[k][0] - way[0][0] - 20], [0, 1, way[k][1] - way[0][1] - 20]]), (w, h)) for k in range(n)]
        body = np.zeros((h, w), np.uint8)
        body[330:, 90:180] = 255
        return qa.scene(types.SimpleNamespace(cv=cv2, x=x, gray=[cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in x], n=n, w=w, h=h, limit=qa.LIMIT, job={"route": "fl", "move": "hand"}, people=lambda im: body, pair=lambda r, *a: r))

    def scribble(self, im, k):
        if k >= 20:
            p = np.random.default_rng(5).integers((94, 74), (216, 146), (34, 2))
            cv2.polylines(im, [p.reshape(-1, 1, 2).astype(np.int32)], False, (20, 20, 20), 2)
        return im

    def test_nothing_changed(self):
        self.assertEqual([r["level"] for r in self.look(lambda im, k: im)], ["ok"])

    def test_scribbles_do_not_hide_a_new_door(self):
        """電視冒出一堆亂畫，對位的點全擠在那裡，就對不起來。以前那幾格默默跳過，牆上多了一扇門還說沒問題。"""
        rows = self.look(lambda im, k: cv2.rectangle(self.scribble(im, k), (24, 130), (70, 260), (30, 50, 90), -1) if k >= 36 else self.scribble(im, k))
        self.assertEqual([r["level"] for r in rows], ["warn", "warn"], rows)
        self.assertTrue(any("左" in r["text"] and 1.3 <= r["at"] <= 1.8 for r in rows), rows)

    def test_says_so_when_it_cannot_compare(self):
        """整個換了地方，根本對不起來：要講，不能當成比過了。"""
        other = cv2.GaussianBlur(np.random.default_rng(9).integers(0, 255, (520, 310, 3)).astype(np.uint8), (0, 0), 9)
        rows = self.look(lambda im, k: other.copy() if k >= 40 else im)
        self.assertNotIn("ok", [r["level"] for r in rows], rows)
        self.assertTrue("對不起來" in rows[0]["text"] or "大半" in rows[0]["text"], rows)


@unittest.skipUnless(READY, "這台還沒裝檢查用的小模型")
class Check(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg = config.load("沒有這個檔")
        self.cfg["base"] = self.dir
        self.cfg["check"] = {"see": 0.12, "lips": 1.3}                  # 灰人偶沒有真的五官，門檻放低才認得出臉
        os.makedirs(self.cfg.path("models"))
        shutil.copytree(MODELS, self.cfg.path("models", "check"))
        self.store = Store(self.cfg.path("data"))
        with open(os.path.join(HERE, "clips.json"), encoding="utf-8") as f:
            d = json.load(f)
        self.store.save_film(d["film"], 0)
        self.store.save_library(d["library"], 0)
        self.store.set("night", {"mend": "off"})                        # 修補另外測，在 test_fix.py
        for t in d["takes"]:
            path = os.path.join(self.store.scene_dir(t["film"], t["scene"], "takes"), t["id"] + ".mp4")
            shutil.copy(os.path.join(core.ROOT, "demo", "clips", t["id"] + ".mp4"), path)
            self.store.put_take(t)
            self.store.add_media(t["id"], "video", path, type="video/mp4")
        for sc in d["film"]["scenes"]:
            for l in sc["lines"]:
                p = os.path.join(core.ROOT, "demo", "voice", "%s_%s.mp3" % (sc["id"], l["id"]))
                if l.get("audio") and os.path.isfile(p):
                    to = os.path.join(self.store.scene_dir("F000", sc["id"], "sound"), os.path.basename(p))
                    shutil.copy(p, to)
                    self.store.add_media(l["audio"], "voice", to, type="audio/mpeg")
        self.check = Checker(self.cfg, self.store)

    def tearDown(self):
        self.store.db.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    def rows(self, tid):
        rows = self.check.one(tid)
        self.assertFalse([r for r in rows if r["text"].startswith("這項沒檢查成")], rows)
        return {r["key"]: r for r in rows}

    def test_late_mouth_is_mended(self):
        tid = "F000_SC01_C020_T02"
        before = media.count(self.store.media_path(tid))
        r = self.rows(tid)["lips"]
        self.assertEqual((r["level"], r["lag"]), ("ok", 10), r)
        self.assertIn("往後挪 10 格", r["text"])
        t = self.store.take(tid)
        self.assertEqual(t["shift"], 10)
        self.assertTrue(self.store.media_path(t["sheet"]))
        self.assertEqual(media.count(self.store.media_path(tid)), before)   # 畫面一格都沒少
        self.assertLessEqual(abs(self.rows(tid)["lips"]["lag"]), 1)         # 挪完再量一次，對上了
        self.assertEqual(self.store.take(tid)["shift"], 10)                 # 不會越挪越多

    def test_jump_and_clean(self):
        bad, good = self.rows("F000_SC02_C020_T01"), self.rows("F000_SC02_C020_T02")
        self.assertEqual(bad["motion"]["level"], "warn", bad)
        self.assertTrue(os.path.isfile(self.store.media_path(bad["motion"]["pic"])))        # 跳之前、下一格並排的圖
        self.assertAlmostEqual(bad["motion"]["at"], 1.42, delta=0.1)
        self.assertFalse([r for r in good.values() if r["level"] in ("warn", "bad")], good)

    def test_height_in_your_own_place(self):
        """在你自己拍的場景裡：照你擺灰模的位置和大小，量兩個人差幾公分。一張對，一張高的那個畫矮了。"""
        spot = {"y": 0.94, "m": 0.42, "pose": "stand", "turn": "front"}
        block = [{"who": "ACT01", "x": 0.3, **spot}, {"who": "ACT19", "x": 0.7, **spot}]
        self.store.save_library({"v": 1, "people": [{"id": "ACT01", "name": "女主播", "height": 163, "img": {}}, {"id": "ACT19", "name": "高大男", "height": 185, "img": {}}],
                                 "places": [{"id": "SET01", "name": "小新聞棚", "studio": "SET01", "img": {}}, {"id": "SET02", "name": "房間", "cams": [{"id": "P1", "name": "門口", "pic": None}]}]}, self.store.library()[0])
        cut = {"id": "C010", "in": 0, "out": 3, "act": "", "cam": "P1", "move": "still", "who": ["ACT01", "ACT19"], "link": "none", "refs": {}, "block": {"first": block, "last": block}}
        self.store.save_film({"id": "F002", "title": "", "ratio": "9:16", "look": {}, "scenes": [{"id": "SC01", "place": "SET02", "lines": [], "cuts": [cut]}]}, 0)
        got = []
        for n, name in enumerate(("two_ok", "two_short"), 1):
            tid = "F002_SC01_C010_T%02d" % n
            path = os.path.join(self.store.scene_dir("F002", "SC01", "takes"), tid + ".mp4")
            media.ff("-y", "-loop", "1", "-framerate", "24", "-t", "3", "-i", os.path.join(HERE, name + ".jpg"), "-pix_fmt", "yuv420p", path)
            self.store.put_take({"id": tid, "film": "F002", "scene": "SC01", "cut": "C010", "n": n, "frames": 72, "state": "done"})
            self.store.add_media(tid, "video", path, type="video/mp4")
            got.append(self.rows(tid)["body"])
        self.assertEqual([g["level"] for g in got], ["ok", "warn"], got)
        self.assertIn("設定是差 22", got[1]["text"])

    def faces(self, colors, people=1, spot=None, turned=()):
        """假的認臉：用顏色當臉，像不像就是顏色近不近。colors 是每一格那張臉的顏色，turned 是哪幾格頭轉開。甲是紅的，乙是藍的。"""
        net = types.SimpleNamespace(alignCrop=lambda im, f: im, feature=lambda im: im.reshape(-1, 3).mean(0), match=lambda a, b, how: 1 - float(np.abs(a - b).max()) / 100)
        cv = types.SimpleNamespace(**{k: getattr(cv2, k) for k in ("imdecode", "resize", "getRectSubPix", "IMREAD_COLOR", "INTER_CUBIC", "FaceRecognizerSF_FR_COSINE")}, FaceRecognizerSF=types.SimpleNamespace(create=lambda *a: net))
        front = np.array([10, 10, 40, 40, 22, 28, 38, 28, 30, 35, 24, 41, 36, 41, 1], np.float32)
        side, who = front.copy(), []
        side[8] = 37                                                          # 鼻子跑到旁邊
        for name, color in (("甲", RED), ("乙", BLUE))[:people]:
            pic = os.path.join(self.dir, name + ".png")
            with open(pic, "wb") as f:
                f.write(cv2.imencode(".png", np.full((640, 640, 3), color, np.uint8))[1].tobytes())
            who.append({"name": name, "faces": [pic], "spot": [{"y": 1}, {"y": 1}] if name == "甲" else spot or [{"y": 1}, {"y": 1}]})
        v = types.SimpleNamespace(cv=cv, job={"who": who}, x=[np.full((640, 640, 3), c, np.uint8) for c in colors], limit=qa.LIMIT, model=str, faces=lambda im, n: [front],
                                  tracks=lambda: [{k: side if k in turned else front for k in range(len(colors))}], pair=lambda r, *a: r)
        return [(r["level"], r["text"]) for r in qa.face(v)]

    def test_two_people_one_face(self):
        """兩個人、只看得到一張臉：另一個人是背對或還沒進來，不能說他「不像同一個人」就拿去重拍。真的不像才算壞。"""
        cut = lambda rows: [(a, b[:9]) for a, b in rows]
        self.assertEqual(cut(self.faces([RED] * 9, 2, [None, {"y": 1}])), [("ok", "甲從頭到尾是同一個"), ("none", "乙的臉沒拍清楚，中")])
        self.assertEqual(cut(self.faces([RED] * 9, 2)), [("ok", "甲從頭到尾是同一個"), ("warn", "乙的臉沒拍清楚（背")])
        self.assertEqual([x[0] for x in self.faces([GREEN] * 9, 2)], ["bad", "bad"])

    def test_not_quite_the_same_face(self):
        """認臉模型官方說 0.36 就算同一個人，可是不同人最像的一對有 0.66：一半像的要叫他看，不能說沒問題。中途換成別人也抓得到。"""
        half = (40, 40, 250)                                                  # 跟甲差一半
        self.assertEqual([x[0] for x in self.faces([half] * 12)], ["warn"])
        self.assertIn("有點不像，你看一下（平均 0.50", self.faces([half] * 12)[0][1])
        level, text = self.faces([RED] * 6 + [GREEN] * 6)[0]
        self.assertEqual((level, "臉有 5 成的時間不像同一個人" in text), ("bad", True), text)
        self.assertEqual(self.faces([RED] * 11 + [GREEN])[0][0], "ok")        # 只有一格，多半是手晃過去
        self.assertEqual(self.faces([RED] * 10 + [GREEN] * 2)[0][0], "warn")

    def test_turned_away(self):
        """頭轉開的時候，本人也只剩 0.2 到 0.5。那幾格不拿來判，整支都轉開就說沒辦法判，不要說成換了人、拿去重拍。"""
        level, text = self.faces([RED] * 4 + [GREEN] * 8, turned=range(4, 12))[0]
        self.assertEqual((level, "頭轉開的時候沒有比" in text), ("ok", True), text)
        self.assertEqual(self.faces([GREEN] * 12, turned=range(12)), [("none", "臉整支都沒有正對鏡頭，像不像要自己看")])

    def test_broken_take_runs_again(self):
        tid, asked = "F000_SC02_C020_T02", []
        self.store.patch_take(tid, frames=self.store.take(tid)["frames"] + 20)
        self.check.start()
        self.check.q.queue.clear()
        self.check.add(tid, asked.append)
        for _ in range(600):
            if asked or not self.check.busy():
                break
            self.check.over.wait(0.1)
        self.check.stop()
        self.assertEqual(asked, [tid])
        self.assertEqual(self.store.take(tid)["qa"][0]["level"], "bad")


if __name__ == "__main__":
    unittest.main()
