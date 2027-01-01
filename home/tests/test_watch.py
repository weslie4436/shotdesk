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


def media_noise(r, n=240):
    """一大張糊糊的花紋，像真的背景：有大塊有小塊。"""
    from PIL import Image
    im = np.zeros((n, n), np.float32)
    for k, much in ((6, 60), (15, 40), (40, 25)):
        im += np.asarray(Image.fromarray(r.uniform(-1, 1, (k, k)).astype(np.float32), "F").resize((n, n), Image.BICUBIC)) * much
    return im + 120


class Eye:
    """假的副導：看圖就一張寫一行，不看圖就寫總結。"""

    def __init__(self, blind=False):
        self.blind, self.saw, self.told = blind, [], ""

    def __call__(self, system, user, warm=0.3, wait=600, images=None, most=1600):
        if images:
            if self.blind:
                raise urllib.error.HTTPError("http://127.0.0.1", 500, "no images", None, None)
            self.saw.append(len(images))
            return "\n".join(["%d.0 秒｜左邊的人右手往前推" % i for i in range(len(images))] + ["**連起來**｜左邊的人右手從口袋伸到對方肩膀"] * ("連起來" in system))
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

    def test_speaking_up_is_not_a_bang(self):
        """有人開口講話，聲音也是突然變大，不能算成打到、砸到。"""
        was = watch.hear
        self.addCleanup(setattr, watch, "hear", was)
        watch.hear = lambda models, x: [(3.0, 3.1, "你還給我")]
        d = watch.look(self.path, models="有裝耳朵")
        self.assertEqual(d["talk"], [(3.0, 3.1, "你還給我")])
        self.assertFalse(any(abs(t - 3.0) < 0.11 for t, _ in d["hits"]), d["hits"])
        watch.hear = lambda models, x: [(5.8, 6.4, "我沒有")]
        self.assertTrue(any(abs(t - 3.0) < 0.11 for t, _ in watch.look(self.path, models="有裝耳朵")["hits"]))

    def test_part_counts_from_its_own_start(self):
        d = watch.look(self.path, 4, 8)
        self.assertEqual([round(s["a"], 1) for s in d["shots"]], [0, 1.0])
        self.assertTrue(all(2.3 < t < 3.0 for t, _ in d["peaks"]), d["peaks"])
        with self.assertRaises(RuntimeError):
            watch.look(self.path, 30, 40)

    def test_looks_closest_around_the_heaviest_moment(self):
        g = watch.moments(watch.look(self.path))
        t = [x for _, l in g for x in l]
        self.assertLessEqual(len(t), 17)
        self.assertEqual(t, sorted(t))
        self.assertTrue(all(0 < len(l) < 5 for _, l in g))
        self.assertTrue(all(not one or not any(l[0] < c < l[-1] for c in (2, 5)) for one, l in g), g)      # 「同一個鏡頭」的那幾組不會跨過切點
        self.assertGreaterEqual(len([x for x in t if 6.0 < x < 7.6]), 3)
        self.assertTrue(any(x < 2 for x in t) and any(2 < x < 5 for x in t))      # 每個鏡頭都看得到

    def test_habits_come_from_the_numbers(self):
        """打架那種剪法：一換鏡頭就打到。停一下才打的，寫停多久。"""
        d = {"a": 0, "b": 7.2, "shots": [{"a": a, "b": b, "rig": "手持，會晃"} for a, b in ((0, 2.1), (2.1, 4.2), (4.2, 5.2), (5.2, 6.4), (6.4, 7.2))], "hits": [(4.3, 31), (5.3, 32), (6.5, 34)], "quiet": [], "still": [(5.6, 6.2)], "peaks": []}
        got = watch.habits(d)
        self.assertEqual([x[:9] for x in got], ["大約每 1.4 秒", "一換鏡頭就打到：切", "最重的那一下之前，"])
        self.assertTrue(got[2].endswith("先停住不動 0.6 秒"))
        d = {"a": 0, "b": 5, "shots": [{"a": 0, "b": 5, "rig": "固定"}], "hits": [(3.0, 30)], "quiet": [(1.0, 2.8), (3.2, 5)], "still": [], "peaks": []}
        self.assertEqual(watch.habits(d), ["一個鏡頭到底，不切。機器固定", "最重的那一下之前，先安靜 1.8 秒", "最重的那一下之後，整個安靜 1.8 秒"])
        self.assertEqual(watch.habits({**d, "hits": [], "quiet": []}), ["一個鏡頭到底，不切。機器固定"])

    def test_a_whole_film_gets_its_flavor(self):
        """整支的味道：前面慢後面快、平常多久才出事、最後留多久。"""
        edge = [0, 12, 25, 40, 44, 48, 52, 55, 58, 60]
        d = {"a": 0, "b": 66, "shots": [{"a": a, "b": b, "rig": "固定"} for a, b in zip(edge, edge[1:] + [66])], "hits": [(1.0, 15), (31.0, 30), (58.2, 25)], "quiet": [(33.0, 37.5), (62.0, 66.0)], "peaks": [(45.0, 3.0)], "still": [], "talk": [(5.0, 8.0, "你來了")]}
        self.assertEqual(watch.habits(d), ["前面慢、後面快：開頭平均 11.0 秒換一個鏡頭，最後平均 3.7 秒", "開場 31 秒都很平常，才有第一個大動作或很大聲", "中間整個安靜下來 4.5 秒（33 秒的時候），再繼續", "最後一句、最後一下都結束以後，還多留 6 秒才收"])
        self.assertEqual(watch.habits({**d, "shots": d["shots"][:1], "hits": [], "quiet": [], "peaks": []}), ["整支只有 1 個鏡頭，平均 66 秒才換一次", "最後一句、最後一下都結束以後，還多留 58 秒才收"])

    def test_a_whole_film_is_told_in_three_parts(self):
        """整支的節奏只寫開頭、中間、最後，交給寫戲的也是這三段。一格一格列會有幾十行，還只列得到前面。"""
        edge = [0, 12, 25, 40, 44, 48, 52, 55, 58, 60]
        d = {"a": 0, "b": 66, "len": 66, "shots": [{"a": a, "b": b, "rig": "固定"} for a, b in zip(edge, edge[1:] + [66])], "hits": [(1.0, 15), (31.0, 30), (58.2, 25)], "quiet": [(33.0, 37.5), (62.0, 66.0)], "peaks": [(45.0, 3.0)], "still": [], "talk": [(5.0, 8.0, "你來了")], "light": 120, "loud": True}
        seen = [(t, "左邊的人在畫面左邊，右手伸向地上的果子。") for t in range(2, 66, 5)]
        text = watch.put(d, "搶果子", "沒有台詞也看得懂", watch.numbers(d), watch.beats(d, seen), {"照著做": "每次快拿到就被別人撞開"})
        pace = [x for x in text.split("## 節奏")[1].split("## 寫")[0].splitlines() if x]
        self.assertEqual([x.split("。看到：")[0] for x in pace], ["- 0.0 秒：開頭這段 22 秒，2 個鏡頭，平均 11.0 秒一個；突然很大聲 1 次；講話佔 14%", "- 22.0 秒：中間這段 22 秒，2 個鏡頭，平均 11.0 秒一個；突然很大聲 1 次；最長安靜 4.5 秒；沒有人講話", "- 44.0 秒：最後這段 22 秒，6 個鏡頭，平均 3.7 秒一個；突然很大聲 1 次；最長安靜 4.0 秒；沒有人講話"])
        self.assertTrue(all(x.count("右手伸向") == 3 for x in pace))      # 每段挑三格，頭、中、尾
        c = craft.Card(text)
        self.assertEqual((c.whole, c.fast, c.sec), (True, False, 66.0))      # 平均 6.6 秒切一次，不用兩台輪流
        got = craft.Skill().brief({}, [c])
        self.assertIn("「搶果子」整支的味道", got)
        self.assertIn("最後這段 22 秒，6 個鏡頭", got)
        self.assertNotIn("第 1 個鏡頭", got)
        self.assertNotIn("畫面左邊", got)
        self.assertTrue(craft.Card(text.replace("平均 6.6 秒切一次", "平均 2.3 秒切一次")).fast)

    def test_black_titles_do_not_count(self):
        """真的跑過：預告片最後九秒是黑底的工作人員名單，量成「最後多留 9 秒才收」。暗的戲會動，不能一起跳掉。"""
        r = np.random.default_rng(5)
        g = r.integers(60, 220, (200, 24, 32), np.uint8)              # 50 秒，一秒 4 格
        card_ = np.full((24, 32), 12, np.uint8)
        card_[10:12, 8:24] = 240
        g[:8], g[-36:] = card_, card_
        self.assertEqual(watch.blank(g, 4), (8, 36))
        g[:8] = r.integers(0, 26, (8, 24, 32), np.uint8)              # 很暗，可是一直在動
        self.assertEqual(watch.blank(g, 4), (0, 36))
        self.assertEqual(watch.blank(np.full((200, 24, 32), 12, np.uint8), 4), (0, 0))      # 整支都黑的：不動它
        d = {"a": 1.9, "b": 46.5, "len": 55.3, "skip": [1.9, 8.8], "all": True, "shots": [{"a": 0, "b": 44.6, "rig": "固定"}], "hits": [], "quiet": [], "peaks": [], "still": [], "talk": [], "light": 120, "loud": False}
        text = watch.put(d, "搶果子", "好笑", watch.numbers(d), [], {"照著做": "1. 用手持鏡頭製造臨場感；快拿到的時候有人從旁邊撞進來；營造緊張的氛圍"})
        self.assertIn("看的是：整支，55 秒。片頭 2 秒、片尾 9 秒是黑底字幕，沒有算，下面的秒數從第 1.9 秒開始數。好笑", text)
        self.assertIn("開頭這段 15 秒", text)                         # 扣掉以後不到 45 秒，還是當整支看
        self.assertEqual([x for x in text.split("## 寫")[1].splitlines() if x][-2:], ["- 用手持鏡頭", "- 快拿到的時候有人從旁邊撞進來"])

    def test_a_whole_film_is_seen_from_start_to_end(self):
        """二十四個鏡頭、有長有短：中間不能有一大段沒看到。"""
        edge = [0, 11, 17, 37] + [39 + 2 * i for i in range(21)]
        d = {"a": 0, "b": 81, "shots": [{"a": a, "b": b, "rig": "固定"} for a, b in zip(edge, edge[1:] + [81])], "hits": [(4.1, 30)], "peaks": [(68.8, 3.0)]}
        g = watch.moments(d)
        t = [x for _, l in g for x in l]
        self.assertEqual(t, sorted(t))
        self.assertTrue(12 <= len(t) <= 16 and all(len(l) < 5 for _, l in g), g)
        self.assertLess(max(b - a for a, b in zip([0] + t, t + [81])), 8)
        self.assertTrue(all(not one or l[0] >= 17 and l[-1] <= 37 for one, l in g), g)

    def test_what_it_hears_is_in_traditional(self):
        self.assertEqual(watch.native("你憑什么？后面那几个干嘛？公里、皇后、茶几不要动，里面准备好了。"), "你憑什麼？後面那幾個幹嘛？公里、皇后、茶几不要動，裡面準備好了。")

    def test_four_lines_without_names(self):
        """三種真的跑到過的寫法：只寫第一行的名字、「照著做」分成好幾行、每行都有名字。"""
        want = {"這段在演": "甲推乙，乙撞到桌子。", "畫面": "機器手持，拍半身。", "為什麼有感覺": "推之前先停一秒。", "照著做": "手先進畫面；打到才看到臉"}
        for x in ("這段在演：甲推乙，乙撞到桌子。\n機器手持，拍半身。\n推之前先停一秒。\n手先進畫面；打到才看到臉",
                  "**這段在演**：甲推乙，乙撞到桌子。\n**畫面**：機器手持，拍半身。\n**為什麼有感覺**：推之前先停一秒。\n**照著做**：\n1. 手先進畫面\n2. 打到才看到臉",
                  "1. 這段在演：甲推乙，乙撞到桌子。\n2. 畫面：機器手持，拍半身。\n\n3. 為什麼有感覺：推之前先停一秒。\n4. 照著做：手先進畫面；打到才看到臉"):
            self.assertEqual(watch.four(x), want)
        self.assertEqual(watch.four("這段在演：甲推乙。"), {"這段在演": "甲推乙。"})

    def test_how_the_camera_moves(self):
        """機器怎麼動，看旁邊的背景。中間那個人一直站起來，不能算成機器在動。"""
        from PIL import Image
        wall = Image.fromarray(np.clip(media_noise(np.random.default_rng(4), 480), 0, 255).astype(np.uint8))

        def clip(sec, right=0, down=0, near=0, a=0, b=1):
            out, n = [], int(sec * 12)
            for i in range(n):
                u = min(1, max(0, (i / (n - 1) - a) / (b - a)))
                w = 144 / (1 + near * u)
                x, y = 240 + right * 144 * u - w / 2, 240 + down * 144 * u - w / 2
                im = np.array(wall.resize((96, 96), Image.BICUBIC, (x, y, x + w, y + w)))
                top = 60 - int(40 * i / n)
                im[top:top + 40, 34:62] = 20
                out.append(im)
            g = np.stack(out)
            return watch.rig(g, watch.moves(g, [])[1], 12)
        self.assertEqual(clip(4), "固定")
        self.assertEqual(clip(3, right=0.5), "往右")
        self.assertEqual(clip(3, down=-0.5), "往上抬")
        self.assertEqual(clip(6, near=0.2), "慢慢推近")
        self.assertRegex(clip(8, down=-0.3, a=0.5, b=0.65), r"^往上抬（4\.\d 到 [45]\.\d 秒）$")

    def test_cuts_in_the_middle_of_fast_action(self):
        """打鬥的時候整個畫面一直在變。會動的花紋快速橫移，中間真的換三次地方；有一格閃白。"""
        r, rows, at = np.random.default_rng(7), [], []
        for k in range(4):
            wall = np.asarray(media_noise(r), np.float32)
            at.append(len(rows))
            rows += [np.roll(wall, (i * 2, i * 7), (0, 1))[:96, :96] for i in range(30)]
        g = np.clip(np.stack(rows), 0, 255).astype(np.uint8)
        g[45] = 255
        self.assertEqual(watch.splits(g, 24), at[1:])

    def test_many_short_shots(self):
        """鏡頭比看得完的格子還多：平均挑，還是四格一組。整支很長的一樣。"""
        for n, each in ((40, 0.8), (90, 2.0), (1, 60.0), (3, 0.5)):
            d = {"a": 0, "b": n * each, "shots": [{"a": i * each, "b": (i + 1) * each} for i in range(n)], "peaks": [(n * each * 0.6, 9)], "hits": [(n * each * 0.3, 20)]}
            g = watch.moments(d)
            t = [x for _, l in g for x in l]
            self.assertTrue(n > 1 and n <= len(t) or 8 <= len(t) <= 18, (n, t))
            self.assertTrue(all(0 < len(l) < 5 for _, l in g) and t == sorted(t) and t[-1] < n * each, g)

    def test_card_is_one_the_writer_can_use(self):
        eye = Eye()
        text, d = watch.card(eye, self.path, "推一把: 那段", 2, 8, "要學它先停再推")
        self.assertIn("要學它先停再推", eye.told)
        self.assertEqual(eye.saw, [len(l) for _, l in watch.moments(d)])
        self.assertIn("秒：到 ", text)                           # 連起來是什麼動作
        c = craft.Card(text)
        self.assertEqual((c.title, c.words), ("推一把 那段", ["推一把 那段"]))
        self.assertEqual(c.write, ["- " + x for x in watch.habits(d) + ["推到的那一下切到近的"]])      # 它自己寫的秒數不收，秒數只用量的
        self.assertIn("影片的 2.0 到 8.0 秒", text)
        self.assertTrue(any("換鏡頭" in x for x in c.pace))
        with tempfile.TemporaryDirectory() as at:
            self.assertEqual(watch.save(at, text), "推一把 那段")
            s = craft.Skill(at)
            got = s.pick("F001跟F002在門口吵起來，照「推一把 那段」的感覺")
            self.assertEqual(got[1].title, "推一把 那段")           # 他直接講到名字的，排第一
            self.assertIn("推到的那一下切到近的", s.brief({}, got))
            self.assertIn("一個人右手從口袋伸到對方肩膀", s.brief({}, got))      # 一個鏡頭一行，不講左邊右邊
            self.assertIn("第 2 個鏡頭，", s.brief({}, got))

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
