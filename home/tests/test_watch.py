# -*- coding: utf-8 -*-
"""副導看影片：切點、大聲、安靜量得準不準（影片是現做的，答案知道），卡片寫戲的時候拿不拿得到。看圖的模型是假的。

python home/tests/test_watch.py
"""
import os
import sys
import tempfile
import unittest
import urllib.error
import wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import craft
import media
import watch

SUM = "這段在演：左邊的人推了右邊的人一把。\n**畫面**：全身，機器不動。\n為什麼有感覺：推之前停了一秒。\n照著做：出手前先停 1 秒；推到的那一下切到近的；切過去之後安靜 2 秒。"


def clip(folder):
    """8 秒：2 秒和 5 秒各切一次；第 3 個鏡頭有一塊東西在動；3.0 秒一聲很大聲，3.3 到 5.5 秒完全沒聲音。"""
    w, h, fps, path = 160, 120, 24, os.path.join(folder, "clip.mp4")
    r = np.random.default_rng(3)
    wall = [np.kron(r.integers(20, 235, (15, 20), np.uint8), np.ones((8, 8), np.uint8)) for _ in range(3)]
    rows = []
    for i in range(8 * fps):
        t = i / fps
        im = wall[0 if t < 2 else 1 if t < 5 else 2].copy()
        if 6.4 <= t < 6.8:
            x = int((t - 6.4) * 250)
            im[30:100, x:x + 40] = 255
        rows.append(im)
    sr = 16000
    x = r.standard_normal(8 * sr) * 0.02
    x[int(3.3 * sr):int(5.5 * sr)] = 0
    x[int(3.0 * sr):int(3.12 * sr)] = r.standard_normal(int(0.12 * sr)) * 0.5
    wav = os.path.join(folder, "a.wav")
    with wave.open(wav, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    raw = os.path.join(folder, "v.gray")
    with open(raw, "wb") as f:
        f.write(np.stack(rows).tobytes())
    media.ff("-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (w, h), "-r", fps, "-i", raw, "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", 18, "-c:a", "aac", "-shortest", path)
    return path


class Eye:
    """假的副導：看圖就一張寫一行，不看圖就寫總結。"""

    def __init__(self, blind=False):
        self.blind, self.saw, self.told = blind, [], ""

    def __call__(self, system, user, warm=0.3, wait=600, images=None, most=1600):
        if images:
            if self.blind:
                raise urllib.error.HTTPError("http://127.0.0.1", 500, "no images", None, None)
            self.saw.append(len(images))
            return "\n".join("%d.0 秒｜左邊的人右手往前推" % i for i in range(len(images)))
        self.told = user
        return SUM


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.box.cleanup)
        cls.path = clip(cls.box.name)

    def test_measures_what_is_there(self):
        d = watch.look(self.path)
        self.assertEqual([round(s["a"], 1) for s in d["shots"]], [0, 2.0, 5.0])
        self.assertEqual({s["rig"] for s in d["shots"]}, {"固定"})
        self.assertTrue(any(abs(t - 3.0) < 0.11 for t, _ in d["hits"]), d["hits"])
        self.assertTrue(any(abs(a - 3.3) < 0.2 and abs(b - 5.5) < 0.2 for a, b in d["quiet"]), d["quiet"])
        self.assertTrue(d["peaks"] and all(6.3 < t < 7.0 for t, _ in d["peaks"]), d["peaks"])

    def test_part_counts_from_its_own_start(self):
        d = watch.look(self.path, 4, 8)
        self.assertEqual([round(s["a"], 1) for s in d["shots"]], [0, 1.0])
        self.assertTrue(all(2.3 < t < 3.0 for t, _ in d["peaks"]), d["peaks"])
        with self.assertRaises(RuntimeError):
            watch.look(self.path, 30, 40)

    def test_looks_closest_around_the_heaviest_moment(self):
        t = watch.moments(watch.look(self.path))
        self.assertLessEqual(len(t), 14)
        self.assertGreaterEqual(len([x for x in t if 6.0 < x < 7.6]), 3)
        self.assertTrue(any(x < 2 for x in t) and any(2 < x < 5 for x in t))      # 每個鏡頭都看得到

    def test_card_is_one_the_writer_can_use(self):
        eye = Eye()
        text, d = watch.card(eye, self.path, "推一把: 那段", 2, 8, "要學它先停再推")
        self.assertIn("要學它先停再推", eye.told)
        self.assertEqual(sum(eye.saw), len(watch.moments(d)))
        c = craft.Card(text)
        self.assertEqual((c.title, c.words, len(c.write)), ("推一把 那段", ["推一把 那段"], 3))
        self.assertIn("影片的 2.0 到 8.0 秒", text)
        self.assertTrue(any("換鏡頭" in x for x in c.pace))
        with tempfile.TemporaryDirectory() as at:
            self.assertEqual(watch.save(at, text), "推一把 那段")
            s = craft.Skill(at)
            got = s.pick("F001跟F002在門口吵起來，照「推一把 那段」的感覺")
            self.assertEqual(got[1].title, "推一把 那段")           # 他直接講到名字的，排第一
            self.assertIn("推到的那一下切到近的", s.brief({}, got))
            self.assertIn("0.0 秒" if "0.0 秒" in text else "0.1 秒", s.brief({}, got))

    def test_model_that_cannot_see_says_so(self):
        text, _ = watch.card(Eye(blind=True), self.path, "那段")
        self.assertIn("看不懂圖片", text)
        self.assertNotIn("左邊的人推了", text)                   # 沒看到的不能寫得像看到了
        self.assertIn("切一次", text)

    def test_names_are_safe_to_save(self):
        for bad in ("../../x", "a/b\\c:d", "..", "", "# 標題\n"):
            self.assertRegex(watch.titled(bad), r'^[^\\/:*?"<>|#.]+$')

    def test_not_a_video(self):
        p = os.path.join(self.box.name, "x.mp4")
        with open(p, "wb") as f:
            f.write(b"hello")
        with self.assertRaises(RuntimeError):
            watch.look(p)


if __name__ == "__main__":
    unittest.main()
