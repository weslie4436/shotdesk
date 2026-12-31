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

    def test_small_people_up_close(self):
        """人在畫面裡太小：換成他站的那一塊放大來畫，記下那一塊在整張的哪裡，畫完才貼得回去。夠大的、照構圖畫的不放大。"""
        bare = place()
        far = bare.copy()
        far.paste(grey(place()).crop((250, 170, 360, 500)).resize((44, 132)), (420, 330))                   # 站在右邊，靠近畫面邊
        a, b = self.put("a.jpg", far), self.put("b.jpg", bare)
        got = room.make(a, b, SIZE, self.at, None, 0.12)
        x, y, w, h = got["near"]
        self.assertTrue(0 <= x and 0 <= y and x + w <= SIZE[0] and y + h <= SIZE[1], got["near"])
        self.assertAlmostEqual(w / h, SIZE[0] / SIZE[1], delta=0.01, msg="形狀跟整張一樣，縮回去才不會變胖變瘦")
        at = lambda k: Image.open(os.path.join(self.at, got[k])).convert("RGB")                             # noqa: E731
        self.assertEqual({at(k).size for k in ("base", "room", "mask", "soft", "look", "whole")}, {SIZE})
        l, u, r, d = at("mask").convert("L").point(lambda v: 255 if v == 255 else 0).getbbox()
        self.assertGreater((d - u) / SIZE[1], 0.7, "人放大到佔七成高")
        small = Image.composite(at("look"), at("room"), at("soft").convert("L")).resize((w, h), Image.LANCZOS)
        whole = at("whole")
        whole.paste(small, (x, y), at("soft").convert("L").resize((w, h)))                                   # 引擎做的就是這一步
        want = ImageChops.difference(whole.resize((480, 864), Image.LANCZOS), far).convert("L")
        self.assertLess(sum(k * n for k, n in enumerate(want.histogram())) / (480 * 864), 4, "貼回去要跟站位圖一樣，人不能跑掉")
        for why, *more in (("夠大的整張畫", self.put("c.jpg", grey(bare)), None, 0.12), ("沒要求就不放大", a, None, 0), ("照構圖畫的", a, a, 0.12)):
            self.assertNotIn("near", room.make(more[0], b, SIZE, self.at, *more[1:]), why)

    def test_lines_instead_of_the_grey_figure(self):
        """給它看的那張不放灰色假人，放空的房間加骨架線：點畫在關節上，看不到的關節不畫，離線遠的地方跟空景一個點都不差。放大那一塊來畫的，線也要跟著到對的位置。"""
        bare = place()
        far = bare.copy()
        far.paste(grey(place()).crop((250, 170, 360, 500)).resize((44, 132)), (420, 330))
        for why, pic, neck, small in (("整張畫", grey(bare), (305 / 480, 262 / 864), 0), ("放大那一塊", far, (442 / 480, 367 / 864), 0.12)):
            wide = 0.09 if not small else 0.036
            bones = [None, neck, (neck[0] - wide, neck[1]), (neck[0] - wide, neck[1] + 0.1), None, (neck[0] + wide, neck[1])] + [None] * 12
            got = room.make(self.put("a.jpg", pic), self.put("b.jpg", bare), SIZE, self.at, None, small, None, [bones])
            look, there = (Image.open(os.path.join(self.at, got[k])).convert("RGB") for k in ("look", "room"))
            x, y, w, h = got.get("near") or (0, 0, *SIZE)
            self.assertEqual(bool(small), "near" in got, why)
            at = lambda q: (round((q[0] * SIZE[0] - x) * SIZE[0] / w), round((q[1] * SIZE[1] - y) * SIZE[1] / h))      # noqa: E731
            for k in (1, 2, 3, 5):
                self.assertLess(max(abs(a - b) for a, b in zip(look.getpixel(at(bones[k])), room.TINT[k])), 12, (why, k))
            change = ImageChops.difference(look, there).convert("L").point(lambda v: 255 if v > 3 else 0).getbbox()
            (l, u), (r, d) = at(bones[2]), at((bones[5][0], bones[3][1]))
            self.assertTrue(l - 12 < change[0] and u - 12 < change[1] and change[2] < r + 12 and change[3] < d + 12, (why, change, (l, u, r, d)))
        self.assertNotIn("look", room.make(self.put("a.jpg", grey(bare)), self.put("b.jpg", bare), SIZE, self.at), "站位圖沒帶關節的，照舊給它看灰色假人")

    def test_things_in_front_stay(self):
        """人前面的杯子不准動，不然會被多畫一個。站位圖上人擋在杯子前面的那幾點還是人的；別的地方跟沒講一樣。"""
        bare = place()
        a, b, look = self.put("a.jpg", grey(bare)), self.put("b.jpg", bare), {}
        for k, front in (("free", ()), ("held", [[340 / 480, 380 / 864, 385 / 480, 460 / 864]])):              # 人站在 250 到 360，杯子一半在他身上
            got = room.make(a, b, SIZE, self.at, front=front)
            look[k] = [Image.open(os.path.join(self.at, got[x])).convert("L") for x in ("mask", "soft")]
        at = lambda im, x, y: im.getpixel((round(x * 1.6), round(y * SIZE[1] / 864)))                          # noqa: E731
        for n, why in enumerate(("可以畫的地方", "蓋回去的邊")):
            free, held = look["free"][n], look["held"][n]
            self.assertGreater(at(free, 370, 420), 200, why)
            self.assertEqual((at(held, 370, 420), at(held, 350, 420)), (0, at(free, 350, 420)), why + "：杯子上是 0，他身上那一半照舊")
            change = ImageChops.difference(free, held).getbbox()
            self.assertTrue(change[0] >= round(355 * 1.6) and change[2] <= round(388 * 1.6) and change[1] >= round(376 * SIZE[1] / 864) and change[3] <= round(464 * SIZE[1] / 864), (why, change))

    def test_head_and_clothes_on_one_sheet(self):
        """一個人一張：左邊頭、右邊衣服，誰都不能疊到誰，衣服也不能被裁掉。"""
        for size in ((300, 800), (440, 860), (820, 700)):
            head, suit = self.put("head.png", Image.new("RGB", (260, 300), (200, 40, 40))), self.put("suit.png", Image.new("RGB", size, (40, 40, 200)))
            room.beside(head, suit)
            got = Image.open(head).convert("RGB")
            red, blue = (sum(1 for x in range(got.width) if got.getpixel((x, 40))[k] > 150) for k in (0, 2))
            self.assertEqual((got.height, blue), (1200, round(size[0] * 1200 / size[1])), size)
            self.assertEqual((red >= 400, got.getpixel((5, 1190))), (True, (40, 40, 200)), "頭底下空的地方跟衣服圖的底同一個顏色")

    def test_know_when_not_to(self):
        bare = place()
        self.assertIsNone(self.make(bare, bare), "沒有人")
        self.assertIsNone(self.make(grey(bare), ImageChops.offset(place(60).filter(ImageFilter.GaussianBlur(2)), 90, 200)), "換了燈光或機位，兩張對不上")


if __name__ == "__main__":
    unittest.main()
