# -*- coding: utf-8 -*-
"""首尾幀只畫人站的那一塊：找得到人站在哪、外面一個點都不動、對不上的時候知道不要用。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402

import room  # noqa: E402

SIZE = (768, 1376)


def place(seed=0):
    """一間假的房間：牆、地板、窗、桌子。"""
    im = Image.effect_noise((480, 864), 12).convert("RGB")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 480, 560), fill=(150 + seed, 140, 128))
    d.rectangle((60, 80, 220, 300), fill=(214, 220, 226))
    d.rectangle((0, 560, 480, 864), fill=(92, 84 + seed, 78))
    d.rectangle((20, 500, 470, 540), fill=(170, 124, 84))
    return im


def grey(im, x=250, wide=110):
    """灰模：白臉、灰衣服。衣服刻意跟牆差不多亮。"""
    im = im.copy()
    d = ImageDraw.Draw(im)
    d.ellipse((x + 25, 170, x + wide - 25, 250), fill=(222, 222, 222))
    d.rectangle((x, 250, x + wide, 499), fill=(112, 112, 112))
    d.rectangle((x + 20, 541, x + wide - 20, 800), fill=(44, 44, 44))
    return im


class RoomTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.at = os.path.join(self.tmp.name, "work", "input")

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, im):
        p = os.path.join(self.tmp.name, name)
        im.save(p, quality=90)
        return p

    def make(self, a, b):
        got = room.make(self.put("a.jpg", a), self.put("b.jpg", b), SIZE, self.at)
        return got and {k: Image.open(os.path.join(self.at, v)).convert("L" if k in ("mask", "soft") else "RGB") for k, v in got.items() if k != "share"}

    def test_only_where_people_stand(self):
        bare = place()
        got = self.make(grey(bare), bare)
        self.assertEqual({im.size for im in got.values()}, {SIZE})
        k = SIZE[1] / 864
        at = lambda im, x, y: im.getpixel((round(x * k), round(y * k)))
        for x, y in ((305, 210), (305, 400), (305, 700), (252, 400), (305, 520)):                          # 臉、身體、腿、身體的邊，還有中間那條桌子（人的手會放在上面）
            self.assertEqual(at(got["mask"], x, y), 255, (x, y))
        for x, y in ((140, 190), (60, 520), (440, 300), (60, 800), (450, 820)):                             # 窗、桌子另一頭、牆、地板
            self.assertEqual((at(got["mask"], x, y), at(got["soft"], x, y)), (0, 0), (x, y))
        ring = [at(got["mask"], 250 - 864 * x, 400) for x in (0.015, 0.033, 0.047, 0.075)]
        self.assertEqual(ring, [255, 240, 204, 0], "外面多留給頭髮和衣服，愈外圈愈晚放開，再出去就不准動")

    def test_base_is_the_room_plus_the_figure(self):
        bare = place()
        got = self.make(grey(bare), bare)
        out = ImageChops.multiply(ImageChops.difference(got["base"], got["room"]).convert("L"), ImageChops.invert(got["mask"]).point(lambda v: v // 255))
        self.assertLess(out.getextrema()[1], 2, "人以外的地方，要跟空景一個點都不差")
        self.assertIsNone(ImageChops.multiply(got["soft"], ImageChops.invert(got["mask"].point(lambda v: 255 if v else 0))).getbbox(), "蓋回去的邊不能超出可以畫的地方")
        self.assertGreater(got["soft"].getpixel((round(305 * 1.6), round(400 * 1.6))), 250, "人身上不能淡掉")

    def test_know_when_not_to(self):
        bare = place()
        self.assertIsNone(self.make(bare, bare), "沒有人")
        self.assertIsNone(self.make(grey(bare), ImageChops.offset(place(60).filter(ImageFilter.GaussianBlur(2)), 90, 200)), "換了燈光或機位，兩張對不上")


if __name__ == "__main__":
    unittest.main()
