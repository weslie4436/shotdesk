# -*- coding: utf-8 -*-
"""看臉、換回本人的臉。臉是用橢圓畫的，誰是誰看臉頰上那一點黑，不放任何人的照片。真的小模型要拿真的圖在那台電腦上試。"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import config  # noqa: E402
try:
    import numpy as np
    import heads
    READY = True
except ImportError:
    READY = False
try:
    import cv2
except ImportError:
    cv2 = None


def unit(*v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


class Fake:
    """假的眼睛：圖左上角那一點寫著這是哪一張，臉在哪、怎麼轉照 card 記的。左臉頰有黑點是甲，右臉頰有黑點是乙，兩邊都有是丙，都沒有就照 card 寫的。"""

    def __init__(self, limit=None):
        self.cv, self.limit, self.card = cv2, {**heads.LIMIT, **(limit or {})}, {}

    def draw(self, path, *faces, size=(400, 500), over=None):
        """faces：{box: (x, y, 寬, 高), mark: 甲、乙或丙, turn: 轉幾度, grin: 嘴角翹多少, eyes: 眼睛睜多大（平常是 1）, gap: 嘴巴開多大（占臉高幾成）, smile: 嘴角翹起來、嘴變寬, white: 眼白的顏色, brow: 眉毛的顏色, shine: 右臉頰的反光, seem: 沒有黑點時看起來像誰}"""
        k, im = len(self.card) + 1, np.full((size[1], size[0], 3), (128, 122, 118), np.uint8)
        for f in faces:
            x, y, w, h = f["box"]
            mid = (int(x + w / 2), int(y + h / 2))
            cv2.ellipse(im, (mid[0], int(y + h * 0.42)), (int(w * 0.72), int(h * 0.68)), 0, 0, 360, (34, 30, 28), -1)
            cv2.ellipse(im, mid, (w // 2, h // 2), 0, 0, 360, f.get("skin", (165, 190, 225)), -1)
            for s in (-1, 1):
                at = (int(mid[0] + s * w * 0.2), int(y + h * 0.42))
                cv2.ellipse(im, at, (int(w * 0.09), int(h * 0.035)), 0, 0, 360, f.get("white", (40, 40, 45)), -1)
                cv2.circle(im, at, int(h * 0.03), (40, 40, 45), -1)
            cv2.ellipse(im, (mid[0], int(y + h * 0.76)), (int(w * 0.17), int(h * 0.04)), 0, 0, 360, (110, 110, 200), -1)
            for s in (-1, 1) if f.get("brow") else ():
                cv2.ellipse(im, (int(mid[0] + s * w * 0.21), int(y + h * 0.34)), (int(w * 0.1), int(h * 0.02)), 0, 0, 360, f["brow"], -1)
            if f.get("shine"):
                cv2.circle(im, (int(mid[0] + w * 0.25), int(y + h * 0.62)), int(w * 0.08), f["shine"], -1)
            if f.get("hat"):                                   # 壓到眉毛上面的帽子，或瀏海：看顏色多深
                cv2.rectangle(im, (int(x - w * 0.1), int(y - h * 0.3)), (int(x + w * 1.1), int(y + h * 0.31)), f["hat"], -1)
            for s in {"甲": (-1,), "乙": (1,), "丙": (-1, 1)}.get(f.get("mark"), ()):
                cv2.circle(im, (int(mid[0] + s * w * 0.25), int(y + h * 0.62)), int(w * 0.07), (30, 30, 34), -1)
        if over:
            cv2.rectangle(im, *over, (60, 200, 60), -1)
        im[0, 0], im[0, -1] = (k, 0, 0), (k, 1, 0)
        self.card[k] = faces
        heads.write(path, im)
        return path

    def those(self, im):
        """這張圖上的臉。左右翻過來的圖，右上角那一點會跑到左上角。"""
        got = self.card[int(im[0, 0, 0])]
        return [{**c, "box": (im.shape[1] - c["box"][0] - c["box"][2], *c["box"][1:]), "turn": -c.get("turn", 0), **c.get("back", {})} for c in got] if im[0, 0, 1] else got

    def faces(self, im):
        out = np.zeros((len(self.those(im)), 15), np.float32)
        for r, f in zip(out, self.those(im)):
            r[:4] = f["box"]
        return out[np.argsort(-out[:, 2] * out[:, 3])]

    def of(self, im, f):
        return next(c for c in self.those(im) if c["box"][0] == int(round(float(f[0]))))

    def code(self, im, f):
        x, y, w, h = [float(v) for v in f[:4]]
        dark = [im[int(y + h * 0.62), int(x + w / 2 + s * w * 0.25)].mean() < 90 for s in (-1, 1)]
        return unit(*dark, 0) if any(dark) else unit(*self.of(im, f).get("seem", (0, 0, 1)))

    def mesh(self, im, f):
        c, (x, y, w, h) = self.of(im, f), [float(v) for v in f[:4]]
        p = np.zeros((478, 3))
        p[:, :2] = x + w / 2, y + h / 2

        def loop(ids, at, rx, ry, start=np.pi, way=-1, bend=0.0):
            for k, i in enumerate(ids):
                t = start + way * 2 * np.pi * k / len(ids)
                p[i, :2] = x + w * (at[0] + rx * np.cos(t)), y + h * (at[1] - ry * np.sin(t) - bend * abs(np.cos(t)) ** 2)
        loop(heads.RING, (0.5, 0.5), 0.5, 0.5, np.pi / 2)
        loop(heads.EYES[:16], (0.3, 0.42), 0.09, 0.035 * c.get("eyes", 1), np.pi, 1)
        loop(heads.EYES[16:], (0.7, 0.42), 0.09, 0.035 * c.get("eyes", 1), 0)
        loop(heads.LIPS, (0.5, 0.76), 0.2 if c.get("smile") else 0.17, 0.04, np.pi, 1, c.get("grin", 0) + c.get("smile", 0))
        for k, i in enumerate(heads.NOSE):
            p[i, :2] = x + w * (0.5 + 0.06 * (k % 3 - 1)), y + h * (0.45 + 0.012 * k)
        for k, i in enumerate(heads.BROW):
            p[i, :2] = x + w * ((0.18 if k < 10 else 0.6) + 0.022 * (k % 10)), y + h * 0.34
        p[468, :2], p[473, :2] = (x + w * 0.3, y + h * 0.42), (x + w * 0.7, y + h * 0.42)
        p[13, :2], p[14, :2] = ((x + w * 0.5, y + h * (0.76 + s * c.get("gap", 0) / 2)) for s in (-1, 1))
        p[:, 2] = -(p[:, 0] - x - w / 2) * np.tan(np.radians(c.get("turn", 0)))
        return p

    def like(self, code, codes):
        return float(np.mean([code @ c for c in codes]))


@unittest.skipUnless(READY and cv2, "這台的 Python 沒有 cv2")
class Back(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.eye = Fake()

    def tearDown(self):
        self.tmp.cleanup()

    def at(self, name):
        return os.path.join(self.tmp.name, name)

    def person(self, name, **pics):
        """pics：哪張 → 那張臉怎麼畫"""
        return heads.Person(self.eye, {"id": name, "img": {k: self.eye.draw(self.at("%s_%s.png" % (name, k)), {"box": (150, 170, 220, 280), "mark": name, **f}, size=f.pop("size", (520, 640))) for k, f in pics.items()}})

    def test_puts_his_own_face_back(self):
        a = self.person("甲", face_front={}, face_3q={"turn": -30})
        pic = self.eye.draw(self.at("出圖 1.png"), {"box": (150, 120, 100, 124), "seem": (0.5, 0, 0.8)})
        got = heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])
        self.assertAlmostEqual(got["like"]["甲"], 0.53, 2)
        self.assertGreater(got["now"]["甲"], 0.99, "黑點跟著回來了")
        was, new = heads.read(pic), heads.read(self.at("好.png"))
        self.assertEqual(was.shape, new.shape)
        far = np.ones(was.shape[:2], bool)
        far[120 - 90:244 + 90, 150 - 90:250 + 90] = False
        self.assertTrue((was[far] == new[far]).all(), "頭以外的地方一點都不能動")
        self.assertLess(np.abs(new[170:180, 195:205].astype(int) - was[170:180, 195:205]).mean(), 12, "膚色跟著機器那張")

    def test_only_the_head(self):
        """認臉的近照裁到只剩頭：衣服不能入鏡，頭髮不能切到。認不出臉的整張不動。"""
        near, cloth = {"box": (150, 170, 220, 280)}, (90, 30, 110)                      # 下巴在 450
        pic = self.eye.draw(self.at("近照.png"), near, size=(520, 900))
        im = heads.read(pic)
        im[480:] = cloth
        heads.write(pic, im)
        self.assertTrue(heads.alone(self.eye, {"pic": pic}, []))
        got = heads.read(pic)
        self.assertFalse((got == cloth).all(2).any(), "衣服還在")
        hair = lambda x: int((x == (34, 30, 28)).all(2).sum())                              # noqa: E731
        self.assertGreaterEqual(hair(got), hair(im[:450]), "下巴以上的頭髮少了")
        self.assertGreater(got.shape[0], 280 * 1.4)
        bare = self.eye.draw(self.at("沒有臉.png"), size=(300, 400))
        was = heads.read(bare)
        self.assertFalse(heads.alone(self.eye, {"pic": bare}, []))
        self.assertTrue((heads.read(bare) == was).all())

    def test_skin_follows_the_light_there(self):
        a = self.person("甲", face_front={})
        pic = self.eye.draw(self.at("暗.png"), {"box": (150, 120, 100, 124), "skin": (70, 92, 120)})
        self.assertTrue(heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])["now"])
        new = heads.read(self.at("好.png")).astype(int)
        for y, x in ((178, 200), (240, 200), (200, 235)):          # 鼻子上面、下巴、右臉頰
            self.assertLess(np.abs(new[y - 3:y + 3, x - 3:x + 3].mean((0, 1)) - (70, 92, 120)).max(), 10, "棚裡很暗，臉不能是亮的")

    def test_white_stays_white(self):
        """暖光拍的照片貼進白光的棚裡：皮膚變成棚裡的膚色，反光和眼白還是白的，不能發藍。反過來，棚裡是黃光，那張圖的眼白是黃的，反光就要跟著黃。"""
        clean, yellow = (225, 227, 229), (170, 212, 232)
        for name, shot, skin, white, low, high in (("白光的棚", (105, 160, 225), (178, 186, 204), clean, -14, 8), ("黃光的棚", (178, 186, 204), (105, 160, 215), yellow, -90, -30)):
            with self.subTest(name):
                a = self.person("甲", face_front={"skin": shot, "white": clean, "shine": clean})
                pic = self.eye.draw(self.at(name + ".png"), {"box": (150, 120, 100, 124), "skin": skin, "white": white})
                self.assertTrue(heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])["now"])
                new = heads.read(self.at("好.png")).astype(int)
                at = lambda y, x: new[y - 2:y + 3, x - 2:x + 3].mean((0, 1))
                self.assertLess(np.abs(at(184, 200) - skin).max(), 14, "皮膚跟著機器那張")
                blue = at(197, 225)[0] - at(197, 225)[2]
                self.assertTrue(low < blue < high, "藍減紅 %d" % blue)

    def test_brow_is_not_hair(self):
        """貼進比較亮的圖裡，眉毛還是咖啡色，跟皮膚差多少也一樣。以前當成頭髮，跟著那張圖的頭髮變黑、去色，臉上多一條黑的。"""
        a = self.person("甲", face_front={"skin": (120, 150, 190), "brow": (40, 62, 88)})
        pic = self.eye.draw(self.at("出圖.png"), {"box": (150, 120, 100, 124), "seem": (0.5, 0, 0.8), "skin": (185, 200, 225), "brow": (30, 30, 30)})
        self.assertIn("甲", heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])["now"])
        got = heads.read(self.at("好.png")).astype(float)
        for x in (179, 221):
            brow, skin = got[161:164, x - 3:x + 4].mean((0, 1)), got[178:184, 180:190].mean((0, 1))
            self.assertGreater(brow[2] - brow[0], 20, "還是咖啡色：%s" % brow)
            self.assertAlmostEqual(brow.mean() / skin.mean(), 63.3 / 153.3, delta=0.1, msg="深淺跟核准的照片差不多")

    def test_leaves_it_alone(self):
        front = {"face_front": {}}
        for why, seem, box, a in (("", (1, 0, 0.5), (150, 120, 100, 124), self.person("甲", **front)),                       # 已經夠像
                                  ("沒有這個角度的核准照片", (0, 0, 1), (150, 120, 100, 124), self.person("甲", face_3q={"turn": 35})),
                                  ("角度有，但沒有這個表情的核准照片", (0, 0, 1), (150, 120, 100, 124), self.person("甲", face_front={"grin": 0.09})),
                                  ("臉太大，核准的照片放大會糊", (0, 0, 1), (20, 20, 350, 440), self.person("甲", **front)),
                                  ("沒有核准的照片", (0, 0, 1), (150, 120, 100, 124), self.person("甲", face_front={"box": (150, 430, 220, 280)}))):      # 下巴被裁掉的
            with self.subTest(why):
                pic = self.eye.draw(self.at("x.png"), {"box": box, "seem": seem})
                got = heads.one(self.eye, {"pic": pic, "to": self.at("不該有.png")}, [a])
                self.assertEqual((got["now"], got["why"]), ({}, {"甲": why} if why else {}))
                self.assertFalse(os.path.exists(self.at("不該有.png")))
        pic = self.eye.draw(self.at("手.png"), {"box": (150, 120, 100, 124)}, over=((150, 185), (250, 260)))
        self.assertEqual(heads.one(self.eye, {"pic": pic, "to": self.at("不該有.png")}, [self.person("甲", **front)])["why"], {"甲": "臉前面有東西擋住"})

    def test_same_mood(self):
        a = self.person("甲", expr_2={"grin": 0.05}, face_front={"turn": 9})
        pic = heads.read(self.eye.draw(self.at("x.png"), {"box": (150, 120, 100, 124)}))
        self.assertEqual(heads.pick(self.eye, self.eye.mesh(pic, self.eye.faces(pic)[0]), a)[0], "face_front", "抿著嘴的不要貼成在笑的，差幾度沒關係")

    def test_other_side(self):
        """核准的半側臉只朝一邊：頭轉到另一邊，就把那張左右翻過來貼。有原本的可以用，就不用翻過來的。"""
        a = self.person("丙", face_front={}, face_3q={"turn": -30})
        for turn, want in ((30, "face_3q~"), (-30, "face_3q"), (6, "face_front")):
            with self.subTest(turn=turn):
                pic = self.eye.draw(self.at("x.png"), {"box": (150, 120, 100, 124), "turn": turn})
                im = heads.read(pic)
                self.assertEqual(heads.pick(self.eye, self.eye.mesh(im, self.eye.faces(im)[0]), a)[0], want)
                self.assertGreater(heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a])["now"]["丙"], 0.99, "翻過來還是他")
        b = self.person("甲", face_front={"turn": -5, "gap": 0.032, "back": {"gap": 0.029}})                    # 真的發生過：正面剛好沒過（3.2），翻過來剛好過（2.9），結果痣跑到另一邊
        for turn, want in ((0, "face_front"), (8, heads.BASE[0]), (12, "face_front~")):
            im = heads.read(self.eye.draw(self.at("x.png"), {"box": (150, 120, 100, 124), "turn": turn}))
            got = heads.pick(self.eye, self.eye.mesh(im, self.eye.faces(im)[0]), b)
            self.assertEqual(got if isinstance(got, str) else got[0], want, "頭轉到沒有照片的那一邊才用翻過來的")

    def test_calm(self):
        """定裝照不是在演戲：嘴巴開著的，照樣換成核准那張閉著嘴的臉，也不算表情變了。平常的戲不行；在笑的還是不貼。"""
        a, to = self.person("甲", face_front={}), self.at("好.png")
        for gap, smile, calm, why in ((0.05, 0, True, None), (0.05, 0, False, heads.BASE[1]), (0.07, 0, True, heads.BASE[1]), (0, 0.06, True, heads.BASE[1])):
            pic = self.eye.draw(self.at("x.png"), {"box": (150, 120, 100, 124), "seem": (0.5, 0, 0.8), "gap": gap, "smile": smile})
            got = heads.one(self.eye, {"pic": pic, "to": to, "calm": calm}, [a])
            self.assertEqual((got["why"], os.path.exists(to)), ({"甲": why} if why else {}, not why), (gap, smile, calm))
            if not why:
                os.remove(to)
        pic, same = self.eye.draw(self.at("x.png"), {"box": (150, 120, 100, 124), "seem": (0.5, 0, 0.8)}), {"turn": 0, "tilt": 0, "look": 0.5, "smile": False}
        for calm, want in ((True, ("closed", [])), (False, ("open", ["甲"]))):
            with mock.patch.object(heads, "pose", side_effect=[{**same, "lips": "open"}, {**same, "lips": "closed"}]):      # 貼之前、貼之後
                got = heads.one(self.eye, {"pic": pic, "to": to, "calm": calm}, [a])
            self.assertEqual((got["from"]["甲"]["lips"], got["moved"]), want, "嘴巴跟著照片，後面修順的時候也照這個")

    def test_hat(self):
        """核准的照片戴著帽子、這張沒戴（或反過來）：不貼，帽簷會一起貼到額頭上；也不照著重畫，帽子會長回來。兩張都戴、有別張沒戴的可以用，就照貼。瀏海不算帽子。"""
        cap, fringe, box = (70, 45, 36), (92, 84, 80), {"box": (150, 120, 100, 124), "seem": (0.5, 0, 0.8)}
        for photos, now, used in (({"face_front": cap}, None, ""), ({"face_front": None}, cap, ""), ({"face_front": cap}, cap, "face_front"), ({"face_front": cap, "anchor_face": None}, None, "anchor_face"),
                                  ({"face_front": fringe}, None, "face_front"), ({"face_front": None}, fringe, "face_front")):
            a, to = self.person("甲", **{k: {"hat": v} for k, v in photos.items()}), self.at("好.png")
            pic = self.eye.draw(self.at("x.png"), {**box, "hat": now})
            got = heads.one(self.eye, {"pic": pic, "to": to}, [a])
            self.assertEqual((got["why"], [x["pic"] for x in got["from"].values()], os.path.exists(to)), ({}, [used], True) if used else ({"甲": heads.CAP}, [], False), (photos, now))
            cut = heads.carve(self.eye, {"pic": pic, "cut": self.at("裁"), "ids": {"甲": heads.BASE[0]}, "from": {}}, [a])
            self.assertEqual(len(cut), 1 if used else 0, "戴著帽子的照片，也不能拿去給模型照著畫")
            if used:
                os.remove(to)
        self.assertEqual(len(cut[0]["refs"]), 1)
        self.assertNotIn(heads.CAP, heads.AGAIN)
        side = heads.bare(cv2, heads.read(pic), self.eye.mesh(heads.read(pic), self.eye.faces(heads.read(pic))[0]) * (1, 1, 0) + np.outer(np.arange(478) == 33, (0, 0, 90)))
        self.assertIsNone(side, "轉到側面，看不準就不判斷")

    def test_head_out_and_back(self):
        """沒有合的照片：頭裁出來放大，畫好再縮回去。比原本像才留，頭以外的地方不能動。"""
        a, b = self.person("甲", face_front={"turn": 40}, face_3q={"turn": 60}), self.person("乙", face_front={})
        pic = self.eye.draw(self.at("x.png"), {"box": (60, 150, 90, 112), "seem": (0.5, 0.1, 0.8)}, {"box": (260, 130, 100, 124), "seem": (0.1, 0.5, 0.8)}, size=(420, 760))
        got = heads.carve(self.eye, {"pic": pic, "cut": self.at("裁"), "ids": {"甲": "貼了也沒有比較像"}, "from": {}}, [a, b])
        self.assertEqual([(h["id"], h["turn"], len(h["refs"])) for h in got], [("甲", 0, 2)])
        h = got[0]
        x, y, k = h["box"]
        s = heads.HEAD / k
        self.assertTrue(0 <= x and 0 <= y and x + s <= 420, "靠邊的頭往裡面挪，不補假的邊")
        base, mask, soft = (heads.read(h[k]) for k in ("base", "mask", "soft"))
        self.assertEqual({im.shape for im in (base, mask, soft)}, {(heads.HEAD, heads.HEAD, 3)})
        to = lambda px, py: (int((px - x) * k), int((py - y) * k))
        mid, far = to(105, 206), to(x + 3, y + s - 4)
        self.assertEqual([mask[mid[::-1]][0], mask[far[::-1]][0], soft[mid[::-1]][0], soft[far[::-1]][0]], [255, 0, 255, 0], "只放開頭那一圈")
        self.assertEqual(sorted(set(np.unique(mask).tolist())), [0, 204, 240, 255], "愈外面愈晚放開")
        for dot, worth in ((None, False), (to(60 + 90 * 0.25, 150 + 112 * 0.62), True)):                      # 畫得更不像的、畫對的（左臉頰有黑點）
            new = base.copy()
            if dot:
                cv2.circle(new, dot, int(90 * 0.07 * k), (30, 30, 34), -1)
            heads.write(h["new"], new)
            to_ = self.at("好%d.png" % worth)
            res = heads.settle(self.eye, {"pic": pic, "to": to_, "put": [h]}, [a, b])
            self.assertEqual((sorted(res["now"]), res["drawn"], res["moved"], os.path.exists(to_)), (["甲"], ["甲"], [], True) if worth else ([], [], [], False))
        self.assertGreater(res["now"]["甲"], 0.99)
        was, new = heads.read(pic).astype(int), heads.read(to_).astype(int)
        diff = np.abs(was - new).max(2)
        self.assertEqual(diff[:, 220:].max(), 0, "旁邊那個人一點都不能動")
        self.assertEqual(diff[400:].max(), 0)

    def test_close_up_keeps_its_size(self):
        """特寫的臉已經很大：整張照原來的大小重畫，不縮小再放大，頭以外的地方還是不動。"""
        a = self.person("甲", face_front={"turn": 40})
        pic = self.eye.draw(self.at("特寫.png"), {"box": (110, 200, 200, 250), "seem": (0.5, 0.1, 0.8)}, size=(420, 760))
        h = heads.carve(self.eye, {"pic": pic, "cut": self.at("裁"), "ids": {"甲": "貼了也沒有比較像"}, "from": {}}, [a])[0]
        base = heads.read(h["base"])
        self.assertEqual((h["box"], h["size"], np.abs(base.astype(int) - heads.read(pic)).max()), ([0, 0, 1], [420, 760], 0))
        cv2.circle(base, (int(110 + 200 * 0.25), int(200 + 250 * 0.62)), 14, (30, 30, 34), -1)
        base[700:] = 0                                                         # 模型連衣服都動了
        heads.write(h["new"], base)
        self.assertEqual(sorted(heads.settle(self.eye, {"pic": pic, "to": self.at("好.png"), "put": [h]}, [a])["now"]), ["甲"])
        diff = np.abs(heads.read(pic).astype(int) - heads.read(self.at("好.png")).astype(int)).max(2)
        self.assertTrue(diff[340:370, 145:175].max() > 80 and diff[700:].max() == 0)

    def after_paste(self, **was):
        """貼好的一張圖，還有裁出來的那顆頭。was 是貼之前頭朝哪、眼睛看哪。"""
        a = self.person("甲", face_front={}, anchor_face={}, face_3q={"turn": 40})
        pic = self.eye.draw(self.at("貼好.png"), {"box": (160, 150, 90, 112), "mark": "甲", "seem": (0.5, 0.1, 0.8)}, size=(520, 760))
        was = {"pic": "face_front", "turn": 0, "tilt": 0, "look": 0.5, "lips": "closed", "smile": False, **was}
        h = heads.carve(self.eye, {"pic": pic, "cut": self.at("裁"), "ids": {}, "from": {"甲": was}}, [a])[0]
        self.assertEqual((h["id"], h["from"], h["used"]), ("甲", "face_front", "face_front"))

        def settle(name, new, **after):
            heads.write(h["new"], new)
            now = heads.pose(self.eye.mesh(heads.read(pic), self.eye.faces(heads.read(pic))[0]))
            with mock.patch.object(heads, "pose", side_effect=lambda p, k=iter(({**now, **after}, now)): next(k)):                   # 先問修完的，再問修之前的
                got = heads.settle(self.eye, {"pic": pic, "to": self.at(name), "put": [h]}, [a])
            self.assertEqual(bool(got["now"]), os.path.exists(self.at(name)))
            return got
        return h, heads.read(h["base"]), settle

    def test_smooth_after_paste(self):
        """貼好照片，眼神也沒變：輕輕修一遍，一樣像才留。變得不像、或眼神跑掉，就用貼好的那張，不能愈修愈糟。"""
        h, base, settle = self.after_paste()
        self.assertTrue(h["light"])
        none = {"now": {}, "drawn": [], "smooth": [], "moved": []}
        self.assertEqual(settle("好.png", base), {**none, "now": {"甲": 1.0}, "smooth": ["甲"]})
        gone, (x, y, k) = base.copy(), h["box"]
        cv2.circle(gone, (int((160 + 90 * 0.25 - x) * k), int((150 + 112 * 0.62 - y) * k)), int(90 * 0.1 * k), (165, 190, 225), -1)
        self.assertEqual(settle("差.png", gone), none, "修完不像了")
        self.assertEqual(settle("歪.png", base, look=0.2), none, "眼神跑掉")

    def test_skin_not_redder(self):
        """重畫過的皮膚會偏紅，要拉回原本的色調。頭髮、背景不能跟著被染。"""
        h, base, settle = self.after_paste()
        red = base.astype(int)
        red[(base > 150).all(2) & (base[..., 2] > 205)] += (-14, -8, 12)                          # 只有皮膚變紅
        self.assertEqual(settle("紅.png", red.clip(0, 255).astype(np.uint8))["smooth"], ["甲"])
        was, now = (heads.read(self.at(n)).astype(int) for n in ("貼好.png", "紅.png"))
        for name, at in (("皮膚", (205, 215)), ("頭髮", (205, 146)), ("背景", (140, 120))):
            self.assertLessEqual(np.abs(was[at[1], at[0]] - now[at[1], at[0]]).max(), 4, name)
        # 頭旁邊的牆暗了一階：也拉回來，不然看得出一圈印子。重畫範圍以外一個點都不動
        self.assertEqual(settle("暗.png", (base.astype(int) - 9).clip(0, 255).astype(np.uint8))["smooth"], ["甲"])
        now = heads.read(self.at("暗.png")).astype(int)
        self.assertLessEqual(np.abs(was[100:300, 118:140] - now[100:300, 118:140]).max(), 3)
        x, y, k = h["box"]
        far = np.ones(was.shape[:2], bool)
        far[int(y):int(y + 1024 / k) + 1, int(x):int(x + 1024 / k) + 1] = False
        self.assertTrue((was[far] == now[far]).all())

    def test_eyes_pulled_back_after_paste(self):
        """核准的照片看著鏡頭，貼上去戲就變了：貼好的當底，照貼之前的眼神重畫。眼神有拉回來才留。"""
        h, base, settle = self.after_paste(look=0.25, lips="parted", smile=True)
        self.assertEqual((h["light"], h["look"], h["lips"], h["smile"]), (False, 0.25, "parted", True), "要講的是貼之前的樣子")
        self.assertEqual({k: v for k, v in settle("好.png", base, look=0.3, smile=True).items() if k != "now"}, {"drawn": ["甲"], "smooth": [], "moved": []})
        self.assertEqual(settle("近一點.png", base, look=0.42, smile=True)["moved"], ["甲"], "近了一點，還是看得出不一樣，要講")
        self.assertEqual(settle("沒動.png", base)["now"], {}, "還是看著鏡頭，就用貼好的那張")
        # 眼神沒變，可是原本抿著的嘴，貼完張開了：一樣要重畫，閉回去才留
        h, base, settle = self.after_paste(lips="open")
        self.assertEqual((h["light"], h["lips"]), (False, "open"))
        self.assertEqual({k: v for k, v in settle("張開.png", base, lips="open").items() if k != "now"}, {"drawn": ["甲"], "smooth": [], "moved": []})
        self.assertEqual(settle("還是閉著.png", base)["now"], {})
        self.assertTrue(self.after_paste(lips="parted")[0]["light"], "抿著和微張差不多，不用重畫")

    def test_picks_the_same_expression(self):
        """平常的臉，不能挑到嚇一跳的、張著嘴的、在笑的那張來貼：角度再合，戲也變了。只剩那種的時候就先當底，等一下重畫。"""
        pic = self.eye.draw(self.at("x.png"), {"box": (150, 120, 100, 124), "seem": (0.5, 0.1, 0.8)})
        im = heads.read(pic)
        f = self.eye.faces(im)[0]
        for k, odd in enumerate(({"eyes": 1.5}, {"gap": 0.045}, {"smile": 0.012})):
            only, both = self.person("甲", expr_3=odd), self.person("甲", expr_3=odd, face_front={"turn": 8})
            self.assertEqual(heads.graft(self.eye, im, f, only), "角度有，但沒有這個表情的核准照片", odd)
            self.assertEqual(heads.graft(self.eye, im, f, only, True)[1], "expr_3", "只當底可以")
            self.assertEqual(heads.graft(self.eye, im, f, both)[1], "face_front", odd)
            self.assertEqual(heads.graft(self.eye, im, f, both, True)[1], "face_front", "當底也先挑表情一樣的")
        self.assertEqual(heads.graft(self.eye, im, f, self.person("甲", face_front={"turn": 13})), "沒有這個角度的核准照片", "差超過 10 度，看得出頭轉了")

    def test_paste_under_redraw(self):
        """有這個角度、沒有這個表情：貼上去不能直接用，拿來當底再重畫，模型底下看到的才是本人。原本那張圖不動。"""
        a = self.person("甲", face_front={"grin": 0.09})
        pic = self.eye.draw(self.at("x.png"), {"box": (160, 150, 90, 112), "seem": (0.5, 0.1, 0.8)}, size=(520, 760))
        im = heads.read(pic)
        f = self.eye.faces(im)[0]
        self.assertEqual(heads.graft(self.eye, im, f, a), "角度有，但沒有這個表情的核准照片")
        dark = {}
        for why in ("角度有，但沒有這個表情的核准照片", "貼了也沒有比較像"):
            h = heads.carve(self.eye, {"pic": pic, "cut": self.at("裁"), "ids": {"甲": why}, "from": {}}, [a])[0]
            x, y, k = h["box"]
            dark[why] = int(heads.read(h["base"])[int((150 + 112 * 0.62 - y) * k), int((160 + 90 * 0.25 - x) * k)].mean())
            self.assertEqual((h["from"], h["light"], h["turn"], h["lips"], h["smile"]), (None, False, 0, "closed", False))
        self.assertTrue(dark["角度有，但沒有這個表情的核准照片"] < 90 < 150 < dark["貼了也沒有比較像"], dark)
        pic = self.eye.draw(self.at("手.png"), {"box": (160, 150, 90, 112)}, size=(520, 760), over=((160, 209), (250, 276)))
        self.assertEqual(heads.carve(self.eye, {"pic": pic, "cut": self.at("裁"), "ids": {"甲": "角度有，但沒有這個表情的核准照片"}, "from": {}}, [a]), [], "前面有手的不重畫，手會被畫掉")

    def test_mouth(self):
        """嘴巴怎樣要講得出來：抿著、微張、張開、在笑。"""
        p = self.eye.mesh(heads.read(self.eye.draw(self.at("x.png"), {"box": (100, 100, 200, 250)})), (100, 100, 200, 250))
        for gap, lift, want in ((0, 0, ("closed", False)), (3, 0, ("parted", False)), (7, 0, ("open", False)), (0, 2, ("closed", True))):
            q = p.copy()
            q[13, :2], q[14, :2] = (200, 290 - gap * 1.25), (200, 290 + gap * 1.25)
            q[61, :2], q[291, :2] = (200 - 40 - 5 * lift, 290 - lift * 2.5), (200 + 40 + 5 * lift, 290 - lift * 2.5)
            got = heads.pose(q)
            self.assertEqual((got["lips"], got["smile"]), want)

    def test_neighbour_stays(self):
        """咬耳朵那種，兩顆頭靠在一起：重畫一個，旁邊那張臉不能放開。"""
        a, b = self.person("甲", face_front={}), self.person("乙", face_front={})
        pic = self.eye.draw(self.at("x.png"), {"box": (160, 150, 90, 112), "seem": (0.5, 0.1, 0.8)}, {"box": (262, 150, 90, 112), "seem": (0.1, 0.5, 0.8)}, size=(520, 760))
        h = heads.carve(self.eye, {"pic": pic, "cut": self.at("裁"), "ids": {"甲": "貼了也沒有比較像"}, "from": {}}, [a, b])[0]
        x, y, k = h["box"]
        for name, want in (("mask", 0), ("soft", 0)):
            m = heads.read(h[name])[..., 0]
            self.assertEqual(m[int((206 - y) * k), int((307 - x) * k)], want, "旁邊那個人的臉")
            self.assertEqual(m[int((206 - y) * k), int((205 - x) * k)], 255, "要重畫的那張臉")

    def test_two_people(self):
        a, b = self.person("甲", face_front={}), self.person("乙", face_front={})
        pic = self.eye.draw(self.at("x.png"), {"box": (60, 150, 90, 112), "seem": (0.1, 0.5, 0.8)}, {"box": (250, 130, 100, 124), "seem": (0.5, 0.1, 0.8)})
        got = heads.one(self.eye, {"pic": pic, "to": self.at("好.png")}, [a, b])
        self.assertEqual(sorted(got["now"]), ["乙", "甲"])
        new = heads.read(self.at("好.png"))
        f = {int(f[0]): self.eye.code(new, f) for f in self.eye.faces(new)}
        self.assertTrue(f[60][1] > 0.9 and f[250][0] > 0.9, "左邊的是乙，右邊的是甲")

    def test_how_round(self):
        """跟角度差不多的那張核准照片比：側的本來就量得窄，不能拿正面的來比。表情照嘴巴會動，不算。"""
        a = self.person("甲", face_front={}, face_3q={"turn": 30, "box": (150, 170, 180, 280)}, expr_2={"box": (150, 170, 300, 280)})
        for wide, turn, want in ((110, 0, 10), (100, 0, 0), (90, 0, -10), (82, 30, 0)):
            with self.subTest(wide=wide, turn=turn):
                pic = self.eye.draw(self.at("x.png"), {"box": (150, 120, wide, 127), "turn": turn})
                got = heads.gauge(self.eye, {"pic": pic}, [a])["甲"]
                self.assertEqual((got["turn"], got["box"]), (turn, [150, 120, wide, 127]))
                self.assertAlmostEqual(got["round"], want, delta=1)

    def test_pasted_photo_does_not_count(self):
        """量修好的那張：拿哪張核准照片貼的，那張不算分，不然是自己跟自己比。"""
        a = self.person("甲", face_front={"mark": None, "seem": (1, 0, 0)}, face_3q={"mark": None, "seem": (0.6, 0.8, 0), "turn": 30})
        pic = self.eye.draw(self.at("貼好.png"), {"box": (150, 120, 100, 124), "seem": (1, 0, 0)})
        for used, want in ((None, 0.8), ({"甲": "face_front"}, 0.6), ({"甲": "face_front" + heads.FLIP}, 0.6), ({"乙": "face_front"}, 0.8)):
            with self.subTest(used=used):
                self.assertAlmostEqual(heads.gauge(self.eye, {"pic": pic, "used": used}, [a])["甲"]["like"], want, 2)


class Look:
    """只會認人的眼睛：臉和像不像直接給。"""
    limit = {"tiny": 36} if not READY else heads.LIMIT

    def __init__(self, *faces):
        self.rows = faces                                # (x, 高, 像甲, 像乙)

    def faces(self, im):
        return np.array([[x, 0, h * 0.8, h] for x, h, *_ in self.rows], np.float32)

    def code(self, im, f):
        return np.array(next(r[2:] for r in self.rows if r[0] == int(f[0])))

    def like(self, code, codes):
        return float(code[codes[0]])


class Who:
    def __init__(self, name, k):
        self.id, self.codes = name, {"face_front": k}


@unittest.skipUnless(READY, "這台的 Python 沒有 numpy")
class Match(unittest.TestCase):
    def names(self, *faces, who=None, order=None):
        got = heads.match(Look(*faces), None, who or [Who("甲", 0), Who("乙", 1)], order)
        return {n: int(f[0]) for n, (f, _) in got.items()}

    def test_who_is_who(self):
        self.assertEqual(self.names((10, 90, 0.2, 0.5), (200, 90, 0.4, 0.3)), {"甲": 200, "乙": 10})
        self.assertEqual(self.names((10, 90, 0.45, 0.4), (200, 90, 0.42, 0.1)), {"甲": 200, "乙": 10}, "看總分，不是誰先搶到")
        self.assertEqual(self.names((10, 90, 0.4, 0.4), (200, 90, 0.4, 0.4)), {}, "分不出來就不亂認")
        self.assertEqual(self.names((10, 90, 0.4, 0.4), (200, 90, 0.4, 0.4), order=["乙", "甲"]), {"乙": 10, "甲": 200}, "知道站位就照站位")
        self.assertEqual(self.names((10, 90, 0.2, 0.6)), {"乙": 10}, "另一個背對鏡頭")
        self.assertEqual(self.names((10, 90, 0.2, 0.6), order=["甲", "乙"]), {"乙": 10}, "人比臉多，站位對不起來")
        self.assertEqual(self.names((10, 90, 0.3, 0), (200, 90, 0.6, 0), who=[Who("甲", 0)]), {"甲": 200}, "機器多畫一個人")
        self.assertEqual(self.names((10, 20, 0.6, 0)), {}, "臉太小")
        self.assertEqual(self.names(), {})


@unittest.skipUnless(READY, "這台的 Python 沒有 numpy")
class Host(unittest.TestCase):
    """主機這頭：分數記在原圖上，貼好的多放一張，出什麼事都不能弄丟圖。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = config.load("沒有這個檔")
        self.cfg["base"] = self.tmp.name
        os.makedirs(self.cfg.path("models", "check"))
        self.heads = heads.Heads(self.cfg, self)
        self.people = [{"id": "ACT01", "img": {"face_front": "f1", "expr_2": "e1", "view_front": "v1"}}, {"id": "ACT02", "img": {"expr_2": "e2"}}, {"id": "ACT03"}]
        self.next = iter("x%d" % k for k in range(9))

    def tearDown(self):
        self.tmp.cleanup()

    def media_path(self, mid):
        return os.path.join(self.tmp.name, mid + ".png") if mid and mid != "gone" else None

    def stock(self):
        for n in heads.MODELS:
            open(self.cfg.path("models", "check", n), "w").close()

    def made(self, n=2):
        out = []
        for k in range(n):
            p = self.media_path("s%d" % k)
            with open(p, "wb") as f:
                f.write(b"old%d" % k)
            out.append(("s%d" % k, p, {}))
        return out

    def after(self, made, answer=None):
        def ask(jobs, who, order):
            self.asked = (jobs, who, order)
            for j, a in zip(jobs, answer or []):
                if a.get("now"):
                    with open(j["to"], "wb") as f:
                        f.write(b"new")
            return answer
        if answer is not None:
            self.heads.ask = ask
        return self.heads.after(made, lambda: (self.people, ["ACT01"]), lambda: next(self.next))

    def test_who_has_photos(self):
        self.assertEqual(self.heads.known(self.people), [{"id": "ACT01", "img": {"face_front": self.media_path("f1"), "expr_2": self.media_path("e1")}}], "全身照不拿來比；只有表情照的不比")
        self.assertEqual(self.heads.known([{"id": "ACT01", "img": {"face_front": "gone"}}]), [])

    def test_head_only_needs_the_small_models(self):
        asked = []
        self.heads.ask = lambda *a: asked.append(a)
        self.heads.only(["a.png"])
        self.assertEqual(asked, [], "小模型不在就整張給它看，不要卡住")
        self.stock()
        self.heads.only([])
        self.heads.only(["a.png", "b.png"])
        self.assertEqual(asked, [([{"pic": "a.png", "only": True}, {"pic": "b.png", "only": True}], [], None)])

    def test_one_more_to_pick(self):
        self.stock()
        made = self.made()
        more = self.after(made, [{"like": {"ACT01": 0.8}, "now": {}, "why": {}}, {"like": {"ACT01": 0.5}, "now": {"ACT01": 0.75}, "why": {}}])
        self.assertEqual([n for _, _, n in made], [{"like": {"ACT01": 0.8}}, {"like": {"ACT01": 0.5}}])
        self.assertEqual(more, [("x0", self.media_path("x0"), {"like": {"ACT01": 0.75}, "face": "s1"})])
        with open(more[0][1], "rb") as f, open(made[1][1], "rb") as g:
            self.assertEqual((f.read(), g.read()), (b"new", b"old1"), "原本那張留著")
        self.assertEqual(sorted(x for x in os.listdir(self.tmp.name) if x.startswith("tmp")), [], "暫存要清掉")

    def test_redraw_when_no_photo_fits(self):
        """貼不了的，請模型把頭放大重畫一次；手擋住臉的不重畫，會把手畫掉。引擎中途死掉，貼好的那張照樣有。"""
        self.stock()
        near, hand, front = "沒有這個角度的核准照片", "臉前面有東西擋住", {"pic": "face_front", "turn": 0, "look": 0.5}
        cut = lambda k: {"id": "ACT02", "base": "b", "used": "expr_2", "new": os.path.join(self.tmp.name, "new%d.png" % k)}

        def run(first, draw):
            told, made = [], self.made(len(first))

            def ask(jobs, who, order):
                told.append(jobs)
                if "cut" in jobs[0]:
                    return [[cut(k)] for k in range(len(jobs))]
                for j, a in zip(jobs, first if "put" not in jobs[0] else [{"now": 1}] * 9):
                    if a["now"]:
                        with open(j["to"], "wb") as f:
                            f.write(b"new")
                return first if len(told) == 1 else [{"now": {"ACT02": 0.72}, "drawn": ["ACT02"], "smooth": [], "moved": ["ACT02"]} for _ in jobs]
            self.heads.ask = ask
            return told, self.heads.after(made, lambda: (self.people, None), lambda: next(self.next), draw)

        def draw(h):
            with open(self.media_path("out"), "wb") as f:
                f.write(b"head")
            return self.media_path("out")
        told, more = run([{"like": {"ACT01": 0.5, "ACT02": 0.4}, "now": {"ACT01": 0.7}, "why": {"ACT02": near}, "from": {"ACT01": front}, "moved": ["ACT01"]}, {"like": {"ACT02": 0.5}, "now": {}, "why": {"ACT02": near}}, {"like": {"ACT02": 0.5}, "now": {}, "why": {"ACT02": hand}}], draw)
        self.assertEqual([n for _, _, n in more], [{"like": {"ACT01": 0.7, "ACT02": 0.72}, "face": "s0", "drawn": ["ACT02"], "moved": ["ACT01", "ACT02"], "used": {"ACT01": "face_front", "ACT02": "expr_2"}}, {"like": {"ACT02": 0.72}, "face": "s1", "drawn": ["ACT02"], "moved": ["ACT02"], "used": {"ACT02": "expr_2"}}], "拿哪張照片貼的、墊底的要記著，以後重量才不會算到它")
        self.assertEqual([(j["ids"], j["from"]) for j in told[1]], [({"ACT02": near}, {"ACT01": front}), ({"ACT02": near}, {})], "貼好的輕輕修一遍；手擋住的那張不重畫")
        self.assertEqual([os.path.basename(j["pic"]) for j in told[1]], ["0.png", "s1.png"], "前面貼好的人要留著，從貼好的那張接著裁")

        def dead(h):
            raise RuntimeError("引擎死了")
        with contextlib.redirect_stderr(io.StringIO()):
            _, more = run([{"like": {"ACT01": 0.5, "ACT02": 0.4}, "now": {"ACT01": 0.7}, "why": {"ACT02": near}}], dead)
        self.assertEqual([n for _, _, n in more], [{"like": {"ACT01": 0.7, "ACT02": 0.4}, "face": "s0", "why": {"ACT02": near}}])
        self.assertEqual(len(run([{"like": {"ACT02": 0.4}, "now": {}, "why": {"ACT02": near}}], None)[0]), 1, "沒給畫的人，就只貼照片")

    def test_says_why(self):
        self.stock()
        made = self.made(1)
        self.assertEqual(self.after(made, [{"like": {"ACT01": 0.5}, "now": {}, "why": {"ACT01": "沒有這個角度的核准照片"}}]), [])
        self.assertEqual(made[0][2], {"like": {"ACT01": 0.5}, "why": {"ACT01": "沒有這個角度的核准照片"}})

    def test_only_measures(self):
        """對照組打分數用：只給圖，不給要存去哪，另一頭就只量不貼。"""
        self.assertIsNone(self.heads.measure(["a.png"], self.people), "小模型還沒下載")
        self.stock()
        self.heads.ask = lambda jobs, who, order: (jobs, [w["id"] for w in who], order)
        self.assertEqual(self.heads.measure(["a.png", "b.png"], self.people, ["ACT01"]), ([{"pic": "a.png"}, {"pic": "b.png"}], ["ACT01"], ["ACT01"]))
        self.assertEqual(self.heads.measure(["a.png", "b.png"], self.people, None, [None, {"ACT01": "face_front"}])[0], [{"pic": "a.png"}, {"pic": "b.png", "used": {"ACT01": "face_front"}}])
        self.assertIsNone(self.heads.measure([], self.people))
        self.assertIsNone(self.heads.measure(["a.png"], self.people[1:]), "沒有核准的臉可以比")

    def test_own_photo_is_only_measured(self):
        """換衣服是從他自己的照片開始畫的，臉沒有重畫：不貼、不重畫，也不會多一張。比那張照片少很多分的記下來；要戴上帽子的只量不比。"""
        self.stock()
        told, like = [], (0.83, 0.8, 0.62, 0)

        def ask(jobs, who, order):
            told.append(jobs)
            return [{"ACT01": {"like": v, "round": 0, "turn": 0, "box": [0, 0, 9, 9]}} if v else {} for v in like[:len(jobs)]]

        def run(own, n=3):
            made = self.made(n)
            self.assertEqual(self.heads.after(made, lambda: (self.people, None), lambda: self.fail("不能多一張"), lambda h: self.fail("不能重畫"), own), [])
            return [x for _, _, x in made]
        self.heads.ask = ask
        self.assertEqual(run("own.png"), [{"like": {"ACT01": 0.8}}, {"like": {"ACT01": 0.62}, "off": {"ACT01": 0.83}}, {"like": {}, "off": {"ACT01": 0.83}}])
        self.assertEqual(told[0], [{"pic": x} for x in ["own.png"] + [self.media_path("s%d" % k) for k in range(3)]])
        self.assertEqual(run(""), [{"like": {"ACT01": 0.8}}, {"like": {"ACT01": 0.62}}, {"like": {}}])
        self.heads.ask = lambda *a: None
        self.assertEqual(run("own.png", 1), [{}], "量不成就什麼都不寫，圖照樣給他挑")

    def test_never_loses_a_picture(self):
        made = self.made()
        self.assertEqual(sorted(self.heads.lost()), sorted(heads.MODELS))
        self.assertEqual(self.after(made), [], "小模型還沒下載")
        self.stock()                                     # 檔案在，但打不開
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(self.after(made), [])
        self.assertIn("Error", said.getvalue(), "要留下紀錄")
        self.assertEqual([n for _, _, n in made], [{}, {}])
        self.assertTrue(all(os.path.isfile(p) for _, p, _ in made))

    def test_trouble_stays_here(self):
        """圖已經出好了。不管是查不到這場戲、還是貼好的圖不見了，都只留下紀錄，前面做好的照樣算。"""
        self.stock()

        def gone():
            raise KeyError("這場戲剛剛被刪掉了")
        ok = {"like": {"ACT01": 0.5}, "now": {"ACT01": 0.75}, "why": {}}
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(self.heads.after(self.made(), gone, lambda: next(self.next)), [])
            self.heads.ask = lambda jobs, who, order: [open(jobs[0]["to"], "wb").close(), [ok, ok]][1]       # 第二張說貼好了，可是沒有檔案
            more = self.heads.after(self.made(), lambda: (self.people, None), lambda: next(self.next))
        self.assertEqual([m[0] for m in more], ["x0"])
        self.assertIn("KeyError", said.getvalue())
        self.assertIn("FileNotFoundError", said.getvalue())


if __name__ == "__main__":
    unittest.main()
