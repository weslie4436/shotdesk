# -*- coding: utf-8 -*-
"""自動檢查：拿示範片段（灰人偶）跑真的小模型。沒下載檢查模型的電腦會跳過。"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import config  # noqa: E402
import core  # noqa: E402

MODELS = config.load().path("models", "check")
try:
    import cv2  # noqa: F401
    import torch  # noqa: F401
    import media
    from store import Store
    from check import Checker
    READY = bool(media.tool("ffmpeg")) and all(os.path.isfile(os.path.join(MODELS, n)) for n in ("face_detection_yunet_2026may.onnx", "human_segmentation_pphumanseg_2023mar.onnx", "syncnet_v2.model"))
except Exception:
    READY = False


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
