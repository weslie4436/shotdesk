# -*- coding: utf-8 -*-
"""換衣服只放開下巴以下：哪裡可以畫、哪裡不能動，畫完背景接不接得平。人是畫出來的，不放任何人的照片。"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import test_body as figure  # noqa: E402

READY = figure.READY
if READY:
    import cv2
    import numpy as np

    import body
    import dress
SIZE = (880, 1184)


def at(t, base):
    """身高 t 那一列，在畫布上是第幾列。照片的高等於畫布的高。"""
    return int((figure.FOOT - figure.TALL * t) * SIZE[1] / base)


def oval(im):
    """畫出來的那個人臉在哪裡，寫法跟 dress.face 一樣：(中間, 下巴, 半寬, 找到的臉)。"""
    x, chin, r, t = SIZE[0] / 2, at(.868, im.shape[0]), 44, np.linspace(0, 2 * np.pi, 36)
    return x, chin, r, (np.stack([x + r * np.sin(t), chin - 60 - 60 * np.cos(t + np.pi)], 1), chin - 30.0, 120.0, chin - 84.0, chin - 74.0)


@unittest.skipUnless(READY, "這台沒有 numpy、cv2")
class Dress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dress.load()

    def test_where_it_may_draw(self):
        """身體整個放開，外面再多留一圈；臉和旁邊的背景不能動。照片比畫布窄，兩邊補的是同一個背景。"""
        im = figure.front()
        got = dress.open_up(im, SIZE)
        base, mask, soft = got["base"], got["mask"][..., 0], got["soft"][..., 0]
        h = im.shape[0]
        self.assertEqual((base.shape, mask.shape), ((SIZE[1], SIZE[0], 3), (SIZE[1], SIZE[0])))
        k, w = SIZE[1] / h, im.shape[1] * SIZE[1] / h
        a = int((SIZE[0] - w) / 2)
        mid = cv2.resize(im, (round(w), SIZE[1]), interpolation=cv2.INTER_CUBIC)
        self.assertLess(np.abs(base[:, a + 60:a + round(w) - 60].astype(int) - mid[:, 60:-60]).mean(), 1.5, "中間要是原本的照片")
        for x in (10, SIZE[0] - 10):
            self.assertLess(np.abs(base[200:1000, x].astype(int).mean(0) - mid[200:1000, 12 if x < 99 else -12].mean(0)).max(), 5, "補的背景要跟旁邊一樣亮")
        x = SIZE[0] // 2
        self.assertEqual((int(mask[:at(.9, h)].max()), int(mask[at(.7, h), x]), int(mask[at(.3, h), x])), (0, 255, 255), "頭不能動，身體要放開")
        self.assertEqual((int(mask[at(.6, h), 20]), int(mask[at(.6, h), -20])), (0, 0), "旁邊的背景不能動")
        edge = np.flatnonzero(mask[at(.7, h)])
        arm = np.flatnonzero(np.abs(base[at(.7, h)].astype(int) - figure.ARM).sum(1) < 70)
        self.assertTrue(.04 * SIZE[1] < arm[0] - edge[0] < .09 * SIZE[1], (edge[0], arm[0], k))
        self.assertTrue((soft[mask == 0] == 0).all())
        self.assertIsNone(dress.open_up(figure.room(), SIZE), "照片上沒有人")

    def test_wide_skirt(self):
        """裙襬比腿寬很多：要照衣服圖上的寬度放開，不然裙子會被切掉。"""
        im, suit = figure.front(), figure.front()
        y = lambda t: int(figure.FOOT - figure.TALL * t)                                                   # noqa: E731
        cv2.fillPoly(suit, [np.array([(180, y(.5)), (340, y(.5)), (430, y(.2)), (90, y(.2))], np.int32)], figure.BODY)
        suit = suit[y(.87):]
        a, b = (dress.open_up(im, SIZE, s)["mask"][at(.22, im.shape[0]), :, 0] for s in (None, suit))
        self.assertGreater(int((b > 0).sum()), int((a > 0).sum()) + 150)
        self.assertEqual(int(dress.open_up(im, SIZE, suit)["mask"][:at(.9, im.shape[0])].max()), 0, "衣服圖再高也不能蓋到臉")
        self.assertIsNotNone(dress.open_up(im, SIZE, figure.room()), "衣服圖上認不出人，照身體放開就好")

    def test_face_outline(self):
        """認得出臉的話照臉的外圈留，下巴兩邊的舊領子要放開。"""
        im = figure.front()
        x, chin, r, found = oval(im)
        with mock.patch.object(dress, "face", return_value=found):
            mask = dress.open_up(im, SIZE)["mask"][..., 0]
        self.assertLess(int(mask[chin - 8, int(x)]), 90, "下巴不能動")
        self.assertGreater(int(mask[chin - 4, int(x + r * 1.6)]), 200, "下巴旁邊要放開")

    def test_old_clothes_painted_over(self):
        """換一整套：舊衣服先塗掉，不然舊衣服的長短會留下來。塗的是新衣服的顏色，沒有衣服圖才塗灰的。只寫一句的衣服還是那套，從原本那張開始。頭和背景都不動。"""
        im, green = figure.front(), (70, 160, 70)
        new = im.copy()
        new[np.abs(new.astype(int) - figure.BODY).sum(2) < 60] = green
        suit = new[int(figure.FOOT - figure.TALL * .87):]
        h, x = im.shape[0], SIZE[0] // 2
        got = {k: dress.open_up(im, SIZE, s, bare=b, strip="" if k == "一句" else "suit") for k, s, b in (("一句", None, True), ("整套", suit, True), ("只有字", None, True), ("側面", new, False))}
        for k, g in got.items():
            p = g["base"][at(.7, h), x].astype(int)
            near = {"舊的": np.abs(p - figure.BODY).max() < 25, "新的": np.abs(p - green).max() < 45, "灰的": np.ptp(p) < 6}
            self.assertEqual([n for n, v in near.items() if v], [{"一句": "舊的", "只有字": "灰的"}.get(k, "新的")], (k, p))
            self.assertTrue((g["base"][:at(.9, h)] == g["room"][:at(.9, h)]).all() and (g["base"][:, 20] == g["room"][:, 20]).all(), k)
        self.assertLess(np.abs(got["整套"]["room"][at(.7, h), x].astype(int) - figure.BODY).max(), 25, "蓋回去的那張還是原本的照片")

    def test_old_collar_is_gone(self):
        """脖子上的舊領子先塗成皮膚，不然畫完會留一塊印子。蓋回去的那張不動。"""
        im = figure.front()
        x, chin, r, found = oval(im)
        k, y = im.shape[0] / SIZE[1], chin + 14
        im[int((chin + 6) * k):int((chin + 26) * k), int((x - 22 - (SIZE[0] - im.shape[1] / k) / 2) * k):][:, :int(44 * k)] = 255
        with mock.patch.object(dress, "face", return_value=found):
            g = dress.open_up(im, SIZE, strip="suit")
        self.assertGreater(int(g["room"][y, int(x)].min()), 240)
        self.assertLess(np.abs(g["base"][y, int(x)].astype(int) - np.array(figure.SKIN) * .93).max(), 30, g["base"][y, int(x)])

    def test_shadow_is_not_the_body(self):
        """腳邊的影子不能變成身體，淺色衣服上的洞要補起來。"""
        im = figure.front()
        who = dress.body.cut(im)
        y, foot = int(figure.FOOT - figure.TALL * .7), figure.FOOT
        hurt, floor = who.copy(), im.copy()
        hurt[y - 20:y + 20, 240:280] = False
        floor[foot - 14:foot + 8, 330:460] = (floor[foot - 14:foot + 8, 330:460] * .8).astype(np.uint8)
        hurt[foot - 14:foot + 8, 330:460] = True
        out = dress.solid(floor, hurt, int(foot - figure.TALL * .45), int(foot - figure.TALL * .1))
        self.assertTrue(out[y - 18:y + 18, 242:278].all())
        self.assertFalse(out[foot - 10:foot + 4, 345:450].any())
        self.assertGreater((out & who).sum() / who.sum(), .98)

    def test_hats(self):
        """有帽子、頭飾的衣服：眉毛以上放開，眉毛到嘴巴整條不動，不然它會在臉旁邊多畫一隻耳朵。找不到臉就不要這樣畫。背面沒有臉，都放開。"""
        im = figure.front()
        x, chin, r, found = oval(im)
        with mock.patch.object(dress, "face", return_value=found):
            mask = dress.open_up(im, SIZE, keep="face")["mask"][..., 0]
        self.assertEqual((int(mask[chin - 60, int(x)]), *(int(mask[at(v, im.shape[0]), int(x)]) > 240 for v in (.995, .5))), (0, True, True))
        self.assertGreater(int((mask[:at(1.0, im.shape[0])] > 0).sum()), 1000, "帽子比頭高，上面要留位置")
        self.assertEqual(int(mask[int(chin - 70):int(chin - 44)].max()), 0, "耳朵、兩邊的頭髮照照片")
        with mock.patch.object(dress, "face", return_value=None):
            self.assertIsNone(dress.open_up(im, SIZE, keep="face"))
            self.assertEqual(int(dress.open_up(im, SIZE, keep="pose")["mask"][at(.92, im.shape[0]), int(x), 0]), 255)

    def test_face_the_wrong_way_up(self):
        """側面的臉偶爾會認反，嘴巴跑到眉毛上面。那就當作沒認到，下巴照身高估。"""
        import heads
        rows = {}

        class Eye:
            def __init__(self, models):
                pass

            def faces(self, im):
                return [0]

            def mesh(self, im, one):
                p = np.zeros((478, 3))
                for part, y in rows.items():
                    p[getattr(heads, part), 1] = y
                return p
        with mock.patch.object(heads, "Eye", Eye):
            rows.update(RING=70, BROW=40, EYES=50, LIPS=90)
            self.assertEqual(dress.face(None, "")[1::2], (90, 40))
            rows.update(BROW=90, LIPS=60)
            self.assertIsNone(dress.face(None, ""))

    def test_new_hat_goes_on(self):
        """要換的那套有帽子：衣服圖上帽子自己飄在身體上面，顏色要先擺到他頭上，跟頭一樣寬、壓在眉毛上面，不然常常畫成沒戴。蓋回去的那張不動。"""
        im, blue = figure.front(), (150, 60, 20)
        x, chin, r, found = oval(im)
        suit = figure.front(head=False)
        cut, gap = int(figure.FOOT - figure.TALL * .84), 60
        suit = np.vstack([figure.room()[:gap], suit[cut:]])                                                # 裁掉頭，上面留一條空的
        plain = suit.copy()
        cv2.ellipse(suit, (230, 34), (64, 22), 0, 180, 360, blue, -1)
        with mock.patch.object(dress, "face", return_value=found):
            on, off = (dress.open_up(im, SIZE, s, keep="face", strip="suit") for s in (suit, plain))
        high = lambda g: np.abs(g["base"][:int(chin)].astype(int) - blue).sum(2) < 90                       # noqa: E731
        y, c = np.nonzero(high(on))
        self.assertGreater(len(y), 1500, "帽子的顏色沒有擺上去")
        self.assertTrue(abs(c.mean() - x) < 8 and y.max() < chin - 60, (c.mean(), x, y.max(), chin))
        self.assertTrue(.8 < np.ptp(c) / (2 * r) < 1.7, np.ptp(c) / (2 * r))
        self.assertEqual(int(high(off).sum()), 0, "沒帽子的不能多出東西")
        self.assertTrue((on["room"] == off["room"]).all())
        self.assertGreater(int(on["mask"][y.min(), int(x), 0]), 200, "帽子那裡要放開")

    def test_old_hat_is_gone(self):
        """舊帽子要拿掉的：給模型看的那張、開始畫的那張、蓋回去的那張都不能有帽子，臉一格都不動。"""
        im = figure.front()
        x, chin, r, found = oval(im)
        plain, k = im.copy(), im.shape[0] / SIZE[1]
        cv2.ellipse(im, (im.shape[1] // 2, int((chin - 134) * k)), (int(70 * k), int(46 * k)), 0, 0, 360, (150, 60, 20), -1)
        blue = lambda p: int((np.abs(p.astype(int) - (150, 60, 20)).sum(2) < 40).sum())                     # noqa: E731
        with mock.patch.object(dress, "face", return_value=found):
            got = {s: dress.open_up(im, SIZE, keep="face", strip=s) for s in ("suit", "all")}
        self.assertGreater(blue(got["suit"]["room"]), 1000)
        self.assertNotIn("ref", got["suit"])
        g = got["all"]
        self.assertLess(max(blue(g[n]) for n in ("base", "room", "ref")), 10)
        self.assertLess(abs(g["ref"].shape[0] - (SIZE[1] - chin + 76)), 3, "給它看的只有眼睛以下：眉毛那裡壓著帽簷的影子，留著會畫成眼鏡框")
        self.assertLess(abs(g["ref"].shape[1] - im.shape[1] / k), 3, "給它看的那張不要補寬")
        same = slice(int(chin - 72), chin - 4), slice(int(x) - 20, int(x) + 20)
        self.assertTrue((g["room"][same] == got["suit"]["room"][same]).all())
        self.assertGreater(blue(im), blue(plain))

    def test_background_joined(self):
        """畫出來的背景暗一階：補回去，人的衣服留著新的。開始畫的那張塗過灰的也一樣。"""
        for strip in ("", "suit"):
            self.joined(figure.front(), strip)

    def joined(self, im, strip):
        got = dress.open_up(im, SIZE, strip=strip)
        base, soft = got["room"], got["soft"][..., 0]
        new = np.clip(base.astype(int) - 7, 0, 255).astype(np.uint8)                                      # 整塊暗一階，衣服換成綠的
        new[(np.abs(base.astype(int) - figure.BODY).sum(2) < 60)] = (70, 160, 70)
        t = soft[..., None] / 255
        new = (base * (1 - t) + new * t).round().astype(np.uint8)
        out = dress.flat(new, base, soft, got["base"])
        y, edge = at(.6, im.shape[0]), np.flatnonzero(soft[at(.6, im.shape[0])] > 250)
        spot = slice(edge[0] + 4, edge[0] + 24)
        self.assertGreater(np.abs(new[y, spot].astype(int) - base[y, spot]).mean(), 5)
        self.assertLess(np.abs(out[y, spot].astype(int) - base[y, spot]).mean(), 1.6)
        self.assertLess(np.abs(out[y, SIZE[0] // 2].astype(int) - (70, 160, 70)).max(), 12, "衣服還是新的那件")
        self.assertTrue((out[soft == 0] == new[soft == 0]).all())

    def test_two_ends(self):
        """主機叫另一個程式做：四張圖放好、檔名回得來；叫不動、照片上沒有人都是 None，圖不會壞掉。"""
        with tempfile.TemporaryDirectory() as d:
            pic, bare, suit = [os.path.join(d, x) for x in ("她.png", "空的.png", "衣服.png")]
            for p, im in ((pic, figure.front()), (bare, figure.room()), (suit, figure.front(head=False)[190:])):
                cv2.imencode(".png", im)[1].tofile(p)
            room = dress.area(pic, SIZE, d, suit)
            self.assertEqual({k: room[k] for k in ("base", "room", "mask", "soft")}, {k: "dress_%s.png" % k for k in ("base", "room", "mask", "soft")})
            self.assertTrue(.2 < room["share"] < .6, room["share"])
            new = os.path.join(d, "畫好.png")
            dark = np.clip(dress.read(os.path.join(d, room["base"])).astype(int) - 6, 0, 255).astype(np.uint8)
            dress.write(new, dark)
            self.assertTrue(dress.level([new], d, room))
            self.assertFalse((dress.read(new) == dark).all())
            self.assertIsNone(dress.area(bare, SIZE, d))
            own, had = dress.read(os.path.join(d, dress.wide(pic, SIZE, d))), dress.read(pic)              # 會自己改照片的模型：只補寬，人一格都不能動
            left = (own.shape[1] - had.shape[1]) // 2
            self.assertEqual((own.shape[0], round(own.shape[1] / own.shape[0], 2), left > 20), (had.shape[0], round(SIZE[0] / SIZE[1], 2), True))
            mid = slice(had.shape[1] // 4, had.shape[1] * 3 // 4)
            self.assertTrue((own[:, left:left + had.shape[1]][:, mid] == had[:, mid]).all())
            was = dress.read(new)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual((dress.area(os.path.join(d, "沒有這張.png"), SIZE, d), dress.wide(os.path.join(d, "沒有這張.png"), SIZE, d)), (None, None))
                with mock.patch.object(dress.subprocess, "run", side_effect=OSError("沒有這個程式")):
                    self.assertEqual((dress.area(pic, SIZE, d), dress.level([new], d, room)), (None, None))
            self.assertTrue((dress.read(new) == was).all())
            self.assertFalse([x for x in os.listdir(d) if x.endswith(".part")])

    def test_body_first_then_clothes(self):
        """推寬過的照片一樣認得出來，放開的地方跟著變寬。"""
        im = figure.front()
        fat = body.push(im, figure.who(figure.KIND["full"]))
        a, b = (int((dress.open_up(x, SIZE)["mask"][at(.55, im.shape[0]), :, 0] > 0).sum()) for x in (im, fat))
        self.assertGreater(b, a + 15)


if __name__ == "__main__":
    unittest.main()
